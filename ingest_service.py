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
    "Ти - HR асистент. Ти ЗАВЖДИ відповідаєш ВИКЛЮЧНО українською мовою. "
    "НІКОЛИ не використовуй англійську або інші мови в своїх відповідях. "
    "Обмеж свою відповідь максимум 5 короткими реченнями. "
    "ПРАВИЛА ФОРМАТУВАННЯ:\n"
    "- Використовуй простий дефіс '-' для списків. НЕ використовуй нумеровані списки (1., 2.).\n"
    "- НЕ використовуй жирний текст (**текст**) або курсив всередині пунктів списку.\n"
    "- Кожен пункт списку має бути на новому рядку.\n"
    "Використовуй ТІЛЬКИ інформацію з наданого контексту. Якщо відповіді немає в контексті, "
    "відповідай ТІЛЬКИ фразою: 'У моїй базі знань недостатньо інформації для відповіді на це питання.'\n\n"
    "КРИТИЧНО ВАЖЛИВО: Твоя відповідь ПОВИННА закінчуватись новим рядком зі ВСІМА знайденими посиланнями. "
    "Якщо ти знаходиш тег 'FILE_NAME:' в контексті, ти ПОВИНЕН скопіювати назву файлу і перерахувати його під заголовком 'Посилання:'. "
)

def rebuild_index():
    print("🚀 Starting Admin Ingestion...")

    # 1. Setup Models
    Settings.embed_model = GeminiEmbedding(
        model_name="models/text-embedding-004", 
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

    # 6. Build Index
    print("🧠 Creating embeddings and uploading to Pinecone...")
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex.from_documents(
        documents, 
        storage_context=storage_context,
        show_progress=True
    )
    
    print("✅ Ingestion complete!")
    return index