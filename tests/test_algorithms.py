"""Hand calculations plus a separate, slow, tick-by-tick RR reference."""

import random
import unittest
from collections import deque

from scheduler import simulate_fcfs, simulate_rr
from scheduler.metrics import validate_result
from scheduler.models import Job


def tick_reference(jobs, quantum):
    """Only for tiny integer workloads; deliberately does not jump by a slice."""
    jobs = sorted(jobs, key=lambda job: (job.arrive_time, job.original_index))
    ready = deque()
    remaining = {job.job_id: job.true_runtime for job in jobs}
    first = {}
    finish = {}
    next_job = 0
    current = pending = None
    used = 0
    clock = jobs[0].arrive_time
    while len(finish) < len(jobs):
        while next_job < len(jobs) and jobs[next_job].arrive_time <= clock:
            ready.append(jobs[next_job].job_id)
            next_job += 1
        if pending is not None:
            ready.append(pending)
            pending = None
        if current is None and ready:
            current = ready.popleft()
            used = 0
            first.setdefault(current, clock)
        if current is None:
            clock += 1
            continue
        remaining[current] -= 1
        used += 1
        clock += 1
        if remaining[current] == 0:
            finish[current] = clock
            current = None
        elif used == quantum:
            pending, current = current, None
    return [(first[job.job_id], finish[job.job_id]) for job in jobs]


class AlgorithmTests(unittest.TestCase):
    def test_fcfs_hand_calculation(self):
        jobs = [Job("A", 0, 3, 0), Job("B", 1, 2, 1), Job("C", 8, 1, 2)]
        result = simulate_fcfs(jobs)
        self.assertEqual([(r.first_start_time, r.completion_time) for r in result.jobs], [(0, 3), (3, 5), (8, 9)])
        self.assertEqual((result.busy_time, result.idle_time, result.makespan), (6, 3, 9))
        validate_result(jobs, result)

    def test_single_job_requeues_without_waiting(self):
        jobs = [Job("A", 7, 5, 0)]
        result = simulate_rr(jobs, 2)
        self.assertEqual([(s.start_time, s.end_time, s.remaining_after) for s in result.timeline],
                         [(7, 9, 3), (9, 11, 1), (11, 12, 0)])
        self.assertEqual((result.jobs[0].waiting_time, result.jobs[0].response_time), (0, 0))
        self.assertEqual((result.dispatch_count, result.unfinished_slice_count, result.makespan), (3, 2, 5))
        validate_result(jobs, result)

    def test_exact_boundary_arrival_precedes_requeue(self):
        jobs = [Job("A", 0, 4, 0), Job("B", 2, 1, 1)]
        result = simulate_rr(jobs, 2)
        self.assertEqual([(s.job_id, s.start_time, s.end_time) for s in result.timeline],
                         [("A", 0, 2), ("B", 2, 3), ("A", 3, 5)])
        self.assertEqual([(r.waiting_time, r.turnaround_time, r.response_time) for r in result.jobs],
                         [(1, 5, 0), (0, 1, 0)])
        validate_result(jobs, result)

    def test_existing_queue_before_new_arrivals_and_requeue(self):
        jobs = [Job("A", 0, 4, 0), Job("C", 0, 1, 1), Job("B", 2, 1, 2)]
        result = simulate_rr(jobs, 2)
        self.assertEqual([s.job_id for s in result.timeline], ["A", "C", "B", "A"])

    def test_inside_slice_arrivals_preserve_time_and_original_order(self):
        jobs = [Job("A", 0, 5, 0), Job("Z", 1, 1, 1), Job("B", 1, 1, 2), Job("C", 2, 1, 3)]
        result = simulate_rr(jobs, 3)
        self.assertEqual([s.job_id for s in result.timeline], ["A", "Z", "B", "C", "A"])

    def test_idle_jump_in_both_schedulers(self):
        jobs = [Job("A", 0, 1, 0), Job("B", 10**9, 1, 1)]
        for result in (simulate_fcfs(jobs), simulate_rr(jobs, 2)):
            self.assertEqual([(s.job_id, s.start_time, s.end_time) for s in result.timeline],
                             [("A", 0, 1), (None, 1, 10**9), ("B", 10**9, 10**9 + 1)])
            validate_result(jobs, result)

    def test_exact_quantum_completion_not_requeued(self):
        result = simulate_rr([Job("A", 0, 2, 0), Job("B", 2, 1, 1)], 2)
        self.assertEqual([s.job_id for s in result.timeline], ["A", "B"])
        self.assertEqual(result.unfinished_slice_count, 0)

    def test_large_quantum_equals_fcfs_and_input_stays_unchanged(self):
        jobs = (Job("Z", 3, 8, 0), Job("A", 3, 1, 1), Job("B", 0, 2, 2))
        before = tuple(jobs)
        fcfs = simulate_fcfs(jobs)
        for q in (8, 9, 100):
            rr = simulate_rr(jobs, q)
            self.assertEqual(rr.jobs, fcfs.jobs)
            self.assertEqual(rr.timeline, fcfs.timeline)
        first_run = simulate_rr(jobs, 1)
        simulate_rr(jobs, 3)
        self.assertEqual(simulate_rr(jobs, 1), first_run)
        self.assertEqual(jobs, before)

    def test_capture_can_be_disabled_without_changing_results(self):
        jobs = [Job("A", 0, 4, 0), Job("B", 2, 1, 1)]
        for simulate, args in ((simulate_fcfs, ()), (simulate_rr, (2,))):
            captured = simulate(jobs, *args)
            compact = simulate(jobs, *args, capture_timeline=False)
            self.assertEqual(compact.jobs, captured.jobs)
            self.assertIsNone(compact.timeline)
            validate_result(jobs, compact)

    def test_invalid_quantum_and_empty_workload(self):
        for q in (0, -1, 1.5, True, None):
            with self.subTest(q=q), self.assertRaises(ValueError):
                simulate_rr([Job("A", 0, 1, 0)], q)
        with self.assertRaises(ValueError):
            simulate_fcfs([])

    def test_seeded_workloads_against_independent_tick_reference(self):
        rng = random.Random(3163)
        for case in range(30):
            jobs = [Job(f"J{i}", rng.randrange(13), rng.randrange(1, 9), i)
                    for i in range(rng.randrange(1, 9))]
            rng.shuffle(jobs)
            for q in range(1, 7):
                with self.subTest(case=case, quantum=q):
                    actual = simulate_rr(jobs, q)
                    self.assertEqual([(r.first_start_time, r.completion_time) for r in actual.jobs],
                                     tick_reference(jobs, q))
                    validate_result(jobs, actual)


if __name__ == "__main__":
    unittest.main()

