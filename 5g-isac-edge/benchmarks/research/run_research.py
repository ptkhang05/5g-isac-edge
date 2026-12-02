"""Reproducible experiment entrypoint. Full experiments are run by the user."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import traceback

# Set before importing scientific libraries. Existing user choices are recorded.
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ.setdefault(key, '1')
import numpy as np
import scipy
from reporting import summarize, paired_deltas, validate_matched_rows

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def finite_positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('expected a finite positive number')
    return number


def write_csv(path, rows):
    fields = sorted({k for row in rows for k in row})
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def git(*args):
    try:
        return subprocess.check_output(['git', '-C', str(ROOT), *args], stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def metadata(args):
    files = list(HERE.glob('*.py'))
    for directory in ('isac_node', 'edge_server'):
        files.extend((HERE.parents[1]/directory).glob('*.py'))
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
    return dict(schema_version=1, started_utc=datetime.now(timezone.utc).isoformat(),
                scope='synthetic simulation; not a hardware performance claim',
                mode='smoke_only' if args.smoke else 'user_benchmark', completed=False,
                arguments=vars(args), python=sys.version, numpy=np.__version__, scipy=scipy.__version__,
                platform=platform.platform(), processor=platform.processor(), logical_cpus=os.cpu_count(),
                thread_settings={k: os.getenv(k) for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')},
                commit=git('rev-parse', 'HEAD'), working_tree_dirty=bool(git('status', '--porcelain')),
                source_sha256=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite', choices=['all', 'phy', 'tracking', 'planning', 'safety'], default='all')
    parser.add_argument('--seeds', type=int, default=20, help='Independent trials, not frames')
    parser.add_argument('--start-seed', type=int, default=0)
    parser.add_argument('--smoke', action='store_true', help='One seed, reduced cases; no scientific conclusion')
    parser.add_argument('--planner-budget-s', type=finite_positive, default=1.)
    parser.add_argument('--out', help='New output directory, must not already exist')
    args = parser.parse_args()
    if args.seeds < 1 or args.start_seed < 0 or args.planner_budget_s <= 0:
        parser.error('seeds and planner budget must be positive; start-seed nonnegative')
    output = Path(args.out).resolve() if args.out else HERE/'results'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    output.mkdir(parents=True, exist_ok=False)
    meta, rows = metadata(args), []
    seeds = list(range(args.start_seed, args.start_seed+(1 if args.smoke else args.seeds)))
    meta['actual_seeds'] = seeds
    selected = ['phy', 'tracking', 'planning', 'safety'] if args.suite == 'all' else [args.suite]
    failure = None
    try:
        for name in selected:
            module = importlib.import_module(name)
            print(f'Running {name}: {len(seeds)} independent seed(s)', flush=True)
            options = dict(smoke=args.smoke)
            if name == 'planning':
                options['budget_s'] = args.planner_budget_s
            count = 0
            for row in module.run(seeds, **options):
                rows.append(row)
                count += 1
                if count % 24 == 0:
                    print(f'  {name}: {count} trial/method rows', flush=True)
            print(f'Finished {name}: {count} rows', flush=True)
        validate_matched_rows(rows)
        meta['completed'] = True
    except Exception:
        failure = traceback.format_exc()
        meta['error'] = failure
    finally:
        meta['finished_utc'] = datetime.now(timezone.utc).isoformat()
        meta['trial_method_rows'] = len(rows)
        write_csv(output/'raw.csv', rows)
        write_csv(output/'summary.csv', summarize(rows))
        write_csv(output/'paired_deltas.csv', paired_deltas(rows))
        # status/coverage retained even for failures, infeasible and timeout.
        write_csv(output/'status_counts.csv', [dict(suite=s, scenario=c, profile=p, method=m, status=status,
            count=sum(1 for r in rows if (r['suite'], r['scenario'], r['profile'], r['method'], r['status']) == (s,c,p,m,status)))
            for s,c,p,m,status in sorted({(r['suite'],r['scenario'],r['profile'],r['method'],r['status']) for r in rows})])
        (output/'metadata.json').write_text(json.dumps(meta, indent=2, allow_nan=False), encoding='utf-8')
        manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.iterdir()) if p.is_file()}
        (output/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        archive = shutil.make_archive(str(output), 'zip', output)
        print(f'Results: {output}\nShare: {archive}', flush=True)
    if failure:
        print(failure, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
