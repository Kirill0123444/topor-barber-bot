import os
import sqlite3
import logging
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "6369186066"))

logging.basicConfig(level=logging.INFO)

MASTERS = {
    "kirill": {"name": "Кирилл"},
    "otabek": {"name": "Отабек"},
}

SERVICES = {
    "strizhka": {"name": "Стрижка", "price": 1500},
    "boroda": {"name": "Борода", "price": 800},
    "strizhka_boroda": {"name": "Стрижка + Борода", "price": 2000},
    "britye": {"name": "Бритьё", "price": 700},
    "detskaya": {"name": "Детская стрижка", "price": 1000},
}

WORK_START = 10
WORK_END = 20


def init_db():
    conn = sqlite3.connect("barber.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, username TEXT, master TEXT, service TEXT,
        date TEXT, time TEXT, name TEXT, phone TEXT, created_at TEXT)""")
    conn.commit()
    conn.close()


def is_slot_taken(master, date, time):
    conn = sqlite3.connect("barber.db")
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM bookings WHERE master=? AND date=? AND time=?", (master, date, time))
    count = c.fetchone()[0]
    conn.close()
    return count > 0


def save_booking(user_id, username, master, service, date, time, name, phone):
    conn = sqlite3.connect("barber.db")
    c = conn.cursor()
    c.execute("INSERT INTO bookings (user_id, username, master, service, date, time, name, phone, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
              (user_id, username, master, service, date, time, name, phone, datetime.now().isoformat()))
    conn.commit()
    conn.close()


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class BookingStates(StatesGroup):
    entering_name = State()
    entering_phone = State()


booking_data = {}


def main_keyboard():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="Записаться")],
        [KeyboardButton(text="Информация")]
    ], resize_keyboard=True)


def master_keyboard():
    rows = [[InlineKeyboardButton(text=m["name"], callback_data=f"master_{key}")] for key, m in MASTERS.items()]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_keyboard():
    rows = []
    row = []
    for key, s in SERVICES.items():
        row.append(InlineKeyboardButton(text=f"{s['name']} {s['price']}₽", callback_data=f"service_{key}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def date_keyboard():
    rows = []
    row = []
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    today = datetime.now()
    for i in range(7):
        d = today + timedelta(days=i)
        date_str = d.strftime("%Y-%m-%d")
        if i == 0:
            label = "Сегодня"
        elif i == 1:
            label = "Завтра"
        else:
            label = f"{d.strftime('%d.%m')} ({days_ru[d.weekday()]})"
        row.append(InlineKeyboardButton(text=label, callback_data=f"date_{date_str}"))
        if len(row) == 3:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def time_keyboard(master, date_str):
    rows = []
    row = []
    for hour in range(WORK_START, WORK_END):
        time_str = f"{hour:02d}:00"
        if is_slot_taken(master, date_str, time_str):
            continue
        row.append(InlineKeyboardButton(text=time_str, callback_data=f"time_{time_str}"))
        if len(row) == 4:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    if not rows:
        rows.append([InlineKeyboardButton(text="Нет свободных мест", callback_data="no_slots")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Подтвердить", callback_data="confirm_yes")],
        [InlineKeyboardButton(text="Отменить", callback_data="confirm_no")]
    ])


@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    booking_data.clear()
    await message.answer("Барбершоп «Топор»\n\nЗапишись к лучшему мастеру за пару кликов!", reply_markup=main_keyboard())


@dp.message(Command("today"))
async def cmd_today(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect("barber.db")
    c = conn.cursor()
    c.execute("SELECT master, service, date, time, name, phone FROM bookings WHERE date=? ORDER BY time", (today,))
    bookings = c.fetchall()
    conn.close()
    if not bookings:
        await message.answer("На сегодня записей нет.")
        return
    text = f"Записи на {datetime.now().strftime('%d.%m')}:\n\n"
    for b in bookings:
        m = MASTERS.get(b[0], {}).get("name", b[0])
        s = SERVICES.get(b[1], {}).get("name", b[1])
        text += f"{b[3]} | {b[4]} | {b[5]} | {m} | {s}\n"
    await message.answer(text)


@dp.message(F.text == "Записаться")
async def start_booking(message: types.Message, state: FSMContext):
    booking_data.clear()
    await message.answer("Выбери мастера:", reply_markup=master_keyboard())


@dp.message(F.text == "Информация")
async def show_info(message: types.Message):
    await message.answer(
        "Барбершоп «Топор»\n\n"
        "Мастера: Кирилл, Отабек\n\n"
        "Услуги:\n"
        "Стрижка - 1500₽\nБорода - 800₽\nСтрижка + Борода - 2000₽\nБритьё - 700₽\nДетская стрижка - 1000₽\n\n"
        "Работаем: 10:00 - 20:00\nСвязь: 89177997440")


@dp.callback_query(F.data.startswith("master_"))
async def choose_master(callback: types.CallbackQuery):
    booking_data["master"] = callback.data.replace("master_", "")
    await callback.message.edit_text("Выбери услугу:", reply_markup=service_keyboard())
    await callback.answer()


@dp.callback_query(F.data.startswith("service_"))
async def choose_service(callback: types.CallbackQuery):
    booking_data["service"] = callback.data.replace("service_", "")
    await callback.message.edit_text("Выбери дату:", reply_markup=date_keyboard())
    await callback.answer()


@dp.callback_query(F.data.startswith("date_"))
async def choose_date(callback: types.CallbackQuery):
    booking_data["date"] = callback.data.replace("date_", "")
    await callback.message.edit_text("Выбери время:", reply_markup=time_keyboard(booking_data["master"], booking_data["date"]))
    await callback.answer()


@dp.callback_query(F.data.startswith("time_"))
async def choose_time(callback: types.CallbackQuery, state: FSMContext):
    booking_data["time"] = callback.data.replace("time_", "")
    await state.set_state(BookingStates.entering_name)
    await callback.message.edit_text("Как тебя зовут?")
    await callback.answer()


@dp.message(BookingStates.entering_name, F.text)
async def enter_name(message: types.Message, state: FSMContext):
    booking_data["name"] = message.text
    await state.set_state(BookingStates.entering_phone)
    await message.answer("Введи номер телефона:")


@dp.message(BookingStates.entering_phone, F.text)
async def enter_phone(message: types.Message, state: FSMContext):
    booking_data["phone"] = message.text
    booking_data["user_id"] = message.from_user.id
    booking_data["username"] = message.from_user.username or ""
    m = MASTERS.get(booking_data["master"], {}).get("name", "")
    s = SERVICES.get(booking_data["service"], {}).get("name", "")
    text = (f"Проверь запись:\n\n"
            f"Мастер: {m}\nУслуга: {s}\n"
            f"Дата: {booking_data['date']}\nВремя: {booking_data['time']}\n"
            f"Имя: {booking_data['name']}\nТелефон: {booking_data['phone']}")
    await state.set_state(BookingStates.entering_phone)
    await message.answer(text, reply_markup=confirm_keyboard())
    await state.set_state(BookingStates.entering_phone)


@dp.callback_query(F.data == "confirm_yes")
async def confirm_yes(callback: types.CallbackQuery, state: FSMContext):
    save_booking(booking_data["user_id"], booking_data["username"],
                 booking_data["master"], booking_data["service"],
                 booking_data["date"], booking_data["time"],
                 booking_data["name"], booking_data["phone"])
    m = MASTERS.get(booking_data["master"], {}).get("name", "")
    s = SERVICES.get(booking_data["service"], {}).get("name", "")
    await callback.message.edit_text(f"Запись подтверждена!\n\n{m} | {s} | {booking_data['date']} в {booking_data['time']}\nЖдём тебя!")
    try:
        await bot.send_message(ADMIN_ID,
            f"НОВАЯ ЗАПИСЬ!\n\nМастер: {m}\nУслуга: {s}\n"
            f"Дата: {booking_data['date']}\nВремя: {booking_data['time']}\n"
            f"Имя: {booking_data['name']}\nТелефон: {booking_data['phone']}")
    except Exception as e:
        logging.error(f"Не удалось отправить админу: {e}")
    booking_data.clear()
    await state.clear()
    await callback.answer()


@dp.callback_query(F.data == "confirm_no")
async def confirm_no(callback: types.CallbackQuery, state: FSMContext):
    booking_data.clear()
    await state.clear()
    await callback.message.edit_text("Запись отменена. Нажми /start чтобы начать заново.")
    await callback.answer()


async def main():
    init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
