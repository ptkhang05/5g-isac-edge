"""Append-only simulation history, with bounded-memory CSV/figure exports."""

from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
import zipfile

from edge_server import database
from edge_server.figure_export import _render_lock


def init_history():
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS yard_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
            kind TEXT NOT NULL, sim_time_s REAL NOT NULL, payload TEXT NOT NULL)""")
        conn.commit()


def append_records(run_id, records):
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        conn.executemany(
            "INSERT INTO yard_history (run_id,kind,sim_time_s,payload) VALUES (?,?,?,?)",
            [
                (run_id, kind, stamp, json.dumps(payload, allow_nan=False))
                for kind, stamp, payload in records
            ],
        )
        conn.commit()


def history_end():
    with closing(sqlite3.connect(database.DB_PATH)) as conn:
        if not conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='yard_history'"
        ).fetchone():
            return 0
        return conn.execute("SELECT COALESCE(MAX(id),0) FROM yard_history").fetchone()[
            0
        ]


def records_until(end):
    after = 0
    while after < end:
        with closing(sqlite3.connect(database.DB_PATH)) as conn:
            rows = conn.execute(
                "SELECT id,run_id,kind,sim_time_s,payload FROM yard_history "
                "WHERE id>? AND id<=? ORDER BY id LIMIT 1000",
                (after, end),
            ).fetchall()
        if not rows:
            break
        for id_, run, kind, stamp, payload in rows:
            yield id_, run, kind, stamp, json.loads(payload)
        after = rows[-1][0]


FIELDS = {
    "telemetry": [
        "agv_id",
        "x_m",
        "y_m",
        "heading_rad",
        "speed_mps",
        "battery_pct",
        "loaded",
        "phase",
        "reason",
        "completed",
        "distance_m",
        "energy_pct",
        "wait_s",
        "total_wait_s",
        "isac_enabled",
        "collision",
    ],
    "events": ["sequence", "kind", "agv_id", "detail"],
    "jobs": [
        "agv_id",
        "job_id",
        "pickup",
        "dropoff",
        "started_s",
        "completed_s",
        "cycle_time_s",
    ],
    "config": ["json"],
}


def telemetry_rows(snapshot, enabled):
    for car in snapshot["fleet"]:
        yield dict(
            agv_id=car["id"],
            x_m=car["pos"][0],
            y_m=car["pos"][1],
            **{key: car[key] for key in FIELDS["telemetry"] if key in car},
            isac_enabled=enabled,
            collision=snapshot["collision"],
        )


def add_yard_export(archive_path: Path, directory: Path, end):
    """Include every persisted run at cutoff; sample only charts, never CSV files."""
    from collections import Counter
    from contextlib import ExitStack

    directory = directory / "yard"
    directory.mkdir()
    counts = Counter()
    with ExitStack() as stack:
        writers = {}
        for kind, fields in FIELDS.items():
            file = stack.enter_context(
                (directory / (kind + ".csv")).open("w", encoding="utf-8", newline="")
            )
            writer = csv.DictWriter(
                file,
                fieldnames=["record_id", "run_id", "sim_time_s", *fields],
                extrasaction="ignore",
            )
            writer.writeheader()
            writers[kind] = writer
        for id_, run, kind, stamp, payload in records_until(end):
            if kind not in writers:
                continue
            data = (
                payload
                if kind != "config"
                else dict(json=json.dumps(payload, ensure_ascii=False))
            )
            row = {key: data[key] for key in FIELDS[kind] if key in data}
            writers[kind].writerow(
                dict(record_id=id_, run_id=run, sim_time_s=stamp, **row)
            )
            if kind == "telemetry":
                counts[(run, payload["agv_id"])] += 1
    selected = sorted(counts, key=lambda key: (-counts[key], key))[:12]
    wanted = {
        key: {
            round(i * (counts[key] - 1) / max(1, min(counts[key], 2000) - 1))
            for i in range(min(counts[key], 2000))
        }
        for key in selected
    }
    seen = Counter()
    points = {key: [] for key in selected}
    with (directory / "telemetry.csv").open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            key = row["run_id"], row["agv_id"]
            if key in wanted:
                if seen[key] in wanted[key]:
                    points[key].append(row)
                seen[key] += 1
    with (directory / "plot_data.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "label",
                "record_id",
                "run_id",
                "sim_time_s",
                *FIELDS["telemetry"],
            ],
        )
        writer.writeheader()
        for i, key in enumerate(selected):
            for row in points[key]:
                writer.writerow(dict(label=f"V{i + 1}", **row))
    manifest = dict(
        cutoff_record_id=end,
        telemetry_records=sum(counts.values()),
        telemetry_period_s=1,
        events="Every transition; telemetry sampled once per simulated second",
        max_plotted_series=12,
        max_points_per_series=2000,
        series=[
            dict(
                label=f"V{i + 1}",
                run_id=key[0],
                agv_id=key[1],
                observations=counts[key],
                plotted_points=len(points[key]),
            )
            for i, key in enumerate(selected)
        ],
        scope="Synthetic operations, independent of RF measurements. Parameters in config.csv.",
        closure_policy="Existing occupied route drains before a closure takes effect; future routes avoid it.",
    )
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    with _render_lock:
        _plot(points, selected, directory)
    with zipfile.ZipFile(
        archive_path, "a", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for path in sorted(directory.iterdir()):
            archive.write(path, "yard/" + path.name)


def _plot(points, selected, directory):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    for name, column, label in [
        ("battery", "battery_pct", "Battery (%)"),
        ("speed", "speed_mps", "Speed (m/s)"),
        ("completed_jobs", "completed", "Completed jobs"),
        ("distance", "distance_m", "Distance (m)"),
    ]:
        fig = Figure(figsize=(10, 5), dpi=150)
        FigureCanvasAgg(fig)
        ax = fig.add_subplot()
        for i, key in enumerate(selected):
            group = points[key]
            ax.plot(
                [float(p["sim_time_s"]) for p in group],
                [float(p[column]) for p in group],
                label=f"V{i + 1}",
                linewidth=1,
            )
        if selected:
            ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
        else:
            ax.text(
                0.5,
                0.5,
                "No saved simulation history",
                ha="center",
                transform=ax.transAxes,
            )
        ax.set(
            xlabel="Simulation time within each run (s)",
            ylabel=label,
            title="Synthetic yard — " + label,
        )
        ax.grid(alpha=0.2)
        fig.text(
            0.1,
            0.02,
            "Exact sampled values: yard/plot_data.csv. All persisted observations: yard/telemetry.csv.",
            fontsize=8,
        )
        fig.subplots_adjust(left=0.1, right=0.85, bottom=0.16)
        fig.savefig(directory / (name + ".png"))
        fig.clear()
