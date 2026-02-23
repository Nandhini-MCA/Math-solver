# EduSmart AI Tutor

> An AI-powered math tutor web application built with Flask, SQLite, and the Google Gemini API.

---

## 🧩 Features

| Module | Description |
|--------|-------------|
| **AI Solver** | Type or photograph any math problem — get step-by-step solutions powered by Gemini AI, with a built-in knowledge base fallback when AI is offline |
| **Scientific Calculator** | Pure-math engine (sympy) — no AI needed. Supports `sqrt()`, `sin()`, `log()`, `ln()`, `pi`, `e`, `x^y`. History saved to DB per user |
| **Formulas Library** | 12 chapters of reference formulas: Number Sets, Algebra, Geometry, Trig, Matrices, Vectors, Derivatives, Integrals, Series, Probability |
| **Settings** | Profile management + Dark/Light theme toggle (localStorage persistence) |
| **Auth** | Register / Login with bcrypt hashed passwords + session management |

---

## 🗂️ Project Structure

```
Project/
├── frontend/                   # View layer — Jinja2 HTML templates
│   └── templates/
│       ├── base.html           # Master layout, global CSS/JS
│       ├── index.html          # Dashboard shell + navigation
│       ├── login.html          # Login & Register forms
│       ├── ai_solver.html      # AI Solver section
│       ├── calculator.html     # Scientific Calculator section
│       ├── formulas.html       # Formula reference section
│       └── settings.html       # Profile & Theme settings
│
├── backend/                    # Server layer — Flask app + logic
│   ├── app.py                  # Main Flask application (all routes, models, AI)
│   └── requirements.txt        # Python dependencies
│
├── readme/                     # Project documentation
│   ├── README.md               # This file
│   ├── API_DOCUMENTATION.md    # REST API reference
│   └── CONTRIBUTING.md         # How to contribute
│
├── Dockerfile                  # Docker image definition
├── docker-compose.yml          # Docker Compose orchestration
├── requirements.txt            # Python dependencies (for Docker root context)
├── .env                        # Environment variables (API keys, secrets)
├── .dockerignore               # Docker build exclusions
├── .gitignore                  # Git exclusions
└── how-to-run.txt              # Step-by-step setup and run guide
```

---

## 🛠️ Tech Stack

- **Backend**: Python 3.11, Flask, Flask-SQLAlchemy
- **Database**: SQLite (via SQLAlchemy ORM)
- **Frontend**: Jinja2 templates, Bootstrap 5, Vanilla JS
- **AI**: Google Gemini API (`google-generativeai`)
- **Math Engine**: SymPy (safe expression evaluation)
- **Auth**: Werkzeug password hashing + Flask sessions
- **Container**: Docker + Gunicorn

---

## 🔑 Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GOOGLE_API_KEY` | Google Gemini API key | *(hardcoded fallback)* |
| `FLASK_SECRET_KEY` | Flask session secret | *(hardcoded fallback)* |
| `DATABASE_PATH` | SQLite DB file path | `./database.db` |

See `.env` for the template.

---

## 🐳 Quick Start (Docker)

```bash
docker-compose up --build
```

Then open **http://localhost:5000**

See `how-to-run.txt` for full setup options.

---

## 📄 License

MIT License © Mohammed Majeed 2026
