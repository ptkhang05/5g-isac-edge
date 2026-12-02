"""Pipeline xử lý tín hiệu 5G-ISAC: Demodulation, SIC, 2D-FFT Range-Doppler & 2D CA-CFAR."""
from typing import List, Dict, Tuple
import numpy as np
from scipy.ndimage import uniform_filter, maximum_filter
from config import ISACConfig, SPEED_OF_LIGHT


class ISACDSPPipeline:
    def __init__(self, cfg: ISACConfig):
        self.cfg = cfg
        win_r = np.hanning(cfg.num_subcarriers)[:, None]
        win_d = np.hanning(cfg.num_symbols)[None, :]
        self.window_2d = win_r * win_d

    def rx_time_to_grid(self, rx_samples: np.ndarray) -> np.ndarray:
        """Tách Cyclic Prefix và FFT để chuyển tín hiệu thu về lưới tần số Y[k, m]."""
        sym_total = self.cfg.num_subcarriers + self.cfg.cp_len
        expected_len = sym_total * self.cfg.num_symbols
        if len(rx_samples) < expected_len:
            raise ValueError(f"Expected {expected_len} samples, got {len(rx_samples)}")

        blocks = rx_samples[:expected_len].reshape(self.cfg.num_symbols, sym_total).T
        no_cp = blocks[self.cfg.cp_len :, :]
        return np.fft.fft(no_cp, axis=0) / np.sqrt(self.cfg.num_subcarriers)

    def compute_range_doppler(self, rx_grid: np.ndarray, tx_grid: np.ndarray, mmse_reg: float = 0.05) -> np.ndarray:
        """
        1. Regularized MMSE division: Z = (Y * X*) / (|X|^2 + reg) (chong khuech dai nhieu 16/64-QAM)
        2. Static Clutter Removal: trừ trung bình theo slow-time (triệt rò rỉ TX-RX & vật tĩnh)
        3. 2D-FFT: IFFT theo tần số (Range) + FFT theo thời gian (Doppler)
        """
        csi = (rx_grid * np.conj(tx_grid)) / (np.abs(tx_grid) ** 2 + mmse_reg)
        csi_dynamic = csi - np.mean(csi, axis=1, keepdims=True)

        windowed = csi_dynamic * self.window_2d
        range_profile = np.fft.ifft(windowed, n=self.cfg.range_fft_size, axis=0)
        rd_complex = np.fft.fftshift(
            np.fft.fft(range_profile, n=self.cfg.doppler_fft_size, axis=1), axes=1
        )
        rd_power = np.abs(rd_complex) ** 2
        return rd_power

    def detect_targets_cfar(self, rd_power: np.ndarray) -> List[Dict]:
        """2D CA-CFAR + Non-Maximum Suppression trả về danh sách mục tiêu (range_m, velocity_mps, snr_db)."""
        gr, gd = self.cfg.cfar_guard_r, self.cfg.cfar_guard_d
        tr, td = self.cfg.cfar_train_r, self.cfg.cfar_train_d

        outer_h = 2 * (tr + gr) + 1
        outer_w = 2 * (td + gd) + 1
        inner_h = 2 * gr + 1
        inner_w = 2 * gd + 1

        n_train = outer_h * outer_w - inner_h * inner_w
        alpha = n_train * (self.cfg.cfar_pfa ** (-1.0 / n_train) - 1.0)

        outer_sum = uniform_filter(rd_power, size=(outer_h, outer_w), mode="constant") * (outer_h * outer_w)
        inner_sum = uniform_filter(rd_power, size=(inner_h, inner_w), mode="constant") * (inner_h * inner_w)
        noise_est = np.maximum((outer_sum - inner_sum) / n_train, 1e-12)

        threshold = alpha * noise_est
        det_mask = rd_power > threshold

        # Non-maximum suppression để gom cụm điểm lân cận
        local_max = maximum_filter(rd_power, size=(3, 3))
        peaks = det_mask & (rd_power == local_max)

        r_idx, d_idx = np.where(peaks)
        detections: List[Dict] = []

        # Quy đổi chỉ số bin sang mét và m/s
        r_res_padded = (
            SPEED_OF_LIGHT / (2.0 * self.cfg.sample_rate)
            * (self.cfg.num_subcarriers / self.cfg.range_fft_size)
        )
        v_max = self.cfg.wavelength / (4.0 * self.cfg.symbol_duration)
        doppler_bins = np.linspace(-v_max, v_max, self.cfg.doppler_fft_size)

        for r, d in zip(r_idx, d_idx):
            # Chỉ lấy nửa đầu trục range (khoảng cách dương gần trạm)
            if r > self.cfg.range_fft_size // 2:
                continue
            snr_db = float(10.0 * np.log10(rd_power[r, d] / noise_est[r, d]))
            detections.append(
                {
                    "range_m": round(float(r * r_res_padded), 2),
                    "velocity_mps": round(float(doppler_bins[d]), 2),
                    "snr_db": round(snr_db, 2),
                }
            )

        return sorted(detections, key=lambda x: x["snr_db"], reverse=True)[:10]

    def process_frame(self, rx_samples: np.ndarray, tx_grid: np.ndarray) -> Tuple[np.ndarray, List[Dict]]:
        rx_grid = self.rx_time_to_grid(rx_samples)
        rd_power = self.compute_range_doppler(rx_grid, tx_grid)
        detections = self.detect_targets_cfar(rd_power)
        return rd_power, detections
