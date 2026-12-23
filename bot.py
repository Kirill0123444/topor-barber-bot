import logging
import os
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TOKEN = os.environ.get("BOT_TOKEN")

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [["Стрижка", "Бритьё", "Борода"], ["Услуги и цены", "Контакты"]]
    await update.message.reply_text(
        "Добро пожаловать в барбершоп «Топор»!\n\nЧем могу помочь?",
        reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    )

async def sign(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Запись на стрижку\n\nВведите ваше имя:",
        reply_markup=ReplyKeyboardRemove()
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.lower()
    if text == "стрижка":
        await update.message.reply_text("Мужская стрижка - 1500 руб.\nВремя: 30-40 минут")
    elif text == "бритьё":
        await update.message.reply_text("Бритьё - 800 руб.\nВремя: 20 минут")
    elif text == "борода":
        await update.message.reply_text("Борода - 1000 руб.\nВремя: 30 минут")
    elif text == "услуги и цены":
        await update.message.reply_text(
            "Наши услуги:\n\nСтрижка - 1500 руб.\nБритьё - 800 руб.\n"
            "Борода - 1000 руб.\nСтрижка + борода - 2000 руб."
        )
    elif text == "контакты":
        await update.message.reply_text(
            "Адрес: г. Екатеринбург, ул. Ленина, д. 10\n"
            "Тел: +7 (XXX) XXX-XX-XX\nПн-Вс: 10:00-21:00"
        )
    else:
        await update.message.reply_text("Не понял. Напишите /start")

def main():
    if not TOKEN:
        raise RuntimeError("Не задана переменная окружения BOT_TOKEN")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("sign", sign))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    logging.info("Бот запущен, начинаю polling")
    app.run_polling()

if __name__ == "__main__":
    main()
