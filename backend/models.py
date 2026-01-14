from sqlalchemy import Column, Integer, String, Text, DateTime
from pgvector.sqlalchemy import Vector
from datetime import datetime
from database import Base

class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id = Column(Integer, primary_key=True, index=True)
    content = Column(Text, nullable=False)
    metadata_info = Column(String)
    # 384 dimensions for the local 'all-MiniLM-L6-v2' model
    embedding = Column(Vector(384)) 
    created_at = Column(DateTime, default=datetime.utcnow)