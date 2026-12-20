"""ExamGap AI v4 - fast past-paper pattern analysis for students.

What changed for speed (v3 -> v4):
  * PDFs are read with PyMuPDF (5-10x faster than pypdf) and CACHED, so a click
    on any button no longer re-reads the whole book.
  * Books are summarised locally into a heading digest (bookmarks / chapter
    lines) instead of sending the first pages of raw text.
  * ONE Gemini call with low "thinking", a hard timeout, and a cache.
  * Every paper gets its own share of the prompt (v3 cut off the last papers).
Without an API key, keyword matching runs instantly.
"""
import html
import json
import os
import re
import time
from collections import Counter  # noqa: F401  (kept for future use)

import streamlit as st

try:
    import pymupdf
except ImportError:  # older installs expose it as fitz
    try:
        import fitz as pymupdf
    except ImportError:
        pymupdf = None
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

MAX_PAGES = 400
MAX_CHARS = 700_000
DEFAULT_MODEL = "gemini-3.6-flash"

st.set_page_config(page_title="ExamGap AI", page_icon="📚", layout="wide",
                   initial_sidebar_state="collapsed")

# --------------------------------------------------------------------------
# DESIGN SYSTEM
# --------------------------------------------------------------------------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');
:root{
  --ink:#0b1f33; --ink2:#334155; --muted:#475569; --line:#d5e0e6;
  --teal:#0f766e; --teal2:#14b8a6; --navy:#0b2540; --amber:#f59e0b; --amber-ink:#92400e;
  --surface:#ffffff; --bg:#f4f7fa; --red:#b91c1c; --green:#047857;
}
html, body, [class*="css"], .stApp { font-family:'Inter',system-ui,sans-serif; color:var(--ink); }
.stApp { background:
  radial-gradient(900px 380px at 100% -5%, rgba(20,184,166,.13), transparent 60%),
  radial-gradient(700px 320px at -5% 25%, rgba(245,158,11,.10), transparent 60%),
  var(--bg); }
.block-container { padding-top:1.1rem; max-width:1200px; }
header[data-testid="stHeader"] { background:transparent; }

