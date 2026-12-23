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
    "kirill": {"name": "Кирилл", "emoji": "💈"},
    "otbek": {"name": "Отабек", "emoji": "✂"},
}

SERVICES = {
    "strizhka": {"name": "Стрижка", "price": 1500},
    "boroda": {"name": "Борода", "price": 800},
    "strizhka_boroda": {"name": "Стрижка + Борода", "price": 2000},
    "britye": {"name": "Бритьё", "price": 700},
    "det_skaya": {"name": "Детская стрижка", "price": 1000},
}

WORK_START = 10
WORK_END = 20

def init_db():
    conn = sqlite3.connect("barber.db")
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS bookings (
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
    )""")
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
    c.execute("""INSERT INTO bookings (user_id, username, master, service, date, time, name, phone, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, username, master, service, date, time, name, phone, datetime.now().isoformat()))
    conn.commit()
    conn.close()

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

class BookingStates(StatesGroup):
    choosing_master = State()
    choosing_service = State()
    choosing_date = State()
    choosing_time = State()
    entering_name = State()
    entering_phone = State()

booking_data = {}

def master_keyboard():
    buttons = []
    for key, m in MASTERS.items():
        buttons.append([InlineKeyboardButton(text=f"{m['emoji']} {m['name']}", callback_data=f"master_{key}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def service_keyboard():
    buttons = []
    row = []
    for key, s in SERVICES.items():
        row.append(InlineKeyboardButton(text=f"{s['name']} ({s['price']}₽)", callback_data=f"service_{key}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def date_keyboard():
    buttons = []
    row = []
    today = datetime.now()
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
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
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def time_keyboard(master, date_str):
    buttons = []
    row = []
    for hour in range(WORK_START, WORK_END):
        time_str = f"{hour:02d}:00"
        if is_slot_taken(master, date_str, time_str):
            continue
        row.append(InlineKeyboardButton(text=time_str, callback_data=f"time_{time_str}"))
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    if not buttons:
        buttons.append([InlineKeyboardButton(text="Нет свободных мест 😔", callback_data="no_slots")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def confirm_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=" Подтвердить", callback_data="confirm_yes")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data="confirm_no")]
    ])

def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=" Записаться")],
            [KeyboardButton(text="ℹ Информация")]
        ],
        resize_keyboard=True
    )

@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "💈 Барбершоп «Топор»\n\n"
        "Запишись к лучшему мастеру за пару кликов!",
        reply_markup=main_keyboard()
    )

