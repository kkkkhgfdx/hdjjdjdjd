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

# Память для отслеживания, кто вызвал /matches
active_match_menus = {}

app = Flask(__name__)

@app.route('/')
def home():
    return "Букмекерский бот работает!"

# ================= АВТОСОХРАНЕНИЕ В КАНАЛ =================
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
        print(f"❌ Ошибка скачивания базы: {e}")

def upload_db_to_channel():
    try:
        with open(DB_FILE, 'rb') as f:
            msg = bot.send_document(CHANNEL_ID, f, caption="🗄 Актуальная база")
        bot.pin_chat_message(CHANNEL_ID, msg.message_id)
    except Exception as e:
        print(f"❌ Ошибка загрузки базы: {e}")

# ================= БАЗА ДАННЫХ =================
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

# ================= ПЕРЕВОД ДЕНЕГ =================

@bot.message_handler(commands=['transfer'])
def transfer_money(message):
    try:
        args = message.text.split()
        if len(args) < 3:
            return bot.reply_to(message, "❌ Формат: `/transfer ID_получателя Сумма`", parse_mode='Markdown')
        
        target_id = args[1]
        amount = int(args[2])
        
        user_id = str(message.from_user.id)
        db = load_db()
        
        if user_id not in db["users"]: return bot.reply_to(message, "Сначала /start")
        if target_id not in db["users"]: return bot.reply_to(message, "❌ Получатель не найден.")
        
        if db["users"][user_id]["balance"] < amount:
            return bot.reply_to(message, "❌ Недостаточно средств.")
        
        db["users"][user_id]["balance"] -= amount
        db["users"][target_id]["balance"] += amount
        save_db(db)
        
        bot.reply_to(message, f"✅ Ты перевел **{amount} 🪙** игроку.", parse_mode='Markdown')
        
    except ValueError:
        bot.reply_to(message, "❌ Введи ID и сумму через пробел.")

# ================= МАТЧИ (АДМИН) =================

@bot.message_handler(commands=['finishmatch'])
def finish_match_manual(message):
    if message.from_user.id != ADMIN_ID: 
        return bot.reply_to(message, "⛔ Нет прав.")
    
    try:
        args = message.text.split()
        if len(args) < 3:
            return bot.reply_to(message, "❌ Формат: `/finishmatch ID_матча Исход`\nГде исход: 1 (победа 1), 2 (победа 2) или X (ничья)", parse_mode='Markdown')
        
        match_id = args[1]
        winner_outcome = args[2].upper() # Приводим к верхнему регистру (чтобы x и X работали)
        
        if winner_outcome not in ['1', '2', 'X']:
            return bot.reply_to(message, "❌ Исход должен быть 1, 2 или X.")
        
        db = load_db()
        if match_id not in db["matches"]:
            return bot.reply_to(message, "❌ Матч с таким ID не найден.")
            
        # Отменяем таймер, если он был
        # (в текущем коде таймеры в потоке, но если он еще ждет - мы просто перезапишем статус)
        
        finalize_match(match_id, winner_outcome, message.chat.id, auto=False)
        
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {e}")

@bot.message_handler(commands=['today'])
def today_matches(message):
    if message.from_user.id != ADMIN_ID:
        return bot.reply_to(message, "⛔ Только админ может создавать матчи.")
    
    bot.reply_to(message, "⏳ Загружаю матчи на сегодня...")
    
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        response = client.fixtures.list(date=today, sport="football")
        fixtures = response.get("data", [])
        
        if not fixtures:
            return bot.send_message(message.chat.id, "На сегодня матчей не найдено.")
        
        markup = types.InlineKeyboardMarkup(row_width=1)
        for fixture in fixtures[:10]:
            home = fixture["home"]["name"]
            away = fixture["away"]["name"]
            fixture_id = fixture["id"]
            btn = types.InlineKeyboardButton(f"{home} vs {away}", callback_data=f"create_{fixture_id}")
            markup.add(btn)
            
        bot.send_message(message.chat.id, "Выбери матч для создания ставок:", reply_markup=markup)
        
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

