# ingest.py
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from pinecone import Pinecone
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.core import VectorStoreIndex, StorageContext, SimpleDirectoryReader, Settings
from llama_index.embeddings.gemini import GeminiEmbedding
from llama_parse import LlamaParse
from pinecone import Pinecone, ServerlessSpec


# 1. Load Settings
load_dotenv()
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY")
INDEX_NAME = "hr-bot"
DATA_DIR = "./data"

def ingest():
    print("🚀 Starting Update Process...")
    
    # Setup Embedding Model
    embed_model = GeminiEmbedding(
        model_name="models/text-embedding-004", 
        api_key=GEMINI_API_KEY
    )
    Settings.embed_model = embed_model  # Ensure the embedding model is set globally
    print(f"🔧 Embedding Model: {Settings.embed_model}")

    # Debugging: Test embedding generation
    sample_text = "This is a test text for embedding generation."
    try:
        test_embedding = embed_model.get_text_embedding(sample_text)
        print(f"✅ Test Embedding: {test_embedding[:5]}... (truncated)")
        print(f"🔍 Embedding dimension: {len(test_embedding)}")
    except Exception as e:
        print(f"❌ Failed to generate test embedding: {e}")
        sys.exit(1)

    # Connect to Pinecone
    # Connect to Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    print(f"🔍 Verifying Pinecone index: {INDEX_NAME}")

    # Get list of existing indexes
    existing_indexes = [index.name for index in pc.list_indexes()]

    if INDEX_NAME not in existing_indexes:
        print(f"🔧 Creating Pinecone index: {INDEX_NAME}")
        from pinecone import ServerlessSpec
        
        pc.create_index(
            name=INDEX_NAME,
            dimension=len(test_embedding),  # 768 for text-embedding-004
            metric="cosine",
            spec=ServerlessSpec(
                cloud='aws',  # or 'gcp', 'azure'
                region='us-east-1'  # choose your region
            )
        )
        print(f"✅ Pinecone index '{INDEX_NAME}' created.")
    else:
        print(f"✅ Pinecone index '{INDEX_NAME}' exists.")

    # Connect to the index (whether it was just created or already existed)
    pinecone_index = pc.Index(INDEX_NAME)

    # Clear Old Data
    print("🗑️  Checking index data...")
    stats = pinecone_index.describe_index_stats()
    print(f"📊 Current vector count: {stats.get('total_vector_count', 0)}")

    if stats.get('total_vector_count', 0) > 0:
        print("🗑️  Clearing old index data...")
        try:
            pinecone_index.delete(delete_all=True, namespace="")
            print("✨ Index cleared.")
        except Exception as e:
            print(f"⚠️  Warning during delete: {e}")
    else:
        print("✨ Index is already empty.")


    # Read Markdown Files
    print(f"📂 Reading Markdown files from {DATA_DIR} ...")
    if not os.path.exists(DATA_DIR):
        print(f"❌ ERROR: {DATA_DIR} directory not found!")
        sys.exit(1)
    
    documents = []
    data_dir = Path(DATA_DIR)
    md_files = list(data_dir.rglob("*.md"))
    print(f"\n📘 Found {len(md_files)} Markdown files")
    for md_file in md_files:
        print(f"   Loading: {md_file.name}")
        docs = SimpleDirectoryReader(input_files=[str(md_file)]).load_data()
        documents.extend(docs)
        print(f"   ✓ Extracted {len(docs)} chunks from {md_file.name}")
    
    # Generate embeddings for each document chunk
    for doc in documents:
        try:
            doc.embedding = embed_model.get_text_embedding(doc.text)
            print(f"✅ Generated embedding for chunk: {doc.text[:50]}...")
        except Exception as e:
            print(f"❌ Failed to generate embedding for chunk: {e}")
    
    # Explicitly upsert embeddings to Pinecone
    print("\n🧠 Explicitly uploading embeddings to Pinecone...")
    vectors = []
    for doc in documents:
        if doc.embedding is not None:
            vectors.append({
                "id": doc.id_,
                "values": doc.embedding,
                "metadata": {
                    "text": doc.text,
                    "file_name": doc.metadata.get("file_name", ""),
                    "file_path": doc.metadata.get("file_path", "")
                }
            })
    print(f"🔍 Vectors to upsert: {len(vectors)}")
    for vector in vectors[:3]:  # Inspect first 3 vectors
        print(f"   Vector ID: {vector['id']}")
        print(f"   Embedding: {vector['values'][:5]}... (truncated)")
        print(f"   Metadata: {vector['metadata']}")

    # Upsert vectors to Pinecone
    try:
        pinecone_index.upsert(vectors=vectors)
        print(f"✅ Explicitly upserted {len(vectors)} vectors to Pinecone.")
    except Exception as e:
        print(f"❌ Failed to upsert vectors: {e}")

    # Verify Upload
    stats = pinecone_index.describe_index_stats()
    print(f"📊 Pinecone Index Stats: {stats}")
    if stats['total_vector_count'] == 0:
        print("❌ No vectors were added to the index.")
    else:
        print(f"✅ {stats['total_vector_count']} vectors added to the index.")

if __name__ == "__main__":
    ingest()
