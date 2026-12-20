# ExamGap AI - Setup Guide (easy, step by step)

You have 2 ways to run ExamGap AI:
- **Way A (recommended for submission):** Put it online free on Streamlit Cloud. You get a public link for the hackathon form.
- **Way B:** Run it on your own laptop for testing and video recording.

The app works even without a Gemini API key (keyword matching). With a key, AI does the topic extraction, question matching, and quiz writing. Use the key for the real demo.

---

## PART 1 - Get your free Gemini API key (5 minutes)

1. Open https://aistudio.google.com/apikey in your browser.
2. Sign in with your Google account.
3. Click the blue **"Create API key"** button (top right area).
4. If it asks to select a project, choose **"Create API key in new project"**.
5. A key appears (long text starting with `AIza`). Click the **copy icon** next to it.
6. Paste it in your private notes file. **Never send this key in chat to anyone.**

Checkpoint: you have the key saved in your notes. Do not continue without it if you want AI mode.

---

## PART 2 - Put the code on GitHub (needed for Streamlit Cloud)

1. Open https://github.com and sign in (account: haseebashraf5656).
2. Click the **"+"** icon at the top right, then click **"New repository"**.
3. Repository name: `ExamGap-AI`
4. Select **Public**. Do NOT tick "Add a README file" (we already have one).
5. Click the green **"Create repository"** button.
6. On the next page, click the link **"uploading an existing file"**.
7. Unzip `examgap-ai.zip` on your computer first. Then drag these files into the upload box:
   - `app.py`
   - `requirements.txt`
   - `README.md`
   - `SETUP_GUIDE.md`
   - the `sample_data` folder
   Do NOT upload any file containing your API key.
8. Click the green **"Commit changes"** button at the bottom.

Checkpoint: open your repo page. You should see `app.py` and `requirements.txt` in the file list.

---

## PART 3 - Deploy free on Streamlit Cloud (get your public link)

1. Open https://share.streamlit.io and click **"Sign in"**.
2. Choose **"Continue with GitHub"** and allow access if asked.
3. Click the **"Create app"** button (top right), then choose **"Yup, I have an app"** if asked.
4. Fill the form exactly like this:
   - Repository: `haseebashraf5656/ExamGap-AI`
   - Branch: `main`
   - Main file path: `app.py`
   - App URL: type `examgap-ai` (or keep the suggested one)
5. Before deploying, click **"Advanced settings"**.
6. In the **Secrets** box, paste exactly this, with your own key from Part 1:
   ```
   GEMINI_API_KEY = "paste-your-key-here"
   ```
7. Click **"Save"**, then click the **"Deploy"** button.
8. Wait 2-4 minutes. The app builds and opens automatically.
9. Copy the app link from your browser address bar. This is your **deployed solution link** for the hackathon form.

Checkpoint: open the link in an incognito/private window. The app should open without asking for login.

---

## PART 4 - Test the app (do this before recording)

1. Open your app link.
2. Click **"Load sample ML data (demo)"**.
3. Click **"Analyse"**.
4. You should see: Linear Regression, Neural Networks, and Overfitting at **3/3 years**, PCA at **0/3 years**, a 3-day study plan, and a quiz.
5. Then test with real files: choose **Syllabus PDF** or **Book / Chapters PDF**, upload it, upload 2-5 past papers, click **Analyse**.

Note: sample data is labelled sample inside the app. In your video, say clearly that it is sample data and real papers can be uploaded the same way.

---

## PART 5 - Run on your own laptop (optional, for testing)

1. Install Python from https://www.python.org/downloads (tick "Add Python to PATH" during install).
2. Unzip `examgap-ai.zip`, open the folder.
3. Open terminal in that folder:
   - Windows: right-click inside folder, choose "Open in Terminal".
4. Run these commands one by one:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
5. Browser opens automatically at `http://localhost:8501`.
6. To use AI mode locally, paste your Gemini key in the left sidebar box "Gemini API key (optional)".

---

## Common problems

- **App shows keyword matching:** your Gemini key is missing or wrong. Check Part 3 step 6, the secret name must be exactly `GEMINI_API_KEY`.
- **PDF reads empty:** the PDF is scanned images. Use a text PDF, or use the "Paste topics" option.
- **Deploy fails:** check `requirements.txt` is in the repo root, next to `app.py`.
- **Link asks for login:** in Streamlit Cloud, open your app settings (three dots menu), set sharing to public / anyone with the link.

---

## Submission checklist

- [ ] App link opens in incognito window
- [ ] Sample data chart is correct (3 topics at 3/3, PCA at 0/3)
- [ ] PRD link added to form
- [ ] Presentation link added to form
- [ ] Code (GitHub repo) link added to form
- [ ] 5-minute demo video link added to form
- [ ] Submit before 11:59pm, aim for 10pm
