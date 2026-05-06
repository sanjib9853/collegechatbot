from flask import Flask, render_template, request, jsonify, Response, stream_with_context, redirect, url_for
from flask_login import LoginManager, login_required, current_user
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import json, os, logging, re, sys

from models import db, bcrypt, User
from auth import auth
from student import student
from admin import admin_bp

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True

# ── Config ─────────────────────────────────────────────────────────────────────
app.config["SECRET_KEY"]              = os.environ.get("SECRET_KEY", "ctc-angul-2024-super-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL",
    "mysql+pymysql://ctc_user:ctc1234@localhost:3307/ctc_portal"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# ── Upload folder ──────────────────────────────────────────────────────────────
BASE_DIR                         = os.path.abspath(os.path.dirname(__file__))
app.config["UPLOAD_FOLDER"]      = os.path.join(BASE_DIR, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024   # 50 MB

# ── Extensions ─────────────────────────────────────────────────────────────────
db.init_app(app)
bcrypt.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view             = "auth.login"
login_manager.login_message          = "Please log in to access this page."
login_manager.login_message_category = "warning"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# ── Rate Limiting ───────────────────────────────────────────────────────────────
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

# ── Blueprints ──────────────────────────────────────────────────────────────────
app.register_blueprint(auth)
app.register_blueprint(student)
app.register_blueprint(admin_bp)

DATA_FOLDER = "data"

# ── Logging (safe stdout wrapper — guards against non-tty / piped environments) ─
_log_handlers = [logging.FileHandler("chatbot.log", encoding="utf-8")]
try:
    _stdout_fd = sys.stdout.fileno()
    _log_handlers.append(
        logging.StreamHandler(
            open(_stdout_fd, mode="w", encoding="utf-8", buffering=1, closefd=False)
        )
    )
except Exception:
    _log_handlers.append(logging.StreamHandler(sys.stdout))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=_log_handlers
)

# ── Create required folders ─────────────────────────────────────────────────────
for _folder in [DATA_FOLDER, app.config["UPLOAD_FOLDER"]]:
    if not os.path.exists(_folder):
        os.makedirs(_folder)


# ══════════════════════════════════════════════════════════════════════════════
# ── JSON Helpers ────────────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def load_json_safe(filename):
    path = os.path.join(DATA_FOLDER, filename)
    try:
        if not os.path.exists(path):
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logging.error(f"Error loading {filename}: {e}")
        return {}


def sanitize_input(text: str) -> str:
    text = (text
            .replace("&amp;", "&").replace("&lt;", "<")
            .replace("&gt;", ">").replace("&quot;", '"')
            .replace("&#x27;", "'"))
    text = re.sub(r"<[^>]+>", "", text)
    text = " ".join(text.split())
    return text


import nltk as _nltk

_NLTK_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nltk_data")
if os.path.exists(_NLTK_DIR):
    _nltk.data.path.insert(0, _NLTK_DIR)

try:
    from nltk.tokenize import word_tokenize
    from nltk.corpus   import stopwords
    from nltk.stem     import WordNetLemmatizer
    _lemmatizer   = WordNetLemmatizer()
    _stopwords_en = set(stopwords.words("english"))
    _NLTK_READY   = True
    logging.info("[NLP] NLTK loaded successfully")
except LookupError:
    _NLTK_READY = False
    logging.warning(
        "[NLP] NLTK data missing — falling back to regex tokeniser. "
        "Run: python -m nltk.downloader punkt_tab stopwords wordnet omw-1.4"
    )
    # Define stubs so code below doesn't need guards everywhere
    class _FakeLemmatizer:
        def lemmatize(self, w): return w
    _lemmatizer   = _FakeLemmatizer()
    _stopwords_en = set()

# Domain-noise stopwords (never useful for college chatbot)
_EXTRA_STOPS = {
    "tell", "show", "give", "want", "know", "please",
    "ask", "find", "say", "go", "like", "need", "also", "get",
    "us", "me", "my", "their", "your"
}

# Words NLTK marks as stopwords but we must keep for meaning
_STOPWORD_WHITELIST = {
    "about", "who", "what", "where", "how", "which", "when",
    "is", "are", "has", "have", "any", "no", "not",
    "own", "owner", "head", "top", "all"
}

# Effective stop set — computed once
_STOPS = (_stopwords_en | _EXTRA_STOPS) - _STOPWORD_WHITELIST


# ── Common misspelling map — keeps it 100 % in Python/config, not JSON ─────
_TYPO_MAP = {
    "plaisment": "placement", "plasement": "placement", "plaisement": "placement",
    "admision": "admission",  "admisun": "admission",
    "facilty": "facility",    "faciltiy": "facility",  "facilitys": "facilities",
    "scolarship": "scholarship", "scholarsip": "scholarship",
    "hostal": "hostel",       "hosel": "hostel",
    "transpurt": "transport",
    "pricipal": "principal",  "princpal": "principal",
    "cheirman": "chairman",
    "administrasion": "administration",
    "contacu": "contact",     "kontact": "contact",
    "locasion": "location",   "adress": "address",
    "exem": "exam",
    "fess": "fees",
    "hilights": "highlights", "hightlights": "highlights",
    "highlites": "highlights","hoghlights": "highlights", "highilites": "highlights",
    "amenitys": "amenities",
    "menter": "mentor",
    "vice prinicipal": "vice principal",
    "viceprincipal": "vice principal",
}


def _correct_typos(text: str) -> str:
    words = text.split()
    out   = []
    i     = 0
    while i < len(words):
        # Try two-word combo first (e.g. "vice prinicipal")
        if i + 1 < len(words):
            pair = (words[i] + " " + words[i + 1]).lower()
            if pair in _TYPO_MAP:
                out.append(_TYPO_MAP[pair])
                i += 2
                continue
        lower = words[i].lower()
        out.append(_TYPO_MAP.get(lower, words[i]))
        i += 1
    return " ".join(out)


def _normalise(kw: str) -> str:
    """Lowercase, collapse whitespace, lemmatise single words."""
    kw = " ".join(kw.lower().split())
    if " " not in kw:
        kw = _lemmatizer.lemmatize(kw)
    return kw


# ══════════════════════════════════════════════════════════════════════════════
# ── KEYWORD INDEX — built 100 % from JSON files at startup ───────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _build_keyword_index() -> dict:
    """
    Build a flat  keyword_norm → [(label, answer, links), ...]  index
    entirely from data/*.json files.  No keywords or answers are hardcoded
    in Python — edit the JSON files to change chatbot behaviour.
    """
    index: dict = {}

    def _register(keywords: list, label: str, answer: str, links: list = None):
        if not answer or not keywords:
            return
        entry = (label, answer, links or [])
        for kw in keywords:
            kw_norm = _normalise(str(kw))
            if not kw_norm:
                continue
            index.setdefault(kw_norm, [])
            if entry not in index[kw_norm]:
                index[kw_norm].append(entry)
            # Also register lemmatised form of multi-word keywords
            lemma_kw = " ".join(_lemmatizer.lemmatize(w) for w in kw_norm.split())
            if lemma_kw != kw_norm:
                index.setdefault(lemma_kw, [])
                if entry not in index[lemma_kw]:
                    index[lemma_kw].append(entry)

    # ── collegeinfo.json ───────────────────────────────────────────────────────
    ci = load_json_safe("collegeinfo.json").get("college_info", {})

    _register(
        ci.get("locations", {}).get("keywords", []),
        "Location",
        f"Campus: {ci.get('locations', {}).get('campus', '')}. "
        f"Corporate office: {ci.get('locations', {}).get('corporate_office', '')}"
    )

    _register(
        ci.get("contact", {}).get("keywords", []),
        "Contact Info",
        f"Phone: {ci.get('contact', {}).get('phone', '')}. "
        f"Email: {ci.get('contact', {}).get('email', '')}"
    )

    _register(
        ci.get("about", {}).get("keywords", []),
        "About College",
        f"{ci.get('about', {}).get('description', '')} "
        f"Established: {ci.get('established', '')}. "
        f"Affiliated to: {ci.get('affiliation', '')}. "
        f"Approval: {ci.get('approval', '')}. "
        f"Phone: {ci.get('contact', {}).get('phone', '')}. "
        f"Website: {ci.get('website', {}).get('official', '')}"
    )

    cs = ci.get("courses_section", {})
    courses_text = (
        "Creative Techno College offers "
        + str(len(cs.get("items", [])))
        + " programs: "
        + ", ".join(
            f"{item.get('name', '')} ({item.get('duration', '')})"
            for item in cs.get("items", [])
        )
        + ". All are full-time programs."
    )
    _register(cs.get("keywords", []), "Courses Offered", courses_text)

    for item in cs.get("items", []):
        _register(
            item.get("keywords", []),
            item.get("name", "Course"),
            f"{item.get('name', '')} — {item.get('duration', '')} full-time. {item.get('details', '')}"
        )

    _register(
        ci.get("facilities", {}).get("keywords", []),
        "Facilities",
        " | ".join(ci.get("facilities", {}).get("list", []))
    )

    pl = ci.get("placement", {})
    _register(
        pl.get("keywords", []),
        "Placement",
        f"{pl.get('description', '')} Top recruiters: {', '.join(pl.get('top_recruiters', []))}"
    )

    _register(
        ci.get("highlights", {}).get("keywords", []),
        "Highlights",
        " | ".join(ci.get("highlights", {}).get("list", []))
    )

    sm = ci.get("social_media", {})
    if sm:
        _register(
            sm.get("keywords", []),
            "Social Media",
            f"Facebook: {sm.get('facebook', '')} | Instagram: {sm.get('instagram', '')}"
        )

    # ── contact.json ──────────────────────────────────────────────────────────
    cp = load_json_safe("contact.json").get("contact_page", {})

    ch = cp.get("chairman", {})
    _register(
        ch.get("keywords", []),
        "Chairman",
        f"{ch.get('name', '')} is the {ch.get('designation', '')}. "
        f"Phone: {ch.get('phone', '')}"
    )

    af = cp.get("administration_and_finance", {})
    ga = af.get("general_administration", {})
    _register(
        af.get("keywords", []),
        "Administration",
        f"{ga.get('name', '')} handles administration. "
        f"Phones: {', '.join(ga.get('phones', []))}. "
        f"Email: {ga.get('email', '')}"
    )

    sc = af.get("scholarship_and_financial_aid", {})
    _register(
        sc.get("keywords", []),
        "Scholarship Contact",
        f"{sc.get('name', '')} — Phone: {sc.get('phone', '')} "
        f"Email: {sc.get('email', '')}"
    )

    fp = af.get("fees_and_payments", {})
    _register(
        fp.get("keywords", []),
        "Fees Contact",
        f"{fp.get('name', '')} — Phone: {fp.get('phone', '')} "
        f"Email: {fp.get('email', '')}"
    )

    adm = af.get("admissions", {})
    _register(
        adm.get("keywords", []),
        "Admission Office",
        f"Front Office. Phones: {', '.join(adm.get('phones', []))}"
    )

    ht = cp.get("hostel_and_transport", {})
    _register(
        ht.get("keywords", []),
        "Hostel & Transport",
        "Yes, hostel facilities are available for both boys and girls. "
        "Boys hostel is in Angul city; girls hostel is at Baluakata campus. "
        "Transport (college bus) is also available."
    )

    ts = ht.get("transport_services", {})
    _register(
        ts.get("keywords", []),
        "Transport Contact",
        " | ".join(
            f"{c.get('name', '')} Ph: {c.get('phone', '')}"
            for c in ts.get("contacts", [])
        )
    )

    hb = ht.get("hostel_boys", {})
    _register(
        hb.get("keywords", []),
        "Boys Hostel Contact",
        " | ".join(
            f"{c.get('name', '')} Ph: {c.get('phone', '')}"
            for c in hb.get("contacts", [])
        )
    )

    hg = ht.get("hostel_girls", {})
    _register(
        hg.get("keywords", []),
        "Girls Hostel Contact",
        " | ".join(
            f"{c.get('name', '')} Ph: {c.get('phone', '')}"
            for c in hg.get("contacts", [])
        )
    )

    tcd = cp.get("training_and_career_development", {})
    _register(
        tcd.get("keywords", []),
        "Placement",
        f"{pl.get('description', 'The college has a dedicated placement cell.')} "
        f"Top recruiters: {', '.join(pl.get('top_recruiters', []))}"
    )

    tp = tcd.get("training_and_placement", {})
    _register(
        tp.get("keywords", []),
        "Placement Officers",
        " | ".join(
            f"{c.get('name', '')} Ph: {c.get('phone', '')}"
            for c in tp.get("contacts", [])
        )
    )

    al = tcd.get("alumni", {})
    _register(
        al.get("keywords", []),
        "Alumni Contact",
        f"{al.get('name', '')} — Phone: {al.get('phone', '')}"
    )

    acs   = cp.get("academic_and_student_support", {})
    asupp = acs.get("academic_support", {})
    _register(
        acs.get("keywords", []),
        "Academic Support",
        f"{asupp.get('name', '')} — Phone: {asupp.get('phone', '')}"
    )

    ex = acs.get("examination_and_certificates", {})
    _register(
        ex.get("keywords", []),
        "Exam & Certificates",
        f"{ex.get('name', '')} — Phone: {ex.get('phone', '')}"
    )

    # ── general.json ──────────────────────────────────────────────────────────
    for item in load_json_safe("general.json").get("general_info", []):
        raw_links  = item.get("links", [])
        item_links = raw_links if isinstance(raw_links, list) else []
        _register(
            item.get("keywords", []),
            item.get("question", "General Info"),
            item.get("answer", ""),
            item_links
        )

    # ── admission.json ────────────────────────────────────────────────────────
    for item in load_json_safe("admission.json").get("admission_faq", []):
        raw_links = item.get("links", {})
        if isinstance(raw_links, dict):
            item_links = [{"label": lbl, "url": url} for lbl, url in raw_links.items()]
        elif isinstance(raw_links, list):
            item_links = raw_links
        else:
            item_links = []
        _register(
            item.get("keywords", []),
            item.get("question", "Admission Info"),
            item.get("answer", ""),
            item_links
        )

    return index


_KW_INDEX: dict = _build_keyword_index()
logging.info(
    f"[NLP] Keyword index ready — {len(_KW_INDEX)} unique keywords indexed from JSON files"
)


# ══════════════════════════════════════════════════════════════════════════════
# ── TOKENISER ─────────────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _tokenise(query: str) -> list:
    
    query = _correct_typos(query)
    q     = query.lower().strip()

    if _NLTK_READY:
        raw_tokens = word_tokenize(q)
    else:
        raw_tokens = re.sub(r"[^\w\s]", " ", q).split()

    cleaned = []
    for tok in raw_tokens:
        tok = tok.lower()
        if not tok.isalpha() or len(tok) < 2:
            continue
        if tok in _STOPS:
            continue
        cleaned.append(_lemmatizer.lemmatize(tok))

    bigrams    = [cleaned[i] + " " + cleaned[i + 1] for i in range(len(cleaned) - 1)]
    all_tokens = bigrams + cleaned
    logging.info(f"[NLP] tokens={cleaned}  bigrams={bigrams}")
    return all_tokens


# ══════════════════════════════════════════════════════════════════════════════
# ── SCORER ────────────────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _score_query(query: str) -> list:
    
    tokens      = _tokenise(query)
    all_entries = []
    entry_pos   = {}
    scores      = {}

    for tok in tokens:
        tok_norm = _normalise(tok)
        if tok_norm not in _KW_INDEX:
            continue
        word_count = len(tok_norm.split())
        weight     = (3 if word_count > 1 else 1) * word_count

        for entry in _KW_INDEX[tok_norm]:
            eid = id(entry)
            if eid not in entry_pos:
                entry_pos[eid] = len(all_entries)
                all_entries.append(entry)
            scores[entry_pos[eid]] = scores.get(entry_pos[eid], 0) + weight

    if not scores:
        return []

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [all_entries[i] for i, _ in ranked]


# ══════════════════════════════════════════════════════════════════════════════
# ── GREETING & OFF-TOPIC DETECTION ──────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

_GREETINGS = {
    "hi", "hii", "hiii", "hello", "hey", "helo",
    "good morning", "good afternoon", "good evening", "good night",
    "howdy", "sup", "what's up", "whats up",
    "namaste", "namaskar", "greetings", "yo", "heya"
}

# College-domain keywords for off-topic filter — sourced from JSON index
# We derive these automatically from all indexed keywords so it stays in sync.
def _build_college_vocab() -> set:
    vocab = set()
    for kw in _KW_INDEX.keys():
        for word in kw.split():
            if len(word) > 2:
                vocab.add(word)
    # Ensure core terms always present even if not in any keyword phrase
    vocab.update({
        "college", "ctc", "creative", "techno", "angul", "course", "courses",
        "admission", "hostel", "placement", "fee", "fees", "bca", "bba", "bsc",
        "result", "notice", "scholarship", "contact", "phone", "email", "faculty",
        "principal", "chairman", "dean", "library", "lab", "transport", "bus",
        "apply", "enroll", "register", "exam", "certificate", "affiliation",
        "university", "utkal", "aicte", "facility", "facilities", "about",
        "info", "highlight", "recruiter", "job", "owner", "founder", "director",
        "vice", "gymkhana", "club", "disha", "sports", "cultural", "website",
        "manoj", "krishnasis", "bhabani", "gyanendra", "warden", "alumni",
    })
    return vocab

_COLLEGE_VOCAB: set = set()   # filled after _KW_INDEX is built (see below)

_OFF_TOPIC_PATTERNS = [
    r"^\d+\s*[\+\-\*\/]\s*\d+",
    r"^what\s+is\s+\d+",
    r"^calculate\s+",
    r"^solve\s+",
]


def is_greeting(query: str) -> bool:
    cleaned = query.lower().strip().rstrip("!.,?")
    return cleaned in _GREETINGS or (
        len(cleaned.split()) <= 2
        and any(cleaned.startswith(g) for g in ["hi", "hey", "hello", "hii", "namaste"])
    )



def is_off_topic(query: str) -> bool:
    q = query.lower().strip()
    for pattern in _OFF_TOPIC_PATTERNS:
        if re.search(pattern, q):
            return True
    tokens = set(
        _lemmatizer.lemmatize(t)
        for t in re.sub(r"[^\w\s]", " ", q).split()
        if t
    )
    return not any(t in _COLLEGE_VOCAB for t in tokens)

# Build vocab after index is ready
_COLLEGE_VOCAB = _build_college_vocab()


# ══════════════════════════════════════════════════════════════════════════════
# ── TOPIC DETECTION ──────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def detect_topic(query: str) -> str:
    ranked = _score_query(query)
    if not ranked:
        return "general"
    label     = ranked[0][0]
    topic_map = {
        "courses":    ["Courses", "BCA", "BBA", "B.Sc", "Bachelor", "Science"],
        "admission":  ["Admission"],
        "fees":       ["Fees", "Scholarship"],
        "hostel":     ["Hostel"],
        "placement":  ["Placement"],
        "facilities": ["Facilities", "Transport", "Lab", "Highlights"],
        "contact":    ["Chairman", "Principal", "Dean", "Admin",
                       "Contact", "Alumni", "Officers", "Exam"],
        "about":      ["About", "Location", "Social"],
    }
    for topic, keys in topic_map.items():
        if any(k.lower() in label.lower() for k in keys):
            return topic
    return "general"


# ══════════════════════════════════════════════════════════════════════════════
# ── LINK EXTRACTION ───────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def extract_links(text: str) -> list:
    links = []
    seen  = set()

    for pattern in [r"\+91\s?\d{10}", r"\+91\s?\d{5}\s?\d{5}", r"\b\d{10}\b"]:
        for phone in re.findall(pattern, text):
            clean = re.sub(r"\s+", "", phone).replace("+91", "")
            if clean.startswith("0"):
                clean = clean[1:]
            if len(clean) == 10 and clean.isdigit() and clean not in seen:
                seen.add(clean)
                links.append({"label": f"📞 Call {clean}", "url": f"tel:+91{clean}"})

    for email in re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text):
        if email not in seen:
            seen.add(email)
            links.append({"label": "📧 Email", "url": f"mailto:{email}"})

    for url in re.findall(r"https?://[^\s<>\"{}|\\^`\[\])]+", text):
        url = url.rstrip(".,;:!?)")
        if url not in seen:
            seen.add(url)
            label_map = {
                "facebook":    "📘 Facebook",
                "instagram":   "📷 Instagram",
                "maps.google": "📍 View on Map",
                "wa.me":       "💬 WhatsApp",
            }
            label = next((v for k, v in label_map.items() if k in url.lower()), "🌐 Visit Website")
            links.append({"label": label, "url": url})

    return links


