# -*- coding: utf-8 -*-
"""
NEON BEAR 🐻‍❄️ — сервер и бот в одном файле.

Запуск:  python bot.py
Нужно:   переменные окружения BOT_TOKEN и WEBAPP_URL (https-адрес мини-аппа).
         PORT берётся из окружения (по умолчанию 8080).
Зависимости: aiohttp (requirements.txt: aiohttp>=3.9)
"""

import asyncio
import hashlib
import hmac
import json
import math
import os
import random
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone

from aiohttp import web, ClientSession

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "")
DEV_FALLBACK = os.environ.get("DEV_FALLBACK", "0") == "1"  # только для локальных тестов без Telegram
PORT = int(os.environ.get("PORT", "8080"))
TG_API = "https://api.telegram.org/bot" + BOT_TOKEN

BASE = os.path.dirname(os.path.abspath(__file__))
db = sqlite3.connect(os.path.join(BASE, "neon.db"), check_same_thread=False)
db.row_factory = sqlite3.Row
db.execute("PRAGMA journal_mode=WAL")
db.executescript("""
CREATE TABLE IF NOT EXISTS users(
  uid        INTEGER PRIMARY KEY,
  name       TEXT    DEFAULT '',
  bal        INTEGER DEFAULT 0,
  streak     INTEGER DEFAULT 0,
  last_daily TEXT    DEFAULT '',
  best       INTEGER DEFAULT 0,
  wins       INTEGER DEFAULT 0,
  rounds     INTEGER DEFAULT 0,
  faucet_at  REAL    DEFAULT 0
);
CREATE TABLE IF NOT EXISTS quests(
  uid     INTEGER,
  qid     INTEGER,
  day     TEXT,
  prog    INTEGER DEFAULT 0,
  claimed INTEGER DEFAULT 0,
  PRIMARY KEY(uid, qid)
);
""")

# ---------- ЗАДАНИЯ: шаблоны ----------
QUEST_TPL = [
    {"id": 1, "name": "🚀 Сделай 3 кэша в Краше",          "type": "crash_cash", "goal": 3,   "reward": 30},
    {"id": 2, "name": "🗼 Забери выигрыш в Башне 2 раза",  "type": "tower_win",  "goal": 2,   "reward": 35},
    {"id": 3, "name": "💎 Забери выигрыш в Минах 2 раза",  "type": "mines_win",  "goal": 2,   "reward": 35},
    {"id": 4, "name": "⭐ Собери 150 ⭐ выигрышами",        "type": "win_stars",  "goal": 150, "reward": 40},
    {"id": 5, "name": "🎮 Сыграй 6 раундов",               "type": "round",      "goal": 6,   "reward": 25},
    {"id": 6, "name": "💥 Забери множитель 3.00x+",        "type": "big_mult",   "goal": 1,   "reward": 45},
]
QUESTS_PER_DAY = 4

def tpl(qid):
    for q in QUEST_TPL:
        if q["id"] == qid:
            return q
    return None

def day_key(offset=0):
    d = datetime.now(timezone.utc) + timedelta(days=offset)
    return d.strftime("%Y-%m-%d")

# ---------- ПОЛЬЗОВАТЕЛИ ----------
def get_user(uid, name=""):
    db.execute("INSERT OR IGNORE INTO users(uid,name) VALUES(?,?)", (uid, name or "Игрок"))
    if name:
        db.execute("UPDATE users SET name=? WHERE uid=? AND name<>?", (name, uid, name))
    db.commit()
    return db.execute("SELECT * FROM users WHERE uid=?", (uid,)).fetchone()

def credit(uid, win):
    """Начисляет выигрыш и обновляет статистику. Возвращает новый баланс."""
    if win > 0:
        db.execute("UPDATE users SET bal=bal+? WHERE uid=?", (win, uid))
    db.execute("UPDATE users SET wins=wins+1 WHERE uid=?", (uid,))
    db.execute("UPDATE users SET best=MAX(best,?) WHERE uid=?", (win, uid))
    db.commit()
    return db.execute("SELECT bal FROM users WHERE uid=?", (uid,)).fetchone()[0]

