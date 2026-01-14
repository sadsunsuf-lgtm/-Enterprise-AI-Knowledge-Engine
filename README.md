# 🧠 Enterprise AI Knowledge Engine
**A High-Performance RAG (Retrieval-Augmented Generation) System for Private Data**

## 🚀 Project Overview
This is a secure, enterprise-grade AI solution designed to allow organizations to chat with their internal documentation. Unlike public AI models, this system uses a **Private Knowledge Base** to ensure responses are grounded in company-specific facts, reducing "hallucinations" and maintaining data sovereignty.

### ✨ Key Features
* **Multi-Format Ingestion:** Instant processing and text extraction from `.pdf`, `.docx`, and `.txt` files.
* **Sliding Window Chunking:** Implemented a recursive chunking strategy (1200 characters) with a **200-character overlap** to preserve semantic context at boundaries.
* **Semantic Search:** Uses vector embeddings to understand the meaning of queries, not just keywords, via PostgreSQL `pgvector`.
* **RAG Architecture:** Orchestrates a pipeline between PGVector and Llama 3.3 (via Groq) for high-speed, fact-grounded responses.
* **Professional Dashboard:** A modern, dark-themed Streamlit interface featuring response downloads and source attribution.

---

## 🏗️ Technical Architecture
The system is built on a modular **Full-Stack AI Architecture**:



1.  **Frontend:** Streamlit (Python) - Real-time dashboard for querying, document management, and performance metrics.
2.  **API Layer:** FastAPI - Asynchronous framework handling vector search logic and LLM orchestration.
3.  **Vector Database:** PostgreSQL with `pgvector` - Stores document chunks and high-dimensional embeddings (384-d).
4.  **Inference Engine:** Groq (Llama 3.3 70B) - Leverages LPU™ (Language Processing Unit) technology for near-instant inference.
5.  **Embedding Model:** `all-MiniLM-L6-v2` - Efficiently converts text into mathematical vectors for semantic mapping.

---

## 🛠️ Tech Stack
* **Languages:** Python 3.11+
* **Backend:** FastAPI, SQLAlchemy, Pydantic v2
* **Database:** PostgreSQL, PGVector
* **AI/ML:** Groq SDK, Sentence-Transformers, PyPDF2, python-docx
* **Frontend:** Streamlit, CSS3/HTML5
* **DevOps:** Dotenv, Uvicorn, Streamlit Secrets

---

## 📈 Engineering Highlights
* **Context Preservation:** Solved the "chunk-split" problem by implementing overlapping windows, ensuring the AI maintains context for data split across sections.
* **Inference Speed:** Optimized for speed using Groq's Llama 3.1/3.3 models, achieving sub-second response times even with complex corporate context.
* **Scalability:** The PostgreSQL backend is tuned for HNSW or IVFFlat indexing (via pgvector), designed to handle thousands of document chunks with sub-second retrieval.

---

## 📊 Business Impact
* **Eliminated Information Silos:** Centralizes fragmented company knowledge into a single, searchable AI interface.
* **Reduced Hallucinations:** By using RAG, the AI is restricted to answering based only on uploaded documentation, ensuring high-stakes reliability.
* **Auditability:** Every response includes "Source Attribution," allowing users to verify which document the AI used to generate its answer.

---

## 🔒 Security & Privacy
* **Secrets Management:** Implements `python-dotenv` for local development and Streamlit Secrets for cloud deployment.
* **Data Isolation:** All vectorized data remains within the private PostgreSQL instance, ensuring proprietary data never trains public models.