import telebot
import json
import os
import random
import time
import threading
from datetime import datetime, timedelta
from telebot import types
from datasportsapi import DataSportsAPI, DataSportsAPIError
from flask import Flask

# ================= НАСТРОЙКИ =================
TOKEN = '9249943805:AAHzDy4MpxV4iyWX1gPOE_gSobRYs4CrR_E'
DATASPORTS_KEY = 'sk_live_34e3213487782fc50068df3d20a7ccf098584c2eef27aad7'
ADMIN_ID = 6170286634 
CHANNEL_ID = -1004215885788 

bot = telebot.TeleBot(TOKEN)
client = DataSportsAPI(api_key=DATASPORTS_KEY)
DB_FILE = 'betting.json'

active_match_menus = {}
app = Flask(__name__)

@app.route('/')
def home():
    return "Букмекерский бот работает!"

TEAM_TRANSLATIONS = {
    "Arsenal": "Арсенал", "Aston Villa": "Астон Вилла", "Bournemouth": "Борнмут",
    "Brentford": "Брентфорд", "Brighton": "Брайтон", "Chelsea": "Челси",
    "Crystal Palace": "Кристал Пэлас", "Everton": "Эвертон", "Fulham": "Фулхэм",
    "Ipswich": "Ипсвич", "Leicester": "Лестер", "Liverpool": "Ливерпуль",
    "Manchester City": "Манчестер Сити", "Manchester United": "Манчестер Юнайтед",
    "Newcastle": "Ньюкасл", "Nottingham Forest": "Ноттингем Форест",
    "Southampton": "Саутгемптон", "Tottenham": "Тоттенхэм", "West Ham": "Вест Хэм",
    "Wolves": "Вулверхэмптон",
    "Alaves": "Алавес", "Athletic Club": "Атлетик Бильбао", "Atletico Madrid": "Атлетико Мадрид",
    "Barcelona": "Барселона", "Celta Vigo": "Сельта", "Espanyol": "Эспаньол",
    "Getafe": "Хетафе", "Girona": "Жирона", "Las Palmas": "Лас-Пальмас",
    "Leganes": "Леганес", "Mallorca": "Мальорка", "Osasuna": "Осасуна",
    "Rayo Vallecano": "Райо Вальекано", "Real Betis": "Реал Бетис", "Real Madrid": "Реал Мадрид",
    "Real Sociedad": "Реал Сосьедад", "Sevilla": "Севилья", "Valencia": "Валенсия",
    "Valladolid": "Вальядолид", "Villarreal": "Вильярреал",
    "Atalanta": "Аталанта", "Bologna": "Болонья", "Cagliari": "Кальяри",
    "Como": "Комо", "Empoli": "Эмполи", "Fiorentina": "Фиорентина",
    "Genoa": "Дженоа", "Hellas Verona": "Верона", "Inter": "Интер",
    "Juventus": "Ювентус", "Lazio": "Лацио", "Lecce": "Лечче",
    "AC Milan": "Милан", "Monza": "Монца", "Napoli": "Наполи",
    "Parma": "Парма", "Roma": "Рома", "Torino": "Торино", "Udinese": "Удинезе",
    "Augsburg": "Аугсбург", "Bayer Leverkusen": "Байер", "Bayern Munich": "Бавария",
    "Bochum": "Бохум", "Borussia Dortmund": "Боруссия Дортмунд", "Borussia M'gladbach": "Боруссия Мёнхенгладбах",
    "Eintracht Frankfurt": "Айнтрахт", "Freiburg": "Фрайбург", "Heidenheim": "Хайденхайм",
    "Hoffenheim": "Хоффенхайм", "Holstein Kiel": "Хольштайн Киль", "Mainz": "Майнц",
    "RB Leipzig": "РБ Лейпциг", "St. Pauli": "Санкт-Паули", "Stuttgart": "Штутгарт",
    "Union Berlin": "Унион Берлин", "Werder Bremen": "Вердер", "Wolfsburg": "Вольфсбург",
    "Lens": "Ланс", "Lille": "Лилль", "Marseille": "Марсель",
    "Lyon": "Лион", "Monaco": "Монако", "Nice": "Ницца",
    "PSG": "ПСЖ", "Paris Saint-Germain": "ПСЖ", "Rennes": "Ренн",
    "Toulouse": "Тулуза", "Strasbourg": "Страсбург", "Nantes": "Нант",
    "Zenit": "Зенит", "Spartak Moscow": "Спартак", "CSKA Moscow": "ЦСКА",
    "Lokomotiv Moscow": "Локомотив", "Krasnodar": "Краснодар", "Rostov": "Ростов",
    "Dinamo Moscow": "Динамо Москва", "Rubin Kazan": "Рубин",
    "Porto": "Порту", "Benfica": "Бенфика", "Sporting CP": "Спортинг",
    "Ajax": "Аякс", "PSV": "ПСВ", "Feyenoord": "Фейеноорд",
    "Celtic": "Селтик", "Rangers": "Рейнджерс", "Galatasaray": "Галатасарай",
    "Fenerbahce": "Фенербахче", "Besiktas": "Бешикташ", "Shakhtar Donetsk": "Шахтер",
    "Dinamo Zagreb": "Динамо Загреб", "Red Star Belgrade": "Црвена Звезда",
    "Olympiacos": "Олимпиакос", "Panathinaikos": "Панатинаикос",
    "Jagiellonia Białystok": "Ягеллония", "Hapoel Be'er Sheva": "Хапоэль Беэр-Шева",
    "AZ Alkmaar": "АЗ Алкмар", "SK Sturm Graz": "Штурм", "Viktoria Plzen": "Виктория Пльзень",
    "FC Copenhagen": "Копенгаген", "Molde": "Мольде", "Bodo/Glimt": "Будё-Глимт"
}

