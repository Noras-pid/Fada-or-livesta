"""Thread-safe JSON data store with atomic writes.

The store keeps the original flat JSON files used by the shop, which makes it
easy to migrate existing data without a database. Every write goes to a
temporary file in the same directory and is atomically swapped in with
os.replace, so a crash cannot leave a half-written catalogue or order list.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .validation import (
    ORDER_STATUSES,
    ValidationError,
    validate_message,
    validate_order,
    validate_order_update,
    validate_product,
)


class NotFoundError(KeyError):
    """Raised when a product, order or message does not exist."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _load_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path.name} must contain a JSON array")
    return [item for item in data if isinstance(item, dict)]


def _atomic_write_json(path: Path, data: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


class DataStore:
    """Small persistent store for products, orders and product messages."""

    def __init__(self, data_dir: str | os.PathLike[str]) -> None:
        self.data_dir = Path(data_dir)
        self._lock = threading.RLock()
        self.products_path = self.data_dir / "products.json"
        self.orders_path = self.data_dir / "orders.json"
        self.messages_path = self.data_dir / "messages.json"
        self._products = _load_json(self.products_path)
        self._orders = _load_json(self.orders_path)
        self._messages = _load_json(self.messages_path)

    # ── Products ────────────────────────────────────────────────────────────

    def list_products(self, kind: str | None = None, query: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            products = list(self._products)
        if kind:
            wanted = kind.strip().lower()
            products = [p for p in products if str(p.get("type", "")).lower() == wanted]
        if query:
            needle = query.strip().lower()
            products = [
                p for p in products
                if needle in str(p.get("name", "")).lower()
                or needle in str(p.get("description", "")).lower()
            ]
        return products

    def product_types(self) -> list[str]:
        with self._lock:
            return sorted({str(p.get("type", "")).lower() for p in self._products if p.get("type")})

    def get_product(self, product_id: str) -> dict[str, Any]:
        with self._lock:
            for product in self._products:
                if str(product.get("id")) == str(product_id):
                    return dict(product)
        raise NotFoundError(f"product {product_id!r} not found")

    def _next_id(self, items: list[dict[str, Any]]) -> str:
        candidate = int(time.time() * 1000)
        existing = {str(item.get("id")) for item in items}
        while str(candidate) in existing:
            candidate += 1
        return str(candidate)

    def create_product(self, payload: dict[str, Any]) -> dict[str, Any]:
        clean = validate_product(payload)
        with self._lock:
            product = {"id": self._next_id(self._products), **clean}
            self._products.append(product)
            _atomic_write_json(self.products_path, self._products)
            return dict(product)

    def update_product(self, product_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for index, product in enumerate(self._products):
                if str(product.get("id")) != str(product_id):
                    continue
                merged = {**product, **payload, "id": product["id"]}
                clean = validate_product(merged)
                updated = {"id": product["id"], **clean}
                self._products[index] = updated
                _atomic_write_json(self.products_path, self._products)
                return dict(updated)
        raise NotFoundError(f"product {product_id!r} not found")

    def delete_product(self, product_id: str) -> None:
        with self._lock:
            if any(str(order.get("productId")) == str(product_id) for order in self._orders):
                raise ValidationError("cannot delete a product that has orders")
            for index, product in enumerate(self._products):
                if str(product.get("id")) == str(product_id):
                    del self._products[index]
                    _atomic_write_json(self.products_path, self._products)
                    return
        raise NotFoundError(f"product {product_id!r} not found")

    # ── Orders ──────────────────────────────────────────────────────────────

    def list_orders(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            orders = [dict(order) for order in self._orders]
        if status:
            orders = [o for o in orders if o.get("status") == status]
        orders.sort(key=lambda o: str(o.get("createdAt") or o.get("id") or ""), reverse=True)
        return orders

    def get_order(self, order_id: str) -> dict[str, Any]:
        with self._lock:
            for order in self._orders:
                if str(order.get("id")) == str(order_id):
                    return dict(order)
        raise NotFoundError(f"order {order_id!r} not found")

    def create_order(self, payload: dict[str, Any]) -> dict[str, Any]:
        clean = validate_order(payload)
        product = self.get_product(clean["productId"])
        with self._lock:
            order = {
                "id": self._next_id(self._orders),
                "name": clean["name"],
                "phone": clean["phone"],
                "productId": clean["productId"],
                "productName": product.get("name", ""),
                "status": ORDER_STATUSES[0],
                "response": "",
                "createdAt": _now_iso(),
            }
            self._orders.append(order)
            _atomic_write_json(self.orders_path, self._orders)
            return dict(order)

    def update_order(self, order_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        update = validate_order_update(payload)
        with self._lock:
            for index, order in enumerate(self._orders):
                if str(order.get("id")) != str(order_id):
                    continue
                updated = {**order, **update}
                self._orders[index] = updated
                _atomic_write_json(self.orders_path, self._orders)
                return dict(updated)
        raise NotFoundError(f"order {order_id!r} not found")

    # ── Messages ────────────────────────────────────────────────────────────

    def list_messages(self, product_id: str) -> list[dict[str, Any]]:
        with self._lock:
            messages = [
                dict(message) for message in self._messages
                if str(message.get("productId")) == str(product_id)
            ]
        messages.sort(key=lambda m: str(m.get("createdAt") or m.get("id") or ""))
        return messages

    def create_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        clean = validate_message(payload)
        self.get_product(clean["productId"])
        with self._lock:
            message = {
                "id": self._next_id(self._messages),
                "productId": clean["productId"],
                "content": clean["content"],
                "userId": clean["userId"],
                "createdAt": _now_iso(),
            }
            self._messages.append(message)
            _atomic_write_json(self.messages_path, self._messages)
            return dict(message)

    # ── Dashboard summary ───────────────────────────────────────────────────

    def stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "products": len(self._products),
                "orders": len(self._orders),
                "new_orders": sum(1 for order in self._orders if order.get("status") == "new"),
                "messages": len(self._messages),
            }
