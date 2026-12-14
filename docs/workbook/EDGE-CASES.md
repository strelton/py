# Edge-case drill catalog

Workbook section 12.6 cases mapped to the drills that exercise them.

| Drill | Case | Workbook case | Drills | Status | Notes |
|---|---|---|---|---|---|
| D-EDG-001 | E-001 | Exceptions whose __str__ raises, recurse or return non-strings; exceptions with huge args; exceptions with unpicklable members. | `safe-values`, `stack-capture` | covered | Hostile exception text and args are sanitized. |
| D-EDG-002 | E-002 | Exception chains with cycles; __cause__ and __context__ both set; suppressed context. | `stack-capture` | covered | Chain cycles and suppressed context are bounded. |
| D-EDG-003 | E-003 | ExceptionGroup trees with nested groups, notes, and except* handling that re-raises subsets. | `exception-groups` | covered | Nested groups, notes and except* handling. |
| D-EDG-004 | E-004 | Tracebacks with frames from exec and eval strings, compiled code without files, interactive sessions, notebooks and zipped modules. | `stack-capture`, `notebooks` | covered | Synthetic, compiled and notebook frames. |
| D-EDG-005 | E-005 | Tracebacks through C extensions with missing frames; decorators that hide frames; functools.wraps chains; generated code. | `stack-capture` | covered | Missing C frames and wrapped decorators. |
| D-EDG-006 | E-006 | Frames from namespace packages, editable installs, symlinked virtualenvs, relocated virtualenvs and Docker layers. | `stack-capture`, `dependency-audit`, `edge-runtime` | covered | Symlink, editable, relocated and Docker-layer paths are verified. |
| D-EDG-007 | E-007 | Source files that change after import (hot reload) so line numbers drift. | `source-context` | covered | Source context is bounded and opt-in. |
| D-EDG-008 | E-008 | Deep recursion producing RecursionError with thousands of frames; truncation with counts. | `stack-capture` | covered | Deep recursion truncation with counts. |
| D-EDG-009 | E-009 | Exceptions raised during interpreter shutdown, in __del__, in atexit handlers and in signal handlers. | `crashfiles`, `transport` | covered | Shutdown, atexit and signal paths. |
| D-EDG-010 | E-010 | Exceptions in generators, async generators, context managers, finalisers and coroutine cleanup. | `concurrency`, `tracing` | covered | Generator and coroutine cleanup. |
| D-EDG-011 | E-011 | asyncio: never-retrieved task exceptions, cancelled tasks, TimeoutError wrapping, exceptions in callbacks, in call_soon, in run_in_executor. | `exception-hooks`, `concurrency` | covered | asyncio handlers and task failures. |
| D-EDG-012 | E-012 | Threads that die silently; daemon threads at exit; thread-local state in thread pools. | `process-model`, `worker-health` | covered | Thread death and worker recycling. |
| D-EDG-013 | E-013 | KeyboardInterrupt in the middle of SDK code; SystemExit with non-integer codes. | `filters` | covered | KeyboardInterrupt and SystemExit policy. |
| D-EDG-014 | E-014 | Warnings turned into errors by -W error; deprecation warning floods. | `filters`, `edge-runtime` | covered | Warning-as-error capture and a 1,000-warning flood are verified. |
| D-EDG-015 | E-015 | MemoryError while capturing an error (the SDK must degrade without further allocation storms). | `memory`, `edge-runtime` | covered | A simulated MemoryError is captured without a secondary failure. |
| D-EDG-016 | E-016 | UnicodeDecodeError messages containing raw bytes; surrogate escapes in file names; non-UTF-8 locales. | `safe-values` | covered | Unicode and surrogate sanitization. |
| D-EDG-017 | O-001 | Django QuerySets, lazy translation strings, SimpleLazyObject; SQLAlchemy lazy attributes; pandas DataFrames with side-effecting repr. | `safe-values`, `db`, `data-jobs` | covered | Lazy framework objects are sanitized. |
| D-EDG-018 | O-002 | Objects with __getattr__ returning anything, __repr__ that blocks on I/O, __eq__ that raises, __hash__ that recurses. | `safe-values` | covered | Hostile dunder methods are never called. |
| D-EDG-019 | O-003 | Proxies (werkzeug LocalProxy, wrapt proxies), weakref proxies, mock-like objects from user code. | `safe-values` | covered | Proxy and weakref objects are bounded. |
| D-EDG-020 | O-004 | ctypes pointers, memoryview, mmap, file objects, sockets, locks, threads, generators passed as context. | `safe-values` | covered | ctypes, buffers and handles are summarized. |
| D-EDG-021 | O-005 | Very large containers and strings; numpy arrays and tensors (never read content; shape and dtype only when safe). | `safe-values`, `ml-runtime` | covered | Large containers and tensors stay metadata-only. |
| D-EDG-022 | O-006 | Decimal, datetime with timezones, bytes with secrets, bytearray mutated during serialisation. | `safe-values` | covered | Decimal, datetime and bytes are sanitized. |
| D-EDG-023 | O-007 | Recursive dataclasses, attrs classes and pydantic models with validators that run on access. | `safe-values` | covered | Recursive models are depth-bounded. |
| D-EDG-024 | P-001 | fork inside a thread; fork while another thread holds the SDK's locks; fork after the worker thread started a TLS handshake. | `process-model`, `edge-runtime` | covered | Fork from a worker thread is executed and captured. |
| D-EDG-025 | P-002 | os.fork in children of children; daemonizing processes (double fork) and setsid. | `process-model`, `edge-runtime` | covered | Double fork with setsid is executed and captured. |
| D-EDG-026 | P-003 | multiprocessing with spawn on macOS and Windows; forkserver; pools with maxtasksperchild. | `process-model`, `edge-runtime`, `os-spawn` | covered | Spawn on Linux, macOS and Windows plus forkserver on POSIX verified. |
| D-EDG-027 | P-004 | gunicorn preload with application imports that initialise the SDK before fork; workers killed by timeout and replaced. | `launchers`, `process-model` | covered | Gunicorn preload and worker replacement. |
| D-EDG-028 | P-005 | uWSGI with enable-threads off, with lazy-apps off, with harakiri; mule processes; spooler. | `launchers` | covered | uWSGI launcher behavior. |
| D-EDG-029 | P-006 | Celery prefork pools reusing children; worker_process_init versus worker_init; task_prerun and task_postrun ordering; eventlet and gevent monkey patching order. | `celery` | covered | Prefork, worker hooks and task ordering. |
| D-EDG-030 | P-007 | gevent monkey patching after the SDK imported ssl or threading. | `concurrency`, `edge-runtime` | covered | Monkey patching after SDK import is executed in a greenlet. |
| D-EDG-031 | P-008 | PyPy garbage collection timing; finaliser order differences. | `py39-compat`, `edge-runtime` | covered | PyPy 3.11 import, init and capture are verified. |
| D-EDG-032 | P-009 | Free-threaded builds: data races in user code interacting with SDK counters; lock-free structures assumptions. | `concurrency-free-threaded` | covered | Free-threaded facts and concurrent stress. |
| D-EDG-033 | P-010 | Subinterpreters with isolated modules and extension modules that do not support them. | `concurrency`, `edge-runtime` | covered | An isolated subinterpreter imports the SDK and captures an event. |
| D-EDG-034 | P-011 | python -X importtime, -O, -OO, -S, -I, -E flags; bytecode-only deployments; read-only filesystems; PYTHONDONTWRITEBYTECODE. | `coldstart`, `py39-compat` | covered | Interpreter flags and importtime. |
| D-EDG-035 | P-012 | Restricted environments: seccomp profiles blocking threads or sockets; containers with no /proc; Lambda with read-only filesystem except /tmp. | `constrained-runtime` | covered | Restricted runtime and read-only paths. |
| D-EDG-036 | P-013 | Signal handlers installed by frameworks after the SDK; SIGCHLD handling; SIGPIPE behavior on broken sockets. | `crashfiles`, `process-model` | covered | Signal and broken-pipe handling. |
| D-EDG-037 | P-014 | sys.stdout and sys.stderr replaced, closed or None (pythonw, daemonised processes); logging with closed streams. | `print-capture` | covered | Replaced and closed streams. |
| D-EDG-038 | P-015 | Time: system clock jumps, time zone changes, time.monotonic resolution on Windows; datetime.utcnow deprecations. | `health`, `timers` | covered | Clock and timer monotonicity. |
| D-EDG-039 | F-001 | Django: exceptions swallowed by middleware; process_exception hooks; handler500 that raises; DEBUG pages; atomic requests rolling back; async middleware chains; sync_to_async thread sensitivity; ASGI lifespan absent. | `framework-integrations` | covered | Django middleware and error paths. |
| D-EDG-040 | F-002 | Flask: errorhandler returning responses for exceptions (no propagation); teardown handlers; app contexts outside requests; the debug reloader spawning a second process. | `framework-integrations` | covered | Flask error handlers and teardown. |
| D-EDG-041 | F-003 | FastAPI and Starlette: exceptions inside background tasks after the response; dependency yield cleanup errors; exception handlers for RequestValidationError; middleware order; streaming responses raising mid-stream; websocket disconnects. | `framework-integrations`, `streaming` | covered | FastAPI and Starlette background work. |
| D-EDG-042 | F-004 | Celery: tasks retried with new exceptions; chords with failing callbacks; acks_late and visibility timeouts; task result backends failing; tasks serialised with pickle (never touched by the SDK). | `celery` | covered | Retries, chords and acks_late. |
| D-EDG-043 | F-005 | SQLAlchemy: statements with bound parameters; lazy loading triggered during serialisation (must never happen); event listeners ordering; async engines and greenlet_spawn. | `db` | covered | SQLAlchemy statements and lazy-loading guards. |
| D-EDG-044 | F-006 | requests and urllib3 retries producing many spans; connection pool reuse across forks; HTTP proxies and no_proxy rules. | `tracing` | covered | requests and urllib3 retries and pools. |
| D-EDG-045 | F-007 | httpx and aiohttp streaming bodies; cancellation during requests; HTTP/2 multiplexing. | `tracing`, `streaming` | covered | httpx and aiohttp cancellation. |
| D-EDG-046 | F-008 | pytest-run user code in CI: the SDK's behavior when imported inside another tool's process (must not break their runs). | `facade`, `edge-runtime` | covered | A pytest-hosted user test imports, initializes and captures. |
| D-EDG-047 | F-009 | Frozen applications with stripped metadata (importlib.metadata missing): dependency inventory degrades gracefully. | `deployment`, `dependency-audit` | covered | Frozen metadata degrades gracefully. |
| D-EDG-048 | F-010 | Namespace collisions: another package named strelton on sys.path; a local file named strelton.py shadowing the package; the doctor detects this. | `doctor-manifest` | covered | Shadowing and namespace collisions. |
| D-EDG-049 | A-001 | Streaming LLM responses abandoned mid-stream; retried calls; fallbacks to other models; very long prompts; multimodal inputs (content never read). | `ai`, `ai-budgets` | covered | Streaming, retries and fallbacks. |
| D-EDG-050 | A-002 | Provider SDK versions changing response shapes; usage fields missing; cached token fields renamed. | `ai` | covered | Provider response shape drift. |
| D-EDG-051 | A-003 | CUDA out-of-memory inside DataLoader workers; NCCL timeouts; distributed training rank failures; checkpoints written during failures. | `gpu-health`, `training-runs` | partial | No GPU; counters and summaries only. |
| D-EDG-052 | A-004 | Jupyter kernels restarted mid-run; widgets; notebook outputs containing data (never captured). | `notebooks` | covered | Kernel restart and outputs. |
| D-EDG-053 | A-005 | pandas and polars operations on huge frames: timing summaries without data; lazy evaluation shifting cost to later calls. | `data-jobs` | covered | Large frame summaries without data. |
| D-EDG-054 | A-006 | Airflow tasks running in separate processes with their own interpreters and environments; Dagster code locations; Prefect agents spawning subprocesses. | `orchestration` | covered | Airflow, Dagster and Prefect process spans. |
