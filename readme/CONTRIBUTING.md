# Contributing to EduSmart AI Tutor

Thank you for your interest in contributing! This guide explains how to set up the project for development and submit your changes.

---

## 📋 Prerequisites

- Python 3.11+
- Git
- Docker (optional, for containerized testing)
- A Google Gemini API key (free tier works)

---

## 🔧 Development Setup

1. **Fork and clone** the repository:
   ```bash
   git clone https://github.com/your-username/edusmart.git
   cd edusmart
   ```

2. **Create a virtual environment:**
   ```bash
   python -m venv venv
   venv\Scripts\activate      # Windows
   source venv/bin/activate   # Linux/Mac
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment:**
   ```bash
   copy .env.example .env    # Windows
   cp .env.example .env      # Linux/Mac
   # Then edit .env with your API key
   ```

5. **Run the development server:**
   ```bash
   cd backend
   python app.py
   # Visit http://localhost:5000
   ```

---

## 📁 Where to Add Code

| What you're changing | Where |
|---------------------|-------|
| New API route | `backend/app.py` — add `@app.route(...)` |
| New database model | `backend/app.py` — add a `db.Model` class |
| New page/section | `frontend/templates/` — create a new `.html` file |
| Knowledge base topics | `backend/app.py` — add entry to `KNOWLEDGE_BASE` list |
| Styles | `frontend/templates/base.html` — in the `<style>` block |
| Documentation | `readme/` folder |

---

## ✅ Code Standards

- **Backend**: Follow PEP 8. Use type hints where possible.
- **Frontend**: Keep JS in the relevant template file (no separate JS files currently).
- **Security**: Never use `eval()`. Always validate/sanitize user inputs.
- **Commits**: Use conventional commit messages:
  - `feat: add new formula chapter`
  - `fix: calculator log function error`
  - `docs: update API documentation`
  - `style: improve dark mode colors`

---

## 🔀 Pull Request Process

1. Create a branch: `git checkout -b feat/your-feature-name`
2. Make your changes with clear commits
3. Test locally: `python backend/app.py`
4. Test with Docker: `docker-compose up --build`
5. Push and open a Pull Request against `main`
6. Describe your change and why it's needed

---

## 🐛 Reporting Bugs

Open a GitHub Issue with:
- Steps to reproduce
- Expected vs actual behavior
- Python version and OS
- Any error messages from the terminal

---

## 💡 Feature Requests

Open a GitHub Issue with the `enhancement` label. Describe:
- The problem it solves
- How it should work
- Any alternatives considered
