# Changelog

## 1.0.0 — 2026-12-18

- Added Flask storefront with catalogue search, type filters, product pages,
  order requests, and product messages.
- Added password-protected admin dashboard for order status/response and
  product CRUD.
- Added validation layer and atomic JSON data store with thread locking.
- Added MIT license, README, security and contributing guides.
- Replaced real order/user data with synthetic demo fixtures and removed
  plaintext `users.json` from the public tree.
- Added pytest suite covering store, validation, public API, and admin flows.
