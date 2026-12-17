# Stanford EduAI Deployment Guide

## Production Environment

Hosting:
Railway

Database:
PostgreSQL

Static Files:
WhiteNoise

Domain:
Future custom domain support

---

# Deployment Flow

Local Development

PyCharm
↓
Git Commit
↓
GitHub Desktop
↓
GitHub Push
↓
Railway Auto Deploy

---

# Environment Variables

Required:

SECRET_KEY

DEBUG

DATABASE_URL

BOT_TOKEN

BOT_USERNAME

AI_PROVIDER (optional: auto, groq, or openrouter)

GROQ_API_KEY or OPENROUTER_API_KEY

ALLOWED_HOSTS

---

# Local Setup

Create virtual environment:

python -m venv venv

Activate:

Windows:

venv\Scripts\activate

Install dependencies:

pip install -r requirements.txt

Build the self-hosted CKEditor assets:

npm install

npm run build

Run:

python manage.py migrate

python manage.py runserver

---

# Production Checklist

Before deployment:

Set `BOT_USERNAME` to the bot's Telegram username without `@`. The `Procfile`
declares a separate `worker` process for polling; if the host does not start
Procfile worker types automatically, deploy a worker service with
`python manage.py runbot` and the same environment variables as the web service.

✓ DEBUG=False
✓ SECRET_KEY in ENV
✓ BOT_TOKEN in ENV
✓ BOT_USERNAME in ENV (bot's public username, without @)
✓ GROQ_API_KEY or OPENROUTER_API_KEY in ENV
✓ ALLOWED_HOSTS configured
✓ collectstatic works
✓ Self-hosted CKEditor assets are built
✓ database migrations applied
✓ Telegram `worker` process from `Procfile` is running
✓ Custom domain added in Railway
✓ Eskiz DNS records point to Railway

## Custom domain

Use these Railway variables for `stanfordeduai.uz`:

- `ALLOWED_HOSTS=localhost,127.0.0.1,.up.railway.app,stanfordeduai.uz,www.stanfordeduai.uz`
- `CSRF_TRUSTED_ORIGINS=https://stanfordeduai.uz,https://www.stanfordeduai.uz`
- `CUSTOM_DOMAINS=stanfordeduai.uz,www.stanfordeduai.uz`

Recommended Eskiz DNS records:

- `www` — CNAME — Railway target shown in Railway Networking
- `_railway-verify.www` — TXT — Railway verification value
- Root domain — configure the method Eskiz supports for Railway (ALIAS/ANAME or CNAME flattening). If Eskiz does not provide flattening, use the A record target Railway provides.

The application permanently redirects requests for `stanfordeduai.uz` to
`https://www.stanfordeduai.uz`, preserving the requested path and query string.
This only works after the root domain DNS record routes requests to Railway.

---

# Database

Current:

Railway PostgreSQL

Commands:

python manage.py makemigrations

python manage.py migrate

---

# Static Files

WhiteNoise enabled.

Commands:

python manage.py collectstatic

---

# Monitoring

Future:

Sentry
UptimeRobot

---

# Storage Roadmap

Current:

Railway local storage

Future:

Cloudinary

or

AWS S3

---

# Backup Strategy

Database:

Daily export recommended.

Important assets:

* certificates
* assignments
* lesson materials

should be backed up regularly.

---

# Scaling Roadmap

Phase 1:
Railway

Phase 2:
Railway + Redis

Phase 3:
Railway + Redis + Celery

Phase 4:
Dedicated infrastructure
