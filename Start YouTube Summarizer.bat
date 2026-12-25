@echo off
title YouTube Video Summarizer + Notes
cd /d "C:\Users\hp\Desktop\youtube-summarizer"
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)
echo ========================================================
echo   Starting YouTube Video Summarizer and Study Notes...
echo ========================================================
streamlit run streamlit_app.py
pause
