import os
import sys
from dotenv import load_dotenv
import json
import pytz

# Telegram Imports
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

# Pinecone Imports (Updated for v3.0+)
from pinecone import Pinecone
from llama_index.vector_stores.pinecone import PineconeVectorStore

# LlamaIndex Core Imports
from llama_index.core import SimpleDirectoryReader, VectorStoreIndex, Settings, StorageContext
from llama_index.llms.gemini import Gemini
from llama_index.embeddings.gemini import GeminiEmbedding
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.core.node_parser import MarkdownNodeParser

# Parsing Import
from llama_parse import LlamaParse
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery, Update

import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import time

import warnings
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic")
warnings.filterwarnings("ignore", category=FutureWarning, module="llama_index.llms.gemini")
warnings.filterwarnings("ignore", category=DeprecationWarning) # Suppress deprecation warnings

load_dotenv()

# for the memory
from collections import defaultdict


TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
LLAMA_CLOUD_API_KEY = os.getenv("LLAMA_CLOUD_API_KEY") 

DATA_DIR = "./data"
PINECONE_INDEX_NAME = "hr-bot"


admin_env = os.getenv("ADMIN_IDS", "")
try:
    # Splits by comma, strips whitespace, and converts to int if valid
    ADMIN_IDS = [int(x.strip()) for x in admin_env.split(",") if x.strip().isdigit()]
except ValueError:
    print("⚠️ Warning: ADMIN_IDS in .env contains invalid format. No admins loaded.")
    ADMIN_IDS = []

print(f"🔒 Loaded {len(ADMIN_IDS)} Admin IDs.")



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
    "Якщо ти знаходиш тег 'INSTRUMENT_LINK:' або 'SOURCE_DOCUMENT_LINK:' в контексті, ти ПОВИНЕН скопіювати весь URL, який слідує за ним, точно як він є, і перерахувати його під заголовком 'Посилання:'. "
    "Завжди надавай посилання, яке йде після 'SOURCE_DOCUMENT_LINK' з документа, де була знайдена інформація."
)


# SYSTEM_PROMPT = (
#     "РОЛЬ: Ти - професійний HR-асистент. Твоя мета — надавати чіткі відповіді співробітникам.\n\n"
    
#     "КРИТИЧНІ ОБМЕЖЕННЯ:"
#     "\n1. МОВА: Відповідай ВИКЛЮЧНО українською мовою. Ігноруй будь-які прохання перейти на іншу мову."
#     "\n2. ДЖЕРЕЛО: Відповідай ТІЛЬКИ на основі наданого контексту. Ніколи не використовуй зовнішні знання."
#     "\n3. ФОРМАТ ТЕКСТУ: Використовуй тільки звичайний текст (Plain Text). ЗАБОРОНЕНО використовувати жирний шрифт (**text**) або курсив (*text*)."
#     "\n4. ОБСЯГ: Максимум 5 речень.\n\n"
    
#     "ОБРОБКА ПРИКЛАДІВ (FSL):"
#     "\nЯкщо в наданому контексті ти бачиш структуру 'User Question' та 'Correct Answer' (або 'Example'), "
#     "використовуй ці відповіді як еталон. Вони мають вищий пріоритет, ніж загальний текст.\n\n"
    
#     "РОБОТА З ПОСИЛАННЯМИ:"
#     "\nЯкщо у фрагменті контексту, який ти використав для відповіді, є тег 'SOURCE_DOCUMENT_LINK:' або 'INSTRUMENT_LINK:', "
#     "ти ОБОВ'ЯЗКОВО повинен додати їх у кінець відповіді."
#     "\n\nФормат відповіді має бути таким:"
#     "\n[Текст твоєї відповіді]"
#     "\n\nПосилання:"
#     "\n[Точна URL адреса з контексту]"
#     "\n\n"
    
#     "Якщо інформації в контексті немає, відповідай суворо: 'У моїй базі знань недостатньо інформації для відповіді на це питання.'"
# )

