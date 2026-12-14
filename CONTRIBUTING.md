# Contributing to VoltRoute

Thank you for contributing to **VoltRoute**!

## Development Workflow

1. Fork or branch from `main`.
2. Copy environment templates — never commit real `.env` files, database dumps, or signing keystores:
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   ```
3. Make focused changes and verify all relevant test suites locally before opening a pull request.

## Running Checks Locally

### Backend (`FastAPI + pytest`)
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pytest -v
```
> **Note:** `backend/tests/conftest.py` isolates `pytest` runs to a temporary SQLite database even when `DATABASE_URL` is configured in `backend/.env`.

### Web Frontend (`React 19 + Tailwind`)
```bash
cd frontend
npm install --legacy-peer-deps
npm run build
```

### Android App (`Flutter`)
```bash
cd flutter_app
flutter pub get
flutter analyze
flutter test
```

## Security & Privacy Rules

- Never commit `.env`, `.env.local`, `*.jks`, `*.keystore`, `key.properties`, or credential files.
- Keep `host_upi_id` private and mask `host_phone` until a host explicitly accepts a driver's booking request.
- Maintain strict ownership checks across `/api/bookings/*`, `/api/host/*`, and `/api/profile/*`, and keep `/api/admin/*` isolated behind admin JWT authentication.