# ---------- АВТОРИЗАЦИЯ ----------
def check_init(init, uid):
    """Проверка подписи Telegram initData (HMAC-SHA256, алгоритм из офиц. доков)."""
    if not init:
        return False
    try:
        sig, payload = init.split("=", 1)
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        good = hmac.new(secret, payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good, sig):
            return False
        data = json.loads(payload)
        u = data.get("user") or {}
        if int(u.get("id", 0)) != uid:
            return False
        return time.time() - int(data["auth_date"]) < 86400
    except Exception:
        return False

def resolve(data):
    """Возвращает (uid, name) или (None, None), если подпись не прошла."""
    init = data.get("init", "")
    uid = int(data.get("uid") or 0)
    if check_init(init, uid):
        try:
            u = json.loads(init.split("=", 1)[1]).get("user") or {}
        except Exception:
            u = {}
        return uid, (u.get("first_name") or u.get("username") or "Игрок")
    if DEV_FALLBACK:
        return uid or 1, "Игрок"
    return None, None
# ---------- РАУНДЫ В ПАМЯТИ ----------
ROUNDS = {}   # rid -> состояние раунда
LOCKS = {}    # uid -> asyncio.Lock (никаких гонок по балансу)

def lock_for(uid):
    if uid not in LOCKS:
        LOCKS[uid] = asyncio.Lock()
    return LOCKS[uid]

def new_rid():
    return secrets.token_hex(8)

def cleanup_rounds(uid):
    for rid in [r for r, x in ROUNDS.items() if x["uid"] == uid and x.get("done")]:
        ROUNDS.pop(rid, None)

def jerr(msg):
    return web.json_response({"ok": False, "err": msg})

def need_round(d, uid, game):
    r = ROUNDS.get(d.get("rid", ""))
    if not r or r["uid"] != uid or r["game"] != game:
        return None
    return r

# ---------- КРАШ: матан ----------
def crash_point():
    """Точка взрыва 1.00–x100. 3% мгновенных взрывов, домусор 1%."""
    u = random.random()
    if u < 0.03:
        return 1.00
    return max(1.01, math.floor(100 * 0.99 / (1 - u)) / 100)

def crash_mult_at(sec):
    return math.exp(0.08 * sec)

def crash_time(point):
    """Секунды до взрыва."""
    return math.log(point) / 0.08

# ---------- БАШНЯ ----------
TOWER_FLOORS = 10
TOWER_MULT = 1.45
TOWER_TILES = 4

def tower_mult(level):
    return round(TOWER_MULT ** level, 2)

# ---------- МИНЫ ----------
MINES_TOTAL = 25

def mines_mult(k, n):
    """Множитель после n вскрытых кристаллов при k минах (домусор 2%)."""
    if n <= 0:
        return 1.0
    return 0.98 * math.comb(MINES_TOTAL, n) / math.comb(MINES_TOTAL - k, n)

# ---------- ЗАДАНИЯ: движок ----------
def ensure_quests(uid):
    """Раз в сутки выдаёт 4 случайных задания из 6."""
    today = day_key()
    have = db.execute("SELECT qid FROM quests WHERE uid=? AND day=?", (uid, today)).fetchall()
    if len(have) >= QUESTS_PER_DAY:
        return
    for q in random.sample(QUEST_TPL, QUESTS_PER_DAY):
        if not any(r["qid"] == q["id"] for r in have):
            db.execute("INSERT OR IGNORE INTO quests(uid,qid,day) VALUES(?,?,?)", (uid, q["id"], today))
    db.commit()

def active_quests(uid):
    today = day_key()
    rows = db.execute("SELECT qid,prog,claimed FROM quests WHERE uid=? AND day=? ORDER BY qid",
                      (uid, today)).fetchall()
    out = []
    for r in rows:
        t = tpl(r["qid"])
        if not t:
            continue
        out.append({"id": r["qid"], "name": t["name"], "goal": t["goal"], "reward": t["reward"],
                    "prog": min(r["prog"], t["goal"]),
                    "done": r["prog"] >= t["goal"], "claimed": bool(r["claimed"])})
    return out

