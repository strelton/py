# 0079 — GUI hooks and host-agent profiling

## Context

PW8 adds GUI frameworks and optional out-of-process profiling. GUI event loops
catch exceptions outside `sys.excepthook`, and notebooks or desktop apps may
contain private widget text or document contents. Out-of-process profiling
needs host privileges and explicit approval, and must return stacks only.

## Decision

`strelton.integrations.gui` adds `GuiFramework`, `detect_gui_framework`,
`GuiExceptionHooks` and `install_gui_hooks`. Detection reads loaded module
names only. Hooks chain `sys.excepthook`, a Tkinter
`report_callback_exception` wrapper and a Qt `notify` wrapper. No GUI library
is imported. The default `metadata_only` event omits messages, notes and frames;
`stack` mode adds normalised frames. Widget text and document contents are never
read.

`strelton.observability.remote_profile` adds `RemoteProfileRequest`,
`RemoteProfileSample`, `RemoteProfileResult`, `RemoteProfiler` and
`remote_profile_event`. A request names the process, interval, duration,
approval id and bounds. The sender is injected, so the SDK does not read process
memory or open privileged files. Responses are parsed into module, function,
line and count rows; extra keys are ignored. Denied, invalid and sender-error
responses return status without exception messages.

## Consequences

- GUI apps get exception coverage without importing Qt, Tkinter, Kivy or wx.
- GUI events are metadata-only by default.
- Remote profiling is opt-in and requires an approval id.
- Remote results are bounded and contain stacks only.
- Drills `gui-frameworks` and `remote-profile` check detection, hooks, privacy,
  approval, bounds and error paths.
