import os
import logging

from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("Не задана переменная окружения BOT_TOKEN")

KEYBOARD = [
    ["Стрижка", "Бритьё"],
    ["Борода", "Услуги и цены"],
    ["Контакты"],
]
REPLY_MARKUP = ReplyKeyboardMarkup(KEYBOARD, resize_keyboard=True)

PRICES = (
    "Услуги и цены:\n"
    "- Мужская стрижка - 1200 руб.\n"
    "- Стрижка машинкой - 800 руб.\n"
    "- Бритьё головы - 900 руб.\n"
    "- Оформление бороды - 700 руб.\n"
    "- Комплекс (стрижка + борода) - 1700 руб."
)

CONTACTS = (
    "Контакты барбершопа Топор:\n"
    "- Адрес: ул. Ленина, 10\n"
    "- Телефон: +7 (900) 000-00-00\n"
    "- Часы работы: ежедневно с 10:00 до 21:00"
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Здравствуйте! Это барбершоп Топор.\n"
        "Выберите, что вас интересует:",
        reply_markup=REPLY_MARKUP,
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Доступные команды:\n"
        "/start - главное меню\n"
        "/help - помощь"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (update.message.text or "").strip().lower()

    if text == "стрижка":
        await update.message.reply_text(
            "Записали интерес к стрижке.\n"
            "Напишите удобный день и время, мы подтвердим запись."
        )
    elif text == "бритьё" or text == "бритье":
        await update.message.reply_text(
            "Записали интерес к бритью.\n"
            "Напишите удобный день и время, мы подтвердим запись."
        )
    elif text == "борода":
        await update.message.reply_text(
            "Оформление бороды - 700 руб.\n"
            "Напишите удобный день и время, мы подтвердим запись."
        )
    elif text == "услуги и цены":
        await update.message.reply_text(PRICES)
    elif text == "контакты":
        await update.message.reply_text(CONTACTS)
    else:
        await update.message.reply_text(
            "Пожалуйста, выберите пункт из меню ниже.",
            reply_markup=REPLY_MARKUP,
        )


def main() -> None:
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Бот запущен, начинаю polling")
    app.run_polling()


if __name__ == "__main__":
    main()
