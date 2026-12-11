"""Utilities for discovering and reading raw system-metrics files."""

from pathlib import Path
from typing import List

def ls_sys_metrics_files(data_dir: str | Path) -> List[Path]:
    """
    List CSV system-metrics files available in the dataset.

    Args:
        data_dir: Root directory containing the system-metrics files.

    Returns:
        A sorted list of paths to CSV files.

    Raises:
        FileNotFoundError: If the dataset directory does not exist.
        NotADirectoryError: If data_dir is not a directory.
    """
    root = Path(data_dir)

    if not root.exists():
        raise FileNotFoundError(f"Dataset directory not found: {root}")

    if not root.is_dir():
        raise NotADirectoryError(f"Expected a directory: {root}")
    
    return sorted(root.rglob("*.csv"))


def read_metrics_sample(file_path: str | Path, n_lines: int = 20, encoding: str = "utf-8") -> List[str]:
    """
    Read a limited number of lines from a CSV metrics file.

    Args:
        file_path: Path to the metrics file.
        n_lines: Maximum number of lines to read.
        encoding: Text encoding used to decode the metrics file.

    Returns:
        A list of decoded lines, including the CSV header if present.

    Raises:
        FileNotFoundError: If the file does not exist or is not a regular file.
        ValueError: If the file is not a CSV or n_lines is negative.
    """
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"Metrics file not found: {path}")

    if path.suffix.lower() != ".csv":
        raise ValueError(f"Expected a .csv file: {path}")

    if n_lines < 0:
        raise ValueError("n_lines must be greater than or equal to zero")

    with path.open(mode="r", encoding=encoding, errors="replace") as metrics_file:
        return [
            line.rstrip("\r\n")
            for _, line in zip(range(n_lines), metrics_file)
        ]
