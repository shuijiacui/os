"""Reproduce the comparison, quantum scan, raw evidence, and validation logs."""

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from scheduler import load_jobs, simulate_fcfs, simulate_rr
from scheduler.export import export_jobs, export_timeline, format_comparison, write_csv, write_json
from scheduler.metrics import (
    GROUP_FIELDS, SUMMARY_FIELDS, summarize, summarize_groups, validate_result, workload_summary,
)

ROOT = Path(__file__).resolve().parent
COMPARISON_QUANTA = (1, 2, 5, 10, 20, 50, 100, 200, 500)
DETAIL_QUANTA = (1, 10, 50, 500)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_tests(output: Path) -> dict:
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    process = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False,
    )
    log = output / "logs/test_results.txt"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("Command (argv): " + json.dumps(command) + "\n\n" + process.stdout + process.stderr,
                   encoding="utf-8")
    if process.returncode:
        raise ValueError(f"Tests failed; see {log}. Experiments were not run.")
    return {"command": command, "exit_code": process.returncode, "log": "logs/test_results.txt"}


def quantum_optima(rows: list[dict]) -> dict:
    optima = {}
    for metric in ("avg_waiting_time", "avg_turnaround_time", "avg_response_time"):
        best = min(row[metric] for row in rows)
        optima[metric] = {
            "value": best,
            "quanta": [row["quantum"] for row in rows if math.isclose(row[metric], best, rel_tol=0, abs_tol=1e-9)],
        }
    return optima


def source_fingerprints() -> dict[str, str]:
    sources = [*ROOT.glob("*.py"), *ROOT.glob("scheduler/*.py"), *ROOT.glob("tests/*.py"), *ROOT.glob("tools/*.py"),
               *ROOT.glob("examples/*.csv"), ROOT / "requirements.txt", ROOT / "README.md"]
    return {path.relative_to(ROOT).as_posix(): sha256(path) for path in sorted(sources) if path.is_file()}


