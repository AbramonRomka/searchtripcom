import os
import re
import time
import json
import random
import urllib.request
from urllib.parse import urlunsplit
from playwright.sync_api import sync_playwright

TELEGRAM_TOKEN = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
TELEGRAM_CHAT_ID = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()

URLS = [
    {
        "name": "2001",
        "hotel": 180000,
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-20&returndate=2027-04-01&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772902"
    },
    {
        "name": "2708",
        "hotel": 180000,
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-27&returndate=2027-04-08&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772902"
    },
    {
        "name": "2709",
        "hotel": 196000,
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-27&returndate=2027-04-09&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772902"
    },
    {
        "name": "2710",
        "hotel": 214000,
        "url": "https://ru.trip.com/flights/showfarefirst?curr=RUB&to=list&flighttype=d&dcity=LED&acity=SHA&startdate=2027-03-27&returndate=2027-04-10&class=y&quantity=1&sort=price&transfer_type=0&from=pricealert&lowpricesource=lowPriceSubscribe&subsid=99772902"
    }
]


def format_rub(amount):
    return f"{int(amount):,} ₽".replace(",", " ")


def get_min_price(context, url, max_retries=3):
    last_error = "Не дождались загрузки списка"

    for attempt in range(1, max_retries + 1):
        page = context.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)

            if "verify.trip.com" in page.url:
                last_error = "Блокировка капчей (verify.trip.com)"
                page.close()
                time.sleep(5)
                continue

            # Ждём появления цены до 35 секунд
            page.wait_for_selector('[data-testid="flight_price_1-0"], span[data-price]', timeout=35000)
            time.sleep(3)  # Даём 3 секунды на финальное применение сортировки по возрастанию цены

            el = page.query_selector('[data-testid="flight_price_1-0"]')
            if not el:
                el = page.query_selector('span[data-price]')

            if el:
                raw_price = el.get_attribute("data-price")
                if raw_price and raw_price.isdigit():
                    page.close()
                    return int(raw_price)
                clean_text = re.sub(r'\D', '', el.inner_text())
                if clean_text:
                    page.close()
                    return int(clean_text)

            last_error = "Не удалось найти тег цены"
        except Exception as e:
            if "verify.trip.com" in page.url:
                last_error = "Блокировка капчей (verify.trip.com)"
            elif "Timeout" in str(e):
                last_error = "Не дождались загрузки списка"
            else:
                last_error = f"Ошибка: {str(e)[:40]}"
        finally:
            if not page.is_closed():
                page.close()

        # Если попытка не удалась — ждём перед повтором
        if attempt < max_retries:
            time.sleep(random.uniform(5, 8))

    return f"{last_error} (после {max_retries} попыток)"


def send_telegram(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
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
    results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            locale="ru-RU"
        )

        # Прогреваем сессию на главной странице
        warmup_page = context.new_page()
        try:
            warmup_page.goto("https://ru.trip.com/", wait_until="domcontentloaded", timeout=30000)
            time.sleep(4)
        except Exception:
            pass
        finally:
            warmup_page.close()

        for i, item in enumerate(URLS):
            ticket_price = get_min_price(context, item["url"], max_retries=3)

            if isinstance(ticket_price, int):
                flights_total = ticket_price * 2
                hotel_price = item["hotel"]
                trip_total = flights_total + hotel_price
                results.append(
                    f"• <a href='{item['url']}'>{item['name']}</a>: <b>{format_rub(trip_total)}</b> "
                    f"(билеты: {format_rub(ticket_price)} × 2 + отель: {format_rub(hotel_price)})"
                )
            else:
                results.append(f"• <a href='{item['url']}'>{item['name']}</a>: <b>{ticket_price}</b>")

            # Небольшая пауза между разными датами, чтобы Trip.com не ограничивал скорость выдачи
            if i < len(URLS) - 1:
                time.sleep(random.uniform(4, 7))

        browser.close()

    final_message = "\n".join(results)
    print(final_message)
    send_telegram(final_message)


if __name__ == "__main__":
    main()
