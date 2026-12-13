import json

from ingest.simulator import IngestServer

from strelton.transport import Priority, Transport, TransportConfig


def main() -> int:
    server = IngestServer().start()
    try:
        inline = Transport(
            TransportConfig(endpoint=server.base_url, mode="inline", max_retries=0)
        )
        inline_ok = inline.send({"message": "inline"})
        inline.close()
        threaded = Transport(
            TransportConfig(endpoint=server.base_url, mode="thread", max_retries=1)
        )
        threaded_ok = [
            threaded.send({"message": f"t{index}"}, Priority.ERROR)
            for index in range(3)
        ]
        threaded_flush = threaded.flush(5.0)
        threaded.close()
        at_exit = Transport(TransportConfig(endpoint=server.base_url, mode="at_exit"))
        at_exit_ok = at_exit.send({"message": "exit"})
        at_exit_flush = at_exit.flush(5.0)
        at_exit.close()
        dry = Transport(TransportConfig(endpoint=server.base_url, mode="dry_run"))
        dry_ok = dry.send({"message": "dry"})
        dry.close()
        received = server.requests()
        messages = [request["payload"].get("message") for request in received]
        fault_server = IngestServer(fault="status500").start()
        try:
            breaker = Transport(
                TransportConfig(
                    endpoint=fault_server.base_url,
                    mode="inline",
                    max_retries=1,
                    base_backoff=0.001,
                    max_backoff=0.002,
                    breaker_threshold=2,
                    breaker_reset=10.0,
                )
            )
            first = breaker.send({"message": "fault1"})
            second = breaker.send({"message": "fault2"})
            third = breaker.send({"message": "fault3"})
            breaker_stats = breaker.stats()
            fault_requests = len(fault_server.requests())
            breaker.close()
        finally:
            fault_server.stop()
        checks = {
            "inline": inline_ok and "inline" in messages,
            "threaded": all(threaded_ok)
            and threaded_flush
            and all(f"t{index}" in messages for index in range(3)),
            "at_exit": at_exit_ok and at_exit_flush and "exit" in messages,
            "dry_run": dry_ok and "dry" not in messages and dry.stats()["sent"] == 1,
            "sent": inline.stats()["sent"] >= 1
            and threaded.stats()["sent"] >= 3
            and at_exit.stats()["sent"] >= 1,
            "retry": breaker_stats["retries"] >= 1,
            "failed": breaker_stats["failed"] >= 2,
            "breaker": first is False
            and second is False
            and third is False
            and fault_requests == 4,
        }
        print(json.dumps(checks, sort_keys=True))
        return 0 if all(checks.values()) else 1
    finally:
        server.stop()


if __name__ == "__main__":
    raise SystemExit(main())
