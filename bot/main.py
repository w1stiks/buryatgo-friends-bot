# BuryatGoFriends Bot
# Unique one-time promo codes for referral rewards
# Webhook mode for Render free Web Service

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
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

# ===== CONFIG =====
BOT_TOKEN = os.getenv("BOT_TOKEN", "9102306819:AAGmIZYova7qPFTXxHM4KLoz9pdeHODJPoo")
CHANNEL_ID = "@buryatgotgk"
CHANNEL_LINK = "https://t.me/buryatgotgk"
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://your-webapp-url.com")

# Render provides PORT
PORT = int(os.getenv("PORT", 10000))
WEBHOOK_PATH = "/webhook"
# Will be set after deploy: https://your-service.onrender.com/webhook
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")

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
    save_data(data)
    link = f"https://t.me/{(await bot.get_me()).username}?start=ref_{user['ref_code']}"
    await callback.message.answer(f"Твоя реферальная ссылка:\n{link}")
    await callback.answer()

@dp.callback_query(F.data == "rewards")
async def rewards(callback: CallbackQuery):
    data = load_data()
    user = get_or_create_user(data, callback.from_user.id)
    count = len(user["invited"])
    claimed = user["rewards_claimed"]

    text = f"Приглашено: <b>{count}</b>\n\n"
    for need, reward in REWARDS.items():
        status = "✅ Получено" if need in claimed else ("🎁 Доступно" if count >= need else f"Нужно ещё {need - count}")
        text += f"{need} друзей — {reward['name']}: {status}\n"

    kb = InlineKeyboardBuilder()
    for need in REWARDS:
        if count >= need and need not in claimed:
            kb.button(text=f"Получить за {need}", callback_data=f"claim_{need}")
    kb.adjust(1)

    await callback.message.answer(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data.startswith("claim_"))
async def claim_reward(callback: CallbackQuery):
    need = int(callback.data.split("_")[1])
    data = load_data()
    user = get_or_create_user(data, callback.from_user.id)
    count = len(user["invited"])

    if need not in REWARDS or count < need or need in user["rewards_claimed"]:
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

async def on_startup(bot: Bot):
    if WEBHOOK_URL:
        await bot.set_webhook(WEBHOOK_URL)
        print(f"Webhook set to {WEBHOOK_URL}")
    else:
        print("WEBHOOK_URL not set, webhook not configured")

async def set_webhook():
    if WEBHOOK_URL:
        url = WEBHOOK_URL.rstrip("/")
        if not url.endswith("/webhook"):
            url = url + "/webhook"
        await bot.set_webhook(url)
        print(f"Webhook set to {url}")
    else:
        print("WARNING: WEBHOOK_URL not set")

def main():
    print(f"Starting webhook bot on port {PORT}...")
    # Set webhook before starting server
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(set_webhook())
    
    app = web.Application()
    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
    )
    webhook_requests_handler.register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)
    
    # Health check for Render
    async def health(request):
        return web.Response(text="ok")
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    
    web.run_app(app, host="0.0.0.0", port=PORT)

if __name__ == "__main__":
    main()
