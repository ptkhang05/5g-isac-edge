"""Local-only ASGI + ZMQ + WebSocket integration; no radio or physical AGV."""
import asyncio
import csv
import io
import zipfile
import json
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from urllib.request import Request, urlopen
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
import websockets
import zmq
import edge_server.app as app_module
import edge_server.database as database


class TransportContracts(unittest.IsolatedAsyncioTestCase):
    async def test_stop_fallback_watchdog_and_pause_reach_websocket(self):
        with tempfile.TemporaryDirectory() as directory:
            context = zmq.Context()
            publisher = context.socket(zmq.PUB)
            publisher.setsockopt(zmq.LINGER, 0)
            zmq_port = publisher.bind_to_random_port('tcp://127.0.0.1')
            sock = socket.socket()
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
            edge = app_module.EdgeState()
            with patch.object(app_module, 'state', edge), patch.object(database, 'DB_PATH', Path(directory)/'events.db'), \
                 patch.dict('os.environ', {'ZMQ_SUB_ADDR': f'tcp://127.0.0.1:{zmq_port}', 'YARD_SIMULATION': '0'}):
                server = uvicorn.Server(uvicorn.Config(app_module.app, log_level='error', lifespan='on'))
                task = asyncio.create_task(server.serve(sockets=[sock]))
                async def receive_until(ws, predicate):
                    async def receive():
                        while True:
                            data = json.loads(await ws.recv())
                            if predicate(data):
                                return data
                    return await asyncio.wait_for(receive(), 5)
                async def wait_started():
                    while not server.started:
                        await asyncio.sleep(.01)
                try:
                    await asyncio.wait_for(wait_started(), 5)
                    async with websockets.connect(f'ws://127.0.0.1:{port}/ws/telemetry') as ui, \
                               websockets.connect(f'ws://127.0.0.1:{port}/ws/agv/AGV-01') as vehicle:
                        initial = json.loads(await vehicle.recv())
                        self.assertEqual(initial['cmd'], 'EMERGENCY_STOP')
                        await asyncio.sleep(.2)  # PUB/SUB subscription handshake
                        for frame in range(4):
                            await vehicle.send(json.dumps(dict(pos=[1,5], estimated_range_m=10.,
                                radial_velocity_mps=0., timestamp=time.time())))
                            publisher.send_string('isac '+json.dumps(dict(timestamp=time.time(), frame_id=frame,
                                mode='simulation', detections=[dict(range_m=10.2, velocity_mps=0., snr_db=20.)], rd_heatmap_db=[])))
                            await asyncio.sleep(.04)
                        snapshot = await receive_until(ui, lambda d: any(a.get('reason')=='PROXIMITY' for a in d['alerts']))
                        self.assertEqual(next(a for a in snapshot['fleet'] if a['id']=='AGV-01')['status'], 'EMERGENCY_STOP')
                        command = await receive_until(vehicle, lambda d: d.get('reason')=='PROXIMITY')
                        self.assertEqual(command['cmd'], 'EMERGENCY_STOP')
                        stopped = await receive_until(ui, lambda d: any(a.get('reason')=='SENSOR_TIMEOUT' for a in d['alerts']))
                        self.assertEqual(len(stopped['tracks']), 1)
                        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in stopped['fleet']))
                        await app_module.toggle_pause(True)
                        paused = await receive_until(ui, lambda d: d['paused'])
                        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in paused['fleet']))

                        def post(path):
                            with urlopen(Request(f'http://127.0.0.1:{port}{path}', method='POST'), timeout=3) as response:
                                return json.load(response)
                        await asyncio.to_thread(post, '/api/sim/pause?paused=false')
                        await asyncio.to_thread(post, '/api/sim/speed?step_interval=1')
                        result = await asyncio.to_thread(post, '/api/isac/toggle?enabled=false')
                        self.assertFalse(result['isac_enabled'])
                        before = list(edge.gateway.fleet['AGV-02']['pos'])
                        publisher.send_string('isac '+json.dumps(dict(timestamp=time.time(), frame_id=20,
                            mode='simulation', detections=[], rd_heatmap_db=[], simulation_obstacles=[])))
                        fallback = await receive_until(ui, lambda d: d.get('frame_id')==20 and not d['isac_enabled'])
                        vehicle_two = next(a for a in fallback['fleet'] if a['id']=='AGV-02')
                        self.assertNotEqual(vehicle_two['pos'], before)
                        self.assertEqual(vehicle_two['status'], 'MOVING')
                        self.assertEqual(fallback['tracks'], [])
                        self.assertEqual(fallback['dynamic_obstacles'], [])
                        self.assertEqual(fallback['rd_heatmap_db'], [])
                        await asyncio.to_thread(post, '/api/sim/pause?paused=true')
                        paused_off = await receive_until(ui, lambda d: d['paused'] and not d['isac_enabled'])
                        self.assertTrue(all(a['status']=='EMERGENCY_STOP' for a in paused_off['fleet']))
                        def download_csv():
                            with urlopen(f'http://127.0.0.1:{port}/api/logs/export.csv', timeout=3) as response:
                                self.assertIn('attachment;', response.headers['Content-Disposition'])
                                return response.read().decode('utf-8-sig')
                        contents = await asyncio.to_thread(download_csv)
                        archived = [r for r in csv.DictReader(io.StringIO(contents)) if r['SECTION']=='GNN_TRACK']
                        self.assertEqual(len(archived), 4)
                        self.assertEqual([r['FRAME_OR_AGV'] for r in archived], ['FRAME_0','FRAME_1','FRAME_2','FRAME_3'])
                        def download_zip():
                            with urlopen(f'http://127.0.0.1:{port}/api/logs/export.zip',timeout=15) as response:
                                self.assertEqual(response.headers.get_content_type(),'application/zip')
                                return response.read()
                        bundle=await asyncio.to_thread(download_zip)
                        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
                            self.assertEqual(json.loads(archive.read('manifest.json'))['track_observations'],4)
                            self.assertTrue(archive.read('figures/range.png').startswith(b'\x89PNG'))
                finally:
                    server.should_exit = True
                    await asyncio.wait_for(task, 5)
                    publisher.close()
                    context.term()
