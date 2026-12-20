"""ExamGap AI - Past paper pattern analysis for students.

Upload a syllabus or book (or paste topics) plus past papers.
ExamGap shows which topics appear most often, builds a study plan
for the days left, and generates a quiz from the top topics.

Works in two modes:
- With a Gemini API key (st.secrets["GEMINI_API_KEY"] or sidebar input):
  AI extracts topics, matches questions, writes plan + quiz.
- Without a key: keyword matching fallback, so the demo always runs.
"""
import io
import json
import os
import re
from collections import Counter

import streamlit as st

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None

st.set_page_config(page_title="ExamGap AI", page_icon="📚", layout="wide")

# ---------------------------------------------------------------- sample data
SAMPLE_TOPICS = [
    "Linear Regression", "Logistic Regression", "Decision Trees",
    "Neural Networks", "Overfitting", "Cross Validation",
    "Clustering", "PCA", "Support Vector Machines", "Gradient Descent",
]
SAMPLE_PAPERS = {
    "Sample Past Paper 2023": [
        "Explain linear regression and derive the normal equation.",
        "How does a neural network learn using backpropagation?",
        "What is overfitting? Give two methods to reduce it.",
        "Compare decision trees with random forests.",
    ],
    "Sample Past Paper 2024": [
        "A dataset has a linear trend. Fit linear regression and interpret the slope.",
        "Design a neural network for image classification. Justify hidden layers.",
        "Training accuracy is 99% but test accuracy is 70%. Diagnose overfitting.",
        "Explain k-means clustering with an example.",
    ],
    "Sample Past Paper 2025": [
        "When is linear regression a poor choice? Explain with residuals.",
        "Why do deep neural networks need activation functions?",
        "How do regularization and early stopping control overfitting?",
        "Build a decision tree for the given table and compute information gain.",
    ],
}
SAMPLE_QUIZ = [
    {"q": "In linear regression, what does the slope represent?",
     "options": ["Change in output per unit change in input", "The intercept", "The error term", "Number of features"],
     "answer": 0, "topic": "Linear Regression"},
    {"q": "Which method directly reduces overfitting?",
     "options": ["More training epochs", "Regularization", "Bigger model", "Removing validation data"],
     "answer": 1, "topic": "Overfitting"},
    {"q": "Backpropagation in a neural network is used to:",
     "options": ["Clean the dataset", "Compute gradients for weight updates", "Select features", "Normalize inputs"],
     "answer": 1, "topic": "Neural Networks"},
    {"q": "A model with 99% training and 70% test accuracy most likely suffers from:",
     "options": ["Underfitting", "Overfitting", "Data leakage only", "Class imbalance only"],
     "answer": 1, "topic": "Overfitting"},
    {"q": "Information gain in decision trees is based on:",
     "options": ["Entropy reduction", "Gradient descent", "Distance between points", "Matrix rank"],
     "answer": 0, "topic": "Decision Trees"},
]

# ---------------------------------------------------------------- helpers
def extract_pdf_text(file_bytes: bytes) -> str:
    if PdfReader is None:
        return ""
    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return "\n".join(pages)


def read_upload(uploaded) -> str:
    data = uploaded.read()
    if uploaded.name.lower().endswith(".pdf"):
        return extract_pdf_text(data)
    return data.decode("utf-8", errors="ignore")


def split_questions(text: str):
    """Split past-paper text into question-like chunks."""
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?:Q(?:uestion)?\s*\d+[\).:\-]|(?<=[\.\?])\s+(?=[A-Z]))", text)
    questions = [p.strip() for p in parts if len(p.strip()) > 25]
    return questions[:60]


def heuristic_topics(text: str, limit: int = 20):
    """Fallback topic extraction: short capitalised heading-like lines."""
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


def keyword_match(topics, questions):
    """Count, per topic, in how many papers it appears (keyword overlap)."""
    per_paper = []
    for questions_in_paper in questions:
        found = set()
        for q in questions_in_paper:
            q_low = q.lower()
            best, best_score = None, 0
            for topic in topics:
                words = [w for w in re.findall(r"[a-z]+", topic.lower()) if len(w) > 2]
                score = sum(1 for w in words if w in q_low)
                if topic.lower() in q_low:
                    score += 3
                if score > best_score:
                    best, best_score = topic, score
            if best and best_score > 0:
                found.add(best)
        per_paper.append(found)
    counts = Counter()
    for found in per_paper:
        counts.update(found)
    return {t: counts.get(t, 0) for t in topics}


# ---------------------------------------------------------------- Gemini
def gemini_client(api_key):
    try:
        from google import genai
        return genai.Client(api_key=api_key)
    except Exception:
        return None


