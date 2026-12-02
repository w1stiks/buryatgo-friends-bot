# BuryatGoFriends Bot
# Unique one-time promo codes for referral rewards
# Long polling mode (more reliable on Render free)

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
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN environment variable is required")

DATA_FILE = Path("/app/data/users.json")
DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

# ===== DATA =====
def load_data():
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text())
        except:
            pass
    return {"users": {}, "used_codes": []}

def save_data(data):
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2))

def generate_code(length=8):
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))

def get_or_create_user(user_id: int, username: str = None):
    data = load_data()
    uid = str(user_id)
    if uid not in data["users"]:
        data["users"][uid] = {
            "username": username,
            "ref_code": generate_code(6),
            "invited": [],
            "rewards": [],
            "created": datetime.utcnow().isoformat()
        }
        save_data(data)
    return data["users"][uid]

# ===== BOT =====
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(CommandStart())
async def cmd_start(message: Message):
    user = get_or_create_user(message.from_user.id, message.from_user.username)
    args = message.text.split(maxsplit=1)
    
    if len(args) > 1 and args[1].startswith("ref_"):
        ref_code = args[1][4:]
        data = load_data()
        for uid, u in data["users"].items():
            if u["ref_code"] == ref_code and uid != str(message.from_user.id):
                if str(message.from_user.id) not in u["invited"]:
                    u["invited"].append(str(message.from_user.id))
                    reward = generate_code(10)
                    u["rewards"].append(reward)
                    data["used_codes"].append(reward)
                    save_data(data)
                    await bot.send_message(
                        int(uid),
                        f"🎁 Тебе пришёл друг!\n\nТвой уникальный промокод:\n<code>{reward}</code>\n\nАктивируй его в BuryatGo.",
                        parse_mode="HTML"
                    )
                break

    kb = InlineKeyboardBuilder()
    kb.button(text="🎮 Открыть BuryatGo", web_app=WebAppInfo(url="https://w1stiks.github.io/buryatgo/"))
    kb.button(text="👥 Пригласить друга", callback_data="invite")
    kb.adjust(1)

    await message.answer(
        f"Амар мэндэ, {message.from_user.first_name}!\n\n"
        "Это бот друзей BuryatGo.\n\n"
        "Приглашай друзей — получай уникальные промокоды на буузы и скины.",
        reply_markup=kb.as_markup()
    )

@dp.callback_query(F.data == "invite")
async def invite(call: CallbackQuery):
    user = get_or_create_user(call.from_user.id, call.from_user.username)
    link = f"https://t.me/{(await bot.get_me()).username}?start=ref_{user['ref_code']}"
    await call.message.answer(
        f"Твоя реферальная ссылка:\n\n{link}\n\n"
        "Отправь её другу. Когда он запустит бота — ты получишь уникальный промокод."
    )
    await call.answer()

@dp.message(Command("mycode"))
async def mycode(message: Message):
    user = get_or_create_user(message.from_user.id, message.from_user.username)
    if user["rewards"]:
        codes = "\n".join(f"• <code>{c}</code>" for c in user["rewards"])
        await message.answer(f"Твои промокоды:\n\n{codes}", parse_mode="HTML")
    else:
        await message.answer("У тебя пока нет промокодов. Пригласи друга!")

@dp.message(Command("stats"))
async def stats(message: Message):
    data = load_data()
    user = data["users"].get(str(message.from_user.id))
    if not user:
        await message.answer("Сначала /start")
        return
    await message.answer(f"Приглашено: {len(user['invited'])}\nРеф-код: {user['ref_code']}")

async def health_server():
    from aiohttp import web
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
            # Create on first open from mini-app
            user = get_or_create_user(int(uid), username or None)
            data = load_data()
            user = data["users"].get(str(uid))
        return web.json_response({
            "invited": len(user.get("invited", [])),
            "ref_code": user.get("ref_code"),
            "rewards": user.get("rewards", [])
        })
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.router.add_get("/api/friends", friends_api)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 10000)))
    await site.start()
    print(f"Health + API server on port {os.getenv('PORT', 10000)}")

async def main():
    print("Starting bot in long polling mode...")
    await bot.delete_webhook(drop_pending_updates=True)
    # Start health server for Render
    asyncio.create_task(health_server())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
