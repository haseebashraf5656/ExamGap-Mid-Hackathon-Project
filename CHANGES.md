# ExamGap AI v3 -> v4: what changed

## Speed (the slow upload / slow response problem)
| # | Problem in v3 | Fix in v4 |
|---|---------------|-----------|
| 1 | The book PDF was re-read on EVERY click (Streamlit reruns the whole script), so each button press re-parsed up to 80 pages | `read_file()` is cached by file content. Re-runs cost ~0.001s |
| 2 | `pypdf` is slow on large PDFs | PyMuPDF (5-10x faster); pypdf kept only as fallback |
| 3 | Gemini 3.x thinks by default (slow) | `thinking_level="LOW"`, 45s timeout, auto-retry with a compatible setting if a model rejects it |
| 4 | Book sent as the first 7000 characters (cover, contents, preface) | Local "heading digest" built from PDF bookmarks / chapter lines, sent instead |
| 5 | Papers text cut at 9000 chars, so later papers were silently dropped | Each paper gets an equal share of the prompt |
| 6 | Same analysis / quiz re-run called Gemini again | AI results cached |
| 7 | No feedback while waiting | Live progress panel + timing (reading vs AI) |

## Accuracy / bug fixes
- Exam title/instructions no longer counted as a question; numbered questions (Q1., 1), Question 2:) are split properly.
- Syllabus noise lines ("Course Syllabus", "Assessment...") no longer become topics.
- Scanned PDFs (no text layer) now show a clear warning.
- Topic names are HTML-escaped; quiz answer index validated.
- Sidebar inputs were unreadable (light text on white) - fixed.

## Design
- New design system: Sora + Inter fonts, dark hero with chart art, light readable sidebar, forced light theme (`.streamlit/config.toml`).
- Every body text is 15.5px+ in dark ink on white; no low-contrast text.
- KPI tiles, colour-coded frequency chart (Top priority / Important / Occasional / Never asked) with legend,
  responsive study-plan cards, styled quiz questions, mobile layout.

## Files changed
`app.py` (rewritten), `requirements.txt` (+pymupdf), `.streamlit/config.toml` (new), `CHANGES.md` (new)

## Update: sidebar removed
- Sidebar removed completely (hidden on every screen size).
- Gemini API key box removed. The key is read only from Streamlit secrets / environment (`GEMINI_API_KEY`).
- "Days left before exam" slider moved next to the Analyse button.
- "Mode" line removed. "Honest note" moved to the page footer.
