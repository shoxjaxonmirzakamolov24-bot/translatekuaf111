# Telegram PDF to Uzbek Translator Bot

## Overview
This is a Telegram bot that translates PDF files from English and Russian to Uzbek language. The bot accepts PDF files (up to 10MB), extracts text using pdfplumber or OCR (via Tesseract), translates the content using Google Translate (through deep-translator library), and returns the translated text as a .txt file.

## Current State
- **Status**: Fully configured and ready to use
- **Language**: Python 3.11
- **Main File**: `bot.py`
- **Bot Type**: Telegram bot (long-running service)

## Project Architecture

### Core Components
1. **PDF Processing**:
   - Primary: `pdfplumber` for text extraction from digital PDFs
   - Fallback: `pytesseract` + `pdf2image` for OCR on scanned PDFs
   - System dependencies: `poppler` (PDF rendering) and `tesseract` (OCR)

2. **Translation**:
   - Library: `deep-translator` v1.11.4 (Google Translate backend)
   - No API key required
   - Chunks text into 3000-character segments for reliable translation
   - Auto-detects source language, translates to Uzbek

3. **Telegram Integration**:
   - Library: `python-telegram-bot` v20.5
   - Polling mode (constantly running)
   - Handles `/start`, `/help` commands and document uploads

### File Structure
```
.
├── bot.py              # Main bot application
├── requirements.txt    # Python dependencies
├── README.md          # Original project documentation (Uzbek)
├── .gitignore         # Python-specific gitignore
└── replit.md          # This file
```

## Configuration

### Environment Variables
- **TELEGRAM_BOT_TOKEN** (required): Bot token from @BotFather - stored as a secret
- **MAX_FILE_BYTES** (optional): Maximum file size in bytes (default: 10MB)
- **PDF_DPI** (optional): DPI for PDF to image conversion (default: 200)

### Workflow
- **Name**: Telegram Bot
- **Command**: `python bot.py`
- **Type**: Console (long-running background service)
- **Purpose**: Runs the Telegram bot continuously to respond to messages

## Recent Changes (2025-11-22)
1. Replaced `googletrans==4.0.0-rc1` with `deep-translator==1.11.4` to resolve dependency conflicts with `python-telegram-bot`
2. Updated bot.py to use deep-translator's GoogleTranslator API
3. Installed system dependencies: poppler and tesseract for PDF processing and OCR
4. Configured Telegram Bot workflow for continuous operation
5. Added comprehensive .gitignore for Python projects
6. Created replit.md documentation

## How to Use

### For Users
1. The bot is now running and ready to receive messages
2. Open Telegram and find your bot (using the username you set with @BotFather)
3. Send `/start` to begin
4. Upload a PDF file (English or Russian text, max 10MB)
5. Wait for the bot to process and translate
6. Receive the translated text as a .txt file

### For Developers
- The bot runs automatically via the "Telegram Bot" workflow
- Check console logs to see bot activity and any errors
- Tesseract supports multiple languages (rus, eng, uzb) for OCR
- Translation happens in chunks to handle large documents

## Dependencies

### Python Packages
- python-telegram-bot==20.5 - Telegram Bot API wrapper
- pdfplumber==0.7.5 - PDF text extraction
- pdf2image==1.16.3 - PDF to image conversion
- pytesseract==0.3.10 - OCR wrapper for Tesseract
- Pillow==9.5.0 - Image processing
- deep-translator==1.11.4 - Translation library

### System Dependencies
- poppler - PDF rendering utilities
- tesseract - OCR engine with language packs

## Notes
- The bot uses polling mode, so it needs to run continuously
- OCR requires Tesseract language data for Russian, English, and Uzbek
- Translation is performed using Google Translate's free API (via deep-translator)
- Large PDFs may take time to process due to OCR and translation
- Temporary files are created during processing and cleaned up automatically