def quest_progress(uid, qtype, val=1):
    """Копит прогресс заданий. Вызывается только с сервера — накрутить нельзя."""
    today = day_key()
    for r in db.execute("SELECT qid,prog FROM quests WHERE uid=? AND day=?", (uid, today)).fetchall():
        t = tpl(r["qid"])
        if not t or t["type"] != qtype or r["prog"] >= t["goal"]:
            continue
        prog = r["prog"] + (val if qtype == "win_stars" else 1)
        db.execute("UPDATE quests SET prog=? WHERE uid=? AND qid=? AND day=?",
                   (prog, uid, r["qid"], today))
    db.commit()
# ---------- КРАШ ----------
async def h_crash_start(d, uid, name):
    bet = int(d.get("bet") or 0)
    if bet < 1:
        return jerr("Минимальная ставка 1 ⭐")
    async with lock_for(uid):
        u = get_user(uid, name)
        if u["bal"] < bet:
            return jerr("Недостаточно звёзд")
        cleanup_rounds(uid)
        db.execute("UPDATE users SET bal=bal-?, rounds=rounds+1 WHERE uid=?", (bet, uid))
        db.commit()
        rid = new_rid()
        ROUNDS[rid] = {"game": "crash", "uid": uid, "bet": bet, "t0": time.time(),
                       "point": crash_point(), "done": False}
        quest_progress(uid, "round")
        bal = db.execute("SELECT bal FROM users WHERE uid=?", (uid,)).fetchone()[0]
        return web.json_response({"ok": True, "rid": rid, "bal": bal})

async def h_crash_state(d, uid, name):
    r = need_round(d, uid, "crash")
    if not r:
        return jerr("Раунд не найден")
    if r["done"]:
        return web.json_response({"ok": True, "rid": d["rid"], "crashed": True, "point": r["point"]})
    if time.time() - r["t0"] >= crash_time(r["point"]):
        r["done"] = True
        return web.json_response({"ok": True, "rid": d["rid"], "crashed": True, "point": r["point"]})
    return web.json_response({"ok": True, "rid": d["rid"], "crashed": False, "point": r["point"]})

async def h_crash_cash(d, uid, name):
    r = need_round(d, uid, "crash")
    if not r:
        return jerr("Раунд не найден")
    async with lock_for(uid):
        point = r["point"]
        if r["done"]:
            return web.json_response({"ok": False, "boom": True, "point": point})
        elapsed = time.time() - r["t0"]
        if elapsed >= crash_time(point):
            r["done"] = True
            return web.json_response({"ok": False, "boom": True, "point": point})
        mult = min(crash_mult_at(elapsed), point)
        win = round(r["bet"] * mult)
        r["done"] = True
        bal = credit(uid, win)
        quest_progress(uid, "crash_cash")
        quest_progress(uid, "win_stars", win)
        if mult >= 3.0:
            quest_progress(uid, "big_mult")
        return web.json_response({"ok": True, "mult": mult, "win": win, "bal": bal})

# ---------- ПРОФИЛЬ ----------
async def h_me(d, uid, name):
    u = get_user(uid, name)
    ensure_quests(uid)
    return web.json_response({"ok": True, "bal": u["bal"],
                              "streakReady": u["last_daily"] != day_key()})
# ---------- БАШНЯ ----------
async def h_tower_start(d, uid, name):
    bet = int(d.get("bet") or 0)
    if bet < 1:
        return jerr("Минимальная ставка 1 ⭐")
    async with lock_for(uid):
        u = get_user(uid, name)
        if u["bal"] < bet:
            return jerr("Недостаточно звёзд")
        cleanup_rounds(uid)
        db.execute("UPDATE users SET bal=bal-?, rounds=rounds+1 WHERE uid=?", (bet, uid))
        db.commit()
        rid = new_rid()
        ROUNDS[rid] = {"game": "tower", "uid": uid, "bet": bet, "level": 0,
                       "traps": [random.randrange(TOWER_TILES) for _ in range(TOWER_FLOORS)]}
        quest_progress(uid, "round")
        bal = db.execute("SELECT bal FROM users WHERE uid=?", (uid,)).fetchone()[0]
        return web.json_response({"ok": True, "rid": rid, "bal": bal})