@dp.message(Command("today"))
async def cmd_today(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    today = datetime.now().strftime("%Y-%m-%d")
    conn = sqlite3.connect("barber.db")
    c = conn.cursor()
    c.execute("SELECT * FROM bookings WHERE date=? ORDER BY time", (today,))
    bookings = c.fetchall()
    conn.close()
    if not bookings:
        await message.answer("На сегодня записей нет.")
        return
    text = f" Записи на {datetime.now().strftime('%d.%m')}:\n\n"
    for b in bookings:
        master_name = MASTERS.get(b[3], {}).get("name", b[3])
        service_name = SERVICES.get(b[4], {}).get("name", b[4])
        text += f"⏰ {b[6]} | {master_name} | {service_name} | {b[7]} | {b[8]}\n"
    await message.answer(text)

@dp.message(F.text == " Записаться")
async def start_booking(message: types.Message, state: FSMContext):
    await state.set_state(BookingStates.choosing_master)
    await message.answer("Выбери мастера:", reply_markup=master_keyboard())

@dp.message(F.text == "ℹ Информация")
async def show_info(message: types.Message):
    await message.answer(
        "💈 Барбершоп «Топор»\n\n"
        "Наши мастера:\n"
        "💈 Кирилл\n"
        "✂ Отабек\n\n"
        "Услуги:\n"
        f"• Стрижка - {SERVICES['strizhka']['price']}₽\n"
        f"• Борода - {SERVICES['boroda']['price']}₽\n"
        f"• Стрижка + Борода - {SERVICES['strizhka_boroda']['price']}₽\n"
        f"• Бритьё - {SERVICES['britye']['price']}₽\n"
        f"• Детская стрижка - {SERVICES['det_skaya']['price']}₽\n\n"
        "🕐 Время работы: 10:00 - 20:00\n"
        " Связь: 89177997440"
    )

@dp.callback_query(F.data.startswith("master_"))
async def choose_master(callback: types.CallbackQuery, state: FSMContext):
    master_key = callback.data.replace("master_", "")
    booking_data["master"] = master_key
    await state.set_state(BookingStates.choosing_service)
    await callback.message.edit_text("Выбери услугу:", reply_markup=service_keyboard())
    await callback.answer()

@dp.callback_query(F.data.startswith("service_"))
async def choose_service(callback: types.CallbackQuery, state: FSMContext):
    service_key = callback.data.replace("service_", "")
    booking_data["service"] = service_key
    await state.set_state(BookingStates.choosing_date)
    await callback.message.edit_text("Выбери дату:", reply_markup=date_keyboard())
    await callback.answer()

@dp.callback_query(F.data.startswith("date_"))
async def choose_date(callback: types.CallbackQuery, state: FSMContext):
    date_str = callback.data.replace("date_", "")
    booking_data["date"] = date_str
    await state.set_state(BookingStates.choosing_time)
    master = booking_data["master"]
    await callback.message.edit_text("Выбери время:", reply_markup=time_keyboard(master, date_str))
    await callback.answer()

@dp.callback_query(F.data.startswith("time_"))
async def choose_time(callback: types.CallbackQuery, state: FSMContext):
    time_str = callback.data.replace("time_", "")
    booking_data["time"] = time_str
    await state.set_state(BookingStates.entering_name)
    await callback.message.edit_text("Введи своё имя:")
    await callback.answer()

@dp.message(BookingStates.entering_name)
async def enter_name(message: types.Message, state: FSMContext):
    booking_data["name"] = message.text
    await state.set_state(BookingStates.entering_phone)
    await message.answer("Введи номер телефона (например: 89123456789):")

@dp.message(BookingStates.entering_phone)
async def enter_phone(message: types.Message, state: FSMContext):
    booking_data["phone"] = message.text
    master_name = MASTERS.get(booking_data["master"], {}).get("name", "?")
    service_name = SERVICES.get(booking_data["service"], {}).get("name", "?")
    d = datetime.strptime(booking_data["date"], "%Y-%m-%d")
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    date_display = f"{d.strftime('%d.%m')} ({days_ru[d.weekday()]})"
    text = (
        f" Подтверди запись:\n\n"
        f"Мастер: {master_name}\n"
        f"Услуга: {service_name}\n"
        f"Дата: {date_display}\n"
        f"Время: {booking_data['time']}\n"
        f"Имя: {booking_data['name']}\n"
        f"Телефон: {booking_data['phone']}"
    )
    await message.answer(text, reply_markup=confirm_keyboard())

@dp.callback_query(F.data == "confirm_yes")
async def confirm_booking(callback: types.CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    username = callback.from_user.username or ""
    save_booking(
        user_id, username,
        booking_data["master"], booking_data["service"],
        booking_data["date"], booking_data["time"],
        booking_data["name"], booking_data["phone"]
    )
    master_name = MASTERS.get(booking_data["master"], {}).get("name", "?")
    service_name = SERVICES.get(booking_data["service"], {}).get("name", "?")
    d = datetime.strptime(booking_data["date"], "%Y-%m-%d")
    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    date_display = f"{d.strftime('%d.%m')} ({days_ru[d.weekday()]})"
    await callback.message.edit_text(
        f" Запись подтверждена!\n\n"
        f"Мастер: {master_name}\n"
        f"Услуга: {service_name}\n"
        f"Дата: {date_display}\n"
        f"Время: {booking_data['time']}\n\n"
        f"Ждём тебя в баре! 💈"
    )
    # Уведомление админу
    try:
        admin_text = (
            f"🔔 Новая запись!\n\n"
            f"Клиент: {booking_data['name']}\n"
            f"Телефон: {booking_data['phone']}\n"
            f"Услуга: {service_name}\n"
            f"Мастер: {master_name}\n"
            f"Дата: {date_display}\n"
            f"Время: {booking_data['time']}"
        )
        await bot.send_message(ADMIN_ID, admin_text)
    except Exception as e:
        logging.error(f"Не удалось отправить уведомление админу: {e}")
    await state.clear()
    await callback.answer()

@dp.callback_query(F.data == "confirm_no")
async def cancel_booking(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("❌ Запись отменена.")
    await state.clear()
    await callback.answer()

@dp.callback_query(F.data == "no_slots")
async def no_slots(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("😔 На это время нет свободных мест. Выбери другое время.")
    await callback.answer()

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
