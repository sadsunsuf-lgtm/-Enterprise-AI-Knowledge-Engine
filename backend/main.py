import os
import io
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from groq import Groq
from PyPDF2 import PdfReader
from docx import Document as DocxDocument

# Local file imports
from database import get_db, engine
import models
from ai_utils import get_embedding

# 1. Load Secrets and Configuration
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    print("❌ ERROR: GROQ_API_KEY not found in .env file")

client = Groq(api_key=GROQ_API_KEY)

# 2. Initialize FastAPI App
app = FastAPI(title="Enterprise AI Knowledge Engine")

# 3. Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Initialize Database Tables
models.Base.metadata.create_all(bind=engine)

# 5. Pydantic Models
class DocumentQuery(BaseModel):
    prompt: str = Field(..., min_length=3)
    top_k: Optional[int] = Field(default=3, ge=1, le=10)

# 6. Helper Functions

def extract_text(file_extension: str, file_bytes: bytes) -> str:
    text = ""
    try:
        if file_extension == ".txt":
            text = file_bytes.decode("utf-8")
        elif file_extension == ".pdf":
            pdf_reader = PdfReader(io.BytesIO(file_bytes))
            for page in pdf_reader.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
        elif file_extension == ".docx":
            doc = DocxDocument(io.BytesIO(file_bytes))
            for para in doc.paragraphs:
                text += para.text + "\n"
    except Exception as e:
        print(f"Extraction error: {e}")
    return text

def chunk_text_with_overlap(text: str, chunk_size: int = 1200, overlap: int = 200) -> List[str]:
    """
    Splits text into overlapping parts. 
    chunk_size: Total characters per chunk.
    overlap: How many characters to repeat from the previous chunk.
    """
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        # Move the start pointer forward by (size - overlap)
        start += (chunk_size - overlap)
        
        # Prevent infinite loop if overlap is larger than size
        if chunk_size <= overlap:
            break
            
    return chunks

# 7. API Routes

@app.get("/")
def read_root():
    return {"status": "Database is up, API is ready"}

@app.post("/upload-document")
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in [".txt", ".pdf", ".docx"]:
            raise HTTPException(status_code=400, detail="Unsupported file format")

        file_bytes = await file.read()
        full_text = extract_text(file_ext, file_bytes)

        if not full_text.strip():
            raise HTTPException(status_code=400, detail="File is empty or could not be read")

        # 🚀 NEW: Create overlapping chunks
        # Size 1200 characters with 200 characters of context from the previous part
        chunks = chunk_text_with_overlap(full_text, chunk_size=1200, overlap=200)

        for i, chunk_content in enumerate(chunks):
            # Generate embedding for this specific chunk
            vector = get_embedding(chunk_content)
            
            new_chunk = models.KnowledgeChunk(
                content=chunk_content,
                metadata_info=f"{file.filename} (Part {i+1})",
                embedding=vector
            )
            db.add(new_chunk)
        
        db.commit()
        return {"status": "success", "filename": file.filename, "chunks_created": len(chunks)}
        
    except Exception as e:
        db.rollback()
        print(f"Upload Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ask-ai")
def ask_ai(query: DocumentQuery, db: Session = Depends(get_db)):
    try:
        # 1. Vector Search
        query_vector = get_embedding(query.prompt)
        results = db.query(models.KnowledgeChunk).order_by(
            models.KnowledgeChunk.embedding.cosine_distance(query_vector)
        ).limit(query.top_k).all()
        
        if not results:
            return {"answer": "I couldn't find any information in the database to answer that.", "sources": []}

        # 2. Prepare Context (Now with much smaller, more accurate chunks)
        context = "\n---\n".join([r.content for r in results])
        
        system_prompt = f"""
        You are a professional corporate AI assistant. 
        Use the following retrieved context to answer the user's question accurately.
        If the answer isn't in the context, politely say you don't have that information.
        
        CONTEXT:
        {context}
        """
        
        # 3. AI Generation with Error Catching
        try:
            completion = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query.prompt}
                ]
            )
        except Exception as groq_err:
            print(f"Groq API Error: {groq_err}")
            raise HTTPException(status_code=502, detail=f"AI Provider Error: {str(groq_err)}")
        
        return {
            "answer": completion.choices[0].message.content,
            "sources": [r.metadata_info for r in results]
        }
    except HTTPException as he:
        raise he
    except Exception as e:
        print(f"System Error: {e}")
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

@app.get("/list-files")
def list_files(db: Session = Depends(get_db)):
    # Get distinct filenames (stripping the "Part X" we added)
    raw_files = db.query(models.KnowledgeChunk.metadata_info).distinct().all()
    # Clean up names for the UI
    unique_files = set([f[0].split(" (Part")[0] for f in raw_files])
    return list(unique_files)

@app.delete("/clear-database")
def clear_database(db: Session = Depends(get_db)):
    try:
        db.query(models.KnowledgeChunk).delete()
        db.commit()
        return {"status": "success", "message": "Database cleared!"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))