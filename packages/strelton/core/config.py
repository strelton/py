import logging
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from strelton import __version__
from strelton.runtime.process import process_identity

from .connection import DEFAULT_ALLOWED_HOSTS, Connection
from .connection import from_environment as connection_from_environment
from .environment import detect

_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
_PROCESS_MODELS = {"auto", "thread", "inline", "atexit", "hostagent"}
_PERF_MODES = {"off", "observe", "advise"}
_INIT_MODES = {"auto", "manual"}


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    enabled: bool = True
    debug: bool = False
    dry_run: bool = False
    sample_rate: float = 1.0
    environment: str = "production"
    release: str = ""
    environment_source: str = ""
    release_source: str = ""
    region: str = ""
    service: str = ""
    log_level: str = "INFO"
    process_model: str = "auto"
    queue_dir: str = ""
    importtime_path: str = ""
    host_agent_socket: str = ""
    tunnel: str = ""
    profiling: bool = False
    perf: str = "off"
    init: str = "manual"
    tracing_enabled: bool = False
    traces_sample_rate: float = 0.1
    redaction_keys_add: tuple[str, ...] = ()
    redaction_patterns_add: tuple[str, ...] = ()
    redaction_entropy: bool = True
    redaction_ip: str = "truncate"
    consent_default: tuple[str, ...] = ()
    ignore_errors: tuple[str, ...] = ()
    control_flow: str = "drop"
    dedupe_window: float = 60.0
    dedupe_max_entries: int = 1000
    breadcrumbs_logging: bool = True
    breadcrumbs_http: bool = True
    breadcrumbs_db: bool = True
    max_breadcrumbs: int = 100
    connection: Optional[Connection] = None

    @classmethod
    def from_environment(
        cls,
        env: Optional[Mapping[str, str]] = None,
        *,
        allowed_hosts: Optional[Sequence[str]] = None,
    ) -> "Config":
        values = dict(os.environ if env is None else env)
        if allowed_hosts is None:
            configured = values.get("STRELTON_ALLOWED_HOSTS", "")
            extra_hosts = tuple(
                host.strip() for host in configured.split(",") if host.strip()
            )
            allowed_hosts = tuple(
                dict.fromkeys((*DEFAULT_ALLOWED_HOSTS, *extra_hosts))
            )
        connection = None
        if values.get("STRELTON_DSN") or values.get("STRELTON_KEY"):
            connection = connection_from_environment(values, allowed_hosts=allowed_hosts)
        detection = detect(values)
        explicit_environment = values.get("STRELTON_ENVIRONMENT")
        explicit_release = values.get("STRELTON_RELEASE")
        environment = (
            explicit_environment
            or (
                connection.environment
                if connection and connection.environment != "production"
                else ""
            )
            or detection.environment
        )
        release = (
            explicit_release
            or (connection.release if connection else "")
            or detection.release
        )
        if explicit_environment:
            environment_source = "env:STRELTON_ENVIRONMENT"
        elif connection and connection.environment != "production":
            environment_source = "connection"
        else:
            environment_source = detection.environment_source
        if explicit_release:
            release_source = "env:STRELTON_RELEASE"
        elif connection and connection.release:
            release_source = "connection"
        else:
            release_source = detection.release_source
        return cls(
            enabled=_bool(values.get("STRELTON_ENABLED"), True),
            debug=_bool(values.get("STRELTON_DEBUG"), False),
            dry_run=_bool(values.get("STRELTON_DRY_RUN"), False),
            sample_rate=_rate(values.get("STRELTON_SAMPLE_RATE"), 1.0),
            environment=environment,
            release=release,
            environment_source=environment_source,
            release_source=release_source,
            region=values.get("STRELTON_REGION")
            or (connection.region if connection else ""),
            service=values.get("STRELTON_SERVICE", ""),
            log_level=_choice(values.get("STRELTON_LOG_LEVEL"), _LOG_LEVELS, "INFO", upper=True),
            process_model=_choice(
                values.get("STRELTON_PROCESS_MODEL"), _PROCESS_MODELS, "auto"
            ),
            queue_dir=values.get("STRELTON_QUEUE_DIR", ""),
            importtime_path=values.get("STRELTON_IMPORTTIME_PATH", ""),
            host_agent_socket=values.get("STRELTON_HOST_AGENT_SOCKET", ""),
            tunnel=values.get("STRELTON_TUNNEL", ""),
            profiling=_bool(values.get("STRELTON_PROFILING"), False),
            perf=_choice(values.get("STRELTON_PERF"), _PERF_MODES, "off"),
            init=_choice(values.get("STRELTON_INIT"), _INIT_MODES, "manual"),
            tracing_enabled=_bool(
                values.get("STRELTON_TRACING")
                or values.get("STRELTON_TRACING_ENABLED"),
                False,
            ),
            traces_sample_rate=_rate(
                values.get("STRELTON_TRACES_SAMPLE_RATE"), 0.1
            ),
            redaction_keys_add=_csv(values.get("STRELTON_REDACTION_KEYS_ADD")),
            redaction_patterns_add=_csv(
                values.get("STRELTON_REDACTION_PATTERNS_ADD")
            ),
            redaction_entropy=_bool(
                values.get("STRELTON_REDACTION_ENTROPY"), True
            ),
            redaction_ip=_choice(
                values.get("STRELTON_REDACTION_IP"),
                {"keep", "truncate", "remove"},
                "truncate",
            ),
            consent_default=_csv(values.get("STRELTON_CONSENT_DEFAULT")),
            ignore_errors=_csv(values.get("STRELTON_IGNORE_ERRORS")),
            control_flow=_choice(
                values.get("STRELTON_CONTROL_FLOW"),
                {"drop", "capture"},
                "drop",
            ),
            dedupe_window=_bounded_float(
                values.get("STRELTON_DEDUPE_WINDOW"), 60.0, 0.0, 3600.0
            ),
            dedupe_max_entries=_bounded_int(
                values.get("STRELTON_DEDUPE_MAX_ENTRIES"), 1000, 1, 100000
            ),
            breadcrumbs_logging=_bool(
                values.get("STRELTON_BREADCRUMBS_LOGGING"), True
            ),
            breadcrumbs_http=_bool(values.get("STRELTON_BREADCRUMBS_HTTP"), True),
            breadcrumbs_db=_bool(values.get("STRELTON_BREADCRUMBS_DB"), True),
            max_breadcrumbs=_bounded_int(
                values.get("STRELTON_MAX_BREADCRUMBS"), 100, 0, 10000
            ),
            connection=connection,
        )

    def redacted(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "debug": self.debug,
            "dry_run": self.dry_run,
            "sample_rate": self.sample_rate,
            "environment": self.environment,
            "release": self.release,
            "environment_source": self.environment_source,
            "release_source": self.release_source,
            "region": self.region,
            "service": self.service,
            "log_level": self.log_level,
            "process_model": self.process_model,
            "queue_dir": self.queue_dir,
            "importtime_path": self.importtime_path,
            "host_agent_socket": self.host_agent_socket,
            "tunnel": self.tunnel,
            "profiling": self.profiling,
            "perf": self.perf,
            "init": self.init,
            "tracing_enabled": self.tracing_enabled,
            "traces_sample_rate": self.traces_sample_rate,
            "redaction_keys_add": list(self.redaction_keys_add),
            "redaction_patterns_add": list(self.redaction_patterns_add),
            "redaction_entropy": self.redaction_entropy,
            "redaction_ip": self.redaction_ip,
            "consent_default": list(self.consent_default),
            "ignore_errors": list(self.ignore_errors),
            "control_flow": self.control_flow,
            "dedupe_window": self.dedupe_window,
            "dedupe_max_entries": self.dedupe_max_entries,
            "breadcrumbs_logging": self.breadcrumbs_logging,
            "breadcrumbs_http": self.breadcrumbs_http,
            "breadcrumbs_db": self.breadcrumbs_db,
            "max_breadcrumbs": self.max_breadcrumbs,
            "connection": self.connection.redacted() if self.connection else None,
        }