@bot.callback_query_handler(func=lambda call: call.data.startswith('create_'))
def create_match_from_api(call):
    if call.from_user.id != ADMIN_ID:
        return bot.answer_callback_query(call.id, "⛔ Нет прав.")
    
    fixture_id = call.data.split('_')[1]
    
    try:
        fixture = client.fixtures.get(fixture_id)
        data = fixture["data"]
        home = data["home"]["name"]
        away = data["away"]["name"]
        
        msg = bot.send_message(call.message.chat.id, 
            f"Матч: **{home} vs {away}**\n\nВведи 3 кэфа через пробел: Победа1 Ничья Победа2\nПример: `1.5 3.0 3.2`", 
            parse_mode='Markdown')
        
        bot.register_next_step_handler(msg, lambda m: process_coeffs(m, fixture_id, home, away))
        bot.answer_callback_query(call.id)
    except Exception as e:
        bot.answer_callback_query(call.id, f"Ошибка: {e}")

def process_coeffs(message, fixture_id, home, away):
    try:
        args = message.text.split()
        if len(args) < 3:
            return bot.reply_to(message, "❌ Нужно ТРИ кэфа. Пример: `1.5 3.0 3.2`", parse_mode='Markdown')
        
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
        
        bot.send_message(message.chat.id, 
            f"✅ Матч создан!\nID: `{m_id}`\n{home} vs {away}\nКэфы: {k1} (П1) / {kx} (X) / {k2} (П2)\n\n"
            f"Игроки могут ставить через /matches.", 
            parse_mode='Markdown')
        
        threading.Thread(target=monitor_match, args=(m_id, fixture_id, message.chat.id), daemon=True).start()
        
    except ValueError:
        bot.reply_to(message, "❌ Введи три числа через пробел (например 1.5 3.0 3.2).")

def monitor_match(match_id, api_fixture_id, chat_id):
    while True:
        try:
            db = load_db()
            if match_id not in db["matches"] or db["matches"][match_id]["status"] != "open":
                break
            
            fixture = client.fixtures.get(api_fixture_id)
            data = fixture["data"]
            status = data["status"]["type"]
            
            if status in ["finished", "ended"]:
                home_score = data["homeScore"]["current"]
                away_score = data["awayScore"]["current"]
                
                if home_score > away_score: winner = "1"
                elif away_score > home_score: winner = "2"
                else: winner = "X"
                
                finalize_match(match_id, winner, chat_id, auto=True)
                break 
                
        except Exception as e:
            print(f"Ошибка: {e}")
        
        time.sleep(1800)

# ================= СТАВКИ (ИНЛАЙН) =================

@bot.message_handler(commands=['matches'])
def list_matches_for_bets(message):
    db = load_db()
    active_matches = {k: v for k, v in db["matches"].items() if v["status"] == "open"}
    
    if not active_matches:
        return bot.reply_to(message, "Сейчас нет активных матчей.")
    
    active_match_menus[message.chat.id] = message.from_user.id
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for m_id, m_data in active_matches.items():
        btn = types.InlineKeyboardButton(f"{m_data['team1']} vs {m_data['team2']}", callback_data=f"view_{m_id}")
        markup.add(btn)
        
    bot.send_message(message.chat.id, "🏆 **Выбери матч для ставки:**", reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith('view_'))
def view_match(call):
    owner_id = active_match_menus.get(call.message.chat.id)
    if owner_id and call.from_user.id != owner_id:
        return bot.answer_callback_query(call.id, "❌ Это меню не для тебя. Напиши /matches.", show_alert=True)
    
    match_id = call.data.split('_')[1]
    db = load_db()
    
    if match_id not in db["matches"]:
        return bot.answer_callback_query(call.id, "❌ Матч неактуален.")
    
    match = db["matches"][match_id]
    if match["status"] != "open":
        return bot.answer_callback_query(call.id, "❌ Прием закрыт.")
    
    # ЗАЩИТА ОТ БАГА 'kx' (для старых матчей)
    kx_val = match.get('kx', '—')
    
    text = (
        f"🏆 **Информация о матче**\n\n"
        f"⚔️ {match['team1']} vs {match['team2']}\n"
        f"📈 Коэфф: {match['team1']} — **{match['k1']}** | Ничья — **{kx_val}** | {match['team2']} — **{match['k2']}**\n"
        f"💰 Банк: {match['pool']} 🪙\n\n"
        f"Выбери исход:"
    )
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn1 = types.InlineKeyboardButton(f"{match['team1']} ({match['k1']})", callback_data=f"select_{match_id}_1")
    btnx = types.InlineKeyboardButton(f"Ничья ({kx_val})", callback_data=f"select_{match_id}_X")
    btn2 = types.InlineKeyboardButton(f"{match['team2']} ({match['k2']})", callback_data=f"select_{match_id}_2")
    btn_back = types.InlineKeyboardButton("⬅️ Назад к матчам", callback_data="back_to_matches")
    markup.add(btn1, btnx, btn2, btn_back)
    
    bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "back_to_matches")
