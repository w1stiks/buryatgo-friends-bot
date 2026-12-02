# BuryatGoFriends Bot
# Unique one-time promo codes for referral rewards

import asyncio
import json
import os
import secrets
import string
from datetime import datetime
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

# ===== CONFIG =====
BOT_TOKEN = os.getenv("BOT_TOKEN", "9102306819:AAGmIZYova7qPFTXxHM4KLoz9pdeHODJPoo")
CHANNEL_ID = "@buryatgotgk"
CHANNEL_LINK = "https://t.me/buryatgotgk"
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://buryatgo-friends-bot-1.onrender.com/webapp/index.html")

DATA_FILE = Path("data/referrals.json")
DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

REWARDS = {
    3:  {"type": "discount",      "name": "Скидка 100₽ на Super", "value": 100},
    5:  {"type": "buuz",          "name": "+500 бууз",           "value": 500},
    10: {"type": "super_temp",    "name": "Super на 3 недели",   "value": 21},
    20: {"type": "super_forever", "name": "Super навсегда",      "value": 0},
}

# ===== DATA =====
def load_data():
    if DATA_FILE.exists():
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"users": {}, "codes": {}}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def generate_code(prefix="BF"):
    alphabet = string.ascii_uppercase + string.digits
    return prefix + "".join(secrets.choice(alphabet) for _ in range(8))

def get_or_create_user(data, user_id, username=None, first_name=None):
    uid = str(user_id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "id": user_id,
            "username": username,
            "first_name": first_name,
            "ref_code": generate_code("R"),
            "invited": [],
            "invited_by": None,
            "rewards_claimed": [],
            "created_at": datetime.utcnow().isoformat(),
        }
    else:
        if username:
            data["users"][uid]["username"] = username
        if first_name:
            data["users"][uid]["first_name"] = first_name
    return data["users"][uid]

def create_unique_code(data, user_id, reward_count):
    """Create one-time unique code for a specific user and reward"""
    code = generate_code("BF")
    data["codes"][code] = {
        "user_id": user_id,
        "reward": reward_count,
        "used": False,
        "created_at": datetime.utcnow().isoformat(),
    }
    return code

# ===== BOT =====
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(message: Message):
    data = load_data()
    user = get_or_create_user(data, message.from_user.id, message.from_user.username, message.from_user.first_name)

    args = message.text.split(maxsplit=1)
    if len(args) > 1 and args[1].startswith("ref_"):
        ref_code = args[1][4:]
        referrer = next((u for u in data["users"].values() if u["ref_code"] == ref_code), None)
        if referrer and str(message.from_user.id) not in referrer["invited"] and referrer["id"] != message.from_user.id:
            try:
                member = await bot.get_chat_member(CHANNEL_ID, message.from_user.id)
                if member.status in ("member", "administrator", "creator"):
                    referrer["invited"].append(str(message.from_user.id))
                    user["invited_by"] = referrer["id"]
                    await message.answer("✅ Ты засчитан! Приглашение принято.")
                else:
                    await message.answer("Подпишись на канал, чтобы приглашение засчиталось:\n" + CHANNEL_LINK)
            except Exception as e:
                await message.answer("Не удалось проверить подписку. Убедись, что бот добавлен админом в канал.")

    save_data(data)

    kb = InlineKeyboardBuilder()
    kb.button(text="📱 Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))
    kb.button(text="🔗 Моя ссылка", callback_data="my_link")
    kb.button(text="🎁 Мои награды", callback_data="rewards")
    kb.adjust(1)

    count = len(user["invited"])
    await message.answer(
        f"Привет, {message.from_user.first_name}!\n\n"
        f"Приглашено друзей: <b>{count}</b>\n\n"
        "Приглашай друзей в канал и получай награды.\n"
        "Акция до 25 декабря.",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "my_link")
async def my_link(callback: CallbackQuery):
    data = load_data()
    user = get_or_create_user(data, callback.from_user.id)
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{user['ref_code']}"
    await callback.message.answer(
        f"Твоя реферальная ссылка:\n<code>{link}</code>\n\n"
        f"Приглашено: {len(user['invited'])}",
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "rewards")
async def show_rewards(callback: CallbackQuery):
    data = load_data()
    user = data["users"].get(str(callback.from_user.id))
    if not user:
        await callback.answer("Сначала /start")
        return

    count = len(user["invited"])
    text = f"Приглашено: <b>{count}</b>\n\n"
    for need, reward in REWARDS.items():
        claimed = need in user["rewards_claimed"]
        status = "✅ Получено" if claimed else ("🔓 Доступно" if count >= need else "🔒 Ещё нужно")
        text += f"{reward['name']} ({need} чел.) — {status}\n"

    kb = InlineKeyboardBuilder()
    for need in REWARDS:
        if count >= need and need not in user["rewards_claimed"]:
            kb.button(text=f"Получить за {need}", callback_data=f"claim_{need}")
    kb.adjust(1)

    await callback.message.answer(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data.startswith("claim_"))
async def claim_reward(callback: CallbackQuery):
    need = int(callback.data.split("_")[1])
    data = load_data()
    user = data["users"].get(str(callback.from_user.id))
    if not user:
        return

    count = len(user["invited"])
    if count < need or need in user["rewards_claimed"]:
        await callback.answer("Недоступно", show_alert=True)
        return

    code = create_unique_code(data, user["id"], need)
    user["rewards_claimed"].append(need)
    save_data(data)

    reward_name = REWARDS[need]["name"]
    await callback.message.answer(
        f"🎉 Твой уникальный промокод на «{reward_name}»:\n\n"
        f"<code>{code}</code>\n\n"
        "Одноразовый. Не передавай другим — он привязан к тебе.",
        parse_mode="HTML"
    )
    await callback.answer()

@dp.message(Command("stats"))
async def stats(message: Message):
    data = load_data()
    user = data["users"].get(str(message.from_user.id))
    if not user:
        await message.answer("Сначала /start")
        return
    await message.answer(f"Приглашено: {len(user['invited'])}\nРеф-код: {user['ref_code']}")

from aiohttp import web

async def health_server():
    async def health(request):
        return web.Response(text="ok")
    async def friends_api(request):
        uid = request.query.get("uid")
        username = request.query.get("username", "")
        if not uid:
            return web.json_response({"error": "no uid"}, status=400)
        data = load_data()
        user = data["users"].get(str(uid))
        if not user:
            user = get_or_create_user(data, int(uid), username or None)
            save_data(data)
            data = load_data()
            user = data["users"].get(str(uid))
        return web.json_response({
            "invited": len(user.get("invited", [])),
            "ref_code": user.get("ref_code"),
            "rewards": user.get("rewards_claimed", [])
        })
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.router.add_get("/api/friends", friends_api)
    app.router.add_static("/webapp", Path(__file__).parent.parent / "webapp", show_index=True)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"API + Mini App on port {port}")

async def main():
    print("Bot starting...")
    asyncio.create_task(health_server())
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
