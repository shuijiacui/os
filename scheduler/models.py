"""Immutable input and output records; mutable RR state stays inside each run."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Job:
    job_id: str
    arrive_time: int
    true_runtime: int
    original_index: int

    """
    The "original_index" records the row number of the job in the original CSV file (starting from 0), 
    and is mainly used for three purposes: Firstly, it serves as a secondary key for stable sorting. 
    When the arrival times of multiple jobs are the same, 
    the original row number is used to determine the scheduling order, ensuring the reproducibility of the results; 
    Secondly, it is used for data integrity verification, 
    ensuring that the original index of each job is unique and avoiding duplication or disorder during the loading process; 
    Thirdly, it assists in error location, allowing for quick tracing to the specific data row in the CSV during debugging 
    or exception reporting.
    """

    def __post_init__(self) -> None:
        if not isinstance(self.job_id, str) or not self.job_id.strip():
            raise ValueError("job_id must be a nonempty string")
        for name, minimum in (("arrive_time", 0), ("true_runtime", 1), ("original_index", 0)):
            value = getattr(self, name)
            if type(value) is not int or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")


@dataclass(frozen=True, slots=True)
class JobResult:
    job: Job
    first_start_time: int
    completion_time: int

    @property
    def turnaround_time(self) -> int:
        return self.completion_time - self.job.arrive_time

    @property
    def waiting_time(self) -> int:
        # Includes ALL ready-queue waiting, including waiting after RR slices.
        return self.turnaround_time - self.job.true_runtime

    @property
    def response_time(self) -> int:
        return self.first_start_time - self.job.arrive_time


@dataclass(frozen=True, slots=True)
class ExecutionSlice:
    job_id: str | None
    start_time: int
    end_time: int
    remaining_after: int

    @property
    def duration(self) -> int:
        return self.end_time - self.start_time

    @property
    def is_idle(self) -> bool:
        return self.job_id is None


@dataclass(frozen=True, slots=True)
class SimulationResult:
    algorithm: str
    quantum: int | None
    jobs: tuple[JobResult, ...]
    timeline: tuple[ExecutionSlice, ...] | None
    start_time: int
    end_time: int
    busy_time: int
    idle_time: int
    dispatch_count: int
    unfinished_slice_count: int

    @property
    def makespan(self) -> int:
        return self.end_time - self.start_time

