"""Benchmark Tang PHY (Scenario 1 - Multi-Case):
So sanh cung dieu kien tren 4 test cases:
  - Case 1: Sub-Rayleigh (2 muc tieu cach 4m < 15m, Worker -10 dB RCS, 16-QAM)
  - Case 2: Well-Separated (2 muc tieu cach 18m > 15m, RCS bang nhau, QPSK)
  - Case 3: Slow Target near Static Clutter (1 cong nhan di cham 0.4 m/s, 16-QAM)
  - Case 4: Dense 3-Target Yard (2 AGV + 1 cong nhan, 16-QAM)
"""
import os
import sys
import time
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import maximum_filter

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "isac_node")))
from config import ISACConfig, SPEED_OF_LIGHT
from dsp_pipeline import ISACDSPPipeline


def generate_qam_grid(cfg: ISACConfig, mod: str, rng: np.random.Generator) -> np.ndarray:
    if mod == "QPSK":
        levels = np.array([-1.0, 1.0])
        scale = np.sqrt(2.0)
    else:
        levels = np.array([-3.0, -1.0, 1.0, 3.0])
        scale = np.sqrt(10.0)
    re = rng.choice(levels, size=(cfg.num_subcarriers, cfg.num_symbols))
    im = rng.choice(levels, size=(cfg.num_subcarriers, cfg.num_symbols))
    return (re + 1j * im) / scale


