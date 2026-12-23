import os
import re
import sqlite3
import logging
from datetime import datetime, date, time, timedelta

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
MASTER_NAME = "Кирилл"
MASTER_PHONE = os.environ.get("MASTER_PHONE", "89177997440")

ADDRESS = "ул. Ленина, 10"
WORK_HOURS = "10:00-21:00"
DB_PATH = "topor.db"

PRICES = {
    "Стрижка": 1200,
    "Бритьё": 800,
    "Борода": 700,
    "Стрижка + борода": 1700,
}

SLOTS = [f"{h:02d}:00" for h in range(10, 21)]

MONTHS_GEN = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

DATE_PATTERN = re.compile(
    r"(\d{1,2}[.\-/]\d{1,2})|(\d{1,2}\s+(январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр))|(сегодня|завтра|послезавтра)",
    re.IGNORECASE,
)
TIME_PATTERN = re.compile(r"(\d{1,2}[:.]\d{2})|(\bв\s*\d{1,2}\b)", re.IGNORECASE)


# ---------- База ----------
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT,
                username TEXT,
                phone TEXT,
                service TEXT,
                day TEXT NOT NULL,
                slot TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(day, slot)
            )"""
        )


def is_free(day: str, slot: str) -> bool:
    with db() as conn:
        row = conn.execute(
            "SELECT 1 FROM bookings WHERE day=? AND slot=?", (day, slot)
        ).fetchone()
    return row is None


def add_booking(user_id, name, username, phone, service, day, slot):
    with db() as conn:
        conn.execute(
            """INSERT INTO bookings (user_id, name, username, phone, service, day, slot, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, name, username, phone, service, day, slot,
             datetime.now().isoformat(timespec="seconds")),
        )


def user_bookings(user_id):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM bookings WHERE user_id=? AND day>=? ORDER BY day, slot",
            (user_id, date.today().isoformat()),
        ).fetchall()


def bookings_for_day(day: str):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM bookings WHERE day=? ORDER BY slot", (day,)
        ).fetchall()


def bookings_range(start: date, end: date):
    with db() as conn:
        return conn.execute(
            "SELECT * FROM bookings WHERE day BETWEEN ? AND ? ORDER BY day, slot",
            (start.isoformat(), end.isoformat()),
        ).fetchall()


def delete_booking(booking_id: int):
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE id=?", (booking_id,)
        ).fetchone()
        conn.execute("DELETE FROM bookings WHERE id=?", (booking_id,))
    return row


# ---------- Форматирование ----------
def pretty_day(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d").date()
    return f"{d.day} {MONTHS_GEN[d.month - 1]} ({WEEKDAYS[d.weekday()]})"


def next_days(n=7):
    today = date.today()
    return [(today + timedelta(days=i)).isoformat() for i in range(n)]


# ---------- Клавиатуры ----------
def main_menu():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("Записаться")],
            [KeyboardButton("Стрижка"), KeyboardButton("Бритьё")],
            [KeyboardButton("Борода"), KeyboardButton("Стрижка + борода")],
            [KeyboardButton("Мои записи")],
            [KeyboardButton("Услуги и цены"), KeyboardButton("Контакты")],
        ],
        resize_keyboard=True,
    )


def days_keyboard():
    rows = []
    for iso in next_days(7):
        rows.append([InlineKeyboardButton(pretty_day(iso), callback_data=f"day:{iso}")])
    return InlineKeyboardMarkup(rows)


