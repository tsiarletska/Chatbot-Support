# ingest_service.py
import os
from pathlib import Path
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.core import VectorStoreIndex, StorageContext, SimpleDirectoryReader, Settings
from llama_index.embeddings.gemini import GeminiEmbedding

load_dotenv()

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
    pinecone_index = pc.Index(INDEX_NAME)

    # 3. Clear Old Data
    try:
        pinecone_index.delete(delete_all=True)
        print("🗑️ Old data cleared.")
    except Exception as e:
        print(f"⚠️ Warning during delete: {e}")

    # 4. Load Data WITH Filenames (The missing piece!)
    print("📂 Reading files...")
    documents = []
    data_dir = Path(DATA_DIR)
    
    # Recursively find all .md files (and .txt if you have them)
    # This logic restores your old "FILE_NAME: ..." injection
    for file_path in data_dir.rglob("*"):
        if file_path.suffix.lower() in [".md", ".txt", ".pdf"]:
            loaded_docs = SimpleDirectoryReader(input_files=[str(file_path)]).load_data()
            
            for doc in loaded_docs:
                # INJECT FILENAME INTO TEXT
                doc.text = f"SOURCE_DOCUMENT_LINK: {file_path.name}\nCONTENT:\n{doc.text}"
                
                # Add metadata
                doc.metadata["file_name"] = file_path.name
                
            documents.extend(loaded_docs)
            print(f"   ✓ Processed: {file_path.name}")

    if not documents:
        return "❌ No documents found in ./data folder"

    # 5. Build Index
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex.from_documents(
        documents, 
        storage_context=storage_context,
        show_progress=True
    )
    
    print("✅ Ingestion complete.")
    return index