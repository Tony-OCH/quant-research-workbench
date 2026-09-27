from __future__ import annotations

import hmac


def password_matches(supplied: str, expected: str) -> bool:
    """Compare UTF-8 bytes so non-ASCII administrator passwords are supported."""
    return bool(expected) and hmac.compare_digest(
        supplied.encode("utf-8"), expected.encode("utf-8")
    )
