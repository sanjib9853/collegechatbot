# Creative Techno College — Student Portal

A full-stack Flask web portal for **Creative Techno College, Angul** with student login, admin dashboard, results, assignments, notices, and an NLTK-powered JSON keyword chatbot — no LLM or external AI required.

---

## Features

- **Student Portal** — Dashboard, results, assignments, notices
- **Admin Panel** — Manage students, upload results, post notices and assignments
- **Chatbot** — NLTK keyword matching against JSON data files (no Ollama/LLM)
- **Public Chatbot** — Available on the visitor notices page without login
- **Authentication** — Role-based login (student / admin) with Flask-Login
- **Rate Limiting** — Per-route limits via Flask-Limiter

---

## How the Chatbot Works

User messages are tokenized and lemmatized using **NLTK**. A keyword index is built at startup entirely from the JSON files in `data/`. Every query is scored against that index and the best-matching answer is streamed back via SSE.

```
User query → typo correction → NLTK tokenize + lemmatize
           → score against JSON keyword index → stream best answer
```

No keywords or answers are hardcoded in Python. Edit the JSON files to change chatbot behaviour.

---

## Project Structure

```
.
├── app.py                  # Main Flask app — chatbot engine + routes
├── auth.py                 # Login / logout blueprint
├── student.py              # Student dashboard blueprint
├── admin.py                # Admin panel blueprint
├── models.py               # SQLAlchemy models (User, Result, Assignment, Notice)
├── requirements.txt        # Python dependencies
├── .gitignore
├── data/
│   ├── general.json        # General college FAQs with keywords
│   ├── admission.json      # Admission FAQs with keywords
│   ├── collegeinfo.json    # Courses, facilities, placement, faculty
│   ├── contact.json        # Staff and department contacts
│   └── trends.json         # Auto-updated query trend tracker
├── static/
│   ├── chat2.js            # Frontend SSE streaming client
│   ├── style.css           # Main styles
│   └── portal.css          # Portal/dashboard styles
├── templates/              # Jinja2 HTML templates
└── uploads/                # Uploaded assignment files (git-ignored)
```

---

## Requirements

```
flask==3.1.0
flask-login==0.6.3
flask-sqlalchemy==3.1.1
flask-bcrypt==1.0.1
flask-limiter==3.9.3
pymysql==1.1.1
nltk==3.9.1
```

---

## Setup — Virtual Environment

### Windows

```bash
# 1. Clone the repo
git clone https://github.com/your-username/your-repo.git
cd your-repo

# 2. Create virtual environment
python -m venv venv

# 3. Activate it
venv\Scripts\activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Download NLTK data
python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4
```

### macOS / Linux

```bash
# 1. Clone the repo
git clone https://github.com/your-username/your-repo.git
cd your-repo

# 2. Create virtual environment
python3 -m venv venv

# 3. Activate it
source venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Download NLTK data
python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4
```

To deactivate the virtual environment when done:
```bash
deactivate
```

> **Tip:** Add `venv/` to your `.gitignore` so it is never committed to GitHub.

---

## Database Setup (MySQL)

1. Create a MySQL database and user:

```sql
CREATE DATABASE ctc_portal CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'ctc_user'@'localhost' IDENTIFIED BY 'ctc1234';
GRANT ALL PRIVILEGES ON ctc_portal.* TO 'ctc_user'@'localhost';
FLUSH PRIVILEGES;
```

2. The default connection string in `app.py` is:
```
mysql+pymysql://ctc_user:ctc1234@localhost:3307/ctc_portal
```
Override it with an environment variable if needed:
```bash
export DATABASE_URL="mysql+pymysql://user:pass@host:port/dbname"
```

3. Tables and the default admin account are created automatically on first run.

---

## Running the App

```bash
python app.py
```

Visit `http://127.0.0.1:5000` in your browser.

**Default admin credentials:**
```
Roll Number : ADMIN001
Password    : CTC@Admin2024
```
Change the password immediately after first login.

For debug mode:
```bash
FLASK_DEBUG=true python app.py
```

---

## Environment Variables

| Variable       | Default                                                       | Description             |
|----------------|---------------------------------------------------------------|-------------------------|
| `SECRET_KEY`   | `ctc-angul-2024-super-secret-key`                             | Flask session secret    |
| `DATABASE_URL` | `mysql+pymysql://ctc_user:ctc1234@localhost:3307/ctc_portal`  | MySQL connection string |
| `FLASK_DEBUG`  | `false`                                                       | Enable debug mode       |

---

## API Endpoints

| Method | Endpoint       | Auth     | Description                       |
|--------|----------------|----------|-----------------------------------|
| GET    | `/`            | —        | Redirects to dashboard or notices |
| GET    | `/chatbot`     | Required | Chatbot page (logged-in users)    |
| POST   | `/chat`        | Required | SSE chat stream (logged-in)       |
| POST   | `/chat/public` | —        | SSE chat stream (visitor page)    |
| GET    | `/trending`    | —        | Top 5 trending queries            |
| GET    | `/status`      | —        | App status and keyword index size |

### SSE Stream Format

```
data: {"token": "The college offers..."}
data: {"done": true, "full": "...", "links": [...], "suggestions": [...], "topic": "courses"}
```

---

## JSON Keyword Format

All chatbot knowledge lives in `data/*.json`. Add a `keywords` array to any entry:

```json
{
  "question": "What courses are offered?",
  "keywords": ["courses", "programs", "degree", "bca", "bba"],
  "answer": "We offer BCA, BBA, B.Sc CS, and B.Sc DS.",
  "links": [
    { "label": "Apply Online", "url": "https://creativecollege.in/admission" }
  ]
}
```

Restart the server after editing JSON files — the index is built once at startup.

---

## License

MIT
