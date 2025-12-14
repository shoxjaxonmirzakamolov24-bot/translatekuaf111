import os
import logging
from aiogram import Bot, Dispatcher, types, executor
from aiogram.types import InputFile
import pdfplumber
from pdf2image import convert_from_path
import pytesseract
from google.cloud import translate_v2 as translate
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import tempfile
import asyncio

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Bot configuration
TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"
bot = Bot(token=TOKEN)
dp = Dispatcher(bot)

# Initialize Google Cloud Translation client
translate_client = translate.Client()

# Maximum characters per translation request (Google API limit)
MAX_CHUNK_SIZE = 5000


def extract_text_from_pdf(pdf_path):
    """Extract text from text-based PDF"""
    text = ""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        logger.error(f"Error extracting text from PDF: {e}")
    return text.strip()


def extract_text_from_image_pdf(pdf_path):
    """Extract text from image-based PDF using OCR"""
    try:
        pages = convert_from_path(pdf_path, dpi=300)
        full_text = ""
        for i, page in enumerate(pages):
            logger.info(f"Processing page {i+1}/{len(pages)} with OCR...")
            text = pytesseract.image_to_string(page, lang="eng+rus+uzb")
            full_text += text + "\n\n"
        return full_text.strip()
    except Exception as e:
        logger.error(f"Error extracting text from image PDF: {e}")
        return ""


def extract_pdf_text(pdf_path):
    """Automatically detect PDF type and extract text"""
    text = extract_text_from_pdf(pdf_path)
    if len(text) > 50:  # If substantial text exists
        logger.info("Text-based PDF detected")
        return text
    else:
        logger.info("Image-based PDF detected, using OCR...")
        return extract_text_from_image_pdf(pdf_path)


def split_text_into_chunks(text, max_size=MAX_CHUNK_SIZE):
    """Split text into chunks for API limits"""
    chunks = []
    lines = text.split('\n')
    current_chunk = ""
    
    for line in lines:
        if len(current_chunk) + len(line) + 1 <= max_size:
            current_chunk += line + "\n"
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            current_chunk = line + "\n"
    
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return chunks


def translate_text_to_uz(text):
    """Translate text to Uzbek using Google Cloud API"""
    try:
        # Split into chunks if text is too long
        chunks = split_text_into_chunks(text)
        translated_chunks = []
        
        for i, chunk in enumerate(chunks):
            logger.info(f"Translating chunk {i+1}/{len(chunks)}...")
            result = translate_client.translate(chunk, target_language='uz')
            translated_chunks.append(result['translatedText'])
        
        return "\n".join(translated_chunks)
    except Exception as e:
        logger.error(f"Translation error: {e}")
        raise


def save_text_to_pdf(text, output_path):
    """Save translated text to a formatted PDF"""
    try:
        c = canvas.Canvas(output_path, pagesize=A4)
        width, height = A4
        margin = 50
        y = height - margin
        line_height = 15
        max_width = width - 2 * margin
        
        # Try to register a Unicode font (optional, for better Uzbek support)
        # Uncomment if you have a TTF font file available
        # pdfmetrics.registerFont(TTFont('UzFont', 'path/to/font.ttf'))
        # c.setFont('UzFont', 12)
        
        lines = text.split('\n')
        
        for line in lines:
            # Handle long lines by wrapping them
            if len(line) > 100:  # If line is too long
                wrapped_lines = simpleSplit(line, 'Helvetica', 10, max_width)
            else:
                wrapped_lines = [line]
            
            for wrapped_line in wrapped_lines:
                if y < margin + line_height:  # Need new page
                    c.showPage()
                    y = height - margin
                
                # Draw text
                try:
                    c.drawString(margin, y, wrapped_line)
                except Exception:
                    # Fallback for non-ASCII characters
                    c.drawString(margin, y, wrapped_line.encode('latin-1', 'ignore').decode('latin-1'))
                
                y -= line_height
        
        c.save()
        logger.info(f"PDF saved successfully: {output_path}")
    except Exception as e:
        logger.error(f"Error saving PDF: {e}")
        raise


