"""Bộ giả lập kênh vô tuyến 5G-ISAC (Self-Interference + Static Clutter + Moving Targets) khi chưa có USRP."""
import time
import numpy as np
from config import ISACConfig, SPEED_OF_LIGHT


class ISACChannelSimulator:
    def __init__(self, cfg: ISACConfig, target_speed: float = 1.2):
        self.cfg = cfg
        self.t0 = time.time()
        self.target_speed = target_speed
        self.rng = np.random.default_rng(123)
        self.obstacle_cells = []

    def simulate_echo(self, tx_grid: np.ndarray) -> np.ndarray:
        """Sinh tín hiệu thu Y[k, m] gồm rò rỉ TX-RX, vật cản tĩnh và 2 mục tiêu di động, rồi chuyển về time-domain."""
        elapsed = time.time() - self.t0
        k_idx = np.arange(self.cfg.num_subcarriers)[:, None]
        m_idx = np.arange(self.cfg.num_symbols)[None, :]

        df = self.cfg.subcarrier_spacing
        t_sym = self.cfg.symbol_duration

        # 1. Self-Interference + Static Container Clutter (v = 0 m/s)
        h_static = 1.5 * np.exp(-1j * 2 * np.pi * k_idx * df * (2 * 1.0 / SPEED_OF_LIGHT))

        # 2. AGV #1 di chuyển qua lại trong yard
        r1 = 12.0 + 6.0 * np.sin(0.35 * elapsed)
        v1 = 6.0 * 0.35 * np.cos(0.35 * elapsed)
        tau1 = 2.0 * r1 / SPEED_OF_LIGHT
        fd1 = 2.0 * v1 / self.cfg.wavelength
        h_agv1 = 0.28 * np.exp(-1j * 2 * np.pi * k_idx * df * tau1) * np.exp(1j * 2 * np.pi * m_idx * t_sym * fd1)

        # 3. Vật thể không hợp tác (công nhân / xe lạ) đi cắt ngang
        r2 = 22.0 + 4.0 * np.cos(0.25 * elapsed)
        v2 = -4.0 * 0.25 * np.sin(0.25 * elapsed) * (self.target_speed / 1.0)
        tau2 = 2.0 * r2 / SPEED_OF_LIGHT
        fd2 = 2.0 * v2 / self.cfg.wavelength
        h_worker = 0.20 * np.exp(-1j * 2 * np.pi * k_idx * df * tau2) * np.exp(1j * 2 * np.pi * m_idx * t_sym * fd2)

        # Demo scene for the simulated local sensor, independent of radio
        # detection. Shares the existing illustrative radial-to-yard projection.
        self.obstacle_cells = [[min(19, max(0, int(r*.7))), 5] for r in (r1, r2)]

        noise = (
            self.rng.normal(0, 0.03, size=tx_grid.shape)
            + 1j * self.rng.normal(0, 0.03, size=tx_grid.shape)
        )
        rx_grid = (h_static + h_agv1 + h_worker) * tx_grid + noise

        # Chuyển về chuỗi mẫu thời gian giống hệt đầu ra USRP
        time_syms = np.fft.ifft(rx_grid, axis=0) * np.sqrt(self.cfg.num_subcarriers)
        cp = time_syms[-self.cfg.cp_len :, :]
        return np.vstack([cp, time_syms]).T.reshape(-1).astype(np.complex64)