def back_to_matches(call):
    owner_id = active_match_menus.get(call.message.chat.id)
    if owner_id and call.from_user.id != owner_id:
        return bot.answer_callback_query(call.id, "❌ Это меню не для тебя.", show_alert=True)
    
    db = load_db()
    active_matches = {k: v for k, v in db["matches"].items() if v["status"] == "open"}
    
    if not active_matches:
        return bot.answer_callback_query(call.id, "Нет активных матчей.")
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for m_id, m_data in active_matches.items():
        btn = types.InlineKeyboardButton(f"{m_data['team1']} vs {m_data['team2']}", callback_data=f"view_{m_id}")
        markup.add(btn)
        
    bot.edit_message_text("🏆 **Выбери матч для ставки:**", chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=markup, parse_mode='Markdown')
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith('select_'))
def select_team(call):
    owner_id = active_match_menus.get(call.message.chat.id)
    if owner_id and call.from_user.id != owner_id:
        return bot.answer_callback_query(call.id, "❌ Это меню не для тебя.", show_alert=True)
    
    _, match_id, outcome = call.data.split('_')
    db = load_db()
    
    if match_id not in db["matches"]:
        return bot.answer_callback_query(call.id, "❌ Матч неактуален.")
    
    match = db["matches"][match_id]
    if match["status"] != "open":
        return bot.answer_callback_query(call.id, "❌ Прием закрыт.")
    
    if outcome == "1":
        team_name = match["team1"]
        coeff = match["k1"]
    elif outcome == "2":
        team_name = match["team2"]
        coeff = match["k2"]
    else:
        team_name = "Ничья"
        # Защита от бага 'kx' для старых матчей
        coeff = match.get('kx', 3.0) 
        
    user_id = str(call.from_user.id)
    
    if user_id not in db["users"]:
        db["users"][user_id] = {"name": call.from_user.first_name, "balance": 1000, "bets": []}
        save_db(db)
    
    msg = bot.send_message(
        call.message.chat.id, 
        f"💸 Ты выбрал: **{team_name}** (Кэф: {coeff})\n\n"
        f"Напиши сумму ставки (у тебя {db['users'][user_id]['balance']} 🪙).\n"
        f"*Твой возможный выигрыш: сумма × {coeff}*",
        parse_mode='Markdown'
    )
    
    bot.register_next_step_handler(msg, lambda m: process_bet_amount(m, match_id, outcome, team_name, coeff))
    bot.answer_callback_query(call.id)

def process_bet_amount(message, match_id, outcome, team_name, coeff):
    if message.text and message.text.startswith('/'):
        return bot.reply_to(message, "❌ Ставка отменена.")
    
    try:
        amount = int(message.text)
        if amount <= 0:
            return bot.reply_to(message, "❌ Сумма должна быть больше нуля.")
        
        user_id = str(message.from_user.id)
        db = load_db()
        
        # ЗАЩИТА ОТ БАГА: если юзера нет, создаем
        if user_id not in db["users"]:
            db["users"][user_id] = {"name": message.from_user.first_name, "balance": 1000, "bets": []}
            save_db(db)
        
        if db["users"][user_id]["balance"] < amount:
            return bot.reply_to(message, "❌ Недостаточно средств.")
        
        match = db["matches"].get(match_id)
        if not match or match["status"] != "open":
            return bot.reply_to(message, "❌ Матч недоступен.")
        
        db["users"][user_id]["balance"] -= amount
        match["pool"] += amount
        
        win_amount = int(amount * coeff)
        
        db["users"][user_id]["bets"].append({
            "match_id": match_id,
            "outcome": outcome,
            "amount": amount,
            "team": team_name
        })
        save_db(db)
        
        bot.send_message(message.chat.id, f"✅ Ставка **{amount} 🪙** на **{team_name}** принята!\n💰 Возможный выигрыш: **{win_amount} 🪙**", parse_mode='Markdown')
        
        active_match_menus.pop(message.chat.id, None)
        
    except ValueError:
        bot.reply_to(message, "❌ Введи целое число (например, 500).")