def translate_team(name):
    clean_name = name.strip()
    return TEAM_TRANSLATIONS.get(clean_name, clean_name)

# ================= АВТОСОХРАНЕНИЕ =================
def download_db_from_channel():
    try:
        chat_info = bot.get_chat(CHANNEL_ID)
        pinned = chat_info.pinned_message
        if pinned and pinned.document:
            file_info = bot.get_file(pinned.document.file_id)
            downloaded = bot.download_file(file_info.file_path)
            with open(DB_FILE, 'wb') as f:
                f.write(downloaded)
            print("✅ База скачана из канала.")
    except Exception as e:
        print(f"❌ Ошибка скачивания: {e}")

def upload_db_to_channel():
    try:
        with open(DB_FILE, 'rb') as f:
            msg = bot.send_document(CHANNEL_ID, f, caption="🗄 Актуальная база")
        bot.pin_chat_message(CHANNEL_ID, msg.message_id)
    except Exception as e:
        print(f"❌ Ошибка загрузки: {e}")

# ================= БАЗА =================
def load_db():
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {"users": {}, "matches": {}, "next_match_id": 1}
    return {"users": {}, "matches": {}, "next_match_id": 1}

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    upload_db_to_channel()

# ================= БАЗОВЫЕ КОМАНДЫ =================

@bot.message_handler(commands=['start'])
def start(message):
    user_id = str(message.from_user.id)
    db = load_db()
    if user_id not in db["users"]:
        db["users"][user_id] = {"name": message.from_user.first_name, "balance": 1000, "bets": []}
        save_db(db)
        bot.send_message(message.chat.id, "👋 Добро пожаловать в **Букмекерскую Контору**!\nБаланс: **1000 🪙**.\n\nПиши /menu.")
    else:
        bot.send_message(message.chat.id, "Ты уже в игре. Пиши /menu.")

@bot.message_handler(commands=['menu'])
def menu(message):
    text = (
        "🎰 **Главное меню:**\n\n"
        "🏆 /matches — Список матчей (ставки)\n"
        "📊 /mybets — Мои ставки\n"
        "❌ /cancelbet — Отменить ставку\n"
        "💰 /balance — Мой баланс\n"
        "💸 /transfer — Перевести монеты\n"
        "👤 /myid — Узнать свой ID\n"
    )
    bot.send_message(message.chat.id, text, parse_mode='Markdown')

@bot.message_handler(commands=['balance'])
def balance(message):
    user_id = str(message.from_user.id)
    db = load_db()
    if user_id not in db["users"]: return bot.reply_to(message, "Сначала /start")
    bot.reply_to(message, f"💰 Твой баланс: **{db['users'][user_id]['balance']} 🪙**", parse_mode='Markdown')

