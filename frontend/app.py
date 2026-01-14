import streamlit as st
import requests

# 1. Page Configuration
st.set_page_config(
    page_title="Enterprise AI Engine",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 2. Get Backend URL from secrets.toml
try:
    backend_url = st.secrets["BACKEND_URL"]
except Exception:
    st.error("Missing BACKEND_URL in .streamlit/secrets.toml")
    st.stop()

# 3. Forced CSS Styles
st.markdown("""
    <style>
    .stApp { background-color: #0e1117; }
    .stTextInput > div > div > input {
        background-color: #1e2130 !important;
        color: white !important;
        border: 1px solid #3d4455 !important;
    }
    .result-card {
        background-color: #1e2130;
        padding: 20px;
        border-radius: 12px;
        border-left: 6px solid #007bff;
        margin-bottom: 15px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.3);
        color: white;
    }
    .metadata-tag {
        font-size: 0.75rem;
        color: #007bff;
        letter-spacing: 1px;
        font-weight: 700;
        margin-bottom: 8px;
    }
    .ai-answer-box {
        background-color: #262730;
        padding: 25px;
        border-radius: 10px;
        border: 1px solid #4a4a4a;
        margin-bottom: 15px;
        line-height: 1.7;
        font-size: 1.1rem;
        color: #f0f0f0;
    }
    .file-tag {
        background-color: #007bff22;
        border: 1px solid #007bff;
        padding: 2px 8px;
        border-radius: 5px;
        font-size: 0.8rem;
        margin: 2px;
        display: inline-block;
    }
    .about-section {
        background-color: #161b22;
        padding: 20px;
        border-radius: 10px;
        border: 1px solid #30363d;
        margin-top: 50px;
    }
    </style>
    """, unsafe_allow_html=True)

# 4. Sidebar - Knowledge Management & Inventory
with st.sidebar:
    st.title("🤖 AI Control")
    st.status("System Online", state="complete")
    
    st.markdown("---")
    st.header("📥 Add Knowledge")
    
    uploaded_file = st.file_uploader(
        "Upload Documents", 
        type=["txt", "pdf", "docx"],
        help="Supports text, PDF, and Microsoft Word formats."
    )
    
    if uploaded_file is not None:
        if st.button("Save to AI Memory", use_container_width=True):
            with st.spinner("Processing document..."):
                try:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    resp = requests.post(f"{backend_url}/upload-document", files=files)
                    
                    if resp.status_code == 200:
                        st.success(f"Learned: {uploaded_file.name}")
                        st.rerun()
                    else:
                        st.error(f"Error: {resp.json().get('detail', 'Upload failed')}")
                except Exception as e:
                    st.error(f"Error: {e}")

    st.markdown("---")
    st.header("📁 Memorized Files")
    try:
        files_resp = requests.get(f"{backend_url}/list-files")
        if files_resp.status_code == 200:
            file_list = files_resp.json()
            if file_list:
                for f in file_list:
                    st.markdown(f'<span class="file-tag">📄 {f}</span>', unsafe_allow_html=True)
            else:
                st.caption("No files in database yet.")
    except:
        st.caption("Unable to load file list.")

    st.markdown("---")
    st.header("⚙️ Database Tools")
    if st.button("🗑️ Clear All Knowledge", use_container_width=True):
        try:
            resp = requests.delete(f"{backend_url}/clear-database")
            if resp.status_code == 200:
                st.success("Database wiped clean!")
                st.rerun()
        except Exception as e:
            st.error(f"Error clearing DB: {e}")
    
    st.info(f"Backend: {backend_url}")

# 5. Main UI (RAG Search)
st.title("🧠 Enterprise AI Knowledge Engine")
st.markdown("<p style='color: #808495;'>Secure RAG Pipeline using Llama 3 & PGVector</p>", unsafe_allow_html=True)

query = st.text_input(
    label="Search Box",
    placeholder="Ask a question about your documents...",
    label_visibility="collapsed"
)

if query:
    with st.spinner("🤖 Consulting internal documents..."):
        try:
            response = requests.post(
                f"{backend_url}/ask-ai",
                json={"prompt": query}
            )
            
            if response.status_code == 200:
                data = response.json()
                answer = data.get("answer", "No answer generated.")
                sources = data.get("sources", [])

                # Professional Metrics Bar
                st.markdown("### 🤖 AI Response")
                m1, m2, m3 = st.columns(3)
                m1.metric("Context Chunks", len(sources))
                m2.metric("Retrieval", "Semantic")
                m3.metric("Brain", "Llama 3.3")

                # Display the AI's response
                st.markdown(f'<div class="ai-answer-box">{answer}</div>', unsafe_allow_html=True)

                # 🚀 NEW: Download Button for the AI response
                st.download_button(
                    label="📥 Download Answer as Text",
                    data=answer,
                    file_name=f"ai_response_{uploaded_file.name if uploaded_file else 'query'}.txt",
                    mime="text/plain",
                )

                # Display Sources in an Expander
                with st.expander("📚 View Supporting Context"):
                    if sources:
                        for source in set(sources): 
                            st.markdown(f"""
                                <div class="result-card">
                                    <div class="metadata-tag">SOURCE: {source}</div>
                                    <div class="content-text" style="color: #adb5bd; font-style: italic;">
                                        Relevant data retrieved and analyzed for accuracy.
                                    </div>
                                </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.write("No specific documents were referenced.")
            else:
                st.error(f"Backend Error: {response.json().get('detail', 'Unknown error')}")

        except Exception as e:
            st.error(f"Cannot connect to Backend: {e}")

# 🚀 NEW: About the Project Section
st.markdown("""
    <div class="about-section">
        <h4 style='color: #007bff; margin-top: 0;'>About this System</h4>
        <p style='font-size: 0.9rem; color: #adb5bd;'>
            This is a <b>Retrieval-Augmented Generation (RAG)</b> engine designed for enterprise privacy. 
            It processes documents by breaking them into 1200-character chunks with a 200-character sliding 
            overlap to maintain contextual integrity. Vectors are stored in a high-performance database 
            using <b>PGVector</b>, enabling sub-second semantic search.
        </p>
        <code style='color: #f0f0f0; background-color: transparent;'>Stack: FastAPI | Streamlit | PostgreSQL | Llama 3.3 (Groq LPUs)</code>
    </div>
    """, unsafe_allow_html=True)

st.markdown("---")
st.caption("Enterprise Knowledge Engine | Powered by PostgreSQL & LPUs")