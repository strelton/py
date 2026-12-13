# 0068 — Model serving and GPU health

## Context

PW7 adds model serving and GPU health to the Python SDK. Serving platforms
expose different environment variables, client modules and metric names. GPU
counters are useful only when they remain cheap, optional and free of tensor or
payload data. Production hosts may have no GPU, no NVML library or no
permission to read device counters.

## Decision

`strelton.ai.model_serving` detects vLLM, Triton, TorchServe, BentoML, Ray Serve
and Hugging Face TGI from environment keys and imported module names. It records
only the matched key names or module names, never their values. Health records
accept numeric metrics for queue depth, batch size, tokens per second, time to
first token, GPU memory, request totals and error totals. Negative, boolean and
non-finite values are dropped. Serving calls use the tracing span API and emit
duration, status and caller-supplied metrics.

`strelton.ai.gpu_health` accepts a provider callable and normalises NVML-style
device records into utilisation, memory, temperature, power, ECC errors,
throttle reasons and process attribution. The default provider imports
`pynvml` at call time, initialises NVML, reads counters and shuts NVML down. A
missing library, failed initialisation or failed counter returns an empty or
partial result instead of raising. No tensor, model weight or payload is read.

Both modules expose events with `type` values `model_serving`,
`model_serving_health` and `gpu_health`. Compatibility shims expose
`strelton.model_serving` and `strelton.gpu_health`.

## Consequences

- Hosts without GPUs run the same code and collect nothing.
- The GPU drill injects a provider, so CI does not need a GPU or NVML.
- Counter names are normalised, so dashboards do not depend on a vendor.
- Process attribution carries process ids and memory bytes, not command lines.
- The optional NVML import stays outside the runtime dependency set.
