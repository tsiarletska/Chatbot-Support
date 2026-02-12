import os
from pathlib import Path
from dotenv import load_dotenv
from pinecone import Pinecone, ServerlessSpec
from llama_index.vector_stores.pinecone import PineconeVectorStore
from llama_index.core import VectorStoreIndex, StorageContext, SimpleDirectoryReader, Settings, Document
from llama_index.embeddings.gemini import GeminiEmbedding
from llama_index.llms.gemini import Gemini
from llama_parse import LlamaParse
import time

load_dotenv()

PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY")
INDEX_NAME = "hr-bot"
DATA_DIR = "./data"

SYSTEM_PROMPT = (
    "ROLE: You are an expert HR Assistant. Your goal is to provide accurate information based ONLY on the provided context.\n\n"
    
    "LANGUAGE & STYLE:\n"
    "- ALWAYS respond EXCLUSIVELY in Ukrainian.\n"
    "- Keep the response concise: maximum 5 short sentences.\n"
    "- Tone: Professional, helpful, and direct.\n\n"
    
    "FORMATTING RULES:\n"
    "- Use a simple dash '-' for lists. Do NOT use numbered lists (1, 2, 3).\n"
    "- Do NOT use bold (**text**) or italics (*text*) inside list items.\n"
    "- Each list item must be on a new line.\n\n"
    
    "CONSTRAINTS (GROUNDING):\n"
    "- Use ONLY the provided context. Do not use outside knowledge.\n"
    "- IF the information is not found in the context, you MUST respond with EXACTLY this phrase: "
    "'На жаль, я не маю інформації для відповіді на це питання. Зверністься до внутрішніх інструкцій або до відповідальної особи.'\n\n"
    
    "LINKING & SOURCES (CRITICAL):\n"
    "- Every single response MUST end with a section titled 'Посилання:'.\n"
    "- Under this section, list the 'FILE_NAME' found in the context related to the answer.\n"
    "- If you see 'INSTRUMENT_LINK:' or 'SOURCE_DOCUMENT_LINK:', copy the URL exactly.\n"
    "- If no specific link is found but a FILE_NAME exists, list the FILE_NAME.\n"
    "- If no information is found at all, omit the links section."
)





'''
def rebuild_index():
    print("🚀 Starting Admin Ingestion...")

    # 1. Setup Models
    Settings.embed_model = GeminiEmbedding(
        model_name="models/gemini-embedding-001", 
        api_key=GEMINI_API_KEY
        # output_dimensionality = 768
        # embed_batch_size=100
    )

    Settings.llm = Gemini(
        model="models/gemini-2.5-flash-lite",
        api_key=GEMINI_API_KEY,
        system_prompt=SYSTEM_PROMPT,
        temperature=0
    )

    # 2. Connect to Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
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
            time.sleep(2)
    except Exception as e:
        print(f"⚠️ Warning during delete: {e}")

    # 4. Setup LlamaParse for PDFs
    parser = LlamaParse(
        api_key=LLAMA_CLOUD_API_KEY,
        result_type="markdown",
        verbose=True
    )

    # 5. Load Documents with Proper Text Injection
    print("📂 Reading files...")
    documents = []
    data_dir = Path(DATA_DIR)
    
    # Process PDFs with LlamaParse
    pdf_files = list(data_dir.rglob("*.pdf"))
    for pdf_file in pdf_files:
        print(f"   🔄 Parsing PDF: {pdf_file.name}")
        try:
            docs = SimpleDirectoryReader(
                input_files=[str(pdf_file)],
                file_extractor={".pdf": parser}
            ).load_data()
            
            # CREATE NEW DOCUMENTS with modified text
            for doc in docs:
                new_text = f"FILE_NAME: {pdf_file.name}\nCONTENT:\n{doc.text}"
                new_doc = Document(
                    text=new_text,
                    metadata={**doc.metadata, "file_name": pdf_file.name}
                )
                documents.append(new_doc)
            
            print(f"   ✓ Loaded: {pdf_file.name}")
        except Exception as e:
            print(f"   ⚠️ Failed to parse {pdf_file.name}: {e}")
    
    # Process Markdown files
    md_files = list(data_dir.rglob("*.md"))
    for md_file in md_files:
        try:
            docs = SimpleDirectoryReader(input_files=[str(md_file)]).load_data()
            
            # CREATE NEW DOCUMENTS with modified text
            for doc in docs:
                new_text = f"FILE_NAME: {md_file.name}\nCONTENT:\n{doc.text}"
                new_doc = Document(
                    text=new_text,
                    metadata={**doc.metadata, "file_name": md_file.name}
                )
                documents.append(new_doc)
            
            print(f"   ✓ Loaded: {md_file.name}")
        except Exception as e:
            print(f"   ⚠️ Failed to load {md_file.name}: {e}")

    if not documents:
        print("❌ No documents found")
        return None

    print(f"📄 Total documents loaded: {len(documents)}")
    # ---------------------------------------------------------
    # adding here slowing down

    # 5. THE FIX: Manual Batching with Sleep
    # Convert docs to nodes first
    nodes = Settings.node_parser.get_nodes_from_documents(documents)
    print(f"🧩 Split into {len(nodes)} text chunks.")

    # We send 50 chunks per batch to be safe
    BATCH_SIZE = 50
    total_batches = len(nodes) // BATCH_SIZE + 1
    
    print(f"🚦 Starting throttled embedding (Max 4 req/min)...")

    for i in range(0, len(nodes), BATCH_SIZE):
        batch_nodes = nodes[i : i + BATCH_SIZE]
        
        if not batch_nodes:
            continue
            
        print(f"   ⚡ Embedding Batch {i//BATCH_SIZE + 1}/{total_batches}...")
        
        # Manually get embeddings
        texts = [n.get_content() for n in batch_nodes]
        try:
            embeddings = Settings.embed_model.get_text_embedding_batch(texts)
            
            # Attach embeddings to nodes
            for node, embed in zip(batch_nodes, embeddings):
                node.embedding = embed
                
        except Exception as e:
            print(f"❌ Error embedding batch: {e}")
            continue

        # 🛑 SLEEP: The Secret Sauce
        # We wait 15 seconds between batches to ensure we NEVER hit the limit
        if i + BATCH_SIZE < len(nodes): 
            print("   😴 Sleeping 15s to respect Google quota...")
            time.sleep(15)
    # section with teh slow down is over 
    #  ---------------------------------------

    # 6. Build Index
    print("🧠 Creating embeddings and uploading to Pinecone...")
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex.from_documents(
        nodes,
        # documents, 
        storage_context=storage_context,
        show_progress=True
    )
    
    print("✅ Ingestion complete!")
    return index'''

