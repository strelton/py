# ADR-0040 — Wizard v1: Detection, Preview, Apply, Verify and Undo

Status: accepted
Date: 2026-12-13

## Context

Workbook P-039 and section 8.3 require a wizard for Django, Flask, FastAPI, Celery and Lambda with preview, verify and undo, plus drills for the framework recipes.

## Decision

- `detect_project` scans common dependency and entrypoint files and reports the supported frameworks it finds.
- `plan_wizard` chooses the first existing candidate entrypoint for the framework. If none exists it creates `strelton_bootstrap.py`.
- The planned change appends a marker and an `import strelton` plus `strelton.init()` block. It never rewrites existing lines.
- `preview` renders a unified diff.
- `apply` refuses to write if a target changed after the plan was made. It stores the previous content under `.strelton/backups/<id>/` with a JSON manifest, then writes the new content.
- `verify` checks that every target exists and contains the marker. It does not execute the application or wait for a real event.
- `undo` restores the in-memory plan. `undo_last` reads the newest backup manifest and restores it, so undo works from a new process.
- The CLI exposes `strelton wizard detect`, `plan`, `apply` and `undo`, all with `--json`.

## Consequences and limits

- The recipes append an initialisation block; they do not edit Django settings, Flask app factories, FastAPI lifespan, Celery signals or Lambda handler configuration.
- Dependency files and deployment manifests are not modified.
- Verification is a content check, not a sandboxed run or a confirmed first event.
- The plan contains one change. Multi-file framework recipes are future work.
