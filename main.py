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
from telegram import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

import asyncio
from ingest_service import rebuild_index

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
from ingest_service import rebuild_index, SYSTEM_PROMPT # Import the prompt here!
from links_mapping import get_link_for_file

load_dotenv()

# for the memory
from collections import defaultdict
# from ingest import ingest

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


# ---------------------------------------------------------
# 2. STARTUP: Load or Build Index
# ---------------------------------------------------------
'''
def load_or_build_index():
    print("🔄 Connecting to Pinecone...", flush=True) # flush=True forces logs to show
    if not all([GEMINI_API_KEY, PINECONE_API_KEY, LLAMA_CLOUD_API_KEY]):
        print("❌ Error: Missing API keys.", flush=True)
        return None

    Settings.embed_model = GeminiEmbedding(model_name="models/gemini-embedding-001", api_key=GEMINI_API_KEY)
    Settings.llm = Gemini(
        model="models/gemini-2.5-flash-lite", 
        api_key=GEMINI_API_KEY, 
        system_prompt=SYSTEM_PROMPT, 
        temperature=0)

    try:
        # Connect Pinecone
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        # --- THE FIX: Check if index exists first ---
        existing_indexes = [i.name for i in pc.list_indexes()]
        if PINECONE_INDEX_NAME not in existing_indexes:
            print(f"⚠️ Index '{PINECONE_INDEX_NAME}' not found. Bot starting in maintenance mode.", flush=True)
            return None # Return None instead of crashing
        # --------------------------------------------

        pinecone_index = pc.Index(PINECONE_INDEX_NAME)
        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        storage_context = StorageContext.from_defaults(vector_store=vector_store)

        stats = pinecone_index.describe_index_stats()
        if stats.total_vector_count == 0:
            print("⚠️ Index is empty! Please run /ingest.", flush=True)
        
        print("✅ Index loaded.", flush=True)
        return VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_context)
        
    except Exception as e:
        print(f"❌ Error in load_or_build_index: {e}", flush=True)
        return None
'''

# main.py
'''
def load_or_build_index():
    print("🔄 Connecting to Pinecone...", flush=True)
    if not all([GEMINI_API_KEY, PINECONE_API_KEY, LLAMA_CLOUD_API_KEY]):
        print("❌ Error: Missing API keys.", flush=True)
        return None

    # 👇 FIXED: Added output_dimensionality=768
    Settings.embed_model = GeminiEmbedding(
        model_name="models/gemini-embedding-001", 
        api_key=GEMINI_API_KEY
        # output_dimensionality=768  # <--- CRITICAL FIX
    )
    
    Settings.llm = Gemini(
        model="models/gemini-2.5-flash-lite", 
        api_key=GEMINI_API_KEY, 
        system_prompt=SYSTEM_PROMPT, 
        temperature=0
    )

    try:
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        # Check index exists
        existing_indexes = [i.name for i in pc.list_indexes()]
        if PINECONE_INDEX_NAME not in existing_indexes:
            print(f"⚠️ Index '{PINECONE_INDEX_NAME}' not found.", flush=True)
            return None 

        pinecone_index = pc.Index(PINECONE_INDEX_NAME)
        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        storage_context = StorageContext.from_defaults(vector_store=vector_store)

        stats = pinecone_index.describe_index_stats()
        if stats.total_vector_count == 0:
            print("⚠️ Index is empty! Please run /ingest.", flush=True)
        
        print("✅ Index loaded.", flush=True)
        return VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_context)
        
    except Exception as e:
        print(f"❌ Error in load_or_build_index: {e}", flush=True)
        return None
'''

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

# 3. UPDATE THE FUNCTION
def load_or_build_index():
    print("🔄 Connecting to Pinecone...", flush=True)
    if not all([GEMINI_API_KEY, PINECONE_API_KEY, LLAMA_CLOUD_API_KEY]):
        print("❌ Error: Missing API keys.", flush=True)
        return None

    # 👇 USE THE CUSTOM CLASS (It creates 768 vectors for queries)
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

    try:
        pc = Pinecone(api_key=PINECONE_API_KEY)
        
        # Check index exists
        existing_indexes = [i.name for i in pc.list_indexes()]
        if PINECONE_INDEX_NAME not in existing_indexes:
            print(f"⚠️ Index '{PINECONE_INDEX_NAME}' not found.", flush=True)
            return None 

        pinecone_index = pc.Index(PINECONE_INDEX_NAME)
        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        storage_context = StorageContext.from_defaults(vector_store=vector_store)

        stats = pinecone_index.describe_index_stats()
        if stats.total_vector_count == 0:
            print("⚠️ Index is empty! Please run /ingest.", flush=True)
        
        print("✅ Index loaded.", flush=True)
        return VectorStoreIndex.from_vector_store(vector_store, storage_context=storage_context)
        
    except Exception as e:
        print(f"❌ Error in load_or_build_index: {e}", flush=True)
        return None

