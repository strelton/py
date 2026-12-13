from __future__ import annotations

import ipaddress
import math
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Optional

_MARKER = "[Filtered]"
_TRUNCATED = "...[truncated]"
_MAX_STRING = 4096
_MAX_SCAN = 32768
_MAX_DEPTH = 8
_MAX_ITEMS = 200
_BUDGET_SECONDS = 0.05

_DEFAULT_DENY_KEYS = frozenset(
    {
        "accountnumber",
        "accesstoken",
        "aadhaar",
        "apikey",
        "auth",
        "authorization",
        "bankaccount",
        "cardnumber",
        "clientsecret",
        "connectionstring",
        "cookie",
        "creditcard",
        "cvc",
        "cvv",
        "dsn",
        "idtoken",
        "jwt",
        "key",
        "otp",
        "pan",
        "pass",
        "password",
        "passwd",
        "pin",
        "privatekey",
        "pwd",
        "refreshtoken",
        "routingnumber",
        "secret",
        "secretkey",
        "securitycode",
        "session",
        "sessionid",
        "setcookie",
        "ssn",
        "token",
        "upi",
        "iban",
    }
)

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.S,
)
_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\b")
_AUTH = re.compile(r"\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}", re.I)
_GITHUB = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"
)
_AWS = re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")
_SLACK = re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")
_STRIPE = re.compile(r"\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,}\b")
_GOOGLE = re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")
_KEY_VALUE = re.compile(
    r"\b(password|passwd|pwd|secret|token|api[_-]?key|apikey|"
    r"access[_-]?token|refresh[_-]?token|client[_-]?secret|"
    r"private[_-]?key|authorization|cookie|set-cookie)\b"
    r"\s*[:=]\s*[\"']?([^\s,;&\"']+)",
    re.I,
)
_CARD = re.compile(r"(?<![0-9A-Za-z])(?:\d[ -]?){12,18}\d(?![0-9A-Za-z])")
_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_AADHAAR = re.compile(r"(?<![0-9A-Za-z])\d{4}\s?\d{4}\s?\d{4}(?![0-9A-Za-z])")
_IFSC = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
_UPI = re.compile(
    r"\b[A-Za-z0-9._-]{2,}@(?:okhdfcbank|oksbi|okicici|okaxis|paytm|ybl|"
    r"ibl|axl|upi|apl|airtel|freecharge|jupiteraxis|naviaxis|sliceaxis|fam)\b",
    re.I,
)
_PHONE = re.compile(
    r"(?<![0-9A-Za-z])(?:\+\d{1,3}[\s.-]?)?"
    r"(?:\d{2,4}[\s.-])?\d{3,5}[\s.-]\d{3,5}(?![0-9A-Za-z])"
)
_PHONE_PLAIN = re.compile(r"(?<![0-9A-Za-z])\+?\d{10,13}(?![0-9A-Za-z])")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{1,4}\b")
_ENTROPY_TOKEN = re.compile(r"[A-Za-z0-9+/_=-]{20,}")
_HEX_BUILD = re.compile(r"[0-9a-fA-F]{7,40}")
_UUID_BUILD = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
_VERSION_BUILD = re.compile(r"v?\d+(?:\.\d+){1,3}(?:[-+][A-Za-z0-9.-]+)?")
_UNSAFE_PATTERN = re.compile(
    r"\([^)]*[+*][^)]*\)[+*{]|\\[1-9]|\([^)]*\|[^)]*\)[+*{]"
)

_BASE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (_PRIVATE_KEY, _MARKER),
    (_JWT, _MARKER),
    (_AUTH, r"\1 [Filtered]"),
    (_GITHUB, _MARKER),
    (_AWS, _MARKER),
    (_SLACK, _MARKER),
    (_STRIPE, _MARKER),
    (_GOOGLE, _MARKER),
    (_KEY_VALUE, r"\1=[Filtered]"),
)

_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


@dataclass(frozen=True)
class RedactionPolicy:
    deny_keys: frozenset[str] = field(default_factory=lambda: _DEFAULT_DENY_KEYS)
    allow_keys: frozenset[str] = field(default_factory=frozenset)
    patterns_add: tuple[str, ...] = ()
    entropy: bool = True
    ip: str = "truncate"
    max_string: int = _MAX_STRING
    max_scan: int = _MAX_SCAN
    max_depth: int = _MAX_DEPTH
    max_items: int = _MAX_ITEMS
    budget_seconds: float = _BUDGET_SECONDS