@bot.message_handler(commands=['mybets'])
def my_bets(message):
    user_id = str(message.from_user.id)
    db = load_db()
    if user_id not in db["users"]: return bot.reply_to(message, "Сначала /start")
    bets = db["users"][user_id]["bets"]
    if not bets: return bot.reply_to(message, "У тебя нет активных ставок.")
    
    text = "📊 **Твои ставки:**\n\n"
    for i, bet in enumerate(bets, 1):
        text += f"{i}. Матч {bet['match_id']} | {bet['team']} | {bet['amount']} 🪙\n"
    bot.send_message(message.chat.id, text, parse_mode='Markdown')

# ================= ОТМЕНА СТАВКИ =================

@bot.message_handler(commands=['cancelbet'])
def cancel_bet(message):
    user_id = str(message.from_user.id)
    db = load_db()
    
    if user_id not in db["users"]:
        return bot.reply_to(message, "Сначала /start")
    
    user_bets = db["users"][user_id]["bets"]
    if not user_bets:
        return bot.reply_to(message, "У тебя нет активных ставок для отмены.")
    
    markup = types.InlineKeyboardMarkup(row_width=1)
    for i, bet in enumerate(user_bets):
        match = db["matches"].get(bet["match_id"])
        if match and match["status"] == "open":
            btn = types.InlineKeyboardButton(
                f"❌ {match['team1']} vs {match['team2']} | {bet['team']} ({bet['amount']} 🪙)", 
                callback_data=f"cancel_{i}"
            )
            markup.add(btn)
    
    if not markup.keyboard:
        return bot.reply_to(message, "У тебя нет ставок на открытые матчи.")
    
    bot.send_message(message.chat.id, "❌ **Выбери ставку для отмены:**", reply_markup=markup, parse_mode='Markdown')

@bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_'))
def process_cancel_bet(call):
    index = int(call.data.split('_')[1])
    user_id = str(call.from_user.id)
    db = load_db()
    
    if user_id not in db["users"]:
        return bot.answer_callback_query(call.id, "Сначала /start")
    
    user_bets = db["users"][user_id]["bets"]
    if index >= len(user_bets):
        return bot.answer_callback_query(call.id, "❌ Ставка не найдена.")
    
    bet = user_bets[index]
    match = db["matches"].get(bet["match_id"])
    
    if not match or match["status"] != "open":
        return bot.answer_callback_query(call.id, "❌ Матч уже завершен.")
    
    db["users"][user_id]["balance"] += bet["amount"]
    match["pool"] -= bet["amount"]
    
    del db["users"][user_id]["bets"][index]
    save_db(db)
    
    bot.answer_callback_query(call.id, f"✅ Ставка отменена! Возвращено {bet['amount']} 🪙")
    bot.edit_message_text(f"❌ Ставка на **{bet['team']}** ({bet['amount']} 🪙) отменена.", chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode='Markdown')

# ================= АДМИНСКИЕ КОМАНДЫ =================

@bot.message_handler(commands=['give'])
def give_money(message):
    if message.from_user.id != ADMIN_ID: return bot.reply_to(message, "⛔ Нет прав.")
    try:
        args = message.text.split()
        target_id, amount = args[1], int(args[2])
        db = load_db()
        if target_id not in db["users"]: return bot.reply_to(message, "❌ Игрок не найден.")
        db["users"][target_id]["balance"] += amount
        save_db(db)
        bot.reply_to(message, f"✅ Начислено **{amount} 🪙**.")
    except: bot.reply_to(message, "❌ Формат: `/give 123456789 5000`")

