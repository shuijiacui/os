import tempfile
import unittest
from pathlib import Path

from scheduler.loader import load_jobs, ordered_jobs
from scheduler.models import Job


class LoaderTests(unittest.TestCase):
    def load_text(self, text):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "jobs.csv"
            path.write_text(text, encoding="utf-8")
            return load_jobs(path)

    def test_stable_arrival_sort_not_id_or_runtime(self):
        jobs = self.load_text("job_id,arrive_time,true_runtime\nZ,3,8\nC,0,2\nA,3,1\nB,0,3\n")
        self.assertEqual([(job.job_id, job.original_index) for job in jobs],
                         [("C", 1), ("B", 3), ("Z", 0), ("A", 2)])

    def test_bom_and_reordered_columns(self):
        jobs = self.load_text("\ufefftrue_runtime,job_id,arrive_time\n3,A,2\n")
        self.assertEqual(jobs, (Job("A", 2, 3, 0),))

    def test_bad_header_and_empty_workload(self):
        for text in ("", '"job_id,arrive_time,true_runtime\n', "id,arrive_time,true_runtime\nA,0,1\n", "job_id,arrive_time,true_runtime\n",
                     "job_id,arrive_time,arrive_time\nA,0,1\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.load_text(text)

    def test_invalid_rows_include_source_line(self):
        for row in ("A,-1,2", "A,0,0", "A,0,-2", "A,1.5,2", "A,0,nan", ",0,2", "A,0", "A,0,2,extra", '"A,0,2'):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "CSV line 2"):
                self.load_text("job_id,arrive_time,true_runtime\n" + row + "\n")

    def test_duplicate_id_rejected(self):
        with self.assertRaisesRegex(ValueError, "line 3.*duplicate job_id"):
            self.load_text("job_id,arrive_time,true_runtime\nA,0,2\nA,3,1\n")

    def test_direct_inputs_reject_ambiguous_identity(self):
        for jobs in ([Job("A", 0, 1, 0), Job("A", 1, 2, 1)],
                     [Job("A", 0, 1, 0), Job("B", 1, 2, 0)]):
            with self.subTest(jobs=jobs), self.assertRaises(ValueError):
                ordered_jobs(jobs)


if __name__ == "__main__":
    unittest.main()