class _Context:
    __slots__ = ("deadline", "seen", "stats")

    def __init__(self, budget: float) -> None:
        self.deadline = time.perf_counter() + max(0.0, budget)
        self.seen: set[int] = set()
        self.stats = {
            "deadline": 0,
            "entropy": 0,
            "errors": 0,
            "ip": 0,
            "keys": 0,
            "patterns": 0,
            "truncated": 0,
        }


class Redactor:
    def __init__(self, policy: Optional[RedactionPolicy] = None) -> None:
        self._policy = policy if policy is not None else RedactionPolicy()
        self._deny = frozenset(_normalize_key(key) for key in self._policy.deny_keys)
        self._allow = frozenset(_normalize_key(key) for key in self._policy.allow_keys)
        self._ip = (
            self._policy.ip
            if self._policy.ip in {"keep", "truncate", "remove"}
            else "truncate"
        )
        patterns: list[tuple[re.Pattern[str], str]] = []
        for pattern in self._policy.patterns_add:
            if not _pattern_is_safe(pattern):
                continue
            try:
                patterns.append((re.compile(pattern), _MARKER))
            except re.error:
                continue
        self._patterns = tuple(patterns)

    @classmethod
    def from_config(cls, config: Any) -> Redactor:
        keys = tuple(getattr(config, "redaction_keys_add", ()) or ())
        patterns = tuple(getattr(config, "redaction_patterns_add", ()) or ())
        policy = RedactionPolicy(
            deny_keys=frozenset(_DEFAULT_DENY_KEYS | set(keys)),
            patterns_add=patterns,
            entropy=bool(getattr(config, "redaction_entropy", True)),
            ip=str(getattr(config, "redaction_ip", "truncate")),
        )
        return cls(policy)

    def redact(self, value: Any) -> Any:
        return self.redact_with_stats(value)[0]

    def redact_with_stats(self, value: Any) -> tuple[Any, dict[str, int]]:
        context = _Context(self._policy.budget_seconds)
        try:
            result = self._walk(value, context, 0)
        except Exception:
            context.stats["errors"] += 1
            result = _MARKER
        return result, dict(context.stats)

    def _walk(self, value: Any, context: _Context, depth: int) -> Any:
        if _expired(context):
            return _MARKER
        if value is None or isinstance(value, (bool, int, float)):
            return value
        if isinstance(value, str):
            return self._string(value, context)
        if isinstance(value, (bytes, bytearray)):
            return {"__type__": type(value).__name__, "length": len(value)}
        if depth > self._policy.max_depth:
            context.stats["truncated"] += 1
            return _MARKER
        if isinstance(value, Mapping):
            marker = id(value)
            if marker in context.seen:
                return _MARKER
            context.seen.add(marker)
            result: dict[str, Any] = {}
            try:
                for index, (key, item) in enumerate(value.items()):
                    if index >= self._policy.max_items:
                        result["__truncated__"] = "items"
                        context.stats["truncated"] += 1
                        break
                    text_key = _key_text(key)
                    normalized = _normalize_key(text_key)
                    if normalized in self._deny and normalized not in self._allow:
                        result[text_key] = _MARKER
                        context.stats["keys"] += 1
                    else:
                        result[text_key] = self._walk(item, context, depth + 1)
            finally:
                context.seen.discard(marker)
            return result
        if isinstance(value, (list, tuple, set, frozenset)):
            marker = id(value)
            if marker in context.seen:
                return _MARKER
            context.seen.add(marker)
            items: list[Any] = []
            try:
                for index, item in enumerate(value):
                    if index >= self._policy.max_items:
                        items.append({"__truncated__": "items"})
                        context.stats["truncated"] += 1
                        break
                    items.append(self._walk(item, context, depth + 1))
            finally:
                context.seen.discard(marker)
            return items
        return {"__type__": type(value).__name__}

    def _string(self, text: str, context: _Context) -> str:
        if not text or text in {_MARKER, _TRUNCATED}:
            return text
        if _expired(context):
            return _MARKER
        scan = text
        if len(scan) > self._policy.max_scan:
            scan = scan[: self._policy.max_scan]
            context.stats["truncated"] += 1
        for pattern, replacement in _BASE_PATTERNS:
            if _expired(context):
                return _MARKER
            scan = _replace(scan, pattern, replacement, context)
        for pattern, replacement in self._patterns:
            if _expired(context):
                return _MARKER
            scan = _replace(scan, pattern, replacement, context)
        scan = _redact_userinfo(scan, context)
        scan = _replace_validated(
            scan, _CARD, _MARKER, _valid_card, context, "patterns"
        )
        scan = _replace_validated(
            scan, _SSN, _MARKER, _valid_ssn, context, "patterns"
        )
        scan = _replace_validated(
            scan, _PAN, _MARKER, _valid_pan, context, "patterns"
        )
        scan = _replace_validated(
            scan, _AADHAAR, _MARKER, _valid_aadhaar, context, "patterns"
        )
        scan = _replace_validated(
            scan, _IBAN, _MARKER, _valid_iban, context, "patterns"
        )
        scan = _replace_validated(
            scan, _IFSC, _MARKER, _valid_ifsc, context, "patterns"
        )
        scan = _replace_validated(
            scan, _UPI, _MARKER, _valid_upi, context, "patterns"
        )
        scan = _replace_validated(
            scan, _PHONE, _MARKER, _valid_phone, context, "patterns"
        )
        scan = _replace_validated(
            scan, _PHONE_PLAIN, _MARKER, _valid_phone, context, "patterns"
        )
        scan = self._redact_ips(scan, context)
        if self._policy.entropy:
            scan = self._redact_entropy(scan, context)
        if len(scan) > self._policy.max_string:
            scan = scan[: self._policy.max_string] + _TRUNCATED
            context.stats["truncated"] += 1
        return scan

    def _redact_ips(self, text: str, context: _Context) -> str:
        if self._ip == "keep":
            return text
        for pattern in (_IPV4, _IPV6):
            text = _replace_validated(
                text,
                pattern,
                _ip_replacement(self._ip),
                _valid_ip,
                context,
                "ip",
            )
        return text

    def _redact_entropy(self, text: str, context: _Context) -> str:
        pieces: list[str] = []
        last = 0
        for match in _ENTROPY_TOKEN.finditer(text):
            token = match.group(0)
            if _is_build_id(token) or _entropy(token) < 3.5:
                continue
            if not any(character.isdigit() for character in token) and not any(
                character in "+/_=-" for character in token
            ):
                continue
            pieces.append(text[last : match.start()])
            pieces.append(_MARKER)
            last = match.end()
            context.stats["entropy"] += 1
        if not pieces:
            return text
        pieces.append(text[last:])
        return "".join(pieces)