# ══════════════════════════════════════════════════════════════════════════════
# ── TREND TRACKING ────────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

_MAX_TREND_KEY_LEN = 80
_BOT_MARKERS       = [
    "lpa", "placement rate", "the college has", "located at",
    "the girls", "the boys", "keywords", "top recruiters"
]


def _is_valid_trend(query: str) -> bool:
    return (
        len(query) <= _MAX_TREND_KEY_LEN
        and not any(m in query.lower() for m in _BOT_MARKERS)
    )


def update_trends(user_query: str):
    clean = sanitize_input(user_query).lower().strip()
    if not _is_valid_trend(clean):
        return
    path   = os.path.join(DATA_FOLDER, "trends.json")
    trends = load_json_safe("trends.json")
    trends[clean] = trends.get(clean, 0) + 1
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(trends, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logging.error(f"Error updating trends: {e}")


def get_trending_recommendations(current_query: str, limit: int = 3) -> list:
    trends  = load_json_safe("trends.json")
    current = sanitize_input(current_query).lower().strip()
    return sorted(
        [q for q in trends if q != current and _is_valid_trend(q)],
        key=lambda x: trends[x],
        reverse=True
    )[:limit]



def ask_json_stream(user_query: str):
    
    suggestions = get_trending_recommendations(user_query, limit=3)

    # ── Greeting ───────────────────────────────────────────────────────────────
    if is_greeting(user_query):
        msg = (
            "Hello! 👋 Welcome to Creative Techno College, Angul. "
            "I can help you with courses, admissions, hostel, placement, "
            "fees, or contact info. What would you like to know?"
        )
        yield f'data: {json.dumps({"token": msg})}\n\n'
        yield f'data: {json.dumps({"done": True, "links": [], "suggestions": suggestions, "topic": "greeting"})}\n\n'
        return

    # ── Off-topic ──────────────────────────────────────────────────────────────
    if is_off_topic(user_query):
        msg = (
            "I can only answer questions about Creative Techno College — "
            "courses, admissions, hostel, placement, fees, and contact info. 😊"
        )
        yield f'data: {json.dumps({"token": msg})}\n\n'
        yield f'data: {json.dumps({"done": True, "links": [], "suggestions": suggestions, "topic": "off_topic"})}\n\n'
        return

    # ── Score against JSON keyword index ───────────────────────────────────────
    ranked = _score_query(user_query)
    topic  = detect_topic(user_query)

    if not ranked:
        ci    = load_json_safe("collegeinfo.json").get("college_info", {})
        phone = ci.get("contact", {}).get("phone", "+91 7894391500")
        email = ci.get("contact", {}).get("email", "angul.creative@gmail.com")
        site  = ci.get("website", {}).get("official", "https://creativecollege.in/")
        msg   = (
            "I don't have specific information about that. "
            "Please contact Creative Techno College directly."
        )
        links = [
            {"label": "📞 Call College",  "url": f"tel:{phone.replace(' ', '')}"},
            {"label": "🌐 Visit Website", "url": site},
            {"label": "📧 Email",         "url": f"mailto:{email}"},
        ]
        yield f'data: {json.dumps({"token": msg})}\n\n'
        yield f'data: {json.dumps({"done": True, "links": links, "suggestions": suggestions, "full": msg, "topic": "unknown"})}\n\n'
        return

    # ── Best match ─────────────────────────────────────────────────────────────
    label, answer, json_links = ranked[0]

    text_links = extract_links(answer)
    seen_urls  = {l["url"] for l in json_links}
    links      = list(json_links) + [l for l in text_links if l["url"] not in seen_urls]

    logging.info(f"[CHAT] query='{user_query}' | topic='{topic}' | label='{label}'")

    yield f'data: {json.dumps({"token": answer})}\n\n'
    yield f'data: {json.dumps({"done": True, "links": links, "suggestions": suggestions, "full": answer, "topic": topic})}\n\n'


# ══════════════════════════════════════════════════════════════════════════════
# ── ROUTES ─────────────────────────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/")
def home():
    if current_user.is_authenticated:
        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("student.dashboard"))
    return redirect(url_for("student.public_notices"))


