# 🔨 AuctionHub — Online Auction Platform

> **ICT712 Enterprise Application Development — Case Study 15**  
> A full-stack Django auction platform with REST API, HTML UI, real-time bidding, escrow, Celery background tasks, and Docker deployment.

---

## 📋 Table of Contents

- [Project Overview](#-project-overview)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Prerequisites](#-prerequisites)
- [Setup in VSCode (Step-by-Step)](#-setup-in-vscode-step-by-step)
  - [Option A — Docker (Recommended)](#option-a--docker-recommended)
  - [Option B — Local Virtual Environment](#option-b--local-virtual-environment)
- [Environment Variables](#-environment-variables)
- [Running the Application](#-running-the-application)
- [Creating a Superuser](#-creating-a-superuser)
- [Accessing the Application](#-accessing-the-application)
- [API Testing with Postman](#-api-testing-with-postman)
- [Running Tests](#-running-tests)
- [Key Features](#-key-features)
- [Permissions & Roles](#-permissions--roles)
- [Background Tasks (Celery)](#-background-tasks-celery)
- [Troubleshooting](#-troubleshooting)

---

## 🎯 Project Overview

AuctionHub is a production-ready online auction platform with:

- ✅ User registration, login, and role-based access control
- ✅ Auction creation, bidding, and sniper-prevention (auto-extend)
- ✅ Escrow payment holding and release system
- ✅ HTML browser UI (Bootstrap 5) + REST API (DRF + JWT)
- ✅ Celery background tasks (auto-close auctions, email notifications)
- ✅ Full audit logging
- ✅ Docker Compose deployment

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend Framework | Django 4.2.11 |
| REST API | Django REST Framework |
| Authentication | JWT (djangorestframework-simplejwt) |
| Database | MySQL 8.0 |
| Cache / Message Broker | Redis 7 |
| Background Tasks | Celery + django-celery-beat |
| Frontend UI | Django Templates + Bootstrap 5 |
| Containerisation | Docker + Docker Compose |
| Web Server | Gunicorn |
| API Docs | drf-spectacular (Swagger) |

---

## 📁 Project Structure

```
AuctionPlatform/
│
├── config/                        # Django project configuration
│   ├── settings.py                # All settings (DB, Redis, Celery, JWT)
│   ├── urls.py                    # Root URL config
│   ├── celery.py                  # Celery app initialisation
│   ├── wsgi.py
│   └── asgi.py
│
├── auctions/                      # Main application
│   ├── models.py                  # 8 Django ORM models
│   ├── views.py                   # DRF ViewSets (REST API)
│   ├── html_views.py              # Function-based HTML views
│   ├── serializers.py             # DRF serializers
│   ├── permissions.py             # Custom DRF permission classes
│   ├── decorators.py              # @admin_required, @seller_required etc.
│   ├── forms.py                   # Django forms for HTML UI
│   ├── urls.py                    # All URL routes (HTML + API)
│   ├── admin.py                   # Django admin registration
│   ├── apps.py                    # App config
│   ├── celery_tasks.py            # Background Celery tasks
│   ├── tests.py                   # pytest test suite
│   │
│   └── templates/
│       └── auctions/
│           ├── base.html          # Master layout (navbar, messages)
│           ├── home.html          # Public landing page
│           ├── login.html         # Login form
│           ├── register.html      # Registration form
│           ├── dashboard.html     # User dashboard
│           ├── auction_list.html  # Browse + search auctions
│           ├── auction_detail.html# Auction + live bid form
│           ├── item_create.html   # Create/edit item
│           ├── auction_create.html# Set up auction
│           ├── profile.html       # Edit profile
│           ├── admin_panel.html   # Admin-only panel
│           ├── notifications.html # User notifications
│           └── audit_log.html     # Audit log (permission required)
│
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── manage.py
└── .env                           # Environment variables (create this)
```

---

## ✅ Prerequisites

Install all of these before starting:

| Tool | Download | Check Installed |
|------|----------|-----------------|
| **VSCode** | https://code.visualstudio.com | `code --version` |
| **Docker Desktop** | https://www.docker.com/products/docker-desktop | `docker --version` |
| **Git** | https://git-scm.com | `git --version` |
| **Python 3.11+** | https://www.python.org/downloads | `python --version` |

### Recommended VSCode Extensions

Open VSCode → Extensions (`Ctrl+Shift+X`) → install:

- **Python** (Microsoft)
- **Docker** (Microsoft)
- **Django** (Baptiste Darthenay)
- **REST Client** (Huachao Mao) — optional, for API testing inside VSCode
- **GitLens** (GitKraken) — optional

---

## 🚀 Setup in VSCode (Step-by-Step)

### Option A — Docker (Recommended)

This runs everything (Django + MySQL + Redis + Celery) with a single command.

#### Step 1 — Open Project in VSCode

```bash
# Clone or open the project folder
code "C:\Users\archi\Downloads\New folder\AuctioPlatform"
```

Or: **File → Open Folder** → select the `AuctioPlatform` folder.

---

#### Step 2 — Create the `.env` file

In the project root (same level as `docker-compose.yml`), create a file named `.env`:

```
# VSCode Terminal: New File → name it .env
```

Paste this content into `.env`:

```env
# Django
DJANGO_SECRET_KEY=your-very-secret-key-change-this-123456
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1,web

# Database
DB_NAME=auction_platform
DB_USER=auction_user
DB_PASSWORD=password123

# Redis
REDIS_URL=redis://redis:6379/0

# Celery
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/1

# Email (console for development)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
```

---

#### Step 3 — Add `LOGIN_URL` to settings.py

Open `config/settings.py` and add these two lines anywhere near the bottom:

```python
LOGIN_URL = '/auctions/login/'
LOGIN_REDIRECT_URL = '/auctions/dashboard/'
```

---

#### Step 4 — Update `config/urls.py`

Replace the contents of `config/urls.py` with:

```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('auctions.urls')),
] + static(settings.STATIC_URL, document_root=settings.STATIC_ROOT) \
  + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
```

---

#### Step 5 — Open VSCode Terminal

Press `` Ctrl+` `` to open the integrated terminal, then:

```bash
# Make sure Docker Desktop is running first!
docker-compose up --build
```

This will:
1. Build the Django Docker image
2. Start MySQL, Redis, Redis Commander
3. Run `python manage.py migrate` automatically
4. Run `python manage.py collectstatic` automatically
5. Start Gunicorn web server
6. Start Celery worker and beat scheduler

Wait until you see:
```
auction_platform_web | [INFO] Starting gunicorn 21.x.x
auction_platform_web | [INFO] Listening at: http://0.0.0.0:8000
```

---

#### Step 6 — Reset Database (first time only)

Open a **second terminal** in VSCode (`+` button in terminal panel):

```bash
# Drop and recreate the database cleanly
docker exec -it auction_platform_mysql mysql -u auction_user -ppassword123 -e "DROP DATABASE IF EXISTS auction_platform; CREATE DATABASE auction_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"

# Run migrations
docker exec -it auction_platform_web python manage.py migrate
```

---

#### Step 7 — Create Superuser

```bash
docker exec -it auction_platform_web python manage.py createsuperuser
```

Enter when prompted:
- **Email:** `admin@test.com`
- **Username:** `admin`
- **Password:** `adminpass123`

---

#### Step 8 — Open in Browser

| Service | URL |
|---------|-----|
| 🏠 Home Page | http://localhost:8000/auctions/ |
| 🔑 Login | http://localhost:8000/auctions/login/ |
| 📝 Register | http://localhost:8000/auctions/register/ |
| 🛡️ Django Admin | http://localhost:8000/admin/ |
| 📡 API Root | http://localhost:8000/api/ |
| 📖 API Docs (Swagger) | http://localhost:8000/api/schema/docs/ |
| 🔴 Redis Commander | http://localhost:8081 |

---

### Option B — Local Virtual Environment

Use this if you don't want to use Docker (requires MySQL installed locally).

#### Step 1 — Open Terminal in VSCode

```bash
cd "C:\Users\archi\Downloads\New folder\AuctioPlatform"
```

#### Step 2 — Create Virtual Environment

```bash
python -m venv venv
```

Activate it:
- **Windows:** `venv\Scripts\activate`
- **Mac/Linux:** `source venv/bin/activate`

You should see `(venv)` in your terminal prompt.

#### Step 3 — Install Dependencies

```bash
pip install -r requirements.txt
```

#### Step 4 — Set up MySQL locally

Make sure MySQL is running, then:

```sql
CREATE DATABASE auction_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'auction_user'@'localhost' IDENTIFIED BY 'password123';
GRANT ALL PRIVILEGES ON auction_platform.* TO 'auction_user'@'localhost';
FLUSH PRIVILEGES;
```

#### Step 5 — Create `.env` file (same as Docker step 2 above)

Change `DB_HOST` to `127.0.0.1` in your `.env`:
```env
DB_HOST=127.0.0.1
DB_PORT=3306
```

#### Step 6 — Run Migrations and Start Server

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

---

## 🔐 Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DJANGO_SECRET_KEY` | Django secret key | change this! |
| `DEBUG` | Debug mode | `False` |
| `ALLOWED_HOSTS` | Comma-separated hosts | `localhost,127.0.0.1` |
| `DB_NAME` | MySQL database name | `auction_platform` |
| `DB_USER` | MySQL username | `auction_user` |
| `DB_PASSWORD` | MySQL password | `password123` |
| `DB_HOST` | MySQL host | `mysql` (Docker) / `127.0.0.1` (local) |
| `REDIS_URL` | Redis connection URL | `redis://redis:6379/0` |
| `CELERY_BROKER_URL` | Celery broker | `redis://redis:6379/1` |

---

## ▶️ Running the Application

### Start everything (Docker)
```bash
docker-compose up
```

### Stop everything
```bash
docker-compose down
```

### Stop and delete all data (fresh start)
```bash
docker-compose down -v
```

### View live logs
```bash
# All services
docker-compose logs -f

# Just Django
docker-compose logs -f web

# Just Celery worker
docker-compose logs -f celery_worker
```

### Rebuild after code changes
```bash
docker-compose up --build
```

---

## 👤 Creating a Superuser

```bash
# Docker
docker exec -it auction_platform_web python manage.py createsuperuser

# Local
python manage.py createsuperuser
```

---

## 🌐 Accessing the Application

### HTML Browser Interface

| Page | URL | Access |
|------|-----|--------|
| Home | `/auctions/` | Public |
| Register | `/auctions/register/` | Public |
| Login | `/auctions/login/` | Public |
| Dashboard | `/auctions/dashboard/` | Logged in |
| Browse Auctions | `/auctions/auctions/` | Public |
| Auction Detail | `/auctions/auctions/<id>/` | Public |
| Create Item | `/auctions/items/create/` | Sellers only |
| Profile | `/auctions/profile/` | Logged in |
| Notifications | `/auctions/notifications/` | Logged in |
| **Admin Panel** | `/auctions/admin-panel/` | **Admin only — 403 for others** |
| **Audit Log** | `/auctions/audit-log/` | **permission_required** |
| Django Admin | `/admin/` | Superuser |

### REST API Endpoints

| Group | Base URL |
|-------|----------|
| Auth (JWT) | `/api/auth/` |
| Users | `/api/users/` |
| Auctions | `/api/auctions/` |
| Bids | `/api/bids/` |
| Escrow | `/api/escrow/` |
| Payments | `/api/payments/` |
| Notifications | `/api/notifications/` |
| Audit Logs | `/api/audit-logs/` |

---

## 📮 API Testing with Postman

### Quick Setup

1. Open Postman → **Environments** → **New Environment** → name it `AuctionHub`
2. Add variable: `base_url` = `http://localhost:8000`
3. Add variable: `access_token` = *(blank)*

### Get a Token

```
POST http://localhost:8000/api/auth/token/
Content-Type: application/json

{
  "username": "admin@test.com",
  "password": "adminpass123"
}
```

Copy the `access` value. For all authenticated requests add:
```
Authorization: Bearer <paste_token_here>
```

### Key Test Calls

```bash
# Register
POST /api/auth/register/
{"email":"test@test.com","username":"test","password":"testpass123","password_confirm":"testpass123"}

# Login
POST /api/auth/token/
{"username":"test@test.com","password":"testpass123"}

# List auctions (public)
GET /api/auctions/

# Place bid
POST /api/auctions/1/place-bid/
Authorization: Bearer <token>
{"amount": "150.00"}

# My notifications
GET /api/notifications/
Authorization: Bearer <token>
```

---

## 🧪 Running Tests

```bash
# Docker
docker exec -it auction_platform_web pytest auctions/tests.py -v

# Local
pytest auctions/tests.py -v

# With coverage report
pytest auctions/tests.py --cov=auctions --cov-report=term-missing
```

---

## ✨ Key Features

### Sniper Prevention
When a bid is placed within 5 minutes of auction end, the auction automatically extends by 5 minutes. This prevents last-second "sniping".

### Escrow System
When an auction closes, funds are held in escrow. The seller receives payment only after the buyer confirms delivery (or after 14 days automatically).

### Role-Based Access
Four user roles with different permissions: `admin`, `seller`, `bidder`, `moderator`.

### Audit Trail
Every critical action (bid placed, auction closed, escrow released) is logged immutably in the `AuditLog` table.

---

## 🔐 Permissions & Roles

| Role | Can Do |
|------|--------|
| `bidder` | Browse, bid, view profile, notifications |
| `seller` | Everything bidder can do + create items & auctions |
| `moderator` | View audit logs, moderate content |
| `admin` | Everything + admin panel + Django admin |

### Decorator Usage in Code

```python
@login_required              # Redirects to /auctions/login/ if not authenticated
@seller_required             # 403 if not a seller or admin
@admin_required              # 403 if not staff/admin — used on /auctions/admin-panel/
@auction_owner_required      # 403 if not the auction's seller
@permission_required(...)    # Django built-in — used on /auctions/audit-log/
```

### Demo: Showing 403 to Marker

1. Register as a **Bidder**
2. Navigate to `http://localhost:8000/auctions/admin-panel/`
3. ✅ You will see a **403 Forbidden** page
4. Log in as **admin** → same URL → ✅ Admin panel loads

---

## ⚙️ Background Tasks (Celery)

| Task | Schedule | What it does |
|------|----------|-------------|
| `close_auctions_auto` | Every 5 min | Closes expired auctions, creates escrow |
| `send_auction_ending_reminders` | Every hour | Notifies bidders 24h before end |
| `process_escrow_auto_release` | Daily | Auto-releases escrow after 14 days |
| `cleanup_old_audit_logs` | Monthly | Archives logs older than 1 year |

Check Celery is running:
```bash
docker-compose logs celery_worker
```

---

## 🔧 Troubleshooting

### `Unknown column 'users.user_id'`
Database schema is out of sync. Reset it:
```bash
docker exec -it auction_platform_mysql mysql -u auction_user -ppassword123 -e \
  "DROP DATABASE auction_platform; CREATE DATABASE auction_platform CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
docker exec -it auction_platform_web python manage.py migrate
```

### `URL namespace 'auctions' isn't unique`
Check `config/urls.py` — make sure `auctions.urls` is only included **once**, not at both `/api/` and `/auctions/`.

### Static files / CSS not loading (admin looks broken)
```bash
docker exec -it auction_platform_web python manage.py collectstatic --noinput
```
Also make sure `DEBUG=True` is set in `.env` for local development.

### `Access denied for user 'root'`
Use the app user instead:
```bash
docker exec -it auction_platform_mysql mysql -u auction_user -ppassword123
```

### Port 8000 already in use
```bash
# Windows
netstat -ano | findstr :8000
taskkill /PID <pid> /F

# Mac/Linux
lsof -ti:8000 | xargs kill
```

### Container won't start
```bash
# Full reset
docker-compose down -v
docker-compose up --build
```

### Can't log into Django Admin
Make sure you created a superuser AND that `AUTH_USER_MODEL = 'auctions.User'` is in `settings.py`. The login field is **Email**, not username.

---

## 📦 Useful Docker Commands

```bash
# See running containers
docker ps

# Open a shell inside the web container
docker exec -it auction_platform_web bash

# Run any Django management command
docker exec -it auction_platform_web python manage.py <command>

# Check Celery worker is processing tasks
docker exec -it auction_platform_celery_worker celery -A config inspect active

# View MySQL database tables
docker exec -it auction_platform_mysql mysql -u auction_user -ppassword123 auction_platform -e "SHOW TABLES;"
```

---

## 🗄️ Database Models

```
User ──────────── Item ──────── Auction ──────── Bid
  │                                 │               │
  │                                 │               │
  └── AuditLog          AuctionExtension      Notification
                               │
                            Escrow ──── Payment
```

---

## 📄 License

Built for ICT712 Enterprise Application Development — VIT.
