import json, os, logging, asyncio
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

BOT_TOKEN = "9019967395:AAHGZ-nKaFQQswyb3QE3xtmUSokypfGGBuw"
SUPER_ADMIN_ID = 5515146606
FRIEND_ID = 1652722873
DB_FILE = "/tmp/users.json"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

class AdminStates(StatesGroup):
    waiting_for_id = State()
    waiting_for_del_id = State()

def load_db():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            data = json.load(f)
            if "visitors" not in data: data["visitors"] = []
            return data
    return {"allowed_users": [SUPER_ADMIN_ID, FRIEND_ID], "visitors": []}

def save_db(data):
    with open(DB_FILE, "w") as f: json.dump(data, f, indent=4)

def get_admin_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Добавить ID", callback_data="add_user")
    builder.button(text="👥 Список ID", callback_data="list_users")
    builder.button(text="❌ Удалить ID", callback_data="remove_user")
    builder.button(text="📋 Все, кто заходил", callback_data="visitors")
    builder.adjust(1)
    return builder.as_markup()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    db = load_db()
    user_id = message.from_user.id
    
    # Записываем всех, кто зашел (кроме админа и друга)
    if user_id not in db["visitors"]:
        db["visitors"].append(user_id)
        save_db(db)
        try:
            name = message.from_user.full_name or "Без имени"
            username = f"@{message.from_user.username}" if message.from_user.username else "нет"
            await bot.send_message(SUPER_ADMIN_ID, f"👀 Новый посетитель!\nID: {user_id}\nИмя: {name}\nЮзер: {username}")
        except Exception as e:
            print("Ошибка отправки уведомления:", e)

    if user_id == SUPER_ADMIN_ID:
        await message.answer("👑 Привет, Админ!\nВыбери действие:", reply_markup=get_admin_keyboard())
    elif user_id in db["allowed_users"]:
        await message.answer("Доступ разрешен. Отправьте геопозицию.")
    else:
        await message.answer("Запрос на доступ отправлен администратору. Ожидайте подтверждения.")

@dp.callback_query(F.data == "add_user")
async def add_user_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != SUPER_ADMIN_ID: return
    await callback.message.edit_text("Отправь Telegram ID пользователя:")
    await state.set_state(AdminStates.waiting_for_id)

@dp.message(AdminStates.waiting_for_id)
async def add_user_finish(message: types.Message, state: FSMContext):
    if message.from_user.id != SUPER_ADMIN_ID: return
    try: new_id = int(message.text.strip())
    except ValueError: return await message.answer("Это не ID. Отправь число.")
    db = load_db()
    if new_id not in db["allowed_users"]:
        db["allowed_users"].append(new_id)
        save_db(db)
        await message.answer(f"✅ Пользователь {new_id} добавлен!", reply_markup=get_admin_keyboard())
        try: await bot.send_message(new_id, "✅ Админ выдал вам доступ! Можете отправлять геопозицию.")
        except: pass
    else:
        await message.answer(f"ℹ️ Пользователь {new_id} уже в списке.", reply_markup=get_admin_keyboard())
    await state.clear()

@dp.callback_query(F.data == "list_users")
async def list_users(callback: types.CallbackQuery):
    if callback.from_user.id != SUPER_ADMIN_ID: return
    db = load_db()
    users_text = "\n".join([f"• {uid}" for uid in db["allowed_users"]])
    await callback.message.edit_text(f"👥 Список пользователей:\n\n{users_text}", reply_markup=get_admin_keyboard())

@dp.callback_query(F.data == "visitors")
async def list_visitors(callback: types.CallbackQuery):
    if callback.from_user.id != SUPER_ADMIN_ID: return
    db = load_db()
    visitors = db.get("visitors", [])
    if not visitors:
        text = "Пока никто не заходил."
    else:
        text = "📋 Все, кто заходил:\n\n" + "\n".join([f"• {uid}" for uid in visitors])
    await callback.message.edit_text(text, reply_markup=get_admin_keyboard())

@dp.callback_query(F.data == "remove_user")
async def remove_user_start(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != SUPER_ADMIN_ID: return
    await callback.message.edit_text("Отправь ID для удаления:")
    await state.set_state(AdminStates.waiting_for_del_id)

@dp.message(AdminStates.waiting_for_del_id)
async def remove_user_finish(message: types.Message, state: FSMContext):
    if message.from_user.id != SUPER_ADMIN_ID: return
    try: del_id = int(message.text.strip())
    except ValueError: return await message.answer("Это не ID. Отправь число.")
    db = load_db()
    if del_id in db["allowed_users"]:
        if del_id == SUPER_ADMIN_ID: await message.answer("Нельзя удалить самого себя.")
        else:
            db["allowed_users"].remove(del_id)
            save_db(db)
            await message.answer(f"❌ Пользователь {del_id} удален.", reply_markup=get_admin_keyboard())
    else: await message.answer(f"Пользователь {del_id} не найден.", reply_markup=get_admin_keyboard())
    await state.clear()

@dp.message(F.location)
async def handle_location(message: types.Message):
    db = load_db()
    user_id = message.from_user.id
    
    if user_id == SUPER_ADMIN_ID or user_id in db["allowed_users"]:
        # Отправляем тебе
        await bot.send_message(SUPER_ADMIN_ID, f"📍 Гео от {user_id}\n@{message.from_user.username or 'нет'}")
        await bot.send_location(SUPER_ADMIN_ID, latitude=message.location.latitude, longitude=message.location.longitude)
        
        # Отправляем другу (если гео прислал не он)
        if user_id != FRIEND_ID:
            try:
                await bot.send_message(FRIEND_ID, f"📍 Гео от {user_id}\n@{message.from_user.username or 'нет'}")
                await bot.send_location(FRIEND_ID, latitude=message.location.latitude, longitude=message.location.longitude)
            except Exception as e:
                await bot.send_message(SUPER_ADMIN_ID, f"❌ Ошибка другу: {e}")
                
        await message.answer("Геопозиция принята.")
    else:
        await message.answer("У вас нет доступа. Нажмите /start, чтобы запросить.")

async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
