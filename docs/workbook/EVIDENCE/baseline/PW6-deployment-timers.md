# PW6 deployment and timer evidence

Date: 2026-12-13

## Deployment detection

`runtime/deployment.py` detects AWS Lambda, Azure Functions, Vercel, Netlify,
Modal, Cloud Run, Fly, Railway, Render, Heroku, Kubernetes, GitHub Actions and
Docker. It records environment and release through `core.environment.detect`,
selects a flush policy (`invocation`, `request`, `process`, `atexit`) and
detects PyInstaller, Nuitka, cx_Freeze-style frozen and Briefcase layouts.

The `deployment` drill checks every platform, precedence, frozen detection,
metadata allowlisting and the emitted event. It passes.

## Timers

`runtime/timers.py` parses five-field cron schedules, including lists, ranges,
steps, Sunday `7` and day-of-month/day-of-week OR semantics. `timer_event`
records a timer without command text. The `timers` drill checks matching,
`next_after`, invalid input and the event shape. It passes.

## Data apps

`integrations/data_apps.py` now has decorators for Streamlit, Gradio, Dash,
Panel, NiceGUI, Reflex and Shiny. The `data-apps` drill exercises all seven.
