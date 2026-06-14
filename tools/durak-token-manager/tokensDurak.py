import json
import os
import time
import asyncio
try:
    from durakonline import durakonline
except ImportError:
    print("Установка модуля durakonline...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "durakonline.py"])
    from durakonline import durakonline
try:
    from aiogram import Bot, Dispatcher, types, F
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.state import State, StatesGroup
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    from aiogram.fsm.storage.memory import MemoryStorage
except ImportError:
    print("Установка модуля aiogram...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "aiogram"])
    from aiogram import Bot, Dispatcher, types, F
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.state import State, StatesGroup
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    from aiogram.fsm.storage.memory import MemoryStorage

BOT_TOKEN = "твой-токен-бота-из-@BotFather"
CONFIG_FILE = "config.json"
FARM_STOP_REQUESTED = False
FARM_IS_RUNNING = False
SERVERS = ["u1", "u2", "u3", "u4", "u5", "u6", "u7", "u8", "u9", "uA", "uB", "uC", "uD"]

def load_config():
    if not os.path.exists(CONFIG_FILE):
        config = {
            "main": "",
            "intermediaries": [],
            "slaves": [],
            "empty_slaves": [],
            "bet": 500,
            "deck": 24
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_config(config):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

def get_credits(client):
    return client.info['points']

def sanitize_token(token: str) -> str:
    return token.replace("\\", "")


def claim_free_credits_for_empty_slaves():
    config = load_config()
    tokens = config.get("empty_slaves", []).copy()
    if not tokens:
        print("[INFO] Нет empty_slaves для получения кредитов.")
        return
    for t in tokens:
        try:
            client = durakonline.Client()
            client.authorization.signin_by_access_token(t)
            credits = get_credits(client)
            print(f"[INFO] Баланс: {credits} кредитов у токена {t[:6]}...")
            if credits < 1400:
                print("[INFO] Недостаточно кредитов, пробуем получить бесплатные...")
                try:
                    result = client.buy_points()
                    print(f"[INFO] Ответ на попытку получить бесплатные кредиты: {result}")
                    time.sleep(2)
                except Exception as e:
                    print(f"[WARN] Не удалось получить бесплатные кредиты: {e}")
            else:
                print("[INFO] Кредитов достаточно для матча.")
            # Переносим токен обратно в slaves
            config['empty_slaves'].remove(t)
            config['slaves'].append(t)
            save_config(config)
            print(f"[INFO] Токен {t[:6]}... возвращён из empty_slaves.")
        except Exception as e:
            print(f"[WARN] Не удалось обработать токен {t[:6]}...: {e}")
    from tokensDurak import main as do_farm
    do_farm()

async def auto_claim_credits_loop():
    INTERVAL = 7 * 60 * 60  # 7 часов в секундах
    while True:
        print("\n[RUN] Автоматически получаю бесплатные кредиты на всех empty_slaves...")
        claim_free_credits_for_empty_slaves()
        print("[SLEEP] Жду 7 часов до следующей автоматической попытки.")
        await asyncio.sleep(INTERVAL)
        

main_kb = ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
    [KeyboardButton(text="🟢 Старт перелива")],
    [KeyboardButton(text="⏹ Перелив на главного")],
    [KeyboardButton(text="💰 Получить бесплатные кредиты")],
    [KeyboardButton(text="🔑 Основной токен"), KeyboardButton(text="🤖 Токены рабов"), KeyboardButton(text="🤖 Токены посредников")],
    [KeyboardButton(text="⚙️ Ставка/колода"), KeyboardButton(text="📄 Показать конфиг")]
])


class ChangeState(StatesGroup):
    main = State()
    intermediaries = State()
    slaves = State()
    bet_deck = State()

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(F.text == "/start")
async def start_cmd(msg: types.Message):
    await msg.answer("DurakOnline авто-фарм: меню управления", reply_markup=main_kb)

@dp.message(F.text == "📄 Показать конфиг")
async def show_config(msg: types.Message):
    config = load_config()
    txt = json.dumps(config, indent=2, ensure_ascii=False)
    await msg.answer(f"<code>{txt}</code>", parse_mode="HTML")

@dp.message(F.text == "🔑 Основной токен")
async def set_main_token(msg: types.Message, state: FSMContext):
    await msg.answer("Пришли токен основного аккаунта в одном сообщении.")
    await state.set_state(ChangeState.main)

@dp.message(F.text == "🤖 Токены рабов")
async def set_slave_tokens(msg: types.Message, state: FSMContext):
    await msg.answer("Пришли токены рабов, каждый в новой строке.")
    await state.set_state(ChangeState.slaves)

@dp.message(F.text == "🤖 Токены посредников")
async def set_intermediaries_tokens(msg: types.Message, state: FSMContext):
    await msg.answer("Пришли токены посредников, каждый в новой строке.")
    await state.set_state(ChangeState.intermediaries)

@dp.message(F.text == "⚙️ Ставка/колода")
async def set_bet_deck(msg: types.Message, state: FSMContext):
    await msg.answer("Пришли ставку и размер колоды через пробел (например: <code>500 24</code>)", parse_mode="HTML")
    await state.set_state(ChangeState.bet_deck)

@dp.message(ChangeState.main)
async def save_main(m: types.Message, state: FSMContext):
    config = load_config()
    config["main"] = m.text.strip().replace("\\", "")
    save_config(config)
    await m.answer("Основной токен обновлён.", reply_markup=main_kb)
    await state.clear()

@dp.message(ChangeState.intermediaries)
async def save_intermediaries(m: types.Message, state: FSMContext):
    config = load_config()
    config["intermediaries"] = [t.strip().replace("\\", "") for t in m.text.splitlines() if t.strip()]
    save_config(config)
    await m.answer("Токены посредников обновлены.", reply_markup=main_kb)
    await state.clear()


async def run_transfer_to_main():
    from tokensDurak import transfer_all_intermediaries_to_main
    transfer_all_intermediaries_to_main()


@dp.message(ChangeState.slaves)
async def save_slaves(m: types.Message, state: FSMContext):
    config = load_config()
    config["slaves"] = [t.strip().replace("\\", "") for t in m.text.splitlines() if t.strip()]
    save_config(config)
    await m.answer("Токены рабов обновлены.", reply_markup=main_kb)
    await state.clear()

@dp.message(ChangeState.bet_deck)
async def save_bet_deck(m: types.Message, state: FSMContext):
    parts = m.text.strip().split()
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        config = load_config()
        config["bet"] = int(parts[0])
        config["deck"] = int(parts[1])
        save_config(config)
        await m.answer("Ставка и колода обновлены.", reply_markup=main_kb)
    else:
        await m.answer("Неверный формат. Введи два числа через пробел.")
    await state.clear()

@dp.message(F.text == "🟢 Старт перелива")
async def start_transfer(msg: types.Message):
    await msg.answer("🚀 Начинаю перелив. Это может занять много времени, статус смотри в логах консоли.")
    asyncio.create_task(run_farm_async())

async def run_farm_async():
    from tokensDurak import main
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, main)


