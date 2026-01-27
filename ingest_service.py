import os
import sys
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.core import VectorStoreIndex, StorageContext, SimpleDirectoryReader, Settings
from llama_index.embeddings.gemini import GeminiEmbedding

load_dotenv()

# Configuration
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
INDEX_NAME = "hr-bot"
DATA_DIR = "./data"

def rebuild_index():
    """
    Clears the Pinecone index, re-reads data, and builds a new LlamaIndex.
    Returns the new index object.
    """
    print("🚀 Starting Admin Ingestion...")

    # 1. Setup Models (Ensure consistency with main.py)
    Settings.embed_model = GeminiEmbedding(
        model_name="models/text-embedding-004", 
        api_key=GEMINI_API_KEY
    )

    # 2. Connect to Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
    # Ensure Index Exists
    existing_indexes = [index.name for index in pc.list_indexes()]
    if INDEX_NAME not in existing_indexes:
        pc.create_index(
            name=INDEX_NAME,
            dimension=768, 
            metric="cosine",
            spec=ServerlessSpec(cloud='aws', region='us-east-1')
        )
    
    pinecone_index = pc.Index(INDEX_NAME)

    # 3. Clear Old Data
    try:
        stats = pinecone_index.describe_index_stats()
        if stats.get('total_vector_count', 0) > 0:
            print("🗑️ Clearing old index data...")
            pinecone_index.delete(delete_all=True)
    except Exception as e:
        print(f"⚠️ Warning during delete: {e}")

    # 4. Load Data & Build Index
    print("📂 Reading and indexing files...")
    documents = SimpleDirectoryReader(DATA_DIR, recursive=True).load_data()
    
    if not documents:
        raise ValueError("No documents found in ./data folder")

    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    # This handles embedding generation and upserting automatically
    index = VectorStoreIndex.from_documents(
        documents, 
        storage_context=storage_context,
        show_progress=True
    )
    
    print("✅ Ingestion complete.")
    return index