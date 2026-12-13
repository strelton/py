# 0065 — Opt-in attachments and print capture

## Context

The workbook requires attachments (PCAP-E32) and stdout/stderr capture (PCAP-L08)
without turning the SDK into a data vacuum. Both features can copy application
content into telemetry, so the default must be no capture and every capture path
needs a hard bound.

## Decision

Attachments use `AttachmentPolicy`. The default allows a small set of inert
content types, caps each payload at 1 MiB and each event at ten attachments.
`capture_attachment()` returns metadata only; base64 content is included only
when the caller passes `include_content=True`. Names must be plain file names,
so a caller cannot smuggle a path into an event.

Print capture is never installed by the global init path. `PrintCapture` is an
explicit context manager, tees by default so application output is not lost,
restores the original streams in `__exit__`, and stores at most 1000 lines and
64 KiB per capture. Lines pass through the always-on redactor before delivery.
A caller can disable echo or redaction, but redaction is on by default.

## Consequences

- The SDK never captures attachments or prints merely because it was imported.
- Large or unexpected types are rejected instead of truncated silently.
- Print capture adds per-character overhead; it is intended for short diagnostic
  windows, not continuous production use.
- The redactor is the same engine used for events; a miss is a privacy risk that
  the existing canary and redaction drills continue to cover.
