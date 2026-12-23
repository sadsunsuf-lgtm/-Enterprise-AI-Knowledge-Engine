"""The API of the knowledge engine. Every route except /health needs the password."""
import hashlib
import hmac
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ai_utils import AnswerError, cited_numbers, get_embeddings, write_answer
from database import get_db, init_db
from documents import FileError, make_chunks
from models import Chunk, Document
from settings import MAX_FILE_MB, app_password


@asynccontextmanager
async def lifespan(_):
    app_password()  # Stop at once if there is no password
    init_db()
    yield


app = FastAPI(title="Enterprise AI Knowledge Engine", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)


def check_password(login: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not login or not hmac.compare_digest(login.credentials.encode(), app_password().encode()):
        raise HTTPException(401, "The password is not correct.")


protected = [Depends(check_password)]


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    sources: int = Field(default=5, ge=1, le=10)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/documents", dependencies=protected)
def list_documents(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Document.id, Document.name, func.count(Chunk.id).label("parts"))
        .outerjoin(Chunk).group_by(Document.id).order_by(func.lower(Document.name))
    )
    return [dict(row._mapping) for row in rows]


@app.post("/documents", dependencies=protected, status_code=201)
def upload_document(file: UploadFile = File(), db: Session = Depends(get_db)):
    """Saves a file. A new version of a file replaces the old one with the same name."""
    name = (file.filename or "").replace("\x00", "").strip()
    if not name or len(name) > 255:
        raise HTTPException(400, "The file name is missing or too long.")
    data = file.file.read(MAX_FILE_MB * 1024 * 1024 + 1)
    if len(data) > MAX_FILE_MB * 1024 * 1024:
        raise HTTPException(413, f"This file is too large. The limit is {MAX_FILE_MB} MB.")

    fingerprint = hashlib.sha256(data).hexdigest()
    same = db.scalar(select(Document).where(Document.fingerprint == fingerprint))
    if same:
        raise HTTPException(409, f"This file is already saved as {same.name}.")
    try:
        chunks = make_chunks(name, data)
    except FileError as error:
        raise HTTPException(400, str(error))

    vectors = get_embeddings([content for _, content in chunks])
    replaced = db.execute(delete(Document).where(Document.name == name)).rowcount > 0
    db.add(Document(name=name, fingerprint=fingerprint, chunks=[
        Chunk(page=page, content=content, embedding=vector)
        for (page, content), vector in zip(chunks, vectors, strict=True)
    ]))
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "This file was just uploaded by someone else.")
    return {"name": name, "parts": len(chunks), "replaced": replaced}


@app.delete("/documents/{document_id}", dependencies=protected)
def delete_document(document_id: int, db: Session = Depends(get_db)):
    deleted = db.execute(delete(Document).where(Document.id == document_id)).rowcount
    db.commit()
    if not deleted:
        raise HTTPException(404, "This file does not exist any more.")
    return {"deleted": deleted}


@app.delete("/documents", dependencies=protected)
def delete_all_documents(db: Session = Depends(get_db)):
    deleted = db.execute(delete(Document)).rowcount
    db.commit()
    return {"deleted": deleted}


@app.post("/ask", dependencies=protected)
def ask(query: Question, db: Session = Depends(get_db)):
    question = query.question.replace("\x00", "")
    vector = get_embeddings([question])[0]
    found = db.execute(
        select(Document.name, Chunk.page, Chunk.content)
        .join(Chunk.document).order_by(Chunk.embedding.cosine_distance(vector)).limit(query.sources)
    ).all()
    if not found:
        return {"answer": "There are no documents yet. Please upload one first.", "sources": []}
    db.rollback()  # Give the connection back while the AI writes

    try:
        answer = write_answer(question, [f"{row.name}\n{row.content}" for row in found])
    except AnswerError as error:
        raise HTTPException(502, str(error))
    cited = cited_numbers(answer)
    return {
        "answer": answer,
        "sources": [
            {"number": number, "name": row.name, "page": row.page, "text": row.content, "cited": number in cited}
            for number, row in enumerate(found, 1)
        ],
    }
