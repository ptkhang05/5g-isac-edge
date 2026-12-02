"""Isolated OFDM/CFAR experiments; narrowband synthetic channel, not NR compliance."""
from functools import lru_cache
from pathlib import Path
import sys
import time
import hashlib
import numpy as np
from scipy.ndimage import uniform_filter, maximum_filter
from scipy.optimize import brentq
from numpy.lib.stride_tricks import sliding_window_view
from metrics import detection_metrics

APP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP / 'isac_node'))
from config import ISACConfig, SPEED_OF_LIGHT
from dsp_pipeline import ISACDSPPipeline


def doppler_axis(m, ts, wavelength):
    # https://numpy.org/doc/stable/reference/generated/numpy.fft.fftfreq.html
    return np.fft.fftshift(np.fft.fftfreq(m, d=ts)) * wavelength / 2


@lru_cache(maxsize=32)
def os_threshold(n, k, pfa):
    """Exact exponential iid-noise kth-order threshold (not a CA multiplier)."""
    if not (1 <= k <= n and 0 < pfa < 1):
        raise ValueError('Invalid CFAR parameters')
    counts = n - np.arange(k, dtype=float)
    def equation(a):
        return np.sum(np.log(counts / (counts + a))) - np.log(pfa)
    upper = 1.
    while equation(upper) > 0:
        upper *= 2
    return float(brentq(equation, 0, upper))


def channel(cfg, targets, rng, snr_db=10, cfo_hz=0, multipath=False, drift=0):
    k = np.arange(cfg.num_subcarriers)[:, None]
    t = np.arange(cfg.num_symbols)[None, :] * cfg.symbol_duration
    tx = (rng.choice([-1, 1], size=(cfg.num_subcarriers, cfg.num_symbols)) +
          1j*rng.choice([-1, 1], size=(cfg.num_subcarriers, cfg.num_symbols))) / np.sqrt(2)
    def echo(r, v, amp):
        return amp*np.exp(-2j*np.pi*k*cfg.subcarrier_spacing*2*r/SPEED_OF_LIGHT) * np.exp(2j*np.pi*t*2*v/cfg.wavelength)
    background = echo(1, 0, 1.5) + echo(35, 0, .3)
    h = background * (1 + drift)
    for r, v, amplitude in targets:
        h = h + echo(r, v, amplitude)
        if multipath:
            h = h + echo(r+19, v*.8, amplitude*.65)*np.exp(.7j)
    phase = np.exp(2j*np.pi*t*cfo_hz)
    # SNR is relative to a fixed .25-amplitude target, before processing.
    sigma = .25 * 10**(-snr_db/20) / np.sqrt(2)
    noise = sigma*(rng.standard_normal(tx.shape)+1j*rng.standard_normal(tx.shape))
    rx = h*tx*phase + noise
    # Independent, noisy, target-free calibration; no oracle channel subtraction.
    cal = background*phase + sigma*(rng.standard_normal(tx.shape)+1j*rng.standard_normal(tx.shape))
    return tx, rx, cal


def time_samples(grid, cfg):
    syms = np.fft.ifft(grid, axis=0)*np.sqrt(cfg.num_subcarriers)
    return np.vstack([syms[-cfg.cp_len:], syms]).T.reshape(-1).astype(np.complex64)


def detect(rd, cfg, method):
    """Circular FFT neighborhoods avoid zero-filled edge training cells.

    OS is evaluated only inside a declared 0..80 m / +/-10 m/s search region.
    The theoretical Pfa is not asserted for correlated/windowed FFT cells.
    """
    outer, guard = 4, 2
    side, inner = 2*outer+1, 2*guard+1
    count = side*side-inner*inner
    rstep = SPEED_OF_LIGHT/(2*cfg.sample_rate)*cfg.num_subcarriers/cfg.range_fft_size
    ranges = np.arange(rd.shape[0])*rstep
    velocities = doppler_axis(rd.shape[1], cfg.symbol_duration, cfg.wavelength)
    roi_r = min(rd.shape[0], int(80/rstep)+1)
    if method == 'os':
        mask = np.ones((side, side), dtype=bool)
        mask[outer-guard:outer+guard+1, outer-guard:outer+guard+1] = False
        padded = np.pad(rd, outer, mode='wrap')[:roi_r+2*outer]
        windows = sliding_window_view(padded, (side, side))
        train = windows[:, :, mask]
        rank = int(np.ceil(.75*count))
        noise = np.partition(train, rank-1, axis=-1)[:, :, rank-1]
        alpha = os_threshold(count, rank, 1e-3)
    else:
        sums = uniform_filter(rd, side, mode='wrap')*side**2
        guards = uniform_filter(rd, inner, mode='wrap')*inner**2
        noise = np.maximum((sums-guards)[:roi_r]/count, 1e-14)
        alpha = count*(1e-3**(-1/count)-1)
    power = rd[:roi_r]
    candidates = (power > alpha*np.maximum(noise, 1e-14))
    candidates &= power == maximum_filter(rd, size=3, mode='wrap')[:roi_r]
    candidates &= (np.abs(velocities)[None, :] <= 10)
    r, d = np.where(candidates)
    # No true target count is supplied; cap is a fixed operational limit.
    order = np.argsort(power[r, d])[::-1][:30]
    return np.column_stack((ranges[r[order]], velocities[d[order]]))


