"""Deterministic, single-CPU FCFS and Round-Robin simulation."""

from .algorithms import simulate_fcfs, simulate_rr
from .loader import load_jobs

__all__ = ["load_jobs", "simulate_fcfs", "simulate_rr"]

