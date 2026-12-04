import os
import re
import time
import requests
from playwright.sync_api import sync_playwright

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

URLS = [
    {
        "name": "29 мар – 9 апр",
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-29&returndate=2027-04-09&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772903"
    },
    {
        "name": "30 мар – 10 апр",
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-30&returndate=2027-04-10&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772906"
    },
    {
        "name": "31 мар – 11 апр",
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-31&returndate=2027-04-11&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772903"
    },
    {
        "name": "1 апр – 11 апр",
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-04-01&returndate=2027-04-11&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99771902"
    }
]

def get_min_price(page, url):
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        # Ждём 12 секунд, чтобы Trip.com успел подгрузить выдачу авиакомпаний
        time.sleep(12)
        
        text = page.inner_text("body")
        # Ищем цены в рублях (формат вроде "73 244 ₽" или "73244 ₽" или "RUB 73 244")
        matches = re.findall(r'(?:₽|RUB)\s*([\d\s\u00a0]+)|([\d\s\u00a0]+)\s*(?:₽|RUB)', text)
        
        prices = []
        for m1, m2 in matches:
            raw = m1 or m2
            clean = re.sub(r'\D', '', raw)
            if clean:
                val = int(clean)
                # Отсекаем случайные мелкие цифры и оставляем реалистичный диапазон цен на билеты
                if 20000 <= val <= 500000:
                    prices.append(val)
                    
        if prices:
            return f"{min(prices):,} ₽".replace(",", " ")
        return "Не удалось распознать цену (возможно, капча или долгая загрузка)"
    except Exception as e:
        return f"Ошибка: {str(e)[:50]}"

def send_telegram(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Не заданы TELEGRAM_TOKEN или TELEGRAM_CHAT_ID")
        return
    api_url = f"https://telegram.org{TELEGRAM_TOKEN}/sendMessage"
    requests.post(api_url, json={
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    })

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