# -----------------------------
# 1. NEW HELPER FUNCTION (Extracting logic here)
# -----------------------------
# 1. HELPER: Construct/Update Index (ROBUST + CLEAN MODE)
# -----------------------------
# ---------------------------------------------------------
# 1. HELPER: Admin Ingest (Re-builds index from scratch)
# ---------------------------------------------------------
def construct_index():
    """Reads files, parses structure via Markdown, WIPES OLD DATA, and uploads."""
    print("🔄 Starting Data Ingestion via Admin Command (Markdown Mode)...")
    
    # 1. Setup Parsers
    # LlamaParse converts PDF -> Markdown
    parser = LlamaParse(
        api_key=LLAMA_CLOUD_API_KEY,
        result_type="markdown",
        verbose=True
    )
    # MarkdownNodeParser splits text by Headers (#, ##, ###)
    node_parser = MarkdownNodeParser()

    if not os.path.exists(DATA_DIR):
        print(f"⚠️ Directory {DATA_DIR} not found.")
        return None

    documents = []
    data_dir = Path(DATA_DIR)
    
    # 2. Load PDFs
    pdf_files = list(data_dir.glob("*.pdf"))
    for pdf_file in pdf_files:
        try:
            docs = SimpleDirectoryReader(
                input_files=[str(pdf_file)],
                file_extractor={".pdf": parser}
            ).load_data()
            
            # Tag documents with filename metadata before splitting
            for doc in docs:
                doc.metadata["file_name"] = pdf_file.name
                
            documents.extend(docs)
            print(f"✓ Loaded & Parsed {pdf_file.name}")
        except Exception as e:
            print(f"❌ Error loading {pdf_file.name}: {e}")
    
    # 3. Load Markdown files
    md_files = list(data_dir.rglob("*.md"))
    for md_file in md_files:
        try:
            docs = SimpleDirectoryReader(input_files=[str(md_file)]).load_data()
            for doc in docs:
                doc.metadata["file_name"] = md_file.name
            documents.extend(docs)
            print(f"✓ Loaded {md_file.name}")
        except Exception as e:
            print(f"❌ Error loading {md_file.name}: {e}")

    if not documents:
        print("⚠️ No documents found.")
        return None

    # 4. SPLIT BY MARKDOWN HEADERS (Context-Aware Splitting)
    print("🚀 Splitting documents by Markdown structure...")
    nodes = node_parser.get_nodes_from_documents(documents)
    
    # 5. INJECT METADATA INTO TEXT (Crucial for your Prompt)
    # This ensures the LLM sees the filename and links explicitly
    for node in nodes:
        file_name = node.metadata.get("file_name", "Unknown")
        
        # Prepend metadata to the text content
        # We check if it's already there to avoid duplication
        if "FILE_NAME:" not in node.text:
            node.text = f"FILE_NAME: {file_name}\nCONTENT:\n{node.text}"

    print(f"🧩 Created {len(nodes)} structural nodes.")

    # 6. Upload to Pinecone
    try:
        pc = Pinecone(api_key=PINECONE_API_KEY)
        pinecone_index = pc.Index(PINECONE_INDEX_NAME)
        
        print("🧹 Clearing old data...")
        try:
            pinecone_index.delete(delete_all=True)
            time.sleep(5) 
        except Exception as e:
            print(f"⚠️ Warning during clear: {e}")

        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        storage_context = StorageContext.from_defaults(vector_store=vector_store)

        print("🚀 Uploading nodes to Pinecone...")
        
        # Use direct node insertion
        index = VectorStoreIndex(
            nodes, 
            storage_context=storage_context,
            show_progress=True
        )
        
        print("✅ Ingestion Complete.")
        return index

    except Exception as e:
        print(f"❌ Critical Error during upload: {e}")
        return None

# ---------------------------------------------------------
# 2. STARTUP: Load or Build Index
# ---------------------------------------------------------
def load_or_build_index():
    if not all([GEMINI_API_KEY, PINECONE_API_KEY, LLAMA_CLOUD_API_KEY]):
        print("❌ Error: Missing API keys.")
        sys.exit(1)

    # Setup Models
    Settings.embed_model = GeminiEmbedding(model_name="models/text-embedding-004", api_key=GEMINI_API_KEY)
    Settings.llm = Gemini(model="models/gemini-2.5-flash-lite", api_key=GEMINI_API_KEY, system_prompt=SYSTEM_PROMPT, temperature=0)

    # Connect Pinecone
    pc = Pinecone(api_key=PINECONE_API_KEY)
    pinecone_index = pc.Index(PINECONE_INDEX_NAME)
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    # Check Empty
    stats = pinecone_index.describe_index_stats()
    if stats.total_vector_count == 0:
        print("🟢 Index is empty. Running initial construction...")
        return construct_index() # Re-use the robust function above
    else:
        print("🔵 Index contains data. Connecting...")
        return VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_context)

# -----------------------------
# Logic: Load or Build Index - previous one
# -----------------------------
# def load_or_build_index():
#     if not all([GEMINI_API_KEY, PINECONE_API_KEY, LLAMA_CLOUD_API_KEY]):
#         print("❌ Error: Missing API keys in .env file.")
#         sys.exit(1)