# НОВАЯ КОМАНДА: Просмотр профиля игрока (Только для админа)
@bot.message_handler(commands=['profile'])
def admin_profile(message):
    if message.from_user.id != ADMIN_ID: 
        return bot.reply_to(message, "⛔ Нет прав.")
    
    try:
        args = message.text.split()
        if len(args) < 2:
            return bot.reply_to(message, "❌ Формат: `/profile ID_игрока`", parse_mode='Markdown')
        
        target_id = args[1]
        db = load_db()
        
        if target_id not in db["users"]:
            return bot.reply_to(message, "❌ Игрок не найден.")
            
        user = db["users"][target_id]
        bets_text = ""
        for bet in user["bets"]:
            bets_text += f"• Матч {bet['match_id']} | {bet['team']} | {bet['amount']} 🪙\n"
        if not bets_text:
            bets_text = "Нет активных ставок"
            
        text = (
            f"👤 **Профиль игрока**\n\n"
            f"Имя: {user['name']}\n"
            f"ID: `{target_id}`\n"
            f"Баланс: **{user['balance']} 🪙**\n\n"
            f"🎯 **Активные ставки:**\n{bets_text}"
        )
        bot.reply_to(message, text, parse_mode='Markdown')
        
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {e}")

@bot.message_handler(commands=['deletematch'])
def delete_match(message):
    if message.from_user.id != ADMIN_ID: return bot.reply_to(message, "⛔ Нет прав.")
    try:
        args = message.text.split()
        if len(args) < 2: return bot.reply_to(message, "❌ Пример: `/deletematch 1`", parse_mode='Markdown')
        
        match_id = args[1]
        db = load_db()
        if match_id not in db["matches"]: return bot.reply_to(message, "❌ Матч не найден.")
            
        match = db["matches"][match_id]
        refunded_users = 0
        refunded_amount = 0
        
        for user_id, user_data in db["users"].items():
            bets_to_remove = [b for b in user_data["bets"] if b["match_id"] == match_id]
            if bets_to_remove:
                for bet in bets_to_remove:
                    user_data["balance"] += bet["amount"]
                    refunded_amount += bet["amount"]
                user_data["bets"] = [b for b in user_data["bets"] if b["match_id"] != match_id]
                refunded_users += 1
                try:
                    bot.send_message(int(user_id), f"⚠️ **Матч {match['team1']} vs {match['team2']} отменен.**\nСтавка возвращена.", parse_mode='Markdown')
                except: pass

        del db["matches"][match_id]
        save_db(db)
        bot.reply_to(message, f"🗑 **Матч удален!**\n⚔️ {match['team1']} vs {match['team2']}\n\n💸 Возвращено: {refunded_amount} 🪙", parse_mode='Markdown')
    except Exception as e:
        bot.reply_to(message, f"❌ Ошибка: {e}")

# ================= РАСЧЕТ СТАВОК =================

def finalize_match(match_id, winner_outcome, chat_id, auto=False):
    db = load_db()
    if match_id not in db["matches"]: return
    match = db["matches"][match_id]
    if match["status"] != "open": return
    
    match["status"] = "finished"
    
    # Если НИЧЬЯ (X), обрабатываем ставки на ничью, остальные проигрывают
    if winner_outcome == "X":
        win_coeff = match.get("kx", 3.0)
        win_team = "Ничья"
    else:
        win_coeff = match["k1"] if winner_outcome == '1' else match["k2"]
        win_team = match["team1"] if winner_outcome == '1' else match["team2"]
    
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
                    notify_text = f"🎉 **Твоя ставка сыграла!**\nМатч: {match['team1']} vs {match['team2']}\nИсход: {win_team}\nВыигрыш: **{user_win_amount} 🪙**"
                else:
                    notify_text = f"😢 **Твоя ставка проиграла.**\nМатч: {match['team1']} vs {match['team2']}\nИсход: {win_team}"
                bot.send_message(int(user_id), notify_text, parse_mode='Markdown')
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
