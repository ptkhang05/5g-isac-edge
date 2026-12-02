"""Cấu hình tham số vật lý 5G NR ISAC (băng tần n78 - 3.5 GHz)."""
from dataclasses import dataclass
import os

SPEED_OF_LIGHT = 299_792_458.0


@dataclass
class ISACConfig:
    mode: str = os.getenv("ISAC_MODE", "simulation")  # "simulation" | "usrp"
    carrier_freq: float = float(os.getenv("CARRIER_FREQ_HZ", 3.5e9))
    sample_rate: float = float(os.getenv("SAMPLE_RATE_HZ", 10e6))
    tx_gain: float = float(os.getenv("TX_GAIN_DB", 50.0))
    rx_gain: float = float(os.getenv("RX_GAIN_DB", 45.0))

    # Tham số khung OFDM
    num_subcarriers: int = 256
    cp_len: int = 32
    num_symbols: int = 64

    # Tham số 2D-FFT & CFAR
    range_fft_size: int = 512
    doppler_fft_size: int = 128
    cfar_guard_r: int = 2
    cfar_guard_d: int = 2
    cfar_train_r: int = 6
    cfar_train_d: int = 4
    cfar_pfa: float = 1e-3

    # Truyền thông tới Edge Server
    zmq_pub_addr: str = os.getenv("ZMQ_PUB_ADDR", "tcp://127.0.0.1:5555")
    frame_rate_hz: float = 10.0

    @property
    def wavelength(self) -> float:
        return SPEED_OF_LIGHT / self.carrier_freq

    @property
    def subcarrier_spacing(self) -> float:
        return self.sample_rate / self.num_subcarriers

    @property
    def symbol_duration(self) -> float:
        return (self.num_subcarriers + self.cp_len) / self.sample_rate

    @property
    def range_resolution(self) -> float:
        return SPEED_OF_LIGHT / (2.0 * self.sample_rate)

    @property
    def velocity_resolution(self) -> float:
        return self.wavelength / (2.0 * self.num_symbols * self.symbol_duration)