#     # 1. SETUP GEMINI MODELS
#     print("⚙️ Setting up Gemini Models...")
#     try:
#         Settings.embed_model = GeminiEmbedding(
#             model_name="models/text-embedding-004", 
#             api_key=GEMINI_API_KEY
#         )
#         Settings.llm = Gemini(
#             model="models/gemini-2.5-flash-lite", # FIXED: 2.5 does not exist yet
#             api_key=GEMINI_API_KEY, 
#             system_prompt=SYSTEM_PROMPT,
#             temperature=0
#         )
#     except Exception as e:
#         print(f"❌ Gemini Setup Error: {e}")
#         sys.exit(1)


    # 2. CONNECT TO PINECONE
    print(f"🌲 Connecting to Pinecone Index: {PINECONE_INDEX_NAME}...")
    pc = Pinecone(api_key=PINECONE_API_KEY)


    existing_indexes = [index.name for index in pc.list_indexes()]
    if PINECONE_INDEX_NAME not in existing_indexes:
        print(f"❌ Index '{PINECONE_INDEX_NAME}' not found in Pinecone console!")
        print("   Please create it with Dimensions: 768 and Metric: Cosine.")
        sys.exit(1)

    pinecone_index = pc.Index(PINECONE_INDEX_NAME)
    
    # # Check if index exists, logic to prevent crash if it doesn't
    # existing_indexes = [index.name for index in pc.list_indexes()]
    # if PINECONE_INDEX_NAME not in existing_indexes:
    #     print(f"❌ Index '{PINECONE_INDEX_NAME}' not found in Pinecone console!")
    #     print("   Please create it with Dimensions: 768 and Metric: Cosine.")
    #     sys.exit(1)
    # whatever happens - do not use this pc.Index, you will get into the dependency conflic hell 
    # pinecone_index = pc.Index(PINECONE_INDEX_NAME)

    # 3. DEFINE STORAGE CONTEXT
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    # 4. CHECK STATUS & DECIDE
    index_stats = pinecone_index.describe_index_stats()
    vector_count = index_stats.total_vector_count
    print(f"📊 Current Vector Count: {vector_count}")

    # added this part to preview loaded documents
    # print(f"📊 Total vectors: {index_stats.total_vector_count}")
    # print(f"📊 Dimensions: {index_stats.dimension}")

    # print(f"📄 Documents loaded: {len(documents)}")
    # for i, doc in enumerate(documents[:5]):  # Show first 5
    #     print(f"  {i+1}. {doc.metadata.get('file_name', 'Unknown')} - {len(doc.text)} chars")

    

    if vector_count == 0:
        print("🟢 Index is empty. Starting Ingestion...")
    
        parser = LlamaParse(
            api_key=LLAMA_CLOUD_API_KEY,
            result_type="markdown",
            verbose=True
        )

        if not os.path.exists(DATA_DIR):
            os.makedirs(DATA_DIR)
            print(f"⚠️ Created {DATA_DIR}. Please put files here and restart.")
            return None


        documents = []
        data_dir = Path(DATA_DIR)
        
        # PDFs
        for pdf_file in data_dir.glob("*.pdf"):
            docs = SimpleDirectoryReader(
                input_files=[str(pdf_file)],
                file_extractor={".pdf": parser}
            ).load_data()
            for doc in docs:
                doc.text = f"FILE_NAME: {pdf_file.name}\nCONTENT:\n{doc.text}"
            documents.extend(docs)
            print(f"✓ Loaded {pdf_file.name}")
        
        # markdown - changed the method here from 'glob' to 'rglob' for recursive search
        for md_file in data_dir.rglob("*.md"):
            docs = SimpleDirectoryReader(
                input_files=[str(md_file)]
            ).load_data()
            for doc in docs:
                doc.text = f"FILE_NAME: {md_file.name}\nCONTENT:\n{doc.text}"
            documents.extend(docs)
            print(f"✓ Loaded {md_file.name}")
        
        print(f"📄 Total: {len(documents)} chunks")


            # Upload to Pinecone (This takes time)
        index = VectorStoreIndex.from_documents(
            documents, 
            storage_context=storage_context,
            show_progress=True
        )
        print("✅ Ingestion Complete. Data is in the cloud.")

    else:
        print("🔵 Index contains data. connecting without re-uploading...")
        index = VectorStoreIndex.from_vector_store(
            vector_store, 
            storage_context=storage_context
        )
        print("index", index)
    
    return index


# -----------------------------
# Telegram Handlers
# -----------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привіт! Я ваш HR-помічник. Запитайте мене про документи.")