def _bounded_int(
    value: Optional[str], default: int, minimum: int, maximum: int
) -> int:
    if value is None:
        return default
    text = value.strip()
    if not text:
        return default
    try:
        number = int(text)
    except ValueError as exc:
        raise ConfigError("value must be an integer") from exc
    if not minimum <= number <= maximum:
        raise ConfigError(f"value must be between {minimum} and {maximum}")
    return number


def _bounded_float(
    value: Optional[str], default: float, minimum: float, maximum: float
) -> float:
    if value is None:
        return default
    text = value.strip()
    if not text:
        return default
    try:
        number = float(text)
    except ValueError as exc:
        raise ConfigError("value must be a number") from exc
    if not minimum <= number <= maximum:
        raise ConfigError(f"value must be between {minimum} and {maximum}")
    return number


def _bool(value: Optional[str], default: bool) -> bool:
    if value is None:
        return default
    text = value.strip()
    if not text:
        return default
    return text.lower() in {"1", "true", "yes", "on"}


def _csv(value: Optional[str]) -> tuple[str, ...]:
    if value is None:
        return ()
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _rate(value: Optional[str], default: float) -> float:
    if value is None:
        return default
    text = value.strip()
    if not text:
        return default
    try:
        rate = float(text)
    except ValueError as exc:
        raise ConfigError("STRELTON_SAMPLE_RATE must be a number") from exc
    if not 0.0 <= rate <= 1.0:
        raise ConfigError("STRELTON_SAMPLE_RATE must be between 0 and 1")
    return rate


def _choice(
    value: Optional[str],
    allowed: set[str],
    default: str,
    *,
    upper: bool = False,
) -> str:
    if value is None:
        return default
    text = value.strip()
    if not text:
        return default
    candidate = text.upper() if upper else text.lower()
    if candidate not in allowed:
        raise ConfigError(f"expected one of {sorted(allowed)}, got {value!r}")
    return candidate


def debug_logger(config: Config, name: str = "strelton") -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, config.log_level, logging.INFO))
    if config.debug:
        if not any(
            isinstance(handler, logging.StreamHandler) for handler in logger.handlers
        ):
            handler = logging.StreamHandler()
            handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
            )
            logger.addHandler(handler)
    elif not logger.handlers:
        logger.addHandler(logging.NullHandler())
    return logger


def inspect(config: Config) -> dict[str, Any]:
    identity = process_identity()
    return {
        "version": __version__,
        "config": config.redacted(),
        "process": {
            "pid": identity.pid,
            "ppid": identity.ppid,
            "process_id": identity.process_id,
            "model": identity.model,
        },
    }


__all__ = ["Config", "ConfigError", "debug_logger", "inspect"]
