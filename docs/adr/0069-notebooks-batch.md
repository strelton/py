# 0069 — Notebooks and batch platforms

## Context

PW7 adds notebooks and batch platforms. Notebook code often contains secrets,
customer data and cell outputs. Batch jobs process large datasets and must not
send records, schemas or payload samples. Both environments are detected from
environment variables and imported modules, but the SDK must not import their
libraries eagerly.

## Decision

`strelton.runtime.notebooks` detects Jupyter, Papermill, Databricks, SageMaker,
Vertex AI, Azure ML, Kaggle and Colab. Detection records only matched
environment key names or module names. Notebook jobs record cell count,
execution count, duration and status. Metadata drops source, code, cell, input,
output, stdout and stderr keys. Notebook privacy defaults keep source, outputs
and locals off and set consent to strict.

`strelton.runtime.batch` detects Spark, Ray, Dask, Flink and Beam. Batch job
events record task, stage, partition, record, failure and duration counts.
Metadata drops data, dataset, payload, records, rows, sample and schema keys.
The SDK does not read dataframes, RDDs, partitions or result sets.

Both modules expose compatibility shims at `strelton.notebooks` and
`strelton.batch`.

## Consequences

- Notebook and batch jobs produce runtime identity and job summaries without
  cell contents or data samples.
- Detection works before the platform library is imported.
- Drills run without Jupyter, Spark, Ray or any platform package installed.
- Users who need source or locals must use the existing explicit opt-ins, which
  remain allowlist-governed.
