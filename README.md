# YouTube Video Summarizer + Study Notes

A Streamlit-based web application that extracts transcripts from YouTube videos, generates AI-powered summaries and comprehensive study notes using Google's Gemini AI, and exports formatted study notes to PDF.

---

## 🚀 Quick Start (Easiest Way)

1. **Double-click** the **`Start YouTube Summarizer.bat`** file on your Desktop.
2. The web browser will automatically open to `http://localhost:8501`.
3. In the sidebar on the left, paste your **Google Gemini API Key** (or save it in the `.env` file).
   - Get a free Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
4. Paste any YouTube video URL into the input field and click **"🚀 Process Video"**.
5. Read your summary, structured study notes, full transcript, and click **"⬇️ Download Study Notes as PDF"** to save!

---

## 📁 Directory Structure

```text
Desktop/
├── Start YouTube Summarizer.bat   <-- Double-click to launch
└── youtube-summarizer/
    ├── .env                       <-- Place your GEMINI_API_KEY here (optional)
    ├── DejaVuSans.ttf             <-- Unicode font for PDF export
    ├── README.md                  <-- Documentation
    ├── requirements.txt           <-- Dependencies
    ├── run.bat                    <-- Local folder launcher
    ├── streamlit_app.py           <-- Main Streamlit application
    └── venv/                      <-- Pre-configured Python virtual environment
```

---

## 🛠 Features

- **Transcript Extraction**: Directly retrieves YouTube captions (English, Hindi, and any available language).
- **AI-Powered Summaries**: Concise, coherent overviews powered by Google's `gemini-2.5-flash`.
- **Study Notes Generation**: Produces exam-oriented study materials:
  - 💡 Key Takeaways (TL;DR)
  - 📚 In-depth topic notes
  - 🔑 Definitions & Terminology
  - 🧪 Formulas / Code snippets (LaTeX formatted)
  - 🤔 Practice exam questions with answers
- **Unicode PDF Export**: Clean, printable PDF notes generated via FPDF2.
- **Side Panel Configuration**: Easily enter and test API keys right in the UI without modifying files manually.

---

## 🔧 Manual Setup / Execution (Command Line)

If you prefer using the command line:

```cmd
cd C:\Users\hp\Desktop\youtube-summarizer
venv\Scripts\activate
streamlit run streamlit_app.py
```
