import json
from pathlib import Path

import pytest

from fada.store import DataStore, NotFoundError
from fada.validation import ValidationError


def test_store_loads_catalogue(data_dir: Path):
    store = DataStore(data_dir)
    products = store.list_products()
    assert len(products) == 13
    assert "livesta" in store.product_types()
    assert "fada" in store.product_types()
    assert len(store.list_products(kind="fada")) == store.stats()["products"] - len(
        store.list_products(kind="livesta")
    )


def test_create_and_update_order(data_dir: Path):
    store = DataStore(data_dir)
    product = store.list_products()[0]
    order = store.create_order(
        {"name": "Test Buyer", "phone": "+380000000010", "productId": product["id"]}
    )
    assert order["status"] == "new"
    assert order["productName"] == product["name"]
    assert order["createdAt"]

    persisted = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
    assert any(item["id"] == order["id"] for item in persisted)

    updated = store.update_order(order["id"], {"status": "responded", "response": "Done"})
    assert updated["status"] == "responded"
    assert updated["response"] == "Done"
    assert store.get_order(order["id"])["status"] == "responded"


def test_order_requires_existing_product(data_dir: Path):
    store = DataStore(data_dir)
    with pytest.raises(NotFoundError):
        store.create_order({"name": "Test", "phone": "+380000000010", "productId": "missing"})


def test_product_crud_and_atomic_file(data_dir: Path):
    store = DataStore(data_dir)
    created = store.create_product(
        {"name": "New product", "description": "Desc", "type": "fada", "price": 10}
    )
    assert store.get_product(created["id"])["name"] == "New product"

    updated = store.update_product(created["id"], {"name": "Updated"})
    assert updated["name"] == "Updated"
    assert updated["id"] == created["id"]

    store.delete_product(created["id"])
    with pytest.raises(NotFoundError):
        store.get_product(created["id"])
    leftovers = list(data_dir.glob(".*.tmp"))
    assert leftovers == []


def test_cannot_delete_product_with_orders(data_dir: Path):
    store = DataStore(data_dir)
    with pytest.raises(ValidationError):
        store.delete_product(store.list_products()[0]["id"])


def test_messages(data_dir: Path):
    store = DataStore(data_dir)
    product_id = store.list_products()[0]["id"]
    before = len(store.list_messages(product_id))
    message = store.create_message(
        {"productId": product_id, "content": "Is it available?", "userId": "guest-1"}
    )
    assert message["userId"] == "guest-1"
    assert len(store.list_messages(product_id)) == before + 1