def translate_pdf_to_uz(pdf_path, output_pdf_path):
    """Complete pipeline: PDF → Extract → Translate → PDF"""
    logger.info("Starting PDF translation process...")
    
    # Extract text
    logger.info("Extracting text from PDF...")
    text = extract_pdf_text(pdf_path)
    
    if not text or len(text) < 10:
        raise ValueError("No text could be extracted from the PDF")
    
    logger.info(f"Extracted {len(text)} characters")
    
    # Translate
    logger.info("Translating to Uzbek...")
    translated_text = translate_text_to_uz(text)
    
    # Save to PDF
    logger.info("Saving translated PDF...")
    save_text_to_pdf(translated_text, output_pdf_path)
    
    logger.info("Translation complete!")
    return translated_text


@dp.message_handler(commands=['start', 'help'])
async def send_welcome(message: types.Message):
    """Welcome message"""
    welcome_text = (
        "🇺🇿 *PDF dan O'zbek tiliga Tarjimon*\n\n"
        "Salom! Men PDF fayllarni o'zbek tiliga tarjima qilaman.\n\n"
        "📄 Menga PDF fayl yuboring va men uni o'zbek tiliga tarjima qilaman.\n\n"
        "✅ Matn asosidagi PDFlar\n"
        "✅ Rasm asosidagi PDFlar (OCR)\n\n"
        "Faqat PDF faylni yuboring!"
    )
    await message.reply(welcome_text, parse_mode='Markdown')


@dp.message_handler(content_types=['document'])
async def handle_pdf(message: types.Message):
    """Handle PDF document uploads"""
    
    # Check if it's a PDF
    if not message.document.file_name.lower().endswith('.pdf'):
        await message.reply("⚠️ Iltimos, faqat PDF fayl yuboring!")
        return
    
    # Send processing message
    status_msg = await message.reply("⏳ PDF qayta ishlanmoqda...\nIltimos kuting...")
    
    try:
        # Download PDF
        file_id = message.document.file_id
        file = await bot.get_file(file_id)
        
        # Use temporary files
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_input:
            local_pdf = temp_input.name
            await bot.download_file(file.file_path, destination=local_pdf)
        
        # Update status
        await status_msg.edit_text("📝 Matn ajratib olinmoqda...")
        
        # Create output file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_output:
            output_pdf = temp_output.name
        
        # Translate PDF
        await status_msg.edit_text("🔄 O'zbek tiliga tarjima qilinmoqda...")
        
        # Run translation in executor to avoid blocking
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, translate_pdf_to_uz, local_pdf, output_pdf)
        
        # Send translated PDF back
        await status_msg.edit_text("📤 Tarjima tayyor! Yuborilmoqda...")
        
        output_filename = f"translated_{message.document.file_name}"
        await message.reply_document(
            InputFile(output_pdf, filename=output_filename),
            caption="✅ Tarjima tayyor! 🇺🇿"
        )
        
        # Delete status message
        await status_msg.delete()
        
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        await status_msg.edit_text(
            f"❌ Xatolik yuz berdi:\n{str(e)}\n\n"
            "Iltimos, qaytadan urinib ko'ring yoki boshqa PDF yuboring."
        )
    
    finally:
        # Cleanup temporary files
        try:
            if 'local_pdf' in locals():
                os.remove(local_pdf)
            if 'output_pdf' in locals():
                os.remove(output_pdf)
        except Exception as e:
            logger.error(f"Error cleaning up files: {e}")


@dp.message_handler(content_types=['text'])
async def handle_text(message: types.Message):
    """Handle text messages"""
    await message.reply(
        "📄 Menga PDF fayl yuboring va men uni o'zbek tiliga tarjima qilaman!\n\n"
        "/help - Yordam"
    )


if __name__ == '__main__':
    logger.info("Bot started!")
    executor.start_polling(dp, skip_updates=True)