@dp.message(F.text == "⏹ Перелив на главного")
async def transfer_to_main(msg: types.Message):
    await msg.answer("⏳ Начинаю перелив с посредников на основной аккаунт. Это может занять много времени, статус смотри в логах консоли.")
    asyncio.create_task(run_transfer_to_main())


@dp.message(F.text == "⏹ Остановить перелив")
async def stop_farm(msg: types.Message):
    global FARM_STOP_REQUESTED
    FARM_STOP_REQUESTED = True
    await msg.answer("🛑 Перелив остановлен. Текущий матч будет завершён и оба аккаунта выйдут из комнаты.")


@dp.message(F.text == "💰 Получить бесплатные кредиты")
async def claim_credits(msg: types.Message):
    await msg.answer("Начинаю попытки получить бесплатные кредиты на всех токенах...")
    from tokensDurak import claim_free_credits_if_needed
    from durakonline import durakonline
    config = load_config()
    results = []
    tokens_to_check = config.get("empty_slaves", []).copy()  # <--- Важно!
    for t in tokens_to_check:
        try:
            client = durakonline.Client()
            client.authorization.signin_by_access_token(t)
            claim_free_credits_if_needed(client)
            config['empty_slaves'].remove(t)
            config['slaves'].append(t)
            print(f"[INFO] Токен {t[:6]}... возвращён из empty_slaves.")
            save_config(config)
            results.append(f"{t[:6]}... OK")
        except Exception as e:
            results.append(f"{t[:6]}... {e}")
    await msg.answer("\n".join(results))

async def main_async():
    # Фоновая задача каждые 7 часов
    asyncio.create_task(auto_claim_credits_loop())

    print("Бот запущен! Ожидает команды в Telegram и автоматически получает бесплатные кредиты.")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main_async())




CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "main": "",
    "slaves": [],
    "intermediaries": [],
    "bet": 500,
    "deck": 24
}

def ensure_config():
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
        print(f"Создан новый {CONFIG_FILE}. Заполни токены и параметры.")
        exit(0)
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        config = json.load(f)
    # значения по умолчанию, если не заданы
    if "bet" not in config:
        config["bet"] = 500
    if "deck" not in config:
        config["deck"] = 24
    if not config.get("main") or not config.get("slaves"):
        print("Заполни токены в config.json!")
        exit(0)
    return config


    


def claim_free_credits_if_needed(client):
    credits = get_credits(client)
    print(f"[INFO] Баланс: {credits} кредитов")
    if credits < 1400:
        print("[INFO] Недостаточно кредитов, пробуем получить бесплатные...")
        try:
            result = client.buy_points()
            print(f"[INFO] Ответ на попытку получить бесплатные кредиты: {result}")
            time.sleep(2)
        except Exception as e:
            print(f"[WARN] Не удалось получить бесплатные кредиты: {e}")
    else:
        print("[INFO] Кредитов достаточно для матча.")


import random

def five_auto_turns(main, slave):
    main_uid = main.uid
    slave_uid = slave.uid
    try:
        slave.game.surrender()
        print("[GAME] Раб сдался")
    except Exception as e:
        print(f"[GAME] Не удалось сдаться: {e}")

def transfer_intermediary_to_main(intermediary_token, main_token, deck=24):
    # Перелив с посредника на главного. Ставка фикс 10 000.
    bet = 10000
    server = random.choice(SERVERS)
    print(f"[INFO] Используем сервер {server} для этого перелива.")

    intermediary = durakonline.Client(server_id=server)
    main = durakonline.Client(server_id=server)
    intermediary.authorization.signin_by_access_token(intermediary_token)
    main.authorization.signin_by_access_token(main_token)
    balance = get_credits(intermediary)
    num_matches = balance // bet
    print(f"[INFO] Баланс посредника: {balance}, можно сыграть {num_matches} игр по 10 000")
    if num_matches == 0:
        print("[INFO] У посредника недостаточно кредитов для передачи на главного.")
        return
    for match_num in range(1, num_matches + 1):
        print(f"[MAIN] Перелив {match_num} из {num_matches} — {bet} кр.")
        room_password = "{:04}".format(random.randint(0, 9999))
        try:
            room = intermediary.game.create(password=room_password, bet=bet, deck=deck, players=2)
        except Exception as e:
            print(f"[ERROR] Не удалось создать комнату: {e}")
            continue

        print(f"[DEBUG] room_id: {getattr(room, 'id', None)}, пароль: {room_password}")
        time.sleep(2)

        for attempt in range(1, 20):
            try:
                main = durakonline.Client(server_id=server)
                main.authorization.signin_by_access_token(main_token)
                main.game.join(str(room_password), room.id)
                print(f"[+] Главный присоединился к комнате на попытке {attempt}!")
                break
            except Exception as e:
                print(f"[ERROR] Попытка {attempt}: не удалось присоединиться: {e}")
                time.sleep(1)
                continue

        try:
            intermediary.game.ready()
            main.game.ready()
            print("[+] Оба игрока готовы!")
        except Exception as e:
            print(f"[ERROR] Не удалось нажать готовность: {e}")
        time.sleep(2)

        try:
            five_auto_turns(main, intermediary)
        except Exception as e:
            print(f"[ERROR] Ошибка в five_auto_turns: {e}")

        try:
            intermediary.game.leave(room.id)
            main.game.leave(room.id)
        except Exception as e:
            print(f"[INFO] Ошибка при выходе из комнаты: {e}")

        print("-" * 40)
        time.sleep(random.uniform(2, 7))

def transfer_all_intermediaries_to_main():
    config = load_config()
    intermediaries = config["intermediaries"]
    main_token = config["main"]
    deck = config.get("deck", 24)
    for i, intermediary_token in enumerate(intermediaries):
        print(f"\n==> Посредник #{i+1} будет переливать кредиты на главного")
        try:
            transfer_intermediary_to_main(intermediary_token, main_token, deck)
        except Exception as e:
            print(f"[!] Ошибка для токена {intermediary_token}: {e}")



