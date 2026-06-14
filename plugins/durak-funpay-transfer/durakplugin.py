import os
import json
import math
import time
import random
import logging
import re
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from FunPayAPI import Account
import FunPayAPI.types
from cardinal import Cardinal
try:
    from durakonline import durakonline
except ImportError:
    print("Установка модуля durakonline...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "durakonline.py"])
    from durakonline import durakonline

bot = None
logger = logging.getLogger("DurakFunpayPlugin")


CONFIG_DIR = "storage/durakplugin"
DEACTIVATED_LOTS_FILE = os.path.join(CONFIG_DIR, "deactivated_lots.json")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
DEFAULT_CONFIG = {
    "token": "",
    "bet": 500,
    "deck": 24
}


waiting_for_friend = {}  # chat_id: dict(order_id=..., step=..., buyer_id=...)

def calc_transfer_steps(start_balance, target_sum, overpay_percent=0.3):
    AVAILABLE_BETS = [
        100, 250, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000,
        250000, 500000, 1000000, 2500000, 5000000, 10000000
    ]
    balance = start_balance
    to_transfer = target_sum
    steps = []
    while to_transfer > 0:
        max_allowed = min(balance, (to_transfer / 0.96) * (1 + overpay_percent))
        bet = max([b for b in AVAILABLE_BETS if b <= max_allowed], default=None)
        if not bet:
            raise Exception(f"Недостаточно баланса для перевода! Осталось: {to_transfer}, баланс: {balance}")
        transferred = bet * 0.96
        steps.append({
            "bet": bet,
            "before_balance": balance,
            "after_balance": balance + transferred,
            "transferred_now": transferred,
            "to_transfer_left": max(0, to_transfer - transferred)
        })
        balance += transferred
        to_transfer -= transferred
    return steps

def load_config():
    if not os.path.exists(CONFIG_DIR):
        os.makedirs(CONFIG_DIR)
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
        return DEFAULT_CONFIG.copy()
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(config):
    if not os.path.exists(CONFIG_DIR):
        os.makedirs(CONFIG_DIR)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


cfg = load_config()
save_config(cfg)


def choose_bet(balance):
    # Возвращает максимально возможную ставку из AVAILABLE_BETS, которая не превышает balance
    for bet in reversed(AVAILABLE_BETS):
        if balance >= bet:
            return bet
    return None


def set_token(message, bot):
    t = message.text.strip()
    cfg = load_config()
    cfg["token"] = t
    save_config(cfg)
    bot.send_message(message.chat.id, "✅ Токен обновлён.")

def set_bet_deck(message, bot):
    parts = message.text.strip().split()
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        bot.send_message(message.chat.id, "❌ Формат: <code>500 24</code>", parse_mode="HTML")
        return
    bet, deck = int(parts[0]), int(parts[1])
    cfg = load_config()
    cfg["bet"] = bet
    cfg["deck"] = deck
    save_config(cfg)
    bot.send_message(message.chat.id, f"✅ Ставка {bet}, колода {deck} обновлены.")

def save_deactivated_lots(lot_ids):
    if not os.path.exists(CONFIG_DIR):
        os.makedirs(CONFIG_DIR)
    with open(DEACTIVATED_LOTS_FILE, "w", encoding="utf-8") as f:
        json.dump(lot_ids, f, ensure_ascii=False)

def load_deactivated_lots():
    if not os.path.exists(DEACTIVATED_LOTS_FILE):
        return []
    with open(DEACTIVATED_LOTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


import time



def deactivate_all_1337_lots(c: Cardinal):
    # Очистить файл перед записью новых id
    try:
        if os.path.exists(DEACTIVATED_LOTS_FILE):
            os.remove(DEACTIVATED_LOTS_FILE)
    except Exception:
        pass

    c.update_lots_and_categories()
    SUBCATEGORY_ID = 1337
    deactivated = []
    try:
        subcategory = c.account.get_subcategory(FunPayAPI.types.SubCategoryTypes.COMMON, SUBCATEGORY_ID)
        my_lots = c.tg_profile.get_sorted_lots(2).get(subcategory, {})
    except Exception as e:
        logger.error(f"[FUNPAY] Ошибка получения лотов: {e}")
        return
    for lot_id, lot in my_lots.items():
        if not isinstance(lot_id, int):
            continue
        try:
            fields = c.account.get_lot_fields(lot_id)
            if fields is None or not fields.active:
                continue
            fields.active = False
            c.account.save_lot(fields)
            logger.info(f"[FUNPAY] Деактивирован лот {lot_id}")
            deactivated.append(lot_id)
            time.sleep(2)
        except Exception as e:
            logger.error(f"[FUNPAY] Ошибка при деактивации лота {lot_id}: {e}")
    save_deactivated_lots(deactivated)

def activate_all_1337_lots(c: Cardinal):
    lot_ids = load_deactivated_lots()
    if not lot_ids:
        logger.info("[FUNPAY] Нет лотов для активации.")
        return
    for lot_id in lot_ids:
        try:
            fields = c.account.get_lot_fields(lot_id)
            if fields is None or fields.active:
                continue
            fields.active = True
            c.account.save_lot(fields)
            logger.info(f"[FUNPAY] Активирован лот {lot_id}")
            time.sleep(2)
        except Exception as e:
            logger.error(f"[FUNPAY] Ошибка при активации лота {lot_id}: {e}")
    # Можно удалить файл после успешной активации:
    try:
        os.remove(DEACTIVATED_LOTS_FILE)
    except Exception:
        pass

def durak_settings_menu():
    global bot
    cfg = load_config()
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("🔑 Токен", callback_data="durak_set_token"),
        InlineKeyboardButton("🎲 Ставка/колода", callback_data="durak_set_betdeck"),
    )
    kb.add(
        InlineKeyboardButton("📄 Показать текущий конфиг", callback_data="durak_show_config"),
        
    )
    kb.add(
        InlineKeyboardButton("Деактивировать лоты", callback_data="durak_deactivate_lots"),
        InlineKeyboardButton("Активировать лоты", callback_data="durak_activate_lots")
    )
    return kb
def handle_durak_settings_command(message):
    global bot
    bot.send_message(message.chat.id, "⚙️ Настройки Durak Online авто-перевода:", reply_markup=durak_settings_menu())

def handle_durak_settings_callback(c, call):
    global bot
    data = call.data
    chat_id = call.message.chat.id

    if data == "durak_show_config":
        cfg = load_config()
        text = f"<code>{json.dumps(cfg, indent=2, ensure_ascii=False)}</code>"
        bot.send_message(chat_id, text, parse_mode="HTML")
        return

    if data == "durak_set_token":
        msg = bot.send_message(chat_id, "✏️ Введите токен (одной строкой):")
        bot.register_next_step_handler(msg, lambda m: set_token(m, bot))
        return

    if data == "durak_set_betdeck":
        msg = bot.send_message(chat_id, "✏️ Введите ставку и размер колоды через пробел (например: <code>500 24</code>)", parse_mode="HTML")
        bot.register_next_step_handler(msg, lambda m: set_bet_deck(m, bot))
        return
    
    if data == "durak_activate_lots":
        bot.send_message(chat_id, "⏳ Начинаю активацию лотов...")
        activate_all_1337_lots(c)
        bot.send_message(chat_id, "✅ Активация завершена.")
        return

    if data == "durak_deactivate_lots":
        bot.send_message(chat_id, "⏳ Начинаю деактивацию лотов...")
        deactivate_all_1337_lots(c)
        bot.send_message(chat_id, "✅ Деактивация завершена.")
        return




def init_commands(c):
    global bot
    bot = c.telegram.bot
    print("[PLUGIN] Registering /durak_settings Telegram command...")

    bot.register_message_handler(handle_durak_settings_command, commands=["durak_settings"])
    bot.register_callback_query_handler(lambda call: handle_durak_settings_callback(c, call),
        func=lambda call: call.data.startswith("durak_"))




def handle_new_order(c, e, *args):
    order = e.order
    full_order = c.account.get_order(order.id)
    if order.subcategory.id != 1337:
        return
    
    # Парсим количество поинтов
    m = re.search(r"(\d+)", order.description or "")
    if not m:
        logger.error("[ORDER] Не удалось определить сумму кредитов")
        return
    total_credits = int(m.group(1))

    cfg = load_config()
    token = cfg.get("token")
    bet = max(1, int(round(total_credits / 10)))
    deck = cfg.get("deck", 24)
    if not token:
        logger.error("В конфиге не задан токен!")
        return
    chat_id = getattr(e, "chat_id", None) or getattr(order, "chat_id", None) or getattr(order, "buyer_id", None)
    print(f"[DEBUG] Новый заказ: chat_id={chat_id}, order_id={order.id}")
    qty = (
        getattr(full_order, "quantity", None)
        or getattr(full_order, "count", None)
        or getattr(full_order, "amount", None)
    )
    if qty > 1:
        try:
            total_credits = total_credits * qty
        except Exception as e:
            logger.error(f"[durak] ❌ Ошибка отмены заказа #{order_id}: {e}")
        


    deactivate_all_1337_lots(c)
    def send_msg(cid, text):
        try:
            c.send_message(cid, text)
        except Exception:
            c.send_message(cid, text)
    
    # 1. Меняем никнейм на уникальный (например, order_id)
    new_nick = f"{order.id}"
    client = durakonline.Client()
    client.authorization.signin_by_access_token(token)
    try:
        client.update_name(new_nick)
    except Exception as ex:
        logger.error(f"[NICK] Не удалось сменить ник: {ex}")
        send_msg(chat_id, f"⚠️ Не удалось сменить ник. Попробуйте позже или обратитесь к продавцу.")
        return
    real_chat_id = int(getattr(order, "buyer_id", 0))
    # 2. Ждём команду от покупателя
    waiting_for_friend[real_chat_id] = {
        "order_id": order.id,
        "step": "wait_buyer_balance",
        "total_credits": total_credits,
        "buyer_id": getattr(order, "buyer_id", None),
        "bet": bet,
        "deck": deck,
        "token": token,
        "new_nick": new_nick
    }
    send_msg(chat_id, "❓ Напишите, сколько сейчас кредитов (баланс) у вас на аккаунте Дурака. (только число)")


def handle_new_message(c, e, *args):
    msg = e.message
    chat_id = getattr(msg, "chat_id", None)
    author_id = getattr(msg, "author_id", None)
    text = getattr(msg, "content", None) or getattr(msg, "text", None)
    state = waiting_for_friend.get(author_id)
    if not chat_id or not author_id or not text:
        return
    print(f"[DEBUG] Новое сообщение: chat_id={chat_id}, author_id={author_id}, text={text}")
    print(f"[DEBUG] Жду от: {list(waiting_for_friend.keys())}")
    # Проверяем — ожидается ли сейчас что-то от этого чата
    if not state:
        return


    new_nick = state["new_nick"]


    if state["step"] == "wait_buyer_balance":
        text_stripped = text.strip()
        if not text_stripped.isdigit():
            c.send_message(chat_id, "❌ Введите только целое число без пробелов и букв (например: 12345).")
            return
        buyer_balance = int(text_stripped)
        state["buyer_balance"] = buyer_balance
        state["step"] = "wait_add_friend"
        c.send_message(chat_id, f"👍 Баланс принят!\nТеперь добавьте ник {new_nick} в друзья и напишите 'добавил', 'сделал' или '+'.")
        return





    # STEP: Ожидаем подтверждения, что покупатель добавил в друзья
    if state["step"] == "wait_add_friend":
        if any(w in text.lower() for w in ("сделал", "добавил", "+")):
            state["step"] = "wait_friend_invite"
            send_msg = lambda cid, t: c.send_message(cid, t)
            send_msg(chat_id, "✅ Ищу вашу заявку в друзья...")
            # Можно тут же сразу попробовать принять заявку:
            try_accept_friend_invite(c, state, chat_id, send_msg)
        # Можно добавить повторную проверку или иные шаги
        return

    # STEP: Ждём заявку в друзья и приём её (эту часть можно вынести в отдельную функцию с таймером)
    if state["step"] == "wait_friend_invite":
        # Пробуем принять заявку
        send_msg = lambda cid, t: c.send_message(cid, t)
        try_accept_friend_invite(c, state, chat_id, send_msg)
        return

def try_accept_friend_invite(c, state, chat_id, send_msg):
    # Просто принимаем единственного друга в списке
    client = durakonline.Client()
    client.authorization.signin_by_access_token(state["token"])
    friends = client.friend.get_list()

    if not friends:
        send_msg(chat_id, "⏳ Нет входящих заявок в друзья. Попробуйте через минуту.")
        return

    # Берём первого (и единственного) пользователя
    friend = friends[0]
    buyer_id = friend.user.id
    client.friend.accept(buyer_id)
    send_msg(chat_id, "✅ Заявка найдена и принята! Сейчас будет приглашение в игру.")

    # Передаём кредиты, вызываем свою функцию
    steps = calc_transfer_steps(state["buyer_balance"], state["total_credits"])
    transfer_credits_with_friend(
        c, client, buyer_id, steps, state["deck"], chat_id, send_msg, state["token"]
    )
    state["step"] = "done"
    waiting_for_friend.pop(chat_id, None)



def get_balance(client):
    # Получить баланс с уже авторизованного клиента!
    try:
        if hasattr(client, "user") and "points" in client.user:
            return int(client.user["points"])
        if hasattr(client, "info") and "points" in client.info:
            return int(client.info["points"])
    except Exception as e:
        logger.warning(f"[BALANCE] Не удалось получить баланс: {e}")
    return None

def transfer_credits_with_friend(c, client, buyer_id, steps, deck, chat_id, send_msg, token, step_idx=0):
    # steps — список {"bet": ..., ...}
    for idx in range(step_idx, len(steps)):
        bet = steps[idx]["bet"]
        transferred = steps[idx]["transferred_now"]
        try:
            room_password = "{:04}".format(random.randint(0, 9999))
            room = client.game.create(password=room_password, bet=bet, deck=deck, players=2)
        except Exception as e:
            logger.error(f"[GAME] Не удалось создать комнату: {e}")
            time.sleep(1)
            return transfer_credits_with_friend(c, client, buyer_id, steps, deck, chat_id, send_msg, token, step_idx=idx)  # Повторяем попытку

        client.game.invite(buyer_id)
        send_msg(chat_id, f"🎮 [{idx+1}/{len(steps)}] Ваша комната на {bet}, пароль: {room_password}\n(Осталось передать: {int(sum(st['transferred_now'] for st in steps[idx+1:]))})\n\nЗаходите — после игры сразу выйдите - бот создаст следующую комнату!")

        # Проверка баланса до
        client1 = durakonline.Client()
        client1.authorization.signin_by_access_token(token)
        prev_balance = get_balance(client1)

        # Жмём "готов", сдаёмся
        for sec in range(20):
            try:
                client.game.ready()
            except Exception:
                pass
            time.sleep(1)
        try:
            client.game.surrender()
        except Exception as e:
            logger.warning(f"[GAME] Не удалось сдаться: {e}")
        time.sleep(2)

        # Проверка баланса после
        client2 = durakonline.Client()
        client2.authorization.signin_by_access_token(token)
        curr_balance = get_balance(client2)
        if curr_balance is not None and prev_balance is not None and curr_balance >= prev_balance:
            send_msg(chat_id, "❌ Ошибка: баланс не уменьшился, бот пересоздаёт комнату.")
            try:
                client.game.leave(room.id)
            except Exception:
                pass
            time.sleep(2)
            return transfer_credits_with_friend(c, client, buyer_id, steps, deck, chat_id, send_msg, token, step_idx=idx)  # Повтор шага

        # Покидаем комнату после игры
        try:
            client.game.leave(room.id)
            time.sleep(4)
        except Exception:
            pass

    send_msg(chat_id, f"✅ Все кредиты успешно переданы!")
    activate_all_1337_lots(c)
    try:
        client.friend.delete(buyer_id)
    except Exception:
        pass




NAME = "DurakFunpayTransfer"
VERSION = "1.0"
CREDITS = "@Ivagakura"
SETTINGS_PAGE = False
DESCRIPTION = "Автоматический перелив кредитов покупателю через Дурак Онлайн"
UUID = "f27a19c2-4b21-48d0-b237-7c87b90e3241"
BIND_TO_NEW_ORDER = [handle_new_order]
BIND_TO_NEW_MESSAGE = [handle_new_message]
BIND_TO_PRE_INIT = [init_commands]
BIND_TO_DELETE = []