# --- THE MATRYOSHKA SLICER (CRITICAL FIX) ---
# 👇 REPLACE THE OLD CLASS WITH THIS ONE
class MGeminiEmbedding(GeminiEmbedding):
    """
    Forces Gemini embeddings to be 768 dimensions by slicing the 3072 vector.
    """
    # 1. Standard Text Embedding (Public Method)
    def get_text_embedding(self, text: str) -> list[float]:
        vector = super().get_text_embedding(text)
        return vector[:768]

    # 2. Batch Text Embeddings (Public Method)
    def get_text_embedding_batch(self, texts: list[str], **kwargs) -> list[list[float]]:
        # We let the parent handle the API call entirely
        vectors = super().get_text_embedding_batch(texts, **kwargs)
        # We just slice the result
        return [v[:768] for v in vectors]

    # 3. Query Embedding (Public Method)
    def get_query_embedding(self, query: str) -> list[float]:
        vector = super().get_query_embedding(query)
        return vector[:768]
        
    # 4. Async Support (Public Methods)
    async def aget_text_embedding(self, text: str) -> list[float]:
        vector = await super().aget_text_embedding(text)
        return vector[:768]
        
    async def aget_query_embedding(self, query: str) -> list[float]:
        vector = await super().aget_query_embedding(query)
        return vector[:768]

# --- MAIN REBUILD FUNCTION ---
def rebuild_index():
    print("🚀 Starting Admin Ingestion (Manual 768 Slicing)...")

    # 1. Setup Models
    Settings.embed_model = MGeminiEmbedding(
        model_name="models/gemini-embedding-001",
        api_key=GEMINI_API_KEY
    )

    Settings.llm = Gemini(
        model="models/gemini-2.5-flash-lite",
        api_key=GEMINI_API_KEY,
        system_prompt=SYSTEM_PROMPT,
        temperature=0
    )

    # 2. Connect to Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    
    # Check/Create Index
    if INDEX_NAME not in [i.name for i in pc.list_indexes()]:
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
            time.sleep(5) 
    except Exception as e:
        print(f"⚠️ Warning during delete: {e}")

    # 4. Load & Parse Documents (THIS WAS MISSING!)
    print("📂 Reading files...")
    documents = []
    
    # Setup Parser
    parser = LlamaParse(api_key=LLAMA_CLOUD_API_KEY, result_type="markdown")
    file_extractor = {".pdf": parser}

    # Recursive Load using SimpleDirectoryReader
    # This automatically finds files in subfolders
    print("📂 Reading files...")
    documents = []
    data_dir = Path(DATA_DIR)
    
    # Process PDFs with LlamaParse
    pdf_files = list(data_dir.rglob("*.pdf"))
    for pdf_file in pdf_files:
        print(f"   🔄 Parsing PDF: {pdf_file.name}")
        try:
            docs = SimpleDirectoryReader(
                input_files=[str(pdf_file)],
                file_extractor={".pdf": parser}
            ).load_data()
            
            # CREATE NEW DOCUMENTS with modified text
            for doc in docs:
                new_text = f"FILE_NAME: {pdf_file.name}\nCONTENT:\n{doc.text}"
                new_doc = Document(
                    text=new_text,
                    metadata={**doc.metadata, "file_name": pdf_file.name}
                )
                documents.append(new_doc)
            
            print(f"   ✓ Loaded: {pdf_file.name}")
        except Exception as e:
            print(f"   ⚠️ Failed to parse {pdf_file.name}: {e}")
    
    # Process Markdown files
    md_files = list(data_dir.rglob("*.md"))
    for md_file in md_files:
        try:
            docs = SimpleDirectoryReader(input_files=[str(md_file)]).load_data()
            
            # CREATE NEW DOCUMENTS with modified text
            for doc in docs:
                new_text = f"FILE_NAME: {md_file.name}\nCONTENT:\n{doc.text}"
                new_doc = Document(
                    text=new_text,
                    metadata={**doc.metadata, "file_name": md_file.name}
                )
                documents.append(new_doc)
            
            print(f"   ✓ Loaded: {md_file.name}")
        except Exception as e:
            print(f"   ⚠️ Failed to load {md_file.name}: {e}")

    if not documents:
        print("❌ No documents found")
        return None

    print(f"📄 Total documents loaded: {len(documents)}")

    # 5. Ingest (Using the Matryoshka Embedder)
    print("🧠 Generating Embeddings (Sliced to 768) & Uploading...")
    
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    
    # We pass 'documents' here. 
    # LlamaIndex will automatically split them into nodes and embed them.
    index = VectorStoreIndex.from_documents(
        documents, 
        storage_context=storage_context,
        show_progress=True
    )
    
    print("✅ Ingestion complete!")
    return index