@bot.message_handler(commands=['myid'])
def my_id(message):
    bot.reply_to(message, f"Твой Telegram ID: `{message.from_user.id}`", parse_mode='Markdown')

# ================= ПЕРЕВОД =================

@bot.message_handler(commands=['transfer'])
def transfer_money(message):
    try:
        args = message.text.split()
        if len(args) < 3: return bot.reply_to(message, "❌ Формат: `/transfer ID Сумма`", parse_mode='Markdown')
        target_id, amount = args[1], int(args[2])
        user_id = str(message.from_user.id)
        db = load_db()
        if user_id not in db["users"]: return bot.reply_to(message, "Сначала /start")
        if target_id not in db["users"]: return bot.reply_to(message, "❌ Получатель не найден.")
        if db["users"][user_id]["balance"] < amount: return bot.reply_to(message, "❌ Недостаточно средств.")
        
        db["users"][user_id]["balance"] -= amount
        db["users"][target_id]["balance"] += amount
        save_db(db)
        bot.reply_to(message, f"✅ Переведено **{amount} 🪙** игроку.", parse_mode='Markdown')
    except: bot.reply_to(message, "❌ Введи ID и сумму.")

# ================= МАТЧИ (АДМИН) =================

@bot.message_handler(commands=['today'])
def today_matches(message):
    if message.from_user.id != ADMIN_ID: return bot.reply_to(message, "⛔ Нет прав.")
    bot.reply_to(message, "⏳ Загружаю матчи на сегодня...")
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        response = client.fixtures.list(date=today, sport="football")
        fixtures = response.get("data", [])
        if not fixtures: return bot.send_message(message.chat.id, "Матчей не найдено.")
        
        markup = types.InlineKeyboardMarkup(row_width=1)
        for fixture in fixtures[:10]:
            btn = types.InlineKeyboardButton(f"{fixture['home']['name']} vs {fixture['away']['name']}", callback_data=f"create_{fixture['id']}")
            markup.add(btn)
        bot.send_message(message.chat.id, "Выбери матч:", reply_markup=markup)
    except Exception as e: bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

@bot.callback_query_handler(func=lambda call: call.data.startswith('create_'))
def create_match_from_api(call):
    if call.from_user.id != ADMIN_ID: return bot.answer_callback_query(call.id, "⛔ Нет прав.")
    fixture_id = call.data.split('_')[1]
    try:
        fixture = client.fixtures.get(fixture_id)
        home = translate_team(fixture["data"]["home"]["name"])
        away = translate_team(fixture["data"]["away"]["name"])
        msg = bot.send_message(call.message.chat.id, f"Матч: **{home} vs {away}**\n\nВведи через пробел: Кэф1 КэфX Кэф2\nПример: `1.5 3.0 3.2`", parse_mode='Markdown')
        bot.register_next_step_handler(msg, lambda m: process_coeffs(m, fixture_id, home, away))
        bot.answer_callback_query(call.id)
    except Exception as e: bot.answer_callback_query(call.id, f"Ошибка: {e}")

def process_coeffs(message, fixture_id, home, away):
    try:
        args = message.text.split()
        if len(args) < 3: return bot.reply_to(message, "❌ Нужно 3 числа: Кэф1 КэфX Кэф2. Пример: `1.5 3.0 3.2`", parse_mode='Markdown')
        
        k1, kx, k2 = float(args[0]), float(args[1]), float(args[2])
        
        db = load_db()
        m_id = str(db["next_match_id"])
        db["next_match_id"] += 1
        
        db["matches"][m_id] = {
            "team1": home, "team2": away,
            "k1": k1, "kx": kx, "k2": k2,
            "pool": 0, "status": "open",
            "api_fixture_id": fixture_id,
        }
        save_db(db)
        
        bot.send_message(message.chat.id, f"✅ Матч создан!\nID: `{m_id}`\n{home} vs {away}\nКэфы: {k1} / {kx} / {k2}\n\nБот сам проверит результат в API.", parse_mode='Markdown')
        
        # Запускаем фоновую проверку
        threading.Thread(target=monitor_match, args=(m_id, fixture_id, message.chat.id), daemon=True).start()
        
    except ValueError:
        bot.reply_to(message, "❌ Ошибка формата. Введи 3 числа.")