def simulate_targets_echo(
    cfg: ISACConfig,
    tx_grid: np.ndarray,
    targets: list,
    snr_db: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """targets: list of (range_m, velocity_mps, amplitude)."""
    k_idx = np.arange(cfg.num_subcarriers)[:, None]
    m_idx = np.arange(cfg.num_symbols)[None, :]
    df = cfg.subcarrier_spacing
    t_sym = cfg.symbol_duration

    h_static = 1.5 * np.exp(-1j * 2 * np.pi * k_idx * df * (2.0 * 1.0 / SPEED_OF_LIGHT))
    h_targets = np.zeros_like(tx_grid, dtype=np.complex128)
    for r, v, amp in targets:
        h_targets += (
            amp
            * np.exp(-1j * 2 * np.pi * k_idx * df * (2.0 * r / SPEED_OF_LIGHT))
            * np.exp(1j * 2 * np.pi * m_idx * t_sym * (2.0 * v / cfg.wavelength))
        )

    sig_grid = h_targets * tx_grid
    sig_power = max(float(np.mean(np.abs(sig_grid) ** 2)), 1e-12)
    noise_power = sig_power / (10.0 ** (snr_db / 10.0))
    sigma = np.sqrt(noise_power / 2.0)
    noise = rng.normal(0, sigma, size=tx_grid.shape) + 1j * rng.normal(0, sigma, size=tx_grid.shape)

    rx_grid = (h_static * tx_grid) + sig_grid + noise
    time_syms = np.fft.ifft(rx_grid, axis=0) * np.sqrt(cfg.num_subcarriers)
    cp = time_syms[-cfg.cp_len :, :]
    return np.vstack([cp, time_syms]).T.reshape(-1).astype(np.complex64)


def mmse_csi(rx_grid: np.ndarray, tx_grid: np.ndarray, snr_db: float) -> np.ndarray:
    noise_var = 10.0 ** (-snr_db / 10.0)
    csi = (rx_grid * np.conj(tx_grid)) / (np.abs(tx_grid) ** 2 + noise_var)
    return csi - np.mean(csi, axis=1, keepdims=True)


def os_cfar_detect_fast(rd_power: np.ndarray, cfg: ISACConfig, k_rank_ratio: float = 0.75):
    """Vectorized 2D OS-CFAR dung sliding_window_view (nhanh hon ~40x so voi generic_filter)."""
    gr, gd = cfg.cfar_guard_r, cfg.cfar_guard_d
    tr, td = cfg.cfar_train_r, cfg.cfar_train_d
    pr, pd_pad = tr + gr, td + gd
    outer_h, outer_w = 2 * pr + 1, 2 * pd_pad + 1

    mask = np.ones((outer_h, outer_w), dtype=bool)
    mask[tr : tr + 2 * gr + 1, td : td + 2 * gd + 1] = False
    n_train = int(np.sum(mask))
    k_idx = int(np.clip(round(k_rank_ratio * n_train), 1, n_train)) - 1
    alpha = n_train * (cfg.cfar_pfa ** (-1.0 / n_train) - 1.0) * 1.15

    padded = np.pad(rd_power, ((pr, pr), (pd_pad, pd_pad)), mode="constant", constant_values=0.0)
    windows = sliding_window_view(padded, (outer_h, outer_w))
    train_cells = windows[:, :, mask]
    noise_est = np.partition(train_cells, k_idx, axis=-1)[:, :, k_idx]
    noise_est = np.maximum(noise_est, 1e-12)

    det_mask = rd_power > (alpha * noise_est)
    peaks = det_mask & (rd_power == maximum_filter(rd_power, size=(3, 3)))

    r_idx, d_idx = np.where(peaks)
    r_res = (SPEED_OF_LIGHT / (2.0 * cfg.sample_rate)) * (cfg.num_subcarriers / cfg.range_fft_size)
    v_max = cfg.wavelength / (4.0 * cfg.symbol_duration)
    doppler_bins = np.linspace(-v_max, v_max, cfg.doppler_fft_size)

    dets = []
    for r, d in zip(r_idx, d_idx):
        if r > cfg.range_fft_size // 2:
            continue
        dets.append({"range_m": float(r * r_res), "velocity_mps": float(doppler_bins[d])})
    return dets


def esprit_1d(csi_mat: np.ndarray, num_targets: int, axis: int = 0) -> np.ndarray:
    X = csi_mat if axis == 0 else csi_mat.T
    N, _ = X.shape
    L = N // 2
    H = np.hstack([X[s : s + L, :] for s in range(N - L + 1)])
    U, _, _ = np.linalg.svd(H, full_matrices=False)
    Us = U[:, :num_targets]
    psi = np.linalg.pinv(Us[:-1, :]) @ Us[1:, :]
    return np.angle(np.linalg.eigvals(psi))


def esprit_2d_paired(csi: np.ndarray, cfg: ISACConfig, num_targets: int):
    """Uoc luong range & doppler bang ESPRIT va ghep cap bang nang luong chieu 2D."""
    ang_r = esprit_1d(csi, num_targets=num_targets, axis=0)
    ang_d = esprit_1d(csi, num_targets=num_targets, axis=1)
    ranges = np.mod(-ang_r, 2 * np.pi) * SPEED_OF_LIGHT / (4 * np.pi * cfg.subcarrier_spacing)
    vels = ang_d * cfg.wavelength / (4 * np.pi * cfg.symbol_duration)

    k_idx = np.arange(cfg.num_subcarriers)[:, None]
    m_idx = np.arange(cfg.num_symbols)[None, :]
    # Chon cap (r, v) co nang luong tuong quan cao nhat tren CSI
    dets = []
    used_v = set()
    for r in ranges:
        best_v, best_pow = vels[0], -1.0
        for idx_v, v in enumerate(vels):
            if idx_v in used_v and len(used_v) < len(vels):
                continue
            steer = (
                np.exp(1j * 2 * np.pi * k_idx * cfg.subcarrier_spacing * (2.0 * r / SPEED_OF_LIGHT))
                * np.exp(-1j * 2 * np.pi * m_idx * cfg.symbol_duration * (2.0 * v / cfg.wavelength))
            )
            p = float(np.abs(np.sum(csi * steer)))
            if p > best_pow:
                best_pow = p
                best_v = v
                best_idx = idx_v
        used_v.add(best_idx)
        dets.append({"range_m": float(r), "velocity_mps": float(best_v)})
    return dets


def run_phy_benchmark(trials: int = 15):
    cfg = ISACConfig()
    pipe = ISACDSPPipeline(cfg)
    rng = np.random.default_rng(42)

    cases = [
        ("Case1_SubRayleigh_16QAM", "16QAM", [(12.0, 2.0, 0.30), (16.0, -1.2, 0.095)], [0, 5, 10, 15, 20]),
        ("Case2_Separated_QPSK", "QPSK", [(12.0, 2.0, 0.25), (30.0, -1.5, 0.25)], [-5, 0, 5, 10, 15]),
        ("Case3_SlowTarget_16QAM", "16QAM", [(14.0, 0.4, 0.15)], [0, 5, 10, 15]),
        ("Case4_Dense3Targets_16QAM", "16QAM", [(10.0, 2.0, 0.30), (15.0, -1.2, 0.12), (28.0, 1.0, 0.25)], [5, 10, 15, 20]),
    ]

    for case_name, mod, targets, snr_list in cases:
        print(f"\n=== PHY BENCHMARK: {case_name} (targets={len(targets)}, mod={mod}) ===")
        print(f"{'SNR(dB)':>7} | {'Method':<22} | {'All-Tgt Pd':>10} | {'Range RMSE(m)':>13} | {'Vel RMSE(m/s)':>13} | {'Time(ms)':>8}")
        print("-" * 88)

        for snr_db in snr_list:
            for method in ["Baseline(Y/X+FFT+CA)", "MMSE+FFT+OS-CFAR", "MMSE+2D-ESPRIT"]:
                all_hits, r_errs, v_errs, times = [], [], [], []

                for _ in range(trials):
                    tx = generate_qam_grid(cfg, mod, rng)
                    rx = simulate_targets_echo(cfg, tx, targets, snr_db, rng)
                    t0 = time.perf_counter()

                    if method == "Baseline(Y/X+FFT+CA)":
                        _, dets = pipe.process_frame(rx, tx)
                    elif method == "MMSE+FFT+OS-CFAR":
                        rx_g = pipe.rx_time_to_grid(rx)
                        csi = mmse_csi(rx_g, tx, snr_db)
                        rd = np.abs(
                            np.fft.fftshift(
                                np.fft.fft(np.fft.ifft(csi * pipe.window_2d, n=cfg.range_fft_size, axis=0), n=cfg.doppler_fft_size, axis=1),
                                axes=1,
                            )
                        ) ** 2
                        dets = os_cfar_detect_fast(rd, cfg)
                    else:
                        rx_g = pipe.rx_time_to_grid(rx)
                        csi = mmse_csi(rx_g, tx, snr_db)
                        dets = esprit_2d_paired(csi, cfg, num_targets=len(targets))

                    times.append((time.perf_counter() - t0) * 1000.0)

                    hits = 0
                    for r_gt, v_gt, _ in targets:
                        if dets:
                            best = min(dets, key=lambda d: abs(d["range_m"] - r_gt))
                            er = abs(best["range_m"] - r_gt)
                            ev = abs(best["velocity_mps"] - v_gt)
                            if er < 3.0:
                                hits += 1
                            r_errs.append(er)
                            v_errs.append(ev)
                        else:
                            r_errs.append(r_gt)
                            v_errs.append(abs(v_gt))
                    all_hits.append(hits / len(targets))

                print(
                    f"{snr_db:>7} | {method:<22} | {np.mean(all_hits):>10.2f} | "
                    f"{np.sqrt(np.mean(np.square(r_errs))):>13.2f} | "
                    f"{np.sqrt(np.mean(np.square(v_errs))):>13.2f} | {np.mean(times):>8.2f}"
                )


if __name__ == "__main__":
    run_phy_benchmark()
