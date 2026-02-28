# Dhaanya Lakshmi Backend (Django)

Production-ready API base for Android app sync + license verification.

## 1. Setup

```bash
python -m venv .venv
. .venv/Scripts/activate  # Windows
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 0.0.0.0:8000
```

## 2. Required Environment Variables

- `DJANGO_SECRET_KEY`
- `DATABASE_URL` (Postgres in production)
- `LICENSE_HMAC_SECRET`
- `DEFAULT_LICENSE_KEY` (optional, auto-created on migrate)
- `ALLOWED_HOSTS`
- `DEBUG`

Use your server-only HMAC secret in `LICENSE_HMAC_SECRET`.

## 3. Seed License Keys

Open Django shell:

```bash
python manage.py shell
```

```python
from farming.models import LicenseKey
LicenseKey.objects.create(key="TEST-ANDHRA-001", is_active=True)
```

## 4. API Endpoints

- `GET /api/v1/health/`
- `POST /api/v1/license/activate/`
- `POST /api/v1/license/validate/`
- `POST /api/v1/sync/push/` (Bearer token required)

## 5. Deploy (Render / Railway / Fly)

1. Push `dhaanya-lakshmi-backend` to GitHub.
2. Create service from repo.
3. Set Build command:

```bash
pip install -r requirements.txt && python manage.py migrate
```

4. Set Start command:

```bash
gunicorn dhaanya_backend.wsgi:application --bind 0.0.0.0:$PORT
```

5. Attach a Postgres instance and set `DATABASE_URL`.
6. Add `LICENSE_HMAC_SECRET` as secret env var.

## 6. Android App Configuration

In mobile app Settings screen:

- Set `Server URL` to your deployed backend base URL.
- Activate license using Android ID + issued license key.
- Use `Sync Now` to push offline data.
