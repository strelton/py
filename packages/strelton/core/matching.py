import re
from typing import Optional


def match_regex_list(
    item: str,
    regex_list: Optional[list[str]] = None,
    substring_matching: bool = False,
) -> bool:
    if regex_list is None:
        return False

    for pattern in regex_list:
        if not substring_matching and (not pattern or not pattern.endswith("$")):
            pattern = f"{pattern}$"
        try:
            if re.search(pattern, item):
                return True
        except re.error:
            continue

    return False


__all__ = ["match_regex_list"]