async def h_tower_pick(d, uid, name):
    r = need_round(d, uid, "tower")
    if not r:
        return jerr("Раунд не найден")
    async with lock_for(uid):
        if r.get("done"):
            return jerr("Раунд уже завершён")
        idx = int(d.get("idx", -1))
        if not 0 <= idx < TOWER_TILES:
            return jerr("Нет такой плитки")
        if r["level"] >= TOWER_FLOORS:
            return jerr("Башня уже пройдена")
        if idx == r["traps"][r["level"]]:
            r["done"] = True
            return web.json_response({"ok": True, "dead": True, "level": r["level"]})
        r["level"] += 1
        mult = tower_mult(r["level"])
        if r["level"] >= TOWER_FLOORS:
            win = round(r["bet"] * mult)
            r["done"] = True
            bal = credit(uid, win)
            quest_progress(uid, "tower_win")
            quest_progress(uid, "win_stars", win)
            quest_progress(uid, "big_mult")
            return web.json_response({"ok": True, "level": r["level"], "mult": mult,
                                      "cashed": True, "win": win, "bal": bal})
        return web.json_response({"ok": True, "level": r["level"], "mult": mult})

async def h_tower_cash(d, uid, name):
    r = need_round(d, uid, "tower")
    if not r:
        return jerr("Раунд не найден")
    async with lock_for(uid):
        if r.get("done"):
            return jerr("Раунд уже завершён")
        if r["level"] == 0:
            # Ничего не прыгнул — ставка возвращается, раунд закрывается
            r["done"] = True
            bal = credit(uid, r["bet"])
            return web.json_response({"ok": True, "refund": True, "win": r["bet"],
                                      "mult": 1.0, "bal": bal})
        mult = tower_mult(r["level"])
        win = round(r["bet"] * mult)
        r["done"] = True
        bal = credit(uid, win)
        quest_progress(uid, "tower_win")
        quest_progress(uid, "win_stars", win)
        if mult >= 3.0:
            quest_progress(uid, "big_mult")
        return web.json_response({"ok": True, "mult": mult, "win": win, "bal": bal})

# ---------- МИНЫ ----------
async def h_mines_start(d, uid, name):
    bet = int(d.get("bet") or 0)
    mines = int(d.get("mines") or 3)
    if bet < 1:
        return jerr("Минимальная ставка 1 ⭐")
    if mines not in (1, 3, 5):
        return jerr("Можно выбрать только 1, 3 или 5 мин")
    async with lock_for(uid):
        u = get_user(uid, name)
        if u["bal"] < bet:
            return jerr("Недостаточно звёзд")
        cleanup_rounds(uid)
        db.execute("UPDATE users SET bal=bal-?, rounds=rounds+1 WHERE uid=?", (bet, uid))
        db.commit()
        rid = new_rid()
        ROUNDS[rid] = {"game": "mines", "uid": uid, "bet": bet, "k": mines, "n": 0,
                       "bombs": set(random.sample(range(MINES_TOTAL), mines))}
        quest_progress(uid, "round")
        bal = db.execute("SELECT bal FROM users WHERE uid=?", (uid,)).fetchone()[0]
        return web.json_response({"ok": True, "rid": rid, "bal": bal})

async def h_mines_pick(d, uid, name):
    r = need_round(d, uid, "mines")
    if not r:
        return jerr("Раунд не найден")
    async with lock_for(uid):
        if r.get("done"):
            return jerr("Раунд уже завершён")
        idx = int(d.get("idx", -1))
        if not 0 <= idx < MINES_TOTAL:
            return jerr("Нет такой клетки")
        if idx in r["bombs"]:
            r["done"] = True
            return web.json_response({"ok": True, "hit": True})
        if idx in getattr(r, "opened", ()):  # защита от повторного тыка
            r.setdefault("opened", []).append(idx) if False else None
        opened = r.setdefault("opened", [])
        if idx in opened:
            return jerr("Клетка уже открыта")
        opened.append(idx)
        r["n"] = len(opened)
        mult = mines_mult(r["k"], r["n"])
        cash = round(r["bet"] * mult)
        return web.json_response({"ok": True, "opened": r["n"], "mult": mult, "cash": cash})