# ================= ПРОВЕРКА МАТЧА ЧЕРЕЗ API =================

def monitor_match(match_id, api_fixture_id, chat_id):
    while True:
        try:
            db = load_db()
            match = db["matches"].get(match_id)
            if not match or match["status"] != "open":
                break # Матч закрыт или удален
            
            fixture = client.fixtures.get(api_fixture_id)
            data = fixture["data"]
            status = data["status"]["type"].upper() # Приводим к верхнему регистру
            
            # Список всех возможных статусов "матч закончен"
            finished_statuses = ["FINISHED", "ENDED", "FT", "AET", "PEN"]
            
            if status in finished_statuses:
                home_score = data["homeScore"]["current"]
                away_score = data["awayScore"]["current"]
                
                if home_score > away_score: winner = "1"
                elif away_score > home_score: winner = "2"
                else: winner = "X"
                
                finalize_match(match_id, winner, chat_id, auto=True)
                break 
                
        except Exception as e:
            print(f"Ошибка проверки матча {match_id}: {e}")
        
        # Спим 15 минут и проверяем снова
        time.sleep(900)

@bot.message_handler(commands=['finishmatch'])
def finish_match_manual(message):
    if message.from_user.id != ADMIN_ID: 
        return bot.reply_to(message, "⛔ Нет прав.")
    
    # Берем текст сообщения и разбиваем по пробелам
    parts = message.text.split()
    
    # Если ввели просто /finishmatch
    if len(parts) < 3:
        return bot.reply_to(message, "❌ Пиши так: /finishmatch 1 2 (где 1 - ID, 2 - кто выиграл)")
    
    match_id = parts[1]
    winner = parts[2].upper()
    
    if winner not in ['1', '2', 'X']:
        return bot.reply_to(message, "❌ Исход: 1, 2 или X.")
        
    db = load_db()
    if match_id not in db["matches"]:
        return bot.reply_to(message, f"❌ Матч {match_id} не найден.")
        
    finalize_match(match_id, winner, message.chat.id, auto=False)
# ================= СТАВКИ =================

@bot.message_handler(commands=['matches'])
def list_matches_for_bets(message):
    db = load_db()
    active = {k: v for k, v in db["matches"].items() if v["status"] == "open"}
    if not active: return bot.reply_to(message, "Нет активных матчей.")
    active_match_menus[message.chat.id] = message.from_user.id
    markup = types.InlineKeyboardMarkup(row_width=1)
    for m_id, m_data in active.items():
        markup.add(types.InlineKeyboardButton(f"{m_data['team1']} vs {m_data['team2']}", callback_data=f"view_{m_id}"))
    bot.send_message(message.chat.id, "🏆 **Выбери матч:**", reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith('view_'))
def view_match(call):
    if active_match_menus.get(call.message.chat.id) != call.from_user.id:
        return bot.answer_callback_query(call.id, "❌ Напиши /matches сам.", show_alert=True)
    
    match_id = call.data.split('_')[1]
    db = load_db()
    match = db["matches"].get(match_id)
    if not match or match["status"] != "open": return bot.answer_callback_query(call.id, "❌ Матч закрыт.")
    
    kx_val = match.get('kx', '—')
    text = f"🏆 **Матч ID: {match_id}**\n\n⚔️ {match['team1']} vs {match['team2']}\n..."
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton(f"{match['team1']} ({match['k1']})", callback_data=f"select_{match_id}_1"))
    markup.add(types.InlineKeyboardButton(f"Ничья ({kx_val})", callback_data=f"select_{match_id}_X"))
    markup.add(types.InlineKeyboardButton(f"{match['team2']} ({match['k2']})", callback_data=f"select_{match_id}_2"))
    markup.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="back_to_matches"))
    
    bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data == "back_to_matches")
