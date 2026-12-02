"""Tạo dạng sóng 5G NR OFDM đồng tích hợp truyền thông & cảm biến (Dual-function Waveform)."""
import numpy as np
from config import ISACConfig


class OFDMWaveformGenerator:
    """Sinh khung OFDM QPSK miền tần số và chuyển sang miền thời gian (có Cyclic Prefix)."""

    def __init__(self, cfg: ISACConfig, seed: int = 42):
        self.cfg = cfg
        self.rng = np.random.default_rng(seed)
        self._tx_grid = self._generate_qpsk_grid()
        self._tx_time = self._modulate(self._tx_grid)

    def _generate_qpsk_grid(self) -> np.ndarray:
        bits_i = self.rng.choice([-1.0, 1.0], size=(self.cfg.num_subcarriers, self.cfg.num_symbols))
        bits_q = self.rng.choice([-1.0, 1.0], size=(self.cfg.num_subcarriers, self.cfg.num_symbols))
        return (bits_i + 1j * bits_q) / np.sqrt(2.0)

    def _modulate(self, freq_grid: np.ndarray) -> np.ndarray:
        # IFFT theo trục subcarrier (axis=0)
        time_syms = np.fft.ifft(freq_grid, axis=0) * np.sqrt(self.cfg.num_subcarriers)
        # Chèn Cyclic Prefix
        cp = time_syms[-self.cfg.cp_len :, :]
        with_cp = np.vstack([cp, time_syms])
        # Trải phẳng thành chuỗi mẫu IQ liên tục (symbol-by-symbol)
        return with_cp.T.reshape(-1).astype(np.complex64)

    @property
    def tx_grid(self) -> np.ndarray:
        """Lưới tần số tham chiếu X[k, m] dùng cho Matched Filtering tại bộ thu."""
        return self._tx_grid

    @property
    def tx_samples(self) -> np.ndarray:
        """Chuỗi mẫu IQ miền thời gian phát ra USRP."""
        return self._tx_time
