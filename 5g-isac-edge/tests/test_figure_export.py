"""Figures must use the CSV snapshot, retain identity and disclose plot limits."""
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_server.figure_export import build_figure_archive


class FigureExportContracts(unittest.TestCase):
    def csv_chunks(self, rows):
        stream = io.StringIO(newline='')
        writer = csv.DictWriter(stream, fieldnames=['SECTION','TIMESTAMP','TYPE_OR_TRACK_ID',
            'SESSION_ID','TRACKER_GENERATION','RANGE_OR_DIST_M','VEL_OR_TTC','SNR_OR_DETAIL'])
        writer.writeheader()
        writer.writerows(rows)
        return ['\ufeff'+stream.getvalue()]

    def row(self, session, index, **fields):
        return dict(SECTION='GNN_TRACK', TIMESTAMP=f'2026-12-04T00:00:{index:02d}+00:00',
            TYPE_OR_TRACK_ID='Track#1(CONFIRMED)', SESSION_ID=session, TRACKER_GENERATION='0',
            RANGE_OR_DIST_M=str(10+index), VEL_OR_TTC='-1', SNR_OR_DETAIL='20dB', **fields)

    def test_archive_uses_exact_csv_and_keeps_sessions_separate(self):
        chunks = self.csv_chunks([self.row('first',0),self.row('first',1),self.row('second',0)])
        with tempfile.TemporaryDirectory() as directory:
            path = build_figure_archive(chunks, Path(directory))
            with zipfile.ZipFile(path) as archive:
                self.assertEqual(archive.read('logs.csv').decode('utf-8'), ''.join(chunks))
                manifest = json.loads(archive.read('manifest.json'))
                self.assertEqual(manifest['track_observations'], 3)
                self.assertEqual(manifest['total_tracks'], 2)
                points = list(csv.DictReader(io.StringIO(archive.read('figures/plot_data.csv').decode())))
                self.assertEqual({r['SESSION_ID'] for r in points}, {'first','second'})
                self.assertEqual([r['RANGE_M'] for r in points], ['10.0','11.0','10.0'])
                for name in ('range','velocity','snr'):
                    self.assertTrue(archive.read(f'figures/{name}.png').startswith(b'\x89PNG\r\n\x1a\n'))

    def test_empty_history_is_exported_honestly(self):
        with tempfile.TemporaryDirectory() as directory:
            with zipfile.ZipFile(build_figure_archive(self.csv_chunks([]),Path(directory))) as archive:
                manifest=json.loads(archive.read('manifest.json'))
                self.assertEqual(manifest['track_observations'],0)
                self.assertIn('No saved track observations',archive.read('README.txt').decode())
                self.assertTrue(archive.read('figures/range.png').startswith(b'\x89PNG'))

    def test_sampling_limits_are_disclosed_and_full_csv_is_retained(self):
        rows=[self.row(str(i),j) for i in range(14) for j in range(5)]
        chunks=self.csv_chunks(rows)
        with tempfile.TemporaryDirectory() as directory:
            with zipfile.ZipFile(build_figure_archive(chunks,Path(directory),max_tracks=2,max_points=3)) as archive:
                manifest=json.loads(archive.read('manifest.json'))
                self.assertEqual(manifest['total_tracks'],14)
                self.assertEqual(len(manifest['plotted_tracks']),2)
                self.assertEqual(manifest['plotted_points'],6)
                self.assertEqual(archive.read('logs.csv').decode('utf-8'),''.join(chunks))
                points=list(csv.DictReader(io.StringIO(archive.read('figures/plot_data.csv').decode())))
                self.assertEqual([float(r['RANGE_M']) for r in points[:3]],[10.,12.,14.])
