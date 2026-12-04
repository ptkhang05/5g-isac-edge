"""Synthetic mode has independent control and persistent reproducible exports."""

import csv
import asyncio
from contextlib import suppress
import io
import json
from pathlib import Path
import sys
import tempfile
import sqlite3
import time
import unittest
from unittest.mock import AsyncMock, patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edge_server.app as server
from edge_server import database, yard_history
from edge_server.yard_simulation import YardSimulation


class YardIntegration(unittest.IsolatedAsyncioTestCase):
    async def test_collision_is_flushed_before_next_telemetry_second(self):
        task = asyncio.create_task(server.yard_loop())
        try:
            await asyncio.sleep(0.15)
            car = self.edge.yard.vehicles["AGV-01"]
            self.edge.yard.set_obstacle("overlap", car.x, car.y)
            await asyncio.sleep(0.15)
            self.assertTrue(self.edge.yard.crashed)
            self.assertEqual(self.edge.yard.pending_events, [])
            events = [
                r[4]
                for r in yard_history.records_until(yard_history.history_end())
                if r[2] == "events"
            ]
            self.assertTrue(any(e["kind"] == "COLLISION" for e in events))
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def test_zip_request_flushes_paused_transition_before_cutoff(self):
        self.edge.paused = True
        self.edge.yard.event("LANE_CLOSURE", detail="test")
        with patch.object(server, "export_logs_with_figures", return_value="archive"):
            self.assertEqual(await server.download_logs_with_figures(), "archive")
        self.assertEqual(self.edge.yard.pending_events, [])
        self.assertTrue(
            any(
                r[2] == "events" and r[4]["kind"] == "LANE_CLOSURE"
                for r in yard_history.records_until(yard_history.history_end())
            )
        )

    async def test_runtime_clock_runs_without_rf_and_pause_is_exact(self):
        task = asyncio.create_task(server.yard_loop())
        try:
            await asyncio.sleep(0.15)
            self.assertGreater(self.edge.yard.time, 0)
            await server.toggle_pause(True)
            before = self.edge.yard.snapshot()
            await asyncio.sleep(0.15)
            self.assertEqual(before, self.edge.yard.snapshot())
            await server.toggle_isac(False)
            await server.toggle_pause(False)
            await asyncio.sleep(0.15)
            self.assertGreater(self.edge.yard.time, before["sim_time_s"])
            self.assertFalse(self.edge.yard.enabled)
            self.assertEqual(self.edge.latest_snapshot["mode"], "synthetic-yard")
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def test_failed_storage_keeps_transition_buffer_for_retry(self):
        self.edge.yard.tick()
        before = list(self.edge.yard.pending_events)
        with patch.object(
            server,
            "append_records",
            side_effect=sqlite3.OperationalError("disk unavailable"),
        ):
            with self.assertRaises(sqlite3.Error):
                await server.persist_yard()
        self.assertEqual(before, self.edge.yard.pending_events)
        await server.persist_yard()
        self.assertEqual(self.edge.yard.pending_events, [])

    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(
            database, "DB_PATH", Path(self.directory.name) / "test.db"
        )
        self.db_patch.start()
        database.init_db()
        yard_history.init_history()
        self.edge = server.EdgeState()
        self.edge.yard = YardSimulation(obstacles=False)
        self.state_patch = patch.object(server, "state", self.edge)
        self.state_patch.start()
        self.edge.controller.update = AsyncMock()
        self.edge.controller.stop_all = AsyncMock()

    async def asyncTearDown(self):
        self.state_patch.stop()
        self.db_patch.stop()
        self.directory.cleanup()

    async def test_radio_never_moves_yard_or_fabricates_2d_obstacles(self):
        before = self.edge.yard.snapshot()
        for i in range(4):
            await server.process_isac_frame(
                dict(
                    timestamp=time.time(),
                    frame_id=i,
                    mode="simulation",
                    detections=[dict(range_m=20.0, velocity_mps=-1.0, snr_db=30.0)],
                    rd_heatmap_db=[],
                ),
                i,
            )
        self.assertEqual(before, self.edge.yard.snapshot())
        self.edge.controller.update.assert_not_awaited()
        self.assertTrue(self.edge.rf_snapshot["tracks"])
        await server.publish_yard_snapshot()
        self.assertEqual(self.edge.latest_snapshot["dynamic_obstacles"], [])
        self.assertEqual(self.edge.latest_snapshot["fleet"], before["fleet"])

    async def test_rf_timeout_does_not_stop_synthetic_world_and_pause_freezes_it(self):
        self.edge.last_frame_monotonic = time.monotonic() - 10
        await server.check_sensor_timeout()
        self.assertEqual(self.edge.rf_status, "RF_TIMEOUT")
        self.edge.controller.stop_all.assert_not_awaited()
        self.edge.yard.tick()
        self.assertGreater(self.edge.yard.time, 0)
        await server.toggle_pause(True)
        before = self.edge.yard.snapshot()
        self.edge.yard.tick(paused=self.edge.paused)
        self.assertEqual(before, self.edge.yard.snapshot())

    async def test_hardware_connections_are_rejected_in_synthetic_mode(self):
        ws = AsyncMock()
        await server.ws_agv(ws, "AGV-01")
        ws.close.assert_awaited_once()
        ws.accept.assert_not_awaited()

    async def test_full_history_cutoff_and_figure_values_match_included_csv(self):
        yard_history.append_records("old-run", [("config", 0.0, self.edge.yard.config)])
        await server.persist_yard()
        for _ in range(40):
            self.edge.yard.tick()
        await server.persist_yard()
        cutoff = yard_history.history_end()
        yard_history.append_records("after-cutoff", [("config", 0.0, {})])
        archive = Path(self.directory.name) / "export.zip"
        with zipfile.ZipFile(archive, "w"):
            pass
        yard_history.add_yard_export(archive, Path(self.directory.name), cutoff)
        with zipfile.ZipFile(archive) as z:
            rows = list(
                csv.DictReader(io.StringIO(z.read("yard/telemetry.csv").decode()))
            )
            plotted = list(
                csv.DictReader(io.StringIO(z.read("yard/plot_data.csv").decode()))
            )
            configs = list(
                csv.DictReader(io.StringIO(z.read("yard/config.csv").decode()))
            )
            self.assertEqual(len(rows), 4)
            self.assertEqual(configs[0]["run_id"], "old-run")
            self.assertNotIn("after-cutoff", {row["run_id"] for row in configs})
            full = {row["record_id"]: row for row in rows}
            for row in plotted:
                label = row.pop("label")
                self.assertTrue(label)
                self.assertEqual(row, full[row["record_id"]])
            for name in ("battery", "speed", "distance", "completed_jobs"):
                self.assertTrue(z.read("yard/" + name + ".png").startswith(b"\x89PNG"))
            manifest = json.loads(z.read("yard/manifest.json"))
            self.assertEqual(manifest["cutoff_record_id"], cutoff)

    async def test_closure_validates_directed_lane_and_reopens(self):
        edge = next(iter(self.edge.yard.map.roads))["id"]
        await server.set_yard_lane(edge, True)
        self.assertIn(edge, self.edge.yard.snapshot()["closed_lanes"])
        await server.set_yard_lane(edge, False)
        self.assertNotIn(edge, self.edge.yard.snapshot()["closed_lanes"])
