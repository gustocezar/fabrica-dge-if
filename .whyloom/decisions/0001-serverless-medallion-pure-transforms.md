---
id: DEC-0001
type: decision
title: Serverless-first DABs and pure-Python testable Medallion transforms
status: stable
date: 2026-12-22
targets:
  - databricks.yml
  - resources/orders_medallion.pipeline.yml
  - src/databricks_factory/transformations/orders_medallion.py
  - src/databricks_factory/pipelines/orders_sdp.py
  - src/databricks_factory/quality/dq_runner.py
constraints: []
supersedes: []
verified:
  - by: human:augustosilva
    at: "2026-12-22T18:12:44.271631+00:00"
---

## Context

Databricks Spark Declarative Pipelines (SDP) require cloud compute for live execution (L3), but agentic delivery loops need fast, deterministic, offline L1/L2 proof gates before touching shared workspaces. Additionally, Databricks CLI v1.31.0 `--strict` rejects the deprecated pipeline-level `development: true` field in favor of target-level `mode: development`.

## Decision

1. Keep Medallion business rules (deduplication by latest `updated_at`, SHA-256 PII hashing, quarantine rules, and Gold revenue aggregation) in pure Python (`orders_medallion.py`) validated by `pytest` and `dq_runner.py`.
2. Define Databricks pipelines with `serverless: true` and target-level `mode: development` in `databricks.yml`, omitting deprecated pipeline-level `development: true`.

## Rationale

Separating deterministic transformation logic from Spark/SDP orchestration allows sub-second L2 verification on every agent iteration, while aligning DABs to target-level deployment modes keeps `databricks bundle validate --strict` green with zero warnings.

## Alternatives

Running all transformations exclusively inside Databricks notebooks was rejected because it prevents offline deterministic L2 testing and slows down the DGE evidence loop.

## Consequences

- Every agent iteration produces deterministic L2 proofs locally in <1s.
- `databricks bundle validate --strict --target dev` passes with 0 warnings against `dbx-workshop`.
