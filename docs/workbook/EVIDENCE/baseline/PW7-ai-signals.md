# PW7 AI signal evidence

Date: 2026-12-13

`ai/prompt_signals.py` adds `PromptSignalCounter`. It lowercases at most
`max_chars` of each string and matches fixed phrase sets for instruction
override, system-prompt requests, role escape, jailbreak, tool abuse and encoded
payloads. It stores only per-category counts and observation totals. The event
contains no matched text, prompt text or input.

`ai/evaluations.py` adds `EvaluationHooks`. Entries link a call id, short label,
optional score between zero and one and optional user hash. The deque is bounded
by `max_entries`. Summaries contain label counts, average score, linked call
count and the retention bound.

`ai/model_resilience.py` adds `ModelResilience`. Attempts record provider, model,
status, attempt number, duration, retry delay and error type. Fallbacks record
the model path. Summaries contain attempts, retries, rate limits, errors,
timeouts, fallback paths, model counts, average duration and maximum retry
delay.

The `ai-signals` drill checks signal counts, content-free events, evaluation
linking, bounded retention, resilience summaries, invalid inputs and reset. It
passes.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.4.7`.
