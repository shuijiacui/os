"""Single-run command-line entry point for demonstrations and inspection."""

import argparse                # Used for parsing command-line parameters
from pathlib import Path
from scheduler import load_jobs, simulate_fcfs, simulate_rr
from scheduler.export import export_jobs, export_timeline, format_comparison
from scheduler.metrics import summarize, validate_result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("jobs.csv"))
    parser.add_argument("--algorithm", choices=("fcfs", "rr"), required=True)
    parser.add_argument("--quantum", type=int, help="Positive integer time quantum, required for RR")
    parser.add_argument("--output", type=Path, help="Optional directory for jobs.csv and timeline.csv")
    parser.add_argument("--trace", action="store_true", help="Print execution segments (small examples recommended)")
    args = parser.parse_args()
    if args.algorithm == "rr" and (args.quantum is None or args.quantum <= 0):
        parser.error("--algorithm rr requires --quantum with a positive integer")
    if args.algorithm == "fcfs" and args.quantum is not None:
        parser.error("--quantum applies only to RR")
    try:
        jobs = load_jobs(args.input)
        result = simulate_fcfs(jobs) if args.algorithm == "fcfs" else simulate_rr(jobs, args.quantum)
        validate_result(jobs, result)
        print("AI3163 | Single-CPU Scheduling Simulation")
        print(f"Input: {args.input.name} | Time: dataset units | Context-switch cost: 0")
        print(format_comparison([summarize(result)]))
        print(f"Observation: {result.start_time} -> {result.end_time} | "
              f"Busy: {result.busy_time} | Idle: {result.idle_time} | Checks: PASS")
        if args.trace:
            print("\nExecution trace (arrivals at slice end enter before requeue):")
            for segment in result.timeline:
                print(f"  {segment.start_time:>6} -> {segment.end_time:<6} "
                      f"{segment.job_id or 'IDLE':<10} remaining={segment.remaining_after}")
        if args.output:
            export_jobs(args.output / "jobs.csv", result)
            export_timeline(args.output / "timeline.csv", result)
            print(f"Details: {args.output}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
