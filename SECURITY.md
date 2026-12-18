# Security Policy

## Reporting a vulnerability

Please report security issues privately via GitHub Security Advisories
(“Report a vulnerability” on the repository Security tab) instead of opening a
public issue. Include the affected route or file, reproduction steps, and the
impact you believe it has.

## Data handling

- Never commit real customer names, phone numbers, addresses, payment data, or
  passwords. The tracked JSON files contain synthetic demo data only.
- Admin access uses `FADA_ADMIN_PASSWORD`; set a long random value and a stable
  `FADA_SECRET_KEY` in production.
- Run the application behind HTTPS and a production WSGI server; Flask's
  development server is for local use only.
- The legacy `users.json` file with plaintext passwords was removed from the
  current tree. If you used those credentials anywhere, rotate them.
