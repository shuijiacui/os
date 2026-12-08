"""Stable schemas for report tables, raw evidence, and console output."""

import csv
import json
from collections.abc import Iterable, Sequence
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .metrics import size_group
from .models import SimulationResult

JOB_FIELDS = (
    "job_id", "original_index", "arrive_time", "true_runtime", "size_group",
    "first_start_time", "completion_time", "waiting_time", "turnaround_time", "response_time",
)
TIMELINE_FIELDS = (
    "segment_index", "job_id", "start_time", "end_time", "duration", "remaining_after", "is_idle",
)


def write_csv(path: Path, rows: Iterable[dict], fields: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def export_jobs(path: Path, result: SimulationResult) -> None:
    write_csv(path, (
        {
            "job_id": item.job.job_id, "original_index": item.job.original_index,
            "arrive_time": item.job.arrive_time, "true_runtime": item.job.true_runtime,
            "size_group": size_group(item.job.true_runtime),
            "first_start_time": item.first_start_time, "completion_time": item.completion_time,
            "waiting_time": item.waiting_time, "turnaround_time": item.turnaround_time,
            "response_time": item.response_time,
        }
        for item in result.jobs
    ), JOB_FIELDS)


def export_timeline(path: Path, result: SimulationResult) -> None:
    if result.timeline is None:
        raise ValueError("No timeline captured for this run")
    write_csv(path, (
        {
            "segment_index": index, "job_id": segment.job_id,
            "start_time": segment.start_time, "end_time": segment.end_time,
            "duration": segment.duration, "remaining_after": segment.remaining_after,
            "is_idle": int(segment.is_idle),
        }
        for index, segment in enumerate(result.timeline)
    ), TIMELINE_FIELDS)


def format_comparison(rows: Sequence[dict]) -> str:
    columns = (
        ("Algorithm", "algorithm"), ("Quantum", "quantum"), ("Jobs", "n_jobs"),
        ("Avg waiting", "avg_waiting_time"), ("Avg turnaround", "avg_turnaround_time"),
        ("Avg response", "avg_response_time"), ("P95 turnaround", "p95_turnaround_time"),
        ("Dispatches", "dispatch_count"),
    )
    rendered = [[label for label, _ in columns]]
    for row in rows:
        rendered.append([
            "-" if row[key] is None else
            str(Decimal(str(row[key])).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
            if isinstance(row[key], float) else str(row[key])
            for _, key in columns
        ])
    widths = [max(len(row[i]) for row in rendered) for i in range(len(columns))]
    lines = [" | ".join(value.ljust(widths[i]) for i, value in enumerate(rendered[0]))]
    lines.append("-+-".join("-" * width for width in widths))
    lines.extend(" | ".join(value.ljust(widths[i]) for i, value in enumerate(row)) for row in rendered[1:])
    return "\n".join(lines)

