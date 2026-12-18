from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402


@pytest.fixture()
def data_dir(tmp_path: Path) -> Path:
    for name in ("products.json", "orders.json", "messages.json"):
        shutil.copy2(ROOT / name, tmp_path / name)
    return tmp_path


@pytest.fixture()
def app(data_dir: Path):
    application = create_app(
        data_dir=data_dir,
        admin_password="test-password",
        secret_key="test-secret",
        testing=True,
    )
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def first_product_id(app) -> str:
    return app.config["STORE"].list_products()[0]["id"]


def csrf_from(response) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True))
    assert match, "CSRF token not found in form"
    return match.group(1)


def login_admin(client) -> None:
    page = client.get("/admin/login")
    token = csrf_from(page)
    response = client.post(
        "/admin/login",
        data={"password": "test-password", "csrf_token": token},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin")
