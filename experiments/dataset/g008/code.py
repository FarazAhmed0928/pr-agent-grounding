import argparse
import json
import logging
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class Job:
    name: str
    command: str
    max_retries: int = 3
    retry_delay: float = 5.0
    timeout: Optional[float] = None
    interval: Optional[float] = None  # If None, runs once; otherwise repeats every N seconds

    # Internal scheduling state
    next_run: float = 0.0
    running: bool = False
    completed: bool = False


def setup_logging(log_file: str, verbose: bool = False) -> logging.Logger:
    logger = logging.getLogger("job_scheduler")
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def load_jobs(config_path: Path) -> list[Job]:
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    defaults = data.get("defaults", {})
    raw_jobs = data.get("jobs", [])
    if not isinstance(raw_jobs, list) or not raw_jobs:
        raise ValueError("JSON config must contain a non-empty 'jobs' list.")

    jobs: list[Job] = []
    now = time.monotonic()

    for idx, entry in enumerate(raw_jobs):
        if "command" not in entry:
            raise ValueError(f"Job at index {idx} is missing required 'command' field.")

        name = entry.get("name", f"job-{idx + 1}")
        max_retries = int(entry.get("max_retries", defaults.get("max_retries", 3)))
        retry_delay = float(entry.get("retry_delay", defaults.get("retry_delay", 5.0)))
        timeout = entry.get("timeout", defaults.get("timeout", None))
        interval = entry.get("interval", defaults.get("interval", None))

        if timeout is not None:
            timeout = float(timeout)
        if interval is not None:
            interval = float(interval)
            if interval <= 0:
                raise ValueError(f"Job '{name}' interval must be > 0.")

        jobs.append(
            Job(
                name=name,
                command=entry["command"],
                max_retries=max_retries,
                retry_delay=retry_delay,
                timeout=timeout,
                interval=interval,
                next_run=now,
            )
        )

    return jobs


def execute_job_with_retries(
    job: Job,
    logger: logging.Logger,
    stop_event: threading.Event,
) -> bool:
    attempts = job.max_retries + 1

    for attempt in range(1, attempts + 1):
        if stop_event.is_set():
            logger.warning("Job '%s' aborted due to shutdown.", job.name)
            return False

        logger.info(
            "Starting job '%s' (attempt %d/%d): %s",
            job.name,
            attempt,
            attempts,
            job.command,
        )
        start_time = time.monotonic()

        try:
            result = subprocess.run(
                job.command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=job.timeout,
            )
            duration = time.monotonic() - start_time

            if result.stdout.strip():
                logger.info("Job '%s' stdout:\n%s", job.name, result.stdout.strip())
            if result.stderr.strip():
                log_fn = logger.warning if result.returncode == 0 else logger.error
                log_fn("Job '%s' stderr:\n%s", job.name, result.stderr.strip())

            if result.returncode == 0:
                logger.info(
                    "Job '%s' succeeded in %.2fs.",
                    job.name,
                    duration,
                )
                return True

            logger.error(
                "Job '%s' failed with exit code %d (%.2fs).",
                job.name,
                result.returncode,
                duration,
            )

        except subprocess.TimeoutExpired:
            duration = time.monotonic() - start_time
            logger.error(
                "Job '%s' timed out after %.2fs (limit: %ss).",
                job.name,
                duration,
                job.timeout,
            )
        except Exception as exc:
            logger.exception("Job '%s' raised unexpected error: %s", job.name, exc)

        if attempt < attempts:
            logger.info(
                "Retrying job '%s' in %.1fs...",
                job.name,
                job.retry_delay,
            )
            if stop_event.wait(job.retry_delay):
                logger.warning("Job '%s' retry interrupted by shutdown.", job.name)
                return False

    logger.error("Job '%s' failed after %d attempt(s).", job.name, attempts)
    return False


class JobScheduler:
    def __init__(
        self,
        jobs: list[Job],
        logger: logging.Logger,
        max_workers: int = 4,
    ) -> None:
        self.jobs = jobs
        self.logger = logger
        self.max_workers = max_workers
        self.stop_event = threading.Event()
        self.lock = threading.Lock()

    def stop(self) -> None:
        self.logger.info("Shutdown signal received. Waiting for active jobs to finish...")
        self.stop_event.set()

    def _run_wrapper(self, job: Job) -> None:
        try:
            execute_job_with_retries(job, self.logger, self.stop_event)
        finally:
            with self.lock:
                job.running = False
                if job.interval is not None:
                    job.next_run = time.monotonic() + job.interval
                else:
                    job.completed = True

    def run(self) -> None:
        self.logger.info("Scheduler started with %d job(s).", len(self.jobs))

        with ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="worker") as executor:
            while not self.stop_event.is_set():
                now = time.monotonic()
                all_one_off_done = True

                with self.lock:
                    for job in self.jobs:
                        if job.interval is not None or not job.completed:
                            all_one_off_done = False

                        if not job.running and not job.completed and now >= job.next_run:
                            job.running = True
                            executor.submit(self._run_wrapper, job)

                if all_one_off_done:
                    self.logger.info("All one-off jobs have completed. Exiting.")
                    break

                self.stop_event.wait(0.5)

        self.logger.info("Scheduler stopped.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run and schedule shell jobs from a JSON file.")
    parser.add_argument("config", type=Path, help="Path to the JSON jobs configuration file.")
    parser.add_argument("--log-file", default="scheduler.log", help="Path to the log file.")
    parser.add_argument("--workers", type=int, default=4, help="Maximum concurrent jobs.")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logger = setup_logging(args.log_file, args.verbose)

    try:
        jobs = load_jobs(args.config)
    except Exception as exc:
        logger.error("Failed to load configuration: %s", exc)
        return 1

    scheduler = JobScheduler(jobs, logger, max_workers=args.workers)

    def handle_signal(signum, _frame):
        scheduler.stop()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    scheduler.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
