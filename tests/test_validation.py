import pytest

from fada.validation import (
    ValidationError,
    validate_message,
    validate_order,
    validate_order_update,
    validate_product,
)


def test_validate_order_normalizes_fields():
    result = validate_order(
        {"name": "  Demo Buyer  ", "phone": "+380 (00) 000-00-01", "productId": "123"}
    )
    assert result == {
        "name": "Demo Buyer",
        "phone": "+380 (00) 000-00-01",
        "productId": "123",
    }


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "", "phone": "+380000000001", "productId": "123"},
        {"name": "A", "phone": "+380000000001", "productId": "123"},
        {"name": "Demo", "phone": "abc", "productId": "123"},
        {"name": "Demo", "phone": "123", "productId": "123"},
        {"name": "Demo", "phone": "+380000000001"},
    ],
)
def test_validate_order_rejects_bad_payloads(payload):
    with pytest.raises(ValidationError):
        validate_order(payload)


def test_validate_product_price_and_type():
    product = validate_product(
        {
            "name": "Test product",
            "description": "Description",
            "type": "Livesta",
            "image": "images/products/test.jpg",
            "price": "12,50",
        }
    )
    assert product["type"] == "livesta"
    assert product["price"] == 12.5

    with pytest.raises(ValidationError):
        validate_product({"name": "Test", "description": "", "type": "bad type!"})
    with pytest.raises(ValidationError):
        validate_product({"name": "Test", "description": "", "type": "fada", "price": -1})


def test_validate_order_update():
    assert validate_order_update({"status": "completed"}) == {"status": "completed"}
    assert validate_order_update({"response": " ok "}) == {"response": "ok"}
    with pytest.raises(ValidationError):
        validate_order_update({"status": "unknown"})
    with pytest.raises(ValidationError):
        validate_order_update({})


def test_validate_message():
    assert validate_message({"content": " Hello ", "productId": "1"})["userId"] == "guest"
    with pytest.raises(ValidationError):
        validate_message({"content": "", "productId": "1"})
