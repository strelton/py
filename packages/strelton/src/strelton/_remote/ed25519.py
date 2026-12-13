import base64
import hashlib
from typing import Any, Optional

_P = 2**255 - 19
_L = 2**252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)
_BASE_ENCODED = bytes.fromhex(
    "5866666666666666666666666666666666666666666666666666666666666666"
)


def _decode_point(encoded: bytes) -> tuple[int, int, int, int]:
    if len(encoded) != 32:
        raise ValueError("point must be 32 bytes")
    value = int.from_bytes(encoded, "little")
    sign = value >> 255
    y = value & ((1 << 255) - 1)
    if y >= _P:
        raise ValueError("point y is out of range")
    y2 = y * y % _P
    numerator = (y2 - 1) % _P
    denominator = (_D * y2 + 1) % _P
    x = _sqrt_ratio(numerator, denominator)
    if x is None:
        raise ValueError("point is not on the curve")
    if x & 1 != sign:
        x = _P - x
    if x == 0 and sign:
        raise ValueError("negative zero point")
    return (x, y, 1, x * y % _P)


def _sqrt_ratio(numerator: int, denominator: int) -> Optional[int]:
    if denominator % _P == 0:
        return None
    value = numerator * pow(denominator, _P - 2, _P) % _P
    root = pow(value, (_P + 3) // 8, _P)
    if root * root % _P != value:
        root = root * _I % _P
    if root * root % _P != value:
        return None
    return root


def _add(
    first: tuple[int, int, int, int],
    second: tuple[int, int, int, int],
) -> tuple[int, int, int, int]:
    x1, y1, z1, t1 = first
    x2, y2, z2, t2 = second
    a = (y1 - x1) * (y2 - x2) % _P
    b = (y1 + x1) * (y2 + x2) % _P
    c = t1 * 2 * _D * t2 % _P
    d = z1 * 2 * z2 % _P
    e = (b - a) % _P
    f = (d - c) % _P
    g = (d + c) % _P
    h = (b + a) % _P
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _scalar_mult(
    point: tuple[int, int, int, int],
    scalar: int,
) -> tuple[int, int, int, int]:
    result = (0, 1, 1, 0)
    addend = point
    while scalar:
        if scalar & 1:
            result = _add(result, addend)
        addend = _add(addend, addend)
        scalar >>= 1
    return result


def _equal(
    first: tuple[int, int, int, int],
    second: tuple[int, int, int, int],
) -> bool:
    return (
        (first[0] * second[2] - second[0] * first[2]) % _P == 0
        and (first[1] * second[2] - second[1] * first[2]) % _P == 0
    )


def _as_bytes(value: Any, length: int) -> bytes:
    if isinstance(value, str):
        text = value.strip()
        try:
            raw = bytes.fromhex(text)
        except ValueError:
            try:
                raw = base64.b64decode(text, validate=True)
            except Exception as exc:
                raise ValueError("value is not hex or base64") from exc
    elif isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
    else:
        raise ValueError("value must be bytes or text")
    if len(raw) != length:
        raise ValueError(f"value must be {length} bytes")
    return raw


def _message_bytes(message: Any) -> bytes:
    if isinstance(message, str):
        return message.encode("utf-8")
    if isinstance(message, (bytes, bytearray, memoryview)):
        return bytes(message)
    raise ValueError("message must be bytes or text")


_BASE = _decode_point(_BASE_ENCODED)


def verify(public_key: Any, signature: Any, message: Any) -> bool:
    try:
        key = _as_bytes(public_key, 32)
        sig = _as_bytes(signature, 64)
        body = _message_bytes(message)
        scalar = int.from_bytes(sig[32:], "little")
        if scalar >= _L:
            return False
        public_point = _decode_point(key)
        r_point = _decode_point(sig[:32])
        challenge = int.from_bytes(
            hashlib.sha512(sig[:32] + key + body).digest(), "little"
        ) % _L
        left = _scalar_mult(_BASE, scalar)
        right = _add(r_point, _scalar_mult(public_point, challenge))
        return _equal(left, right)
    except Exception:
        return False


__all__ = ["verify"]