def play_and_lose(slave_token, intermediary_token, bet, deck):
    # Всё остальное аналогично play_and_lose, только теперь:
    # slave → intermediary (а не slave → main)
    global FARM_STOP_REQUESTED
    server = random.choice(SERVERS)
    print(f"[INFO] Используем сервер {server} для этого перелива.")
    slave = durakonline.Client(server_id= server)
    intermediary = durakonline.Client(server_id= server)
    slave.authorization.signin_by_access_token(slave_token)
    intermediary.authorization.signin_by_access_token(intermediary_token)


    intermediary_credits = get_credits(intermediary)
    print(f"[INFO] Баланс посредника перед фармом: {intermediary_credits}")
    if intermediary_credits < 1000:
        print("[INFO] Баланс посредника меньше 1000 — пробуем получить бесплатные кредиты...")
        try:
            claim_free_credits_if_needed(intermediary)
        except Exception as e:
            print(f"[ERROR] Ошибка при получении бесплатных кредитов посреднику: {e}")
            return

    balance = get_credits(slave)
    num_matches = balance // bet




    print(f"[INFO] Баланс сливного: {balance} кредитов, можно сыграть {num_matches} матчей по {bet}")
    if num_matches == 0:
        print("[STOP] Недостаточно кредитов — переносим токен в empty_slaves.")
        config = load_config()
        config['slaves'].remove(slave_token)
        config.setdefault('empty_slaves', []).append(slave_token)
        save_config(config)
        return

    for match_num in range(1, num_matches + 1):
        if FARM_STOP_REQUESTED:
            print("[STOP] Перелив остановлен по запросу.")
            try:
                slave.game.leave()
                intermediary.game.leave()
            except:
                pass
            return

        print(f"==> Игра #{match_num} из {num_matches} для текущего токена")
        room_password = "{:04}".format(random.randint(0, 9999))
        # Далее всё как у тебя, только вместо main_token → intermediary_token
        # join комнату через intermediary, а не main

        try:
            room = slave.game.create(password=room_password, bet=bet, deck=deck, players=2)
        except Exception as e:
            print(f"[ERROR] Не удалось создать комнату: {e}")
            continue

        print(f"[DEBUG] room_id: {getattr(room, 'id', None)}, пароль: {room_password}")
        time.sleep(2)

        joined = False
        for attempt in range(1, 20):
            try:
                intermediary = durakonline.Client(server_id=server)
                intermediary.authorization.signin_by_access_token(intermediary_token)
                intermediary.game.join(str(room_password), room.id)
                print(f"[+] Посредник присоединился к комнате на попытке {attempt}!")
                joined = True
                break
            except Exception as e:
                print(f"[ERROR] Попытка {attempt}: не удалось присоединиться: {e} | ждём 1 сек.")
                time.sleep(1)
                continue

        # Оба игрока готовы, сдаёмся и т.д. — всё остальное оставь как есть
        try:
            slave.game.ready()
            intermediary.game.ready()
            print("[+] Оба игрока готовы!")
        except Exception as e:
            print(f"[ERROR] Не удалось нажать готовность: {e}")
        time.sleep(2)

        time.sleep(2)
        try:
            five_auto_turns(intermediary, slave)
        except Exception as e:
            print(f"[ERROR] Ошибка в five_auto_turns: {e}")

        try:
            slave.game.leave(room.id)
            intermediary.game.leave(room.id)
        except Exception as e:
            print(f"[INFO] Ошибка при выходе из комнаты: {e}")
        print("-" * 40)
        time.sleep(random.uniform(2, 7))

        if FARM_STOP_REQUESTED:
            print("[STOP] Перелив остановлен после матча.")
            return

def main():
    global FARM_STOP_REQUESTED
    config = ensure_config()
    slaves = config["slaves"]
    intermediaries = config["intermediaries"]
    bet = config.get("bet", 500)
    deck = config.get("deck", 24)

    while not FARM_STOP_REQUESTED:
        config = load_config()
        slaves = config["slaves"]
        if not slaves:
            print("=== Нет больше рабов для фарма. Работа завершена. ===")
            break
        for i, slave_token in enumerate(slaves):
            if FARM_STOP_REQUESTED:
                print("[STOP] Перелив остановлен по запросу пользователя.")
                return
            # Выбираем случайного посредника
            intermediary_token = random.choice(intermediaries)
            print(f"\n==> Раб #{i+1} будет переливать кредиты на посредника")
            try:
                play_and_lose(slave_token, intermediary_token, bet, deck)
            except Exception as e:
                print(f"[!] Ошибка для токена {slave_token}: {e}")
    print("=== Все аккаунты-рабы закончились или фарм остановлен. ===")