def slots_keyboard(day_iso: str):
    rows, row = [], []
    for slot in SLOTS:
        if is_free(day_iso, slot):
            row.append(InlineKeyboardButton(slot, callback_data=f"slot:{day_iso}:{slot}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    if not rows:
        rows.append([InlineKeyboardButton("На этот день всё занято", callback_data="noop")])
    rows.append([InlineKeyboardButton("Назад к датам", callback_data="back_days")])
    return InlineKeyboardMarkup(rows)


def phone_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("Отправить мой номер", request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# ---------- Хендлеры ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    text = (
        f"Здравствуйте! Это барбершоп «Топор».\n"
        f"Мастер - {MASTER_NAME}, телефон {MASTER_PHONE}.\n"
        f"Адрес: {ADDRESS}, работаем {WORK_HOURS}.\n\n"
        f"Выберите услугу или нажмите «Записаться»."
    )
    await update.message.reply_text(text, reply_markup=main_menu())


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Как пользоваться:\n"
        "1. Нажмите услугу (Стрижка, Бритьё, Борода, Стрижка + борода).\n"
        "2. Выберите дату и время из кнопок.\n"
        "3. Отправьте свой номер одной кнопкой.\n\n"
        "Отменить запись: «Мои записи» → «Отменить».\n"
        "Живой мастер: " + MASTER_PHONE,
        reply_markup=main_menu(),
    )


async def show_prices(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = [f"{name} - {price} руб." for name, price in PRICES.items()]
    await update.message.reply_text(
        "Услуги и цены:\n\n" + "\n".join(lines),
        reply_markup=main_menu(),
    )


async def show_contacts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Барбершоп «Топор»\n"
        f"Адрес: {ADDRESS}\n"
        f"Телефон: {MASTER_PHONE}\n"
        f"Часы работы: {WORK_HOURS}\n"
        f"Мастер: {MASTER_NAME}",
        reply_markup=main_menu(),
    )


async def choose_service(update: Update, context: ContextTypes.DEFAULT_TYPE, service: str):
    context.user_data["service"] = service
    await update.message.reply_text(
        f"Услуга: {service} ({PRICES[service]} руб.).\nВыберите дату:",
        reply_markup=days_keyboard(),
    )


async def my_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = user_bookings(update.effective_user.id)
    if not rows:
        await update.message.reply_text(
            "У вас пока нет записей. Нажмите «Записаться».",
            reply_markup=main_menu(),
        )
        return
    lines = []
    kb_rows = []
    for r in rows:
        lines.append(f"{pretty_day(r['day'])} в {r['slot']} - {r['service']}")
        kb_rows.append([
            InlineKeyboardButton(
                f"Отменить {pretty_day(r['day'])} {r['slot']}",
                callback_data=f"cancel:{r['id']}",
            )
        ])
    await update.message.reply_text(
        "Ваши записи:\n\n" + "\n".join(lines),
        reply_markup=InlineKeyboardMarkup(kb_rows),
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "noop":
        return

    if data == "back_days":
        await q.edit_message_text("Выберите дату:", reply_markup=days_keyboard())
        return

    if data.startswith("day:"):
        day_iso = data.split(":", 1)[1]
        context.user_data["day"] = day_iso
        await q.edit_message_text(
            f"{pretty_day(day_iso)}. Свободное время:",
            reply_markup=slots_keyboard(day_iso),
        )
        return

    if data.startswith("slot:"):
        _, day_iso, slot = data.split(":", 2)
        if not is_free(day_iso, slot):
            await q.edit_message_text(
                "Это время только что заняли. Выберите другое:",
                reply_markup=slots_keyboard(day_iso),
            )
            return
        context.user_data["day"] = day_iso
        context.user_data["slot"] = slot
        await q.message.reply_text(
            f"{pretty_day(day_iso)} в {slot}.\n"
            f"Отправьте номер телефона кнопкой ниже, и запись подтвердится.",
            reply_markup=phone_keyboard(),
        )
        return

    if data.startswith("cancel:"):
        booking_id = int(data.split(":", 1)[1])
        row = delete_booking(booking_id)
        if row:
            await q.edit_message_text(
                f"Запись на {pretty_day(row['day'])} в {row['slot']} отменена."
            )
            if ADMIN_ID:
                try:
                    await context.bot.send_message(
                        ADMIN_ID,
                        f"Отмена записи:\n{row['name']} ({row['phone']})\n"
                        f"{pretty_day(row['day'])} в {row['slot']} - {row['service']}",
                    )
                except Exception:
                    logger.exception("Не удалось уведомить мастера об отмене")
        else:
            await q.edit_message_text("Запись уже отменена.")


async def on_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.contact.phone_number
    await finish_booking(update, context, phone)


async def finish_booking(update: Update, context: ContextTypes.DEFAULT_TYPE, phone: str):
    ud = context.user_data
    service = ud.get("service")
    day_iso = ud.get("day")
    slot = ud.get("slot")
    if not (service and day_iso and slot):
        await update.message.reply_text(
            "Начнём заново: нажмите услугу или «Записаться».",
            reply_markup=main_menu(),
        )
        return
    if not is_free(day_iso, slot):
        await update.message.reply_text(
            "Увы, это время уже занято. Выберите другое:",
            reply_markup=days_keyboard(),
        )
        return

    user = update.effective_user
    name = user.full_name
    add_booking(user.id, name, user.username, phone, service, day_iso, slot)

    await update.message.reply_text(
        f"Записали!\n\n"
        f"Услуга: {service} ({PRICES[service]} руб.)\n"
        f"Дата: {pretty_day(day_iso)} в {slot}\n"
        f"Мастер: {MASTER_NAME}\n"
        f"Адрес: {ADDRESS}\n"
        f"Телефон: {phone}\n\n"
        f"Напомним за 2 часа. Отменить можно в «Мои записи».",
        reply_markup=main_menu(),
    )

    if ADMIN_ID:
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"Новая запись:\n"
                f"Клиент: {name}\n"
                f"Телефон: {phone}\n"
                f"Услуга: {service}\n"
                f"Когда: {pretty_day(day_iso)} в {slot}",
            )
        except Exception:
            logger.exception("Не удалось уведомить мастера")

    ud.clear()

    if context.job_queue:
        when = datetime.combine(
            datetime.strptime(day_iso, "%Y-%m-%d").date(),
            time(int(slot.split(":")[0]), 0),
        ) - timedelta(hours=2)
        delay = (when - datetime.now()).total_seconds()
        if delay > 0:
            context.job_queue.run_once(
                remind,
                when=delay,
                data={"chat_id": user.id, "day": day_iso, "slot": slot, "service": service},
            )


async def remind(context: ContextTypes.DEFAULT_TYPE):
    d = context.job.data
    try:
        await context.bot.send_message(
            d["chat_id"],
            f"Напоминание: сегодня в {d['slot']} у вас {d['service']} в «Топоре».\n"
            f"Адрес: {ADDRESS}. Если планы изменились - «Мои записи» → «Отменить».",
        )
    except Exception:
        logger.exception("Не удалось отправить напоминание")


async def admin_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    rows = bookings_for_day(date.today().isoformat())
    if not rows:
        await update.message.reply_text("На сегодня записей нет.")
        return
    lines = [f"{r['slot']} - {r['service']}, {r['name']}, {r['phone']}" for r in rows]
    await update.message.reply_text("Сегодня:\n\n" + "\n".join(lines))


async def admin_week(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    today = date.today()
    rows = bookings_range(today, today + timedelta(days=7))
    if not rows:
        await update.message.reply_text("На неделю записей нет.")
        return
    lines = [
        f"{pretty_day(r['day'])} {r['slot']} - {r['service']}, {r['name']}, {r['phone']}"
        for r in rows
    ]
    await update.message.reply_text("Ближайшая неделя:\n\n" + "\n".join(lines))


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    low = text.lower()

    if low in ("стрижка", "бритьё", "бритье", "борода", "стрижка + борода"):
        service = "Бритьё" if low in ("бритьё", "бритье") else text
        await choose_service(update, context, service)
        return
    if low in ("записаться", "запись"):
        await update.message.reply_text("Выберите услугу:", reply_markup=main_menu())
        return
    if low in ("услуги и цены", "цены", "прайс"):
        await show_prices(update, context)
        return
    if low in ("контакты", "адрес", "телефон"):
        await show_contacts(update, context)
        return
    if low in ("мои записи", "записи"):
        await my_bookings(update, context)
        return
    if low in ("спасибо", "спс", "благодарю"):
        await update.message.reply_text(
            "Пожалуйста! Ждём вас в «Топоре».",
            reply_markup=main_menu(),
        )
        return
    if low in ("привет", "здравствуйте", "здравствуй", "добрый день", "добрый вечер"):
        await update.message.reply_text(
            f"Здравствуйте! Мастер {MASTER_NAME} на связи. Записаться?",
            reply_markup=main_menu(),
        )
        return
    if context.user_data.get("day") and context.user_data.get("slot") and context.user_data.get("service"):
        if re.fullmatch(r"\+?\d[\d\s\-()]{6,}", text):
            await finish_booking(update, context, text)
            return
    if DATE_PATTERN.search(text) or TIME_PATTERN.search(text):
        await update.message.reply_text(
            "Понял, что вы хотите записаться. Чтобы видеть свободное время, "
            "запись идёт кнопками: нажмите услугу, затем дату и время.",
            reply_markup=main_menu(),
        )
        return

    await update.message.reply_text(
        "Пожалуйста, выберите пункт из меню ниже.",
        reply_markup=main_menu(),
    )


def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("today", admin_today))
    app.add_handler(CommandHandler("week", admin_week))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.CONTACT, on_contact))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Бот «Топор» запущен")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
