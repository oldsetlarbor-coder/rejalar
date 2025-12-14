import asyncio
import aiosqlite
from datetime import datetime

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, InlineKeyboardMarkup,
    InlineKeyboardButton, CallbackQuery
)
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

BOT_TOKEN = "8567262994:AAE0pf2p83FLILgAHWffmpf0Uq93FADbnfY"
CHANNEL_USERNAME = "@the_makhmudov_blog"

bot = Bot(BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ===== DATABASE =====
async def init_db():
    async with aiosqlite.connect("plans.db") as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            text TEXT,
            remind_time TEXT
        )
        """)
        await db.commit()

# ===== STATES =====
class PlanState(StatesGroup):
    text = State()
    time = State()

# ===== SUB CHECK =====
async def check_sub(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status in ("member", "administrator", "creator")
    except:
        return False

# ===== START =====
@dp.message(F.text == "/start")
async def start(message: Message):
    if not await check_sub(message.from_user.id):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Kanalga obuna bo‘lish",
                                  url=f"https://t.me/{CHANNEL_USERNAME[1:]}")],
            [InlineKeyboardButton(text="✅ Tekshirish", callback_data="check")]
        ])
        await message.answer("❗ Botdan foydalanish uchun kanalga obuna bo‘ling:", reply_markup=kb)
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Reja qo‘shish", callback_data="add")],
        [InlineKeyboardButton(text="📋 Rejalarim", callback_data="list")]
    ])
    await message.answer("⏰ Reja eslatma botiga xush kelibsiz!", reply_markup=kb)

@dp.callback_query(F.data == "check")
async def recheck(call: CallbackQuery):
    if await check_sub(call.from_user.id):
        await call.message.delete()
        await start(call.message)
    else:
        await call.answer("❌ Hali obuna bo‘lmadingiz", show_alert=True)

# ===== ADD PLAN =====
@dp.callback_query(F.data == "add")
async def add_plan(call: CallbackQuery, state: FSMContext):
    await call.message.answer("📝 Rejani yozing:")
    await state.set_state(PlanState.text)

@dp.message(PlanState.text)
async def plan_text(message: Message, state: FSMContext):
    await state.update_data(text=message.text)
    await message.answer("⏰ Vaqtni kiriting:\n\nMasalan: 2025-12-20 20:00")
    await state.set_state(PlanState.time)

@dp.message(PlanState.time)
async def plan_time(message: Message, state: FSMContext):

    try:
        remind_time = datetime.strptime(message.text, "%Y-%m-%d %H:%M")
    except:
        await message.answer("❌ Format xato!\nMasalan: 2025-12-20 20:00")
        return

    data = await state.get_data()
    async with aiosqlite.connect("plans.db") as db:
        await db.execute(
            "INSERT INTO plans (user_id, text, remind_time) VALUES (?, ?, ?)",
            (message.from_user.id, data["text"], remind_time.isoformat())
        )
        await db.commit()

    await message.answer("✅ Reja saqlandi! Vaqti kelganda eslataman.")
    await state.clear()

# ===== LIST PLANS =====
@dp.callback_query(F.data == "list")
async def list_plans(call: CallbackQuery):
    async with aiosqlite.connect("plans.db") as db:
        cursor = await db.execute(
            "SELECT id, text, remind_time FROM plans WHERE user_id=?",
            (call.from_user.id,)
        )
        rows = await cursor.fetchall()

    if not rows:
        await call.message.answer("📭 Rejalar yo‘q.")
        return

    text = "📋 Rejalaringiz:\n\n"
    kb = InlineKeyboardMarkup()
    for r in rows:
        text += f"🆔 {r[0]} | {r[1]} — {r[2][0:16]}\n"
        kb.add(InlineKeyboardButton(
            text=f"❌ O‘chirish {r[0]}",
            callback_data=f"del_{r[0]}"
        ))

    await call.message.answer(text, reply_markup=kb)

# ===== DELETE =====
@dp.callback_query(F.data.startswith("del_"))
async def delete_plan(call: CallbackQuery):
    plan_id = int(call.data.split("_")[1])
    async with aiosqlite.connect("plans.db") as db:
        await db.execute("DELETE FROM plans WHERE id=?", (plan_id,))
        await db.commit()

    await call.answer("🗑 O‘chirildi")
    await call.message.delete()

# ===== SCHEDULER =====
async def reminder_loop():
    while True:
        now = datetime.now().isoformat(timespec="minutes")
        async with aiosqlite.connect("plans.db") as db:
            cursor = await db.execute(
                "SELECT id, user_id, text FROM plans WHERE remind_time<=?",
                (now,)
            )
            rows = await cursor.fetchall()

            for r in rows:
                await bot.send_message(r[1], f"⏰ ESLATMA:\n\n{r[2]}")
                await db.execute("DELETE FROM plans WHERE id=?", (r[0],))
            await db.commit()

        await asyncio.sleep(60)

# ===== MAIN =====
async def main():
    await init_db()
    asyncio.create_task(reminder_loop())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
