"""Persist observations independently of the dashboard's bounded history."""
import csv
from contextlib import closing
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
import unittest
import zipfile
import json
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import edge_server.app as server
import edge_server.database as database


def observation(track_id=1):
    return dict(track_id=track_id, range_m=12., velocity_mps=-1., snr_db=20.,
                confirmed=True, age_s=.01, measurement_age_s=.01)


class TrackHistoryContracts(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, 'DB_PATH', Path(self.directory.name)/'history.db')
        self.db_patch.start()
        database.init_db()
        self.edge = server.EdgeState()
        self.edge.gateway.send_command = AsyncMock()
        self.state_patch = patch.object(server, 'state', self.edge)
        self.state_patch.start()

    async def asyncTearDown(self):
        self.state_patch.stop()
        self.db_patch.stop()
        self.directory.cleanup()

    async def exported_rows(self):
        response = server.export_logs_csv()
        chunks = [chunk async for chunk in response.body_iterator]
        contents = ''.join(chunk.decode('utf-8') if isinstance(chunk, bytes) else chunk for chunk in chunks)
        self.assertIn('attachment;', response.headers['content-disposition'])
        return list(csv.DictReader(io.StringIO(contents.lstrip('\ufeff'))))

    async def test_export_exceeds_display_limit_and_is_bounded_at_download_start(self):
        for frame_id in range(1205):
            database.log_track_observations('run-1', 0, frame_id, 1000.+frame_id, True, [observation()])
        response = server.export_logs_csv()
        database.log_track_observations('run-1', 0, 1205, 2205., True, [observation()])
        chunks = [chunk async for chunk in response.body_iterator]
        rows = list(csv.DictReader(io.StringIO(''.join(chunks).lstrip('\ufeff'))))
        tracks = [r for r in rows if r['SECTION']=='GNN_TRACK']
        self.assertEqual(len(tracks), 1205)
        self.assertEqual(tracks[0]['FRAME_OR_AGV'], 'FRAME_0')
        self.assertEqual(tracks[-1]['FRAME_OR_AGV'], 'FRAME_1204')
        self.assertEqual(tracks[0]['TIMESTAMP'], '1970-01-01T00:16:40+00:00')
        self.assertEqual(tracks[0]['ISAC_ENABLED'], 'true')

    async def test_history_survives_backend_restart_and_reused_track_ids_are_identifiable(self):
        database.log_track_observations('first-server', 0, 0, 1000., True, [observation()])
        database.log_track_observations('first-server', 1, 1, 1001., True, [observation()])
        self.edge = server.EdgeState()
        server.state = self.edge
        database.init_db()
        database.log_track_observations('second-server', 0, 0, 1002., True, [observation()])
        tracks = [r for r in await self.exported_rows() if r['SECTION']=='GNN_TRACK']
        self.assertEqual([r['SESSION_ID'] for r in tracks], ['first-server','first-server','second-server'])
        self.assertEqual([r['TRACKER_GENERATION'] for r in tracks], ['0','1','0'])

    async def test_only_new_processed_frames_are_archived_without_a_dashboard(self):
        for frame_id in range(3):
            await server.process_isac_frame(dict(timestamp=time.time(), frame_id=frame_id,
                mode='simulation', detections=[dict(range_m=10., velocity_mps=0., snr_db=20.)]), 1)
        await server.stop_and_publish('SENSOR_TIMEOUT')
        await server.stop_and_publish('SENSOR_TIMEOUT')
        tracks = [r for r in await self.exported_rows() if r['SECTION']=='GNN_TRACK']
        self.assertEqual(len(tracks), 3)
        self.assertEqual([r['FRAME_OR_AGV'] for r in tracks], ['FRAME_0','FRAME_1','FRAME_2'])
        await server.toggle_isac(False)
        await server.process_isac_frame(dict(timestamp=time.time(), frame_id=3,
            mode='simulation', detections=[], simulation_obstacles=[]), 1)
        self.assertEqual(len([r for r in await self.exported_rows() if r['SECTION']=='GNN_TRACK']), 3)

    async def test_csv_retains_kpi_and_recent_events_and_escapes_details(self):
        database.log_safety_event('AGV-01', 'EMERGENCY_STOP', False, None, None, 'note,"quoted"\nnext line')
        self.edge.latest_snapshot = dict(frame_id=0)
        rows = await self.exported_rows()
        self.assertEqual(rows[0]['SECTION'], 'KPI_SUMMARY')
        event = next(r for r in rows if r['SECTION']=='SAFETY_EVENT')
        self.assertEqual(event['SNR_OR_DETAIL'], 'note,"quoted"\nnext line')
        self.assertEqual(event['ISAC_ENABLED'], 'false')
        self.assertEqual(event['RANGE_OR_DIST_M'], '')

    async def test_migration_preserves_existing_safety_events(self):
        database.log_safety_event('AGV-01','STOP',True,1.,None,'existing')
        with closing(sqlite3.connect(database.DB_PATH)) as conn:
            conn.execute('DROP TABLE track_observations')
            conn.commit()
        database.init_db()
        rows = await self.exported_rows()
        self.assertTrue(any(r['SECTION']=='SAFETY_EVENT' and r['SNR_OR_DETAIL']=='existing' for r in rows))

    async def test_zip_snapshot_and_temporary_export_are_cleaned_after_response(self):
        database.log_track_observations('run',0,0,1000.,True,[observation()])
        response=server.export_logs_with_figures()
        path=Path(response.path)
        try:
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(json.loads(archive.read('manifest.json'))['track_observations'],1)
        finally:
            await response.background()
        self.assertFalse(path.parent.exists())

    async def test_storage_failure_stops_frame_instead_of_silently_losing_history(self):
        before = {i:list(a['pos']) for i,a in self.edge.gateway.fleet.items()}
        with patch.object(server, 'log_track_observations', side_effect=sqlite3.OperationalError('disk unavailable')):
            await server.process_isac_frame(dict(timestamp=time.time(),frame_id=0,mode='simulation',
                detections=[dict(range_m=10.,velocity_mps=0.,snr_db=20.)]),0)
        self.assertTrue(all(a['stop_reason']=='TRACK_STORAGE_FAILED' for a in self.edge.gateway.fleet.values()))
        self.assertEqual(before, {i:a['pos'] for i,a in self.edge.gateway.fleet.items()})
