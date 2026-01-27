import os
import sys
from pathlib import Path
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
    print("🚀 Starting Admin Ingestion...")

    # 1. Setup Models
    Settings.embed_model = GeminiEmbedding(
        model_name="models/text-embedding-004", 
        api_key=GEMINI_API_KEY
    )

    # 2. Connect to Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
    # Ensure Index Exists
    existing_indexes = [index.name for index in pc.list_indexes()]
    if INDEX_NAME not in existing_indexes:
        print(f"Creating index {INDEX_NAME}...")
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

    # 4. Load Data & INJECT FILENAMES (The missing part!)
    print("📂 Reading files and injecting metadata...")
    documents = []
    data_dir = Path(DATA_DIR)
    
    # Loop through files manually to modify their text
    for file_path in data_dir.rglob("*"):
        if file_path.suffix.lower() in [".md", ".txt", ".pdf"]:
            # Load the file
            file_docs = SimpleDirectoryReader(input_files=[str(file_path)]).load_data()
            
            for doc in file_docs:
                # --- THIS IS THE CRITICAL RESTORED LOGIC ---
                # We inject the filename so the LLM can see it in the context
                # and follow your System Prompt instruction to cite sources.
                file_name = file_path.name
                doc.text = f"SOURCE_DOCUMENT_LINK: {file_name}\n\nCONTENT:\n{doc.text}"
                
                # Also ensure metadata is set correctly
                doc.metadata["file_name"] = file_name
            
            documents.extend(file_docs)
            print(f"   ✓ Processed: {file_path.name}")

    if not documents:
        return "❌ No documents found in ./data folder"

    # 5. Build Index
    print("🧠 Embeddings & Upserting...")
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex.from_documents(
        documents, 
        storage_context=storage_context,
        show_progress=True
    )
    
    print("✅ Ingestion complete.")
    return index