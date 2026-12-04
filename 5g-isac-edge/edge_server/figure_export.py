"""Plot recorded track estimates from the exact CSV included in the download."""
from collections import Counter
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import threading
import zipfile


_render_lock = threading.Lock()  # Matplotlib rendering is not thread-safe.


def _observations(csv_path):
    with csv_path.open(encoding='utf-8-sig', newline='') as handle:
        for row in csv.DictReader(handle):
            if row['SECTION'] != 'GNN_TRACK':
                continue
            identity = re.fullmatch(r'Track#(\d+)\((CONFIRMED|TENTATIVE)\)', row['TYPE_OR_TRACK_ID'])
            if identity is None:
                raise ValueError('Invalid track identifier in exported CSV')
            values = [float(row['RANGE_OR_DIST_M']), float(row['VEL_OR_TTC']),
                      float(row['SNR_OR_DETAIL'].removesuffix('dB'))]
            stamp = datetime.fromisoformat(row['TIMESTAMP'])
            if stamp.tzinfo is None or not all(math.isfinite(v) for v in values):
                raise ValueError('Invalid timestamp or estimate in exported CSV')
            key = (row['SESSION_ID'], row['TRACKER_GENERATION'], identity[1])
            yield key, stamp.timestamp(), values


def build_figure_archive(csv_chunks, directory: Path, max_tracks=12, max_points=2000):
    """Keep the complete CSV; cap only the plotted sample and disclose the cap."""
    if max_tracks < 1 or max_points < 2:
        raise ValueError('Plot limits require at least one track and two points')
    csv_path = directory/'logs.csv'
    with csv_path.open('w', encoding='utf-8', newline='') as handle:
        for chunk in csv_chunks:
            handle.write(chunk)
    counts = Counter()
    for key, _, _ in _observations(csv_path):
        counts[key] += 1
    selected = sorted(counts, key=lambda key: (-counts[key], key))[:max_tracks]
    # Uniformly spaced observation indices, including both endpoints.
    wanted = {key: {round(i*(counts[key]-1)/(min(counts[key],max_points)-1))
                    for i in range(min(counts[key],max_points))} if counts[key]>1 else {0}
              for key in selected}
    seen = Counter()
    points = {key: [] for key in selected}
    for key, stamp, values in _observations(csv_path):
        if key in wanted:
            if seen[key] in wanted[key]:
                points[key].append((stamp, *values))
            seen[key] += 1
    figures = directory/'figures'
    figures.mkdir()
    plotted_tracks = [dict(label=f'T{i+1}', session_id=key[0], tracker_generation=key[1],
                          track_id=key[2], observations=counts[key], plotted_points=len(points[key]))
                      for i,key in enumerate(selected)]
    manifest = dict(track_observations=sum(counts.values()), total_tracks=len(counts),
                    max_plotted_tracks=max_tracks, max_points_per_track=max_points,
                    selection='Most observations; ties ordered by session, generation and track ID',
                    sampling='Uniform observation indices including first and last; scatter plots, no interpolation',
                    plotted_tracks=plotted_tracks, plotted_points=sum(map(len,points.values())))
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    with (figures/'plot_data.csv').open('w',encoding='utf-8',newline='') as handle:
        writer=csv.writer(handle)
        writer.writerow(['LABEL','SESSION_ID','TRACKER_GENERATION','TRACK_ID','TIMESTAMP',
                         'RANGE_M','VELOCITY_MPS','SNR_DB'])
        for entry,key in zip(plotted_tracks,selected):
            for stamp,*values in points[key]:
                writer.writerow([entry['label'],*key,datetime.fromtimestamp(stamp,timezone.utc).isoformat(),*values])
    readme = (
        'logs.csv contains the full saved track history at the export cutoff, current KPIs, '
        'and up to 200 recent safety events.\n'
        'Figures are recorded estimates, not ground truth or a validated sensing range. '
        'They do not prove 5G latency or avoided collisions.\n'
        f'For readability, figures show up to {max_tracks} tracks with the most observations, '
        f'and at most {max_points} uniformly selected points per track. Full CSV is never reduced.\n'
        'Identity = session + tracker generation + track ID. Manifest maps T labels to identities.\n'
        'figures/plot_data.csv contains the exact sampled points used in all three PNGs.\n'
        'Predicted, tentative and confirmed track states are retained; consult logs.csv for '
        'confirmation and measurement-age fields. SNR may be carried forward during prediction.\n')
    if not counts:
        readme += 'No saved track observations. Figures contain an empty-data notice.\n'
    (directory/'README.txt').write_text(readme,encoding='utf-8')
    with _render_lock:
        _render_figures(points, selected, figures, manifest)
    archive_path = directory/'logs_and_figures.zip'
    with zipfile.ZipFile(archive_path,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in [csv_path,directory/'manifest.json',directory/'README.txt',*sorted(figures.iterdir())]:
            archive.write(path,path.relative_to(directory).as_posix())
    return archive_path


def _render_figures(points, selected, directory, manifest):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib import colormaps

    start = min((p[0] for group in points.values() for p in group),default=0.)
    origin = datetime.fromtimestamp(start, timezone.utc).isoformat()
    for column,name,label in [(1,'range','Range estimate (m)'),
                              (2,'velocity','Radial velocity estimate (m/s)'),
                              (3,'snr','Detector-reported SNR (dB)')]:
        fig=Figure(figsize=(11,5),dpi=160)
        FigureCanvasAgg(fig)
        ax=fig.add_subplot()
        if not selected:
            ax.text(.5,.5,'No saved track observations',ha='center',va='center',transform=ax.transAxes)
        for i,key in enumerate(selected):
            group=points[key]
            ax.scatter([p[0]-start for p in group],[p[column] for p in group],
                       s=9,alpha=.7,color=colormaps['tab20'](i/20),label=f'T{i+1}')
        if selected:
            ax.legend(loc='upper left',bbox_to_anchor=(1.01,1),fontsize=8,title='Track identity\nSee manifest')
        ax.set(title=label+' over time',ylabel=label,xlabel=f'Elapsed source time (s), origin {origin}' if selected else 'Elapsed source time (s)')
        ax.grid(alpha=.2)
        fig.text(.08,.02,f"{manifest['track_observations']} saved observations; {len(selected)}/{manifest['total_tracks']} tracks plotted. "
                 'Estimates only; exact plot points in plot_data.csv.',fontsize=8)
        fig.subplots_adjust(left=.09,right=.84,bottom=.19,top=.9)
        fig.savefig(directory/(name+'.png'))
        fig.clear()