def gemini_json(client, prompt):
    resp = client.models.generate_content(model="gemini-3.6-flash", contents=prompt)
    text = (resp.text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    return json.loads(text)


def ai_topics(client, source_text, kind):
    prompt = (
        f"This is a student's {kind}. Extract the main study topics as a JSON list of "
        f"short topic names (max 20). Return ONLY the JSON list.\n\n{source_text[:12000]}"
    )
    data = gemini_json(client, prompt)
    return [str(t).strip() for t in data if str(t).strip()][:20]


def ai_match(client, topics, papers):
    """papers: dict name -> list of questions. Returns topic -> paper count."""
    counts = {t: 0 for t in topics}
    for _name, questions in papers.items():
        prompt = (
            "Topics: " + json.dumps(topics) + "\n\nExam questions:\n"
            + "\n".join(f"{i+1}. {q}" for i, q in enumerate(questions[:40]))
            + "\n\nFor each question, pick the single best matching topic from the list, "
              "or null if none fits. Return ONLY a JSON list of topic names or null, "
              "same length and order as the questions."
        )
        try:
            picks = gemini_json(client, prompt)
        except Exception:
            picks = []
        seen = {p for p in picks if p in counts}
        for topic in seen:
            counts[topic] += 1
    return counts


def ai_quiz(client, top_topics, source_text, n=5):
    prompt = (
        f"Create {n} multiple-choice quiz questions from these topics: {', '.join(top_topics)}. "
        "Ground them in this study material if relevant:\n" + source_text[:6000]
        + '\nReturn ONLY JSON: [{"q": "...", "options": ["a","b","c","d"], "answer": 0, "topic": "..."}] '
          "where answer is the index of the correct option."
    )
    data = gemini_json(client, prompt)
    return [q for q in data if q.get("q") and len(q.get("options", [])) == 4][:n]


# ---------------------------------------------------------------- plan
def make_plan(ranked_topics, days):
    """ranked_topics: [(topic, count)] sorted desc. Returns list per day."""
    active = [t for t, c in ranked_topics if c > 0] or [t for t, _ in ranked_topics]
    plan = [[] for _ in range(days)]
    for i, topic in enumerate(active):
        # earlier days get the highest-frequency topics first
        day = min(i * days // max(len(active), 1), days - 1) if days > 1 else 0
        plan[day].append(topic)
    if days >= 2 and not plan[-1]:
        plan[-1] = ["Full revision + quiz practice"]
    elif days >= 2:
        plan[-1].append("Revision + quiz practice")
    return plan


# ---------------------------------------------------------------- UI
st.title("📚 ExamGap AI")
st.caption("Study what matters first. Upload your syllabus or book plus past papers, "
           "see which topics come again and again, get a study plan and a quiz.")

with st.sidebar:
    st.header("Settings")
    default_key = ""
    try:
        default_key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        default_key = os.environ.get("GEMINI_API_KEY", "")
    entered_key = st.text_input("Gemini API key (optional)", value="", type="password",
                            help="Only needed when running locally. On Streamlit Cloud the key "
                                 "comes from app secrets and is never shown here.")
    api_key = entered_key or default_key
    days = st.slider("Days left before exam", 1, 14, 3)
    st.markdown("---")
    st.markdown("**Honest note:** ExamGap shows the *pattern* of past papers. "
                "It does not predict the paper and makes no guarantee.")

client = gemini_client(api_key) if api_key else None
if api_key and client is None:
    st.warning("Gemini library not available. Using keyword matching instead.")

col1, col2 = st.columns(2)
with col1:
    st.subheader("1. Syllabus or Book")
    source_kind = st.radio("Choose one option",
                           ["Syllabus PDF", "Book / Chapters PDF", "Paste topics"],
                           horizontal=True)
    source_text, pasted_topics = "", ""
    if source_kind == "Paste topics":
        pasted_topics = st.text_area("One topic per line", height=180,
                                     placeholder="Linear Regression\nNeural Networks\nOverfitting")
    else:
        up = st.file_uploader(f"Upload {source_kind}", type=["pdf", "txt"], key="source")
        if up:
            source_text = read_upload(up)
            st.success(f"Read {len(source_text)} characters from {up.name}")
with col2:
    st.subheader("2. Past Papers")
    paper_files = st.file_uploader("Upload 2-5 past papers (PDF or TXT)",
                                   type=["pdf", "txt"], accept_multiple_files=True, key="papers")
    use_sample = st.button("▶ Load sample ML data (demo)")

if use_sample:
    st.session_state["sample"] = True
if st.session_state.get("sample") and not paper_files and not source_text and not pasted_topics:
    st.info("Sample data loaded (clearly labelled sample - not real university papers). "
            "Press **Analyse** below.")

if st.button("🔍 Analyse", type="primary"):
    # ---- gather inputs
    if st.session_state.get("sample") and not paper_files and not source_text and not pasted_topics:
        topics = SAMPLE_TOPICS
        papers = SAMPLE_PAPERS
        source_text = "Sample Machine Learning syllabus: " + ", ".join(SAMPLE_TOPICS)
        sample_mode = True
    else:
        sample_mode = False
        if not paper_files:
            st.error("Please upload at least one past paper, or load the sample data.")
            st.stop()
        papers = {}
        for f in paper_files:
            papers[f.name] = split_questions(read_upload(f))
        if pasted_topics.strip():
            topics = [t.strip() for t in pasted_topics.splitlines() if t.strip()]
        elif source_text.strip():
            kind = "syllabus" if source_kind == "Syllabus PDF" else "book"
            topics = []
            if client:
                with st.spinner("AI is extracting topics..."):
                    try:
                        topics = ai_topics(client, source_text, kind)
                    except Exception as e:
                        st.warning(f"AI topic extraction failed ({e}). Using headings instead.")
            if not topics:
                topics = heuristic_topics(source_text)
        else:
            st.error("Please upload a syllabus/book or paste your topics.")
            st.stop()
        if not topics:
            st.error("Could not find topics. Try the 'Paste topics' option.")
            st.stop()

    # ---- match questions to topics
    with st.spinner("Matching past-paper questions to topics..."):
        if client and not sample_mode:
            try:
                counts = ai_match(client, topics, papers)
            except Exception as e:
                st.warning(f"AI matching failed ({e}). Using keyword matching.")
                counts = keyword_match(topics, list(papers.values()))
        else:
            counts = keyword_match(topics, list(papers.values()))

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    total_papers = len(papers)
    st.session_state["result"] = {
        "ranked": ranked, "total_papers": total_papers,
        "source_text": source_text, "sample_mode": sample_mode, "days": days,
    }

result = st.session_state.get("result")
if result:
    ranked, total_papers = result["ranked"], result["total_papers"]
    st.markdown("---")
    st.subheader("📊 Topic Frequency Chart")
    if result["sample_mode"]:
        st.caption("Sample data result - for demonstration only.")
    chart_data = {t: c for t, c in ranked}
    st.bar_chart(chart_data)
    repeat = [t for t, c in ranked if c == total_papers and total_papers > 1]
    never = [t for t, c in ranked if c == 0]
    c1, c2 = st.columns(2)
    with c1:
        st.success("**Came in every paper - study first:**\n\n" +
                   ("\n".join(f"- {t}" for t in repeat) or "- None"))
    with c2:
        st.error("**Never came - lowest priority:**\n\n" +
                 ("\n".join(f"- {t}" for t in never) or "- None"))
    st.dataframe([{"Topic": t, "Papers it appeared in": f"{c} / {total_papers}"}
                  for t, c in ranked], use_container_width=True, hide_index=True)

    st.subheader(f"🗓️ Your {result['days']}-Day Study Plan")
    plan = make_plan(ranked, result["days"])
    cols = st.columns(min(result["days"], 7))
    for i, day_topics in enumerate(plan):
        with cols[i % len(cols)]:
            st.markdown(f"**Day {i+1}**")
            for t in day_topics:
                st.markdown(f"- {t}")

    st.subheader("📝 Practice Quiz (top topics only)")
    top_topics = [t for t, c in ranked if c > 0][:4] or [t for t, _ in ranked[:4]]
    if "quiz" not in st.session_state or st.button("Generate new quiz"):
        quiz = None
        if client and not result["sample_mode"]:
            with st.spinner("AI is writing your quiz..."):
                try:
                    quiz = ai_quiz(client, top_topics, result["source_text"])
                except Exception as e:
                    st.warning(f"AI quiz failed ({e}). Showing sample quiz.")
        st.session_state["quiz"] = quiz or SAMPLE_QUIZ
    quiz = st.session_state["quiz"]
    answers = {}
    for i, q in enumerate(quiz):
        st.markdown(f"**Q{i+1}. ({q.get('topic','')}) {q['q']}**")
        answers[i] = st.radio("Choose one", q["options"], key=f"quiz_{i}",
                              index=None, label_visibility="collapsed")
    if st.button("Check answers"):
        score = sum(1 for i, q in enumerate(quiz)
                    if answers.get(i) == q["options"][q["answer"]])
        st.success(f"Score: {score} / {len(quiz)}")
        for i, q in enumerate(quiz):
            correct = q["options"][q["answer"]]
            mark = "✅" if answers.get(i) == correct else "❌"
            st.markdown(f"{mark} Q{i+1} correct answer: **{correct}**")

st.markdown("---")
st.caption("ExamGap AI - Cohort 12 Hackathon | Team Leader: Muhammad Haseeb Ashraf | "
           "Hassnain Hussain, Muhammad Aryan, Muzammil Ikram, Faisal Naeem")
