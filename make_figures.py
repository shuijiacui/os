"""Render report figures from verified experiment CSVs, without re-simulation."""

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path: Path, required: set[str]) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f"Missing required fields in {path}")
        rows = list(reader)
    if not rows:
        raise ValueError(f"No data in {path}")
    return rows


def make_figures(input_dir: Path, output_dir: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter, ScalarFormatter, StrMethodFormatter

    input_dir, output_dir = input_dir.resolve(), output_dir.resolve()
    manifest_path = input_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_names = (
        "tables/comparison.csv", "tables/quantum_scan.csv", "tables/metrics_by_size.csv",
        "details/jobs_fcfs.csv", "details/jobs_rr_q010.csv", "demos/boundary_trace.csv",
    )
    for name in source_names:
        if digest(input_dir / name) != manifest["artifact_sha256"].get(name):
            raise ValueError(f"Input artifact differs from experiment manifest: {name}; rerun experiments")
    comparisons = read_rows(input_dir / source_names[0], {"algorithm", "avg_waiting_time", "avg_response_time"})
    scan = read_rows(input_dir / source_names[1], {"quantum", "avg_waiting_time", "avg_response_time"})
    groups = read_rows(input_dir / source_names[2], {"algorithm", "quantum", "size_group", "n_jobs", "avg_turnaround_time"})
    fcfs_jobs = read_rows(input_dir / source_names[3], {"true_runtime", "turnaround_time", "size_group"})
    rr_jobs = read_rows(input_dir / source_names[4], {"turnaround_time"})
    boundary = read_rows(input_dir / source_names[5], {"job_id", "start_time", "end_time", "is_idle"})
    fcfs = next(row for row in comparisons if row["algorithm"] == "FCFS")
    rr10 = next(row for row in comparisons if row["algorithm"] == "RR" and row["quantum"] == "10")
    n = len(fcfs_jobs)
    if len(rr_jobs) != n or n != manifest["input"]["n_jobs"]:
        raise ValueError("Sample sizes do not match experiment manifest")

    blue, teal, coral = "#365878", "#247B78", "#C46A4B"
    ink, muted, grid = "#233448", "#64758A", "#DEE5EB"
    colors = {"short": teal, "medium": blue, "long": coral}
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.titlesize": 12,
        "axes.labelsize": 10, "axes.labelcolor": ink, "text.color": ink,
        "xtick.color": muted, "ytick.color": muted, "axes.edgecolor": grid,
        "axes.spines.top": False, "axes.spines.right": False,
        "figure.facecolor": "white", "axes.facecolor": "white",
        "grid.color": grid, "grid.alpha": 0.7, "grid.linewidth": 0.7,
        "legend.frameon": False, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white",
    })
    output_dir.mkdir(parents=True, exist_ok=True)
    names = []

    def heading(fig, title, subtitle):
        fig.suptitle(title, x=0.08, y=0.985, ha="left", fontsize=17, fontweight="bold")
        fig.text(0.08, 0.91, subtitle, fontsize=10, color=muted)

    def finish(fig, name):
        fig.text(0.08, 0.025, "AI3163  |  single CPU  |  no I/O  |  zero context-switch cost",
                 fontsize=8, color=muted)
        for extension in ("png", "pdf"):
            fig.savefig(output_dir / f"{name}.{extension}", dpi=200, bbox_inches="tight", pad_inches=0.18)
        plt.close(fig)
        names.append(name)

    # 1. Workload: the histogram uses equal-width bins; grouping is explicit.
    runtimes = [int(row["true_runtime"]) for row in fcfs_jobs]
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.2))
    fig.subplots_adjust(top=0.77, bottom=0.19, left=0.08, right=0.97, wspace=0.28)
    heading(fig, "Runtime distribution and workload composition",
            f"n = {n:,}  |  mean runtime = {sum(runtimes)/n:.4f}  |  total CPU demand = {sum(runtimes):,} time units")
    ax = axes[0]
    ax.hist(runtimes, bins=50, range=(0, max(runtimes) + 2), color=blue, edgecolor="white", linewidth=0.6)
    ax.set(title="Runtime distribution (50 equal-width bins)", xlabel="Runtime (dataset time units)", ylabel="Jobs")
    ax.set_axisbelow(True)
    ax.grid(axis="y")
    keys = ("short", "medium", "long")
    counts = [sum(row["size_group"] == key for row in fcfs_jobs) for key in keys]
    ax = axes[1]
    bars = ax.bar(range(3), counts, width=0.6, color=[colors[key] for key in keys])
    ax.set_xticks(range(3), ["Short\nruntime ≤ 10", "Medium\n10 < runtime ≤ 50", "Long\nruntime > 50"])
    ax.set(title="Fixed groups used for every scheduler", ylabel="Jobs", ylim=(0, max(counts) * 1.23))
    ax.set_axisbelow(True)
    ax.grid(axis="y")
    for bar, count in zip(bars, counts):
        ax.annotate(f"{count:,}  ({count/n:.0%})", (bar.get_x()+bar.get_width()/2, count),
                    xytext=(0, 6), textcoords="offset points", ha="center", fontsize=11, fontweight="bold")
    finish(fig, "workload_distribution")

    # 2. Full integer scan on a log q-axis, so small-q behavior remains visible.
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.3))
    fig.subplots_adjust(top=0.77, bottom=0.19, left=0.08, right=0.97, wspace=0.3)
    max_q = max(int(row["quantum"]) for row in scan)
    heading(fig, "A time quantum changes waiting and first response",
            f"Integer scan: q = 1–{max_q}  |  n = {n:,}  |  q = 10 is the preselected analysis configuration")
    quanta = [int(row["quantum"]) for row in scan]
    for ax, metric, label in zip(axes, ("avg_waiting_time", "avg_response_time"), ("Average waiting", "Average response")):
        values = [float(row[metric]) for row in scan]
        ax.plot(quanta, values, color=teal, linewidth=2.2, label="RR")
        ax.axhline(float(fcfs[metric]), color=blue, linewidth=1.5, linestyle="--", label="FCFS")
        ax.axvline(10, color=coral, linewidth=1.1, linestyle=":", label="q = 10")
        best = manifest["scan"]["optima"][metric]
        ax.scatter(best["quanta"], [best["value"]] * len(best["quanta"]), color=coral, zorder=5, s=35)
        ax.set(title=f"{label}: best tested q = {best['quanta'][0]}",
               xlabel="Time quantum q (dataset time units; log scale)", ylabel=f"{label} (dataset time units)")
        ax.set_xscale("log")
        ticks = [q for q in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if q <= max_q]
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_xlim(0.85, max(12, max_q * 1.12))
        ax.set_ylim(bottom=0)
        ax.set_axisbelow(True)
        ax.grid(axis="y")
        ax.legend(loc="lower right", fontsize=9)
    finish(fig, "quantum_sensitivity")

    # 3. Group means expose the long-job cost hidden by the overall average.
    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    fig.subplots_adjust(top=0.76, bottom=0.19, left=0.1, right=0.97)
    heading(fig, "Turnaround differs across runtime groups",
            f"FCFS vs RR q = 10  |  n = {n:,}  |  group membership depends only on original runtime")
    fcfs_groups = {row["size_group"]: row for row in groups if row["algorithm"] == "FCFS"}
    rr_groups = {row["size_group"]: row for row in groups if row["algorithm"] == "RR" and row["quantum"] == "10"}
    present = [key for key in keys if int(fcfs_groups[key]["n_jobs"]) > 0]
    for offset, group_rows, color, label in ((-0.18, fcfs_groups, blue, "FCFS"), (0.18, rr_groups, coral, "RR q = 10")):
        vals = [float(group_rows[key]["avg_turnaround_time"]) for key in present]
        bars = ax.bar([i+offset for i in range(len(present))], vals, width=0.32, color=color, label=label)
        ax.bar_label(bars, labels=[f"{v:,.1f}" for v in vals], padding=5, fontsize=10)
    ax.set_xticks(range(len(present)), [f"{key.title()}\nn = {int(fcfs_groups[key]['n_jobs']):,}" for key in present])
    ax.set_ylabel("Average turnaround (dataset time units)")
    ax.set_ylim(0, max(float(row["avg_turnaround_time"]) for row in [*fcfs_groups.values(), *rr_groups.values()]
                       if row["avg_turnaround_time"]) * 1.24)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_axisbelow(True)
    ax.grid(axis="y")
    ax.legend(loc="upper left")
    finish(fig, "turnaround_by_size")

    # 4. ECDF uses every completed job; P95 comes from the same summary CSV.
    fig, ax = plt.subplots(figsize=(10.5, 5.5))
    fig.subplots_adjust(top=0.77, bottom=0.19, left=0.1, right=0.97)
    heading(fig, "Compare the center and tail of turnaround",
            f"Empirical CDF of {n:,} jobs per scheduler  |  preselected RR q = 10  |  P95 uses linear interpolation")
    for data, summary, color, label in ((fcfs_jobs, fcfs, blue, "FCFS"), (rr_jobs, rr10, coral, "RR q = 10")):
        values = sorted(int(row["turnaround_time"]) for row in data)
        ax.step([0, *values], [0, *[(i+1)/len(values) for i in range(len(values))]], where="post",
                color=color, linewidth=2, label=f"{label}  |  mean {float(summary['avg_turnaround_time']):,.1f}, P95 {float(summary['p95_turnaround_time']):,.1f}")
        ax.scatter([float(summary["p95_turnaround_time"])], [0.95], color=color, s=36, zorder=5)
    ax.axhline(0.95, color=muted, linewidth=1, linestyle=":")
    ax.set(xlabel="Turnaround (dataset time units)", ylabel="Cumulative fraction of jobs", ylim=(0, 1.04), xlim=(0, None))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.grid()
    ax.legend(loc="lower right", fontsize=9)
    finish(fig, "turnaround_ecdf")

    # 5. A small mechanism example is readable; the full 800-job trace is a CSV.
    fig, ax = plt.subplots(figsize=(10.5, 4.3))
    fig.subplots_adjust(top=0.70, bottom=0.23, left=0.1, right=0.96)
    heading(fig, "Slice-end arrivals enter before the unfinished job",
            "Synthetic correctness example  |  RR q = 2  |  A: arrival 0, runtime 4  |  B: arrival 2, runtime 1")
    for row in boundary:
        start, end = int(row["start_time"]), int(row["end_time"])
        color = blue if row["job_id"] == "A" else coral
        ax.barh(0.6, end-start, left=start, height=0.48, color=color, edgecolor="white", linewidth=2)
        ax.text((start+end)/2, 0.6, row["job_id"], color="white", fontsize=14, fontweight="bold", ha="center", va="center")
    ax.annotate("B arrives exactly at t = 2\nReady queue becomes [B, A]", xy=(2, 0.87), xytext=(2.7, 1.42),
                ha="center", va="center", fontsize=11, arrowprops={"arrowstyle": "->", "color": muted, "lw": 1.4})
    ax.set(xlim=(-0.05, 5.05), ylim=(0, 1.9), xlabel="Simulation time (dataset time units)")
    ax.set_xticks(range(6))
    ax.set_yticks([0.6], ["CPU"])
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.text(0.5, -0.37, "Execution: A 0–2  →  B 2–3  →  A 3–5", transform=ax.transAxes,
            ha="center", color=muted, fontsize=11)
    finish(fig, "boundary_gantt")

    figure_manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(), "matplotlib": matplotlib.__version__,
        "experiment_manifest_sha256": digest(manifest_path),
        "input_sha256": {name: digest(input_dir/name) for name in source_names},
        "figure_sha256": {f"{name}.{ext}": digest(output_dir/f"{name}.{ext}")
                          for name in names for ext in ("png", "pdf")},
        "note": "Generated from experiment CSVs; these figures are not terminal screenshots.",
    }
    (output_dir / "manifest.json").write_text(json.dumps(figure_manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(names)} figures as PNG + PDF in {output_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("outputs"))
    parser.add_argument("--output", type=Path, default=Path("outputs/figures"))
    args = parser.parse_args()
    try:
        make_figures(args.input, args.output)
    except ImportError as error:
        parser.exit(1, f"Missing plotting dependency: {error}. Run python -m pip install -r requirements.txt\n")
    except (OSError, ValueError, KeyError, StopIteration) as error:
        parser.exit(1, f"Error: invalid or missing experiment evidence: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
