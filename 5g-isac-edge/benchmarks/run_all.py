"""Chay toan bo 4 kich ban benchmark (Phan 4) cho 5g-isac-edge."""
from bench_phy import run_phy_benchmark
from bench_tracker import run_tracker_benchmark
from bench_mapf_safety import run_mapf_benchmark, run_safety_benchmark


if __name__ == "__main__":
    run_phy_benchmark(trials=15)
    print()
    run_tracker_benchmark(frames=100)
    print()
    run_mapf_benchmark()
    run_safety_benchmark()