def redact(value: Any, policy: Optional[RedactionPolicy] = None) -> Any:
    return Redactor(policy).redact(value)


def redact_with_stats(
    value: Any,
    policy: Optional[RedactionPolicy] = None,
) -> tuple[Any, dict[str, int]]:
    return Redactor(policy).redact_with_stats(value)


def _expired(context: _Context) -> bool:
    if time.perf_counter() >= context.deadline:
        context.stats["deadline"] += 1
        return True
    return False


def _replace(
    text: str,
    pattern: re.Pattern[str],
    replacement: str,
    context: _Context,
) -> str:
    pieces: list[str] = []
    last = 0
    changed = 0
    for match in pattern.finditer(text):
        pieces.append(text[last : match.start()])
        pieces.append(match.expand(replacement))
        last = match.end()
        changed += 1
    if not changed:
        return text
    pieces.append(text[last:])
    context.stats["patterns"] += changed
    return "".join(pieces)


def _replace_validated(
    text: str,
    pattern: re.Pattern[str],
    replacement: str | Callable[[str], str],
    validator: Callable[[str], bool],
    context: _Context,
    stat: str,
) -> str:
    pieces: list[str] = []
    last = 0
    changed = 0
    for match in pattern.finditer(text):
        candidate = match.group(0)
        if not validator(candidate):
            continue
        pieces.append(text[last : match.start()])
        pieces.append(replacement(candidate) if callable(replacement) else replacement)
        last = match.end()
        changed += 1
    if not changed:
        return text
    pieces.append(text[last:])
    context.stats[stat] += changed
    return "".join(pieces)


