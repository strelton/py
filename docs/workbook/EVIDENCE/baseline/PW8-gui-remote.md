# PW8 GUI and remote profiling evidence

Date: 2026-12-13

`integrations/gui.py` adds `GuiFramework`, `detect_gui_framework`,
`GuiExceptionHooks` and `install_gui_hooks`. Detection reads loaded module
names only. Hooks chain `sys.excepthook`, a Tkinter
`report_callback_exception` wrapper and a Qt `notify` wrapper. No GUI library
is imported. The default `metadata_only` event omits messages, notes and frames;
`stack` mode adds normalised frames. Widget text and document contents are never
read.

`observability/remote_profile.py` adds `RemoteProfileRequest`,
`RemoteProfileSample`, `RemoteProfileResult`, `RemoteProfiler` and
`remote_profile_event`. A request names the process, interval, duration,
approval id and bounds. The sender is injected, so the SDK does not read process
memory or open privileged files. Responses are parsed into module, function,
line and count rows; extra keys are ignored. Denied, invalid and sender-error
responses return status without exception messages.

Drills `gui-frameworks` and `remote-profile` pass. The GUI drill checks Qt and
Tkinter detection, hook chaining, uninstall and metadata-only privacy. The
remote drill checks approval, denied and error statuses, sample bounds, dropped
rows and payload absence.

Version: `strelton.__version__`, `packages/strelton/pyproject.toml`, `uv.lock`
and the hello drill report `0.5.2`.
