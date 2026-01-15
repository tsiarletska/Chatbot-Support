# ingest.py
'''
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
'''


import os
import time
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

# LlamaIndex & Pinecone imports
from llama_index.core import VectorStoreIndex, StorageContext, SimpleDirectoryReader, Settings
from llama_index.core.node_parser import MarkdownNodeParser
from llama_index.embeddings.gemini import GeminiEmbedding
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_parse import LlamaParse
from pinecone import Pinecone

# Load environment variables
load_dotenv()

# Constants
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY")
INDEX_NAME = "hr-bot"
DATA_DIR = "./data"

def update_knowledge_base():
    """
    Основна функція оновлення бази знань.
    1. Читає файли (PDF/MD).
    2. Розбиває їх по заголовках Markdown.
    3. Генерує ембедінги вручну з паузами (щоб не перевищити ліміт Google).
    4. Завантажує у Pinecone.
    """
    print("🚀 [Ingest] Starting Update Process...")

    # 1. Setup Models
    embed_model = GeminiEmbedding(
        model_name="models/text-embedding-004", 
        api_key=GEMINI_API_KEY
    )
    
    # Parser Setup
    parser = LlamaParse(api_key=LLAMA_CLOUD_API_KEY, result_type="markdown", verbose=True)
    node_parser = MarkdownNodeParser()

    if not os.path.exists(DATA_DIR):
        print(f"❌ [Ingest] Directory {DATA_DIR} not found.")
        return None

    # 2. Load Documents
    documents = []
    data_dir = Path(DATA_DIR)
    
    # PDF Processing
    print("📂 [Ingest] Loading PDFs...")
    for pdf_file in list(data_dir.glob("*.pdf")):
        try:
            docs = SimpleDirectoryReader(input_files=[str(pdf_file)], file_extractor={".pdf": parser}).load_data()
            for doc in docs: 
                doc.metadata["file_name"] = pdf_file.name
            documents.extend(docs)
            print(f"   ✓ Loaded {pdf_file.name}")
        except Exception as e: 
            print(f"   ❌ Error {pdf_file.name}: {e}")
    
    # Markdown Processing
    print("📂 [Ingest] Loading Markdowns...")
    for md_file in list(data_dir.rglob("*.md")):
        try:
            docs = SimpleDirectoryReader(input_files=[str(md_file)]).load_data()
            for doc in docs: 
                doc.metadata["file_name"] = md_file.name
            documents.extend(docs)
            print(f"   ✓ Loaded {md_file.name}")
        except Exception as e: 
            print(f"   ❌ Error {md_file.name}: {e}")

    if not documents:
        print("⚠️ [Ingest] No documents found.")
        return None

    # 3. Create Nodes (Chunks)
    print("✂️ [Ingest] Splitting by Markdown headers...")
    nodes = node_parser.get_nodes_from_documents(documents)
    
    # Inject Metadata explicitly into text
    for node in nodes:
        file_name = node.metadata.get("file_name", "Unknown")
        if "FILE_NAME:" not in node.text:
            node.text = f"FILE_NAME: {file_name}\nCONTENT:\n{node.text}"
    
    print(f"🧩 [Ingest] Prepared {len(nodes)} chunks.")

    # 4. Connect to Pinecone & Clear Old Data
    pc = Pinecone(api_key=PINECONE_API_KEY)
    pinecone_index = pc.Index(INDEX_NAME)
    
    print("🧹 [Ingest] Clearing old data...")
    try:
        pinecone_index.delete(delete_all=True)
        time.sleep(5)
    except Exception as e:
        print(f"⚠️ [Ingest] Warning during clear: {e}")

    # 5. GENERATE EMBEDDINGS (SAFE LOOP)
    print("🧠 [Ingest] Generating Embeddings (Slow Mode)...")
    vectors_to_upsert = []
    
    for i, node in enumerate(nodes):
        try:
            # Generate Embedding
            embedding = embed_model.get_text_embedding(node.text)
            
            # Create Vector
            vector = {
                "id": node.node_id,
                "values": embedding,
                "metadata": {
                    "text": node.text,
                    "file_name": node.metadata.get("file_name", ""),
                    "_node_content": json.dumps(node.dict()) # Essential for LlamaIndex retrieval!
                }
            }
            vectors_to_upsert.append(vector)
            print(f"   ✓ Processed node {i+1}/{len(nodes)}")

            # --- SAFETY BRAKE ---
            # Sleep 60 seconds every 10 requests to respect Google Free Tier (15 req/min)
            if (i + 1) % 10 == 0 and (i + 1) < len(nodes):
                print("   ⏳ [Quota] Sleeping 60s to cool down API...")
                time.sleep(60)

        except Exception as e:
            print(f"   ❌ Failed to embed node {i}: {e}")
            time.sleep(60) # Wait if error occurred

    # 6. UPSERT TO PINECONE
    print(f"🚀 [Ingest] Uploading {len(vectors_to_upsert)} vectors...")
    BATCH_SIZE = 100
    for i in range(0, len(vectors_to_upsert), BATCH_SIZE):
        batch = vectors_to_upsert[i : i + BATCH_SIZE]
        try:
            pinecone_index.upsert(vectors=batch)
            print(f"   ✅ Upserted batch {i}-{i+len(batch)}")
        except Exception as e:
            print(f"   ❌ Error upserting batch: {e}")

    # 7. Return Index Object (connected to the new data)
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    
    print("✅ [Ingest] Success!")
    return VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_context)

# Allow running manually: python ingest.py
if __name__ == "__main__":
    update_knowledge_base()
