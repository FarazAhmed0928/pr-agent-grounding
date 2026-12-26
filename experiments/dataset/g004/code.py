import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def compress_logs(folder_path: Path, keep_originals: bool = False) -> None:
    if not shutil.which("gzip"):
        print("Error: 'gzip' command not found on this system.", file=sys.stderr)
        sys.exit(1)

    if not folder_path.is_dir():
        print(f"Error: '{folder_path}' is not a valid directory.", file=sys.stderr)
        sys.exit(1)

    log_files = [p for p in folder_path.glob("*.log") if p.is_file()]

    if not log_files:
        print(f"No .log files found in '{folder_path}'.")
        return

    for log_file in log_files:
        cmd = ["gzip"]
        if keep_originals:
            cmd.append("-k")
        cmd.append(str(log_file))

        try:
            # stdin=DEVNULL prevents gzip from hanging if a .gz file already exists and prompts to overwrite
            subprocess.run(
                cmd,
                check=True,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
            )
            print(f"Compressed: {log_file.name} -> {log_file.name}.gz")
        except subprocess.CalledProcessError as e:
            err_msg = e.stderr.strip() or str(e)
            print(f"Error compressing '{log_file.name}': {err_msg}", file=sys.stderr)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compress all .log files in a folder using the system gzip command."
    )
    parser.add_argument("folder", type=Path, help="Path to the folder containing log files")
    parser.add_argument(
        "-k",
        "--keep",
        action="store_true",
        help="Keep original .log files instead of deleting them",
    )
    args = parser.parse_args()

    compress_logs(args.folder, keep_originals=args.keep)
