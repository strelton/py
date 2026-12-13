import secrets


def new_canary(prefix: str = "canary") -> str:
    return f"{prefix}_{secrets.token_hex(16)}"


def find_leaks(canaries: list[str], haystack: str) -> list[str]:
    return [canary for canary in canaries if canary in haystack]
