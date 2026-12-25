import streamlit as st
import os
import re
import time
from typing import TypedDict, Any
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled
try:
    from youtube_transcript_api.proxies import WebshareProxyConfig
except ImportError:
    WebshareProxyConfig = None
from google import genai
from google.genai import types
from fpdf import FPDF

# App config - force sidebar expanded by default
st.set_page_config(
    page_title="YouTube Video Summarizer + Notes",
    page_icon="🎥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Paths and Environment
ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(ENV_FILE, override=True)

def save_key_to_env(new_key: str):
    new_key = new_key.strip()
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.write(f"GEMINI_API_KEY={new_key}\n")
    os.environ["GEMINI_API_KEY"] = new_key
    st.session_state["api_key"] = new_key

# Retrieve current API Key
current_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or st.session_state.get("api_key", "")
if not current_key and os.path.exists(ENV_FILE):
    with open(ENV_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("GEMINI_API_KEY=") or line.startswith("GOOGLE_API_KEY="):
                val = line.split("=", 1)[1].strip()
                if val:
                    current_key = val
                    os.environ["GEMINI_API_KEY"] = current_key
                    st.session_state["api_key"] = current_key

# Sidebar configuration
st.sidebar.title("⚙️ API Configuration")

sidebar_key_input = st.sidebar.text_input(
    "Google Gemini API Key",
    value=current_key,
    type="password",
    help="Enter your Gemini API key. Click 'Save Key' to save it permanently."
)

col_sb1, col_sb2 = st.sidebar.columns(2)
with col_sb1:
    if st.sidebar.button("💾 Save Key", use_container_width=True):
        if sidebar_key_input.strip():
            save_key_to_env(sidebar_key_input.strip())
            st.sidebar.success("✅ Saved to .env!")
            st.rerun()
        else:
            st.sidebar.warning("Please enter a key.")

# Helper to call Gemini with retries on temporary 503 load spikes
def call_gemini(client, contents: Any) -> str:
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=contents,
            )
            return response.text
        except Exception as e:
            err_msg = str(e)
            if ("503" in err_msg or "UNAVAILABLE" in err_msg) and attempt < max_retries - 1:
                time.sleep(2.0 * (attempt + 1))
                continue
            raise e

with col_sb2:
    if st.sidebar.button("🧪 Test Key", use_container_width=True):
        test_key = sidebar_key_input.strip() or current_key
        if not test_key:
            st.sidebar.error("Enter a key first!")
        else:
            try:
                test_client = genai.Client(api_key=test_key)
                resp_text = call_gemini(test_client, "Say hello in one word")
                st.sidebar.success(f"✅ Key is valid! ({resp_text.strip()})")
            except Exception as e:
                st.sidebar.error(f"❌ Key test failed: {e}")

st.sidebar.markdown(
    """
    ---
    ### 🔑 Free Gemini API Key
    1. Go to [Google AI Studio](https://aistudio.google.com/app/apikey)
    2. Click **Create API key** (it is free)
    3. Paste it here and click **Save Key**!
    """
)

# Define schema and state
class schema(BaseModel):
    summary: str = Field(description="Summary of the video")

class rstate(TypedDict):
    url: str
    transcript: str
    summary: str 
    note: str
    processed_via_ai: bool

# Function: Extract transcript
def get_transcript_from_url(state: rstate) -> rstate:
    url = state["url"].strip()
    match = re.search(r"(?:v=|\/|be\/|shorts\/)([0-9A-Za-z_-]{11})", url)
    if not match:
        raise ValueError("Invalid YouTube URL or video ID could not be found.")
    
    video_id = match.group(1)

    proxy_user = os.getenv("WEBSHARE_PROXY_USERNAME", "").strip()
    proxy_pass = os.getenv("WEBSHARE_PROXY_PASSWORD", "").strip()

    def fetch_from_api(api_instance):
        try:
            return api_instance.fetch(
                video_id,
                languages=['hi', 'en'],
                preserve_formatting=True
            )
        except NoTranscriptFound:
            try:
                transcript_list = api_instance.list(video_id)
                for tr in transcript_list:
                    return tr.fetch(preserve_formatting=True)
            except Exception:
                pass
            raise Exception(f"No transcript found for video ID '{video_id}' in Hindi or English.")

    # 1. Try fetching directly via YouTubeTranscriptApi
    try:
        ytt_api = YouTubeTranscriptApi()
        fetched_transcript = fetch_from_api(ytt_api)
        full_transcript = " ".join([
            getattr(snippet, "text", snippet.get("text", "") if isinstance(snippet, dict) else str(snippet))
            for snippet in fetched_transcript
        ])
        return {"transcript": full_transcript, "processed_via_ai": False}
    except Exception as scrape_err:
        # 2. Try proxy if configured
        if proxy_user and proxy_pass and WebshareProxyConfig:
            try:
                proxy_config = WebshareProxyConfig(proxy_username=proxy_user, proxy_password=proxy_pass)
                ytt_api = YouTubeTranscriptApi(proxy_config=proxy_config)
                fetched_transcript = fetch_from_api(ytt_api)
                full_transcript = " ".join([
                    getattr(snippet, "text", snippet.get("text", "") if isinstance(snippet, dict) else str(snippet))
                    for snippet in fetched_transcript
                ])
                return {"transcript": full_transcript, "processed_via_ai": False}
            except Exception:
                pass

        # 3. Automatic Bypass: YouTube blocked the IP. Fall back to Gemini Multimodal Audio/Video AI!
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or st.session_state.get("api_key", "")
        if api_key:
            try:
                ai_client = genai.Client(api_key=api_key)
                ai_transcript = call_gemini(ai_client, [
                    types.Part.from_uri(file_uri=url, mime_type="video/*"),
                    "Please transcribe the spoken audio of this video in detail with timestamps."
                ])
                return {"transcript": ai_transcript, "processed_via_ai": True}
            except Exception as ai_err:
                # If Gemini transcript call had an issue, we can still proceed with video URL in summary & notes
                pass

        return {"transcript": "", "processed_via_ai": True}

# Function: Summarize transcript or video using Gemini
def summarize_transcript(state: rstate) -> rstate:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or st.session_state.get("api_key", "")
    if not api_key:
        raise ValueError("Google Gemini API Key is required. Please set it in the sidebar or on the main page.")

    client = genai.Client(api_key=api_key)
    
    transcript = state.get("transcript", "").strip()
    if transcript:
        contents = f"Here is a full transcript of a YouTube video:\n\n{transcript}\n\nPlease provide a clear, detailed, and structured summary of the content."
    else:
        # Use direct multimodal video input
        contents = [
            types.Part.from_uri(file_uri=state["url"], mime_type="video/*"),
            "Please provide a clear, detailed, and structured summary of this video's content."
        ]
        
    summary_text = call_gemini(client, contents)
    return {"summary": summary_text}

# Function: Generate study notes using Gemini
def notes(state: rstate) -> rstate:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or st.session_state.get("api_key", "")
    if not api_key:
        raise ValueError("Google Gemini API Key is required. Please set it in the sidebar or on the main page.")

    client = genai.Client(api_key=api_key)
    
    base_prompt = """ROLE: You are an expert academic assistant specializing in distilling complex information into clear, concise, and effective study materials.

TASK: Your goal is to transform the educational content of this YouTube video into a comprehensive set of exam study notes. You must identify the core educational content, structure it logically, and present it in a way that is optimized for learning and revision.

INSTRUCTIONS:

Analyze the entire content to understand the main topics, key concepts, and the overall flow of information.

Filter out all non-essential content. This includes conversational filler (e.g., "um," "ah," "you know"), personal anecdotes unless they are a core part of an example, and any sponsorship messages or calls to action (e.g., "like and subscribe").

Generate the notes using the following structured format:

## 📝 Main Title: Create a clear, descriptive title for the notes based on the video's subject.

## 💡 Key Takeaways (TL;DR): Start with a bulleted list of 3-5 of the most crucial points or conclusions from the video. This is for quick review.

## 📚 Detailed Notes:

Organize the main content using clear headings and subheadings.

Use bullet points or numbered lists for supporting details, steps in a process, or examples.

Bold all key terms, definitions, and important names/dates.

Explain complex topics in simple terms. If the video uses an analogy, include it. If not, create a simple one to aid understanding.

## 🔑 Key Definitions & Terminology:

Create a dedicated section listing all the important vocabulary from the video.

Format it as: Term: Definition.

## 🧪 Formulas / Equations (if applicable):

If the video contains any mathematical formulas, scientific equations, or code snippets, list them here.

Use LaTeX formatting for all mathematical notations (e.g., $E=mc^2$).

Briefly explain what each variable in the formula represents.

## 🤔 Potential Exam Questions:

Based on the content, generate 3-4 potential exam questions (e.g., multiple-choice, short answer, or conceptual questions) to help test understanding. Provide a brief answer for each.

Final Output Style:

Use clear and concise language.

The tone should be educational and straightforward.

Employ markdown formatting extensively to ensure the notes are well-organized and easy to read.
"""

    transcript = state.get("transcript", "").strip()
    if transcript:
        contents = f"{base_prompt}\n\nVideo Content / Transcript:\n{transcript}"
    else:
        contents = [
            types.Part.from_uri(file_uri=state["url"], mime_type="video/*"),
            base_prompt
        ]

    note_text = call_gemini(client, contents)
    return {"note": note_text}

# Build LangGraph workflow
graph = StateGraph(rstate)
graph.add_node("get_transcript_from_url", get_transcript_from_url)
graph.add_node("summarize_transcript", summarize_transcript)
graph.add_node("notes", notes)

graph.add_edge(START, "get_transcript_from_url")
graph.add_edge("get_transcript_from_url", "summarize_transcript")
graph.add_edge("get_transcript_from_url", "notes")
graph.add_edge("summarize_transcript", END)
graph.add_edge("notes", END)

workflow = graph.compile()

# ---------------- Streamlit UI ----------------
st.title("🎥 YouTube Video Summarizer + Study Notes")
st.caption("Extract transcripts from YouTube videos, generate summaries and structured study notes with Gemini AI, and export to PDF.")

# Active API key
active_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or st.session_state.get("api_key", "")

if not active_key:
    with st.container(border=True):
        st.warning("⚠️ **Gemini API Key Required**")
        st.write("To generate AI summaries and study notes, enter your Google Gemini API key below:")
        
        col_main1, col_main2 = st.columns([3, 1])
        with col_main1:
            main_key_input = st.text_input(
                "Enter Gemini API Key",
                type="password",
                placeholder="AQ.Ab8...",
                label_visibility="collapsed"
            )
        with col_main2:
            if st.button("💾 Save Key Permanently", type="primary", use_container_width=True):
                if main_key_input.strip():
                    save_key_to_env(main_key_input.strip())
                    st.success("✅ Key saved! You can now process videos.")
                    st.rerun()
                else:
                    st.error("Please paste an API key first.")
        
        st.info("💡 **Don't have a key?** Get a free Gemini API key in 30 seconds at [Google AI Studio (aistudio.google.com)](https://aistudio.google.com/app/apikey).")
else:
    st.success("🔑 Gemini API Key configured and active (`gemini-3.8-flash`).", icon="✅")

st.markdown("### 🔗 YouTube Video")
url = st.text_input("Enter YouTube Video URL:", placeholder="https://www.youtube.com/watch?v=...")

col1, col2 = st.columns([1, 5])
with col1:
    process_clicked = st.button("🚀 Process Video", type="primary", use_container_width=True)

if process_clicked:
    active_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or st.session_state.get("api_key", "")
    if not url.strip():
        st.warning("⚠️ Please enter a valid YouTube video URL.")
    elif not active_key:
        st.error("⚠️ Gemini API Key is missing! Please enter your key above or in the left sidebar.")
    else:
        with st.spinner("⏳ Extracting video content and generating AI summary & study notes..."):
            try:
                result = workflow.invoke({"url": url})
                st.session_state["transcript"] = result.get("transcript", "")
                st.session_state["summary"] = result.get("summary", "")
                st.session_state["note"] = result.get("note", "")
                st.session_state["processed_via_ai"] = result.get("processed_via_ai", False)
                st.success("✅ Processing completed successfully!")
            except Exception as e:
                st.error(f"❌ Error occurred: {e}")

# Display results in clean tabs if available
if "summary" in st.session_state or "note" in st.session_state or "transcript" in st.session_state:
    st.divider()

    if st.session_state.get("processed_via_ai"):
        st.info("🛡️ **Bypass Active:** YouTube scraper was blocked for this IP, so Gemini AI processed the video directly via Google's cloud infrastructure!", icon="ℹ️")

    tab1, tab2, tab3 = st.tabs(["📝 AI Summary", "📖 Study Notes & PDF", "📜 Full Transcript"])

    with tab1:
        st.subheader("Video Summary")
        if "summary" in st.session_state and st.session_state["summary"]:
            st.markdown(st.session_state["summary"])
        else:
            st.info("No summary generated yet.")

    with tab2:
        st.subheader("Study Notes")
        if "note" in st.session_state and st.session_state["note"]:
            st.markdown(st.session_state["note"])

            # PDF Generation
            try:
                pdf = FPDF()
                pdf.add_page()

                font_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "DejaVuSans.ttf")
                if os.path.exists(font_file):
                    pdf.add_font("DejaVu", "", font_file)
                    pdf.set_font("DejaVu", "", 11)
                else:
                    pdf.set_font("Helvetica", "", 11)

                clean_note = st.session_state["note"]
                pdf.multi_cell(0, 8, clean_note)

                pdf_output = os.path.join(os.path.dirname(os.path.abspath(__file__)), "study_notes.pdf")
                pdf.output(pdf_output)

                with open(pdf_output, "rb") as f:
                    st.download_button(
                        label="⬇️ Download Study Notes as PDF",
                        data=f,
                        file_name="study_notes.pdf",
                        mime="application/pdf",
                        type="primary"
                    )
            except Exception as pdf_err:
                st.warning(f"Note: PDF generation encountered an issue ({pdf_err}), but your notes are displayed above.")
        else:
            st.info("No study notes generated yet.")

    with tab3:
        st.subheader("Raw Transcript")
        if "transcript" in st.session_state and st.session_state["transcript"]:
            st.text_area("Full Transcript Content", st.session_state["transcript"], height=350)
        else:
            st.info("Direct AI video processing used (transcript not separately extracted).")
