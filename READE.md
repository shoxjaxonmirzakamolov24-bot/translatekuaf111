# Telegram PDF Translator Bot

PDF faylni qabul qiluvchi, pdfplumber bilan matnni ajratib, kerak bo'lsa OCR (pytesseract) bajarib, deep-translator (GoogleTranslator) yordamida ingliz/rus -> o'zbek tarjima qilib yangi PDF qaytaruvchi bot.

Minimal talablar:
- Python 3.10+ (3.11 tavsiya qilinadi)
- poppler-utils (pdf2image uchun)
- tesseract-ocr (va tesseract tillari: eng, rus)
- DejaVu yoki boshqa Unicode TTF shrift (FPDF uchun)

O'rnatish (Ubuntu/Debian misol):
```bash
sudo apt-get update
sudo apt-get install -y poppler-utils tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng fonts-dejavu-core
pip install -r requirements.txt
```

Konfiguratsiya:
- `.env` faylini yarating yoki muhit o'zgaruvchilarini sozlang:
  - TELEGRAM_BOT_TOKEN - bot token
  - MAX_FILE_BYTES - optional, default 10485760 (10 MB)
  - TARGET_LANG - default `uz`
  - PDF_DPI - pdf2image uchun dpi (default 200)

Ishga tushirish:
```bash
export TELEGRAM_BOT_TOKEN="11111:AAAA..."
python telegram_pdf_translator_bot.py
```

Docker:
- Dockerfile va docker-compose.yml bilan konteynerda ishga tushirish mumkin (Dockerfile tizim paketlarini o'rnatadi).

Muammolar va tavsiyalar:
- Tesseract uchun `uz` (uzb) til paketi ba'zi distribyutlarda mavjud bo'lmasligi mumkin; agar mavjud bo'lmasa OCR uchun `eng+rus` qo'llaniladi.
- FPDF bilan to'liq UTF-8 qo'llab-quvvatlash uchun TTF shrift (DejaVuSans) qo'shildi. Agar PDFda belgilardagi muammo bo'lsa, tizimga DejaVu shriftini o'rnating yoki custom TTF yo'lini ko'rsating.

```


```name=.env.example
# TELEGRAM_BOT_TOKEN=111111:AAAAAAAAAAAAAAAAAAAAAAAAAAAA
MAX_FILE_BYTES=10485760
TARGET_LANG=uz
PDF_DPI=200
```


```name=Dockerfile
FROM python:3.11-slim

ENV DEBIAN_FRONTEND=noninteractive

# system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    poppler-utils \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-rus \
    fonts-dejavu-core \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# copy code
COPY . .

ENV PYTHONUNBUFFERED=1

CMD ["python", "telegram_pdf_translator_bot.py"]
```


```name=docker-compose.yml
version: "3.8"
services:
  bot:
    build: .
    restart: unless-stopped
    environment:
      - TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}
      - MAX_FILE_BYTES=${MAX_FILE_BYTES:-10485760}
      - TARGET_LANG=${TARGET_LANG:-uz}
      - PDF_DPI=${PDF_DPI:-200}
    volumes:
      - ./data:/app/data
```


```name=Procfile
web: python telegram_pdf_translator_bot.py
```


```name=start.sh
#!/usr/bin/env bash
# Simple launcher
set -euo pipefail

if [ -z "${TELEGRAM_BOT_TOKEN:-}" ]; then
  echo "TELEGRAM_BOT_TOKEN muhit o'zgaruvchisi o'rnatilmagan. .env dan yuklang yoki export qiling."
  exit 1
fi

python telegram_pdf_translator_bot.py
```


```name=telegram_pdf_translator.service
[Unit]
Description=Telegram PDF Translator Bot
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/your/app
Environment=TELEGRAM_BOT_TOKEN=your_token_here
ExecStart=/usr/bin/python3 /path/to/your/app/telegram_pdf_translator_bot.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Agar xohlasangiz, loyiha ichidagi boshqa maxsus fayllarni (masalan, logger konfiguratsiyasi yoki alohida modulga bo'lingan kod) ham moslab bera olaman — qaysi fayllar qolganini ayting yoki repo URL yuboring.