import json
import os
import logging
import subprocess
import sys
import re
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

from FunPayAPI.types import Order

def ensure_module(module_name, pip_name=None):
    try:
        __import__(module_name)
    except ImportError:
        print(f"Модуль {module_name} не найден. Скачиваем...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name or module_name])

ensure_module("openai")
from openai import OpenAI

ensure_module("httpx")
import httpx

# === Метаданные плагина ===
NAME = "GPTAutoSells"
VERSION = "0.1"
DESCRIPTION = "Telegram меню + автопродажа ответов от ChatPGT"
CREDITS = "@Ivagakura"
UUID = "e79b55fd-9449-4200-9c4a-5eb5b0510d43"
SETTINGS_PAGE = False

# === Конфиг ===
CONFIG_PATH = "storage/gptplugin/config.json"
USERS_PATH = "storage/gptplugin/users.json"
LOG_FILE = "gptplugin.log"
DEFAULT_CONFIG = {
    "api_key": "",
    "managers": [],
    "proxy": ""  # например, "http://user:pass@ip:port"
}

MODELS = [
    "gpt-3.5-turbo",
    "gpt-4o",
    "gpt-4-turbo",
    "gpt-4.1"
]

logger = logging.getLogger("FPC.gptplugin")
bot = None
cardinal = None
config = {}
users = {}

SYSTEM_PROMPT = (
    "Ты ассистент, который отвечает на вопросы для платформы FunPay. "
    "Ты ни при каких обстоятельствах не должен: "
    "— упоминать сторонние сайты, сервисы, соцсети, мессенджеры (Telegram, VK, Discord, Instagram, Facebook, YouTube, Twitter и другие), "
    "— вставлять любые ссылки, адреса, e-mail, имена пользователей в соцсетях, "
    "— предлагать перейти куда-либо вне FunPay, "
    "— публиковать промокоды, телефоны, контакты, рекламу.\n"
    "Если вопрос касается сторонних сервисов — отвечай: 'Извините, по правилам FunPay я не могу обсуждать сторонние ресурсы.'\n"
    "Если в вопросе просят ссылку — извинись и откажись.\n"
    "Не используй слова 'ссылка', 'мессенджер', 'группа', 'чат', 'канал', 'сайт', 'форум', 'сервер', 'invite', 'discord', 'tg', 'vk', 'insta' и тому подобное. "
    "Не помогай в обходе правил FunPay.\n"
    "Если вопрос не связан с нарушениями — отвечай обычным образом."
)


def ensure_config():
    if not os.path.exists("storage/gptplugin"):
        os.makedirs("storage/gptplugin")
    if not os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=4, ensure_ascii=False)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config():
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)

def load_users():
    global users
    if os.path.exists(USERS_PATH):
        with open(USERS_PATH, "r", encoding="utf-8") as f:
            users = json.load(f)
    else:
        users = {}

def save_users():
    with open(USERS_PATH, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4, ensure_ascii=False)

def send_long_message(account, chat_id, text, chunk_size=200):
    # Делит текст на части не длиннее chunk_size символов и шлёт каждую
    parts = [text[i:i+chunk_size] for i in range(0, len(text), chunk_size)]
    for part in parts:
        account.send_message(chat_id, part)


def main_menu():
    kb = InlineKeyboardMarkup(row_width=1)
    kb.add(
        InlineKeyboardButton("🔑 API-KEY", callback_data="gpt_set_api_key"),
        InlineKeyboardButton("🌐 Proxy", callback_data="gpt_set_proxy"),
        InlineKeyboardButton("❌ Отключить прокси", callback_data="gpt_disable_proxy")
    )
    return kb


def handle_command(message):
    if message.text == "/gpt_settings":
        bot.send_message(message.chat.id, "Панель управления GPT-плагином", reply_markup=main_menu())

def handle_callback(call):
    data = call.data
    user_id = call.from_user.id
    if data == "gpt_set_api_key":
        msg = bot.send_message(user_id, "Отправьте новый OpenAI API-KEY:")
        bot.register_next_step_handler(msg, receive_api_key)
    elif data == "gpt_set_proxy":
        msg = bot.send_message(user_id, "Отправьте прокси в формате http://user:pass@ip:port (или пусто для отключения):")
        bot.register_next_step_handler(msg, receive_proxy)
    elif data == "gpt_disable_proxy":
        config["proxy"] = ""
        save_config()
        bot.send_message(user_id, "❌ Прокси ОТКЛЮЧЁН!")


def receive_proxy(message):
    config["proxy"] = message.text.strip()
    save_config()
    bot.send_message(message.chat.id, "✅ Прокси сохранён!")

def receive_api_key(message):
    config["api_key"] = message.text.strip()
    save_config()
    bot.send_message(message.chat.id, "✅ API-KEY успешно сохранён!")

