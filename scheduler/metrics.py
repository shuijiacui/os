"""Metric definitions, workload summaries, and executable consistency checks."""

from collections import Counter
from collections.abc import Iterable, Sequence
from math import isclose

from .loader import ordered_jobs
from .models import Job, JobResult, SimulationResult

SIZE_GROUPS = ("short", "medium", "long")
SUMMARY_FIELDS = (
    "algorithm", "quantum", "n_jobs", "avg_waiting_time", "avg_turnaround_time",
    "avg_response_time", "p95_turnaround_time", "max_turnaround_time",
    "dispatch_count", "unfinished_slice_count", "makespan", "idle_time",
)
GROUP_FIELDS = (
    "algorithm", "quantum", "size_group", "n_jobs", "avg_waiting_time",
    "avg_turnaround_time", "avg_response_time", "p95_turnaround_time",
)


def size_group(runtime: int) -> str:
    return "short" if runtime <= 10 else "medium" if runtime <= 50 else "long"


def percentile(values: Sequence[int | float], probability: float) -> float:
    """Linear interpolation at (n - 1) * p, matching the documented P95 rule."""
    if not values or not 0 <= probability <= 1:
        raise ValueError("Percentile requires nonempty data and 0 <= p <= 1")
    data = sorted(values)
    position = (len(data) - 1) * probability
    lower = int(position)
    upper = min(lower + 1, len(data) - 1)
    return data[lower] + (data[upper] - data[lower]) * (position - lower)


def _averages(jobs: Sequence[JobResult]) -> dict:
    if not jobs:
        return dict.fromkeys((
            "avg_waiting_time", "avg_turnaround_time", "avg_response_time", "p95_turnaround_time",
        ))
    return {
        "avg_waiting_time": sum(job.waiting_time for job in jobs) / len(jobs),
        "avg_turnaround_time": sum(job.turnaround_time for job in jobs) / len(jobs),
        "avg_response_time": sum(job.response_time for job in jobs) / len(jobs),
        "p95_turnaround_time": percentile([job.turnaround_time for job in jobs], 0.95),
    }


def summarize(result: SimulationResult) -> dict:
    return {
        "algorithm": result.algorithm,
        "quantum": result.quantum,
        "n_jobs": len(result.jobs),
        **_averages(result.jobs),
        "max_turnaround_time": max(job.turnaround_time for job in result.jobs),
        "dispatch_count": result.dispatch_count,
        "unfinished_slice_count": result.unfinished_slice_count,
        "makespan": result.makespan,
        "idle_time": result.idle_time,
    }


def summarize_groups(result: SimulationResult) -> list[dict]:
    return [
        {
            "algorithm": result.algorithm, "quantum": result.quantum,
            "size_group": group, "n_jobs": len(subset), **_averages(subset),
        }
        for group in SIZE_GROUPS
        for subset in [tuple(job for job in result.jobs if size_group(job.job.true_runtime) == group)]
    ]


def workload_summary(jobs: Iterable[Job]) -> list[dict]:
    ordered = ordered_jobs(jobs)
    runtimes = [job.true_runtime for job in ordered]
    arrivals = Counter(job.arrive_time for job in ordered)
    rows = []

    def add(metric: str, value: int | float, unit: str) -> None:
        rows.append({"metric": metric, "value": value, "unit_or_note": unit})

    add("n_jobs", len(ordered), "jobs")
    add("unique_job_ids", len({job.job_id for job in ordered}), "jobs")
    add("arrival_min", ordered[0].arrive_time, "dataset time units")
    add("arrival_max", ordered[-1].arrive_time, "dataset time units")
    add("distinct_arrival_times", len(arrivals), "timestamps")
    add("max_simultaneous_arrivals", max(arrivals.values()), "jobs")
    add("runtime_min", min(runtimes), "dataset time units")
    add("runtime_median", percentile(runtimes, 0.5), "dataset time units")
    add("runtime_mean", sum(runtimes) / len(runtimes), "dataset time units")
    add("runtime_p95", percentile(runtimes, 0.95), "linear interpolation")
    add("runtime_max", max(runtimes), "dataset time units")
    add("total_cpu_time", sum(runtimes), "dataset time units")
    for group in SIZE_GROUPS:
        count = sum(size_group(runtime) == group for runtime in runtimes)
        add(f"{group}_count", count, "jobs")
        add(f"{group}_fraction", count / len(runtimes), "fraction of jobs")
    return rows