@app.route("/chatbot")
@login_required
def chatbot():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
@limiter.limit("30 per minute")
@login_required
def chat():
    try:
        raw_msg  = request.json.get("message", "")
        user_msg = sanitize_input(raw_msg).strip()
        if not user_msg:
            return jsonify({"error": "Please type a message."}), 400
        if len(user_msg) > 500:
            return jsonify({"error": "Message too long."}), 400
        update_trends(user_msg)
        return Response(
            stream_with_context(ask_json_stream(user_msg)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )
    except Exception as e:
        logging.error(f"Error in /chat: {e}", exc_info=True)
        return jsonify({"error": "Sorry, something went wrong."}), 500


@app.route("/chat/public", methods=["POST"])
@limiter.limit("20 per minute")
def chat_public():
    try:
        raw_msg  = request.json.get("message", "")
        user_msg = sanitize_input(raw_msg).strip()
        if not user_msg:
            return jsonify({"error": "Please type a message."}), 400
        if len(user_msg) > 500:
            return jsonify({"error": "Message too long."}), 400

        # ── Visitor notice keyword intercept ───────────────────────────────
        NOTICE_KW = ["notice", "notices", "any notice", "latest notice",
                     "college notice", "show notice", "view notice",
                     "check notice", "notice dikhao", "notice hai",
                     "any announcement", "announcements", "any update"]
        l = user_msg.lower().strip()
        if l in NOTICE_KW or any(k in l for k in NOTICE_KW if len(k) > 4):
            from models import Notice
            from datetime import datetime as dt
            notices = Notice.query.filter(
                (Notice.expires_at == None) | (Notice.expires_at > dt.utcnow())
            ).order_by(Notice.created_at.desc()).limit(5).all()

            if not notices:
                reply = "📭 No notices at the moment."
            else:
                lines = ["📢 **Latest Notices**\n"]
                for n in notices:
                    lines.append(f"**{n.title}**")
                    lines.append(n.body)
                    lines.append(f"📅 {n.created_at.strftime('%d %b %Y')} | 🎯 {n.target}\n")
                reply = "\n".join(lines)

            import json as _json
            def _notice_stream():
                yield f"data: {_json.dumps({'token': reply})}\n\n"
                yield f"data: {_json.dumps({'done': True, 'full': reply, 'topic': 'notice', 'links': [], 'suggestions': []})}\n\n"

            return Response(
                stream_with_context(_notice_stream()),
                mimetype="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
            )
        # ── End intercept ──────────────────────────────────────────────────

        update_trends(user_msg)
        return Response(
            stream_with_context(ask_json_stream(user_msg)),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
        )
    except Exception as e:
        logging.error(f"Error in /chat/public: {e}", exc_info=True)
        return jsonify({"error": "Sorry, something went wrong."}), 500


@app.route("/trending", methods=["GET"])
@limiter.limit("60 per minute")
def get_trending():
    try:
        return jsonify({"trending": get_trending_recommendations("", limit=5)})
    except Exception as e:
        logging.error(f"Error in /trending: {e}")
        return jsonify({"trending": []}), 500


@app.route("/status", methods=["GET"])
def status():
    return jsonify({
        "status":           "ok",
        "mode":             "json_only",
        "nltk":             _NLTK_READY,
        "keywords_indexed": len(_KW_INDEX),
    })


@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_error(e):
    return render_template("500.html"), 500


# ── DB Init ───────────────────────────────────────────────────────────────────
def create_default_admin():
    if not User.query.filter_by(role="admin").first():
        admin = User(
            roll_number="ADMIN001",
            name="Administrator",
            email="admin@creativecollege.in",
            role="admin"
        )
        admin.set_password("CTC@Admin2024")
        db.session.add(admin)
        db.session.commit()
        # Password intentionally NOT logged for security
        logging.info("Default admin account created (roll: ADMIN001).")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        create_default_admin()
        logging.info("Database initialised.")
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(debug=debug_mode, host="127.0.0.1", port=5000,
            use_reloader=False, threaded=True)