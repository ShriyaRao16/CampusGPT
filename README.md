# CampusGPT — AI-Powered Smart Campus Companion

CampusGPT is a web application that brings the everyday needs of a student into one place: an **AI study companion**, a **Lost & Found portal with smart matching**, and a **Food & Dining guide** (hostel mess menu, food-court stalls with prices and one-tap calling). It also includes a **student dashboard** and a role-protected **admin dashboard**.

Built with **Python, Flask, SQLite and the Google Gemini API** as a software-developer internship assessment project.

> **Status:** all core modules are working. See [Known limitations](#known-limitations) and [Future improvements](#future-improvements).

---

## Table of contents

1. [Screenshots](#screenshots)
2. [Features](#features)
3. [Tech stack](#tech-stack)
4. [Project structure](#project-structure)
5. [Installation](#installation)
6. [Configuration (.env)](#configuration-env)
7. [Running the app](#running-the-app)
8. [How to use CampusGPT](#how-to-use-campusgpt)
9. [How it works](#how-it-works)
10. [Database design](#database-design)
11. [Security](#security)
12. [Data sources and disclaimers](#data-sources-and-disclaimers)
13. [Testing](#testing)
14. [Troubleshooting](#troubleshooting)
15. [Known limitations](#known-limitations)
16. [Future improvements](#future-improvements)
17. [AI usage declaration](#ai-usage-declaration)
18. [Author](#author)

---

## Screenshots

> Replace these with your own screenshots (save them in `docs/screenshots/`).

| Dashboard | AI Assistant |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![AI Assistant](docs/screenshots/assistant.png) |

| Lost & Found | Food & Dining |
|---|---|
| ![Lost and Found](docs/screenshots/lost-found.png) | ![Food and Dining](docs/screenshots/food.png) |

| Hostel Mess | Admin dashboard |
|---|---|
| ![Hostel Mess](docs/screenshots/mess.png) | ![Admin](docs/screenshots/admin.png) |

---

## Features

### 1. AI Student Assistant (Google Gemini)
- **Four assistant modes**, each with its own system prompt:
  - **Study** – explains concepts, exam preparation, study plans
  - **Coding** – explains programming, debugs pasted code, formats code blocks
  - **Career** – internship preparation, resume guidance, mock interviews, roadmaps
  - **Productivity** – schedules, task planning, time management
- **Chat history** panel (like modern chat apps): conversations grouped under *Today / Yesterday / Previous 7 days / Older*, open or delete past chats.
- Loading indicator while the model is thinking, empty-message protection, and friendly error messages.
- **Resilient API layer:** retries temporary Google errors, falls back to alternative models, enforces timeouts, and explains quota errors clearly.
- API key is kept on the server in an environment variable and is never sent to the browser.

### 2. Campus Lost & Found
- Report **lost** or **found** items with name, description, category, location, date and an optional **photo**.
- Browse all reports with **search**, **filters** (type, category, status) and pagination.
- Item detail page with the reporter's contact note (optional, typed by the reporter).
- **Recovery status** can be updated only by the reporter or an admin. An item is never shown as recovered unless its status is actually updated.
- **Smart matching:** each open report shows *possible matches* from the opposite type, scored on category, description keywords, location and date, with the reasons listed.

### 3. Food & Dining
- **Hostel mess menu** – daily and weekly view for breakfast, lunch, snacks and dinner. Dishes are grouped (*Rice & Tiffin, Curries & more, Sides, Sweets & fruit, Drinks, Special*) and meals are colour-coded.
- **Java Food Court directory** – 11 stalls with complete menus and prices (more than a thousand dishes), opening hours and locations.
- **Search** by stall name, cuisine or any dish (for example "biryani" or "milkshake"), plus a live search box inside each stall's menu.
- **Click-to-call phone numbers:** on a phone, tapping a number opens the dialer (`tel:` link); on a computer, clicking copies the number to the clipboard.
- **Student picks:** students share short tips about what is good at each stall (up to 5 tips per stall per student).
- Vendor Square section is planned and will be added when its menu is available.

### 4. Student Dashboard
Welcome section, quick access to the assistant, Lost & Found shortcuts, today's mess menu, recent Lost & Found reports, food vendors with phone numbers, and a short "Good to know" box.

### 5. Admin Dashboard (role-based)
- Overview with live counts and recent activity.
- **Lost & Found:** filter reports, change recovery status, delete reports (photos are removed too).
- **Mess menu editor:** edit any day and meal, add timings and limited specials.
- **Stalls:** add or edit stalls, and add, edit or delete dishes and prices.
- **Student tips:** review and delete tips.
- Every admin route is protected by a single server-side check; students cannot open it.

---

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript|
| Backend | Python 3.10+, Flask (blueprints, application factory) |
| Authentication | Flask-Login sessions, Werkzeug password hashing |
| Database | SQLite via Flask-SQLAlchemy (SQLAlchemy ORM) |
| AI | Google Gemini API through the official `google-genai` Python SDK |
| Configuration | `python-dotenv` (`.env` file) |
| Tools | Git, GitHub, VS Code |

---

## Project structure

```
CampusGPT/
├── app/
│   ├── __init__.py            # application factory, blueprints, error pages, `create-admin` command
│   ├── extensions.py          # shared db and login-manager objects
│   ├── models.py              # all database tables
│   ├── utils.py               # helper decorators
│   ├── routes/
│   │   ├── auth.py            # register, login, logout
│   │   ├── main.py            # student dashboard, assistant page, profile
│   │   ├── chat.py            # JSON API for the AI assistant and chat history
│   │   ├── lostfound.py       # Lost & Found pages, photo upload, status updates
│   │   ├── food.py            # mess menu, food court, stall pages, student picks
│   │   └── admin.py           # admin dashboard (protected by before_request)
│   ├── services/
│   │   ├── gemini_service.py  # Gemini calls, assistant modes, retry and fallback logic
│   │   └── matching.py        # Lost & Found matching algorithm
│   ├── templates/             # base layout, dashboard, assistant, auth/, lost_found/, food/, admin/
│   └── static/
│       ├── css/style.css
│       ├── js/                # main.js, chat.js, food.js
│       └── uploads/           # uploaded item photos (not committed)
├── seed_data/
│   ├── mess_menu.json         # hostel mess menu
│   └── java_food_court.json   # food court stalls, menus, prices
├── seed_food.py               # loads the seed data into the database
├── config.py                  # configuration read from environment variables
├── run.py                     # entry point
├── requirements.txt
├── .env.example               # template for your own .env
└── README.md
```

---

## Installation

### Prerequisites
- **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/).)
- **Git** ([git-scm.com](https://git-scm.com/downloads))
- A **Google Gemini API key** (free from [Google AI Studio](https://aistudio.google.com/apikey))

### 1. Clone the repository
```bash
git clone https://github.com/YOUR-USERNAME/CampusGPT.git
cd CampusGPT
```

### 2. Create and activate a virtual environment

**Windows (PowerShell)**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```
If PowerShell blocks the script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

**macOS / Linux**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install the dependencies
```bash
pip install -r requirements.txt
```

### 4. Create your `.env` file
**Windows**
```powershell
copy .env.example .env
```
**macOS / Linux**
```bash
cp .env.example .env
```
Then open `.env` and fill in your values (see [Configuration](#configuration-env)).

### 5. Load the food data
```bash
python seed_food.py
```
This creates the database tables and loads the mess menu and the food-court stalls. It is safe to run again; it updates data instead of duplicating it.

### 6. Create an admin account
```bash
flask --app run create-admin
```
You will be asked for a name, email and password (at least 8 characters). Admin accounts can only be created this way; public registration always creates student accounts.

---

## Configuration (.env)

| Variable | Required | Description |
|---|---|---|
| `SECRET_KEY` | Yes | Long random string used to sign sessions. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `GEMINI_API_KEY` | Yes (for the assistant) | Your Google Gemini API key |
| `GEMINI_MODEL` | No | Main model name (see note below) |
| `GEMINI_FALLBACK_MODELS` | No | Comma-separated backup models, tried in order if the main model is busy or out of quota (no spaces) |

Example:
```
SECRET_KEY=paste-a-long-random-string-here
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_FALLBACK_MODELS=gemini-3.1-flash-lite,gemini-3.8-flash
```

> **Model names change over time.** To see which models your key can use:
> ```python
> from google import genai
> client = genai.Client(api_key="YOUR_KEY")
> for m in client.models.list():
>     if "generateContent" in (m.supported_actions or []):
>         print(m.name.replace("models/", ""))
> ```

**Never commit your `.env` file.** It is already listed in `.gitignore`.

---

## Running the app

```bash
python run.py
```
Open **http://127.0.0.1:5000** in your browser, register a student account (or log in as the admin you created) and explore.

---

## How to use CampusGPT

### As a student
1. **Register** and log in. You land on the dashboard.
2. **AI Assistant** – pick a mode, choose a starter or type a question. Past chats appear in the left panel.
3. **Lost & Found** – *I lost something* / *I found something* to file a report with a photo; search and filter existing reports; open a report to see possible matches.
4. **Food & Dining** – view today's or the weekly mess menu, browse food-court stalls, search for a dish, tap a phone number to call (or click to copy), and share a tip on a stall.

### As an admin
1. Log in with the admin account. An **Admin** link appears in the sidebar.
2. Use the tabs: **Overview**, **Lost & Found**, **Mess menu**, **Stalls**, **Student tips**.

---

## How it works

### Architecture
CampusGPT is a classic server-rendered Flask application with a small JSON API for the chat.

```
Browser ──HTTP──▶ Flask blueprints (auth, main, chat, lostfound, food, admin)
                        │
                        ├──▶ SQLAlchemy models ──▶ SQLite database
                        └──▶ services: Gemini API client, matching algorithm
```

- **Application factory** (`create_app`) builds the app and registers one **blueprint per module**.
- Pages are rendered with **Jinja2 templates**; the chat uses `fetch()` calls to JSON endpoints.
- **Services** keep business logic (AI calls, matching) separate from the routes.

### AI integration
1. The browser sends `POST /api/chat` with the message and the conversation id.
2. The server validates the input (non-empty, max 2,000 characters, valid mode) and loads the last 20 messages of that conversation.
3. `gemini_service.generate_reply()` sends the history and the mode's **system instruction** to Gemini through the official SDK.
4. Temporary errors (500/503/504) are retried once and then the next fallback model is tried; quota errors (429) skip to the next model; a time limit stops long waits.
5. Both messages are saved only after a successful reply, so failed requests never leave empty chats in the history.

### Lost & Found matching
Every lost/found pair gets a score out of 100:

| Signal | Points |
|---|---|
| Same category | 30 |
| Shared keywords in item name and description | up to 40 |
| Shared words in the location | up to 20 |
| Found within 14 days after the item was lost | 10 |

Common words are ignored. Pairs scoring **40 or more** are shown as *possible matches*, together with the reasons. The algorithm is rule-based and fully explainable; a match is only a suggestion, never a claim that the item has been recovered.

### Click-to-call
Phone numbers are `tel:` links. JavaScript detects touch devices: on phones the link dials, on computers it copies the number using the Clipboard API (with a fallback for older browsers).

---

## Database design

SQLite, accessed through SQLAlchemy models (`app/models.py`).

| Table | Purpose |
|---|---|
| `users` | accounts: name, email, **hashed** password, role (`student` / `admin`) |
| `conversations` | one AI chat thread per row (user, mode, title, timestamps) |
| `chat_messages` | messages of a conversation (role `user`/`model`, content) |
| `lost_found_items` | lost and found reports (type, category, location, date, photo, status, reporter) |
| `food_vendors` | food-court stalls (contact, hours, location, cuisine) |
| `vendor_menu_items` | dishes and prices of a stall |
| `menu_items` | hostel mess menu: one row per day and meal |
| `stall_tips` | student tips about stalls |

Relationships: a user has many conversations, reports and tips; a conversation has many messages; a stall has many dishes and tips (deleting a stall deletes them as well). Primary keys, foreign keys, timestamps, a unique constraint on mess day/meal and backend validation are used throughout.

---

## Security

- **Passwords** are hashed with Werkzeug (`generate_password_hash`); plain passwords are never stored.
- **Secrets** (secret key, API key) live in environment variables, never in the code or the browser.
- **Role-based access:** admins are created only from the command line; all admin routes are protected by one `before_request` check (anonymous → login page, student → 403).
- **Ownership checks:** students can only open their own chats, change the status of their own reports, and delete their own tips.
- **Input validation** is done on the server for every form (lengths, formats, allowed values, numeric ranges).
- **File uploads:** extension check, real file-signature check, random file names, 5 MB size limit.
- **XSS protection:** Jinja2 auto-escaping; AI replies are HTML-escaped before simple formatting is applied.
- **Redirect safety:** "go back" URLs are accepted only if they point to the application's own pages.
- Session cookies are `HttpOnly` and `SameSite=Lax`.

---

## Data sources and disclaimers

- **Hostel mess menu:** transcribed from a student-supplied photo of the hostel mess notice dated **10.04.2026**. Menus change, so confirm with the mess notice board. Meal timings were not part of the source and can be added by an admin.
- **Java Food Court:** stalls, menus, prices, phone numbers and listed ratings come from a **student-compiled list**. Phone numbers and locations appear only where the source listed them. Prices may change; please confirm with the stall. One suspicious price in the source (Butty: *Double Egg Double Paneer*) is flagged in the app.
- **Vendor Square:** not included yet; no data has been invented for it.
- The AI assistant can make mistakes; important answers should be double-checked. It is instructed not to invent campus-specific facts such as menus, timetables or phone numbers.
- No private or sensitive data is collected beyond name, email and a password hash.

---

## Testing

The project was tested manually, module by module. A quick start-up check:

```bash
python -c "from app import create_app; create_app(); print('OK')"
```

Manual test checklist:

| Area | What to check |
|---|---|
| Auth | register validation (short password, bad email), login/logout, wrong password message |
| Access control | a student opening `/admin` gets 403; the Admin link is hidden for students; logged-out users are redirected to login |
| AI assistant | all four modes answer; history survives a refresh; delete a chat; empty message is blocked; a wrong API key shows a friendly error |
| Lost & Found | create lost and found reports with photos; search and filters; matches appear; only the owner/admin can change status; invalid image is rejected |
| Food | day/week mess menu; stall search by dish; menu filter; phone copy/call; tips (add, limit of 5, delete own) |
| Admin | status changes, report deletion, menu edit, stall and dish add/edit/delete, tip deletion, validation errors |
| Responsive | all pages on a narrow (mobile) window |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'flask'` | Activate the virtual environment and run `pip install -r requirements.txt` |
| PowerShell: *running scripts is disabled* | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| Assistant says *model not found* | The model name in `.env` is wrong or retired; list your models (see [Configuration](#configuration-env)) |
| Assistant says *too many requests* | The free-tier quota of that model is used up; add fallback models or wait for the reset |
| Assistant says *very busy* | Temporary Google overload (503); try again in a minute |
| `no such column` after pulling updates | Run `python seed_food.py` once; it adds missing columns to `food_vendors`. For other schema changes delete `campusgpt.db` and recreate it (this removes local data) |
| Page shows no styling | Hard refresh with **Ctrl + Shift + R** |
| Changes in `.env` ignored | Restart the server; `.env` is read at start-up |

---

## Known limitations

- No CSRF tokens on forms (SameSite cookies are used as a mitigation).
- SQLite and the Flask development server are for development, not for production traffic.
- Matching is keyword based and cannot understand synonyms (for example "phone" and "mobile").
- Food data is a snapshot supplied by students and is not updated automatically.
- No email verification, password reset or user-management screen.
- The AI assistant does not stream replies; the answer appears when it is complete.
- No rate limiting per user.
- Free-tier Gemini quotas can be reached during heavy use.

## Future improvements

- CSRF protection (Flask-WTF), rate limiting, email verification and password reset.
- Production deployment: PostgreSQL, Gunicorn behind a reverse proxy, HTTPS, database migrations with Flask-Migrate.
- Streaming AI responses and file/image input for the assistant.
- Smarter matching using text embeddings and image similarity.
- Push or email notifications when a possible match appears.
- Vendor Square, live order links, student ratings and moderation tools.
- Automated tests (pytest) and a CI workflow on GitHub Actions.
- Dark mode and accessibility audit.

---
## Author

**SHRIYA RAO**
GitHub: [@ShriyaRao16](https://github.com/ShriyaRao16)


