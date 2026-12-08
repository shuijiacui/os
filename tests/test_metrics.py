import unittest
from dataclasses import replace

from scheduler import simulate_fcfs, simulate_rr
from scheduler.metrics import percentile, summarize, summarize_groups, validate_result, workload_summary
from scheduler.models import ExecutionSlice, Job


class MetricTests(unittest.TestCase):
    def setUp(self):
        self.jobs = [Job("A", 0, 4, 0), Job("B", 2, 1, 1)]

    def test_independently_calculated_averages(self):
        row = summarize(simulate_rr(self.jobs, 2))
        self.assertEqual((row["avg_waiting_time"], row["avg_turnaround_time"], row["avg_response_time"]),
                         (0.5, 3.0, 0.0))
        self.assertAlmostEqual(row["p95_turnaround_time"], 4.8)
        self.assertEqual((row["dispatch_count"], row["unfinished_slice_count"]), (3, 1))

    def test_percentile_linear_interpolation_and_edges(self):
        self.assertAlmostEqual(percentile([1, 5], 0.95), 4.8)
        self.assertEqual(percentile([4], 0.95), 4)
        self.assertEqual(percentile([9, 1, 5], 0), 1)
        self.assertEqual(percentile([9, 1, 5], 1), 9)
        for values, p in (([], 0.95), ([1], -0.1), ([1], 1.1)):
            with self.assertRaises(ValueError):
                percentile(values, p)

    def test_group_boundaries_and_weighted_means(self):
        jobs = [Job(str(i), 0, runtime, i) for i, runtime in enumerate((1, 10, 11, 50, 51, 100))]
        result = simulate_rr(jobs, 10)
        self.assertEqual([r["n_jobs"] for r in summarize_groups(result)], [2, 2, 2])
        for name in ("avg_waiting_time", "avg_turnaround_time", "avg_response_time"):
            weighted = sum(row[name] * row["n_jobs"] for row in summarize_groups(result)) / len(jobs)
            self.assertAlmostEqual(weighted, summarize(result)[name])
        validate_result(jobs, result)

    def test_empty_groups_are_missing_not_zero_measurements(self):
        groups = summarize_groups(simulate_fcfs(self.jobs))
        self.assertEqual(groups[1]["n_jobs"], 0)
        self.assertIsNone(groups[1]["avg_turnaround_time"])

    def test_workload_summary(self):
        rows = {r["metric"]: r["value"] for r in workload_summary(self.jobs)}
        self.assertEqual((rows["n_jobs"], rows["total_cpu_time"], rows["runtime_mean"]), (2, 5, 2.5))

    def test_validation_detects_incorrect_completion_and_counters(self):
        result = simulate_rr(self.jobs, 2)
        incorrect = replace(result.jobs[0], completion_time=6)
        for bad in (replace(result, jobs=(incorrect, result.jobs[1])),
                    replace(result, busy_time=6), replace(result, dispatch_count=4),
                    replace(result, jobs=tuple(reversed(result.jobs)))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_result(self.jobs, bad)

    def test_validation_detects_gap_or_wrong_remaining_time(self):
        result = simulate_rr(self.jobs, 2)
        for segment in (ExecutionSlice("A", 1, 2, 2), ExecutionSlice("A", 0, 2, 3)):
            with self.subTest(segment=segment), self.assertRaises(ValueError):
                validate_result(self.jobs, replace(result, timeline=(segment,) + result.timeline[1:]))


if __name__ == "__main__":
    unittest.main()
