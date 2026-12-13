# 0074 — Vector stores and ML runtime facts

## Context

PW7 adds vector-database spans and runtime facts for PyTorch, TensorFlow and
JAX. Vector payloads, ids and query text can contain tenant data. Importing
heavy ML frameworks to inspect them would violate the import budget. Both
features need bounded structures and content-free output.

## Decision

`strelton.ai.vector_stores` adds `VectorStoreTelemetry`, `vector_store_span`
and `instrument_vector_call`. Calls record store, operation, duration, result
count, status and error type. No vectors, ids, collection names or query text
are stored. `detect_vector_store` maps module names for pgvector, Qdrant,
Weaviate, Pinecone, Chroma and FAISS. The decorator supports synchronous and
asynchronous functions and counts list, tuple, set and dict results unless a
caller supplies a counter. Retention is bounded by `max_calls`.

`strelton.ai.ml_runtime` adds `MLRuntimeMonitor` and `detect_ml_runtimes`.
Detection uses `importlib.util.find_spec` and distribution metadata without
importing torch, TensorFlow or JAX. Facts record device count, CUDA
availability, device names, compilation and recompilation counts, DataLoader
workers and starvation, OOM counts and the last allocated and reserved byte
summary. No tensors or model data are read. Retention is bounded by
`max_frameworks`.

## Consequences

- Vector-store telemetry is content-free and cardinality-bounded.
- ML framework detection does not pay the import cost of the frameworks.
- OOM events carry byte summaries only.
- The `vector-stores` and `ml-runtime` drills exercise both paths and check
  that payload text does not appear in events.
