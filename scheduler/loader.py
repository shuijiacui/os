"""Strict CSV parsing and the assignment's original-row tie-breaking rule."""

import csv
from collections.abc import Iterable
from pathlib import Path

from .models import Job


def ordered_jobs(jobs: Iterable[Job]) -> tuple[Job, ...]:

    """
    Receive an iterable Job object and return a sorted tuple.
    Check duplicates in a set form and then sort them.
    """
    items = tuple(jobs)
    if not items:
        raise ValueError("The workload must contain at least one job")
    if len({job.job_id for job in items}) != len(items):
        raise ValueError("Duplicate job_id in workload")
    if len({job.original_index for job in items}) != len(items):
        raise ValueError("Duplicate original_index in workload")
    return tuple(sorted(items, key=lambda job: (job.arrive_time, job.original_index)))


def load_jobs(path: str | Path) -> tuple[Job, ...]:
    jobs = []
    seen_ids: set[str] = set()
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        required = {"job_id", "arrive_time", "true_runtime"}

        try:
            fields = reader.fieldnames
        except csv.Error as error:
            raise ValueError(f"CSV line 1: {error}") from error
        
        if fields is None or len(fields) != 3 or set(fields) != required:
            raise ValueError("CSV header must contain exactly: job_id,arrive_time,true_runtime")
        try:
            for index, row in enumerate(reader):
                try:
                    if None in row or any(value is None or not value.strip() for value in row.values()):
                        raise ValueError("missing value or unexpected extra field")
                    job = Job(
                        job_id=row["job_id"].strip(),
                        arrive_time=int(row["arrive_time"]),
                        true_runtime=int(row["true_runtime"]),
                        original_index=index,
                    )
                    if job.job_id in seen_ids:
                        raise ValueError(f"duplicate job_id: {job.job_id}")
                except ValueError as error:
                    raise ValueError(f"CSV line {reader.line_num}: {error}") from error
                seen_ids.add(job.job_id)
                jobs.append(job)
        except csv.Error as error:
            raise ValueError(f"CSV line {reader.reader.line_num}: {error}") from error
    return ordered_jobs(jobs)

