import json

from ingest.simulator import IngestServer

import strelton
from strelton import telemetry
from strelton.remote_config import RemoteConfig

KEY = "bra_test_" + "w" * 24


def main() -> int:
    checks: dict[str, bool] = {}
    server = IngestServer().start()
    try:
        telemetry.reset()
        ceiling = RemoteConfig(
            3,
            0.0,
            9999999999.0,
            {"sample_rate": 1.0, "traces_sample_rate": 1.0, "max_breadcrumbs": 1000},
            {"errors": 1.0, "traces": 1.0},
        )
        checks["init"] = strelton.init(
            f"http://{KEY}@127.0.0.1:{server.port}/demo",
            mode="inline",
            sample_rate=0.25,
            traces_sample_rate=0.1,
            remote_config=ceiling,
        )
        applied = strelton.get_remote_config()
        checks["ceiling"] = (
            applied["version"] == 3
            and applied["effective"]["errors"] == 0.25
            and applied["effective"]["traces"] == 0.1
            and applied["effective"]["breadcrumbs"] == 100
        )

        strelton.close()
        telemetry.reset()
        checks["reinit"] = strelton.init(
            f"http://{KEY}@127.0.0.1:{server.port}/demo",
            mode="inline",
            sample_rate=1.0,
            traces_sample_rate=1.0,
            remote_config=RemoteConfig(
                4,
                0.0,
                9999999999.0,
                {},
                {"errors": 0.0, "traces": 0.0},
            ),
        )
        strelton.capture_message("must be sampled out")
        checks["drop"] = (
            len(server.requests()) == 0
            and strelton.get_telemetry()["drops"].get("sample") == 1
        )

        strelton.apply_remote_config(
            RemoteConfig(
                5,
                0.0,
                9999999999.0,
                {},
                {"errors": 1.0, "traces": 1.0},
            )
        )
        strelton.capture_message("must be delivered")
        strelton.flush(2.0)
        checks["resume"] = (
            len(server.requests()) == 1
            and strelton.get_remote_config()["version"] == 5
            and strelton.get_telemetry()["drops"].get("sample") == 1
        )
    finally:
        strelton.close()
        server.stop()
    print(json.dumps(checks, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
