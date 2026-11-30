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

Run:

python manage.py migrate

python manage.py runserver

---

# Production Checklist

Before deployment:

✓ DEBUG=False
✓ SECRET_KEY in ENV
✓ BOT_TOKEN in ENV
✓ GROQ_API_KEY or OPENROUTER_API_KEY in ENV
✓ ALLOWED_HOSTS configured
✓ collectstatic works
✓ database migrations applied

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
