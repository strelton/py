# PW7 vector store and ML runtime evidence

Date: 2026-12-13

`ai/vector_stores.py` adds `VectorStoreTelemetry`, `vector_store_span` and
`instrument_vector_call`. Calls record store, operation, duration, result count,
status and error type. No vectors, ids, collection names or query text are
stored. `detect_vector_store` maps module names for pgvector, Qdrant, Weaviate,
Pinecone, Chroma and FAISS. The decorator supports synchronous and asynchronous
functions and counts list, tuple, set and dict results unless a caller supplies
a counter. Retention is bounded by `max_calls`.

`ai/ml_runtime.py` adds `MLRuntimeMonitor` and `detect_ml_runtimes`. Detection
uses `importlib.util.find_spec` and distribution metadata without importing
torch, TensorFlow or JAX. Facts record device count, CUDA availability, device
names, compilation and recompilation counts, DataLoader workers and starvation,
OOM counts and the last allocated and reserved byte summary. No tensors or model
data are read. Retention is bounded by `max_frameworks`.

The `vector-stores` and `ml-runtime` drills check both paths, content-free
events, bounds, invalid inputs and reset. Both pass.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.4.8`.
