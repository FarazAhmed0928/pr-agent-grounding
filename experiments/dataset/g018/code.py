import hashlib
from collections import defaultdict
from pathlib import Path


def _hash_file(filepath: Path, chunk_size: int = 65536) -> str:
    """Compute the SHA-256 hash of a file in chunks."""
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        while chunk := f.read(chunk_size):
            hasher.update(chunk)
    return hasher.hexdigest()


def delete_duplicate_files(
    folder_path: str | Path,
    recursive: bool = True,
    dry_run: bool = False,
) -> list[Path]:
    """
    Find and delete duplicate files in a folder.

    Args:
        folder_path: Path to the target directory.
        recursive: If True, also checks subdirectories.
        dry_run: If True, returns duplicates without deleting them.

    Returns:
        A list of Path objects for the files that were deleted (or would be deleted).
    """
    folder = Path(folder_path)
    if not folder.is_dir():
        raise ValueError(f"Not a valid directory: {folder}")

    # 1. Group regular files by size (files with unique sizes cannot have duplicates)
    files_by_size: dict[int, list[Path]] = defaultdict(list)
    entries = folder.rglob("*") if recursive else folder.iterdir()

    for path in entries:
        if path.is_file() and not path.is_symlink():
            files_by_size[path.stat().st_size].append(path)

    deleted_files: list[Path] = []

    # 2. Hash files that share a size and remove duplicates
    for paths in files_by_size.values():
        if len(paths) < 2:
            continue

        seen_hashes: set[str] = set()
        # Sort so the kept file is deterministic (e.g., shortest/alphabetically first)
        for path in sorted(paths):
            file_hash = _hash_file(path)
            if file_hash in seen_hashes:
                if not dry_run:
                    path.unlink()
                deleted_files.append(path)
            else:
                seen_hashes.add(file_hash)

    return deleted_files
