"""Domain validation helpers shared by the storefront and admin panel."""

from __future__ import annotations

import re
from typing import Any

ORDER_STATUSES = ("new", "responded", "completed", "cancelled")
_TYPE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
_PHONE_RE = re.compile(r"^[+0-9()\-\s]{5,32}$")


class ValidationError(ValueError):
    """Raised when incoming data does not satisfy the domain rules."""


def _text(value: Any, field: str, *, min_len: int = 1, max_len: int = 5000) -> str:
    if value is None:
        value = ""
    if not isinstance(value, (str, int, float)):
        raise ValidationError(f"{field} must be a string")
    text = str(value).strip()
    if len(text) < min_len:
        raise ValidationError(f"{field} is required")
    if len(text) > max_len:
        raise ValidationError(f"{field} is too long (max {max_len} characters)")
    return text


def _price(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        number = float(str(value).replace(",", "."))
    except (TypeError, ValueError) as exc:
        raise ValidationError("price must be a number") from exc
    if number < 0 or number != number or number == float("inf"):
        raise ValidationError("price must be a non-negative number")
    return round(number, 2)


def validate_product(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValidationError("product payload must be an object")
    name = _text(payload.get("name"), "name", min_len=2, max_len=200)
    description = _text(payload.get("description"), "description", min_len=0, max_len=5000)
    product_type = _text(payload.get("type", "other"), "type", min_len=2, max_len=32).lower()
    if not _TYPE_RE.fullmatch(product_type):
        raise ValidationError("type must contain lowercase letters, digits, '-' or '_'")
    image = _text(payload.get("image", ""), "image", min_len=0, max_len=500)
    return {
        "name": name,
        "description": description,
        "type": product_type,
        "image": image,
        "price": _price(payload.get("price")),
    }


def validate_order(payload: dict[str, Any]) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ValidationError("order payload must be an object")
    name = _text(payload.get("name"), "name", min_len=2, max_len=120)
    phone = _text(payload.get("phone"), "phone", min_len=5, max_len=32)
    if not _PHONE_RE.fullmatch(phone):
        raise ValidationError("phone contains invalid characters")
    digits = re.sub(r"\D", "", phone)
    if not 7 <= len(digits) <= 15:
        raise ValidationError("phone must contain 7 to 15 digits")
    product_id = _text(payload.get("productId") or payload.get("product_id"), "productId", max_len=64)
    return {"name": name, "phone": phone, "productId": product_id}


def validate_order_update(payload: dict[str, Any]) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ValidationError("order update must be an object")
    update: dict[str, str] = {}
    if "status" in payload:
        status = _text(payload.get("status"), "status", max_len=16).lower()
        if status not in ORDER_STATUSES:
            allowed = ", ".join(ORDER_STATUSES)
            raise ValidationError(f"status must be one of: {allowed}")
        update["status"] = status
    if "response" in payload:
        update["response"] = _text(payload.get("response"), "response", min_len=0, max_len=2000)
    if not update:
        raise ValidationError("nothing to update")
    return update


def validate_message(payload: dict[str, Any]) -> dict[str, str]:
    if not isinstance(payload, dict):
        raise ValidationError("message payload must be an object")
    content = _text(payload.get("content"), "content", min_len=1, max_len=1000)
    product_id = _text(payload.get("productId") or payload.get("product_id"), "productId", max_len=64)
    user_id = _text(payload.get("userId") or "guest", "userId", min_len=1, max_len=80)
    return {"content": content, "productId": product_id, "userId": user_id}
