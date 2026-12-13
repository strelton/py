# 0073 — AI safety, evaluation and resilience signals

## Context

PW7 adds prompt-injection counts, evaluation hooks and model fallback
visibility. Prompts and model outputs can contain tenant data. Signals must be
useful without storing or emitting prompt text, and every structure needs a
bound so long-running processes cannot grow without limit.

## Decision

`strelton.ai.prompt_signals` adds `PromptSignalCounter`. It lowercases at most
`max_chars` of each string and matches fixed phrase sets for instruction
override, system-prompt requests, role escape, jailbreak, tool abuse and encoded
payloads. It stores only per-category counts and observation totals. The event
contains no matched text, prompt text or input.

`strelton.ai.evaluations` adds `EvaluationHooks`. Each entry links a call id, a
short label, an optional score between zero and one and an optional user hash.
The deque is bounded by `max_entries`. Summaries contain label counts, average
score, linked call count and the retention bound.

`strelton.ai.model_resilience` adds `ModelResilience`. Attempts record provider,
model, status, attempt number, duration, retry delay and error type. Fallbacks
record the model path. Summaries contain attempts, retries, rate limits, errors,
timeouts, fallback paths, model counts, average duration and maximum retry
delay. Events contain no prompt or completion content.

## Consequences

- Prompt text is read only for local phrase matching and is never retained.
- Evaluation labels and call ids are bounded and content-free.
- Resilience summaries explain retries and fallbacks without request bodies.
- All three structures have explicit retention bounds.
- The drill checks event content for prompt leakage and invalid inputs.