/* ---- base readability for every Streamlit text element ---- */
.stMarkdown p, .stMarkdown li, [data-testid="stWidgetLabel"] p,
[data-testid="stCaptionContainer"] { color:var(--ink); }
.stMarkdown p, .stMarkdown li { font-size:16px; line-height:1.6; }
[data-testid="stWidgetLabel"] p { font-size:15.5px !important; font-weight:600 !important; }
div[role="radiogroup"] label p { font-size:15.5px !important; font-weight:500 !important; color:var(--ink) !important; }
h1,h2,h3,h4 { font-family:'Sora','Inter',sans-serif; color:var(--ink); letter-spacing:-.2px; }
.stTextArea textarea, .stTextInput input { font-size:15.5px !important; color:var(--ink) !important;
  background:#fff !important; border:1.5px solid #b8c7d1 !important; border-radius:12px !important; }
.stTextArea textarea::placeholder, .stTextInput input::placeholder { color:#64748b !important; opacity:1; }
.stTextArea textarea:focus, .stTextInput input:focus { border-color:var(--teal) !important; box-shadow:0 0 0 3px rgba(15,118,110,.18) !important; }
[data-testid="stFileUploaderDropzone"] { background:#fff; border:2px dashed #7fb3ad; border-radius:16px; padding:18px; }
[data-testid="stFileUploaderDropzone"] * { color:var(--ink) !important; }
[data-testid="stFileUploaderDropzone"] small { color:var(--muted) !important; font-size:13.5px !important; }
[data-testid="stFileUploaderDropzone"] button { background:var(--navy); color:#fff !important; border-radius:10px; border:none; font-weight:600; }
[data-testid="stFileUploaderDropzone"] button * { color:#fff !important; }
[data-testid="stAlert"] p { font-size:15.5px; }

/* ---- hero ---- */
.hero { background:linear-gradient(115deg,#071a2e 0%,#0b3a4a 55%,#0f766e 100%); border-radius:24px;
  padding:38px 44px; color:#fff; margin-bottom:18px; position:relative; overflow:hidden;
  box-shadow:0 18px 40px rgba(7,26,46,.28); }
.hero .glow { position:absolute; right:-80px; top:-90px; width:300px; height:300px; border-radius:50%;
  background:radial-gradient(circle,rgba(245,158,11,.45),transparent 68%); }
.hero svg.art { position:absolute; right:44px; top:46px; opacity:.95; }
.hero .badge { display:inline-block; background:var(--amber); color:#1c1304; font-weight:800; font-size:12.5px;
  padding:6px 14px; border-radius:999px; letter-spacing:.6px; margin-bottom:16px; }
.stApp .hero h1 { font-family:'Sora',sans-serif; font-size:52px; font-weight:800; margin:0; padding:0; color:#ffffff !important; line-height:1.05; }
.stApp .hero h1 span { color:#5eead4 !important; }
.hero .tag { color:#fcd34d; font-size:21px; font-weight:600; margin-top:10px; }
.hero .sub { color:#e8f3f4; font-size:17px; margin-top:14px; max-width:620px; line-height:1.65; }
.chips { margin-top:20px; max-width:660px; }
.chips span { display:inline-block; background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.28);
  color:#fff; font-size:14px; font-weight:600; padding:7px 14px; border-radius:999px; margin:0 8px 8px 0; }

/* ---- step cards ---- */
.card { background:var(--surface); border:1px solid var(--line); border-radius:18px; padding:20px 22px;
  box-shadow:0 6px 20px rgba(11,37,64,.07); margin-bottom:14px; }
.card h3 { padding:0 !important; margin:0 0 8px 0; color:var(--ink); font-size:21px; font-weight:700; display:flex; align-items:center; }
.card p { color:var(--ink2); font-size:15.5px; margin:0; line-height:1.6; }
.step { display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px; flex:none;
  border-radius:11px; background:var(--teal); color:#ffffff !important; font-weight:800; margin-right:12px; font-size:16px; }
.step.amber { background:var(--amber); color:#1c1304 !important; } .step.navy { background:var(--navy); }

/* ---- section titles ---- */
.sec { display:flex; align-items:center; gap:12px; margin:30px 0 14px 0; }
.sec .bar { width:6px; height:30px; border-radius:6px; background:linear-gradient(180deg,var(--teal2),var(--teal)); }
.sec h2 { margin:0; font-size:27px; font-weight:800; color:var(--ink); }
.sec small { color:var(--muted); font-size:15px; margin-left:4px; }

/* ---- KPI tiles ---- */
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; margin-bottom:16px; }
.kpi { background:#fff; border:1px solid var(--line); border-radius:16px; padding:16px 18px; border-top:5px solid var(--teal);
  box-shadow:0 5px 16px rgba(11,37,64,.06); }
.kpi.a { border-top-color:var(--amber); } .kpi.r { border-top-color:#dc2626; } .kpi.n { border-top-color:var(--navy); }
.kpi .n { font-family:'Sora',sans-serif; font-size:36px; font-weight:800; color:var(--ink); line-height:1.1; }
.kpi .l { color:var(--muted); font-size:14.5px; font-weight:600; margin-top:4px; }

/* ---- frequency chart ---- */
.legend { display:flex; flex-wrap:wrap; gap:16px; margin:0 0 10px 0; }
.legend span { font-size:14px; font-weight:600; color:var(--ink2); display:inline-flex; align-items:center; gap:7px; }
.legend i { width:14px; height:14px; border-radius:4px; display:inline-block; }
.bar-row { display:grid; grid-template-columns:minmax(150px,250px) 1fr 130px; align-items:center; gap:16px; padding:9px 0;
  border-bottom:1px solid #eaf0f3; }
.bar-row:last-child { border-bottom:none; }
.bar-label { font-size:16px; color:var(--ink); font-weight:600; line-height:1.3; }
.bar-track { background:#e7eef2; border-radius:999px; height:22px; overflow:hidden; }
.bar-fill { height:100%; border-radius:999px; }
.t-high { background:linear-gradient(90deg,#0f766e,#14b8a6); } .t-mid { background:linear-gradient(90deg,#d97706,#f59e0b); }
.t-low { background:linear-gradient(90deg,#64748b,#94a3b8); } .t-skip { background:#dc2626; }
.bar-val { font-size:14.5px; font-weight:700; color:var(--ink); text-align:right; }
.bar-val em { display:block; font-style:normal; font-size:12.5px; font-weight:700; letter-spacing:.5px; }
.e-high{color:#0f766e}.e-mid{color:#b45309}.e-low{color:#475569}.e-skip{color:#b91c1c}

/* ---- pills ---- */
.pill { display:inline-block; padding:7px 15px; border-radius:999px; font-size:15px; font-weight:700; margin:4px 6px 4px 0; }
.pill.good { background:#d1fae5; color:#065f46; border:1px solid #6ee7b7; }
.pill.bad { background:#fee2e2; color:#991b1b; border:1px solid #fca5a5; }
.none { color:var(--muted); font-size:15px; }

/* ---- study plan ---- */
.plan { display:grid; grid-template-columns:repeat(auto-fill,minmax(215px,1fr)); gap:14px; }
.plan-day { background:#fff; border:1px solid var(--line); border-top:6px solid var(--teal); border-radius:16px;
  padding:16px 18px 14px 18px; box-shadow:0 6px 18px rgba(11,37,64,.07); }
.plan-day:nth-child(3n+2){ border-top-color:var(--amber); } .plan-day:nth-child(3n){ border-top-color:var(--navy); }
.plan-day .d { color:var(--ink); font-family:'Sora',sans-serif; font-weight:800; font-size:18px; }
.plan-day .d small { display:block; color:var(--muted); font-family:'Inter',sans-serif; font-weight:600; font-size:12.5px; letter-spacing:.8px; }
.plan-day ul { margin:10px 0 0 0; padding:0 0 0 18px; }
.plan-day li { font-size:15.5px; line-height:1.5; color:var(--ink); font-weight:500; margin-bottom:4px; }

/* ---- quiz ---- */
.q { background:#fff; border:1px solid var(--line); border-left:6px solid var(--teal); border-radius:14px; padding:14px 18px; margin:18px 0 8px 0; }
.q .tp { display:inline-block; background:#ccfbf1; color:#115e59; font-size:12.5px; font-weight:800; letter-spacing:.5px;
  padding:3px 10px; border-radius:999px; margin-bottom:6px; }
.q .tx { font-size:17.5px; font-weight:600; color:var(--ink); line-height:1.5; }

/* ---- buttons ---- */
div.stButton > button { border-radius:12px; font-weight:700; font-size:16px; padding:.7rem 1.5rem; border:1.5px solid #b8c7d1;
  color:var(--ink); background:#fff; }
div.stButton > button p { font-size:16px !important; font-weight:700 !important; }
div.stButton > button:hover { border-color:var(--teal); color:var(--teal); }
div.stButton > button[kind="primary"] { background:linear-gradient(90deg,#0f766e,#0d9488); color:#fff; border:none;
  box-shadow:0 8px 18px rgba(15,118,110,.35); }
div.stButton > button[kind="primary"] p { color:#fff !important; }
div.stButton > button[kind="primary"]:hover { filter:brightness(1.07); color:#fff; }

/* ---- no sidebar: everything lives on the main page ---- */
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display:none !important; }
.note { background:#fff7e6; border:1px solid #fcd9a0; color:#5b3a05; border-radius:12px; padding:12px 14px; font-size:14.5px; line-height:1.55; }
.footer { text-align:center; color:var(--muted); font-size:14px; padding:26px 0 8px 0; line-height:1.7; }
@media (max-width:760px){ .hero{padding:26px 22px} .hero h1{font-size:36px} .hero svg.art{display:none}
  .bar-row{grid-template-columns:1fr; gap:6px} .bar-val{text-align:left} }
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------------------------------
# SAMPLE DATA (clearly labelled as sample in the UI)
# --------------------------------------------------------------------------
SAMPLE_TOPICS = ["Linear Regression", "Logistic Regression", "Decision Trees",
                 "Neural Networks", "Overfitting", "Cross Validation",
                 "Clustering", "PCA", "Support Vector Machines", "Gradient Descent"]
SAMPLE_PAPERS = {
    "Sample Past Paper 2023": [
        "Explain linear regression and derive the normal equation.",
        "How does a neural network learn using backpropagation?",
        "What is overfitting? Give two methods to reduce it.",
        "Compare decision trees with random forests."],
    "Sample Past Paper 2024": [
        "A dataset has a linear trend. Fit linear regression and interpret the slope.",
        "Design a neural network for image classification. Justify hidden layers.",
        "Training accuracy is 99% but test accuracy is 70%. Diagnose overfitting.",
        "Explain k-means clustering with an example."],
    "Sample Past Paper 2025": [
        "When is linear regression a poor choice? Explain with residuals.",
        "Why do deep neural networks need activation functions?",
        "How do regularization and early stopping control overfitting?",
        "Build a decision tree for the given table and compute information gain."],
}
SAMPLE_MCQS = [
    {"q": "In linear regression, what does the slope represent?",
     "options": ["Change in output per unit change in input", "The intercept", "The error term", "Number of features"],
     "answer": 0, "topic": "Linear Regression"},
    {"q": "Which method directly reduces overfitting?",
     "options": ["More training epochs", "Regularization", "Bigger model", "Removing validation data"],
     "answer": 1, "topic": "Overfitting"},
    {"q": "Backpropagation in a neural network is used to:",
     "options": ["Clean the dataset", "Compute gradients for weight updates", "Select features", "Normalize inputs"],
     "answer": 1, "topic": "Neural Networks"},
    {"q": "99% training and 70% test accuracy most likely means:",
     "options": ["Underfitting", "Overfitting", "Data leakage only", "Class imbalance only"],
     "answer": 1, "topic": "Overfitting"},
    {"q": "Information gain in decision trees is based on:",
     "options": ["Entropy reduction", "Gradient descent", "Distance between points", "Matrix rank"],
     "answer": 0, "topic": "Decision Trees"},
]
SAMPLE_SHORT = [
    {"q": "Explain overfitting in your own words and give two ways to reduce it.",
     "model_answer": "Overfitting is when a model memorises training data and performs poorly on new data. "
                     "Reduce it with regularization, more data, cross validation, or early stopping.",
     "topic": "Overfitting"},
    {"q": "What does the slope mean in linear regression? Give a small example.",
     "model_answer": "The slope is the change in the output for a one-unit change in the input. "
                     "Example: slope 2 for study hours means each extra hour predicts 2 more marks.",
     "topic": "Linear Regression"},
    {"q": "Why do neural networks need activation functions?",
     "model_answer": "Activation functions add non-linearity, so the network can learn complex patterns "
                     "instead of only straight-line relationships.",
     "topic": "Neural Networks"},
]

# --------------------------------------------------------------------------
# FILE READING (fast + cached)
# --------------------------------------------------------------------------

@st.cache_data(show_spinner=False, max_entries=48)
def read_file(name: str, data: bytes):
    """Return (text, bookmark_titles, page_count). Cached by file content, so
    Streamlit reruns (every button click) never re-parse the PDF."""
    if not name.lower().endswith(".pdf"):
        return data.decode("utf-8", errors="ignore")[:MAX_CHARS], [], 0
    text, toc, pages = "", [], 0
    if pymupdf is not None:
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
            pages = doc.page_count
            try:
                toc = [t[1].strip() for t in doc.get_toc() if t[0] <= 2 and t[1].strip()]
            except Exception:
                toc = []
            parts, total = [], 0
            for i, page in enumerate(doc):
                if i >= MAX_PAGES or total > MAX_CHARS:
                    break
                s = page.get_text("text")
                parts.append(s)
                total += len(s)
            doc.close()
            text = "\n".join(parts)
        except Exception:
            text = ""
    if not text.strip() and PdfReader is not None:  # fallback
        try:
            reader = PdfReader(__import__("io").BytesIO(data))
            pages = len(reader.pages)
            out = []
            for pg in reader.pages[:120]:
                try:
                    out.append(pg.extract_text() or "")
                except Exception:
                    pass
            text = "\n".join(out)
        except Exception:
            text = ""
    return text, toc, pages


def split_questions(text: str):
    """Numbered questions first (Q1. / 1) / Question 2:), sentences as fallback."""
    t = re.sub(r"[ \t]+", " ", text)
    parts = re.split(r"(?im)^\s*(?:q(?:uestion)?\s*\d+|\d{1,2})\s*[\).:\-]\s+", t)
    if len(parts) >= 3:
        parts = parts[1:]  # text before Q1 is the exam title / instructions, not a question
    parts = [re.sub(r"\s+", " ", p).strip()[:400] for p in parts]
    parts = [p for p in parts if len(p) > 25]
    if len(parts) >= 2:
        return parts[:30]
    flat = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?:Q(?:uestion)?\s*\d+[\).:\-]|(?<=[\.\?])\s+(?=[A-Z]))", flat)
    return [p.strip()[:400] for p in parts if len(p.strip()) > 25][:30]


SKIP_HEADS = {"contents", "table of contents", "preface", "index", "references", "bibliography",
              "acknowledgements", "acknowledgments", "foreword", "appendix", "glossary", "about the author",
              "title page", "copyright", "cover", "introduction"}
NOISE = ("syllabus", "demo data", "assessment", "topics covered", "course outline", "page ",
         "copyright", "all rights", "isbn", "exam 20", "attempt all", "marks")
CHAPTER_RE = re.compile(r"^(?:chapter|unit|module|topic|section)\s*\d+\s*[:.\-–]?\s*(.{3,70})$", re.I)


def heuristic_topics(text: str, limit=20):
    topics, seen = [], set()
    for line in text.splitlines():
        line = line.strip(" -•\t0123456789.)")
        if 3 <= len(line) <= 60 and line[:1].isupper() and line.lower() not in seen:
            if not line.endswith((".", "?", ",")) and len(line.split()) <= 7:
                seen.add(line.lower())
                topics.append(line.title() if line.isupper() else line)
        if len(topics) >= limit:
            break
    return topics


def heading_candidates(text: str, toc, limit=40):
    """Headings from PDF bookmarks, then 'Chapter N: Title' lines, then short title-like lines."""
    out, seen = [], set()

    def add(t):
        t = re.sub(r"\s+", " ", t).strip(" -•\t.:")
        t = re.sub(r"^\d+(\.\d+)*[\).]?\s+", "", t)
        k = t.lower()
        if (3 <= len(t) <= 70 and k not in seen and k not in SKIP_HEADS
                and not any(n in k for n in NOISE) and t.count("(") == t.count(")")
                and not re.fullmatch(r"[\d\W]+", t)):
            seen.add(k)
            out.append(t)

    for t in toc:
        add(t)
    if len(out) < 8:
        for line in text.splitlines():
            m = CHAPTER_RE.match(line.strip())
            if m:
                add(m.group(1))
    if len(out) < 8:
        for t in heuristic_topics(text, 40):
            add(t)
    return out[:limit]


def source_digest(text: str, toc, kind: str, limit=5000):
    """Short, useful summary of the book/syllabus (headings first) for the AI prompt."""
    if kind == "syllabus" or len(text) <= limit:
        return text[:limit]
    heads = "Headings: " + "; ".join(heading_candidates(text, toc, 60))
    heads = heads[:3200]
    return (heads + "\n\nOpening text:\n" + text[: limit - len(heads) - 20])[:limit]


# --------------------------------------------------------------------------
# ANALYSIS
# --------------------------------------------------------------------------

def keyword_match(topics, papers):
    counts = {t: 0 for t in topics}
    for questions in papers.values():
        found = set()
        for q in questions:
            q_low, best, best_score = q.lower(), None, 0
            for topic in topics:
                words = [w for w in re.findall(r"[a-z]+", topic.lower()) if len(w) > 2]
                score = sum(1 for w in words if w in q_low) + (3 if topic.lower() in q_low else 0)
                if score > best_score:
                    best, best_score = topic, score
            if best and best_score > 0:
                found.add(best)
        for t in found:
            counts[t] += 1
    return counts


def make_plan(ranked, days):
    active = [t for t, c in ranked if c > 0] or [t for t, _ in ranked]
    plan = [[] for _ in range(days)]
    for i, topic in enumerate(active):
        day = min(i * days // max(len(active), 1), days - 1) if days > 1 else 0
        plan[day].append(topic)
    if days >= 2:
        plan[-1].append("Revision + quiz practice")
    return plan


def get_setting(name, default=""):
    try:
        val = st.secrets.get(name, "")
    except Exception:
        val = ""
    return val or os.environ.get(name, default)


@st.cache_resource(show_spinner=False)
def gemini_client(api_key):
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def gemini_json(client, prompt, max_tokens=2048, timeout_s=45):
    """One JSON call. Low 'thinking' + timeout keep it fast. If a model rejects the
    thinking setting, retry once with a compatible setting before giving up."""
    from google.genai import types
    model = get_setting("GEMINI_MODEL", DEFAULT_MODEL)
    attempts = [(model, "level"), (model, None), ("gemini-2.5-flash", "budget")]
    last_err = None
    for mdl, think in attempts:
        cfg = dict(temperature=0, max_output_tokens=max_tokens,
                   response_mime_type="application/json",
                   http_options=types.HttpOptions(timeout=timeout_s * 1000))
        try:
            if think == "level":
                cfg["thinking_config"] = types.ThinkingConfig(thinking_level="LOW")
            elif think == "budget":
                cfg["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
            resp = client.models.generate_content(model=mdl, contents=prompt, config=cfg)
            raw = (resp.text or "").strip()
            raw = re.sub(r"^```(?:json)?|```$", "", raw).strip()
            return json.loads(raw)
        except Exception as e:  # retry only for config/model problems, not timeouts
            last_err = e
            msg = str(e).lower()
            if not any(k in msg for k in ("thinking", "400", "404", "not found", "invalid", "unsupported")):
                break
    raise last_err


@st.cache_data(show_spinner=False, max_entries=16)
def ai_analyse(_client, digest, kind, pasted_topics, papers):
    n = max(len(papers), 1)
    per_paper = 9000 // n  # every paper gets an equal share (v3 silently dropped later papers)
    blocks = []
    for name, qs in papers.items():
        lines, used = [], 0
        for q in qs[:30]:
            q = q[:220]
            if used + len(q) > per_paper:
                break
            lines.append(f"- {q}")
            used += len(q)
        blocks.append(f"PAPER: {name}\n" + "\n".join(lines))
    papers_text = "\n\n".join(blocks)
    if pasted_topics:
        topic_part = f"Use exactly these topics: {json.dumps(pasted_topics)}"
    else:
        topic_part = (f"First pick up to 15 main study topics (short names) from this {kind}:\n{digest}")
    prompt = f"""{topic_part}

Past papers:
{papers_text}

For each topic, count in how many DIFFERENT papers it appears (a topic asked twice in one paper counts once for that paper).
Return ONLY JSON in this exact shape:
{{"topics": ["Topic A", "Topic B"], "counts": {{"Topic A": 2, "Topic B": 0}}}}
Include every topic in counts, even with 0."""
    data = gemini_json(_client, prompt)
    topics = [str(t).strip() for t in data.get("topics", []) if str(t).strip()][:20]
    raw = data.get("counts", {})
    counts = {}
    for t in topics:
        try:
            counts[t] = max(0, min(int(raw.get(t, 0)), n))
        except (TypeError, ValueError):
            counts[t] = 0
    return topics, counts


@st.cache_data(show_spinner=False, max_entries=16)
def ai_quiz(_client, top_topics, digest, quiz_type, n, nonce):
    if quiz_type == "MCQs only":
        shape = '[{"type":"mcq","q":"...","options":["a","b","c","d"],"answer":0,"topic":"..."}]'
        ask = f"{n} multiple-choice questions"
    elif quiz_type == "Short question answers only":
        shape = '[{"type":"short","q":"...","model_answer":"2-3 line correct answer","topic":"..."}]'
        ask = f"{n} short-answer questions"
    else:
        shape = ('[{"type":"mcq","q":"...","options":["a","b","c","d"],"answer":0,"topic":"..."},'
                 '{"type":"short","q":"...","model_answer":"2-3 line correct answer","topic":"..."}]')
        ask = f"{n} questions total, half MCQs and half short-answer"
    prompt = (f"Create {ask} from these top exam topics: {', '.join(top_topics)}. "
              f"Ground them in this material:\n{digest[:4000]}\n"
              f"Return ONLY JSON list in this shape: {shape}")
    data = gemini_json(_client, prompt, max_tokens=3000)
    clean = []
    for q in data if isinstance(data, list) else []:
        if (q.get("type") == "mcq" and q.get("q") and len(q.get("options", [])) == 4
                and isinstance(q.get("answer"), int) and 0 <= q["answer"] <= 3):
            clean.append(q)
        elif q.get("type") == "short" and q.get("q") and q.get("model_answer"):
            clean.append(q)
    return clean[:n]


def esc(s):
    return html.escape(str(s), quote=True)


def tier(count, total):
    if count == 0:
        return "skip", "NEVER ASKED"
    ratio = count / max(total, 1)
    if ratio >= 0.99:
        return "high", "TOP PRIORITY"
    if ratio >= 0.5:
        return "mid", "IMPORTANT"
    return "low", "OCCASIONAL"


def section(title, sub=""):
    st.markdown(f'<div class="sec"><div class="bar"></div><h2>{esc(title)}</h2>'
                f'{"<small>" + esc(sub) + "</small>" if sub else ""}</div>', unsafe_allow_html=True)


# --------------------------------------------------------------------------
# HERO
# --------------------------------------------------------------------------
st.markdown("""
<div class="hero">
  <div class="glow"></div>
  <svg class="art" width="230" height="130" viewBox="0 0 230 130" aria-hidden="true">
    <rect x="8"  y="70" width="30" height="50" rx="8" fill="#5eead4"/>
    <rect x="52" y="40" width="30" height="80" rx="8" fill="#2dd4bf"/>
    <rect x="96" y="14" width="30" height="106" rx="8" fill="#fcd34d"/>
    <rect x="140" y="52" width="30" height="68" rx="8" fill="#2dd4bf"/>
    <rect x="184" y="88" width="30" height="32" rx="8" fill="#5eead4"/>
  </svg>
  <span class="badge">COHORT 12 HACKATHON · EDUCATION</span>
  <h1>Exam<span>Gap</span> AI</h1>
  <div class="tag">Study what matters first.</div>
  <div class="sub">Upload your syllabus or book with past papers. ExamGap finds the topics that
  come again and again, builds a day-by-day plan, and quizzes you on what matters most.</div>
  <div class="chips"><span>⚡ Fast single-pass analysis</span><span>📊 Topic frequency chart</span>
  <span>🗓️ Smart study plan</span><span>📝 Quiz on top topics</span></div>
</div>
""", unsafe_allow_html=True)

# --------------------------------------------------------------------------
# API KEY (secrets / environment only - never shown to students)
# --------------------------------------------------------------------------
api_key = get_setting("GEMINI_API_KEY")
client = gemini_client(api_key) if api_key else None

# --------------------------------------------------------------------------
# INPUTS
# --------------------------------------------------------------------------
left, right = st.columns(2, gap="large")
with left:
    st.markdown('<div class="card"><h3><span class="step">1</span>Syllabus or Book</h3>'
                '<p>Choose what you have. Not every student has a syllabus, so all options work.</p></div>',
                unsafe_allow_html=True)
    source_kind = st.radio("Choose one option",
                           ["Syllabus PDF", "Book / Chapters PDF", "Paste topics"],
                           horizontal=True, label_visibility="collapsed")
    source_text, source_toc, pasted_topics = "", [], []
    if source_kind == "Paste topics":
        txt = st.text_area("One topic per line", height=170,
                           placeholder="Linear Regression\nNeural Networks\nOverfitting")
        pasted_topics = [t.strip() for t in txt.splitlines() if t.strip()]
    else:
        up = st.file_uploader(f"Upload {source_kind}", type=["pdf", "txt"], key="source")
        if up:
            t0 = time.time()
            source_text, source_toc, n_pages = read_file(up.name, up.getvalue())
            if len(source_text.strip()) < 200 and up.name.lower().endswith(".pdf"):
                st.warning("This PDF has almost no readable text (it may be a scan). "
                           "Use 'Paste topics' for best results.")
            else:
                pg = f" · {n_pages} pages" if n_pages else ""
                st.success(f"✅ Read {up.name}{pg} · {len(source_text):,} characters "
                           f"({time.time() - t0:.1f}s)")
with right:
    st.markdown('<div class="card"><h3><span class="step amber">2</span>Past Papers</h3>'
                '<p>Upload 2-5 past papers. More papers means a clearer pattern.</p></div>',
                unsafe_allow_html=True)
    paper_files = st.file_uploader("Upload past papers (PDF or TXT)", type=["pdf", "txt"],
                                   accept_multiple_files=True, key="papers",
                                   label_visibility="collapsed")
    if st.button("▶ Load sample ML data (demo)"):
        st.session_state["sample"] = True
    if st.session_state.get("sample") and not paper_files:
        st.info("Sample data ready (labelled sample, not real university papers). Press Analyse.")

st.markdown('<div class="card"><h3><span class="step navy">3</span>Analyse</h3>'
            '<p>One fast analysis gives you the topic chart and study plan. '
            'The quiz is generated only when you ask for it.</p></div>', unsafe_allow_html=True)

c_days, c_btn = st.columns([3, 2], gap="large", vertical_alignment="bottom")
with c_days:
    days = st.slider("Days left before exam", 1, 14, 3)
with c_btn:
    analyse_clicked = st.button("🔍 Analyse now", type="primary", use_container_width=True)

if analyse_clicked:
    start = time.time()
    sample_mode = bool(st.session_state.get("sample")) and not paper_files \
        and not source_text and not pasted_topics
    t_read = t_ai = 0.0
    if sample_mode:
        topics, papers = SAMPLE_TOPICS, SAMPLE_PAPERS
        source_text = "Sample Machine Learning syllabus: " + ", ".join(SAMPLE_TOPICS)
        counts = keyword_match(topics, papers)
    else:
        if not paper_files:
            st.error("Please upload at least one past paper, or load the sample data.")
            st.stop()
        if not source_text.strip() and not pasted_topics:
            st.error("Please upload a syllabus/book or paste your topics.")
            st.stop()
        with st.status("Analysing your files...", expanded=True) as status:
            t0 = time.time()
            st.write("📄 Reading past papers...")
            papers = {}
            for f in paper_files:
                text, _, _ = read_file(f.name, f.getvalue())
                papers[f.name] = split_questions(text)
            empty = [n for n, q in papers.items() if not q]
            if empty:
                st.warning("No readable questions found in: " + ", ".join(empty))
            t_read = time.time() - t0
            kind = "syllabus" if source_kind == "Syllabus PDF" else "book"
            topics, counts = [], {}
            if client:
                st.write("🤖 Matching topics with AI (one pass)...")
                t1 = time.time()
                try:
                    digest = source_digest(source_text, source_toc, kind)
                    topics, counts = ai_analyse(client, digest, kind, tuple(pasted_topics),
                                                {k: tuple(v) for k, v in papers.items()})
                except Exception as e:
                    st.warning(f"AI analysis failed ({str(e)[:140]}). Using instant keyword matching.")
                t_ai = time.time() - t1
            if not topics:
                st.write("⚡ Matching topics with keywords...")
                topics = pasted_topics or heading_candidates(source_text, source_toc, 20)
                if not topics:
                    status.update(label="Could not find topics", state="error")
                    st.error("Could not find topics. Try the 'Paste topics' option.")
                    st.stop()
                counts = keyword_match(topics, papers)
            status.update(label=f"Done in {time.time() - start:.1f}s", state="complete", expanded=False)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    for k in list(st.session_state.keys()):
        if k.startswith(("quiz", "ans_", "written_", "show_")):
            del st.session_state[k]
    st.session_state["result"] = {
        "ranked": ranked, "total_papers": len(papers),
        "digest": source_digest(source_text, source_toc, "book" if source_kind.startswith("Book") else "syllabus"),
        "sample_mode": sample_mode, "days": days,
        "seconds": round(time.time() - start, 1), "t_read": round(t_read, 1), "t_ai": round(t_ai, 1)}

# --------------------------------------------------------------------------
# RESULTS
# --------------------------------------------------------------------------
result = st.session_state.get("result")
if result:
    ranked, total = result["ranked"], result["total_papers"]
    st.success(f"✅ Analysis complete in {result['seconds']} seconds"
               + (" (sample data)" if result["sample_mode"] else "")
               + (f" · reading {result['t_read']}s · AI {result['t_ai']}s" if not result["sample_mode"] else ""))

    repeat = [t for t, c in ranked if total > 1 and c == total]
    never = [t for t, c in ranked if c == 0]
    st.markdown(
        '<div class="kpis">'
        f'<div class="kpi n"><div class="n">{total}</div><div class="l">Past papers analysed</div></div>'
        f'<div class="kpi"><div class="n">{len(ranked)}</div><div class="l">Topics found</div></div>'
        f'<div class="kpi a"><div class="n">{len(repeat)}</div><div class="l">Came in every paper</div></div>'
        f'<div class="kpi r"><div class="n">{len(never)}</div><div class="l">Never asked</div></div>'
        '</div>', unsafe_allow_html=True)

    section("Topic Frequency Chart", "how often each topic appeared")
    bars = ('<div class="legend"><span><i class="t-high"></i>Every paper</span>'
            '<span><i class="t-mid"></i>Most papers</span><span><i class="t-low"></i>Few papers</span>'
            '<span><i class="t-skip"></i>Never asked</span></div>')
    for topic, count in ranked:
        pct = int(count / total * 100) if total else 0
        key, label = tier(count, total)
        bars += (f'<div class="bar-row"><div class="bar-label">{esc(topic)}</div>'
                 f'<div class="bar-track"><div class="bar-fill t-{key}" style="width:{max(pct, 3)}%"></div></div>'
                 f'<div class="bar-val">{count} / {total} papers<em class="e-{key}">{label}</em></div></div>')
    st.markdown(f'<div class="card">{bars}</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        pills = "".join(f'<span class="pill good">{esc(t)}</span>' for t in repeat) \
            or '<span class="none">None in every paper.</span>'
        st.markdown(f'<div class="card"><h3>⭐ Came in every paper</h3><p>Study these first.</p>'
                    f'<div style="margin-top:10px">{pills}</div></div>', unsafe_allow_html=True)
    with c2:
        pills = "".join(f'<span class="pill bad">{esc(t)}</span>' for t in never) \
            or '<span class="none">None.</span>'
        st.markdown(f'<div class="card"><h3>⬇ Never came</h3><p>Lowest priority for now.</p>'
                    f'<div style="margin-top:10px">{pills}</div></div>', unsafe_allow_html=True)

    section(f"Your {result['days']}-Day Study Plan", "highest-priority topics first")
    plan = make_plan(ranked, result["days"])
    cards = ""
    for i, day_topics in enumerate(plan):
        items = "".join(f"<li>{esc(t)}</li>" for t in day_topics) or "<li>Rest and recap</li>"
        cards += f'<div class="plan-day"><div class="d"><small>STUDY</small>Day {i + 1}</div><ul>{items}</ul></div>'
    st.markdown(f'<div class="plan">{cards}</div>', unsafe_allow_html=True)

    section("Practice Quiz", "built from your top topics")
    st.markdown('<div class="card"><h3>Choose your quiz type</h3>'
                '<p>The quiz is generated from your top topics, only when you click Generate.</p></div>',
                unsafe_allow_html=True)
    quiz_type = st.radio("Quiz type", ["Short question answers only", "MCQs only", "Both"],
                         horizontal=True, label_visibility="collapsed")
    q_count = st.slider("Number of questions", 3, 10, 5)
    top_topics = [t for t, c in ranked if c > 0][:4] or [t for t, _ in ranked[:4]]

    quiz_box = st.empty()

    def generate_quiz():
        quiz = None
        if client and not result["sample_mode"]:
            with st.spinner("Writing your quiz from top topics..."):
                try:
                    quiz = ai_quiz(client, tuple(top_topics), result["digest"], quiz_type, q_count,
                                   st.session_state.get("quiz_id", 0))
                except Exception as e:
                    st.warning(f"AI quiz failed ({str(e)[:140]}). Showing sample quiz.")
        if not quiz:
            if quiz_type == "MCQs only":
                quiz = [dict(q, type="mcq") for q in SAMPLE_MCQS]
            elif quiz_type == "Short question answers only":
                quiz = [dict(q, type="short") for q in SAMPLE_SHORT]
            else:
                quiz = ([dict(q, type="mcq") for q in SAMPLE_MCQS[:3]]
                        + [dict(q, type="short") for q in SAMPLE_SHORT[:2]])
            quiz = quiz[:q_count]
        for k in list(st.session_state.keys()):
            if k.startswith(("ans_", "written_", "show_")):
                del st.session_state[k]
        st.session_state["quiz"] = quiz
        st.session_state["quiz_id"] = st.session_state.get("quiz_id", 0) + 1

    has_quiz = bool(st.session_state.get("quiz"))
    btn_label = "🔄 Generate new quiz (removes previous)" if has_quiz else "✨ Generate quiz"
    if st.button(btn_label, type="primary"):
        generate_quiz()
        has_quiz = True

    if has_quiz:
        quiz = st.session_state["quiz"]
        qid = st.session_state.get("quiz_id", 1)
        with quiz_box.container():
            st.markdown(f"### Your quiz · {len(quiz)} questions")
            mcq_answers = {}
            for i, q in enumerate(quiz):
                st.markdown(f'<div class="q"><span class="tp">{esc(q.get("topic", "")).upper()}</span>'
                            f'<div class="tx">Q{i + 1}. {esc(q["q"])}</div></div>', unsafe_allow_html=True)
                if q.get("type") == "mcq":
                    mcq_answers[i] = st.radio("Choose one", q["options"], key=f"ans_{qid}_{i}",
                                              index=None, label_visibility="collapsed")
                else:
                    st.text_area("✍️ Write your answer here", key=f"written_{qid}_{i}",
                                 height=130, placeholder="Write your answer in your own words...")
                    if st.button("Show model answer", key=f"showbtn_{qid}_{i}"):
                        st.session_state[f"show_{qid}_{i}"] = True
                    if st.session_state.get(f"show_{qid}_{i}"):
                        st.info(f"**Model answer:** {q.get('model_answer', '')}")
            mcqs = [(i, q) for i, q in enumerate(quiz) if q.get("type") == "mcq"]
            if mcqs and st.button("✅ Check MCQ answers"):
                score = sum(1 for i, q in mcqs if mcq_answers.get(i) == q["options"][q["answer"]])
                st.success(f"MCQ score: {score} / {len(mcqs)}")
                for i, q in mcqs:
                    correct = q["options"][q["answer"]]
                    mark = "✅" if mcq_answers.get(i) == correct else "❌"
                    st.markdown(f"{mark} Q{i + 1} correct answer: **{correct}**")

st.markdown('<div class="note" style="max-width:760px;margin:30px auto 0 auto;text-align:center">'
            '<b>Honest note:</b> ExamGap shows the <i>pattern</i> of past papers. '
            'It does not predict the paper and makes no guarantee.</div>', unsafe_allow_html=True)
st.markdown('<div class="footer"><b>ExamGap AI</b> · Cohort 12 Hackathon · Team Leader: Muhammad Haseeb Ashraf<br>'
            'Hassnain Hussain · Muhammad Aryan · Muzammil Ikram · Faisal Naeem</div>',
            unsafe_allow_html=True)