async def h_mines_cash(d, uid, name):
    r = need_round(d, uid, "mines")
    if not r:
        return jerr("Раунд не найден")
    async with lock_for(uid):
        if r.get("done"):
            return jerr("Раунд уже завершён")
        n = r["n"]
        if n == 0:
            r["done"] = True
            bal = credit(uid, r["bet"])
            return web.json_response({"ok": True, "refund": True, "win": r["bet"],
                                      "mult": 1.0, "bal": bal})
        mult = mines_mult(r["k"], n)
        win = round(r["bet"] * mult)
        r["done"] = True
        bal = credit(uid, win)
        quest_progress(uid, "mines_win")
        quest_progress(uid, "win_stars", win)
        if mult >= 3.0:
            quest_progress(uid, "big_mult")
        return web.json_response({"ok": True, "mult": mult, "win": win, "bal": bal})
# ---------- ЗАДАНИЯ ----------
async def h_quests(d, uid, name):
    ensure_quests(uid)
    return web.json_response({"ok": True, "quests": active_quests(uid)})

async def h_quests_claim(d, uid, name):
    qid = int(d.get("qid") or 0)
    t = tpl(qid)
    if not t:
        return jerr("Задание не найдено")
    today = day_key()
    row = db.execute("SELECT prog,claimed FROM quests WHERE uid=? AND qid=? AND day=?",
                     (uid, qid, today)).fetchone()
    if not row:
        return jerr("Задание не найдено")
    if row["claimed"]:
        return jerr("Награда уже забрана")
    if row["prog"] < t["goal"]:
        return jerr("Задание ещё не выполнено")
    db.execute("UPDATE quests SET claimed=1 WHERE uid=? AND qid=? AND day=?", (uid, qid, today))
    db.commit()
    bal = credit(uid, t["reward"])
    return web.json_response({"ok": True, "reward": t["reward"], "bal": bal})

async def h_quest_event(d, uid, name):
    # Прогресс квестов считает сервер сам в игровых обработчиках —
    # события с фронта принимаются, но не влияют на награды (защита от накрутки).
    return web.json_response({"ok": True})

# ---------- ЕЖЕДНЕВНЫЙ БОНУС ----------
async def h_daily(d, uid, name):
    u = get_user(uid, name)
    today = day_key()
    if u["last_daily"] == today:
        return web.json_response({"ok": True, "streak": u["streak"],
                                  "reward": min(200, 20 * max(1, u["streak"])), "can": False})
    streak = u["streak"] + 1 if u["last_daily"] == day_key(-1) else 1
    return web.json_response({"ok": True, "streak": streak,
                              "reward": min(200, 20 * streak), "can": True})

async def h_daily_claim(d, uid, name):
    async with lock_for(uid):
        u = get_user(uid, name)
        today = day_key()
        if u["last_daily"] == today:
            return jerr("Бонус уже забран сегодня")
        streak = u["streak"] + 1 if u["last_daily"] == day_key(-1) else 1
        reward = min(200, 20 * streak)
        db.execute("UPDATE users SET bal=bal+?, streak=?, last_daily=? WHERE uid=?",
                   (reward, streak, today, uid))
        db.commit()
        bal = db.execute("SELECT bal FROM users WHERE uid=?", (uid,)).fetchone()[0]
        return web.json_response({"ok": True, "reward": reward, "streak": streak, "bal": bal})

# ---------- ТОП ----------
async def h_top(d, uid, name):
    rows = db.execute("SELECT uid,name,bal FROM users ORDER BY bal DESC LIMIT 20").fetchall()
    return web.json_response({"ok": True, "top": [
        {"uid": r["uid"], "name": r["name"] or "Игрок", "bal": r["bal"]} for r in rows]})

