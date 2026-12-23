import logging
import os
import sqlite3
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, ReplyKeyboardRemove
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

WORK_START = 10
WORK_END = 20

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "bookings.db"

MASTERS = {
    "master1": {"name": "Алексей", "spec": "Классические стрижки и бритьё"},
    "master2": {"name": "Дмитрий", "spec": "Фейды, сложные стрижки, бороды"},
}

SERVICES = {
    "haircut": {"name": "Стрижка", "price": "1500 руб", "duration": 60},
    "beard": {"name": "Борода", "price": "1000 руб", "duration": 45},
    "combo": {"name": "Стрижка + борода", "price": "2200 руб", "duration": 90},
}

booking_data = {}


class BookingStates(StatesGroup):
    entering_time = State()
    entering_name = State()
    entering_phone = State()


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            master TEXT,
            service TEXT,
            date TEXT,
            time TEXT,
            name TEXT,
            phone TEXT,
            created_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def save_booking(user_id, username, master, service, date, time, name, phone):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO bookings (user_id, username, master, service, date, time, name, phone, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, username, master, service, date, time, name, phone, datetime.now().strftime("%Y-%m-%d %H:%M")),
    )
    conn.commit()
    conn.close()


def is_slot_taken(master, date, time):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT COUNT(*) FROM bookings WHERE master = ? AND date = ? AND time = ?",
        (master, date, time),
    )
    count = cur.fetchone()[0]
    conn.close()
    return count > 0


def main_keyboard():
    kb = ReplyKeyboardMarkup(
        keyboard=[[types.KeyboardButton(text="Записаться"), types.KeyboardButton(text="Информация")]],
        resize_keyboard=True,
    )
    return kb


def masters_keyboard():
    kb = InlineKeyboardBuilder()
    for key, m in MASTERS.items():
        kb.button(text=m["name"], callback_data=f"master_{key}")
    kb.adjust(1)
    return kb.as_markup()


def services_keyboard():
    kb = InlineKeyboardBuilder()
    for key, s in SERVICES.items():
        kb.button(text=f'{s["name"]} - {s["price"]}', callback_data=f"service_{key}")
    kb.adjust(1)
    return kb.as_markup()


def dates_keyboard():
    kb = InlineKeyboardBuilder()
    today = datetime.now()
    labels = ["Сегодня", "Завтра"]
    for i in range(7):
        d = today + timedelta(days=i)
        label = labels[i] if i < 2 else d.strftime("%d.%m")
        kb.button(text=label, callback_data=f"date_{d.strftime('%Y-%m-%d')}")
    kb.adjust(2)
    return kb.as_markup()


def confirm_keyboard():
    kb = InlineKeyboardBuilder()
    kb.button(text="Да, всё верно", callback_data="confirm_yes")
    kb.button(text="Нет, отменить", callback_data="confirm_no")
    kb.adjust(1)
    return kb.as_markup()


@dp.message(CommandStart())
async def cmd_start(message: types.Message, state):
    await state.clear()
    booking_data.clear()
    await message.answer(
        "Привет! Это барбершоп «Топор».\n\n"
        "Выбери действие на клавиатуре ниже.",
        reply_markup=main_keyboard(),
    )


@dp.message(F.text == "Информация")
async def info(message: types.Message):
    services_text = "\n".join([f'{s["name"]} - {s["price"]}' for s in SERVICES.values()])
    masters_text = "\n".join([f'{m["name"]} - {m["spec"]}' for m in MASTERS.values()])
    await message.answer(
        "Барбершоп «Топор»\n\n"
        "Наши мастера:\n"
        f"{masters_text}\n\n"
        "Услуги и цены:\n"
        f"{services_text}\n\n"
        "Работаем ежедневно с 10:00 до 20:00.\n"
        "Адрес: ул. Примерная, 1\n"
        "Телефон: +7 (000) 000-00-00"
    )


@dp.message(F.text == "Записаться")
async def start_booking(message: types.Message, state):
    await state.clear()
    booking_data.clear()
    await message.answer("Выбери мастера:", reply_markup=masters_keyboard())


@dp.callback_query(F.data.startswith("master_"))
async def choose_master(callback: types.CallbackQuery, state):
    booking_data["master"] = callback.data.replace("master_", "")
    await callback.message.edit_text("Выбери услугу:", reply_markup=services_keyboard())
    await callback.answer()


