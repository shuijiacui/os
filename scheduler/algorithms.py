"""Event-driven schedulers: no sleeping, I/O, or context-switch time cost."""

from collections import deque
from collections.abc import Iterable

from .loader import ordered_jobs
from .models import ExecutionSlice, Job, JobResult, SimulationResult


def simulate_fcfs(jobs: Iterable[Job], *, capture_timeline: bool = True) -> SimulationResult:

    # Call the `ordered_jobs` function to sort the jobs by their arrival time and original index, and verify their uniqueness.
    ordered = ordered_jobs(jobs)
    # Initialize the system clock to the arrival time of the first job.
    clock = ordered[0].arrive_time  
    start_time = clock  
    # CPU 空闲时间
    idle_time = 0   
    completed = []
    timeline = [] if capture_timeline else None

    for job in ordered:

        if clock < job.arrive_time:

            if timeline is not None:
                timeline.append(ExecutionSlice(None, clock, job.arrive_time, 0))

            idle_time += job.arrive_time - clock
            clock = job.arrive_time

        first_start = clock
        clock += job.true_runtime
        completed.append(JobResult(job, first_start, clock))

        if timeline is not None:
            timeline.append(ExecutionSlice(job.job_id, first_start, clock, 0))

    return SimulationResult(
        "FCFS", None, tuple(completed), None if timeline is None else tuple(timeline),
        start_time, clock, sum(job.true_runtime for job in ordered), idle_time, len(ordered), 0,
    )


def simulate_rr(
    jobs: Iterable[Job], quantum: int, *, capture_timeline: bool = True,
) -> SimulationResult:
    
    if type(quantum) is not int or quantum <= 0:
        raise ValueError("RR quantum must be a positive integer")
    
    ordered = ordered_jobs(jobs)
    remaining = [job.true_runtime for job in ordered]
    first_start = [-1] * len(ordered)
    completion = [0] * len(ordered)
    ready: deque[int] = deque()
    next_job = 0
    clock = start_time = ordered[0].arrive_time
    idle_time = dispatches = unfinished_slices = 0
    timeline = [] if capture_timeline else None

    while next_job < len(ordered) or ready:
        if not ready:
            next_arrival = ordered[next_job].arrive_time
            if clock < next_arrival:
                if timeline is not None:
                    timeline.append(ExecutionSlice(None, clock, next_arrival, 0))
                idle_time += next_arrival - clock
                clock = next_arrival
            while next_job < len(ordered) and ordered[next_job].arrive_time <= clock:
                ready.append(next_job)
                next_job += 1

        current = ready.popleft()
        if first_start[current] < 0:
            first_start[current] = clock
        slice_start = clock
        duration = min(quantum, remaining[current])
        clock += duration
        remaining[current] -= duration
        dispatches += 1
        if timeline is not None:
            timeline.append(ExecutionSlice(ordered[current].job_id, slice_start, clock, remaining[current]))

        # Critical boundary rule: arrivals at the slice endpoint enter BEFORE
        # the unfinished running job. Existing queued jobs stay at the front.
        while next_job < len(ordered) and ordered[next_job].arrive_time <= clock:
            ready.append(next_job)
            next_job += 1
        if remaining[current] > 0:
            ready.append(current)
            unfinished_slices += 1
        else:
            completion[current] = clock

    completed = tuple(
        JobResult(job, first_start[i], completion[i])
        for i, job in enumerate(ordered)
    )
    return SimulationResult(
        "RR", quantum, completed, None if timeline is None else tuple(timeline),
        start_time, clock, sum(job.true_runtime for job in ordered), idle_time,
        dispatches, unfinished_slices,
    )