# ---------- КРАН ----------
async def h_faucet(d, uid, name):
    async with lock_for(uid):
        u = get_user(uid, name)
        if u["bal"] >= 10:
            return jerr("Кран доступен только при балансе меньше 10 ⭐")
        if time.time() - u["faucet_at"] < 1800:
            left = int(1800 - (time.time() - u["faucet_at"]))
            return jerr("Подожди ещё %d мин %d сек" % (left // 60, left % 60))
        db.execute("UPDATE users SET bal=bal+10, faucet_at=? WHERE uid=?", (time.time(), uid))
        db.commit()
        bal = db.execute("SELECT bal FROM users WHERE uid=?", (uid,)).fetchone()[0]
        return web.json_response({"ok": True, "bal": bal})

# ---------- МАРШРУТИЗАЦИЯ ----------
HANDLERS = {
    "me": h_me,
    "crash_start": h_crash_start, "crash_state": h_crash_state, "crash_cash": h_crash_cash,
    "tower_start": h_tower_start, "tower_pick": h_tower_pick, "tower_cash": h_tower_cash,
    "mines_start": h_mines_start, "mines_pick": h_mines_pick, "mines_cash": h_mines_cash,
    "quests": h_quests, "quests_claim": h_quests_claim, "quest_event": h_quest_event,
    "daily": h_daily, "daily_claim": h_daily_claim,
    "top": h_top, "faucet": h_faucet,
}

async def h_api(req):
    try:
        d = await req.json()
    except Exception:
        return jerr("Кривой запрос")
    h = HANDLERS.get(req.match_info["action"])
    if not h:
        return jerr("Неизвестное действие")
    uid, name = resolve(d)
    if uid is None:
        return jerr("Открой игру через Telegram")
    try:
        return await h(d, uid, name)
    except Exception as e:
        return jerr("Серверная ошибка: %s" % e)

async def h_index(req):
    path = os.path.join(BASE, "index.html")
    if not os.path.exists(path):
        return web.Response(status=500, text="index.html не найден рядом с bot.py")
    return web.FileResponse(path)

# ---------- TELEGRAM: кнопка запуска и /start ----------
async def tg_poll(session):
    offset = 0
    while True:
        try:
            async with session.get(TG_API + "/getUpdates",
                                   params={"timeout": 50, "offset": offset + 1}) as r:
                data = await r.json()
            for upd in data.get("result", []):
                offset = max(offset, upd["update_id"])
                msg = upd.get("message") or {}
                text = msg.get("text") or ""
                if text.startswith("/start") and WEBAPP_URL:
                    kb = {"inline_keyboard": [[
                        {"text": "🐻‍❄️ ИГРАТЬ В NEON BEAR", "web_app": {"url": WEBAPP_URL}}]]}
                    await session.post(TG_API + "/sendMessage", json={
                        "chat_id": msg["chat"]["id"],
                        "text": "🐻‍❄️ NEON BEAR — неоновое мини-казино.\nКраш, Башня, Мины, задания и бонусы. Лети!",
                        "reply_markup": kb})
        except Exception:
            await asyncio.sleep(5)

async def on_startup(app):
    if BOT_TOKEN and WEBAPP_URL:
        async with ClientSession() as s:
            try:
                await s.post(TG_API + "/setChatMenuButton", json={
                    "menu_button": {"type": "web_app", "text": "🐻‍❄️ Играть", "web_app": {"url": WEBAPP_URL}}})
            except Exception:
                pass
        app["poll"] = asyncio.create_task(tg_poll(ClientSession()))

def build_app():
    app = web.Application(client_max_size=1024 * 1024)
    app.router.add_get("/", h_index)
    app.router.add_post("/api/{action}", h_api)
    app.on_startup.append(on_startup)
    return app

if __name__ == "__main__":
    print("NEON BEAR 🐻‍❄️ запущен на порту", PORT)
    web.run_app(build_app(), host="0.0.0.0", port=PORT)