def process(tx, samples, calibration, cfg, method, pipe=None):
    pipe = pipe if pipe is not None else ISACDSPPipeline(cfg)
    if method == 'runtime_current':
        _, det = pipe.process_frame(samples, tx)
        return np.array([[d['range_m'], d['velocity_mps']] for d in det
                         if 0 <= d['range_m'] <= 80 and abs(d['velocity_mps']) <= 10]).reshape(-1, 2)
    rx = pipe.rx_time_to_grid(samples)
    csi = rx*np.conj(tx)/(np.abs(tx)**2+.05)
    if method == 'background_ca':
        csi -= np.mean(calibration, axis=1, keepdims=True)/1.05
    else:
        csi -= np.mean(csi, axis=1, keepdims=True)
    rd = np.abs(np.fft.fftshift(np.fft.fft(
        np.fft.ifft(csi*pipe.window_2d, n=cfg.range_fft_size, axis=0),
        n=cfg.doppler_fft_size, axis=1), axes=1))**2
    return detect(rd, cfg, 'os' if method == 'fft_os' else 'ca')


def run(seeds, smoke=False):
    cases = [
        ('separated', [(15, 2., .25), (48, -1.5, .25)], 10, 0, False, 0),
        ('near_unresolved', [(12, 1., .25), (16, -.6, .10)], 10, 0, False, 0),
        ('stationary_slow', [(22, 0., .25), (58, .4, .18)], 10, 0, False, 0),
        ('low_snr', [(15, 2., .25), (48, -1.5, .15)], -5, 0, False, 0),
        ('multipath_cfo', [(22, 1.2, .25), (60, -.8, .18)], 10, 8, True, 0),
        ('background_drift', [(22, .4, .25)], 10, 0, False, .15),
        ('noise_only', [], 0, 0, False, 0),
    ]
    if smoke:
        cases = [cases[0], cases[-1]]
    methods = ['runtime_current', 'fft_ca', 'fft_os', 'background_ca']
    for symbols in (64, 2048):
        cfg = ISACConfig(carrier_freq=3.5e9, sample_rate=10e6,
                         num_symbols=symbols, doppler_fft_size=max(128, symbols))
        pipelines = {method: ISACDSPPipeline(cfg) for method in methods}
        # Warmup and cached threshold solve excluded from steady-state timings.
        warm = channel(cfg, [], np.random.default_rng(0))
        for method in methods:
            process(warm[0], time_samples(warm[1], cfg), warm[2], cfg, method, pipelines[method])
        for case_i, (name, targets, snr, cfo, mp, drift) in enumerate(cases):
            for seed in seeds:
                rng = np.random.default_rng(np.random.SeedSequence([100, symbols, case_i, seed]))
                tx, rx, cal = channel(cfg, targets, rng, snr, cfo, mp, drift)
                samples = time_samples(rx, cfg)
                digest = hashlib.sha256(samples.tobytes()+tx.tobytes()+cal.tobytes()).hexdigest()
                truth = np.array([t[:2] for t in targets]).reshape(-1, 2)
                for method in rng.permutation(methods):
                    start = time.perf_counter()
                    dets = process(tx, samples, cal, cfg, method, pipelines[method])
                    ms = (time.perf_counter()-start)*1000
                    yield dict(suite='phy', scenario=name, profile=f'M{symbols}', method=str(method),
                               seed=seed, dataset_hash=digest, status='ok', compute_ms=ms,
                               acquisition_ms=1000*symbols*cfg.symbol_duration,
                               acquisition_plus_compute_ms=1000*symbols*cfg.symbol_duration+ms,
                               input_bytes=samples.nbytes+tx.nbytes+cal.nbytes,
                               **detection_metrics(truth, dets))
