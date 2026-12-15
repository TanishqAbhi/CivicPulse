# Production Deployment Guide

## 1. Environment Variables (`backend/.env`)

Set secure production values before running in production:
- `DJANGO_SECRET_KEY`: 50+ character cryptographically random secret
- `DJANGO_DEBUG=False`
- `DJANGO_ALLOWED_HOSTS`: Comma-separated production hostnames
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- `CORS_ALLOWED_ORIGINS` & `CSRF_TRUSTED_ORIGINS`: Exact `https://` origin(s)
- `SESSION_COOKIE_SECURE=True` & `CSRF_COOKIE_SECURE=True`
- `SECURE_SSL_REDIRECT=True`

## 2. Database & Static Build

```bash
# Backend
cd backend
pip install -r requirements.txt
pip install gunicorn
python manage.py migrate
python manage.py collectstatic --noinput

# Frontend
cd ../frontend
npm ci
VITE_API_BASE_URL=/api/v1 npm run build
```

## 3. Running Backend via WSGI (Gunicorn)

```bash
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers 4 --timeout 60
```

## 4. Nginx Reverse Proxy Example

Serving the React static bundle (`frontend/dist`), Django static files (`backend/staticfiles`), uploaded evidence media (`backend/media`), and `/api/` under one HTTPS origin ensures seamless `SameSite=Lax` + `HttpOnly` session cookies:

```nginx
server {
    listen 443 ssl http2;
    server_name civicpulse.example.com;

    client_max_body_size 15M;

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /admin/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        alias /var/www/civicpulse/backend/staticfiles/;
    }

    location /media/ {
        alias /var/www/civicpulse/backend/media/;
    }

    location / {
        root /var/www/civicpulse/frontend/dist;
        try_files $uri $uri/ /index.html;
    }
}
```
