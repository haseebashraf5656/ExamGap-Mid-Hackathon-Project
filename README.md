# ExamGap AI

**Study what matters first.**

ExamGap AI helps students prepare for exams in less time. Students upload their
syllabus or book along with past papers, and the app analyses which topics appear
most frequently in previous exams. It then shows a topic-wise chart, creates a
day-by-day study plan based on the days left before the exam, and generates a quiz
from the most important topics.

ExamGap AI does not predict the exam paper. It shows the pattern of previous
papers so students spend their limited time where it matters most.

## Features

- Syllabus PDF, book/chapters PDF, or paste-topics input
- Past papers upload (2-5 PDFs)
- Topic frequency chart with repeat and never-asked topics
- Study plan generator based on days remaining
- Quiz generator from top topics only
- One-click sample data demo (clearly labelled sample data)
- Works with Gemini AI, and falls back to keyword matching without a key

## Tech

- Streamlit (frontend)
- Gemini API (topic extraction, question matching, quiz)
- RAG approach grounded in the student's own material
- PyMuPDF (fast, cached) for PDF text extraction, pypdf as fallback

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

For AI mode, set `GEMINI_API_KEY` in `.streamlit/secrets.toml` or paste the key
in the app sidebar. Full step-by-step setup and free deployment guide:
see `SETUP_GUIDE.md`.

## Team

- Muhammad Haseeb Ashraf (Team Leader)
- Hassnain Hussain
- Muhammad Aryan
- Muzammil Ikram
- Faisal Naeem

NCEAC-HEC Generative & Agentic AI Training, Cohort 12 - Mid-Program Hackathon (Education)
