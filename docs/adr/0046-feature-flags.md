# ADR-0046 — Feature Flags

Status: accepted
Date: 2026-12-13

## Context

Workbook P-066 and PCAP-X04 require deterministic feature flags with user and tenant targeting.

## Decision

- `FeatureContext` carries hashed user, tenant and session identifiers plus targeting attributes.
- `FeatureFlag` defines variants, a default variant, a rollout fraction and an enabled switch.
- `FeatureFlagClient` buckets by SHA-256 over salt, namespace, flag key and identity. The rollout bucket and the variant bucket use separate namespaces.
- Missing flags, disabled flags, contexts without identity and out-of-rollout users return the default variant with an explicit reason.
- The client exposes `resolve_boolean_value`, `resolve_string_value` and `resolve_object_value` with OpenFeature-style names, but does not depend on the OpenFeature SDK.

## Consequences and limits

- No flag data is fetched remotely; callers supply definitions.
- Evaluation is deterministic for a given salt, key and identity.
- The client does not expose raw identifiers in evaluations.
- There is no exposure event emission or provider lifecycle.
