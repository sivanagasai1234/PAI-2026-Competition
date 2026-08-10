# Photography Audition 2026

An enterprise-level, production-grade Django web application built from scratch to manage registration, auditions, payments, and image galleries for a photography competition.

## Features
- **Custom User Authentication:** Uses `AbstractBaseUser` with UUID primary keys. Authenticates via email.
- **Dynamic Site Settings:** Audition entry fees are loaded from a database-managed singleton model (`SiteSettings`) and are fully editable in the Django Admin.
- **Razorpay Integration:** Full payment workflow integration with payment signatures verification, duplicate transaction protection, and database row-locking.
- **Sandbox/Mock Simulation:** Automatic mock payment interface if Razorpay API keys are not supplied in `.env`.
- **Rigorously Validated Gallery Uploads:** Requires exactly two images with textual descriptions. Verifies file size (<5MB), file extensions (`.jpg`, `.jpeg`, `.png`, `.webp`), actual MIME structures (using Pillow), and pixel dimensions (600px min, 4000px max).
- **Responsive Premium Theme:** Elegant white theme designed using Bootstrap 5, glassmorphism elements, dynamic buttons, loaders, alerts, and responsive layouts.
- **Automated Logging:** Separate files for authentication activity, payment logs, uploads, and application exceptions, located in `/logs`.

---

## Tech Stack
- **Python:** 3.13+
- **Django:** 6.1 (Latest Stable)
- **Database:** SQLite (Django ORM ONLY, no raw SQL)
- **CSS:** Bootstrap 5 (White Modern Theme)
- **JS:** Vanilla JS
- **Payment SDK:** Razorpay Official Python SDK
- **Image Processing:** Pillow

---

## File Structure
```
PhotographyAudition/
├── apps/
│   ├── accounts/       # User profile details, custom auth system
│   ├── payments/       # Transaction tracking, Order IDs, SiteSettings
│   ├── gallery/        # Audition portfolio uploads & evaluations
│   ├── dashboard/      # User audition stats & welcome views
│   └── core/           # Layout, landing page, custom errors handler views
├── services/           # Decoupled business logic (Payment, Email, Image, Auth)
├── utilities/          # Validators, middlewares, context processors, mixins
├── templates/          # Responsive layout HTML templates
├── static/             # CSS & JS assets
├── media/              # User-uploaded images
└── logs/               # Operations and security log files
```

---

## Setup & Running Locally

### 1. Install Dependencies
Ensure you have python 3.13+ and a virtual environment activated:
```bash
pip install -r requirements.txt
```

### 2. Configure Environment variables
Create a `.env` file in the project root folder. You can use the `.env.example` file as a starting point.
```bash
cp .env.example .env
```
*Note: If no custom `RAZORPAY_KEY` or `RAZORPAY_SECRET` is defined, the app will automatically launch in **Sandbox / Simulation mode** to facilitate offline testing.*

### 3. Database Migrations
Run migrations to set up database tables:
```bash
python manage.py makemigrations accounts payments gallery dashboard core
python manage.py migrate
```

### 4. Create Superuser (Admin)
Create an administrator to access the admin panel at `/admin/` and configure the entry fee settings:
```bash
python manage.py createsuperuser
```

### 5. Run the Server
Run the local Django development server:
```bash
python manage.py runserver
```
Visit the page at `http://127.0.0.1:8000/`.

---

## Running Verification Tests
Execute the unit and integration tests:
```bash
python manage.py test
```
