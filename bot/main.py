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
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://w1stiks.github.io/buryatgo-friends-bot/")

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

async def is_subscribed(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL_ID, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception:
        return False

@dp.message(CommandStart())
async def cmd_start(message: Message):
    data = load_data()
    user = get_or_create_user(data, message.from_user.id, message.from_user.username, message.from_user.first_name)

    subscribed = await is_subscribed(message.from_user.id)

    args = message.text.split(maxsplit=1)
    if len(args) > 1 and args[1].startswith("check_"):
        code = args[1][6:]
        # Store tg_id for web verification
        import aiohttp
        try:
            async with aiohttp.ClientSession() as s:
                await s.post(
                    "https://us-central1-buryatgo.cloudfunctions.net/refStartCheck",
                    params={"code": code, "tg_id": str(message.from_user.id)}
                )
        except Exception:
            pass
        subscribed = await is_subscribed(message.from_user.id)
        if subscribed:
            await message.answer("✅ Подписка подтверждена! Вернись на страницу — ссылка уже доступна.")
        else:
            await message.answer("Подпишись на канал @buryatgotgk и нажми /start ещё раз.")
        return
    if len(args) > 1 and args[1].startswith("ref_"):
        ref_code = args[1][4:]
        referrer = next((u for u in data["users"].values() if u["ref_code"] == ref_code), None)
        if referrer and str(message.from_user.id) not in referrer["invited"] and referrer["id"] != message.from_user.id:
            if subscribed:
                referrer["invited"].append(str(message.from_user.id))
                user["invited_by"] = referrer["id"]
                await message.answer("✅ Ты засчитан! Приглашение принято.")
            else:
                await message.answer("Сначала подпишись на канал, чтобы приглашение засчиталось.")

    save_data(data)

    if not subscribed:
        kb = InlineKeyboardBuilder()
        kb.button(text="📢 Подписаться на канал", url=CHANNEL_LINK)
        kb.button(text="✅ Я подписался", callback_data="check_sub")
        kb.adjust(1)
        await message.answer(
            "Чтобы пользоваться ботом и получать награды, подпишись на канал:",
            reply_markup=kb.as_markup()
        )
        return

    kb = InlineKeyboardBuilder()
    kb.button(text="📱 Открыть приложение", web_app=WebAppInfo(url=WEBAPP_URL))
    kb.button(text="🔗 Моя ссылка", callback_data="my_link")
    kb.button(text="🎁 Мои награды", callback_data="rewards")
    kb.adjust(1)

    count = len(user["invited"])
    name = message.from_user.first_name or "друг"
    filled = min(10, int(count / 3 * 10)) if count < 3 else 10
    bar = "▰" * filled + "▱" * (10 - filled)
    await message.answer(
        f"<b>Сайн байна, {name}</b> ❄️\n\n"
        "Готовим BuryatGo к большому запуску.\n"
        "Мы растём за счёт сарафанного радио, поэтому хотим отблагодарить тех, кто помогает нам собирать живое комьюнити к Новому году.\n\n"
        "╭─────────────────────╮\n"
        f"🎄 Приглашено друзей: <b>{count}</b>\n"
        f"🥟 До первой награды: <b>{min(count, 3)} / 3</b>\n"
        f"<code>{bar}</code>\n"
        "╰─────────────────────╯\n\n"
        "Зови друзей в @buryatgotgk — за каждые несколько приглашений бот выдаст одноразовый промокод на буузы или подписку Super.\n\n"
        "Сбор продлится до <b>25 декабря</b>.\n"
        "Все награды (буузы и Super) — это виртуальные бонусы для вашей юрты. Активировать их можно будет сразу после выхода игры <b>1 января</b>.",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "check_sub")
async def check_sub(callback: CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.message.delete()
        await cmd_start(callback.message)
    else:
        await callback.answer("Ты ещё не подписан", show_alert=True)

@dp.callback_query(F.data == "my_link")
async def my_link(callback: CallbackQuery):
    data = load_data()
    user = get_or_create_user(data, callback.from_user.id)
    me = await bot.get_me()
    link = f"https://t.me/{me.username}?start=ref_{user['ref_code']}"
    invited = len(user["invited"])
    await callback.message.answer(
        "🔗 <b>Твоя ссылка для друзей</b>\n\n"
        "╭─────────────────────╮\n"
        f"❄️ Приглашено друзей: <b>{invited}</b>\n"
        "╰─────────────────────╯\n\n"
        "Перешли эту ссылку тем, кому интересен бурятский язык.\n"
        "Друг сразу попадёт в бота, а когда выполнит условия — тебе придёт уведомление, и счётчик обновится.\n\n"
        f"<code>{link}</code>",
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
    lines = []
    for need, reward in REWARDS.items():
        claimed = need in user["rewards_claimed"]
        if claimed:
            mark = "✅"
        elif count >= need:
            mark = "🔓"
        else:
            mark = "🔒"
        lines.append(f"{mark} {need} друзей — {reward['name']}")
    text = (
        "🎁 <b>Награды за друзей</b>\n\n"
        "╭─────────────────────╮\n"
        f"🎄 Приглашено друзей: <b>{count}</b>\n"
        "╰─────────────────────╯\n\n"
        + "\n".join(lines) + "\n\n"
        "Как только наберёшь нужное количество, здесь откроется одноразовый промокод.\n\n"
        "Все бонусы виртуальные — их можно будет активировать в игре BuryatGo после релиза <b>1 января</b>."
    )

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

async def main():
    print("Bot starting...")
    await bot.delete_webhook(drop_pending_updates=True)
    await asyncio.sleep(1)
    await dp.start_polling(bot, allowed_updates=["message", "callback_query"])

if __name__ == "__main__":
    asyncio.run(main())