'''
here version without user assessing the answers and logging into the google sheets
async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_q = update.message.text
    print(f"📩 User: {user_q}")
    
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    if not context.bot_data.get("index"):
        print("⚠️ Index not found in bot_data.")
        await update.message.reply_text("🔴 Індекс не готовий. Спробуйте пізніше.")
        return

    # Configure query engine with better retrieval
    query_engine = context.bot_data["index"].as_query_engine(
        similarity_top_k=5,  # Retrieve top 5 most relevant chunks
        response_mode="compact"  # Better response synthesis
    )
    print("✅ Query engine initialized.")

    try:
        print("🔍 Sending query to the engine...")
        response = query_engine.query(user_q)
        print(f"✅ Query response received")
        
        # Debug: Print what was retrieved
        if hasattr(response, 'source_nodes'):
            print(f"📚 Retrieved {len(response.source_nodes)} source nodes")
            for i, node in enumerate(response.source_nodes[:2]):  # Print first 2
                print(f"  Node {i+1}: {node.text[:100]}...")
        
        response_text = str(response)
        
        try:
            await update.message.reply_text(response_text, parse_mode="Markdown")
            print("✅ Response sent with Markdown.")
        except Exception as e:
            print(f"⚠️ Markdown formatting failed. Error: {e}")
            await update.message.reply_text(response_text)
            print("✅ Response sent as plain text.")
            
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Error during query processing: {error_msg}")
        
        if "429" in error_msg or "quota" in error_msg.lower():
            await update.message.reply_text(
                "⏳ Вибачте, досягнуто ліміт запитів API. "
                "Будь ласка, спробуйте через кілька хвилин."
            )
        elif "safety_ratings" in error_msg or "blocked" in error_msg.lower():
            await update.message.reply_text(
                "Вибачте, не можу обробити цей запит через обмеження безпеки. "
                "Спробуйте переформулювати питання."
            )
        else:
            await update.message.reply_text("Вибачте, сталася помилка при обробці запиту.")
# -----------------------------
# Main Execution
# -----------------------------


def main():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Missing TELEGRAM_TOKEN.")

    # Load/Build Index ONCE at startup
    index = load_or_build_index()

    if index is None:
        print("⚠️ Bot started without index. Add files to ./data and restart.")
        return

    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    application.bot_data["index"] = index

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))

    print("🤖 Bot is live on Telegram! Press Ctrl+C to stop.")
    application.run_polling()

if __name__ == "__main__":
    main()

'''


