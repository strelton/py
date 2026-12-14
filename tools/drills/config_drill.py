import json
import logging

from strelton.config import Config, ConfigError, debug_logger, inspect

KEY = "bra_test_" + "d" * 24


def main() -> int:
    env = {
        "STRELTON_DSN": f"https://{KEY}@ingest.strelton.io/demo?environment=staging",
        "STRELTON_ENABLED": "true",
        "STRELTON_DEBUG": "1",
        "STRELTON_DRY_RUN": "yes",
        "STRELTON_SAMPLE_RATE": "0.25",
        "STRELTON_RELEASE": "1.2.3",
        "STRELTON_REGION": "eu",
        "STRELTON_SERVICE": "api",
        "STRELTON_LOG_LEVEL": "debug",
        "STRELTON_PROCESS_MODEL": "thread",
        "STRELTON_QUEUE_DIR": "/tmp/strelton",
        "STRELTON_PERF": "observe",
        "STRELTON_INIT": "auto",
        "STRELTON_REDACTION_KEYS_ADD": "custom_secret,other_secret",
        "STRELTON_REDACTION_PATTERNS_ADD": r"secret-[0-9]{4}",
        "STRELTON_REDACTION_ENTROPY": "false",
        "STRELTON_REDACTION_IP": "remove",
        "STRELTON_CONSENT_DEFAULT": "errors,logs",
        "STRELTON_BREADCRUMBS_LOGGING": "0",
        "STRELTON_MAX_BREADCRUMBS": "7",
    }
    config = Config.from_environment(env)
    connection = config.connection
    logger = debug_logger(config)
    report = inspect(config)
    platform = Config.from_environment(
        {
            "VERCEL_GIT_COMMIT_SHA": "a" * 40,
            "VERCEL_ENV": "preview",
        }
    )
    custom_host = Config.from_environment(
        {
            "STRELTON_DSN": f"https://{KEY}@collect.example.internal/demo",
            "STRELTON_ALLOWED_HOSTS": "collect.example.internal",
        }
    )
    custom_with_default = Config.from_environment(
        {
            "STRELTON_DSN": f"https://{KEY}@strelton.io/demo",
            "STRELTON_ALLOWED_HOSTS": "collect.example.internal",
        }
    )
    checks = {
        "enabled": config.enabled is True,
        "debug": config.debug is True,
        "dry_run": config.dry_run is True,
        "rate": config.sample_rate == 0.25,
        "environment": config.environment == "staging",
        "environment_source": config.environment_source == "connection",
        "release": config.release == "1.2.3",
        "release_source": config.release_source == "env:STRELTON_RELEASE",
        "detected_release": platform.release == "a" * 40
        and platform.release_source == "env:VERCEL_GIT_COMMIT_SHA",
        "detected_environment": platform.environment == "preview"
        and platform.environment_source == "env:VERCEL_ENV",
        "breadcrumbs_logging": config.breadcrumbs_logging is False,
        "max_breadcrumbs": config.max_breadcrumbs == 7,
        "region": config.region == "eu",
        "service": config.service == "api",
        "log_level": config.log_level == "DEBUG",
        "process_model": config.process_model == "thread",
        "queue_dir": config.queue_dir == "/tmp/strelton",
        "perf": config.perf == "observe",
        "init": config.init == "auto",
        "redaction_keys": config.redaction_keys_add
        == ("custom_secret", "other_secret"),
        "redaction_patterns": config.redaction_patterns_add
        == (r"secret-[0-9]{4}",),
        "redaction_entropy": config.redaction_entropy is False,
        "redaction_ip": config.redaction_ip == "remove",
        "consent_default": config.consent_default == ("errors", "logs"),
        "connection": connection is not None and connection.project == "demo",
        "allowed_hosts_env": custom_host.connection is not None
        and custom_host.connection.origin == "https://collect.example.internal",
        "allowed_hosts_keeps_default": custom_with_default.connection is not None,
        "logger": logger.name == "strelton" and logger.level == logging.DEBUG,
        "inspect": connection is not None
        and report["config"]["connection"]["key_fingerprint"]
        == connection.redacted()["key_fingerprint"],
        "no_key": KEY not in json.dumps(report),
        "invalid_rate": _raises(
            ConfigError, lambda: Config.from_environment({"STRELTON_SAMPLE_RATE": "2"})
        ),
        "invalid_perf": _raises(
            ConfigError, lambda: Config.from_environment({"STRELTON_PERF": "fast"})
        ),
        "defaults": Config.from_environment({}).enabled is True,
        "no_connection": Config.from_environment({}).connection is None,
    }
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


def _raises(expected, func) -> bool:
    try:
        func()
    except expected:
        return True
    except Exception:
        return False
    return False


if __name__ == "__main__":
    raise SystemExit(main())
