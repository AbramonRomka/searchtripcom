import os
import re
import time
import json
import urllib.request
from urllib.parse import urlunsplit
from playwright.sync_api import sync_playwright

TELEGRAM_TOKEN = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
TELEGRAM_CHAT_ID = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()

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
        
        if "://trip.com" in page.url:
            return "Блокировка капчей (://trip.com)"

        # Ждём появления первой карточки с ценой рейса (до 20 секунд)
        try:
            page.wait_for_selector('[data-testid="flight_price_1-0"], span[data-price]', timeout=20000)
            time.sleep(2) # Даём 2 секунды на финальное обновление сортировки по цене
        except Exception:
            if "://trip.com" in page.url:
                return "Блокировка капчей (://trip.com)"
            return "Не дождались загрузки списка рейсов"

        # 1. Приоритетно берём именно flight_price_1-0 (первый рейс в выдаче)
        el = page.query_selector('[data-testid="flight_price_1-0"]')
        if not el:
            # 2. Запасной вариант — первый элемент с data-price на странице
            el = page.query_selector('span[data-price]')

        if el:
            raw_price = el.get_attribute("data-price")
            if raw_price and raw_price.isdigit():
                return f"{int(raw_price):,} ₽".replace(",", " ")
            # Если атрибута data-price нет, берём текст внутри тега
            clean_text = re.sub(r'\D', '', el.inner_text())
            if clean_text:
                return f"{int(clean_text):,} ₽".replace(",", " ")

        return "Не удалось найти тег цены"
    except Exception as e:
        return f"Ошибка: {str(e)[:50]}"


def send_telegram(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("ОШИБКА: Не заданы секреты")
        return

    full_url = urlunsplit(("https", "api.telegram.org", f"/bot{TELEGRAM_TOKEN}/sendMessage", "", ""))
    payload = json.dumps({
        "chat_id": TELEGRAM_CHAT_ID,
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
        print("Отправлено в Telegram:", resp.status)

def main():
    results = ["✈️ <b>Мониторинг цен СПб — Шанхай (Trip.com):</b>\n"]
    
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            locale="ru-RU",
            viewport={"width": 1920, "height": 1080}
        )
        context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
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