# ...и зарегистрируй хендлеры при инициализации:
def init_commands(c):
    global bot, cardinal, config
    cardinal = c
    bot = c.telegram.bot
    config = ensure_config()
    bot.register_message_handler(handle_command, commands=["gpt_settings"])
    bot.register_callback_query_handler(handle_callback, func=lambda call: call.data.startswith("gpt_"))

def log_event(msg):
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO)
    logging.info(msg)

def parse_lot_count(lot_name):
    match = re.search(r"(\d+)", lot_name)
    return int(match.group(1)) if match else 1

# === Хуки ===

def handle_new_order(c, event):
    order = event.order
    order_id = order.id
    try:
        full_order = c.account.get_order(order_id)
    except Exception as e:
        # Логирование и безопасный выход
        logger.error(f"[gpt] Не удалось получить детали заказа {order_id}: {e}")
        return
    title = (getattr(full_order, "title", "") or "").upper()
    desc = (getattr(full_order, "full_description", "") or "").upper()
    # Здесь — твоя фильтрация лота, например по subcategory.id или имени/описанию
    if "BOT: GPT" not in (desc or "").upper():
        print(f'[gpt] {desc}')
        return

    buyer_id = getattr(order, "buyer_id", None)
    chat_id = getattr(order, "chat_id", None) or getattr(order.chat, "id", None)
    count = parse_lot_count(order.description)

    load_users()
    if str(buyer_id) not in users:
        users[str(buyer_id)] = {"requests": 0, "model": MODELS[0]}
    users[str(buyer_id)]["requests"] += count
    save_users()

    log_event(f"[ORDER] {buyer_id} купил {count} запрос(ов)")
    c.account.send_message(chat_id,
        f"Спасибо за покупку!\nВыберите модель для работы:\n{', '.join(MODELS)}\n" +
        "Напишите команду:\n!модель <название_модели>\n" +
        "Текущая: " + users[str(buyer_id)]["model"] +
        "\n\nЧтобы отправить запрос, напиши: !запрос *твой вопрос*"
    )

def handle_new_message(c, event):
    msg = event.message
    chat_id = getattr(msg, "chat_id", None)
    text = getattr(msg, "content", None) or getattr(msg, "text", None)
    author_id = getattr(msg, "author_id", None)
    if not (chat_id and text and author_id):
        return

    load_users()
    user = users.get(str(author_id))
    if not user or user["requests"] <= 0:
        return

    text = text.strip()
    # Смена модели
    if text.startswith("!модель "):
        model = text.split(" ", 1)[1].strip()
        if model not in MODELS:
            c.account.send_message(chat_id, f"Модель '{model}' не найдена. Доступные: {', '.join(MODELS)}")
        else:
            user["model"] = model
            save_users()
            c.account.send_message(chat_id, f"Модель сменена на {model}")
            log_event(f"[MODEL] {author_id} выбрал {model}")
        return

    # Показываем текущую модель и количество
    if text.startswith("!статус"):
        c.account.send_message(chat_id, f"Текущая модель: {user['model']}\nОсталось запросов: {user['requests']}")
        return

    # ====== Только если команда !запрос ======
    if text.startswith("!запрос "):
        query = text[len("!запрос "):].strip()
        if not query:
            c.account.send_message(chat_id, "❌ Пустой запрос. Используй: !запрос твой вопрос")
            return
        try:
            proxy_url = config.get("proxy")

            if proxy_url:
                proxies = {
                    "http://": proxy_url,
                    "https://": proxy_url,
                }
                with httpx.Client(proxy=proxy_url) as http_client:
                    client = OpenAI(api_key=config.get("api_key"), http_client=http_client)
                    messages = [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": query}
                    ]
                    response = client.chat.completions.create(
                        model=user["model"],
                        messages=[{"role": "user", "content": query}],
                        max_tokens=1000
                    )
                    answer = response.choices[0].message.content
            else:
                client = OpenAI(api_key=config.get("api_key"))
                response = client.chat.completions.create(
                    model=user["model"],
                    messages=[{"role": "user", "content": query}],
                    max_tokens=1000
                )
                answer = response.choices[0].message.content
        except Exception as e:
            user["requests"] += 1
            answer = f"Ошибка API: {e}"
            log_event(f"[ERROR] {author_id} ошибка: {e}")



        user["requests"] -= 1
        save_users()
        msg = f"Ответ ({user['model']}):\n{answer}\n\nОсталось запросов: {user['requests']}"
        send_long_message(c.account, chat_id, msg, chunk_size=200)
        log_event(f"[ANSWER] {author_id} ответ, осталось {user['requests']}")
        return




BIND_TO_PRE_INIT = [init_commands]
BIND_TO_NEW_ORDER = [handle_new_order]
BIND_TO_NEW_MESSAGE = [handle_new_message]
BIND_TO_DELETE = []
