import streamlit as st
import os
import random
from langchain_groq import ChatGroq
from dotenv import load_dotenv
from datetime import datetime

# Import refactored modules
from tools.web_search import search_web, WebSearchError
from tools.report_generator import generate_report, ReportGenerationError
from tools.pdf_reader import read_pdf, PDFExtractionError
from memory.sessions import SessionManager
from memory.history import get_chat_history, write_chat_history, add_chat_entry, migrate_old_history
from vectorstore.manager import create_vector_store_from_pdfs, load_vector_store, save_vector_store, get_chunk_count
from memory.exporter import generate_session_markdown, export_session_to_pdf, export_session_to_zip
from prompts import CHAT_PROMPT, HYBRID_SEARCH_PROMPT, WEB_SEARCH_PROMPT

# Load environment variables
load_dotenv()

# Initialize session manager
session_mgr = SessionManager()

# Migrate legacy history if exists
migrate_old_history(session_mgr)

# Ensure data/reports directory exists
REPORTS_DIR = os.path.join("data", "reports")
os.makedirs(REPORTS_DIR, exist_ok=True)

# Small helpers for personality — rotating copy so the app feels alive
THINKING_LINES = [
    "🌿 Chewing on that thought...",
    "🔎 Cross-referencing everything I've got...",
    "☕ Give me a second, brewing an answer...",
    "🧩 Piecing the context together...",
]
PDF_SEARCH_LINES = [
    "📄 Flipping through your documents...",
    "🗂️ Digging through the archive...",
    "🔬 Scanning the fine print...",
]
WEB_SEARCH_LINES = [
    "🌐 Scouting the web for fresh intel...",
    "🛰️ Pinging the internet...",
    "🚀 Off to fetch the latest info...",
]
REPORT_LINES = [
    "📝 Drafting a proper research report...",
    "📚 Assembling your findings into something readable...",
    "🖋️ Writing this up properly, hang tight...",
]

WELCOME_TIPS = [
    "💡 Tip: Switch to **Hybrid Search** to blend your PDFs with live web results.",
    "💡 Tip: Turn on **Research Mode** for a structured report instead of a quick chat reply.",
    "💡 Tip: You can rename or spin up new sessions from the sidebar — one per project works great.",
    "💡 Tip: Everything here is saved automatically, so you can pick up right where you left off.",
]

# Streamlit Page Config
st.set_page_config(
    page_title="DocMind - AI Research Assistant",
    page_icon="📚",
    layout="wide"
)

# Custom Premium Styling
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', 'Outfit', sans-serif;
}

