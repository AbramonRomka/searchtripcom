import os
import re
import time
import requests
from playwright.sync_api import sync_playwright

RAW_TOKEN = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
TELEGRAM_CHAT_ID = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()

URLS = [
    {
        "name": "29 мар – 9 апр",
        "url": "https://trip.com"
    },
    {
        "name": "30 мар – 10 апр",
        "url": "https://trip.com"
    },
    {
        "name": "31 мар – 11 апр",
        "url": "https://trip.com"
    },
    {
        "name": "1 апр – 11 апр",
        "url": "https://trip.com"
    }
]

def get_min_price(page, url):
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        time.sleep(12)
        
        text = page.inner_text("body")
        matches = re.findall(r'(?:₽|RUB)\s*([\d\s\u00a0]+)|([\d\s\u00a0]+)\s*(?:₽|RUB)', text)
        
        prices = []
        for m1, m2 in matches:
            raw = m1 or m2
            clean = re.sub(r'\D', '', raw)
            if clean:
                val = int(clean)
                if 20000 <= val <= 500000:
                    prices.append(val)
                    
        if prices:
            return f"{min(prices):,} ₽".replace(",", " ")
        return "Не удалось распознать цену"
    except Exception as e:
        return f"Ошибка: {str(e)[:50]}"

def send_telegram(message):
    # Ищем в секрете именно шаблон токена: цифры:буквы_и_символы
    match = re.search(r'(\d{8,12}:[A-Za-z0-9_-]{30,45})', RAW_TOKEN)
    if not match:
        print(f"ОШИБКА: В TELEGRAM_TOKEN не найден валидный токен! Длина полученной строки: {len(RAW_TOKEN)}")
        return
    if not TELEGRAM_CHAT_ID:
        print("ОШИБКА: Не задан TELEGRAM_CHAT_ID")
        return

    clean_token = match.group(1)
    api_url = f"https://telegram.org{clean_token}/sendMessage"
    
    resp = requests.post(api_url, json={
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    })
    print("Статус Telegram:", resp.status_code, resp.text)

def main():
    results = ["✈️ <b>Мониторинг цен СПб — Шанхай (Trip.com):</b>\n"]
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            locale="ru-RU"
        )
        page = context.new_page()
        
        for item in URLS:
            price = get_min_price(page, item["url"])
            results.append(f"• <a href='{item['url']}'>{item['name']}</a>: <b>{price}</b>")
            
        browser.close()
        
    final_message = "\n".join(results)
    print(final_message)
    send_telegram(final_message)

if __name__ == "__main__":
    main()