# -----------------------------
# Logic: Load or Build Index - previous one
# -----------------------------


# -----------------------------
# Telegram Handlers
# -----------------------------
# async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
#     await update.message.reply_text("Привіт! Я ваш HR-помічник. Запитайте мене про документи.")



'''
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Привіт! Я Ваш помічник по внутрішнім інструкціям. Не довіряйте мені на 100%, перевіряйте інформацію в якій сумніваєтесь." \
    "Чітко формулюйте запитання та питайте посилання на інстукції в ClickUp для точної інформації.")
'''

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    # Check if authorized
    if user_id in context.bot_data.get("verified_users", []):
        # This is where your original intro message goes!
        await update.message.reply_text(
            "Привіт! Я Ваш помічник по внутрішнім інструкціям. "
            "Не довіряйте мені на 100%, перевіряйте інформацію в якій сумніваєтесь. "
            "Чітко формулюйте запитання та питайте посилання на інструкції в ClickUp для точної інформації."
        )
        return

    # If NOT authorized, show the security gate
    contact_button = KeyboardButton(text="Надіслати номер телефону 📱", request_contact=True)
    reply_markup = ReplyKeyboardMarkup([[contact_button]], one_time_keyboard=True, resize_keyboard=True)
    
    await update.message.reply_text(
        "Вітаю! Цей бот доступний лише для співробітників компанії.\n"
        "Будь ласка, підтвердіть свою особу через номер телефону, щоб продовжити.",
        reply_markup=reply_markup
    )

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    contact = update.message.contact
    user_id = update.effective_user.id
    phone = contact.phone_number.replace("+", "")

    sheets_logger = context.bot_data.get("sheets_logger")
    
    if sheets_logger and sheets_logger.is_phone_authorized(phone):
        if "verified_users" not in context.bot_data:
            context.bot_data["verified_users"] = []
        
        context.bot_data["verified_users"].append(user_id)
        
        await update.message.reply_text("✅ Авторизація успішна!", reply_markup=ReplyKeyboardRemove())
        
        # Send the "Disclaimer" right now so they can start immediately
        await update.message.reply_text(
            "Привіт! Я Ваш помічник по внутрішнім інструкціям. "
            "Не довіряйте мені на 100%, перевіряйте інформацію в якій сумніваєтесь. "
            "Я готовий відповідати на ваші питання!"
        )
    else:
        await update.message.reply_text(
            "❌ Вибачте, ваш номер не знайдено в базі. Зверніться до адміністратора.",
            reply_markup=ReplyKeyboardRemove()
        )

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

    
    def _init_headers(self):
        """Create headers if sheet is empty"""
        try:
            if not self.sheet.row_values(1):
                headers = ['N', 'Date', 'Time', 'User ID', 'Username', 'Question', 'Answer', 'Rating']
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
                # username or "N/A",
                "null",
                question,
                answer,  # Truncate long answers
                ""  # Rating (empty initially)  # Feedback (empty initially)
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
        
    def is_phone_authorized(self, phone_number):
        """Check if phone number exists in 'Staff' tab"""
        try:
            # Open the 'Staff' tab
            staff_sheet = self.client.open_by_key(self.sheet_id).worksheet("Staff")
            # Get all phone numbers from Column С (index 3)
            authorized_numbers = staff_sheet.col_values(3) 
            
            # Clean the input phone (remove + if present)
            clean_phone = str(phone_number).replace("+", "")
            
            return clean_phone in authorized_numbers
        except Exception as e:
            print(f"❌ Error checking authorization: {e}")
            return False