def back_to_matches(call):
    db = load_db()
    active = {k: v for k, v in db["matches"].items() if v["status"] == "open"}
    markup = types.InlineKeyboardMarkup(row_width=1)
    for m_id, m_data in active.items():
        markup.add(types.InlineKeyboardButton(f"{m_data['team1']} vs {m_data['team2']}", callback_data=f"view_{m_id}"))
    bot.edit_message_text("🏆 **Выбери матч:**", chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith('select_'))
def select_team(call):
    _, match_id, outcome = call.data.split('_')
    db = load_db()
    match = db["matches"].get(match_id)
    if not match or match["status"] != "open": return bot.answer_callback_query(call.id, "❌ Матч закрыт.")
    
    team_name = match["team1"] if outcome == "1" else match["team2"] if outcome == "2" else "Ничья"
    coeff = match["k1"] if outcome == "1" else match["k2"] if outcome == "2" else match.get('kx', 3.0)
    user_id = str(call.from_user.id)
    
    if user_id not in db["users"]:
        db["users"][user_id] = {"name": call.from_user.first_name, "balance": 1000, "bets": []}
        save_db(db)
    
    msg = bot.send_message(call.message.chat.id, f"💸 Выбрано: **{team_name}** (Кэф: {coeff})\nНапиши сумму:", parse_mode='Markdown')
    bot.register_next_step_handler(msg, lambda m: process_bet_amount(m, match_id, outcome, team_name, coeff))

def process_bet_amount(message, match_id, outcome, team_name, coeff):
    if message.text.startswith('/'): return
    try:
        amount = int(message.text)
        if amount <= 0: return bot.reply_to(message, "❌ Сумма > 0.")
        user_id = str(message.from_user.id)
        db = load_db()
        
        if user_id not in db["users"]:
            db["users"][user_id] = {"name": message.from_user.first_name, "balance": 1000, "bets": []}
            save_db(db)
            
        if db["users"][user_id]["balance"] < amount: return bot.reply_to(message, "❌ Мало средств.")
        match = db["matches"].get(match_id)
        if not match or match["status"] != "open": return bot.reply_to(message, "❌ Матч закрыт.")
        
        db["users"][user_id]["balance"] -= amount
        match["pool"] += amount
        db["users"][user_id]["bets"].append({"match_id": match_id, "outcome": outcome, "amount": amount, "team": team_name})
        save_db(db)
        
        bot.send_message(message.chat.id, f"✅ Ставка **{amount} 🪙** на **{team_name}** принята!\n💰 Выигрыш: {int(amount * coeff)} 🪙", parse_mode='Markdown')
        active_match_menus.pop(message.chat.id, None)
    except ValueError: bot.reply_to(message, "❌ Введи число.")

# ================= МОИ СТАВКИ / ОТМЕНА =================

@bot.message_handler(commands=['mybets'])
def my_bets(message):
    user_id = str(message.from_user.id)
    db = load_db()
    if user_id not in db["users"]: return bot.reply_to(message, "Сначала /start")
    bets = db["users"][user_id]["bets"]
    if not bets: return bot.reply_to(message, "Нет активных ставок.")
    text = "📊 **Твои ставки:**\n\n" + "\n".join([f"{i}. Матч {b['match_id']} | {b['team']} | {b['amount']} 🪙" for i, b in enumerate(bets, 1)])
    bot.send_message(message.chat.id, text, parse_mode='Markdown')

