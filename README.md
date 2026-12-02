# 5G-ISAC-EDGE — REV WIC

Research prototype for OFDM radio sensing and AGV fleet orchestration in a model container yard.

Application and setup: [5g-isac-edge](5g-isac-edge/README.md).

This is a laboratory/simulation prototype. The custom OFDM waveform is not a complete standards-compliant 5G NR link; ESP32 control uses Wi-Fi/WebSocket. Edge processing time is not a measured URLLC radio-link latency. Simulation does not establish RF sensing range, NLOS performance, or industrial safety certification.

The original idea documents are retained as historical proposals. Their statistics, predictions and technology claims have not all been independently verified.

## Local firmware configuration

Copy `5g-isac-edge/agv_firmware/src/config_local.example.h` to `config_local.h` in the same directory and supply your own network settings. Local configuration, telemetry databases, dependencies and build outputs are excluded from Git.

## Research and experiments

See [the work plan](docs/IMPLEMENTATION_PLAN.md). New methods will be evaluated in an isolated benchmark suite before any application integration.