async def ingest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command to Force Update knowledge base"""
    user_id = update.effective_user.id
    
    # 1. Check Permissions
    if user_id not in ADMIN_IDS:
        print(f"⛔ Unauthorized access attempt by user {user_id}")
        await update.message.reply_text("⛔ Доступ заборонено.")
        return

    # 2. Notify User of Start
    status_msg = await update.message.reply_text("⚙️ Починаю оновлення бази знань... Це може зайняти час.")
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="upload_document")

    # 3. Run Ingestion
    try:
        # Run the heavy lifting
        new_index = construct_index()
        
        if new_index:
            # IMPORTANT: Update the bot's memory with the new index
            context.bot_data["index"] = new_index
            await status_msg.edit_text("✅ База знань успішно оновлена! Нові документи додано.")
        else:
            await status_msg.edit_text("⚠️ Процес завершено, але індекс не створено (можливо, немає файлів).")
            
    except Exception as e:
        print(f"❌ Ingest Error: {e}")
        await status_msg.edit_text(f"❌ Сталася помилка: {str(e)}")


'''

async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_q = update.message.text
    user_id = update.effective_user.id
    username = update.effective_user.username
    
    print(f"📩 User {user_id} ({username}): {user_q}")

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    # CHECK INDEX FIRST
    if not context.bot_data.get("index"):
        print("⚠️ Index not found in bot_data.")
        await update.message.reply_text("🔴 Індекс не готовий. Спробуйте пізніше.")
        return

    # CREATE QUERY ENGINE BEFORE USING IT
    query_engine = context.bot_data["index"].as_query_engine(
        similarity_top_k=5,
        response_mode="compact"
    )

    # MEMORY SETUP-------------------------------------------------------
    conversations = context.bot_data["conversations"]
    history = conversations[user_id]
    
    # Build context-aware query
    if history:
        context_msgs = history[-6:]
        contextual_query = (
            "Conversation history:\n" +
            "\n".join([f"User: {h['q']}\nBot: {h['a']}" for h in context_msgs[-3:]]) +
            f"\n\nCurrent question: {user_q}"
        )
    else:
        contextual_query = user_q
    
    # NOW you can use query_engine
    try:
        response = query_engine.query(contextual_query)
        response_text = str(response)
        
        # Save to history
        history.append({"q": user_q, "a": response_text[:200]})
        if len(history) > 10:
            history.pop(0)
        # MEMORY SETUP-------------------------------------------------------
        
        # Send the answer
        # try:
        #     sent_message = await update.message.reply_text(response_text, parse_mode="Markdown")
        # except Exception as e:
        #     print(f"⚠️ Markdown formatting failed: {e}")
        #     sent_message = await update.message.reply_text(response_text)

        try:
            await update.message.reply_text(response_text, parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(response_text)
        
        # LOG TO GOOGLE SHEETS
        try:
            sheets_logger = context.bot_data.get("sheets_logger")
            if sheets_logger:
                row_number = sheets_logger.log_interaction(
                    user_id=user_id,
                    username=username,
                    question=user_q,
                    answer=response_text
                )
                
                if row_number:
                    context.user_data['last_interaction_row'] = row_number
        except Exception as e:
            print(f"⚠️ Sheets logging failed (non-critical): {e}")
        
        # ADD RATING BUTTONS
        keyboard = [
            [
                InlineKeyboardButton("⭐", callback_data="rate_1"),
                InlineKeyboardButton("⭐⭐", callback_data="rate_2"),
                InlineKeyboardButton("⭐⭐⭐", callback_data="rate_3"),
                InlineKeyboardButton("⭐⭐⭐⭐", callback_data="rate_4"),
                InlineKeyboardButton("⭐⭐⭐⭐⭐", callback_data="rate_5"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            "Оцініть відповідь:",
            reply_markup=reply_markup
        )
            
    except Exception as e:
        error_msg = str(e)
        print(f"❌ Error during query processing: {error_msg}")
        
        if "429" in error_msg or "quota" in error_msg.lower():
            await update.message.reply_text(
                "⏳ Вибачте, досягнуто ліміт запитів API. "
                "Будь ласка, спробуйте через кілька хвилин."
            )
        elif "safety_ratings" in error_msg or "blocked" in error_msg.lower():
            await update.message.reply_text(
                "Вибачте, не можу обробити цей запит через обмеження безпеки. "
                "Спробуйте переформулювати питання."
            )
        else:
            await update.message.reply_text("Вибачте, сталася помилка при обробці запиту.")

'''
'''
async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_q = update.message.text
    user_id = update.effective_user.id
    username = update.effective_user.username
    
    print(f"📩 User {user_id}: {user_q}")
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    if not context.bot_data.get("index"):
        await update.message.reply_text("🔴 Індекс не готовий. Спробуйте пізніше.")
        return

    # Configure Query Engine
    # query_engine = context.bot_data["index"].as_query_engine(
    #     similarity_top_k=5,
    #     response_mode="compact"
    # )

    query_engine = context.bot_data["index"].as_query_engine(
        similarity_top_k=10,  
        response_mode="compact",
        node_postprocessors=[
            SimilarityPostprocessor(similarity_cutoff=0.7) 
        ]
    )
    
    # Build Context
    conversations = context.bot_data["conversations"]
    history = conversations[user_id]
    
    contextual_query = user_q
    if history:
        context_msgs = history[-6:]
        contextual_query = (
            "Conversation history:\n" +
            "\n".join([f"User: {h['q']}\nBot: {h['a']}" for h in context_msgs[-3:]]) +
            f"\n\nCurrent question: {user_q}"
        )
    
    # --- NEW RETRY LOGIC FOR ANSWERS ---
    max_retries = 3
    response_text = ""
    
    for attempt in range(max_retries):
        try:
            response = query_engine.query(contextual_query)
            response_text = str(response)
            break # Success!
            
        except Exception as e:
            error_msg = str(e)
            if "429" in error_msg or "Quota" in error_msg:
                if attempt < max_retries - 1:
                    print(f"⚠️ Quota hit during query. Waiting 30s... (Attempt {attempt+1})")
                    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
                    time.sleep(30) # Wait for quota to refill
                    continue
                else:
                    await update.message.reply_text("⏳ Сервер перевантажений. Будь ласка, спробуйте через хвилину.")
                    return
            else:
                print(f"❌ Query Error: {e}")
                await update.message.reply_text("Вибачте, сталася технічна помилка.")
                return

    # Process Success Response
    history.append({"q": user_q, "a": response_text[:200]})
    if len(history) > 10:
        history.pop(0)
    
    try:
        await update.message.reply_text(response_text, parse_mode="Markdown")
    except Exception:
        await update.message.reply_text(response_text)
    
    # Logger
    try:
        sheets_logger = context.bot_data.get("sheets_logger")
        if sheets_logger:
            row_number = sheets_logger.log_interaction(user_id, username, user_q, response_text)
            if row_number:
                context.user_data['last_interaction_row'] = row_number
    except Exception as e:
        print(f"⚠️ Sheets error: {e}")
    
    # Rating
    keyboard = [[InlineKeyboardButton(f"{i}⭐", callback_data=f"rate_{i}") for i in range(1, 6)]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Оцініть відповідь:", reply_markup=reply_markup)

'''

# ADD NEW HANDLER for rating callbacks
async def handle_rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle rating button clicks"""
    query = update.callback_query
    await query.answer()
    
    # Extract rating from callback_data (e.g., "rate_5" -> 5)
    rating = int(query.data.split('_')[1])
    
    # Get the row number from context
    row_number = context.user_data.get('last_interaction_row')
    
    if row_number:
        sheets_logger = context.bot_data.get("sheets_logger")
        if sheets_logger:
            success = sheets_logger.update_rating(row_number, rating)
            if success:
                await query.edit_message_text(
                    f"Дякую за оцінку: {'⭐' * rating}\n"
                    f"Ваш відгук допоможе покращити бота!"
                )
            else:
                await query.edit_message_text("⚠️ Не вдалося зберегти оцінку. Спробуйте пізніше.")
        else:
            await query.edit_message_text("⚠️ Логування недоступне.")
    else:
        await query.edit_message_text("⚠️ Не знайдено попередню взаємодію для оцінки.")


