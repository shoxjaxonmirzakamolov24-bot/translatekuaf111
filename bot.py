#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram bot: receive PDF, extract text (pdfplumber, OCR fallback), translate (deep-translator GoogleTranslator auto->uz),
and return translated text messages (not PDF). Uses python-telegram-bot v20.5 async API.
Includes Flask health check endpoint for uptime monitoring.
"""
import os
import asyncio
import logging
from tempfile import NamedTemporaryFile
from pathlib import Path
from typing import List, Optional
from threading import Thread
from datetime import datetime

import pdfplumber
from pdf2image import convert_from_path
import pytesseract
from flask import Flask, jsonify

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# deep-translator
try:
    from deep_translator import GoogleTranslator
    GTRAN_AVAILABLE = True
except Exception:
    GTRAN_AVAILABLE = False

# Config from env
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
MAX_FILE_BYTES = int(os.environ.get("MAX_FILE_BYTES", 10 * 1024 * 1024))
TARGET_LANG = os.environ.get("TARGET_LANG", "uz")
PDF_DPI = int(os.environ.get("PDF_DPI", 200))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram.ext").setLevel(logging.WARNING)
logging.getLogger("werkzeug").setLevel(logging.WARNING)

# Flask app for health check
flask_app = Flask(__name__)
bot_start_time = datetime.now()


class Translator:

    def __init__(self):
        if not GTRAN_AVAILABLE:
            raise RuntimeError(
                "deep-translator kutubxonasi o'rnatilmagan. pip install deep-translator"
            )
        self.client = GoogleTranslator(source="auto", target=TARGET_LANG)

    def translate_chunks(self, chunks: List[str]) -> List[str]:
        out = []
        for idx, c in enumerate(chunks):
            if not c:
                out.append("")
                continue
            try:
                translated = self.client.translate(c)
                if not translated:
                    logger.warning(
                        "Empty translation for chunk %s; using original.", idx)
                    out.append(c)
                else:
                    out.append(translated)
            except Exception:
                logger.exception("Translation error on chunk %s", idx)
                out.append(c)
        return out


def chunk_text_by_chars(text: str, max_chars: int = 3000) -> List[str]:
    if not text:
        return []
    chunks = []
    idx = 0
    L = len(text)
    while idx < L:
        end = min(idx + max_chars, L)
        split_at = text.rfind("\n", idx, end)
        if split_at <= idx:
            split_at = text.rfind(" ", idx, end)
        if split_at <= idx:
            split_at = end
        chunk = text[idx:split_at].strip()
        if chunk:
            chunks.append(chunk)
        if split_at == idx:
            idx = end
        else:
            idx = split_at
    return chunks


def extract_text_page_pdfplumber(pdf_path: str, page_index: int) -> str:
    try:
        with pdfplumber.open(pdf_path) as pdf:
            page = pdf.pages[page_index]
            txt = page.extract_text()
            return txt or ""
    except Exception:
        logger.exception("pdfplumber page extraction failed for page %s",
                         page_index)
        return ""


def ocr_page_from_pdf(pdf_path: str,
                      page_number: int,
                      lang: str = "rus+eng+uzb") -> str:
    try:
        images = convert_from_path(pdf_path,
                                   dpi=PDF_DPI,
                                   first_page=page_number,
                                   last_page=page_number)
        if not images:
            return ""
        img = images[0]
        txt = pytesseract.image_to_string(img, lang=lang)
        return txt or ""
    except Exception:
        logger.exception("OCR failed for page %s", page_number)
        return ""


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Salom! PDF yuboring—men uni o'qib, ingliz/rus -> o'zbek tarjimasini matn sifatida qaytaraman. Maks 10 MB."
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "PDF yuboring. Men undagi matnni o'qib, tarjima qilib chatda yuboraman."
    )


async def send_long_text(reply_func, text: str, chunk_size: int = 3800):
    # reply_func should be an async function like update.message.reply_text
    if not text:
        await reply_func("(Bo'sh natija)")
        return
    start = 0
    L = len(text)
    while start < L:
        end = min(start + chunk_size, L)
        # try to split at newline for nicer breaks
        if end < L:
            nl = text.rfind("\n", start, end)
            if nl > start:
                end = nl + 1
        chunk = text[start:end]
        await reply_func(chunk)
        start = end
        # small pause to avoid flood limits
        await asyncio.sleep(0.1)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    doc = msg.document
    if not doc:
        await msg.reply_text("Iltimos, PDF fayl yuboring.")
        return

    if not doc.file_name.lower().endswith(".pdf"):
        await msg.reply_text("Faqat .pdf fayllarini qabul qilaman.")
        return

    if doc.file_size and doc.file_size > MAX_FILE_BYTES:
        await msg.reply_text(
            f"Fayl juda katta. Maksimum {MAX_FILE_BYTES} baytgacha ruxsat etiladi."
        )
        return

    await msg.reply_text("Fayl qabul qilindi. Yuklanmoqda...")

    tmp_pdf_path: Optional[str] = None

    try:
        tf = NamedTemporaryFile(delete=False, suffix=".pdf")
        file_obj = await context.bot.get_file(doc.file_id)
        await file_obj.download_to_drive(custom_path=tf.name)
        tmp_pdf_path = tf.name
        tf.close()
        logger.info("Downloaded PDF to %s", tmp_pdf_path)
    except Exception:
        logger.exception("Failed to download PDF")
        await msg.reply_text("Faylni yuklashda xatolik yuz berdi.")
        if tmp_pdf_path:
            Path(tmp_pdf_path).unlink(missing_ok=True)
        return

    try:
        with pdfplumber.open(tmp_pdf_path) as pdf:
            num_pages = len(pdf.pages)
    except Exception:
        logger.exception("Failed to open PDF to count pages")
        await msg.reply_text("PDFni ochishda xatolik yuz berdi.")
        Path(tmp_pdf_path).unlink(missing_ok=True)
        return

    await msg.reply_text("Matnni ajratish va tarjima qilish boshlandi...")

    pages_text: List[str] = []
    needs_ocr_pages: List[int] = []
    for i in range(num_pages):
        text = extract_text_page_pdfplumber(tmp_pdf_path, i)
        if text and text.strip():
            pages_text.append(text)
        else:
            pages_text.append("")
            needs_ocr_pages.append(i + 1)

    if needs_ocr_pages:
        await msg.reply_text(
            "Ba'zi sahifalar OCR talab qiladi. OCR ishlanmoqda...")
        for pnum in needs_ocr_pages:
            txt = await asyncio.get_running_loop().run_in_executor(
                None, ocr_page_from_pdf, tmp_pdf_path, pnum, "uzb+eng+rus")
            if not txt:
                txt = await asyncio.get_running_loop().run_in_executor(
                    None, ocr_page_from_pdf, tmp_pdf_path, pnum, "eng+rus")
            pages_text[pnum - 1] = txt or ""

    if not any(p.strip() for p in pages_text):
        await msg.reply_text("Matnni aniqlash imkoni bo'lmadi.")
        Path(tmp_pdf_path).unlink(missing_ok=True)
        return

    try:
        translator = Translator()
    except Exception:
        logger.exception("Translator init failed")
        await msg.reply_text(
            "Tarjima servisida xatolik. deep-translator o'rnatilganligini tekshiring."
        )
        Path(tmp_pdf_path).unlink(missing_ok=True)
        return

    translated_pages: List[str] = []
    try:
        loop = asyncio.get_running_loop()
        for idx, page_text in enumerate(pages_text):
            if not page_text or not page_text.strip():
                translated_pages.append("")
                continue
            chunks = chunk_text_by_chars(page_text, max_chars=3000)
            translated_chunks = await loop.run_in_executor(
                None, translator.translate_chunks, chunks)
            translated_page = "\n\n".join([c for c in translated_chunks if c])
            if not translated_page:
                translated_page = page_text
            translated_pages.append(translated_page)
            logger.info("Translated page %s/%s", idx + 1, num_pages)
    except Exception:
        logger.exception("Translation process failed")
        await msg.reply_text("Tarjima jarayonida xatolik yuz berdi.")
        Path(tmp_pdf_path).unlink(missing_ok=True)
        return

    # Prepare final text (all pages concatenated with page separators)
    final_text_parts: List[str] = []
    for i, tp in enumerate(translated_pages):
        header = f"--- Sahifa {i+1} / {len(translated_pages)} ---\n"
        final_text_parts.append(header + (tp.strip() or "(bo'sh sahifa)"))
    final_text = "\n\n".join(final_text_parts).strip()

    # Send as plain text messages (chunked)
    try:
        await msg.reply_text("Tarjima tugadi. Matn sifatida yuborilmoqda...")
        await send_long_text(msg.reply_text, final_text, chunk_size=3800)
    except Exception:
        logger.exception("Failed to send translated text")
        await msg.reply_text(
            "Tarjima qilingan matnni yuborishda xatolik yuz berdi.")
    finally:
        if tmp_pdf_path:
            Path(tmp_pdf_path).unlink(missing_ok=True)


@flask_app.route('/health')
def health_check():
    """Health check endpoint for uptime monitoring"""
    uptime = datetime.now() - bot_start_time
    return jsonify({
        'status': 'ok',
        'service': 'telegram-pdf-translator-bot',
        'uptime_seconds': int(uptime.total_seconds()),
        'timestamp': datetime.now().isoformat()
    })


@flask_app.route('/')
def index():
    """Root endpoint"""
    return jsonify({
        'service': 'Telegram PDF Translator Bot',
        'status': 'running',
        'endpoints': {
            'health': '/health'
        }
    })


def run_flask():
    """Run Flask server in a separate thread"""
    flask_app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)


def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN muhit o'zgaruvchisi o'rnatilmagan.")
    
    # Start Flask health check server in background thread
    flask_thread = Thread(target=run_flask, daemon=True)
    flask_thread.start()
    logger.info("Health check server started on http://0.0.0.0:5000")
    
    # Start Telegram bot
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    logger.info("Bot ishga tushdi...")
    app.run_polling()


if __name__ == "__main__":
    main()
