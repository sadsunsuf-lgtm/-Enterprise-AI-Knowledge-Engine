import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

load_dotenv()

# The URL for Docker networking using your password '1234'
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://sana_admin:1234@db:5432/knowledge_base"
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# NEW: This function enables the vector extension in Postgres
def init_db():
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
        print("✅ Vector extension enabled!")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()