def _redact_userinfo(text: str, context: _Context) -> str:
    pieces: list[str] = []
    last = 0
    cursor = 0
    changed = 0
    while True:
        marker = text.find("://", cursor)
        if marker < 0:
            break
        start = marker
        while start > 0 and (
            text[start - 1].isalnum() or text[start - 1] in "+.-"
        ):
            start -= 1
        if start == marker or not text[start].isalpha():
            cursor = marker + 3
            continue
        at = text.find("@", marker + 3)
        if at < 0:
            break
        authority = text[marker + 3 : at]
        if (
            not authority
            or "/" in authority
            or any(character.isspace() for character in authority)
        ):
            cursor = marker + 3
            continue
        pieces.append(text[last:start])
        pieces.append(text[start : marker + 3])
        pieces.append(_MARKER)
        pieces.append("@")
        last = at + 1
        cursor = last
        changed += 1
    if not changed:
        return text
    pieces.append(text[last:])
    context.stats["patterns"] += changed
    return "".join(pieces)


def _ip_replacement(mode: str) -> Callable[[str], str]:
    def replace(text: str) -> str:
        if mode == "remove":
            return _MARKER
        return _truncate_ip(text)

    return replace


def _truncate_ip(text: str) -> str:
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return text
    prefix = 24 if address.version == 4 else 64
    return str(ipaddress.ip_network(f"{address}/{prefix}", strict=False).network_address)


def _valid_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
    except ValueError:
        return False
    return True


def _valid_card(text: str) -> bool:
    digits = [int(character) for character in text if character.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    parity = len(digits) % 2
    for index, digit in enumerate(digits):
        if index % 2 == parity:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _valid_ssn(text: str) -> bool:
    digits = re.sub(r"\D", "", text)
    if len(digits) != 9:
        return False
    area = int(digits[:3])
    group = int(digits[3:5])
    serial = int(digits[5:])
    return area not in {0, 666} and area < 900 and group != 0 and serial != 0


def _valid_pan(text: str) -> bool:
    return (
        len(text) == 10
        and text[:5].isalpha()
        and text[5:9].isdigit()
        and text[9].isalpha()
        and text[3] in "PCHFATBLJG"
    )


def _valid_aadhaar(text: str) -> bool:
    digits = re.sub(r"\D", "", text)
    if len(digits) != 12 or digits[0] not in "23456789":
        return False
    return _verhoeff(digits)


def _verhoeff(number: str) -> bool:
    checksum = 0
    for index, character in enumerate(reversed(number)):
        checksum = _VERHOEFF_D[checksum][_VERHOEFF_P[index % 8][int(character)]]
    return checksum == 0


def _valid_iban(text: str) -> bool:
    compact = text.replace(" ", "").upper()
    if not 15 <= len(compact) <= 34:
        return False
    rearranged = compact[4:] + compact[:4]
    digits = "".join(
        str(ord(character) - 55) if character.isalpha() else character
        for character in rearranged
    )
    return digits.isdigit() and int(digits) % 97 == 1


def _valid_ifsc(text: str) -> bool:
    return len(text) == 11 and text[4] == "0" and text[:4].isalpha()


def _valid_upi(text: str) -> bool:
    return "@" in text and len(text.split("@", 1)[0]) >= 2


def _valid_phone(text: str) -> bool:
    digits = re.sub(r"\D", "", text)
    if not 10 <= len(digits) <= 15:
        return False
    if len(set(digits)) == 1:
        return False
    if any(character in text for character in "+()- ."):
        return True
    return len(digits) in {10, 11, 12, 13}


def _is_build_id(token: str) -> bool:
    if token.isdigit():
        return True
    if _HEX_BUILD.fullmatch(token):
        return True
    if _UUID_BUILD.fullmatch(token):
        return True
    return bool(_VERSION_BUILD.fullmatch(token))


def _entropy(token: str) -> float:
    counts: dict[str, int] = {}
    for character in token:
        counts[character] = counts.get(character, 0) + 1
    length = len(token)
    return -sum(
        (count / length) * math.log2(count / length) for count in counts.values()
    )


def _pattern_is_safe(pattern: str) -> bool:
    if len(pattern) > 512:
        return False
    return _UNSAFE_PATTERN.search(pattern) is None


def _normalize_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def _key_text(key: Any) -> str:
    if isinstance(key, str):
        return key
    if key is None:
        return "null"
    if isinstance(key, bool):
        return "true" if key else "false"
    if isinstance(key, (int, float)):
        return str(key)
    return type(key).__name__


__all__ = [
    "RedactionPolicy",
    "Redactor",
    "redact",
    "redact_with_stats",
]
