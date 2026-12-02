"""Entrypoint của 5G-ISAC Node: Thu/giả lập OFDM -> DSP Range-Doppler -> Publish qua ZMQ."""
import argparse
import json
import time
import numpy as np
import zmq

from config import ISACConfig
from ofdm_waveform import OFDMWaveformGenerator
from dsp_pipeline import ISACDSPPipeline
from simulator import ISACChannelSimulator
from usrp_driver import USRPB210Driver


def downsample_rd_map(rd_power: np.ndarray, r_bins: int = 64, d_bins: int = 32) -> list:
    """Nén ma trận Range-Doppler về kích thước gọn để stream real-time lên Dashboard."""
    half_r = rd_power[: rd_power.shape[0] // 2, :]
    r_step = max(1, half_r.shape[0] // r_bins)
    d_step = max(1, half_r.shape[1] // d_bins)
    sliced = half_r[::r_step, ::d_step][:r_bins, :d_bins]
    rd_db = 10.0 * np.log10(np.maximum(sliced, 1e-12))
    return np.round(rd_db, 1).tolist()


def main():
    parser = argparse.ArgumentParser(description="5G-ISAC Sensing Node")
    parser.add_argument("--mode", choices=["simulation", "usrp"], default="simulation")
    parser.add_argument("--freq", type=float, default=3.5e9)
    parser.add_argument("--samp-rate", type=float, default=10e6)
    parser.add_argument("--tx-gain", type=float, default=50.0)
    parser.add_argument("--rx-gain", type=float, default=45.0)
    parser.add_argument("--target-speed", type=float, default=1.0)
    parser.add_argument("--fps", type=float, default=4.0, help="Frame rate (Hz) cho Digital Twin de quan sat")
    args = parser.parse_args()

    cfg = ISACConfig(
        mode=args.mode,
        carrier_freq=args.freq,
        sample_rate=args.samp_rate,
        tx_gain=args.tx_gain,
        rx_gain=args.rx_gain,
        frame_rate_hz=args.fps,
    )

    waveform = OFDMWaveformGenerator(cfg)
    dsp = ISACDSPPipeline(cfg)

    if cfg.mode == "usrp":
        radio = USRPB210Driver(cfg)
        print(f"[ISAC-NODE] Running in USRP B210 Hardware Mode @ {cfg.carrier_freq/1e9:.2f} GHz")
    else:
        sim = ISACChannelSimulator(cfg, target_speed=args.target_speed)
        print(f"[ISAC-NODE] Running in SIMULATION Mode @ {cfg.carrier_freq/1e9:.2f} GHz")

    ctx = zmq.Context()
    pub = ctx.socket(zmq.PUB)
    pub.bind(cfg.zmq_pub_addr)
    print(f"[ISAC-NODE] Publishing Range-Doppler telemetry on {cfg.zmq_pub_addr}")

    interval = 1.0 / cfg.frame_rate_hz
    frame_id = 0

    try:
        while True:
            t_start = time.time()
            if cfg.mode == "usrp":
                rx_samples = radio.transceive_frame(waveform.tx_samples)
            else:
                rx_samples = sim.simulate_echo(waveform.tx_grid)

            rd_power, detections = dsp.process_frame(rx_samples, waveform.tx_grid)
            payload = {
                "frame_id": frame_id,
                "timestamp": time.time(),
                "mode": cfg.mode,
                "carrier_freq_ghz": cfg.carrier_freq / 1e9,
                "detections": detections,
                "rd_heatmap_db": downsample_rd_map(rd_power),
            }
            if cfg.mode == "simulation":
                payload["simulation_obstacles"] = sim.obstacle_cells
            pub.send_string(f"isac {json.dumps(payload)}")

            log_every = max(1, int(cfg.frame_rate_hz * 2))
            if frame_id % log_every == 0:
                print(f"[Frame {frame_id:04d}] Targets detected: {len(detections)} | Top: {detections[:2]}")

            frame_id += 1
            elapsed = time.time() - t_start
            if elapsed < interval:
                time.sleep(interval - elapsed)
    except KeyboardInterrupt:
        print("\n[ISAC-NODE] Stopped.")
    finally:
        pub.close()
        ctx.term()


if __name__ == "__main__":
    main()
