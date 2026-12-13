# PW7 model serving and GPU health evidence

Date: 2026-12-13

## Model serving

`ai/model_serving.py` detects vLLM, Triton, TorchServe, BentoML, Ray Serve and
Hugging Face TGI from environment keys and imported modules. Detection records
only matched key names or module names. Health fields cover queue depth, batch
size, tokens per second, time to first token, GPU memory, request totals and
error totals. Negative, boolean and non-finite values become `None`.
`instrument_model_serving` emits a span and an event with duration, status and
caller metrics.

The `model-serving` drill checks environment detection, module detection,
unknown detection, metric clamping, metadata, health events, successful calls
and failed calls. It passes.

## GPU health

`ai/gpu_health.py` normalises NVML-style device records. The default provider
imports `pynvml` only at call time and returns an empty tuple when the library,
NVML or permissions are unavailable. Device records include utilisation,
memory, temperature, power, ECC errors, throttle reasons and process ids with
memory bytes. No tensor, model weight or command line is read.

The `gpu-health` drill injects a provider with two devices and an invalid
entry. It checks normalisation, clamping, throttle parsing, process filtering
and the event shape. It passes without a GPU or NVML installed.

## Version

`strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock` and the
hello drill report `0.4.2`.