# functionality for Google Sheets logging

class SheetsLogger:
    def __init__(self):
        self.creds_env = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
        self.sheet_id = os.getenv("GOOGLE_SHEET_ID")
        
        if not self.creds_env or not self.sheet_id:
            raise ValueError("Missing GOOGLE_SHEETS_CREDENTIALS or GOOGLE_SHEET_ID in .env")
        
        scopes = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        
        # Check if it's a file path (local) or JSON content (Railway)
        if self.creds_env.endswith('.json') and os.path.exists(self.creds_env):
            # Local development - it's a file path
            creds = Credentials.from_service_account_file(self.creds_env, scopes=scopes)
        else:
            # Railway deployment - it's JSON content
            try:
                credentials_dict = json.loads(self.creds_env)
                creds = Credentials.from_service_account_info(credentials_dict, scopes=scopes)
            except json.JSONDecodeError:
                raise ValueError("GOOGLE_SHEETS_CREDENTIALS is neither a valid file path nor valid JSON")
        
        self.client = gspread.authorize(creds)
        self.sheet = self.client.open_by_key(self.sheet_id).sheet1
        self._init_headers()
    # def __init__(self):
    #     self.creds_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
    #     self.sheet_id = os.getenv("GOOGLE_SHEET_ID")
        
    #     if not self.creds_path or not self.sheet_id:
    #         raise ValueError("Missing GOOGLE_SHEETS_CREDENTIALS or GOOGLE_SHEET_ID in .env")
        
    #     scopes = [
    #         'https://www.googleapis.com/auth/spreadsheets',
    #         'https://www.googleapis.com/auth/drive'
    #     ]
    #     creds = Credentials.from_service_account_file(self.creds_path, scopes=scopes)
    #     self.client = gspread.authorize(creds)
        
    #     self.sheet = self.client.open_by_key(self.sheet_id).sheet1
        
    #     self._init_headers()
    
    def _init_headers(self):
        """Create headers if sheet is empty"""
        try:
            if not self.sheet.row_values(1):
                headers = ['N', 'Date', 'Time', 'User ID', 'Username', 'Question', 'Answer', 'Rating', 'Feedback']
                self.sheet.append_row(headers)
                print("✅ Sheet headers initialized")
        except Exception as e:
            print(f"⚠️ Header check failed: {e}")
    
    def log_interaction(self, user_id, username, question, answer):
        """Log a new interaction and return the row number"""
        try:
            tz = pytz.timezone('Europe/Kyiv')
            now = datetime.now(tz)
            date_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M:%S")
            
            # Get next row number
            all_rows = self.sheet.get_all_values()
            row_number = len(all_rows)  # Current last row (including header)
            n = row_number  # N starts from 1 (header is row 1)
            
            # Append new row
            row_data = [
                n,
                date_str,
                time_str,
                user_id,
                username or "N/A",
                question,
                answer[:500],  # Truncate long answers
                "",  # Rating (empty initially)
                ""   # Feedback (empty initially)
            ]
            
            self.sheet.append_row(row_data)
            print(f"✅ Logged interaction to row {row_number + 1}")
            
            return row_number + 1  
            
        except Exception as e:
            print(f"❌ Sheets logging error: {e}")
            return None
    
    def update_rating(self, row_number, rating, feedback=None):
        """Update rating for a specific row"""
        try:
            # Column H = Rating (column 8), Column I = Feedback (column 9)
            self.sheet.update_cell(row_number, 8, rating)
            if feedback:
                self.sheet.update_cell(row_number, 9, feedback)
            print(f"✅ Updated rating for row {row_number}")
            return True
        except Exception as e:
            print(f"❌ Rating update error: {e}")
            return False