def validate_result(jobs: Iterable[Job], result: SimulationResult) -> None:
    """Raise ValueError on violated invariants; works even with Python -O.

    With a timeline, also audit every execution segment against each input job.
    Queue policy itself is checked using independently hand-calculated tests.
    """
    ordered = ordered_jobs(jobs)

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise ValueError(f"Invalid simulation result: {message}")

    require(tuple(item.job for item in result.jobs) == ordered, "missing, repeated, reordered, or altered job")
    require(result.algorithm in ("FCFS", "RR"), "unknown algorithm")
    require(result.start_time == ordered[0].arrive_time, "incorrect observation start")
    require(result.end_time == max(job.completion_time for job in result.jobs), "incorrect end time")
    require(result.busy_time == sum(job.true_runtime for job in ordered), "CPU demand not conserved")
    require(result.idle_time >= 0, "negative idle time")
    require(result.makespan == result.busy_time + result.idle_time, "busy + idle != makespan")

    if result.algorithm == "FCFS":
        require(result.quantum is None, "FCFS has a quantum")
        expected_dispatches = len(ordered)
    else:
        require(type(result.quantum) is int and result.quantum > 0, "invalid RR quantum")
        expected_dispatches = sum((job.true_runtime + result.quantum - 1) // result.quantum for job in ordered)
    require(result.dispatch_count == expected_dispatches, "incorrect dispatch count")
    require(result.unfinished_slice_count == expected_dispatches - len(ordered), "incorrect unfinished count")
    for item in result.jobs:
        require(item.first_start_time >= item.job.arrive_time, "started before arrival")
        require(item.completion_time > item.first_start_time, "invalid completion")
        require(item.waiting_time >= item.response_time >= 0, "invalid waiting/response time")
        if result.algorithm == "FCFS":
            require(item.waiting_time == item.response_time, "FCFS waiting differs from response")

    overall = summarize(result)
    mean_runtime = result.busy_time / len(ordered)
    require(isclose(overall["avg_turnaround_time"] - overall["avg_waiting_time"], mean_runtime,
                    rel_tol=1e-12, abs_tol=1e-9), "average metric identity failed")
    groups = summarize_groups(result)
    for metric in ("avg_waiting_time", "avg_turnaround_time", "avg_response_time"):
        weighted = sum(group[metric] * group["n_jobs"] for group in groups if group["n_jobs"]) / len(ordered)
        require(isclose(weighted, overall[metric], rel_tol=1e-12, abs_tol=1e-9), "group mean mismatch")

    if result.timeline is None:
        return
    by_id = {item.job.job_id: item for item in result.jobs}
    executed: Counter[str] = Counter()
    seen_first: dict[str, int] = {}
    seen_last: dict[str, int] = {}
    clock = result.start_time
    idle = dispatches = unfinished = 0
    for segment in result.timeline:
        require(segment.start_time == clock and segment.duration > 0, "gap, overlap, or nonpositive segment")
        clock = segment.end_time
        if segment.is_idle:
            require(segment.remaining_after == 0, "idle segment has remaining CPU demand")
            require(all(executed[job.job_id] == job.true_runtime or job.arrive_time >= segment.end_time
                        for job in ordered), "CPU idle despite a ready job")
            idle += segment.duration
            continue
        require(segment.job_id in by_id, "unknown job in timeline")
        item = by_id[segment.job_id]
        require(segment.start_time >= item.job.arrive_time, "segment precedes arrival")
        before = item.job.true_runtime - executed[segment.job_id]
        expected_duration = before if result.quantum is None else min(result.quantum, before)
        require(segment.duration == expected_duration, "incorrect execution duration")
        executed[segment.job_id] += segment.duration
        require(segment.remaining_after == item.job.true_runtime - executed[segment.job_id], "remaining time mismatch")
        seen_first.setdefault(segment.job_id, segment.start_time)
        seen_last[segment.job_id] = segment.end_time
        dispatches += 1
        unfinished += int(segment.remaining_after > 0)
    require(clock == result.end_time, "timeline ends at wrong time")
    require((idle, dispatches, unfinished) ==
            (result.idle_time, result.dispatch_count, result.unfinished_slice_count), "timeline counters disagree")
    for item in result.jobs:
        key = item.job.job_id
        require(executed[key] == item.job.true_runtime, "job execution not conserved")
        require(seen_first.get(key) == item.first_start_time, "first start mismatch")
        require(seen_last.get(key) == item.completion_time, "completion mismatch")

