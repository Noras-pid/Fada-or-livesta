# Fada & Livesta

Open-source storefront and order manager for a small family-run shop selling
**Livesta** and **Fada** home-care and cosmetics products.

The repository started as a flat JSON catalogue for a real family business.
This release turns that data into a small, testable, self-hosted web
application: a public catalogue, product pages, order requests, product
messages, and a password-protected admin dashboard for managing products and
orders.

## Why this project exists

Small independent resellers often run their shop from spreadsheets and chat
messages. Product descriptions live in one place, orders in another, and
customer questions are lost between chats. Fada & Livesta keeps the catalogue,
orders, and product messages in one lightweight application that a single
person can run and maintain.

The repository is also a practical example of a small, readable Flask
codebase with validation, atomic JSON persistence, tests, and an admin area.
The data files stay human-readable and easy to migrate to another shop.

## Features

- Public catalogue with category filters (`livesta`, `fada`) and text search.
- Product pages with photos, descriptions, prices, and customer messages.
- Order request form with server-side validation (name, phone, product).
- Public JSON API for products and order/message creation.
- Password-protected admin dashboard:
  - order list with status and seller response;
  - product create / edit / delete;
  - quick counters for products, orders, new orders, and messages.
- Thread-safe data store with atomic writes (`os.replace`), so a crash does
  not leave broken JSON files.
- Responsive, dependency-free CSS and vanilla JS for the storefront.
- Pytest suite covering validation, store persistence, storefront, API, and
  admin flows.

## Tech stack

- Python 3.11+
- Flask 3.1
- Jinja2 templates
- Vanilla JavaScript and CSS (no build step)
- JSON files as the default storage backend

## Quick start

```bash
git clone https://github.com/Noras-pid/Fada-or-livesta.git
cd Fada-or-livesta

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

export FADA_ADMIN_PASSWORD="change-me"
export FADA_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"

python app.py
```

Open <http://127.0.0.1:5000/> for the storefront and
<http://127.0.0.1:5000/admin> for the admin dashboard.

Run the tests:

```bash
pytest -q
```

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `FADA_ADMIN_PASSWORD` | empty | Password for `/admin`. If empty, admin login is disabled. |
| `FADA_SECRET_KEY` | random per process | Flask session signing key. Set a stable value in production. |
| `FADA_DATA_DIR` | repository root | Directory containing `products.json`, `orders.json`, `messages.json` and `images/`. |
| `FADA_HOST` | `127.0.0.1` | Host passed to Flask's development server. |
| `FADA_PORT` | `5000` | Port passed to Flask's development server. |
| `FADA_DEBUG` | `0` | Set to `1` only for local debugging. |

For production, run behind a WSGI server (for example `gunicorn -w 2 'app:app'`)
and put TLS in front of it.

## Project layout

```text
app.py                    Flask application factory and routes
fada/
  __init__.py
  store.py                JSON persistence + domain operations
  validation.py           product/order/message validation
templates/                Jinja2 pages (storefront + admin)
static/                   CSS, JS, placeholder image
images/products/          Product photos referenced by products.json
tests/                    Pytest suite
products.json             Product catalogue
orders.json               Synthetic demo orders
messages.json             Synthetic demo product messages
```

## Data files

`products.json` is an array of product objects:

```json
{
  "id": "1738954202038",
  "name": "Фада Антижир 1л.",
  "description": "...",
  "type": "fada",
  "image": "images/products/1738954200862-97499-1000x1000.jpg",
  "price": 240
}
```

`price` is optional; products without a price show as “Ціна за запитом”.
`orders.json` and `messages.json` keep the fields used by the application
(`id`, customer/contact fields, `productId`, `status`, `response`,
`createdAt`). New records are written with atomic replacement.

> **Privacy note:** the tracked `orders.json` and `messages.json` contain
> clearly synthetic demo data only. Do not commit real customer names, phone
> numbers, addresses, or passwords. Keep real shop data in a private
> `FADA_DATA_DIR` if you deploy your own copy.

The legacy `users.json` with plaintext demo passwords was removed; admin access
now uses `FADA_ADMIN_PASSWORD`. Rotate any old passwords if you reused them.

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Health check: `{"ok": true}` |
| `GET` | `/api/products` | List products; supports `?type=livesta` and `?q=маска` |
| `GET` | `/api/products/<id>` | Single product |
| `POST` | `/api/orders` | Create an order (`name`, `phone`, `productId`) |
| `POST` | `/api/messages` | Add a product message (`productId`, `content`, optional `userId`) |

JSON responses use `{"ok": true, ...}` or `{"ok": false, "error": "..."}`.
Invalid input returns `400`; unknown products/orders return `404`.

## Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

The tests use temporary data copies, so they never modify the tracked JSON
files.

## Roadmap

- Optional SQLite/PostgreSQL storage adapter while keeping JSON import/export.
- Order notifications (email/Telegram) for the shop owner.
- Product image upload helper in the admin panel.
- Multi-language storefront labels and accessibility audit.

## Contributing

Issues and small, focused pull requests are welcome. Read
[`CONTRIBUTING.md`](CONTRIBUTING.md) and run the test suite before opening a PR.

## License

[MIT](LICENSE) © 2025–2026 Noras.
