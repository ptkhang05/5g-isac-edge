# Public repository and benchmark research plan

User scope: publish the project publicly; survey primary research and repositories; compare candidate methods; prepare benchmarks for the user to run. Wait for the user's results before integrating an algorithm into the application.

## 1. Publish source safely

- Move firmware network settings into an ignored local header, preserving the existing local settings.
- Exclude installed dependencies, generated binaries, telemetry and environment secrets.
- Verify the staged files and publish to the authenticated user's public GitHub repository.

Verification: no local header/database/build output in `git ls-files`; no embedded network secret in tracked files; remote visibility is PUBLIC.

## 2. Establish evidence and an experiment contract

- Consult primary papers, author repositories and hardware/standards documentation.
- Record source URLs, applicability, assumptions and opposing arguments in a dated research note.
- Define matched datasets, one-to-one detection scoring, identity-aware tracking, collision checks, latency budgets and uncertainty before choosing any winner.

Verification: traceable sources and explicit simulation limits; no benchmark winner asserted without results.

## 3. Add independent experimental slices

- Shared metrics, reproducible runner and machine metadata.
- PHY: current processing versus physically consistent FFT/CFAR and robust interference handling.
- Tracking: current tracker versus maneuver-aware filtering with the same detections.
- MAPF: current planner versus goal-reserving prioritized planning and bounded CBS.
- Safety: compare warning policies on identical delayed/noisy trajectories and braking dynamics.

Each slice has contract tests and a small smoke run. Save raw per-trial CSV, summary CSV and JSON metadata. Full trials belong to the user; smoke runs validate the harness only.

Dependencies: evidence/contract before implementation; common metrics before suite runners; validation before publishing the final experiment commit.

## Completion criteria

- A public remote contains the source and documented experiments.
- One documented command runs the full suite without RF hardware.
- Failures/timeouts and missed targets are counted, not hidden.
- Full Monte Carlo results and algorithm integration remain pending the user's run.