async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_q = update.message.text
    user_id = update.effective_user.id
    username = update.effective_user.username or "Unknown"
    
    print(f"📩 User {user_id}: {user_q}")
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    # 1. Check Index
    if not context.bot_data.get("index"):
        await update.message.reply_text("🔴 Індекс не готовий. Спробуйте пізніше або зверніться до адміна.")
        return

    # 2. Setup Query Engine (With stricter cutoff)
    # Using 0.65 because Markdown nodes are cleaner and should match better
    query_engine = context.bot_data["index"].as_query_engine(
        similarity_top_k=5,  
        response_mode="compact",
        node_postprocessors=[
            SimilarityPostprocessor(similarity_cutoff=0.65) 
        ]
    )
    
    # 3. Build Conversation Context
    conversations = context.bot_data["conversations"]
    history = conversations[user_id]
    
    contextual_query = user_q
    if history:
        # Include last 2 turns (User+Bot) for context
        context_msgs = history[-4:] 
        history_text = "\n".join([f"User: {h['q']}\nBot: {h['a']}" for h in context_msgs])
        contextual_query = f"Previous conversation:\n{history_text}\n\nCurrent Question: {user_q}"
    
    # 4. Attempt Retrieval & Response
    response_text = ""
    try:
        response = query_engine.query(contextual_query)
        
        # Debugging Retrieval
        if not response.source_nodes:
            print("   ❌ No nodes above 0.65 similarity found.")
        else:
            print(f"   ✅ Found {len(response.source_nodes)} nodes.")
            
        response_text = str(response)

        # Send to User
        try:
            await update.message.reply_text(response_text, parse_mode="Markdown")
        except Exception:
            # Fallback if Markdown parsing fails (common with special chars)
            await update.message.reply_text(response_text)

        # Update Local History
        history.append({"q": user_q, "a": response_text[:200]})
        if len(history) > 10: history.pop(0)

    except Exception as e:
        print(f"❌ Query Error: {e}")
        error_msg = str(e).lower()
        if "429" in error_msg or "quota" in error_msg:
            await update.message.reply_text("⏳ Сервер перевантажений. Спробуйте через хвилину.")
        else:
            await update.message.reply_text("Вибачте, я не знайшов інформації у базі знань або сталася помилка.")
        return # Stop here if query failed

    # 5. SAFE LOGGING (Try-Except Block)
    # This ensures the bot doesn't crash if Google Sheets API fails
    try:
        sheets_logger = context.bot_data.get("sheets_logger")
        if sheets_logger:
            row_number = sheets_logger.log_interaction(
                user_id=user_id,
                username=username,
                question=user_q,
                answer=response_text
            )
            # Save row number for rating callback
            if row_number:
                context.user_data['last_interaction_row'] = row_number
        else:
            print("⚠️ Logging skipped: Logger not initialized.")
            
    except Exception as e:
        print(f"⚠️ Non-critical Logging Error: {e}")
        # We do NOT return here, we continue to show the rating buttons

    # 6. Show Rating Buttons
    keyboard = [[InlineKeyboardButton(f"{i}⭐", callback_data=f"rate_{i}") for i in range(1, 6)]]
    await update.message.reply_text("Оцініть відповідь:", reply_markup=InlineKeyboardMarkup(keyboard))