@dp.callback_query(F.data.startswith("service_"))
async def choose_service(callback: types.CallbackQuery, state):
    booking_data["service"] = callback.data.replace("service_", "")
    await callback.message.edit_text("Выбери дату:", reply_markup=dates_keyboard())
    await callback.answer()


@dp.callback_query(F.data.startswith("date_"))
async def choose_date(callback: types.CallbackQuery, state):
    booking_data["date"] = callback.data.replace("date_", "")
    await state.set_state(BookingStates.entering_time)
    await callback.message.edit_text(
        "Напиши время записи в формате ЧЧ:ММ, например 18:30\n"
        "Мы работаем с 10:00 до 20:00."
    )
    await callback.answer()


@dp.message(BookingStates.entering_time, F.text)
async def enter_time(message: types.Message, state):
    text = message.text.strip().replace(" ", "")
    try:
        h, m = map(int, text.split(":"))
    except ValueError:
        await message.answer("Неверный формат. Напиши время так: 18:30")
        return
    if not (0 <= h <= 23 and 0 <= m <= 59):
        await message.answer("Такого времени не бывает. Напиши, например: 18:30")
        return
    if h < WORK_START or h >= WORK_END:
        await message.answer("Мы работаем с 10:00 до 20:00. Напиши время в этом диапазоне.")
        return
    time_str = f"{h:02d}:{m:02d}"
    if is_slot_taken(booking_data["master"], booking_data["date"], time_str):
        await message.answer("Это время уже занято. Выбери другое.")
        return
    booking_data["time"] = time_str
    await state.set_state(BookingStates.entering_name)
    await message.answer("Как тебя зовут?")


@dp.message(BookingStates.entering_name, F.text)
async def enter_name(message: types.Message, state):
    booking_data["name"] = message.text
    await state.set_state(BookingStates.entering_phone)
    await message.answer("Оставь номер телефона для связи:")


@dp.message(BookingStates.entering_phone, F.text)
async def enter_phone(message: types.Message, state):
    booking_data["phone"] = message.text
    m = MASTERS.get(booking_data["master"], {}).get("name", "")
    s = SERVICES.get(booking_data["service"], {}).get("name", "")
    d = booking_data["date"]
    if d == datetime.now().strftime("%Y-%m-%d"):
        d_label = "сегодня"
    elif d == (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d"):
        d_label = "завтра"
    else:
        d_label = d
    text = (
        "Проверь запись:\n\n"
        f"Мастер: {m}\n"
        f"Услуга: {s}\n"
        f"Когда: {d_label} в {booking_data['time']}\n"
        f"Имя: {booking_data['name']}\n"
        f"Телефон: {booking_data['phone']}\n\n"
        "Всё верно?"
    )
    await message.answer(text, reply_markup=confirm_keyboard())


@dp.callback_query(F.data == "confirm_yes")
async def confirm_yes(callback: types.CallbackQuery, state):
    save_booking(
        callback.from_user.id,
        callback.from_user.username or "",
        booking_data.get("master", ""),
        booking_data.get("service", ""),
        booking_data.get("date", ""),
        booking_data.get("time", ""),
        booking_data.get("name", ""),
        booking_data.get("phone", ""),
    )
    m = MASTERS.get(booking_data["master"], {}).get("name", "")
    s = SERVICES.get(booking_data["service"], {}).get("name", "")
    await callback.message.edit_text(
        f"Запись принята!\n\n"
        f"{s} у мастера {m}\n"
        f"{booking_data['date']} в {booking_data['time']}\n\n"
        "Ждём тебя!"
    )
    await callback.answer()
    try:
        await bot.send_message(
            ADMIN_ID,
            f"Новая запись!\n\n"
            f"Мастер: {m}\n"
            f"Услуга: {s}\n"
            f"Дата: {booking_data['date']} в {booking_data['time']}\n"
            f"Имя: {booking_data['name']}\n"
            f"Телефон: {booking_data['phone']}",
        )
    except Exception as e:
        logging.error(f"Не удалось отправить уведомление админу: {e}")
    booking_data.clear()


@dp.callback_query(F.data == "confirm_no")
async def confirm_no(callback: types.CallbackQuery, state):
    booking_data.clear()
    await callback.message.edit_text("Запись отменена. Нажми «Записаться», чтобы начать заново.")
    await callback.answer()


async def main():
    init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
