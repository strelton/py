# PW7 continuous profiling evidence

Date: 2026-12-13

`observability/continuous_profile.py` groups `StackSample` records into fixed
windows. `ContinuousProfile` caps unique stacks per window, counts dropped
samples and retains only `max_windows` recent windows. Summaries merge retained
windows and the current window into sample, unique and top-stack counts.

`SamplingProfiler` now accepts an optional observer. `ContinuousProfiler`
connects that observer to the window aggregator while keeping the existing
sampling thread, interval, depth and stop behaviour. `continuous_profile_event`
emits window boundaries, counts and top stacks only. No source text, local
values or payloads enter the profile.

The `continuous-profile` drill uses an injected clock and checks window
rotation, bounded retention, dropped stacks, summary totals, top stacks,
event shape, reset and sampler wiring. It passes.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.4.4`.
