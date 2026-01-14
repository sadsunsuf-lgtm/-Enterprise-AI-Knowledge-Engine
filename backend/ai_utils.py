from sentence_transformers import SentenceTransformer

# Load the model (this will download about 80MB on the first run)
model = SentenceTransformer('all-MiniLM-L6-v2')

def get_embedding(text: str):
    """Turns a string of text into a list of 384 numbers."""
    embedding = model.encode(text)
    return embedding.tolist()