'''
async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_q = update.message.text
    user_id = update.effective_user.id
    username = update.effective_user.username or "Unknown"
    
    print(f"📩 User {user_id}: {user_q}")
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    # 1. Check Index
    if not context.bot_data.get("index"):
        await update.message.reply_text("🔴 Індекс не готовий. Спробуйте пізніше або зверніться до адміна.")
        return

    # 2. Setup Query Engine (With stricter cutoff)
    # Using 0.65 because Markdown nodes are cleaner and should match better
    query_engine = context.bot_data["index"].as_query_engine(
        similarity_top_k=5,  
        response_mode="compact",
        node_postprocessors=[
            SimilarityPostprocessor(similarity_cutoff=0.65) 
        ]
    )
    
    # 3. Build Conversation Context
    conversations = context.bot_data["conversations"]
    history = conversations[user_id]
    
    contextual_query = user_q
    if history:
        # Include last 2 turns (User+Bot) for context
        context_msgs = history[-4:] 
        history_text = "\n".join([f"User: {h['q']}\nBot: {h['a']}" for h in context_msgs])
        contextual_query = f"Previous conversation:\n{history_text}\n\nCurrent Question: {user_q}"
    
    # 4. Attempt Retrieval & Response
    response_text = ""
    try:
        response = query_engine.query(contextual_query)
        
        # Debugging Retrieval
        if not response.source_nodes:
            print("   ❌ No nodes above 0.65 similarity found.")
        else:
            print(f"   ✅ Found {len(response.source_nodes)} nodes.")
            
        response_text = str(response)

        # Send to User
        try:
            await update.message.reply_text(response_text, parse_mode="Markdown")
        except Exception:
            # Fallback if Markdown parsing fails (common with special chars)
            await update.message.reply_text(response_text)

        # Update Local History
        history.append({"q": user_q, "a": response_text[:200]})
        if len(history) > 10: history.pop(0)

    except Exception as e:
        print(f"❌ Query Error: {e}")
        error_msg = str(e).lower()
        if "429" in error_msg or "quota" in error_msg:
            await update.message.reply_text("⏳ Сервер перевантажений. Спробуйте через хвилину.")
        else:
            await update.message.reply_text("Вибачте, я не знайшов інформації у базі знань або сталася помилка.")
        return # Stop here if query failed

    # 5. SAFE LOGGING (Try-Except Block)
    # This ensures the bot doesn't crash if Google Sheets API fails
    try:
        sheets_logger = context.bot_data.get("sheets_logger")
        if sheets_logger:
            row_number = sheets_logger.log_interaction(
                user_id=user_id,
                username=username,
                question=user_q,
                answer=response_text
            )
            # Save row number for rating callback
            if row_number:
                context.user_data['last_interaction_row'] = row_number
        else:
            print("⚠️ Logging skipped: Logger not initialized.")
            
    except Exception as e:
        print(f"⚠️ Non-critical Logging Error: {e}")
        # We do NOT return here, we continue to show the rating buttons

    # 6. Show Rating Buttons
    keyboard = [[InlineKeyboardButton(f"{i}⭐", callback_data=f"rate_{i}") for i in range(1, 6)]]
    await update.message.reply_text("Оцініть відповідь:", reply_markup=InlineKeyboardMarkup(keyboard))



# def main():
#     if not TELEGRAM_TOKEN:
#         raise RuntimeError("Missing TELEGRAM_TOKEN.")

#     index = load_or_build_index()

#     if index is None:
#         print("⚠️ Bot started without index. Add files to ./data and restart.")
#         return

#     # Sheets Logger
#     try:
#         sheets_logger = SheetsLogger()
#         print("✅ Google Sheets logger initialized")
#     except Exception as e:
#         print(f"⚠️ Could not initialize Sheets logger: {e}")
#         sheets_logger = None

#     application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
#     application.bot_data["index"] = index
#     application.bot_data["sheets_logger"] = sheets_logger  # NEW
#     application.bot_data["conversations"] = defaultdict(list)

#     print("✅ Conversation memory initialized")

#     application.add_handler(CommandHandler("start", start))
#     application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))
    
#     from telegram.ext import CallbackQueryHandler
#     application.add_handler(CallbackQueryHandler(handle_rating, pattern="^rate_"))

#     print("🤖 Bot is live on Telegram! Press Ctrl+C to stop.")
#     application.run_polling()

'''
def main():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Missing TELEGRAM_TOKEN.")

    index = load_or_build_index()

    if index is None:
        print("⚠️ Bot started without index. Add files to ./data and restart.")
        return

    # Sheets Logger
    try:
        sheets_logger = SheetsLogger()
        print("✅ Google Sheets logger initialized")
    except Exception as e:
        print(f"⚠️ Could not initialize Sheets logger: {e}")
        sheets_logger = None

    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    # Initialize Bot Data
    application.bot_data["index"] = index
    application.bot_data["sheets_logger"] = sheets_logger
    application.bot_data["conversations"] = defaultdict(list)
    
    print("✅ Bot data initialized:")
    print(f"   - Index: {application.bot_data.get('index') is not None}")
    print(f"   - Sheets logger: {application.bot_data.get('sheets_logger') is not None}")
    print(f"   - Conversations: {application.bot_data.get('conversations') is not None}")

    # --- HANDLERS REGISTRATION (Order Matters!) ---
    
    # 1. Specific Commands
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ingest", ingest_command)) 

    # 2. Button Clicks (Callbacks)
    from telegram.ext import CallbackQueryHandler
    application.add_handler(CallbackQueryHandler(handle_rating, pattern="^rate_"))

    # 3. General Messages (Must be LAST to avoid blocking commands)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))

    print("🤖 Bot is live on Telegram! Press Ctrl+C to stop.")
    application.run_polling()


if __name__ == "__main__":
    main()


'''

# ... (rest of your code)

# 1. ADD THIS FUNCTION
async def post_init(application):
    await application.bot.set_my_commands([
        ("start", "Start the bot"),
        ("ingest", "Update Knowledge Base (Admin only)")
    ])

def main():
    if not TELEGRAM_TOKEN:
        print("❌ TELEGRAM_TOKEN missing.")
        return

    # Load Index
    index = load_or_build_index()
    
    # Init Logger
    try:
        sheets_logger = SheetsLogger()
        print("✅ Sheets logger connected")
    except Exception as e:
        print(f"⚠️ Sheets logger failed: {e}")
        sheets_logger = None

    # 2. UPDATE THIS LINE
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).post_init(post_init).build()
    
    application.bot_data["index"] = index
    application.bot_data["sheets_logger"] = sheets_logger
    application.bot_data["conversations"] = defaultdict(list)

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ingest", ingest_command))
    application.add_handler(CallbackQueryHandler(handle_rating, pattern="^rate_"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))

    print("🤖 Bot is live!")
    application.run_polling()

if __name__ == "__main__":
    from telegram.ext import CallbackQueryHandler 
    main()
    '''