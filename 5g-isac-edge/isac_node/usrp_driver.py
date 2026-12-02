"""Driver giao tiếp phần cứng USRP B210 qua thư viện UHD (chỉ import khi chạy --mode usrp)."""
import numpy as np
from config import ISACConfig


class USRPB210Driver:
    def __init__(self, cfg: ISACConfig):
        try:
            import uhd  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Thư viện 'uhd' chưa được cài đặt. Hãy cài UHD Python API hoặc chạy '--mode simulation'."
            ) from exc

        self.uhd = uhd
        self.cfg = cfg
        self.usrp = uhd.usrp.MultiUSRP("type=b200")

        # Cấu hình TX
        self.usrp.set_tx_rate(cfg.sample_rate, 0)
        self.usrp.set_tx_freq(uhd.libpyuhd.types.tune_request(cfg.carrier_freq), 0)
        self.usrp.set_tx_gain(cfg.tx_gain, 0)

        # Cấu hình RX
        self.usrp.set_rx_rate(cfg.sample_rate, 0)
        self.usrp.set_rx_freq(uhd.libpyuhd.types.tune_request(cfg.carrier_freq), 0)
        self.usrp.set_rx_gain(cfg.rx_gain, 0)

        st_args = uhd.usrp.StreamArgs("fc32", "sc16")
        st_args.channels = [0]
        self.tx_streamer = self.usrp.get_tx_stream(st_args)
        self.rx_streamer = self.usrp.get_rx_stream(st_args)

    def transceive_frame(self, tx_samples: np.ndarray) -> np.ndarray:
        """Phát 1 khung OFDM và thu đồng thời chuỗi mẫu echo tương ứng."""
        num_samps = len(tx_samples)
        rx_buffer = np.zeros((1, num_samps), dtype=np.complex64)

        tx_md = self.uhd.types.TXMetadata()
        tx_md.start_of_burst = True
        tx_md.end_of_burst = True

        stream_cmd = self.uhd.types.StreamCMD(self.uhd.types.StreamMode.num_done)
        stream_cmd.num_samps = num_samps
        stream_cmd.stream_now = True
        self.rx_streamer.issue_stream_cmd(stream_cmd)

        self.tx_streamer.send(tx_samples, tx_md)
        rx_md = self.uhd.types.RXMetadata()
        self.rx_streamer.recv(rx_buffer, rx_md, timeout=1.0)
        return rx_buffer[0]
