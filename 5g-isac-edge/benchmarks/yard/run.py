"""Reproduce synthetic operations across paired seeds and sensing modes."""

import argparse
import csv
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from edge_server.yard_simulation import YardSimulation
from edge_server.yard_history import FIELDS, telemetry_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--duration",
        type=float,
        default=1200,
        help="Simulation seconds per seed and mode",
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--output", type=Path, default=Path("results/yard"))
    parser.add_argument("--no-obstacles", action="store_true")
    parser.add_argument("--layout-scale", type=float, choices=[0.75, 1.0], default=0.75)
    args = parser.parse_args()
    if not math.isfinite(args.duration) or args.duration <= 0:
        parser.error("--duration must be finite and positive")
    args.output.mkdir(parents=True, exist_ok=True)
    summaries = []
    for seed in args.seeds:
        for mode in ("wide", "local"):
            world = YardSimulation(
                seed=seed,
                obstacles=not args.no_obstacles,
                layout_scale=args.layout_scale,
            )
            run_id = f"seed{seed}_{mode}"
            directory = args.output / run_id
            directory.mkdir(exist_ok=True)
            with (directory / "telemetry.csv").open(
                "w", encoding="utf-8", newline=""
            ) as file:
                writer = csv.DictWriter(
                    file, fieldnames=["sim_time_s", *FIELDS["telemetry"]]
                )
                writer.writeheader()
                for step in range(math.ceil(args.duration / world.dt)):
                    world.tick(enabled=mode == "wide")
                    if step % 20 == 0 or world.crashed:
                        snapshot = world.snapshot()
                        for row in telemetry_rows(snapshot, mode == "wide"):
                            writer.writerow(dict(sim_time_s=world.time, **row))
                    if world.crashed:
                        break
            (directory / "config.json").write_text(
                json.dumps(world.config, indent=2), encoding="utf-8"
            )
            (directory / "events.json").write_text(
                json.dumps(world.pending_events, indent=2), encoding="utf-8"
            )
            (directory / "jobs.json").write_text(
                json.dumps(list(world.jobs), indent=2), encoding="utf-8"
            )
            jobs = list(world.jobs)
            result = dict(
                seed=seed,
                mode=mode,
                simulated_s=world.time,
                requested_s=args.duration,
                halted=world.crashed,
                halt_reason=world.halt_reason,
                completed_jobs=world.completed,
                completed_per_vehicle={
                    v.id: v.completed for v in world.vehicles.values()
                },
                jobs_per_hour=world.completed * 3600 / max(world.time, world.dt),
                mean_cycle_s=sum(j["cycle_time_s"] for j in jobs) / len(jobs)
                if jobs
                else None,
                distance_m=sum(v.distance for v in world.vehicles.values()),
                traffic_wait_s=sum(v.total_wait for v in world.vehicles.values()),
                consumed_battery_pct=sum(v.energy for v in world.vehicles.values()),
                charging_visits=sum(
                    e["kind"] == "CHARGING" for e in world.pending_events
                ),
            )
            summaries.append(result)
            print(json.dumps(result), flush=True)
    (args.output / "summary.json").write_text(
        json.dumps(
            dict(
                scope="Synthetic software comparison only; no measured 5G or calibrated terminal claims",
                paired_seeds=args.seeds,
                runs=summaries,
            ),
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