/* Elegant animated header */
.title-header {
    background: linear-gradient(120deg, #0f5132 0%, #0d9488 50%, #14b8a6 100%);
    background-size: 200% 200%;
    animation: gradientShift 8s ease infinite;
    padding: 26px 28px;
    border-radius: 14px;
    color: white;
    font-weight: bold;
    margin-bottom: 22px;
    box-shadow: 0px 6px 20px rgba(13, 148, 136, 0.35);
}

@keyframes gradientShift {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

/* Source badge styles */
.source-tag {
    display: inline-block;
    padding: 3px 8px;
    border-radius: 15px;
    font-size: 11px;
    font-weight: 500;
    margin-right: 5px;
    margin-bottom: 5px;
    background-color: #f0f4f8;
    color: #2b6cb0;
    border: 1px solid #bee3f8;
}

/* Mode pill in sidebar */
.mode-pill {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    background: linear-gradient(135deg, #14b8a6, #0d9488);
    color: white;
}

/* Welcome card */
.welcome-card {
    background: linear-gradient(135deg, rgba(20,184,166,0.10), rgba(13,148,136,0.10));
    border: 1px solid rgba(94, 234, 212, 0.25);
    border-radius: 14px;
    padding: 22px 24px;
    margin-bottom: 18px;
}

/* Buttons with a little more life */
div.stButton > button {
    transition: transform 0.15s ease, box-shadow 0.15s ease;
    border-radius: 8px !important;
}
div.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0px 4px 12px rgba(0,0,0,0.15);
}

/* Sidebar Customization */
[data-testid="stSidebar"] {
    border-right: 1px solid rgba(255,255,255,0.08);
}

/* Stats card hover */
.stats-card {
    transition: box-shadow 0.2s ease;
}
.stats-card:hover {
    box-shadow: 0px 4px 14px rgba(0,0,0,0.18);
}
</style>
""", unsafe_allow_html=True)

# Title Block
st.markdown("""
<div class="title-header">
    <h1 style='color: white; margin: 0; padding: 0;'>DocMind</h1>
    <p style='color: #d1d5db; margin: 6px 0 0 0; font-size: 14px;'>
        Your tireless research sidekick — reads your PDFs, scours the web, and never asks for a coffee break ☕
    </p>
</div>
""", unsafe_allow_html=True)

# Check API keys on startup and warn user in a friendly manner
missing_keys = []
if not os.getenv("GROQ_API_KEY"):
    missing_keys.append("GROQ_API_KEY (for Chat)")
if not os.getenv("GOOGLE_API_KEY"):
    missing_keys.append("GOOGLE_API_KEY (for Reports)")
if not os.getenv("TAVILY_API_KEY"):
    missing_keys.append("TAVILY_API_KEY (for Web Search)")

if missing_keys:
    st.warning(f"⚠️ **Almost there!** A few API keys are missing before I'm fully operational: **{', '.join(missing_keys)}**. Pop them into your `.env` file and I'll be good to go.")

# LLM Setup
groq_api_key = os.getenv("GROQ_API_KEY")
llm = None
if groq_api_key:
    llm = ChatGroq(
        groq_api_key=groq_api_key,
        model="llama-3.3-70b-versatile",
        temperature=0
    )

# Answer Generation Function
def answer_question(question, vector_store, history, mode="Chat with PDFs", research_mode=False):
    context = ""
    sources = []

    # 1. Retrieve from PDFs if applicable (with detailed metadata layout)
    if mode in ["Chat with PDFs", "Hybrid Search"] and vector_store is not None:
        try:
            retriever = vector_store.as_retriever(
                search_kwargs={"k": 5}
            )
            docs = retriever.invoke(question)
            
            # Display rich retrieval display if docs were found
            if docs:
                with st.expander("🔍 Here's what I found in your documents", expanded=False):
                    for i, doc in enumerate(docs):
                        src = doc.metadata.get("source", "Uploaded PDF")
                        page = doc.metadata.get("page", "N/A")
                        st.markdown(f"""
                        <div style="background-color: rgba(255, 255, 255, 0.02); padding: 12px; border-radius: 6px; border-left: 3px solid #14b8a6; margin-bottom: 12px; border-bottom: 1px solid rgba(255,255,255,0.05); border-right: 1px solid rgba(255,255,255,0.05); border-top: 1px solid rgba(255,255,255,0.05);">
                            <div style="font-size: 12px; margin-bottom: 6px; color: #a1a1aa;">
                                📄 <b>File:</b> <span style="color: #2dd4bf;">{src}</span> &nbsp;&nbsp;|&nbsp;&nbsp; 📑 <b>Page:</b> <span style="color: #f472b6;">{page}</span>
                            </div>
                            <div style="font-size: 13.5px; font-style: italic; color: #e4e4e7; line-height: 1.5;">
                                "{doc.page_content}"
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                context += "\n".join([doc.page_content for doc in docs])
                for doc in docs:
                    src = doc.metadata.get("source")
                    if src and src not in sources:
                        sources.append(src)
            else:
                st.info("ℹ️ Came up empty-handed in your PDFs for this one — might be worth rephrasing, or the answer may live elsewhere.")
        except Exception as e:
            st.warning(f"⚠️ Vector search hit a snag: {str(e)}")

    # 2. Retrieve from Web Search if applicable (separate from PDF retrieval)
    if mode in ["Web Search", "Hybrid Search"]:
        try:
            web_results = search_web(question)
            web_docs = web_results.get("results", []) if isinstance(web_results, dict) else web_results
            web_context = "\n".join([r.get("content", "") for r in web_docs if isinstance(r, dict)])
            
            if web_docs:
                with st.expander("🌐 Here's what the web turned up", expanded=False):
                    for i, r in enumerate(web_docs):
                        if isinstance(r, dict):
                            title = r.get("title", "Web Page")
                            url = r.get("url", "")
                            content = r.get("content", "")
                            st.markdown(f"""
                            <div style="background-color: rgba(255, 255, 255, 0.02); padding: 12px; border-radius: 6px; border-left: 3px solid #10b981; margin-bottom: 12px; border-bottom: 1px solid rgba(255,255,255,0.05); border-right: 1px solid rgba(255,255,255,0.05); border-top: 1px solid rgba(255,255,255,0.05);">
                                <div style="font-size: 12px; margin-bottom: 6px;">
                                    🌐 <b>Source:</b> <a href="{url}" target="_blank" style="color: #34d399; text-decoration: none; font-weight: bold;">{title}</a>
                                </div>
                                <div style="font-size: 13.5px; font-style: italic; color: #e4e4e7; line-height: 1.5;">
                                    "{content}"
                                </div>
                            </div>
                            """, unsafe_allow_html=True)
            
            context += ("\n" if context else "") + web_context
            for r in web_docs:
                if isinstance(r, dict) and r.get("url") and r.get("url") not in sources:
                    sources.append(r.get("url"))
        except WebSearchError as e:
            st.warning(f"⚠️ Web search didn't cooperate: {str(e)}")
        except Exception as e:
            st.warning(f"⚠️ Web search hit an unexpected snag: {str(e)}")

    # 3. Generate Answer or Report
    if research_mode:
        try:
            report = generate_report(f"Question: {question}\n\nContext:\n{context}")
            return report, sources
        except ReportGenerationError as e:
            raise RuntimeError(f"Report Generation Failed: {str(e)}")

    # Ensure Groq LLM is configured
    if not llm:
        raise RuntimeError("Groq LLM is not configured. Please add a valid GROQ_API_KEY in your .env file.")

    # Determine prompt template based on search mode (Better Prompt Engineering)
    if mode == "Chat with PDFs":
        prompt_template = CHAT_PROMPT
    elif mode == "Hybrid Search":
        prompt_template = HYBRID_SEARCH_PROMPT
    elif mode == "Web Search":
        prompt_template = WEB_SEARCH_PROMPT
    else:
        prompt_template = CHAT_PROMPT

    # Format the prompt
    final_prompt = prompt_template.format(
        context=context or "No search context retrieved.",
        question=question,
        history=history or "No previous conversation history."
    )

    try:
        response = llm.invoke(final_prompt)
        return response.content, sources
    except Exception as e:
        err_msg = str(e)
        if "api_key" in err_msg.lower() or "unauthorized" in err_msg.lower() or "invalid" in err_msg.lower():
            raise RuntimeError("Groq API Key is invalid or unauthorized. Please verify GROQ_API_KEY configuration.")
        raise RuntimeError(f"Chat service error: {err_msg}")

# Initialize Session State Variables
if "active_session_id" not in st.session_state:
    st.session_state.active_session_id = session_mgr.get_active_session_id()

if "vector_store" not in st.session_state:
    st.session_state.vector_store = None

# Reload vector store if active session changed
if "current_session_id" not in st.session_state or st.session_state.current_session_id != st.session_state.active_session_id:
    st.session_state.current_session_id = st.session_state.active_session_id
    st.session_state.vector_store = load_vector_store(st.session_state.active_session_id)

# Fetch sessions list
sessions = session_mgr.get_all_sessions()
session_names = {s["name"]: s["id"] for s in sessions}
active_session = next((s for s in sessions if s["id"] == st.session_state.active_session_id), None)
active_session_name = active_session["name"] if active_session else "Default Research Session"

# Sidebar Layout
with st.sidebar:
    st.markdown("### 📁 Session Workspace")
    
    selected_session_name = st.selectbox(
        "Active Session",
        options=list(session_names.keys()),
        index=list(session_names.keys()).index(active_session_name) if active_session_name in session_names else 0,
        label_visibility="collapsed"
    )
    
    new_session_id = session_names.get(selected_session_name)
    if new_session_id and new_session_id != st.session_state.active_session_id:
        st.session_state.active_session_id = new_session_id
        st.rerun()
        
    with st.expander("🛠️ Session Actions"):
        new_sess_name = st.text_input("New Session Name", placeholder="E.g., Deep Learning Research")
        if st.button("➕ Create Session", use_container_width=True):
            if new_sess_name.strip():
                with st.spinner("Setting up your new workspace..."):
                    new_id = session_mgr.create_session(new_sess_name.strip())
                    st.session_state.active_session_id = new_id
                    st.success(f"✨ '{new_sess_name}' is ready — fresh slate!")
                    st.rerun()
            else:
                st.warning("Give your session a name first 🙂")
                
        rename_name = st.text_input("Rename Current Session", value=active_session_name)
        if st.button("✏️ Rename Current Session", use_container_width=True):
            if rename_name.strip():
                with st.spinner("Renaming..."):
                    session_mgr.rename_session(st.session_state.active_session_id, rename_name.strip())
                    st.success("✅ Done — new name saved.")
                    st.rerun()
            else:
                st.warning("Name cannot be empty.")
                
        if st.button("🗑️ Delete Current Session", use_container_width=True, type="secondary"):
            if len(sessions) > 1:
                with st.spinner("Cleaning up..."):
                    session_mgr.delete_session(st.session_state.active_session_id)
                    st.session_state.active_session_id = session_mgr.get_active_session_id()
                    st.success("🗑️ Session removed.")
                    st.rerun()
            else:
                st.error("You need to keep at least one session around.")

    # 📥 EXPORT RESEARCH SESSION
    with st.expander("📥 Export Research Session"):
        st.caption("Take your research with you — pick a format below.")
        indexed_pdfs = session_mgr.get_session_pdfs(st.session_state.active_session_id)
        
        # 1. Export as Markdown
        md_data = generate_session_markdown(st.session_state.active_session_id, active_session_name, indexed_pdfs)
        st.download_button(
            label="📄 Export to Markdown (.md)",
            data=md_data,
            file_name=f"session_{active_session_name.replace(' ', '_')}.md",
            mime="text/markdown",
            use_container_width=True
        )
        
        # 2. Export as PDF
        try:
            pdf_data = export_session_to_pdf(st.session_state.active_session_id, active_session_name, indexed_pdfs)
            st.download_button(
                label="📕 Export to PDF (.pdf)",
                data=pdf_data,
                file_name=f"session_{active_session_name.replace(' ', '_')}.pdf",
                mime="application/pdf",
                use_container_width=True
            )
        except Exception as e:
            st.error(f"Couldn't load the PDF exporter: {e}")
            
        # 3. Export as ZIP Archive
        try:
            zip_data = export_session_to_zip(st.session_state.active_session_id, active_session_name, indexed_pdfs)
            st.download_button(
                label="📦 Export to ZIP Archive (.zip)",
                data=zip_data,
                file_name=f"session_{active_session_name.replace(' ', '_')}.zip",
                mime="application/zip",
                use_container_width=True
            )
        except Exception as e:
            st.error(f"Couldn't load the ZIP exporter: {e}")

    st.divider()

    st.markdown("### ⚙️ Search Configuration")
    mode = st.radio("Search Mode", ["Chat with PDFs", "Web Search", "Hybrid Search", "View Memory"])
    research_mode = st.checkbox("Research Mode (Gemini Report)", help="Generates a structured research report instead of a regular chat response.")
    
    st.divider()

    # Document upload & list of indexed documents
    uploaded_files = None
    process_btn = False
    
    if mode in ["Chat with PDFs", "Hybrid Search"]:
        st.markdown("### 📥 Document Upload")
        uploaded_files = st.file_uploader(
            "Upload PDFs",
            accept_multiple_files=True,
            type=["pdf"],
            label_visibility="collapsed"
        )
        process_btn = st.button("⚡ Process & Index PDFs", use_container_width=True)
        
        # Display indexed PDFs in active session
        indexed_pdfs = session_mgr.get_session_pdfs(st.session_state.active_session_id)
        if indexed_pdfs:
            st.markdown("**📚 Indexed in this session:**")
            for pdf_name in indexed_pdfs:
                st.markdown(f"- 📄 {pdf_name}")
            st.divider()
        else:
            st.info("ℹ️ No PDFs yet — drop one above and hit **Process & Index** to get started.")
            st.divider()

    # Actions & Statistics
    clear_btn = st.button("🗑️ Clear Chat History", use_container_width=True, type="secondary")
    
    # 📊 STATISTICS DASHBOARD
    st.divider()
    st.markdown("### 📊 Session Statistics")
    
    # Calculate stats
    pdf_count = len(session_mgr.get_session_pdfs(st.session_state.active_session_id))
    chunk_count = get_chunk_count(st.session_state.vector_store)
    chat_history = get_chat_history(st.session_state.active_session_id)
    total_messages = len(chat_history) * 2
    
    vector_status_label = "🟢 Active" if st.session_state.vector_store is not None else "🔴 Empty / Not Indexed"
    
    st.markdown(f"""
    <div class="stats-card" style="background-color: rgba(255, 255, 255, 0.05); padding: 12px; border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.08); line-height: 1.6;">
        <div style="font-size: 13px;">📁 <b>Active Session:</b> <span style="color: #2dd4bf; float: right;">{active_session_name}</span></div>
        <div style="font-size: 13px;">🔍 <b>Search Mode:</b> <span style="color: #34d399; float: right;">{mode}</span></div>
        <div style="font-size: 13px;">📄 <b>Uploaded PDFs:</b> <span style="color: #fbbf24; float: right;">{pdf_count}</span></div>
        <div style="font-size: 13px;">🧩 <b>Text Chunks:</b> <span style="color: #a78bfa; float: right;">{chunk_count}</span></div>
        <div style="font-size: 13px;">💬 <b>Total Messages:</b> <span style="color: #f472b6; float: right;">{total_messages}</span></div>
        <div style="font-size: 13px;">⚡ <b>Vector Store:</b> <span style="float: right;">{vector_status_label}</span></div>
    </div>
    """, unsafe_allow_html=True)

    st.caption("Built by you — DocMind just does the legwork.")

# Handle Actions
if clear_btn:
    with st.spinner("Sweeping the slate clean..."):
        write_chat_history(st.session_state.active_session_id, [])
        st.success("🧹 All clear — chat history wiped for this session!")
        st.rerun()

if process_btn:
    if uploaded_files:
        with st.spinner("Reading through your PDFs and building the search index..."):
            try:
                vector_store = create_vector_store_from_pdfs(uploaded_files)
                save_vector_store(vector_store, st.session_state.active_session_id)
                st.session_state.vector_store = vector_store
                
                for f in uploaded_files:
                    session_mgr.add_uploaded_pdf(st.session_state.active_session_id, f.name)
                    
                st.success("✅ Indexed and ready — ask away!")
                st.rerun()
            except ValueError as e:
                st.error(f"❌ Processing Error: {str(e)}")
            except Exception as e:
                st.error(f"❌ Indexing Error: {str(e)}")
    else:
        st.warning("Add at least one PDF before hitting index 🙂")

# Mode Execution
if mode == "View Memory":
    st.subheader("📝 Saved Session Reports")
    chat_history = get_chat_history(st.session_state.active_session_id)
    reports = [entry for entry in chat_history if entry.get("is_report")]
    
    if not reports:
        st.markdown("""
        <div class="welcome-card">
            <b>📭 Nothing here yet.</b><br/>
            Turn on <b>Research Mode</b> and ask a question — your generated reports will show up here for safekeeping.
        </div>
        """, unsafe_allow_html=True)
    else:
        for idx, item in enumerate(reversed(reports)):
            with st.expander(f"📄 Report {idx+1}: {item['question']}"):
                st.markdown(item["response"])
                
                # Check if report was saved as physical file
                filename = f"report_{item.get('timestamp', '').replace(':', '').replace('-', '')[:15]}.md"
                st.download_button(
                    label="⬇️ Download Report",
                    data=item["response"],
                    file_name=filename,
                    mime="text/markdown",
                    key=f"view_mem_dl_{idx}"
                )
else:
    # Display Persistent Chat History
    chat_history = get_chat_history(st.session_state.active_session_id)

    if not chat_history:
        tip = random.choice(WELCOME_TIPS)
        st.markdown(f"""
        <div class="welcome-card">
            <h3 style="margin-top:0;">👋 Hey, I'm DocMind!</h3>
            <p style="margin-bottom: 6px;">
                Upload some PDFs and I'll dig through them for answers, or switch to <b>Web Search</b>
                if you'd rather I go hunting online. <b>Hybrid Search</b> does both at once.
            </p>
            <p style="margin-bottom:0; color:#94a3b8; font-size: 13px;">{tip}</p>
        </div>
        """, unsafe_allow_html=True)
    
    for idx, entry in enumerate(chat_history):
        with st.chat_message("user"):
            st.markdown(entry["question"])
            st.caption(f"Mode: {entry['search_mode']} | {entry.get('timestamp', '')[:16].replace('T', ' ')}")
            
        with st.chat_message("assistant"):
            st.markdown(entry["response"])
            
            if entry.get("sources"):
                st.markdown("**📚 Where this came from:**")
                unique_srcs = sorted(list(set(entry["sources"])))
                for src in unique_srcs:
                    if src.startswith("http"):
                        st.markdown(f"- 🌐 [{src}]({src})")
                    else:
                        st.markdown(f"- 📄 {src}")
                        
            if entry.get("is_report"):
                filename = f"report_{entry.get('timestamp', '').replace(':', '').replace('-', '')[:15]}.md"
                st.download_button(
                    label="⬇️ Download Report",
                    data=entry["response"],
                    file_name=filename,
                    mime="text/markdown",
                    key=f"chat_dl_{idx}"
                )

    # Use history in prompt (keep last 3 interactions to prevent token overflow)
    recent_history = chat_history[-3:]
    history_lines = []
    for entry in recent_history:
        history_lines.append(f"user: {entry['question']}")
        history_lines.append(f"assistant: {entry['response']}")
    history = "\n".join(history_lines)

    # User Input
    question = st.chat_input("Ask a question, request a comparison, or prompt a research report...")
    
    if question:
        if mode in ["Chat with PDFs", "Hybrid Search"] and st.session_state.vector_store is None:
            st.warning("📎 Index your PDFs first — I need something to read before I can answer from them!")
        else:
            # Pick a spinner message with a little personality, based on what's happening
            if research_mode:
                spinner_msg = random.choice(REPORT_LINES)
            elif mode == "Web Search":
                spinner_msg = random.choice(WEB_SEARCH_LINES)
            elif mode in ["Chat with PDFs", "Hybrid Search"]:
                spinner_msg = random.choice(PDF_SEARCH_LINES)
            else:
                spinner_msg = random.choice(THINKING_LINES)

            with st.spinner(spinner_msg):
                try:
                    answer, sources = answer_question(
                        question,
                        st.session_state.vector_store,
                        history,
                        mode=mode,
                        research_mode=research_mode
                    )
                    
                    # Append to persistent session history
                    add_chat_entry(
                        session_id=st.session_state.active_session_id,
                        search_mode=mode,
                        question=question,
                        response=answer,
                        sources=sources,
                        is_report=research_mode
                    )
                    
                    # If research_mode is enabled, save report file to data/reports/
                    if research_mode:
                        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
                        clean_session_name = "".join([c if c.isalnum() else "_" for c in active_session_name]).strip("_")
                        report_file_name = f"report_{timestamp_str}_{clean_session_name}.md"
                        report_path = os.path.join(REPORTS_DIR, report_file_name)
                        try:
                            with open(report_path, "w", encoding="utf-8") as rf:
                                rf.write(answer)
                        except Exception as e:
                            print(f"Error saving report file: {e}")
                    
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Something went wrong on my end: {str(e)}")