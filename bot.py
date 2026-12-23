import os
import logging
import re
from telegram import ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

TOKEN = os.environ["BOT_TOKEN"]

KEYBOARD = [
    ["Стрижка", "Бритьё"],
    ["Борода", "Услуги и цены"],
    ["Контакты"],
]
REPLY_MARKUP = ReplyKeyboardMarkup(KEYBOARD, resize_keyboard=True)

PRICES = (
    "Услуги и цены барбершопа Топор:\n"
    "- Стрижка - 1200 руб.\n"
    "- Бритьё - 800 руб.\n"
    "- Оформление бороды - 700 руб.\n"
    "- Стрижка + борода - 1700 руб."
)

CONTACTS = (
    "Контакты барбершопа Топор:\n"
    "- Адрес: ул. Ленина, 10\n"
    "- Телефон: +7 (900) 000-00-00\n"
    "- Часы работы: ежедневно с 10:00 до 21:00"
)

# Регулярка ловит дату и время в свободной форме:
# "25 декабря к 14.00", "25.12 14:00", "завтра в 15", "в 14-30"
DATE_PATTERN = re.compile(
    r"(\d{1,2}[./]\d{1,2}|\d{1,2}\s+(январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)\w*|сегодня|завтра|послезавтра)",
    re.IGNORECASE,
)
TIME_PATTERN = re.compile(r"\d{1,2}[:.\-\s]?\d{2}|\bв\s+\d{1,2}\b", re.IGNORECASE)


async def start(update, context):
    await update.message.reply_text(
        "Здравствуйте! Это барбершоп Топор.\n"
        "Выберите услугу, и я подскажу, как записаться.",
        reply_markup=REPLY_MARKUP,
    )


async def help_command(update, context):
    await update.message.reply_text(
        "Нажмите кнопку с нужной услугой, затем напишите удобный день и время.",
        reply_markup=REPLY_MARKUP,
    )


async def handle_message(update, context):
    text = update.message.text.strip()
    low = text.lower()

    if low == "стрижка":
        await update.message.reply_text(
            "Стрижка - 1200 руб.\nНапишите удобный день и время, мы подтвердим запись."
        )
    elif low == "бритьё" or low == "бритье":
        await update.message.reply_text(
            "Записали интерес к бритью. Напишите удобный день и время, мы подтвердим запись."
        )
    elif low == "борода":
        await update.message.reply_text(
            "Оформление бороды - 700 руб.\nНапишите удобный день и время, мы подтвердим запись."
        )
    elif low == "услуги и цены":
        await update.message.reply_text(PRICES)
    elif low == "контакты":
        await update.message.reply_text(CONTACTS)
    elif DATE_PATTERN.search(text) or TIME_PATTERN.search(text):
        # Пользователь прислал дату или время - принимаем заявку
        await update.message.reply_text(
            f"Записали: {text}.\n"
            "Мастер свяжется с вами для подтверждения. Если нужно изменить - напишите новое время.",
            reply_markup=REPLY_MARKUP,
        )
        logger.info("Заявка на запись: %s", text)
    else:
        await update.message.reply_text(
            "Пожалуйста, выберите пункт из меню ниже.",
            reply_markup=REPLY_MARKUP,
        )


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logger.info("Бот запущен, начинаю polling")
    app.run_polling()


if __name__ == "__main__":
    main()
