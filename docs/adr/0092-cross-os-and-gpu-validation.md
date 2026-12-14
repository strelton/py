# 0092 — Cross-OS and GPU-shaped validation

Status: accepted
Date: 2026-12-14

## Context

The edge-case catalog asks for spawn on Windows and macOS, and for CUDA
out-of-memory and NCCL timeout behavior. The build host is Linux without a
GPU. A local pass cannot answer either question.

## Decision

- `.github/workflows/edge-os.yml` runs `tools/drills/os_spawn_drill.py` on
  `ubuntu-latest`, `windows-latest` and `macos-latest`. Run `49215116230`
  passed on all three. The artifacts are in `EVIDENCE/os-spawn/`.
- `tools/drills/gpu_soft_drill.py` uses the real `torch.cuda.OutOfMemoryError`
  and `torch.distributed.DistBackendError` classes from CPU PyTorch in the
  main process and a spawned worker. It does not claim CUDA or NCCL hardware.
- The GPU row is `simulated`, not `covered`. The catalog therefore has 53
  covered, 1 simulated and 0 partial cases.

## Consequences

- Windows and macOS spawn behavior is verified by a real operating system.
- GPU error shapes are verified without pretending that hardware was present.
- Real CUDA/NCCL validation remains an owner activity on a GPU host.
