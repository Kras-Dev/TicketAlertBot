import os
import sys
import logging
import asyncio
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher

from config.config import FILE_PATH, SUBSCRIBERS_FILE, REQUESTS_FILE, URL, BUTTON_XPATH, LOG_FILE
from handlers import routes
from utils.files_utils import get_subscribers, read_status, get_info_requests,\
    save_status
from utils.telegram_utils import fetch_updates, process_updates, notify_subscribers, \
    notify_info_requesters, notify_based_on_status
from utils.http_utils import fetch_page, parse_date
from utils.selenium_utils import SeleniumDriver

if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')
if BOT_TOKEN is None:
    raise RuntimeError("BOT_TOKEN is not set in environment variables")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(name)s %(levelname)s: %(message)s',
    filename=LOG_FILE,
    filemode='a',
)

async def main():
    """
    Основная корутина:
    - обрабатывает входящие обновления Telegram (подписки)
    - парсит сайт на предмет новой даты билетов
    - проверяет наличие билетов через Selenium
    - рассылает сообщения подписчикам
    """
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(routes.router)
    try:
        # Получаем и обрабатываем накопленные команды /start, /info
        offset = None
        while True:
            updates = await fetch_updates(bot, offset)
            if not updates:
                break
            await process_updates(updates, dp, bot)
            offset = updates[-1].update_id + 1

        subscribers = get_subscribers(SUBSCRIBERS_FILE)
        info_requests = get_info_requests(REQUESTS_FILE)

        html = fetch_page(URL)
        new_date = parse_date(html)
        print("new date", new_date)
        if not new_date:
            logging.info("Дата не найдена на странице.")
            return

        # Читаем предыдущую дату из файла (статус билетов не храним)
        previous_status = read_status(FILE_PATH)
        previous_date = previous_status.get("date") if previous_status else None

        if previous_date != new_date:
            # Дата изменилась - уведомляем ВСЕХ подписчиков
            logging.info(f"Дата изменилась: {previous_date} -> {new_date}")
            await notify_subscribers(subscribers, f"Новая дата билетов: {new_date} \n {URL}", BOT_TOKEN)
            if info_requests:
                await notify_info_requesters(info_requests, f"Новая дата: {new_date}", BOT_TOKEN)
        elif info_requests:
            # Дата не изменилась, но есть запросы info - уведомляем их
            logging.info(f"Дата не изменилась: {new_date}, уведомляем info_requests")
            await notify_info_requesters(info_requests, f"Текущая дата: {new_date} \n {URL}", BOT_TOKEN)

    finally:
        await bot.session.close()




def run():
    asyncio.run(main())

if __name__ == "__main__":
    run()
