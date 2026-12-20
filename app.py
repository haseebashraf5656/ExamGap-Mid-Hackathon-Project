"""ExamGap AI v3 - fast past-paper pattern analysis for students.

Speed design: analysis is ONE Gemini call total (topics + matching together),
with truncated inputs. Quiz is generated only when the student asks for it.
Without a key, keyword matching runs instantly.
"""
import io
import json
import os
import re
import time
from collections import Counter

import streamlit as st

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

st.set_page_config(page_title="ExamGap AI", page_icon="📚", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background: linear-gradient(180deg,#f4f8f8 0%,#eef4f4 100%); }
.block-container { padding-top: 1.2rem; max-width: 1180px; }
.hero { background: linear-gradient(120deg,#0a2a43 0%,#0d4f4a 60%,#0d9488 100%);
  border-radius: 20px; padding: 34px 40px; color: #fff; margin-bottom: 22px;
  box-shadow: 0 14px 34px rgba(10,42,67,.22); position: relative; overflow: hidden; }
.hero:after { content:""; position:absolute; right:-70px; top:-70px; width:240px; height:240px;
  border-radius:50%; background:rgba(245,158,11,.22); }
.hero h1 { font-size: 44px; font-weight: 800; margin: 0; letter-spacing:-.5px; }
.hero .tag { color:#bae6dc; font-size:19px; font-style:italic; margin-top:4px; }
.hero .sub { color:#e6f2f1; font-size:15.5px; margin-top:14px; max-width:720px; line-height:1.55; }
.hero .badge { display:inline-block; background:rgba(245,158,11,.95); color:#0a2a43;
  font-weight:700; font-size:12.5px; padding:4px 12px; border-radius:999px; margin-bottom:14px; }
.card { background:#fff; border:1px solid #dce8e7; border-radius:16px; padding:22px 24px;
  box-shadow:0 4px 16px rgba(10,42,67,.06); margin-bottom:18px; }
.card h3 { margin:0 0 6px 0; color:#0a2a43; font-size:20px; font-weight:700; }
.card p { color:#475569; font-size:14.5px; margin:0; line-height:1.55; }
.step { display:inline-flex; align-items:center; justify-content:center; width:30px; height:30px;
  border-radius:50%; background:#0d9488; color:#fff; font-weight:700; margin-right:10px; font-size:15px; }
.step.amber { background:#f59e0b; } .step.navy { background:#0a2a43; }
.bar-row { display:flex; align-items:center; gap:14px; margin:9px 0; }
.bar-label { width:230px; font-size:14.5px; color:#1e293b; font-weight:500; }
.bar-track { flex:1; background:#e6efee; border-radius:999px; height:20px; overflow:hidden; }
.bar-fill { height:100%; border-radius:999px; background:linear-gradient(90deg,#0d9488,#14b8a6); }
.bar-fill.zero { background:#dc2626; }
.bar-val { width:86px; font-size:13.5px; font-weight:700; color:#0a2a43; }
.plan-day { background:linear-gradient(160deg,#0a2a43,#0d4f4a); color:#fff; border-radius:14px;
  padding:16px 18px; min-height:118px; box-shadow:0 6px 18px rgba(10,42,67,.18); }
.plan-day .d { color:#f59e0b; font-weight:800; font-size:13px; letter-spacing:1px; }
.plan-day ul { margin:8px 0 0 16px; padding:0; font-size:14.5px; line-height:1.6; }
.pill { display:inline-block; padding:5px 13px; border-radius:999px; font-size:13px; font-weight:600; margin:3px 4px 3px 0; }
.pill.good { background:#ccfbf1; color:#0f766e; } .pill.bad { background:#fee2e2; color:#b91c1c; }
div.stButton > button { border-radius:12px; font-weight:700; padding:.62rem 1.4rem; }
div.stButton > button[kind="primary"] { background:linear-gradient(90deg,#0d9488,#0f766e); border:none;
  box-shadow:0 6px 16px rgba(13,148,136,.35); }
.footer { text-align:center; color:#64748b; font-size:13px; padding:18px 0 6px 0; }
section[data-testid="stSidebar"] { background:#0a2a43; }
section[data-testid="stSidebar"] * { color:#e6f2f1 !important; }
</style>
""", unsafe_allow_html=True)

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


def extract_pdf_text(data: bytes) -> str:
    if PdfReader is None:
        return ""
    reader = PdfReader(io.BytesIO(data))
    out = []
    for page in reader.pages[:80]:
        try:
            out.append(page.extract_text() or "")
        except Exception:
            pass
    return "\n".join(out)


def read_upload(uploaded) -> str:
    data = uploaded.read()
    if uploaded.name.lower().endswith(".pdf"):
        return extract_pdf_text(data)
    return data.decode("utf-8", errors="ignore")


def split_questions(text: str):
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?:Q(?:uestion)?\s*\d+[\).:\-]|(?<=[\.\?])\s+(?=[A-Z]))", text)
    return [p.strip()[:400] for p in parts if len(p.strip()) > 25][:25]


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


def gemini_client(api_key):
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def gemini_json(client, prompt):
    resp = client.models.generate_content(
        model="gemini-3.6-flash", contents=prompt,
        config={"temperature": 0, "max_output_tokens": 2048,
                "response_mime_type": "application/json"})
    return json.loads((resp.text or "").strip())


def ai_analyse_one_call(client, source_text, kind, pasted_topics, papers):
    papers_text = "\n\n".join(
        f"PAPER: {name}\n" + "\n".join(f"- {q}" for q in qs[:20])
        for name, qs in papers.items())
    if pasted_topics:
        topic_part = f"Use exactly these topics: {json.dumps(pasted_topics)}"
    else:
        topic_part = (f"First extract up to 15 main study topics from this {kind}:\n"
                      f"{source_text[:7000]}")
    prompt = f"""{topic_part}

Past papers:
{papers_text[:9000]}

For each topic, count in how many DIFFERENT papers it appears (a topic asked twice in one paper counts once for that paper).
Return ONLY JSON in this exact shape:
{{"topics": ["Topic A", "Topic B"], "counts": {{"Topic A": 2, "Topic B": 0}}}}
Include every topic in counts, even with 0."""
    data = gemini_json(client, prompt)
    topics = [str(t).strip() for t in data.get("topics", []) if str(t).strip()][:20]
    raw = data.get("counts", {})
    counts = {t: int(raw.get(t, 0)) for t in topics}
    return topics, counts


def ai_quiz(client, top_topics, source_text, quiz_type, n):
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
              f"Ground them in this material:\n{source_text[:5000]}\n"
              f"Return ONLY JSON list in this shape: {shape}")
    data = gemini_json(client, prompt)
    clean = []
    for q in data:
        if q.get("type") == "mcq" and q.get("q") and len(q.get("options", [])) == 4:
            clean.append(q)
        elif q.get("type") == "short" and q.get("q") and q.get("model_answer"):
            clean.append(q)
    return clean[:n + 2]


st.markdown("""
<div class="hero">
  <span class="badge">COHORT 12 HACKATHON · EDUCATION</span>
  <h1>📚 ExamGap AI</h1>
  <div class="tag">Study what matters first.</div>
  <div class="sub">Upload your syllabus or book with past papers. ExamGap finds the topics
  that come again and again, builds your study plan, and tests you on the topics that matter.</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Settings")
    secret_key = ""
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        secret_key = os.environ.get("GEMINI_API_KEY", "")
    entered_key = st.text_input("Gemini API key (optional)", value="", type="password",
                                help="Leave empty if the key is already saved in app secrets.")
    api_key = entered_key or secret_key
    days = st.slider("Days left before exam", 1, 14, 3)
    st.markdown("---")
    st.markdown("**Honest note:** ExamGap shows the *pattern* of past papers. "
                "It does not predict the paper and makes no guarantee.")
    st.markdown("Analysis target: **under 30-50 seconds** ⚡")

client = gemini_client(api_key) if api_key else None

left, right = st.columns(2, gap="large")
with left:
    st.markdown('<div class="card"><h3><span class="step">1</span>Syllabus or Book</h3>'
                '<p>Choose what you have. Not every student has a syllabus, so both options work.</p></div>',
                unsafe_allow_html=True)
    source_kind = st.radio("Choose one option",
                           ["Syllabus PDF", "Book / Chapters PDF", "Paste topics"],
                           horizontal=True, label_visibility="collapsed")
    source_text, pasted_topics = "", []
    if source_kind == "Paste topics":
        txt = st.text_area("One topic per line", height=170,
                           placeholder="Linear Regression\nNeural Networks\nOverfitting")
        pasted_topics = [t.strip() for t in txt.splitlines() if t.strip()]
    else:
        up = st.file_uploader(f"Upload {source_kind}", type=["pdf", "txt"], key="source")
        if up:
            source_text = read_upload(up)
            st.success(f"✅ Read {up.name} ({len(source_text)} characters)")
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
            '<p>One fast analysis: topic chart + study plan. Quiz is generated only when you ask for it.</p></div>',
            unsafe_allow_html=True)

if st.button("🔍 Analyse now", type="primary"):
    start = time.time()
    sample_mode = bool(st.session_state.get("sample")) and not paper_files \
        and not source_text and not pasted_topics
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
        papers = {f.name: split_questions(read_upload(f)) for f in paper_files}
        kind = "syllabus" if source_kind == "Syllabus PDF" else "book"
        topics, counts = [], {}
        if client:
            with st.spinner("⚡ Analysing in one fast AI pass..."):
                try:
                    topics, counts = ai_analyse_one_call(
                        client, source_text, kind, pasted_topics, papers)
                except Exception as e:
                    st.warning(f"AI analysis failed ({e}). Using instant keyword matching.")
        if not topics:
            topics = pasted_topics or heuristic_topics(source_text)
            if not topics:
                st.error("Could not find topics. Try the 'Paste topics' option.")
                st.stop()
            counts = keyword_match(topics, papers)
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    for k in list(st.session_state.keys()):
        if k.startswith(("quiz", "ans_", "written_", "show_")):
            del st.session_state[k]
    st.session_state["result"] = {"ranked": ranked, "total_papers": len(papers),
                                  "source_text": source_text, "sample_mode": sample_mode,
                                  "days": days, "seconds": round(time.time() - start, 1)}

result = st.session_state.get("result")
if result:
    ranked, total = result["ranked"], result["total_papers"]
    st.success(f"✅ Analysis complete in {result['seconds']} seconds"
               + (" (sample data)" if result["sample_mode"] else ""))

    st.markdown("## 📊 Topic Frequency Chart")
    bars = ""
    for topic, count in ranked:
        pct = int(count / total * 100) if total else 0
        cls = "bar-fill zero" if count == 0 else "bar-fill"
        width = max(pct, 2)
        bars += (f'<div class="bar-row"><div class="bar-label">{topic}</div>'
                 f'<div class="bar-track"><div class="{cls}" style="width:{width}%"></div></div>'
                 f'<div class="bar-val">{count} / {total} papers</div></div>')
    st.markdown(f'<div class="card">{bars}</div>', unsafe_allow_html=True)

    repeat = [t for t, c in ranked if total > 1 and c == total]
    never = [t for t, c in ranked if c == 0]
    c1, c2 = st.columns(2)
    with c1:
        pills = "".join(f'<span class="pill good">{t}</span>' for t in repeat) or "None"
        st.markdown(f'<div class="card"><h3>⭐ Came in every paper</h3><p>Study these first.</p>{pills}</div>',
                    unsafe_allow_html=True)
    with c2:
        pills = "".join(f'<span class="pill bad">{t}</span>' for t in never) or "None"
        st.markdown(f'<div class="card"><h3>⬇ Never came</h3><p>Lowest priority for now.</p>{pills}</div>',
                    unsafe_allow_html=True)

    st.markdown(f"## 🗓️ Your {result['days']}-Day Study Plan")
    plan = make_plan(ranked, result["days"])
    cols = st.columns(min(result["days"], 7))
    for i, day_topics in enumerate(plan):
        items = "".join(f"<li>{t}</li>" for t in day_topics)
        with cols[i % len(cols)]:
            st.markdown(f'<div class="plan-day"><div class="d">DAY {i+1}</div><ul>{items}</ul></div>',
                        unsafe_allow_html=True)

    st.markdown("## 📝 Practice Quiz")
    st.markdown('<div class="card"><h3>Choose your quiz type</h3>'
                '<p>Quiz is generated from your top topics, only when you click Generate.</p></div>',
                unsafe_allow_html=True)
    quiz_type = st.radio("Quiz type",
                         ["Short question answers only", "MCQs only", "Both"],
                         horizontal=True, label_visibility="collapsed")
    q_count = st.slider("Number of questions", 3, 10, 5)
    top_topics = [t for t, c in ranked if c > 0][:4] or [t for t, _ in ranked[:4]]

    quiz_box = st.empty()

    def generate_quiz():
        quiz = None
        if client and not result["sample_mode"]:
            with st.spinner("Writing your quiz from top topics..."):
                try:
                    quiz = ai_quiz(client, top_topics, result["source_text"], quiz_type, q_count)
                except Exception as e:
                    st.warning(f"AI quiz failed ({e}). Showing sample quiz.")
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
            st.markdown(f"### Your quiz ({len(quiz)} questions from top topics)")
            mcq_answers = {}
            for i, q in enumerate(quiz):
                st.markdown(f"**Q{i+1}. [{q.get('topic','')}] {q['q']}**")
                if q.get("type") == "mcq":
                    mcq_answers[i] = st.radio("Choose one", q["options"],
                                              key=f"ans_{qid}_{i}", index=None,
                                              label_visibility="collapsed")
                else:
                    st.text_area("✍️ Write your answer here", key=f"written_{qid}_{i}",
                                 height=130, placeholder="Write your answer in your own words...")
                    if st.button("Show model answer", key=f"showbtn_{qid}_{i}"):
                        st.session_state[f"show_{qid}_{i}"] = True
                    if st.session_state.get(f"show_{qid}_{i}"):
                        st.info(f"**Model answer:** {q.get('model_answer','')}")
                st.markdown("---")
            mcqs = [(i, q) for i, q in enumerate(quiz) if q.get("type") == "mcq"]
            if mcqs and st.button("✅ Check MCQ answers"):
                score = sum(1 for i, q in mcqs
                            if mcq_answers.get(i) == q["options"][q["answer"]])
                st.success(f"MCQ score: {score} / {len(mcqs)}")
                for i, q in mcqs:
                    correct = q["options"][q["answer"]]
                    mark = "✅" if mcq_answers.get(i) == correct else "❌"
                    st.markdown(f"{mark} Q{i+1} correct answer: **{correct}**")

st.markdown('<div class="footer">ExamGap AI · Cohort 12 Hackathon · Team Leader: Muhammad Haseeb Ashraf · '
            'Hassnain Hussain, Muhammad Aryan, Muzammil Ikram, Faisal Naeem</div>',
            unsafe_allow_html=True)
