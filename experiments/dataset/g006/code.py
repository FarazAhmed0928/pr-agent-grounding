import csv
from typing import Any


def rank_students(csv_path: str) -> list[dict[str, Any]]:
    """
    Reads a CSV of student marks and returns each student's average and rank.

    Expected CSV format:
        name,subject1,subject2,...
        Alice,85,90,78
        Bob,92,88,95

    Ties receive the same rank using standard competition ranking (1, 1, 3).
    """
    students = []

    with open(csv_path, mode="r", newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = next(reader, None)  # Skip header row
        if header is None:
            return []

        for row in reader:
            if not row or not row[0].strip():
                continue  # Skip empty rows

            name = row[0].strip()
            marks = [float(mark) for mark in row[1:] if mark.strip() != ""]

            if not marks:
                raise ValueError(f"No valid marks found for student: {name}")

            avg = sum(marks) / len(marks)
            students.append({"name": name, "average": round(avg, 2), "_raw_avg": avg})

    # Sort descending by raw average (and alphabetically by name for consistent ordering on ties)
    students.sort(key=lambda s: (-s["_raw_avg"], s["name"]))

    # Assign ranks (standard competition ranking: 1, 1, 3)
    prev_avg = None
    current_rank = 0
    for idx, student in enumerate(students, start=1):
        if student["_raw_avg"] != prev_avg:
            current_rank = idx
            prev_avg = student["_raw_avg"]
        student["rank"] = current_rank
        del student["_raw_avg"]

    return students
