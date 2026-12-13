# PW7 notebooks and batch evidence

Date: 2026-12-13

## Notebooks

`runtime/notebooks.py` detects Jupyter, Papermill, Databricks, SageMaker,
Vertex AI, Azure ML, Kaggle and Colab from environment keys and imported
modules. Detection records only matched key names or module names. Notebook
jobs record cell count, execution count, duration and status. Metadata drops
source, code, cell, input, output, stdout and stderr keys. Privacy defaults
keep source, outputs and locals off and set consent to strict.

The `notebooks` drill checks environment detection, module detection, unknown
detection, `is_notebook`, privacy defaults, event shape, metadata filtering
and invalid metrics. It passes without Jupyter installed.

## Batch

`runtime/batch.py` detects Spark, Ray, Dask, Flink and Beam. Batch job events
record task, stage, partition, record, failure and duration counts. Metadata
drops data, dataset, payload, records, rows, sample and schema keys. The SDK
does not read dataframes, RDDs, partitions or result sets.

The `batch` drill checks environment detection, module detection, unknown
detection, metrics, event shape, metadata filtering and invalid metrics. It
passes without Spark, Ray or Dask installed.

## Version

`strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock` and the
hello drill report `0.4.3`.