@bot.message_handler(commands=['cancelbet'])
def cancel_bet(message):
    user_id = str(message.from_user.id)
    db = load_db()
    if user_id not in db["users"] or not db["users"][user_id]["bets"]: return bot.reply_to(message, "Нет ставок.")
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for i, bet in enumerate(db["users"][user_id]["bets"]):
        match = db["matches"].get(bet["match_id"])
        if match and match["status"] == "open":
            markup.add(types.InlineKeyboardButton(f"❌ {match['team1']} vs {match['team2']} | {bet['team']} ({bet['amount']})", callback_data=f"cancel_{i}"))
    
    if not markup.keyboard: return bot.reply_to(message, "Нет ставок на открытые матчи.")
    bot.send_message(message.chat.id, "Выбери ставку для отмены:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_'))
def process_cancel_bet(call):
    index = int(call.data.split('_')[1])
    user_id = str(call.from_user.id)
    db = load_db()
    bet = db["users"][user_id]["bets"][index]
    match = db["matches"].get(bet["match_id"])
    
    if match and match["status"] == "open":
        db["users"][user_id]["balance"] += bet["amount"]
        match["pool"] -= bet["amount"]
        del db["users"][user_id]["bets"][index]
        save_db(db)
        bot.answer_callback_query(call.id, f"✅ Возвращено {bet['amount']} 🪙")
        bot.edit_message_text(f"❌ Ставка на **{bet['team']}** отменена.", chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode='Markdown')

# ================= АДМИН =================

@bot.message_handler(commands=['give'])
def give_money(message):
    if message.from_user.id != ADMIN_ID: return bot.reply_to(message, "⛔ Нет прав.")
    try:
        args = message.text.split()
        db = load_db()
        db["users"][args[1]]["balance"] += int(args[2])
        save_db(db)
        bot.reply_to(message, f"✅ Начислено **{args[2]} 🪙**.")
    except: bot.reply_to(message, "❌ Формат: `/give ID Сумма`")

@bot.message_handler(commands=['profile'])
def admin_profile(message):
    if message.from_user.id != ADMIN_ID: return bot.reply_to(message, "⛔ Нет прав.")
    try:
        target_id = message.text.split()[1]
        db = load_db()
        user = db["users"].get(target_id)
        if not user: return bot.reply_to(message, "❌ Игрок не найден.")
        
        bets_text = "\n".join([f"• Матч {b['match_id']} | {b['team']} | {b['amount']} 🪙" for b in user["bets"]]) or "Нет активных ставок"
        text = f"👤 **Профиль**\nИмя: {user['name']}\nID: `{target_id}`\nБаланс: **{user['balance']} 🪙**\n\n🎯 Ставки:\n{bets_text}"
        bot.reply_to(message, text, parse_mode='Markdown')
    except: bot.reply_to(message, "❌ Формат: `/profile ID`")

# ================= РАСЧЕТ СТАВОК =================

def finalize_match(match_id, winner_outcome, chat_id, auto=False):
    db = load_db()
    if match_id not in db["matches"]: return
    match = db["matches"][match_id]
    if match["status"] != "open": return
    
    match["status"] = "finished"
    win_coeff = match.get("kx", 3.0) if winner_outcome == "X" else match["k1"] if winner_outcome == '1' else match["k2"]
    win_team = "Ничья" if winner_outcome == "X" else match["team1"] if winner_outcome == '1' else match["team2"]
    
    payout_total = 0
    winners_count = 0
    
    for user_id, user_data in db["users"].items():
        user_bets = [b for b in user_data["bets"] if b["match_id"] == match_id]
        if user_bets:
            user_win_amount = 0
            for bet in user_bets:
                if bet["outcome"] == winner_outcome:
                    win_amount = int(bet["amount"] * win_coeff)
                    user_data["balance"] += win_amount
                    user_win_amount += win_amount
                    payout_total += win_amount
                    winners_count += 1
            try:
                if user_win_amount > 0:
                    bot.send_message(int(user_id), f"🎉 **Ставка сыграла!**\nМатч: {match['team1']} vs {match['team2']}\nВыигрыш: **{user_win_amount} 🪙**", parse_mode='Markdown')
                else:
                    bot.send_message(int(user_id), f"😢 **Ставка проиграла.**\nМатч: {match['team1']} vs {match['team2']}", parse_mode='Markdown')
            except: pass
            user_data["bets"] = [b for b in user_data["bets"] if b["match_id"] != match_id]
    
    save_db(db)
    prefix = "🤖 **АВТО-ЗАВЕРШЕНИЕ!**\n" if auto else "🏁 **МАТЧ ЗАВЕРШЕН!**\n"
    text = f"{prefix}\n⚔️ {match['team1']} vs {match['team2']}\n🏆 Исход: **{win_team}**\n\n💰 Выплачено: {payout_total} 🪙\n🎉 Победителей: {winners_count}"
    bot.send_message(chat_id, text, parse_mode='Markdown')

# ================= ЗАПУСК =================

def run_bot():
    download_db_from_channel()
    print("Букмекерский бот запущен...")
    bot.polling(non_stop=True)

if __name__ == '__main__':
    t = threading.Thread(target=run_bot)
    t.start()
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)