def git_revision() -> str | None:
    try:
        process = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                 text=True, timeout=5, check=False)
        return process.stdout.strip() if process.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def write_evidence_index(output: Path, manifest: dict, comparisons: list[dict], groups: list[dict]) -> None:
    fcfs = next(row for row in comparisons if row["algorithm"] == "FCFS")
    rr10 = next(row for row in comparisons if row["quantum"] == 10)
    lines = [
        "# 报告证据索引", "",
        "此文件由实际实验结果生成，提供数字与文件位置，供本人写报告时核对。", "",
        f"- 输入 SHA-256：`{manifest['input']['sha256']}`。",
        f"- 样本数：{manifest['input']['n_jobs']}；所有时间均为数据集时间单位。",
        "- 指标：周转 = 完成 − 到达；等待 = 周转 − 运行；响应 = 首次开始 − 到达。",
        "- P95 使用 `(n−1)×0.95` 位置的线性插值；空分组的指标留空。",
        "- 验证：[测试日志](logs/test_results.txt)、[完整性检查](validation.json)。", "",
        "## 主结果及原始行位置", "",
        "| 配置 | 平均等待 | 平均周转 | 平均响应 | P95 周转 | comparison.csv 行 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for index, row in enumerate(comparisons, start=2):
        label = "FCFS" if row["algorithm"] == "FCFS" else f"RR q={row['quantum']}"
        lines.append(f"| {label} | {row['avg_waiting_time']:.5f} | {row['avg_turnaround_time']:.5f} | "
                     f"{row['avg_response_time']:.5f} | {row['p95_turnaround_time']:.5f} | {index} |")
    lines.extend([
        "", "来源：[comparison.csv](tables/comparison.csv)。终端文本：[comparison.txt](logs/comparison.txt)。", "",
        f"RR q=10 相对 FCFS 的平均等待时间降低 "
        f"{100 * (fcfs['avg_waiting_time'] - rr10['avg_waiting_time']) / fcfs['avg_waiting_time']:.3f}%。",
        "此百分比仅用于本数据上的整体比较。", "",
        "## 扫描最优候选", "",
        f"扫描范围：整数 q=1…{manifest['scan']['max_quantum']}。主分析 q=10 预先固定，扫描最优另行标注。", "",
    ])
    for metric, optimum in manifest["scan"]["optima"].items():
        lines.append(f"- `{metric}`：{optimum['value']:.5f}；q={optimum['quanta']}；"
                     "在 quantum_scan.csv 中，q 的数据位于第 q+1 行。")
    lines.extend([
        "", "来源：[quantum_scan.csv](tables/quantum_scan.csv)。并列候选按绝对误差 1e-9 判断。",
        "这些候选只适用于本数据和已扫描的整数范围。", "",
        "## 按运行时长分组", "",
        "分组：short ≤10；medium 10<运行时间≤50；long >50。分组在所有配置中一致。", "",
        "| 配置 | 分组 | 数量 | 平均周转 | 平均响应 | metrics_by_size.csv 行 |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for index, row in enumerate(groups, start=2):
        if row["algorithm"] == "FCFS" or row["quantum"] == 10:
            label = "FCFS" if row["algorithm"] == "FCFS" else "RR q=10"
            turnaround = "N/A" if row["avg_turnaround_time"] is None else f"{row['avg_turnaround_time']:.5f}"
            response = "N/A" if row["avg_response_time"] is None else f"{row['avg_response_time']:.5f}"
            lines.append(f"| {label} | {row['size_group']} | {row['n_jobs']} | {turnaround} | {response} | {index} |")
    lines.extend([
        "", "来源：[metrics_by_size.csv](tables/metrics_by_size.csv)。", "",
        "## 图表与原始证据", "",
        "运行 `python make_figures.py --input outputs --output outputs/figures` 生成以下图表；有图不代表已取得真实程序运行截图。", "",
        "| 图表 | 数据来源 | 用途 |", "|---|---|---|",
        "| [负载分布](figures/workload_distribution.png) | details/jobs_fcfs.csv | 描述任务时长与分组占比 |",
        "| [时间片敏感性](figures/quantum_sensitivity.png) | tables/quantum_scan.csv、comparison.csv | 分析等待与响应对 q 的变化 |",
        "| [分组周转](figures/turnaround_by_size.png) | tables/metrics_by_size.csv | 比较不同长度任务的得失 |",
        "| [周转 ECDF](figures/turnaround_ecdf.png) | details/jobs_fcfs.csv、jobs_rr_q010.csv | 观察分布与尾部 |",
        "| [边界甘特图](figures/boundary_gantt.png) | demos/boundary_trace.csv | 解释恰好在片尾到达者先于当前任务回队 |", "",
        "- 逐任务明细：[FCFS](details/jobs_fcfs.csv)、[RR q=1](details/jobs_rr_q001.csv)、"
        "[RR q=10](details/jobs_rr_q010.csv)、[RR q=50](details/jobs_rr_q050.csv)、[RR q=500](details/jobs_rr_q500.csv)。",
        "- 全量轨迹：[FCFS](details/timeline_fcfs.csv)、[RR q=10](details/timeline_rr_q010.csv)。",
        "- 数据概况：[workload_summary.csv](tables/workload_summary.csv)。",
        "- 复现参数与本次文件哈希：[manifest.json](manifest.json)。", "",
        "写作时需要本人解释：总体改善是否掩盖长任务变慢、不同指标是否偏好同一个时间片，以及零切换成本假设如何限制结论。", "",
    ])
    (output / "evidence_index.md").write_text("\n".join(lines), encoding="utf-8")


def run(input_path: Path, output: Path, scan_max: int) -> dict:
    started_at = datetime.now(timezone.utc)
    started = perf_counter()
    input_path, output = input_path.resolve(), output.resolve()
    if input_path.is_relative_to(output) or output == ROOT:
        raise ValueError("Output must be a dedicated directory that does not contain the input CSV")
    if scan_max < 1:
        raise ValueError("--scan-max must be positive")
    before_hash = sha256(input_path)
    jobs = load_jobs(input_path)
    print(f"Loaded {len(jobs)} jobs. Running correctness tests...", flush=True)
    test_info = run_tests(output)
    print("Tests PASS. Simulating comparison configurations and integer quantum scan...", flush=True)
    fcfs = simulate_fcfs(jobs)
    validate_result(jobs, fcfs)
    selected = {}
    comparison_rows = [summarize(fcfs)]
    scan_rows = []
    rr_runs = 0
    fcfs_equivalences = []
    # Union avoids re-running the comparison points already covered by the scan.
    all_quanta = sorted(set(range(1, scan_max + 1)) | set(COMPARISON_QUANTA))
    max_runtime = max(job.true_runtime for job in jobs)
    for q in all_quanta:
        result = simulate_rr(jobs, q, capture_timeline=(q == 10))
        validate_result(jobs, result)
        rr_runs += 1
        summary = summarize(result)
        if q in COMPARISON_QUANTA:
            comparison_rows.append(summary)
        if q <= scan_max:
            scan_rows.append(summary)
        if q in DETAIL_QUANTA:
            selected[q] = result
        if q >= max_runtime:
            if result.jobs != fcfs.jobs:
                raise ValueError(f"RR q={q} differs from FCFS despite q >= max runtime")
            fcfs_equivalences.append(q)

    optima = quantum_optima(scan_rows)
    best_q = optima["avg_waiting_time"]["quanta"][0]
    if best_q not in selected:
        # Preserve evidence for one scan optimum without replacing preselected q=10.
        result = simulate_rr(jobs, best_q, capture_timeline=False)
        validate_result(jobs, result)
        selected[best_q] = result
    if best_q not in COMPARISON_QUANTA:
        comparison_rows.append(summarize(selected[best_q]))
    comparison_rows.sort(key=lambda row: -1 if row["quantum"] is None else row["quantum"])
    group_rows = summarize_groups(fcfs)
    for q in sorted(selected):
        group_rows.extend(summarize_groups(selected[q]))

    for name, q in (("boundary", 2), ("idle", 2)):
        demo_jobs = load_jobs(ROOT / "examples" / f"{name}_jobs.csv")
        demo = simulate_rr(demo_jobs, q)
        validate_result(demo_jobs, demo)
        export_timeline(output / "demos" / f"{name}_trace.csv", demo)
    write_csv(output / "tables/workload_summary.csv", workload_summary(jobs), ("metric", "value", "unit_or_note"))
    write_csv(output / "tables/comparison.csv", comparison_rows, SUMMARY_FIELDS)
    write_csv(output / "tables/quantum_scan.csv", scan_rows, SUMMARY_FIELDS)
    write_csv(output / "tables/metrics_by_size.csv", group_rows, GROUP_FIELDS)
    export_jobs(output / "details/jobs_fcfs.csv", fcfs)
    export_timeline(output / "details/timeline_fcfs.csv", fcfs)
    for q, result in sorted(selected.items()):
        export_jobs(output / "details" / f"jobs_rr_q{q:03d}.csv", result)
        if result.timeline is not None:
            export_timeline(output / "details" / f"timeline_rr_q{q:03d}.csv", result)
    console = ("AI3163 | FCFS and Round-Robin | Formal workload comparison\n"
               f"Input: {input_path.name} | Jobs: {len(jobs)} | Context-switch cost: 0\n"
               + format_comparison(comparison_rows) + "\n"
               + f"Time: dataset units | P95: linear interpolation | Checks: PASS\n"
               + f"Integer scan: q=1..{scan_max}; waiting/turnaround optimum: q={optima['avg_waiting_time']['quanta']}\n"
               + f"Response optimum: q={optima['avg_response_time']['quanta']}\n")
    (output / "logs/comparison.txt").write_text(console, encoding="utf-8")
    validation = {
        "status": "PASS", "rr_configurations_checked": rr_runs,
        "invariants": ["input identity and completion", "busy + idle = makespan", "dispatch counts",
                       "nonnegative waiting and response", "average metric identity", "weighted group means"],
        "timeline_audited": ["FCFS", "RR q=10", "boundary demo q=2", "idle demo q=2"],
        "max_runtime": max_runtime, "rr_fcfs_equivalent_quanta": fcfs_equivalences,
        "independent_reference": "30 seeded tiny workloads x 6 quanta; tick-by-tick oracle in tests",
        "tests": test_info,
    }
    write_json(output / "validation.json", validation)
    if sha256(input_path) != before_hash:
        raise ValueError("Input file changed during experiments; rerun with an unchanged input")
    manifest = {
        "schema_version": 1, "started_at_utc": started_at.isoformat(),
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": perf_counter() - started,
        "command_argv": [sys.executable, *sys.argv],
        "input": {"path": str(input_path), "sha256": before_hash, "n_jobs": len(jobs)},
        "assumptions": {"cpus": 1, "io": False, "context_switch_cost": 0, "time_unit": "dataset units",
                        "observation_window": "earliest arrival to final completion; no leading idle period",
                        "rr_boundary": "arrivals <= slice end enter before unfinished job requeue",
                        "arrival_ties": "original CSV order"},
        "comparison_quanta": sorted({row["quantum"] for row in comparison_rows if row["quantum"] is not None}),
        "detail_quanta": sorted(selected), "primary_analysis_quantum": 10,
        "scan": {"min_quantum": 1, "max_quantum": scan_max, "optima": optima,
                 "tie_absolute_tolerance": 1e-9},
        "size_groups": {"short": "runtime <= 10", "medium": "10 < runtime <= 50", "long": "runtime > 50"},
        "percentile_method": "linear interpolation at (n - 1) * p",
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "matplotlib": importlib.metadata.version("matplotlib")
                        if importlib.util.find_spec("matplotlib") else None},
        "git_revision": git_revision(), "source_sha256": source_fingerprints(),
        "validation": "validation.json",
    }
    write_evidence_index(output, manifest, comparison_rows, group_rows)
    # Only files produced by this experiment step; figures have their own manifest.
    generated = [*(output / "tables" / name for name in
                   ("workload_summary.csv", "comparison.csv", "quantum_scan.csv", "metrics_by_size.csv")),
                 output / "details/jobs_fcfs.csv", output / "details/timeline_fcfs.csv",
                 *(output / "details" / f"jobs_rr_q{q:03d}.csv" for q in sorted(selected)),
                 output / "details/timeline_rr_q010.csv",
                 output / "demos/boundary_trace.csv", output / "demos/idle_trace.csv",
                 output / "logs/comparison.txt", output / "logs/test_results.txt",
                 output / "validation.json", output / "evidence_index.md"]
    manifest["artifact_sha256"] = {path.relative_to(output).as_posix(): sha256(path) for path in sorted(generated)}
    write_json(output / "manifest.json", manifest)
    print("\n" + console)
    print(f"Evidence: {output / 'evidence_index.md'}")
    print(f"Completed in {manifest['elapsed_seconds']:.2f}s. Generate figures with make_figures.py.")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("jobs.csv"))
    parser.add_argument("--output", type=Path, default=Path("outputs"))
    parser.add_argument("--scan-max", type=int, default=500, help="Inclusive upper bound of integer quantum scan")
    args = parser.parse_args()
    try:
        run(args.input, args.output, args.scan_max)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