async def answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_q = update.message.text
    user_id = update.effective_user.id
    
    # 1. Security Check
    if user_id not in context.bot_data.get("verified_users", []):
        await update.message.reply_text("🔒 Доступ обмежено.")
        return
    
    # 2. Index Check
    if not context.bot_data.get("index"):
        await update.message.reply_text("⚠️ Індекс відсутній. Запустіть /ingest")
        return

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    try:
        # 3. Query Engine
        query_engine = context.bot_data["index"].as_query_engine(
            similarity_top_k=10, # Increased context
            response_mode="compact",
            node_postprocessors=[SimilarityPostprocessor(similarity_cutoff=0.55)]
        )
        response = query_engine.query(user_q)
        
        # 4. Process AI Text (Escape HTML characters for safety)
        ai_text = str(response).strip()
        # We replace < and > to ensure the AI doesn't accidentally break HTML formatting
        ai_text = ai_text.replace("<", "&lt;").replace(">", "&gt;")
        
        # 5. PROGRAMMATIC SOURCE APPENDING
        #found_sources = set()
        #for node in response.source_nodes:
           # file_name = node.node.metadata.get("file_name", None)
           # if file_name:
           #     found_sources.add(file_name)

        found_sources = []
        seen_files = set() # To avoid duplicates

        # response.source_nodes is already sorted by score (highest first)
        for node in response.source_nodes:
            file_name = node.node.metadata.get("file_name", None)
            score = node.score if node.score else 0
            print(f"📄 Node File: {node.node.metadata.get('file_name')} | Score: {node.score}", flush=True)
            
            # Logic: If file exists and we haven't listed it yet
            if file_name and file_name not in seen_files:
                found_sources.append(file_name)
                seen_files.add(file_name)
                
                # STOP if we already found 3 unique sources
                if len(found_sources) >= 10:
                    break

        # 6. Format Final Response
        final_response = ai_text

        if found_sources:
            # Use the mapper function we imported
            links_html = "\n".join([f"🔗 {get_link_for_file(name)}" for name in found_sources])
            
            # We use HTML tags <b> and <i> because we are switching to HTML mode
            final_response += f"\n\n<b>Джерела:</b>\n{links_html}"
        else:
            final_response += "\n\n<i>(Джерело не визначено автоматично)</i>"

        # 7. SEND WITH HTML PARSE MODE (Crucial Change!)
        await update.message.reply_text(
            final_response, 
            parse_mode="HTML", 
            disable_web_page_preview=True # Keeps chat clean
        )
        
        # 8. Logging
        sheets_logger = context.bot_data.get("sheets_logger")
        if sheets_logger:
            row_number = sheets_logger.log_interaction(
                user_id, "User", user_q, final_response
            )
            if row_number: context.user_data['last_interaction_row'] = row_number

        # 9. Rating
        keyboard = [[InlineKeyboardButton(f"{i}⭐", callback_data=f"rate_{i}") for i in range(1, 6)]]
        await update.message.reply_text("Оцініть відповідь:", reply_markup=InlineKeyboardMarkup(keyboard))

    except Exception as e:
        print(f"❌ Error in answer: {e}", flush=True)
        # Fallback: Send plain text if HTML fails
        await update.message.reply_text("Вибачте, сталася технічна помилка при форматуванні.")


async def ingest_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin command to rebuild the knowledge base."""
    user_id = update.effective_user.id
    
    # Check if user is Admin
    if user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ У вас немає відповідних прав для виконання цієї команди.")
        return

    status_msg = await update.message.reply_text("⏳ Починаю оновлення бази знань... Зачекайте.")
    
    # Run the blocking ingestion in a separate thread so the bot doesn't freeze
    loop = asyncio.get_running_loop()
    try:
        # Calls the function from ingest_service.py
        new_index = await loop.run_in_executor(None, rebuild_index)
        
        # Hot-swap the index in the running bot
        context.bot_data["index"] = new_index
        
        await status_msg.edit_text("✅ Базу знань успішно оновлено! Нові дані вже доступні.")
    except Exception as e:
        await status_msg.edit_text(f"❌ Помилка під час оновлення: {str(e)}")



def main():
    print("🚀 Starting Bot...", flush=True)
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Missing TELEGRAM_TOKEN.")

    # 1. Load Resources
    index = load_or_build_index()

    if index is None:
        print("⚠️ Bot started without index. You MUST run /ingest to fix this.", flush=True)
        # We do NOT return here. We continue so the bot comes online.

    # 2. Initialize Logger
    try:
        sheets_logger = SheetsLogger()
        print("✅ Google Sheets logger initialized", flush=True)
    except Exception as e:
        print(f"⚠️ Could not initialize Sheets logger: {e}", flush=True)
        sheets_logger = None

    # 3. Build Application
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    # 4. Initialize Bot Data
    # We assign 'index' even if it is None. The ingest command will update this later.
    application.bot_data["index"] = index 
    application.bot_data["sheets_logger"] = sheets_logger
    application.bot_data["conversations"] = defaultdict(list)
    application.bot_data["verified_users"] = [] 
    
    print("✅ Bot data initialized.", flush=True)

    # 5. Register Handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ingest", ingest_command))
    application.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    
    from telegram.ext import CallbackQueryHandler 
    application.add_handler(CallbackQueryHandler(handle_rating, pattern="^rate_"))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, answer))

    print("🤖 Bot is live!", flush=True)
    application.run_polling()


if __name__ == "__main__":
    main()