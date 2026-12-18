import json

from conftest import csrf_from, login_admin


def test_storefront_and_filters(client, first_product_id):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Fada &amp; Livesta" in html
    assert "Охолоджуюча маска" in html

    fada = client.get("/?type=fada")
    assert fada.status_code == 200
    fada_html = fada.get_data(as_text=True)
    assert "Фада Антижир" in fada_html
    assert "Охолоджуюча маска" not in fada_html

    found = client.get("/?q=маска")
    assert found.status_code == 200
    assert "Охолоджуюча маска" in found.get_data(as_text=True)

    detail = client.get(f"/product/{first_product_id}")
    assert detail.status_code == 200
    assert "Оформити замовлення" in detail.get_data(as_text=True)
    assert client.get("/product/missing").status_code == 404


def test_api_products_and_health(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json() == {"ok": True}

    response = client.get("/api/products")
    assert response.status_code == 200
    data = response.get_json()
    assert data["ok"] is True
    assert data["count"] == len(data["products"]) == 13

    product_id = data["products"][0]["id"]
    one = client.get(f"/api/products/{product_id}")
    assert one.status_code == 200
    assert one.get_json()["product"]["id"] == product_id
    assert client.get("/api/products/nope").status_code == 404


def test_create_order_api_and_validation(client, first_product_id):
    valid = client.post(
        "/api/orders",
        json={"name": "API Buyer", "phone": "+380000000020", "productId": first_product_id},
    )
    assert valid.status_code == 201
    order = valid.get_json()["order"]
    assert order["status"] == "new"
    assert order["name"] == "API Buyer"

    bad_phone = client.post(
        "/api/orders",
        json={"name": "API Buyer", "phone": "abc", "productId": first_product_id},
    )
    assert bad_phone.status_code == 400
    assert bad_phone.get_json()["ok"] is False

    missing = client.post(
        "/api/orders",
        json={"name": "API Buyer", "phone": "+380000000020", "productId": "missing"},
    )
    assert missing.status_code == 404


def test_create_message_api(client, first_product_id):
    response = client.post(
        "/api/messages",
        json={"productId": first_product_id, "content": "Чи є в наявності?"},
    )
    assert response.status_code == 201
    message = response.get_json()["message"]
    assert message["userId"] == "guest"
    assert response.get_json()["ok"] is True
    invalid = client.post("/api/messages", json={"productId": first_product_id, "content": ""})
    assert invalid.status_code == 400


def test_admin_requires_login_and_updates_order(client):
    response = client.get("/admin")
    assert response.status_code == 302
    assert "/admin/login" in response.headers["Location"]

    page = client.get("/admin/login")
    token = csrf_from(page)
    bad = client.post(
        "/admin/login", data={"password": "wrong", "csrf_token": token}
    )
    assert bad.status_code == 200
    assert "Невірний пароль" in bad.get_data(as_text=True)

    login_admin(client)
    dashboard = client.get("/admin")
    assert dashboard.status_code == 200
    assert "Замовлення та товари" in dashboard.get_data(as_text=True)

    order = client.get("/api/products").get_json()["products"][0]
    created = client.post(
        "/api/orders",
        json={"name": "Admin Test", "phone": "+380000000030", "productId": order["id"]},
    ).get_json()["order"]
    csrf = csrf_from(dashboard)
    update = client.post(
        f"/admin/orders/{created['id']}",
        data={"status": "completed", "response": "Готово", "csrf_token": csrf},
    )
    assert update.status_code == 302
    updated = client.get("/api/health")  # session still valid
    assert updated.status_code == 200
    store = client.application.config["STORE"]
    assert store.get_order(created["id"])["status"] == "completed"
    assert store.get_order(created["id"])["response"] == "Готово"


def test_admin_product_crud(client):
    login_admin(client)
    dashboard = client.get("/admin")
    csrf = csrf_from(dashboard)
    created = client.post(
        "/admin/products/new",
        data={
            "name": "Admin Product",
            "description": "Created in test",
            "type": "fada",
            "price": "15",
            "image": "",
            "csrf_token": csrf,
        },
    )
    assert created.status_code == 302
    store = client.application.config["STORE"]
    product = next(p for p in store.list_products() if p["name"] == "Admin Product")

    edit_page = client.get(f"/admin/products/{product['id']}/edit")
    assert edit_page.status_code == 200
    csrf = csrf_from(edit_page)
    updated = client.post(
        f"/admin/products/{product['id']}/edit",
        data={
            "name": "Admin Product Updated",
            "description": "Updated",
            "type": "livesta",
            "price": "",
            "image": "",
            "csrf_token": csrf,
        },
    )
    assert updated.status_code == 302
    assert store.get_product(product["id"])["name"] == "Admin Product Updated"

    deleted = client.post(
        f"/admin/products/{product['id']}/delete",
        data={"csrf_token": csrf},
    )
    assert deleted.status_code == 302
    assert all(item["id"] != product["id"] for item in store.list_products())


def test_media_serving_and_security_headers(client, data_dir):
    (data_dir / "images").mkdir()
    (data_dir / "images" / "demo.txt").write_text("demo", encoding="utf-8")
    response = client.get("/media/images/demo.txt")
    assert response.status_code == 200
    assert response.data == b"demo"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    traversal = client.get("/media/../products.json")
    assert traversal.status_code == 404
