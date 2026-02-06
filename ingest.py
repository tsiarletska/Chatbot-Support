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
        model_name="models/gemini-embedding-001", 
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


'''
# ingest.py

# ingest.py
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.core import VectorStoreIndex, StorageContext, SimpleDirectoryReader, Settings
from llama_index.embeddings.gemini import GeminiEmbedding
from llama_index.core.node_parser import MarkdownNodeParser
from tqdm import tqdm  # Progress bar

# Load environment variables
load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
INDEX_NAME = "hr-bot"
DATA_DIR = "./data"

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------
BATCH_SIZE = 10      # Process 10 chunks at a time
PAUSE_SECONDS = 65   # Wait 65 seconds (slightly > 1 min) to reset quota
# ---------------------------------------------------------

def update_knowledge_base():
    print("🚀 Starting SAFE Knowledge Base Update...")

    # 1. Setup Models
    embed_model = GeminiEmbedding(
        model_name="models/text-embedding-004", 
        api_key=GEMINI_API_KEY
    )
    Settings.embed_model = embed_model
    
    # 2. Connect to Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
    # Create Index if not exists
    if INDEX_NAME not in [index.name for index in pc.list_indexes()]:
        print(f"🔧 Creating Pinecone index: {INDEX_NAME}")
        pc.create_index(
            name=INDEX_NAME,
            dimension=768, 
            metric="cosine",
            spec=ServerlessSpec(cloud='aws', region='us-east-1')
        )

    pinecone_index = pc.Index(INDEX_NAME)

    # 3. Clear Old Data
    try:
        if pinecone_index.describe_index_stats().total_vector_count > 0:
            print("🗑️  Clearing old index data...")
            pinecone_index.delete(delete_all=True)
            time.sleep(5) # Give Pinecone a moment
    except Exception as e:
        print(f"⚠️ Warning during delete: {e}")

    # 4. Load & Parse Documents (MANUALLY)
    print(f"📂 Reading files from {DATA_DIR}...")
    documents = SimpleDirectoryReader(DATA_DIR, recursive=True).load_data()
    
    if not documents:
        print("⚠️ No documents found.")
        return None

    # Parse documents into Nodes (chunks) first
    parser = MarkdownNodeParser()
    nodes = parser.get_nodes_from_documents(documents)
    print(f"🧩 Split documents into {len(nodes)} text chunks.")

    # 5. Process Nodes with Rate Limiting
    # We manually generate embeddings to control the speed
    print(f"⏳ Processing in batches of {BATCH_SIZE} with {PAUSE_SECONDS}s pause...")
    
    total_batches = (len(nodes) + BATCH_SIZE - 1) // BATCH_SIZE
    
    for i in range(0, len(nodes), BATCH_SIZE):
        batch = nodes[i : i + BATCH_SIZE]
        batch_num = (i // BATCH_SIZE) + 1
        
        print(f"   🔹 Batch {batch_num}/{total_batches}: Embedding {len(batch)} nodes...")
        
        try:
            # Generate embeddings for this batch
            for node in batch:
                node.embedding = embed_model.get_text_embedding(node.text)
                
            # If we are not at the very end, sleep to respect quota
            if i + BATCH_SIZE < len(nodes):
                print(f"   😴 Sleeping {PAUSE_SECONDS}s to reset Google Quota...")
                time.sleep(PAUSE_SECONDS)
                
        except Exception as e:
            print(f"❌ Error in batch {batch_num}: {e}")
            # If we hit an error, wait longer and try to continue or raise
            time.sleep(PAUSE_SECONDS * 2) 

    # 6. Upload to Pinecone
    # Now that nodes have embeddings, this step is fast and free of Google Quota
    print("📤 Uploading vectors to Pinecone...")
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    
    index = VectorStoreIndex(
        nodes, 
        storage_context=storage_context
    )
    
    print("✅ Ingestion Complete!")
    return index

if __name__ == "__main__":
    update_knowledge_base()

'''