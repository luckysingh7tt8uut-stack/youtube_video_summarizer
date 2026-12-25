@echo off
title YouTube Video Summarizer + Notes
cd /d "%~dp0"
if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)
echo Starting YouTube Video Summarizer...
streamlit run streamlit_app.py
pause
