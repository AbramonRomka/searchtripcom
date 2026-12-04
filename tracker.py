import re
import time
import json
import urllib.request
from playwright.sync_api import sync_playwright

# ВСТАВЬТЕ ВАШИ ДАННЫЕ ВНУТРЬ КАВЫЧЕК НИЖЕ:
TELEGRAM_TOKEN = "7009172505:AAG0fWDJXyGLLEsRbqkA1DfwBRuaJxgySQI"
TELEGRAM_CHAT_ID = "1089472484"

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
    token = TELEGRAM_TOKEN.strip()
    chat_id = str(TELEGRAM_CHAT_ID).strip()

    full_url = f"https://telegram.org{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }).encode("utf-8")

    req = urllib.request.Request(
        full_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        print("Ответ Telegram:", resp.read().decode("utf-8"))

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
