import telebot
import gzip
import json
import os
import math
import time
import random
import hmac
import hashlib
import threading
import html
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl
import urllib.request
from telebot.types import LabeledPrice, InlineKeyboardMarkup, InlineKeyboardButton

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = 8834515141
APP_SHORT_NAME = "app"
BOT_USERNAME = "MishkaRunGame_bot"
PUBLIC_URL = os.environ.get("PUBLIC_URL", "https://amvera.tech").rstrip("/")

TOPUP_MIN = 1
TOPUP_MAX = 500
WD_MIN = 50
WD_MAX = 1000
SEASON_PRIZES = [50, 15, 10, 5, 5, 3, 3, 3, 3, 3]
LEVEL_GIFTS = {30: "tg15", 35: "tg15", 40: "tg15", 45: "tg15", 50: "tg100"}

ARENA_MIN = 10
ARENA_MAX = 500
ARENA_WAIT = 20
ARENA_SHOW = 7
ARENA_FEE = 0.05
ARENA_MAXP = 4

bot = telebot.TeleBot(BOT_TOKEN)

PLAYERS_FILE = "/data/players.json"
REQUESTS_FILE = "/data/requests.json"
SEASON_FILE = "/data/season.json"
PROMOS_FILE = "/data/promos.json"
RESET_FILE = "/data/reset_flag.json"
WD_HISTORY_FILE = "/data/wd_history.json"
WD_HISTORY = []

PLAYERS = {}
REQUESTS = []
SEASON = {"num": "", "paid": False}
PROMOS = {}
LOCK = threading.RLock()
ONLINE_SEC = 180

AVATAR_IDS = ["snow", "star", "bear", "gift", "rocket", "crown", "fire", "gem", "santa", "tree"]
VALID_THEMES = ("cosmos", "winter", "neon")

CRASH_EPOCH = 1767225600000
CRASH_BET_MS = 10000
CRASH_K = 0.0099
CRASH_EDGE = 0.10
CRASH_A = 0.20
CRASH_B = 0.0
CRASH_MAXX = 25.0
CRASH_AUTO_MAX = 24.99
CRASH_MIN_AMT = 1
CRASH_MAX_AMT = 500
CRASH_BETS = {}

TOWER_FLOORS = 9
TOWER_BET_MIN = 1
TOWER_BET_MAX = 500
TOWER_EDGE = 0.15
TOWER_MULTS = [2.55, 7.65, 22.95, 68.85, 206.55, 619.65, 1858.95, 5576.85, 16730.55]
TOWER_STATE_FILE = "/data/tower_state.json"
TOWER_LOG_FILE = "/data/tower_log.jsonl"
TOWER_GAMES = {}
# ===== АПГРЕЙД v2 =====
UPG_MIN = 1
UPG_MAX = 100
UPG_EDGE = 0.92
UPGRADE_GIFTS = {
    "5170233102089322756": {"name": "Мишка 🧸",      "price": 18,  "emoji": "🧸"},
    "5170145012310081615": {"name": "Сердечко 💝",   "price": 18,  "emoji": "💝"},
    "5168103777563050263": {"name": "Роза 🌹",       "price": 30,  "emoji": "🌹"},
    "5170250947678437525": {"name": "Подарок 🎁",    "price": 30,  "emoji": "🎁"},
    "5170144170496491616": {"name": "Торт 🎂",       "price": 60,  "emoji": "🎂"},
    "6028601630662853006": {"name": "Шампанское 🍾", "price": 60,  "emoji": "🍾"},
    "5170314324215857265": {"name": "Букет 💐",      "price": 60,  "emoji": "💐"},
    "5170564780938756245": {"name": "Ракета 🚀",     "price": 60,  "emoji": "🚀"},
    "5170690322832818290": {"name": "Кольцо 💍",     "price": 120, "emoji": "💍"},
    "5168043875654172773": {"name": "Кубок 🏆",      "price": 120, "emoji": "🏆"},
    "5170521118301225164": {"name": "Бриллиант 💎",  "price": 120, "emoji": "💎"},
}
GIFT_CATALOG = {
    "tg15": {"name": "Мишка", "price": 15},
    "tg25": {"name": "Подарочек", "price": 25},
    "tg50": {"name": "Ёлочка", "price": 50},
    "tg75": {"name": "Снеговик", "price": 75},
    "tg100": {"name": "Мишка XL", "price": 100},
    "tg150": {"name": "Ракета", "price": 150},
    "tg250": {"name": "Корона зимы", "price": 250},
    "tg500": {"name": "Легенда трасс", "price": 500},
}

GIFT_MARKUP = 1.20
GIFT_MARKET = {"list": [], "ts": 0}
GIFT_MARKET_LOCK = threading.Lock()
GIFT_NAMES = {"m": {}, "ts": 0}


GIFT_NAME_MAP = {
    "5170145012310081615": "Сердечко 💝",
    "5170233102089322756": "Мишка 🧸",
    "5170250947678437525": "Подарок 🎁",
    "5168103777563050263": "Роза 🌹",
    "5170144170496491616": "Торт 🎂",
    "5170314324215857265": "Букет 💐",
    "5170564780938756245": "Ракета 🚀",
    "5168043875654172773": "Кубок 🏆",
    "5170690322832818290": "Кольцо 💍",
    "5170521118301225164": "Бриллиант 💎",
    "6028601630662853006": "Шампанское 🍾",
    "6046178578163303744": "Торт 🎂",
    "5992502615223568003": "Мишка 🧸",
}


def _gift_display_name(gid):
    gid = str(gid)
    info = _gift_names().get(gid)
    if info and info.get("name"):
        return info["name"]
    return GIFT_NAME_MAP.get(gid, "TG-подарок " + gid)


def _gift_names():
    now = time.time()
    if GIFT_NAMES["m"] and now - GIFT_NAMES["ts"] < 86400:
        return GIFT_NAMES["m"]
    m = {gid: {"name": nm, "sn": ""} for gid, nm in GIFT_NAME_MAP.items()}
    for url in ("https://cdn.jsdelivr.net/gh/ssamy2/TG_Photos@main/Gifts_Details.json",
                "https://cdn.jsdelivr.net/gh/ssamy2/TelegramGiftsAssests@main/Gifts_Details.json"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            items = []
            if isinstance(data, dict):
                items = (data.get("unupgraded") or []) + (data.get("upgraded") or [])
            elif isinstance(data, list):
                items = data
            for it in items:
                try:
                    full = it.get("full_name") or ""
                    sn = it.get("short_name") or ""
                    for gid in (it.get("id"), it.get("regular_id")):
                        gid = str(gid or "").strip()
                        if gid and gid not in GIFT_NAME_MAP and gid not in m:
                            m[gid] = {"name": full or "Подарок", "sn": sn}
                except Exception:
                    continue
        except Exception as e:
            print("gift names error:", url, e)
    GIFT_NAMES["m"] = m
    GIFT_NAMES["ts"] = now
    return m


def _tg_api(method, payload=None):
    url = "https://api.telegram.org/bot" + BOT_TOKEN + "/" + method
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

GIFT_IMG_DIR = "/data/gift_imgs"
try:
    os.makedirs(GIFT_IMG_DIR, exist_ok=True)
except Exception:
    pass

GIFT_TGS_DIR = "/data/gift_tgs"
GIFT_ANIM_LOCK = threading.Lock()
GIFT_STICKER_MAP = {}
try:
    os.makedirs(GIFT_TGS_DIR, exist_ok=True)
except Exception:
    pass


def _sync_sticker_map(items):
    for x in items or []:
        gid = "".join(ch for ch in str(x.get("id") or "") if ch.isdigit())
        sfid = str(x.get("sfid") or "").strip()
        if gid and sfid:
            GIFT_STICKER_MAP[gid] = sfid


def _fetch_fragment_lottie(slug):
    from urllib.parse import urlunsplit
    clean_slug = str(slug or "").strip().lower().lstrip("/")
    host = ".".join(("nft", "fragment", "com"))
    url = urlunsplit(("https", host, "/gift/" + clean_slug + ".lottie.json", "", ""))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    parsed = json.loads(raw.decode("utf-8"))
    if isinstance(parsed, dict) and "layers" in parsed:
        return json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return None


def get_gift_anim_bytes(gid):
    raw_gid = str(gid or "").strip().lower()
    if "-" in raw_gid and all(ch.isalnum() or ch == "-" for ch in raw_gid) and len(raw_gid) <= 48:
        cache_path = os.path.join(GIFT_TGS_DIR, raw_gid + ".json")
        if os.path.isfile(cache_path):
            try:
                with open(cache_path, "rb") as f:
                    data = f.read()
                if data:
                    return data
            except Exception:
                pass
        with GIFT_ANIM_LOCK:
            if os.path.isfile(cache_path):
                try:
                    with open(cache_path, "rb") as f:
                        return f.read()
                except Exception:
                    pass
            try:
                out = _fetch_fragment_lottie(raw_gid)
                if out:
                    tmp = cache_path + ".tmp"
                    with open(tmp, "wb") as f:
                        f.write(out)
                    os.replace(tmp, cache_path)
                return out
            except Exception as e:
                print("fragment lottie error:", raw_gid, e)
                return None

    clean_id = "".join(ch for ch in raw_gid if ch.isdigit())
    if not clean_id or len(clean_id) > 32:
        return None
    cache_path = os.path.join(GIFT_TGS_DIR, clean_id + ".json")
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "rb") as f:
                raw = f.read()
            if raw:
                return raw
        except Exception as e:
            print("giftanim read error:", clean_id, e)

    with GIFT_ANIM_LOCK:
        if os.path.isfile(cache_path):
            try:
                with open(cache_path, "rb") as f:
                    raw = f.read()
                if raw:
                    return raw
            except Exception:
                pass
        try:
            sfid = GIFT_STICKER_MAP.get(clean_id)
            if not sfid:
                items = refresh_gift_market(force=False)
                _sync_sticker_map(items)
                sfid = GIFT_STICKER_MAP.get(clean_id)
            if not sfid:
                items = refresh_gift_market(force=True)
                _sync_sticker_map(items)
                sfid = GIFT_STICKER_MAP.get(clean_id)
            if not sfid:
                print("giftanim missing file_id:", clean_id)
                return None

            meta = _tg_api("getFile", {"file_id": sfid})
            file_path = (meta.get("result") or {}).get("file_path") or ""
            if not file_path:
                print("giftanim empty file_path:", clean_id)
                return None

            dl_url = "https://" + "api." + "telegram.org/file/bot" + BOT_TOKEN + "/" + file_path
            req = urllib.request.Request(dl_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw_bytes = resp.read()
            if not raw_bytes:
                return None

            if raw_bytes[:2] == b"\x1f\x8b":
                json_bytes = gzip.decompress(raw_bytes)
            else:
                json_bytes = raw_bytes

            parsed = json.loads(json_bytes.decode("utf-8"))
            if not isinstance(parsed, dict) or "layers" not in parsed:
                print("giftanim invalid lottie json:", clean_id)
                return None

            out_bytes = json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            tmp_path = cache_path + ".tmp"
            with open(tmp_path, "wb") as f:
                f.write(out_bytes)
            os.replace(tmp_path, cache_path)
            return out_bytes
        except Exception as e:
            print("giftanim fetch error:", clean_id, e)
            return None


def _gift_img_url(fuid, fid):
    if not fuid or not fid:
        return ""
    fn = "".join(ch for ch in str(fuid) if ch.isalnum() or ch in "-_") + ".webp"
    path = os.path.join(GIFT_IMG_DIR, fn)
    if not os.path.exists(path):
        try:
            r = _tg_api("getFile", {"file_id": fid})
            fp = (r.get("result") or {}).get("file_path")
            if not fp:
                return ""
            req = urllib.request.Request("https://api.telegram.org/file/bot" + BOT_TOKEN + "/" + fp,
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if data:
                with open(path, "wb") as f:
                    f.write(data)
        except Exception as e:
            print("gift img error:", e)
            return ""
    return "/api/giftimg?u=" + fn

def refresh_gift_market(force=False):
    try:
        with GIFT_MARKET_LOCK:
            now = time.time()
            if not force and GIFT_MARKET["list"] and now - GIFT_MARKET["ts"] < 600:
                return GIFT_MARKET["list"]
            res = _tg_api("getAvailableGifts")
            if not res.get("ok"):
                raise RuntimeError(str(res.get("description")))
            lst = []
            for g in res.get("result", {}).get("gifts", []) or []:
                try:
                    st = g.get("sticker") or {}
                    th = st.get("thumbnail") or {}
                    lst.append({
                        "id": str(g.get("id")),
                        "tg": int(g.get("star_count", 0)),
                        "left": int(g.get("remaining_count", 0) or 0),
                        "total": int(g.get("total_count", 0) or 0),
                        "price": int(math.ceil(int(g.get("star_count", 0)) * GIFT_MARKUP)),
                        "tfid": th.get("file_id") or "",
                        "tuid": th.get("file_unique_id") or "",
                        "sfid": st.get("file_id") or "",
                        "suid": st.get("file_unique_id") or "",
                    })
                except Exception:
                    continue
            lst.sort(key=lambda x: x["tg"])
            nm = _gift_names()
            for x in lst:
                info = nm.get(x["id"])
                if info:
                    x["name"] = info["name"]
                x["img"] = "https://cdn.jsdelivr.net/gh/ssamy2/TG_Photos@main/webp/by_id/" + x["id"] + ".webp"
            if lst:
                GIFT_MARKET["list"] = lst
                GIFT_MARKET["ts"] = now
                _sync_sticker_map(lst)
            return GIFT_MARKET["list"]
    except Exception as e:
        print("gift market error:", e)
        return GIFT_MARKET["list"]


def send_real_gift(uid, gid):
    try:
        r = _tg_api("sendGift", {"gift_id": gid, "user_chat_id": int(uid),
                                 "text": "От @MishkaRunGame_bot ❤️"})
        return bool(r.get("ok"))
    except Exception as e:
        print("send_gift error:", e)
        return False


ARENA = {"round": None, "last": None, "n": 0}


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception as e:
        print("save error:", path, e)
        

# ===== ПРЯМОЙ ЭФИР · ГЕНЕРАТОР КАРТОЧЕК ВЫИГРЫШЕЙ (MISHKA LIVE ULTRA HD) =====
import io
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WIN_FEED_FILE = "/data/feed.json"
WIN_FEED = {"id": 0, "title": ""}
FEED_MIN_WIN = 1
LIVE_WINS_FILE = "/data/live_wins.json"
LIVE_WINS = load_json(LIVE_WINS_FILE, [])

def push_live_win(kind, label, icon, uid=""):
    try:
        now = time.time()
        with LOCK:
            p = PLAYERS.get(str(uid)) or {}
            who = "Стример" if p.get("hideNick") else (p.get("name") or "Игрок")
            rec = {
                "id": f"{int(now * 1000)}_{random.randint(100, 999)}",
                "kind": kind,
                "label": str(label),
                "icon": str(icon),
                "who": str(who)[:16],
                "ts": now,
            }
            if LIVE_WINS:
                prev = LIVE_WINS[-1]
                if (
                    prev.get("kind") == rec["kind"]
                    and prev.get("label") == rec["label"]
                    and prev.get("who") == rec["who"]
                    and (now - float(prev.get("ts", 0) or 0)) < 3.0
                ):
                    return
            LIVE_WINS.append(rec)
            if len(LIVE_WINS) > 20:
                LIVE_WINS[:] = LIVE_WINS[-20:]
            save_json(LIVE_WINS_FILE, LIVE_WINS)
    except Exception as e:
        print("push_live_win error:", e)

_FONT_CACHE = {}

def _ensure_fonts():
    os.makedirs("/data", exist_ok=True)
    import glob
    for kind, dest in (("Bold", "/data/Inter-Bold.ttf"), ("Regular", "/data/Inter-Regular.ttf")):
        if os.path.exists(dest) and os.path.getsize(dest) > 50000:
            continue
        pattern = "DejaVuSans-Bold.ttf" if kind == "Bold" else "DejaVuSans.ttf"
        found = glob.glob("/usr/share/fonts/**/" + pattern, recursive=True) + glob.glob("/usr/local/lib/**/" + pattern, recursive=True)
        if found:
            with open(found[0], "rb") as src, open(dest, "wb") as dst:
                dst.write(src.read())

def _get_font(size, bold=False):
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    pil_dir = os.path.dirname(ImageFont.__file__)
    paths = [
        "/data/Inter-Bold.ttf" if bold else "/data/Inter-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        os.path.join(pil_dir, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"),
    ]
    for p in paths:
        if os.path.exists(p):
            try:
                fnt = ImageFont.truetype(p, size)
                _FONT_CACHE[key] = fnt
                return fnt
            except Exception:
                pass
    try:
        fnt = ImageFont.load_default(size=size)
    except Exception:
        fnt = ImageFont.load_default()
    _FONT_CACHE[key] = fnt
    return fnt

def _draw_star(draw, cx, cy, r_outer, r_inner, fill):
    pts = []
    for i in range(10):
        angle = math.radians(i * 36 - 90)
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw.polygon(pts, fill=fill)

def _draw_bear_badge(draw, x, y, size=96):
    draw.ellipse([x, y, x + size, y + size], fill="#1e3a8a", outline="#38bdf8", width=4)
    r_ear = int(size * 0.16)
    draw.ellipse([x + 12, y + 8, x + 12 + r_ear * 2, y + 8 + r_ear * 2], fill="#78350f")
    draw.ellipse([x + size - 12 - r_ear * 2, y + 8, x + size - 12, y + 8 + r_ear * 2], fill="#78350f")
    pad = int(size * 0.18)
    draw.ellipse([x + pad, y + pad + 4, x + size - pad, y + size - pad + 4], fill="#b45309")
    draw.ellipse([x + size * 0.32, y + size * 0.48, x + size * 0.68, y + size * 0.76], fill="#fde68a")
    draw.ellipse([x + size * 0.34, y + size * 0.38, x + size * 0.42, y + size * 0.46], fill="#0f172a")
    draw.ellipse([x + size * 0.58, y + size * 0.38, x + size * 0.66, y + size * 0.46], fill="#0f172a")
    draw.ellipse([x + size * 0.45, y + size * 0.52, x + size * 0.55, y + size * 0.60], fill="#0f172a")

def _render_live_card(mode_key, mode_title, player_name, sub_status, bet, mult, win, stat3_label, stat3_val, meta=None):
    meta = meta or {}
    S = 2
    W, H = 800 * S, 620 * S

    # Насыщенный глубокий градиент фона
    img = Image.new("RGB", (W, H), "#070b14")
    draw = ImageDraw.Draw(img)
    for row in range(H):
        t = row / H
        r = int(9 + t * 10)
        g = int(15 + t * 14)
        b = int(34 + t * 24)
        draw.line([(0, row), (W, row)], fill=(r, g, b))

    # 1. Внешняя карточка в зимней золотой рамке со снежинками
    draw.rounded_rectangle([14 * S, 14 * S, W - 14 * S, H - 14 * S], radius=34 * S, fill="#091a19", outline="#fde047", width=3 * S)
    for sx, sy in ((180, 48), (340, 32), (510, 56), (690, 44), (740, 128), (62, 134)):
        _draw_star(draw, sx * S, sy * S, 7 * S, 3 * S, "#e0f2fe")

    # 2. Шапка с праздничной ёлкой
    _draw_bear_badge(draw, 38 * S, 30 * S, 52 * S)
    draw.polygon([(112 * S, 34 * S), (100 * S, 72 * S), (124 * S, 72 * S)], fill="#10b981")
    _draw_star(draw, 112 * S, 32 * S, 7 * S, 3 * S, "#fde047")
    f_brand = _get_font(32 * S, bold=True)
    draw.text((134 * S, 38 * S), "Mishka Game · 2027", fill="#fef9c3", font=f_brand)

    badge_colors = {
        "crash": "#0284c7", "tower": "#7c3aed", "arena": "#e11d48",
        "case": "#ea580c", "upgrade": "#059669", "dice": "#4f46e5"
    }
    b_col = badge_colors.get(mode_key, "#0284c7")
    f_badge = _get_font(22 * S, bold=True)
    bw = draw.textlength(mode_title, font=f_badge) + 52 * S
    draw.rounded_rectangle([W - 38 * S - bw, 34 * S, W - 38 * S, 80 * S], radius=23 * S, fill=b_col)
    draw.text((W - 38 * S - bw + 26 * S, 43 * S), mode_title, fill="#ffffff", font=f_badge)

    # 3. Центральное окно графика
    gx1, gy1, gx2, gy2 = 38 * S, 104 * S, W - 38 * S, 372 * S
    draw.rounded_rectangle([gx1, gy1, gx2, gy2], radius=26 * S, fill="#080f20", outline="#1e293b", width=2 * S)

    # Сетка
    for gy in range(gy1 + 45 * S, gy2, 45 * S):
        draw.line([(gx1 + 18 * S, gy), (gx2 - 18 * S, gy)], fill="#131f3a", width=2)
    for gx in range(gx1 + 65 * S, gx2, 65 * S):
        draw.line([(gx, gy1 + 18 * S), (gx, gy2 - 18 * S)], fill="#131f3a", width=2)

    f_grid = _get_font(17 * S, bold=True)
    f_pill = _get_font(26 * S, bold=True)

    if mode_key in ("crash", "tower"):
        m_val = max(1.01, float(mult))
        if m_val <= 2.0:
            top_scale = 2.0
        elif m_val <= 5.0:
            top_scale = 5.0
        elif m_val <= 15.0:
            top_scale = 15.0
        else:
            top_scale = 25.0

        if m_val <= 1.50:
            line_col, glow_col = "#94a3b8", "#475569"
        elif m_val <= 2.00:
            line_col, glow_col = "#38bdf8", "#0284c7"
        elif m_val <= 4.00:
            line_col, glow_col = "#22d3ee", "#0891b2"
        elif m_val <= 6.00:
            line_col, glow_col = "#4ade80", "#16a34a"
        elif m_val <= 8.00:
            line_col, glow_col = "#a3e635", "#65a30d"
        elif m_val <= 10.00:
            line_col, glow_col = "#facc15", "#ca8a04"
        elif m_val <= 12.50:
            line_col, glow_col = "#fbbf24", "#d97706"
        elif m_val <= 15.00:
            line_col, glow_col = "#fb923c", "#ea580c"
        elif m_val <= 17.50:
            line_col, glow_col = "#f87171", "#dc2626"
        elif m_val <= 20.00:
            line_col, glow_col = "#f43f5e", "#be123c"
        elif m_val <= 22.49:
            line_col, glow_col = "#c084fc", "#7e22ce"
        else:
            line_col, glow_col = "#e879f9", "#a21caf"

        mid_scale = 1.0 + (top_scale - 1.0) / 2.0
        mid_lbl = f"×{mid_scale:.1f}".rstrip("0").rstrip(".").replace(".", ",")
        top_lbl = f"×{top_scale:.1f}".rstrip("0").rstrip(".").replace(".", ",")

        draw.text((gx1 + 22 * S, gy2 - 34 * S), "×1", fill="#94a3b8", font=f_grid)
        draw.text((gx1 + 22 * S, (gy1 + gy2) // 2 - 10 * S), mid_lbl, fill="#94a3b8", font=f_grid)
        draw.text((gx1 + 22 * S, gy1 + 20 * S), top_lbl, fill="#94a3b8", font=f_grid)

        ratio_y = min(1.0, max(0.04, (m_val - 1.0) / (top_scale - 1.0)))
        prog_x = min(0.84, max(0.28, 0.25 + 0.60 * (ratio_y ** 0.75)))

        sx, sy = gx1 + 92 * S, gy2 - 28 * S
        ex = gx1 + 92 * S + (gx2 - gx1 - 180 * S) * prog_x
        ey = gy2 - 28 * S - (gy2 - gy1 - 76 * S) * ratio_y


        pts = []
        steps = 70
        cx_ctrl = sx + (ex - sx) * 0.58
        cy_ctrl = sy - (sy - ey) * 0.12
        for i in range(steps + 1):
            t = i / steps
            px = (1 - t) ** 2 * sx + 2 * (1 - t) * t * cx_ctrl + t ** 2 * ex
            py = (1 - t) ** 2 * sy + 2 * (1 - t) * t * cy_ctrl + t ** 2 * ey
            pts.append((px, py))

        # Мягкое свечение дуги
        draw.line(pts, fill=glow_col, width=18 * S, joint="curve")
        draw.line(pts, fill=line_col, width=7 * S, joint="curve")

        # Ракета строго на конце кривой
        ang = math.atan2(ey - cy_ctrl, ex - cx_ctrl)
        ca, sa = math.cos(ang), math.sin(ang)

        def _r_pt(lx, ly):
            return (ex + (lx * ca - ly * sa) * S, ey + (lx * sa + ly * ca) * S)

        draw.polygon([_r_pt(-14, -6), _r_pt(-48, 0), _r_pt(-14, 6)], fill="#38bdf8")
        draw.polygon([_r_pt(-14, -3.5), _r_pt(-34, 0), _r_pt(-14, 3.5)], fill="#fef08a")
        draw.polygon([_r_pt(-8, -6), _r_pt(-20, -16), _r_pt(-15, -5)], fill="#2563eb")
        draw.polygon([_r_pt(-8, 6), _r_pt(-20, 16), _r_pt(-15, 5)], fill="#2563eb")
        draw.polygon([_r_pt(-15, -7), _r_pt(6, -8), _r_pt(18, 0), _r_pt(6, 8), _r_pt(-15, 7)], fill="#f0f9ff")
        draw.polygon([_r_pt(12, -4.5), _r_pt(26, 0), _r_pt(12, 4.5)], fill="#fbbf24")
        ix, iy = _r_pt(2, 0)
        draw.ellipse([ix - 4.5 * S, iy - 4.5 * S, ix + 4.5 * S, iy + 4.5 * S], fill="#0f172a", outline="#ffffff", width=2 * S)

        # Плашка с иксом привязана прямо над/левее ракеты без отрыва
        mult_str = f"×{m_val:.2f}".replace(".", ",")
        pw = draw.textlength(mult_str, font=f_pill) + 38 * S
        px1 = max(gx1 + 88 * S, min(ex - pw - 16 * S, gx2 - pw - 24 * S))
        py1 = max(gy1 + 18 * S, min(ey - 54 * S, gy2 - 64 * S))
        draw.rounded_rectangle([px1, py1, px1 + pw, py1 + 46 * S], radius=23 * S, fill=line_col)
        draw.text((px1 + 19 * S, py1 + 8 * S), mult_str, fill="#060913", font=f_pill)

    elif mode_key in ("case", "upgrade"):
        cx = (gx1 + gx2) // 2
        cy = (gy1 + gy2) // 2
        draw.polygon([(cx - 14 * S, gy1 + 18 * S), (cx + 14 * S, gy1 + 18 * S), (cx, gy1 + 32 * S)], fill="#cbd5e1")
        draw.polygon([(cx - 14 * S, gy2 - 18 * S), (cx + 14 * S, gy2 - 18 * S), (cx, gy2 - 32 * S)], fill="#cbd5e1")

        slot_w, slot_h = 158 * S, 170 * S
        offsets = [-188 * S, 0, 188 * S]
        side_vals = [max(5, int(bet * 0.5)), win, max(10, int(bet * 1.5))]
        for idx, dx in enumerate(offsets):
            sx1 = cx + dx - slot_w // 2
            sy1 = cy - slot_h // 2
            is_center = (idx == 1)
            fill_c = "#5b21b6" if is_center else "#162138"
            out_c = "#a78bfa" if is_center else "#2b3d63"
            draw.rounded_rectangle([sx1, sy1, sx1 + slot_w, sy1 + slot_h], radius=24 * S, fill=fill_c, outline=out_c, width=(3 if is_center else 2) * S)
            _draw_star(draw, cx + dx, cy - 18 * S, (36 if is_center else 28) * S, (16 if is_center else 12) * S, "#fbbf24" if is_center else "#ca8a04")
            val_txt = feed_money(side_vals[idx])
            f_sv = _get_font((26 if is_center else 22) * S, bold=True)
            tw = draw.textlength(val_txt, font=f_sv)
            draw.text((cx + dx - tw // 2, cy + 32 * S), val_txt, fill="#ffffff" if is_center else "#cbd5e1", font=f_sv)

    else:
        cx = (gx1 + gx2) // 2
        cy = (gy1 + gy2) // 2
        bar_w, bar_h = 560 * S, 58 * S
        bx1, by1 = cx - bar_w // 2, cy - 8 * S
        draw.rounded_rectangle([bx1, by1, bx1 + bar_w, by1 + bar_h], radius=20 * S, fill="#1e293b")
        win_ratio = min(0.92, max(0.18, 1.0 / max(1.05, float(mult))))
        fill_w = int(bar_w * win_ratio)
        draw.rounded_rectangle([bx1, by1, bx1 + fill_w, by1 + bar_h], radius=20 * S, fill="#22c55e")
        lbl = f"МНОЖИТЕЛЬ ×{float(mult):.2f}".replace(".", ",")
        tw = draw.textlength(lbl, font=f_pill)
        draw.text((cx - tw // 2, by1 - 50 * S), lbl, fill="#f8fafc", font=f_pill)

    # 4. Строка игрока и выигрыша
    av_x, av_y, av_s = 38 * S, 396 * S, 66 * S
    draw.ellipse([av_x, av_y, av_x + av_s, av_y + av_s], fill="#2563eb", outline="#60a5fa", width=3 * S)
    clean_name = str(player_name or "Игрок").lstrip("@")
    initial = clean_name[0].upper() if clean_name else "M"
    f_av = _get_font(30 * S, bold=True)
    iw = draw.textlength(initial, font=f_av)
    draw.text((av_x + (av_s - iw) // 2, av_y + 15 * S), initial, fill="#ffffff", font=f_av)

    f_name = _get_font(27 * S, bold=True)
    f_sub = _get_font(19 * S, bold=False)
    draw.text((120 * S, 398 * S), clean_name[:20], fill="#ffffff", font=f_name)
    draw.text((120 * S, 434 * S), sub_status, fill="#94a3b8", font=f_sub)

    # Выигрыш справа
    f_wlbl = _get_font(18 * S, bold=False)
    wl_w = draw.textlength("Выигрыш", font=f_wlbl)
    draw.text((W - 38 * S - wl_w, 396 * S), "Выигрыш", fill="#94a3b8", font=f_wlbl)

    f_wval = _get_font(35 * S, bold=True)
    w_str = feed_money(win)
    wv_w = draw.textlength(w_str, font=f_wval)
    star_x = W - 56 * S
    draw.text((star_x - wv_w - 24 * S, 422 * S), w_str, fill="#4ade80", font=f_wval)
    _draw_star(draw, star_x, 443 * S, 17 * S, 7.5 * S, "#fbbf24")

    # 5. Три нижние плашки статистики
    boxes = [
        ("Ставка", f"{feed_money(bet)}", True),
        ("Коэффициент", f"×{float(mult):.2f}".replace(".", ","), False),
        (stat3_label, stat3_val, False),
    ]
    box_w = 230 * S
    gap = 17 * S
    start_x = 38 * S
    f_blbl = _get_font(17 * S, bold=False)
    f_bval = _get_font(26 * S, bold=True)

    for i, (lbl, val, has_star) in enumerate(boxes):
        bx = start_x + i * (box_w + gap)
        by = 486 * S
        draw.rounded_rectangle([bx, by, bx + box_w, by + 98 * S], radius=20 * S, fill="#19233c", outline="#2d3e66", width=2 * S)
        draw.text((bx + 20 * S, by + 16 * S), lbl, fill="#94a3b8", font=f_blbl)
        draw.text((bx + 20 * S, by + 48 * S), val, fill="#ffffff", font=f_bval)
        if has_star:
            vw = draw.textlength(val, font=f_bval)
            _draw_star(draw, bx + 20 * S + vw + 22 * S, by + 64 * S, 13 * S, 5.5 * S, "#fbbf24")

    # Сглаживаем в 1200x930 и добавляем лёгкую чёткость контурам
    img_hd = img.resize((1200, 930), Image.Resampling.LANCZOS)
    img_hd = img_hd.filter(ImageFilter.UnsharpMask(radius=1.0, percent=115, threshold=2))
    buf = io.BytesIO()
    img_hd.save(buf, format="PNG", optimize=True)
    buf.seek(0)
    return buf


def feed_money(n):
    return f"{int(n):,}".replace(",", " ")


def _feed_send_card(photo_buf, caption):
    cid = WIN_FEED.get("id")
    if not cid:
        return

    def _go():
        try:
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton(
                "🎮 Играть",
                url="https://" + "t.me/" + BOT_USERNAME + "/" + APP_SHORT_NAME + "?startapp=menu"
            ))
            bot.send_photo(int(cid), photo_buf, caption=caption, parse_mode="HTML", reply_markup=markup)
        except Exception as e:
            print("feed card error:", e)
            try:
                bot.send_message(int(cid), caption, parse_mode="HTML", disable_web_page_preview=True)
            except Exception as e2:
                print("feed fallback error:", e2)

    threading.Thread(target=_go, daemon=True).start()


def feed_win(mode, uid, name, bet, mult, win, extra="", img="", meta=None):
    if int(win) < FEED_MIN_WIN:
        return
    meta = dict(meta or {})
    if uid and meta.get("theme") not in VALID_THEMES:
        with LOCK:
            saved_theme = (PLAYERS.get(str(uid)) or {}).get("theme")
        meta["theme"] = saved_theme if saved_theme in VALID_THEMES else "cosmos"

    def _worker():
        nonlocal uid
        shown_name = name
        with LOCK:
            hide_nick = bool(uid and (PLAYERS.get(str(uid)) or {}).get("hideNick"))
        if hide_nick:
            shown_name = "Стример"
            uid = 0
        mode_map = {
            "crash": ("Краш", "Автовывод" if meta.get("auto") else "Ручной вывод", "Краш раунда", meta.get("crash_at", f"×{float(mult):.2f}")),
            "tower": ("Башня", meta.get("floor_txt", "Проход этажа"), "Макс. этаж", "9 этажей"),
            "arena": ("Арена", f"Шанс {meta.get('chance', '—')}%", "Банк раунда", f"{feed_money(meta.get('bank', win))} ⭐"),
            "case": ("Кейсы", "Звёзды", "Кейс", meta.get("tier_name", "Mishka")),
            "upgrade": ("Апгрейд", "Реальный подарок", "Шанс", f"{meta.get('chance', '—')}%"),
            "dice": ("Кости", "Победа в дуэли", "Выплата", "×2,00"),
        }
        m_title, sub_st, s3_lbl, s3_val = mode_map.get(img, ("Игра", "Победа", "Множитель", f"×{float(mult):.2f}"))
        link = f'<a href="tg://user?id={int(uid)}">{esc(shown_name)}</a>' if uid else esc(shown_name)
        caption = f"🎄 <b>{link}</b> выигрывает <b>{feed_money(win)} ⭐</b> в режиме «{m_title}» · с наступающим 2027!"
        if extra:
            caption += f"\n{extra}"
        try:
            card_buf = _render_live_card(img or "crash", m_title, shown_name, sub_st, bet, mult, win, s3_lbl, s3_val, meta)
            _feed_send_card(card_buf, caption)
        except Exception as e:
            print("render card error:", e)

    threading.Thread(target=_worker, daemon=True).start()
        

def feed_load():
    global WIN_FEED
    WIN_FEED = load_json(WIN_FEED_FILE, {"id": 0, "title": ""})


def load_all():
    global PLAYERS, REQUESTS, SEASON, PROMOS, WD_HISTORY
    PLAYERS = load_json(PLAYERS_FILE, {})
    REQUESTS = load_json(REQUESTS_FILE, [])
    SEASON = load_json(SEASON_FILE, {"num": "", "paid": False})
    PROMOS = load_json(PROMOS_FILE, {})
    WD_HISTORY = load_json(WD_HISTORY_FILE, [])
    _ch = False
    if "MISHKAMAX" not in PROMOS:
        PROMOS["MISHKAMAX"] = {"uses": 1, "used": [], "reward": 100}
        PROMOS["MOONBOOST26"] = {"uses": 1, "used": [], "reward": 100}
        PROMOS["BEARPOWER"] = {"uses": 1, "used": [], "reward": 100}
        _ch = True
    if _ch:
        save_json(PROMOS_FILE, PROMOS)
        reset = load_json(RESET_FILE, {"zeroed2": False})
        if not reset.get("zeroed2"):
            for p in PLAYERS.values():
                p["best"] = 0
                p["seasonPts"] = 0
        save_players()
        save_json(RESET_FILE, {"zeroed2": True})
        print("records reset to 0 for all players")


_PLAYERS_DIRTY = False
BACKUP_FILE = "/data/mishka_backup.json"
_BACKUP_DIRTY = False
_LAST_BACKUP_TS = 0.0
_PENDING_RESTORE = False


def save_players(immediate=False):
    global _PLAYERS_DIRTY, _BACKUP_DIRTY
    _BACKUP_DIRTY = True
    if immediate:
        _PLAYERS_DIRTY = False
        save_json(PLAYERS_FILE, PLAYERS)
    else:
        _PLAYERS_DIRTY = True


def _players_flush_loop():
    global _PLAYERS_DIRTY
    while True:
        time.sleep(1.5)
        if _PLAYERS_DIRTY:
            with LOCK:
                _PLAYERS_DIRTY = False
                snap = dict(PLAYERS)
            save_json(PLAYERS_FILE, snap)


def _build_backup_bytes():
    with LOCK:
        snap = {
            "v": 2,
            "ts": int(time.time()),
            "players": PLAYERS,
            "requests": REQUESTS,
            "season": SEASON,
            "promos": PROMOS,
            "wd_history": WD_HISTORY,
            "live_wins": LIVE_WINS[-20:],
        }
    return json.dumps(snap, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _apply_backup_dict(snap, overwrite=False):
    global PLAYERS, REQUESTS, SEASON, PROMOS, WD_HISTORY, LIVE_WINS
    if not isinstance(snap, dict):
        return False
    with LOCK:
        pl = snap.get("players")
        if isinstance(pl, dict) and pl:
            if overwrite:
                PLAYERS = dict(pl)
            else:
                for uid, rec in pl.items():
                    if not isinstance(rec, dict):
                        continue
                    cur = PLAYERS.get(uid)
                    if not cur:
                        PLAYERS[uid] = rec
                    else:
                        if int(rec.get("best", 0) or 0) > int(cur.get("best", 0) or 0):
                            cur["best"] = int(rec.get("best", 0) or 0)
                        if float(rec.get("ts", 0) or 0) >= float(cur.get("ts", 0) or 0):
                            cur["stars"] = int(rec.get("stars", 0) or 0)
                            cur["inv"] = list(rec.get("inv", []) or [])
                            if rec.get("username"):
                                cur["username"] = rec["username"]
                            if rec.get("name"):
                                cur["name"] = rec["name"]
                            cur["achDone"] = list(rec.get("achDone", []) or [])
                            cur["wheelDay"] = rec.get("wheelDay") or ""
                            cur["dailyDay"] = rec.get("dailyDay") or ""
                            cur["dailyStreak"] = int(rec.get("dailyStreak", 0) or 0)
                            cur["passXp"] = round(float(rec.get("passXp", 0) or 0), 2)
        if isinstance(snap.get("requests"), list) and (overwrite or not REQUESTS):
            REQUESTS = list(snap["requests"])
        if isinstance(snap.get("season"), dict) and snap["season"].get("num"):
            SEASON = dict(snap["season"])
        if isinstance(snap.get("promos"), dict):
            for k, v in snap["promos"].items():
                PROMOS.setdefault(k, v)
        if isinstance(snap.get("wd_history"), list) and (overwrite or len(snap["wd_history"]) > len(WD_HISTORY)):
            WD_HISTORY = list(snap["wd_history"])
        save_json(PLAYERS_FILE, PLAYERS)
        save_json(REQUESTS_FILE, REQUESTS)
        save_json(SEASON_FILE, SEASON)
        save_json(PROMOS_FILE, PROMOS)
        save_json(WD_HISTORY_FILE, WD_HISTORY)
        if isinstance(snap.get("live_wins"), list) and (overwrite or len(snap["live_wins"]) > len(LIVE_WINS)):
            LIVE_WINS = list(snap["live_wins"][-20:])
            save_json(LIVE_WINS_FILE, LIVE_WINS)
    return True


_BACKUP_MSG_ID = 0

def tg_push_backup(force=False):
    global _BACKUP_DIRTY, _LAST_BACKUP_TS, _BACKUP_MSG_ID
    now = time.time()
    if not force and (not _BACKUP_DIRTY or now - _LAST_BACKUP_TS < 300.0):
        return False
    if not PLAYERS:
        return False
    try:
        raw = _build_backup_bytes()
        os.makedirs("/data", exist_ok=True)
        with open(BACKUP_FILE, "wb") as f:
            f.write(raw)
        caption = f"AUTO_BACKUP players={len(PLAYERS)} ts={int(now)}"
        if not _BACKUP_MSG_ID:
            try:
                chat = bot.get_chat(ADMIN_ID)
                pinned = getattr(chat, "pinned_message", None)
                doc = getattr(pinned, "document", None) if pinned else None
                if doc and (getattr(doc, "file_name", "") or "") == "mishka_backup.json":
                    _BACKUP_MSG_ID = pinned.message_id
            except Exception:
                pass
        updated = False
        if _BACKUP_MSG_ID:
            try:
                with open(BACKUP_FILE, "rb") as f:
                    media = telebot.types.InputMediaDocument(
                        f,
                        caption=caption,
                        visible_file_name="mishka_backup.json",
                    )
                    bot.edit_message_media(
                        media=media,
                        chat_id=ADMIN_ID,
                        message_id=_BACKUP_MSG_ID,
                    )
                updated = True
            except Exception:
                _BACKUP_MSG_ID = 0
        if not updated:
            with open(BACKUP_FILE, "rb") as f:
                msg = bot.send_document(
                    ADMIN_ID,
                    f,
                    visible_file_name="mishka_backup.json",
                    caption=caption,
                    disable_notification=True,
                )
            _BACKUP_MSG_ID = msg.message_id
            try:
                bot.pin_chat_message(ADMIN_ID, msg.message_id, disable_notification=True)
            except Exception as pe:
                print("pin backup error:", pe)
        _BACKUP_DIRTY = False
        _LAST_BACKUP_TS = now
        return True
    except Exception as e:
        print("tg_push_backup error:", e)
        return False


def tg_restore_backup():
    try:
        chat = bot.get_chat(ADMIN_ID)
        pinned = getattr(chat, "pinned_message", None)
        doc = getattr(pinned, "document", None) if pinned else None
        if not doc or (getattr(doc, "file_name", "") or "") != "mishka_backup.json":
            return False
        info = bot.get_file(doc.file_id)
        raw = bot.download_file(info.file_path)
        snap = json.loads(raw.decode("utf-8"))
        ok = _apply_backup_dict(snap, overwrite=False)
        if ok:
            print("restored backup from Telegram:", len(PLAYERS), "players")
        return ok
    except Exception as e:
        print("tg_restore_backup error:", e)
        return False


def _backup_loop():
    while True:
        time.sleep(5.0)
        tg_push_backup(force=False)


@bot.message_handler(commands=["clearlive"])
def cmd_clearlive(message):
    if message.from_user.id != ADMIN_ID:
        return
    with LOCK:
        LIVE_WINS.clear()
        save_json(LIVE_WINS_FILE, LIVE_WINS)
    tg_push_backup(force=True)
    bot.send_message(message.chat.id, "🧹 Лента LIVE очищена и сохранена в бэкап.")
@bot.message_handler(commands=["backup"])
def cmd_backup(message):
    if message.from_user.id != ADMIN_ID:
        return
    ok = tg_push_backup(force=True)
    bot.send_message(
        message.chat.id,
        f"✅ Снимок сохранён и закреплён ({len(PLAYERS)} игроков)." if ok else "⚠️ Нет данных или ошибка сохранения.",
    )


@bot.message_handler(commands=["restore"])
def cmd_restore(message):
    global _PENDING_RESTORE
    if message.from_user.id != ADMIN_ID:
        return
    if message.reply_to_message and getattr(message.reply_to_message, "document", None):
        doc = message.reply_to_message.document
        try:
            info = bot.get_file(doc.file_id)
            raw = bot.download_file(info.file_path)
            snap = json.loads(raw.decode("utf-8"))
            if _apply_backup_dict(snap, overwrite=True):
                tg_push_backup(force=True)
                bot.send_message(message.chat.id, f"✅ Восстановлено из файла: {len(PLAYERS)} игроков.")
                return
        except Exception as e:
            bot.send_message(message.chat.id, f"❌ Ошибка чтения файла: {e}")
            return
    _PENDING_RESTORE = True
    bot.send_message(
        message.chat.id,
        "📎 Отправь файл mishka_backup.json следующим сообщением (или ответь /restore на любой старый бэкап в чате).",
    )


def week_num():
    return time.strftime("%G-%V", time.gmtime(time.time() + 3 * 3600))


CRASH_SECRET_FILE = "/data/crash_secret.txt"
def _get_crash_secret():
    try:
        if os.path.exists(CRASH_SECRET_FILE):
            with open(CRASH_SECRET_FILE, "r", encoding="utf-8") as f:
                s = f.read().strip()
                if len(s) >= 16:
                    return s
        s = os.urandom(32).hex()
        os.makedirs("/data", exist_ok=True)
        with open(CRASH_SECRET_FILE, "w", encoding="utf-8") as f:
            f.write(s)
        return s
    except Exception:
        return BOT_TOKEN

CRASH_SECRET = _get_crash_secret()
def cr_hash(n):
    h = n & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 3266489917) & 0xFFFFFFFF
    h = (h ^ (h >> 16)) & 0xFFFFFFFF
    return h / 4294967296.0


CRASH_BANDS = [
    (120.0 / 1000.0, 1.01, 1.05),   # 12.0% — быстрый краш на старте
    (600.0 / 1000.0, 1.06, 1.50),   # 48.0% — до x1.50 (итого 60%)
    (800.0 / 1000.0, 1.51, 2.00),   # 20.0% — до x2.00 (итого 80%)
    (900.0 / 1000.0, 2.01, 3.00),   # 10.0% — средние x2–x3
    (955.0 / 1000.0, 3.01, 5.00),   #  5.5% — x3–x5
    (980.0 / 1000.0, 5.01, 8.00),   #  2.5% — x5–x8
    (992.0 / 1000.0, 8.01, 12.00),  #  1.2% — x8–x12
    (998.0 / 1000.0, 12.01, 18.00), #  0.6% — x12–x18
    (1.000,          18.01, 25.00), #  0.2% — редкий занос x18–x25
]

_CR_MULT_CACHE = {}

def cr_mult_of(idx):
    if idx in _CR_MULT_CACHE:
        return _CR_MULT_CACHE[idx]
    digest = hmac.new(CRASH_SECRET.encode(), f"round_v2:{idx}".encode(), hashlib.sha256).hexdigest()
    r = int(digest[:12], 16) / float(0x1000000000000)
    prev = 0.0
    res = 1.01
    for top, lo, hi in CRASH_BANDS:
        if r < top:
            cnt = int(round((hi - lo) * 100)) + 1
            f = (r - prev) / (top - prev) if top > prev else 0.0
            i = min(int(f * cnt), cnt - 1)
            res = round(lo + i * 0.01, 2)
            break
        prev = top
    if len(_CR_MULT_CACHE) > 500:
        _CR_MULT_CACHE.clear()
    _CR_MULT_CACHE[idx] = res
    return res

CRASH_SPEED_K = 0.085

def cr_mult_from_t(t):
    s = max(0.0, t) / 1000.0
    m = math.exp(CRASH_SPEED_K * s)
    if m >= 25.0:
        return 25.0
    return math.floor(m * 100) / 100.0

def cr_fly_ms(m):
    if m <= 1.01:
        return 350
    if m >= 25.0:
        return int(math.log(25.0) / CRASH_SPEED_K * 1000)
    return int(math.log(max(1.01, float(m))) / CRASH_SPEED_K * 1000)


def cr_rate_of(idx):
    return 0.0


def cr_round_dur(idx):
    return CRASH_BET_MS + cr_fly_ms(cr_mult_of(idx))


CRASH_ANCHOR = {"idx": None, "start": 0}


def cr_anchor(ms):
    if CRASH_ANCHOR["idx"] is not None and ms >= CRASH_ANCHOR["start"] - 2000:
        idx = CRASH_ANCHOR["idx"]
        start = CRASH_ANCHOR["start"]
    else:
        idx = int((ms - CRASH_EPOCH) / (CRASH_BET_MS + 20000))
        start = CRASH_EPOCH + idx * (CRASH_BET_MS + 20000)
    while start > ms:
        idx -= 1
        start -= cr_round_dur(idx)
    while ms >= start + cr_round_dur(idx):
        start += cr_round_dur(idx)
        idx += 1
    CRASH_ANCHOR["idx"] = idx
    CRASH_ANCHOR["start"] = start
    return idx, start


def cr_phase(ms):
    idx, start = cr_anchor(ms)
    off = ms - start
    fly = cr_fly_ms(cr_mult_of(idx))
    if off < CRASH_BET_MS:
        return idx, "bet", off, CRASH_BET_MS - off, idx
    return idx, "fly", off - CRASH_BET_MS, CRASH_BET_MS + fly - off, idx


def cr_mult_at(ms):
    idx, ph, t, left, _prev = cr_phase(ms)
    if ph == "bet":
        return 1.0
    m = min(cr_mult_of(idx), cr_mult_from_t(t))
    return min(cr_mult_of(idx), math.floor(m * 100) / 100.0)


def cr_auto_cross_ms(idx, auto):
    cap = cr_mult_of(idx)
    if auto is None or auto <= 1.01 or auto > cap:
        return None
    return cr_fly_ms(auto)


def cr_settle_auto(idx, ms):
    fed = []
    with LOCK:
        rd = CRASH_BETS.get(idx)
        if not rd:
            return
        _i, start = cr_anchor(ms)
        t_fly = (ms - start) - CRASH_BET_MS
        if t_fly < 0:
            return
        changed = False
        for uid, b in rd.items():
            if b.get("cash") is not None:
                continue
            auto = b.get("auto")
            if not auto:
                continue
            cross = cr_auto_cross_ms(idx, auto)
            if cross is None:
                continue
            if t_fly >= cross:
                mx = round(auto, 2)
                win = int(b["amt"] * mx)
                p = PLAYERS.get(uid)
                if p:
                    p["stars"] = int(p.get("stars", 0) or 0) + win
                    p["ts"] = time.time()
                b["cash"] = mx
                if mx >= 2.0:
                    qprog(uid, "crashx2", 1)
                if mx >= 1.30:
                    _pass_add_xp(uid, b["amt"] * 0.2)
                changed = True
                if win >= FEED_MIN_WIN:
                    fed.append((uid, b.get("name") or "Игрок", int(b["amt"]), mx, int(win)))
        if changed:
            save_players()
    for u, nm, amt, mx2, wn in fed:
        cap_x = f"×{cr_mult_of(idx):.2f}".replace(".", ",")
        feed_win("🚀 <b>Краш</b>", u, nm, amt, mx2, wn, img="crash",
                 meta={"auto": True, "crash_at": cap_x})
        push_live_win("stars", f"+{wn} ⭐", "⭐", u)


def crash_auto_loop():
    settled_lose = set()
    while True:
        try:
            ms = int(time.time() * 1000)
            idx, ph, t, left, _prev = cr_phase(ms)
            if ph == "fly":
                cr_settle_auto(idx, ms)
            for prev_idx in range(max(0, idx - 3), idx):
                if prev_idx not in settled_lose and prev_idx in CRASH_BETS:
                    settled_lose.add(prev_idx)
                    if len(settled_lose) > 80:
                        settled_lose.pop()
                    with LOCK:
                        rd = CRASH_BETS.get(prev_idx) or {}
                        for uid, b in rd.items():
                            if b.get("cash") is None and not b.get("xp_paid"):
                                b["xp_paid"] = True
                                _pass_add_xp(uid, b["amt"] * 0.15)
        except Exception:
            pass
        time.sleep(0.1)


def cr_state_response(user, ms):
    idx, ph, t, left, prev_idx = cr_phase(ms)
    _, start = cr_anchor(ms)
    if ph == "fly":
        cr_settle_auto(idx, ms)
        rate = cr_rate_of(idx)
        m = min(cr_mult_of(idx), cr_mult_from_t(t))
        phase = "fly"
    else:
        phase = "bet"
        m = 1.0
        rate = cr_rate_of(idx)
    sched = []
    s_idx, s_start = idx, start
    for _ in range(8):
        m2 = cr_mult_of(s_idx)
        fly2 = cr_fly_ms(m2)
        # Отдаём точный множитель ТОЛЬКО если раунд уже завершился!
        is_past = ms >= (s_start + CRASH_BET_MS + fly2)
        sched.append({
            "idx": s_idx,
            "start": s_start,
            "fly": fly2,
            "mult": m2 if is_past else 25.0
        })
        s_start += CRASH_BET_MS + fly2
        s_idx += 1
    with LOCK:
        rd = dict(CRASH_BETS.get(idx, {}))
        online = sum(1 for p in PLAYERS.values()
                     if time.time() - float(p.get("ts", 0) or 0) < ONLINE_SEC)
    bets = []
    for uid, b in rd.items():
        p = PLAYERS.get(uid) or {}
        shown_nm = "Стример" if p.get("hideNick") else (b.get("name") or "Игрок")
        bets.append({"uid": uid, "name": shown_nm,
                     "avatar": p.get("avatar") or "snow", "lvl": player_level(p),
                     "amt": b["amt"],
                     "cash": bool(b.get("cash")),
                     "mult": float(b["cash"]) if b.get("cash") else (m if ph == "fly" else 0.0)})
    my = None
    my_stars = None
    if user:
        uid = str(user.get("id", ""))
        b = rd.get(uid)
        if b:
            my = {"amt": b["amt"], "auto": b.get("auto"), "cash": bool(b.get("cash")),
                  "mult": float(b["cash"]) if b.get("cash") else (m if ph == "fly" else 0.0)}
        p = PLAYERS.get(uid)
        if p:
            my_stars = int(p.get("stars", 0) or 0)
    hist = [cr_mult_of(idx - 1 - k) for k in range(20) if idx - 1 - k >= 0]
    last_idx = idx - 1
    last_m = cr_mult_of(last_idx) if last_idx >= 0 else 1.01
    return {"ok": True, "now": ms, "idx": idx,
            "lastIdx": last_idx,
            "lastMult": last_m,
            "phase": phase, "t": t, "left": left,
            "mult": m, "rate": rate,
            "nextMs": left, "bets": bets, "me": my, "wallet": my_stars,
            "hist": hist, "online": online,
            "start": start, "schedule": sched}


def tw_safe(seed, floor):
    h = int(hashlib.sha256(f"{seed}:{floor}".encode()).hexdigest()[:12], 16)
    return h % 3


def tw_log(ev, uid, **kw):
    try:
        rec = {"t": time.time(), "ev": ev, "uid": uid}
        rec.update(kw)
        with open(TOWER_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception as e:
        print("tower log error:", e)


def tw_save_state():
    try:
        with LOCK:
            snap = {u: dict(g) for u, g in TOWER_GAMES.items()}
        save_json(TOWER_STATE_FILE, snap)
    except Exception as e:
        print("tw save error:", e)


def tw_load_state():
    snap = load_json(TOWER_STATE_FILE, {})
    now = time.time()
    with LOCK:
        for u, g in snap.items():
            if now - float(g.get("created", 0) or 0) > 900 or "path" not in g:
                p = PLAYERS.get(u)
                if p:
                    p["stars"] = int(p.get("stars", 0) or 0) + int(g.get("bet", 0) or 0)
                    tw_log("stale_refund", u, bet=g.get("bet"),
                           reason="restart" if "path" in g else "old_format")
                continue
            TOWER_GAMES[u] = g
    save_players()
    try:
        os.remove(TOWER_STATE_FILE)
    except Exception:
        pass


def player_level(p):
    return min(50, 1 + int(p.get("best", 0) or 0) // 300)


def ensure_season():
    global SEASON
    wk = week_num()
    with LOCK:
        if SEASON.get("num") == wk:
            return
        prev = SEASON.get("num", "")
        if prev:
            ranked = []
            for uid, p in PLAYERS.items():
                if p.get("seasonNum") == prev:
                    pts = int(p.get("seasonPts", 0) or 0)
                    if pts > 0:
                        ranked.append((uid, pts, p))
            ranked.sort(key=lambda x: x[1], reverse=True)
            if ranked:
                winner = ranked[0][2].get("name") or "игрок"
                for i, (uid, pts, p) in enumerate(ranked[:10]):
                    if i < len(SEASON_PRIZES):
                        p["stars"] = int(p.get("stars", 0) or 0) + SEASON_PRIZES[i]
                save_players()
                try:
                    bot.send_message(ADMIN_ID, f"🏆 Сезон {prev} завершён! Победитель: {winner}. Топ-10 получил звёзды.")
                except Exception:
                    pass
        SEASON = {"num": wk, "paid": True}
        for p in PLAYERS.values():
            p["seasonNum"] = wk
            p["seasonStart"] = int(p.get("best", 0) or 0)
            p["seasonPts"] = 0
        save_json(SEASON_FILE, SEASON)


def validate_init_data(init_data):
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        given_hash = pairs.pop("hash", None)
        if not given_hash:
            return None
        dcs = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calc = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
        if calc != given_hash:
            return None
        auth_ts = int(pairs.get("auth_date", 0) or 0)
        if auth_ts <= 0 or abs(time.time() - auth_ts) > 86400 * 7:
            return None
        return json.loads(pairs.get("user", "{}"))
    except Exception:
        return None


def display_name(p):
    if p is None:
        return "Игрок"
    if isinstance(p, dict):
        uname = p.get("username")
        fname = p.get("first_name")
    else:
        uname = getattr(p, "username", None)
        fname = getattr(p, "first_name", None)
    if uname:
        return "@" + uname
    return fname or "Игрок"


def esc(s):
    return html.escape(str(s or ""), quote=False)


def add_request(req):
    if not isinstance(req, dict):
        return None
    req["time"] = req.get("time") or int(time.time() * 1000)
    req["id"] = req.get("id") or f"{req.get('uid')}_{req['time']}"
    with LOCK:
        if any(r.get("id") == req["id"] for r in REQUESTS):
            return req["id"]
        REQUESTS.append(req)
        save_json(REQUESTS_FILE, REQUESTS)
    return req["id"]


def remove_request(rid):
    with LOCK:
        REQUESTS[:] = [r for r in REQUESTS if r.get("id") != rid]
        save_json(REQUESTS_FILE, REQUESTS)


def log_withdraw(uid, name, n):
    try:
        n = int(n or 0)
        if n <= 0:
            return
        with LOCK:
            WD_HISTORY.append({"uid": str(uid), "name": str(name or ""), "n": n, "t": int(time.time())})
            if len(WD_HISTORY) > 1000:
                WD_HISTORY[:] = WD_HISTORY[-1000:]
            save_json(WD_HISTORY_FILE, WD_HISTORY)
    except Exception as e:
        print("wd history error:", e)


def merge_user(user, data):
    uid = str(user.get("id", ""))
    if not uid:
        return None
    wk = week_num()
    with LOCK:
        old = PLAYERS.get(uid, {})
        prev_best = int(old.get("best", 0) or 0)
        best_new = max(prev_best, int(data.get("best", 0) or 0))
        if old.get("seasonNum") == wk:
            season_start = int(old.get("seasonStart", 0) or 0)
        else:
            season_start = best_new
        pts = max(0, best_new - season_start)
        av = data.get("avatar")
        avatar = av if av in AVATAR_IDS else (old.get("avatar") or "snow")
        stars = int(old.get("stars", 0) or 0)
        inv = list(old.get("inv", []) or [])
        skins = sorted(set(old.get("skins", []) or []) | set(data.get("skins", []) or []))
        rec = {
            "id": uid,
            "username": (user.get("username") or "").lstrip("@"),
            "name": user.get("first_name") or "Игрок",
            "stars": stars,
            "best": best_new,
            "_prevBest": prev_best,
            "inv": inv,
            "skins": skins,
            "currentSkin": old.get("currentSkin") or "bear",
            "avatar": avatar,
            "hideNick": bool(data["hideNick"]) if "hideNick" in data else bool(old.get("hideNick", False)),
            "hideBal": bool(data["hideBal"]) if "hideBal" in data else bool(old.get("hideBal", False)),
            "theme": data.get("theme") if data.get("theme") in VALID_THEMES else (old.get("theme") or "cosmos"),
            "boostUntil": int(old.get("boostUntil", 0) or 0),
            "passUntil": int(old.get("passUntil", 0) or 0),
            "passWeek": old.get("passWeek") or wk,
            "passXp": round(float(old.get("passXp", 0) or 0), 2),
            "passClaimFree": list(old.get("passClaimFree", []) or []),
            "passClaimRoyal": list(old.get("passClaimRoyal", []) or []),
            "refBy": old.get("refBy") or "",
            "refCount": int(old.get("refCount", 0) or 0),
            "refEarned": round(float(old.get("refEarned", 0) or 0), 2),
            "dailyDay": old.get("dailyDay") or "",
            "dailyStreak": int(old.get("dailyStreak", 0) or 0),
            "wheelDay": old.get("wheelDay") or "",
            "achDone": list(old.get("achDone", []) or []),
            "seasonNum": wk, "seasonStart": season_start, "seasonPts": pts,
            "ts": time.time(),
        }
        PLAYERS[uid] = rec
        save_players()
        out = dict(rec)
        return out


def grant_or_create(uid, kind, n):
    with LOCK:
        p = PLAYERS.get(uid)
        if not p:
            PLAYERS[uid] = {"id": uid, "username": "", "name": "Игрок",
                            "stars": 0, "best": 0, "inv": [], "skins": [],
                            "currentSkin": "bear", "avatar": "snow",
                            "boostUntil": 0, "passUntil": 0,
                            "seasonNum": week_num(), "seasonStart": 0, "seasonPts": 0, "ts": 0}
            p = PLAYERS[uid]
        if kind == "stars":
            p["stars"] = int(p.get("stars", 0) or 0) + n
        elif kind == "skin":
            if n not in (p.get("skins") or []):
                p.setdefault("skins", []).append(n)
        elif kind == "boost":
            base = int(p.get("boostUntil", 0) or 0)
            p["boostUntil"] = max(base, int(time.time() * 1000)) + n * 86400000
        elif kind == "pass":
            base = int(p.get("passUntil", 0) or 0)
            p["passUntil"] = max(base, int(time.time() * 1000)) + 30 * 86400000
        save_players()
        return True


def grant_to(uid, kind, n):
    with LOCK:
        p = PLAYERS.get(uid)
        if not p:
            return False
        if kind == "stars":
            p["stars"] = int(p.get("stars", 0) or 0) + n
        elif kind == "skin":
            if n not in (p.get("skins") or []):
                p.setdefault("skins", []).append(n)
        elif kind == "gift":
            if n not in (p.get("inv") or []):
                p.setdefault("inv", []).append(n)
        save_players()
        return True


def notify_admin(text):
    try:
        bot.send_message(ADMIN_ID, text, parse_mode="HTML")
    except Exception:
        pass


def notify_admin_request(req):
    try:
        name = esc(req.get("name") or "игрок")
        uid = str(req.get("uid") or "?")
        uname = (req.get("username") or "").strip()
        markup = InlineKeyboardMarkup()
        if uname:
            markup.add(InlineKeyboardButton(f"💬 Написать @{uname}", url=f"https://t.me/{uname}"))
        if req.get("type") == "stars":
            n = req.get("n", 0)
            markup.add(
                InlineKeyboardButton("✅ Отправил", callback_data=f"wd_ok_{uid}_{n}"),
                InlineKeyboardButton("❌ Отклонить", callback_data=f"wd_no_{uid}_{n}"))
            bot.send_message(ADMIN_ID,
                             f"💸💸💸 ВЫВОД ЗВЁЗД!\n\nИгрок: {name}\nID: <code>{uid}</code>\nСумма: {n} ⭐\n\n"
                             f"👉 Переведи игроку {n} звёзд и нажми «Отправил».",
                             parse_mode="HTML", reply_markup=markup)
        elif req.get("type") == "buy":
            gift = esc(req.get("gift", "?"))
            stars = req.get("n", 0)
            markup.add(InlineKeyboardButton("✅ Уведомление получено", callback_data=f"buy_ok_{uid}"))
            bot.send_message(ADMIN_ID,
                             f"🛒🛒🛒 ПОКУПКА ПОДАРКА!\n\nИгрок: {name}\nID: <code>{uid}</code>\n"
                             f"Подарок: {gift}\nСписано: {stars} ⭐\n\n"
                             f"👉 Отправь подарок игроку в Telegram и нажми «Уведомление получено».",
                             parse_mode="HTML", reply_markup=markup)
        else:
            gift = esc(req.get("gift", "?"))
            stars = req.get("stars", 0)
            markup.add(
                InlineKeyboardButton("🎁 Подарить автоматически", callback_data=f"gft_auto_{uid}"),
                InlineKeyboardButton("✅ Отправил", callback_data=f"gft_ok_{uid}"),
                InlineKeyboardButton("❌ Отклонить", callback_data=f"gft_no_{uid}"))
            bot.send_message(ADMIN_ID,
                             f"🔔🔔🔔 ЗАЯВКА НА ВЫВОД ПОДАРКА!\n\nИгрок: {name}\nID: <code>{uid}</code>\nПодарок: {gift} ({stars} ⭐)\n\n"
                             f"👉 Жми «Подарить автоматически», чтобы бот сам выдал подарок.",
                             parse_mode="HTML", reply_markup=markup)
    except Exception as e:
        print("notify_admin_request error:", e)


@bot.message_handler(commands=['setfeed'])
@bot.channel_post_handler(commands=['setfeed'])
def cmd_setfeed(message):
    try:
        is_channel = getattr(message.chat, "type", "") == "channel"
        from_admin = bool(message.from_user and message.from_user.id == ADMIN_ID)
        if not (is_channel or from_admin):
            return
        global WIN_FEED
        parts = (message.text or "").split(maxsplit=1)
        if from_admin and not is_channel and len(parts) == 2 and parts[1].strip():
            try:
                ch = bot.get_chat(parts[1].strip())
                WIN_FEED = {"id": ch.id, "title": ch.title or "канал"}
            except Exception as e:
                bot.send_message(message.chat.id,
                                 f"❌ Не нашёл канал {parts[1].strip()}: {e}\n"
                                 "Проверь, что бот добавлен в канал админом, и попробуй ещё раз.")
                return
        else:
            WIN_FEED = {"id": message.chat.id, "title": message.chat.title or "канал"}
        save_json(WIN_FEED_FILE, WIN_FEED)
        try:
            bot.send_message(int(WIN_FEED["id"]),
                             "✅ Канал подключён! Сюда в прямом эфире полетят выигрыши игроков 🧸")
        except Exception as e:
            bot.send_message(message.chat.id,
                             f"⚠️ Канал сохранён (id {WIN_FEED['id']}), но тест не прошёл: {e}\n"
                             "Добавь бота админом канала с правом «Публикация сообщений».")
        if not is_channel:
            bot.send_message(message.chat.id, "✅ Канал подключён!")
    except Exception as e:
        print("setfeed error:", e)


@bot.message_handler(commands=['data'])
def cmd_data(message):
    if message.from_user.id != ADMIN_ID:
        return
    now = time.time()
    online = sum(1 for p in PLAYERS.values() if now - float(p.get("ts", 0) or 0) < ONLINE_SEC)
    named = sum(1 for p in PLAYERS.values() if p.get("username"))
    txt = (f"📊 <b>Данные сервера</b>\n\n"
           f"Игроков всего: <b>{len(PLAYERS)}</b>\n"
           f"С юзернеймом: <b>{named}</b>\n"
           f"Онлайн (посл. {ONLINE_SEC // 60} мин): <b>{online}</b>\n"
           f"Заявок на вывод: <b>{len(REQUESTS)}</b>\n"
           f"Активных башен: <b>{len(TOWER_GAMES)}</b>\n"
           f"Раунд Арены: <b>{'идёт #' + str(ARENA['round']['id']) if ARENA.get('round') else 'нет'}</b>\n"
           f"Сезон: <b>{SEASON.get('num', '—')}</b>")
    bot.send_message(message.chat.id, txt, parse_mode="HTML")


@bot.message_handler(commands=['promocode'])
def cmd_promocode(message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) >= 3 and parts[1].lower() == "del":
        code = parts[2].upper()
        with LOCK:
            if code in PROMOS:
                PROMOS.pop(code, None)
                save_json(PROMOS_FILE, PROMOS)
                bot.send_message(message.chat.id, f"🗑 Промокод «{code}» удалён — больше не работает")
            else:
                bot.send_message(message.chat.id, f"Промокода «{code}» нет")
        return
    if len(parts) < 2:
        lines = []
        for c, p in PROMOS.items():
            left = max(0, int(p.get("uses", 0)) - len(p.get("used", []) or []))
            lines.append(f"«{c}» — {p.get('reward', 0)} ⭐, осталось {left}/{p.get('uses', 0)}")
        txt = "🎟 Промокоды:\n" + ("\n".join(lines) if lines else "пока нет")
        bot.send_message(message.chat.id, txt)
        return
    code = parts[1].upper()
    try:
        uses = int(parts[2]) if len(parts) > 2 else 10
    except Exception:
        uses = 10
    try:
        reward = int(parts[3]) if len(parts) > 3 else 50
    except Exception:
        reward = 50
    with LOCK:
        PROMOS[code] = {"uses": uses, "used": [], "reward": reward}
        save_json(PROMOS_FILE, PROMOS)
    bot.send_message(message.chat.id, f"✅ Промокод «{code}» создан: {uses} активаций по {reward} ⭐")


REF_JOIN_BONUS = 10
REF_NEWBIE_BONUS = 5
REF_PERCENT = 0.05

def _ref_reward_deposit(uid, stars_amount, friend_name):
    try:
        uid = str(uid)
        bonus = int(math.floor(int(stars_amount) * REF_PERCENT))
        if bonus < 1:
            return
        ref_id = ""
        with LOCK:
            p = PLAYERS.get(uid)
            ref_id = str(p.get("refBy") or "") if p else ""
            if not ref_id or ref_id == uid or ref_id not in PLAYERS:
                return
            inv = PLAYERS[ref_id]
            inv["stars"] = int(inv.get("stars", 0) or 0) + bonus
            inv["refEarned"] = round(float(inv.get("refEarned", 0) or 0) + bonus, 2)
            save_players()
        try:
            bot.send_message(
                int(ref_id),
                f"🎄 Твой реферал {esc(friend_name)} совершил оплату! К Новому 2027 году тебе начислено <b>+{bonus} ⭐</b> (5%).",
                parse_mode="HTML"
            )
        except Exception:
            pass
    except Exception as e:
        print("ref deposit error:", e)

@bot.message_handler(content_types=['successful_payment'])
def got_payment(message):
    payload = message.successful_payment.invoice_payload
    amount = message.successful_payment.total_amount
    uid = str(message.from_user.id)
    name = display_name(message.from_user)

    if payload.startswith("pay_"):
        item_id = payload.split('_', 1)[1]
        if item_id.startswith("boost"):
            days = {"boost1": 1, "boost2": 2, "boost3": 5}.get(item_id, 1)
            grant_or_create(uid, "boost", days)
            text = "✅ Оплата прошла: буст x3!\nОткрой игру — буст активируется автоматически:"
        elif item_id == "pass":
            grant_or_create(uid, "pass", 1)
            _ref_reward_deposit(uid, amount, name)
            text = "👑 Оплата прошла: Mishka Pass активирован!\nОткрой игру и забирай награды Королевской дорожки:"
        else:
            text = "✅ Оплата прошла!\nОткрой игру:"
        notify_admin(f"💰 ПОКУПКА! Игрок {esc(name)} купил {esc(item_id)}.")
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton(
            "🎮 Открыть игру",
            web_app=telebot.types.WebAppInfo(url=PUBLIC_URL)
        ))
        bot.send_message(message.chat.id, text, reply_markup=markup)
        return

    grant_or_create(uid, "stars", amount)
    _ref_reward_deposit(uid, amount, name)
    notify_admin(f"💰 ПОПОЛНЕНИЕ! Игрок {esc(name)} купил {amount} звёзд — начислено на сервере.")
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton(
        "🎮 Открыть игру",
        web_app=telebot.types.WebAppInfo(url=PUBLIC_URL)
    ))
    bot.send_message(message.chat.id,
                     f"✅ Оплата прошла! {amount} ⭐ уже зачислены.\n"
                     "Открой игру — звёзды будут на месте (перезайди, если она уже открыта):",
                     reply_markup=markup)


@bot.pre_checkout_query_handler(func=lambda q: True)
def pre_checkout(q):
    try:
        bot.answer_pre_checkout_query(q.id, ok=True)
    except Exception:
        pass


@bot.callback_query_handler(func=lambda c: c.data.startswith(("wd_ok_", "wd_no_", "gft_ok_", "gft_no_", "gft_auto_", "buy_ok_")))
def cb_requests(c):
    try:
        if not c.from_user or int(c.from_user.id) != ADMIN_ID:
            bot.answer_callback_query(c.id, "Нет доступа", show_alert=True)
            return
        d = c.data
        if d.startswith("buy_ok_"):
            parts = d.split("_")
            uid = parts[2]
            with LOCK:
                rids = [r["id"] for r in REQUESTS if r.get("uid") == uid and r.get("type") == "buy"]
            for rid in rids:
                with LOCK:
                    _breq = next((r for r in REQUESTS if r.get("id") == rid), None)
                if _breq:
                    log_withdraw(uid, _breq.get("name") or "", int(_breq.get("n", 0) or 0))
                remove_request(rid)
            try:
                bot.edit_message_text("🛒 Отмечено: уведомление о покупке получено.", c.message.chat.id, c.message.message_id)
            except Exception:
                pass
            bot.answer_callback_query(c.id)
            return
        if d.startswith("gft_auto_"):
            parts = d.split("_")
            uid = parts[2]
            with LOCK:
                rids = [r["id"] for r in REQUESTS if r.get("uid") == uid and r.get("type") == "gift"]
            for rid in rids:
                req = next((r for r in REQUESTS if r.get("id") == rid), None)
                if req:
                    gid = req.get("id_gift") or req.get("gid")
                    sent = send_real_gift(uid, gid) if gid else False
                    if not sent and gid:
                        grant_to(uid, "gift", gid)
                    msg_ok = "🎁 Подарок отправлен тебе!\nОт @MishkaRunGame_bot ❤️"
                    msg_no = "🎁 Подарок возвращён в инвентарь (не хватило звёзд на балансе бота)."
                    try:
                        bot.send_message(int(uid), msg_ok if sent else msg_no)
                    except Exception:
                        pass
                    log_withdraw(uid, req.get("name") or "", int(req.get("stars", 0) or 0))
                    remove_request(rid)
            try:
                bot.edit_message_text("🎁 Подарок выдан автоматически.", c.message.chat.id, c.message.message_id)
            except Exception:
                pass
            bot.answer_callback_query(c.id)
            return
        if d.startswith("wd_ok_") or d.startswith("wd_no_"):
            parts = d.split("_")
            uid, n = parts[2], int(parts[3])
            rid = None
            with LOCK:
                for r in REQUESTS:
                    if r.get("uid") == uid and r.get("type") == "stars" and int(r.get("n", 0)) == n:
                        rid = r["id"]
                        break
            if d.startswith("wd_ok_"):
                if rid:
                    with LOCK:
                        _wreq = next((r for r in REQUESTS if r.get("id") == rid), None)
                    if _wreq:
                        log_withdraw(uid, _wreq.get("name") or "", int(_wreq.get("n", 0) or 0))
                    remove_request(rid)
                try:
                    bot.send_message(int(uid), f"✅ Админ перевёл тебе {n} ⭐! Проверь баланс Telegram.")
                except Exception:
                    pass
                try:
                    bot.edit_message_text("✅ Отмечено: звёзды переведены.", c.message.chat.id, c.message.message_id)
                except Exception:
                    pass
            else:
                if rid:
                    remove_request(rid)
                grant_to(uid, "stars", n)
                try:
                    bot.send_message(int(uid), "❌ Твоя заявка на вывод отклонена админом — звёзды вернулись на баланс.")
                except Exception:
                    pass
                try:
                    bot.edit_message_text("❌ Заявка отклонена, звёзды возвращены.", c.message.chat.id, c.message.message_id)
                except Exception:
                    pass
        else:
            parts = d.split("_")
            uid = parts[2]
            with LOCK:
                rids = [r["id"] for r in REQUESTS if r.get("uid") == uid and r.get("type") not in ("stars", "buy")]
            for rid in rids:
                with LOCK:
                    _greq = next((r for r in REQUESTS if r.get("id") == rid), None)
                if _greq:
                    log_withdraw(uid, _greq.get("name") or "", int(_greq.get("stars", 0) or 0))
                remove_request(rid)
            if d.startswith("gft_ok_"):
                try:
                    bot.send_message(int(uid), "✅ Подарок отправлен! Проверь свои подарки в Telegram.")
                except Exception:
                    pass
                try:
                    bot.edit_message_text("✅ Отмечено: подарок выдан.", c.message.chat.id, c.message.message_id)
                except Exception:
                    pass
            else:
                try:
                    bot.send_message(int(uid), "❌ Твоя заявка на вывод отклонена админом.")
                except Exception:
                    pass
                try:
                    bot.edit_message_text("❌ Заявка отклонена.", c.message.chat.id, c.message.message_id)
                except Exception:
                    pass
        bot.answer_callback_query(c.id)
    except Exception as e:
        print("callback error:", e)
        try:
            bot.answer_callback_query(c.id)
        except Exception:
            pass


# ================= АРЕНА =================

def arena_round_new():
    ARENA["n"] += 1
    seed = f"arena:{int(time.time()*1000)}:{os.urandom(8).hex()}"
    ghash = hashlib.sha256(seed.encode()).hexdigest()
    return {"id": ARENA["n"], "seed": seed, "hash": ghash,
            "created": time.time(), "phase": "countdown",
            "started": None,
            "players": [], "finished": 0,
            "result": None}


def arena_draw(r):
    total = sum(pl["stake"] for pl in r["players"])
    if not r["players"] or total <= 0:
        r["phase"] = "finished"
        r["finished"] = time.time()
        r["result"] = None
        return
    h = int(hashlib.sha256(f"{r['seed']}:draw".encode()).hexdigest()[:12], 16) % total
    acc = 0
    winner = r["players"][0]
    for pl in r["players"]:
        acc += pl["stake"]
        if h < acc:
            winner = pl
            break
    win = int(total * (1 - ARENA_FEE))
    mx = round(win / max(1, winner["stake"]), 2)
    grant_to(winner["uid"], "stars", win)
    if len(r["players"]) >= 2:
        for pl in r["players"]:
            _pass_add_xp(pl["uid"], pl["stake"] * 0.2)
    r["phase"] = "finished"
    r["finished"] = time.time()
    win_shown = "Стример" if (PLAYERS.get(winner["uid"]) or {}).get("hideNick") else winner["name"]
    ARENA["last"] = {
        "id": r["id"],
        "name": win_shown,
        "avatar": winner["avatar"],
        "win": win,
        "mult": mx,
    }
    r["result"] = {"uid": winner["uid"], "name": win_shown,
                   "avatar": winner["avatar"], "mult": mx, "win": win,
                   "chance": round(100.0 * winner["stake"] / total, 2),
                   "hash": r["hash"], "seed": r["seed"],
                   "total": total,
                   "players": [{"name": "Стример" if (PLAYERS.get(pl["uid"]) or {}).get("hideNick") else pl["name"],
                                "uid": pl["uid"],
                                "avatar": pl.get("avatar") or "snow",
                                "stake": pl["stake"],
                                "chance": round(100.0 * pl["stake"] / total, 2)}
                               for pl in r["players"]]}
    feed_win("🏟 <b>Арена</b>", winner["uid"], winner["name"], int(winner["stake"]), float(mx), int(win),
             extra=f"🏦 Банк: {feed_money(total)} ⭐ · Игроков: {len(r['players'])}", img="arena",
             meta={"chance": round(100.0 * winner["stake"] / total, 1), "bank": total})
    push_live_win("stars", f"+{int(win)} ⭐", "⭐", winner["uid"])


def arena_loop():
    while True:
        try:
            with LOCK:
                r = ARENA.get("round")
                if r:
                    now = time.time()
                    if r["phase"] == "countdown":
                        if len(r["players"]) >= 2 and not r.get("started"):
                            r["started"] = now
                        if r.get("started") and now - r["started"] >= ARENA_WAIT:
                            arena_draw(r)
                    elif r["phase"] == "finished" and r["finished"] and now - r["finished"] >= ARENA_SHOW:
                        ARENA["round"] = None
        except Exception:
            pass
        time.sleep(0.1)


def arena_state(user):
    now = time.time()
    with LOCK:
        r = ARENA.get("round")
        uid = str(user.get("id", "")) if user else ""
        my = None
        rnd = None
        if r:
            total = sum(pl["stake"] for pl in r["players"])
            if r["phase"] == "countdown":
                if r.get("started"):
                    left = max(0, int(ARENA_WAIT - (now - r["started"])))
                else:
                    left = None
                phase = "countdown"
            else:
                left = max(0, int(ARENA_SHOW - (now - r["finished"])))
                phase = "finished"
            players = [
                {
                    "uid": pl["uid"],
                    "name": "Стример" if (PLAYERS.get(pl["uid"]) or {}).get("hideNick") else pl["name"],
                    "avatar": pl["avatar"],
                    "stake": pl["stake"],
                    "chance": round(100.0 * pl["stake"] / total, 2) if total else 0,
                }
                for pl in r["players"]
            ]
            for pl in players:
                if pl["uid"] == uid:
                    my = {"stake": pl["stake"], "chance": pl["chance"]}
            rnd = {"id": r["id"], "phase": phase, "left": left, "hash": r["hash"],
                   "players": players, "total": total,
                   "result": r["result"] if phase == "finished" else None,
                   "maxp": ARENA_MAXP}
        last = ARENA.get("last")
        p = PLAYERS.get(uid)
        return {"ok": True, "round": rnd, "last": last,
                "stars": int(p.get("stars", 0) or 0) if p else None}


# ================= API =================

class ApiHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 15

    def _reply(self, code, body, ctype="application/json; charset=utf-8"):
        ae = (self.headers.get("Accept-Encoding") or "").lower()
        use_gzip = "gzip" in ae and len(body) > 1024
        if use_gzip:
            import gzip
            body = gzip.compress(body, compresslevel=5)
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        if "text/html" in ctype:
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def do_OPTIONS(self):
        self._reply(204, b"")

    def do_GET(self):
        try:
            if self.path.startswith("/api/leaderboard"):
                ensure_season()
                now = time.time()
                with LOCK:
                    players = [dict(p) for p in PLAYERS.values()]
                online = sum(1 for p in players if now - float(p.get("ts", 0) or 0) < ONLINE_SEC)
                players.sort(key=lambda p: (int(p.get("best", 0) or 0), int(p.get("stars", 0) or 0)), reverse=True)
                top = [
                    {
                        "id": p["id"],
                        "name": "Стример" if p.get("hideNick") else (("@" + p["username"]) if p.get("username") else (p.get("name") or "Игрок")),
                        "best": int(p.get("best", 0) or 0),
                        "wallet": None if p.get("hideBal") else int(p.get("stars", 0) or 0),
                        "hideNick": bool(p.get("hideNick", False)),
                        "hideBal": bool(p.get("hideBal", False)),
                        "avatar": p.get("avatar") or "snow",
                        "lvl": player_level(p),
                        "online": (now - float(p.get("ts", 0) or 0)) < ONLINE_SEC,
                    }
                    for p in players[:50]
                ]
                self._reply(
                    200,
                    json.dumps({"ok": True, "online": online, "total": len(players), "top": top}, ensure_ascii=False).encode("utf-8"),
                )
            elif self.path.startswith("/api/live_wins"):
                with LOCK:
                    items = list(LIVE_WINS[-20:])
                self._reply(200, json.dumps({"ok": True, "items": items}, ensure_ascii=False).encode("utf-8"))
            elif self.path.startswith("/api/giftanim"):
                try:
                    q_str = self.path.split("?", 1)[1] if "?" in self.path else ""
                    gid = dict(parse_qsl(q_str)).get("g", "")
                except Exception:
                    gid = ""
                anim_bytes = get_gift_anim_bytes(gid)
                if not anim_bytes:
                    self._reply(404, b'{"ok": false, "error": "not_found"}')
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(anim_bytes)))
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    self.wfile.write(anim_bytes)
                except Exception:
                    pass
                return
            elif self.path.startswith("/api/requests"):
                with LOCK:
                    lst = list(REQUESTS)
                self._reply(200, json.dumps({"ok": True, "list": lst}, ensure_ascii=False).encode("utf-8"))
            else:
                html_path = getattr(ApiHandler, "_cached_html_path", "")
                if html_path and os.path.isfile(html_path):
                    mt = os.path.getmtime(html_path)
                    if mt != getattr(ApiHandler, "_cached_html_mtime", 0):
                        with open(html_path, "rb") as f:
                            ApiHandler._cached_html = f.read()
                        ApiHandler._cached_html_mtime = mt
                if not hasattr(ApiHandler, "_cached_html"):
                    base = os.path.dirname(os.path.abspath(__file__))
                    roots = []
                    for r in (base, os.getcwd(), "/app", os.path.dirname(base), "/data"):
                        if r and os.path.isdir(r) and r not in roots:
                            roots.append(r)
                    found = None
                    for r in roots:
                        for dirpath, dirnames, filenames in os.walk(r):
                            if dirpath[len(r):].count(os.sep) > 3:
                                dirnames[:] = []
                                continue
                            for fn in filenames:
                                if fn.lower() in ("index.html", "index.html.txt"):
                                    found = os.path.join(dirpath, fn)
                                    break
                            if found:
                                break
                        if found:
                            break
                    if found:
                        ApiHandler._cached_html_path = found
                        ApiHandler._cached_html_mtime = os.path.getmtime(found)
                        with open(found, "rb") as f:
                            ApiHandler._cached_html = f.read()
                html_bytes = getattr(ApiHandler, "_cached_html", None)
                if html_bytes:
                    self._reply(200, html_bytes, "text/html; charset=utf-8")
                else:
                    self._reply(404, b"index.html not found", "text/plain")
        except Exception as e:
            print("GET error:", e)
            self._reply(500, b'{"ok": false}')



    def do_POST(self):
        try:
            length = min(int(self.headers.get("Content-Length", 0) or 0), 1024 * 1024)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                data = json.loads(raw)
            except Exception:
                data = {}

            if self.path.startswith("/api/requests/done"):
                user = validate_init_data(data.get("initData", ""))
                if not user or int(user.get("id", 0)) != ADMIN_ID:
                    self._reply(403, b'{"ok": false, "error": "forbidden"}')
                    return
                rid = data.get("id")
                cancel = bool(data.get("cancel"))
                mode = data.get("mode") or ""
                req = None
                with LOCK:
                    req = next((r for r in REQUESTS if r.get("id") == rid), None)
                uid = str(req.get("uid") or "") if req else ""
                if req and mode == "auto" and req.get("type") != "stars":
                    gid = req.get("id_gift") or req.get("gid")
                    sent = send_real_gift(uid, gid) if gid else False
                    if not sent and gid:
                        grant_to(uid, "gift", gid)
                    msg_ok = "🎁 Подарок отправлен тебе!\nОт @MishkaRunGame_bot ❤️"
                    msg_no = "🎁 Подарок возвращён в инвентарь (не хватило звёзд на балансе бота)."
                    try:
                        bot.send_message(int(uid), msg_ok if sent else msg_no)
                    except Exception:
                        pass
                    log_withdraw(uid, req.get("name") or "", int(req.get("stars", 0) or 0) or int(req.get("n", 0) or 0))
                    remove_request(rid)
                    notify_admin(f"🎁 Автоподарок выдан: {esc(req.get('name'))} — {_gift_display_name(gid)}")
                    self._reply(200, b'{"ok": true}')
                    return
                if req and cancel:
                    uid = str(req.get("uid") or "")
                    remove_request(rid)
                    if req.get("type") == "stars":
                        grant_to(uid, "stars", int(req.get("n", 0) or 0))
                        try:
                            bot.send_message(int(uid), "❌ Заявка на вывод отклонена — звёзды вернулись на баланс.")
                        except Exception:
                            pass
                    elif req.get("type") == "gift":
                        gid = req.get("id_gift") or req.get("gid")
                        if gid:
                            grant_to(uid, "gift", gid)
                        try:
                            bot.send_message(int(uid), "❌ Заявка отклонена — подарок вернулся в инвентарь. Открой игру заново.")
                        except Exception:
                            pass
                    elif req.get("type") == "buy":
                        grant_to(uid, "stars", int(req.get("n", 0) or 0))
                        try:
                            bot.send_message(int(uid), f"❌ Заявка отклонена — {req.get('n', 0)} ⭐ возвращены. Открой игру заново.")
                        except Exception:
                            pass
                    notify_admin(f"❌ Заявка отклонена в приложении (игрок {esc(req.get('name'))})")
                elif req:
                    if req.get("type") == "stars":
                        log_withdraw(str(req.get("uid") or ""), req.get("name") or "", int(req.get("n", 0) or 0))
                    elif req.get("type") in ("gift", "buy"):
                        amt = int(req.get("stars", 0) or 0) or int(req.get("n", 0) or 0)
                        log_withdraw(str(req.get("uid") or ""), req.get("name") or "", amt)
                    remove_request(rid)
                    uid = str(req.get("uid") or "")
                    if req.get("type") in ("buy", "gift"):
                        try:
                            bot.send_message(int(uid), "✅ Подарок отправлен админом! Проверь чат с ботом.")
                        except Exception:
                            pass
                self._reply(200, b'{"ok": true}')

            elif self.path.startswith("/api/sync"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                uname = (user.get("username") or "").lstrip("@")
                if uname:
                    with LOCK:
                        p = PLAYERS.get(uid)
                        if p and p.get("username") != uname:
                            p["username"] = uname
                            save_players()
                        changed = False
                        for r in REQUESTS:
                            if r.get("uid") == uid and r.get("username") != uname:
                                r["username"] = uname
                                changed = True
                        if changed:
                            save_json(REQUESTS_FILE, REQUESTS)
                rec = merge_user(user, data)
                if not rec:
                    self._reply(400, b'{"ok": false, "error": "bad user"}')
                    return
                if int(data.get("runDone", 0) or 0) > 0 or int(data.get("best", 0) or 0) > 0:
                    qprog(uid, "run", 1)
                if int(data.get("best", 0) or 0) > 0:
                    qprog(uid, "runbest", int(data.get("best", 0) or 0), mode="max")
                old_best = int(rec.get("_prevBest", rec.get("best", 0)) or 0)
                if int(data.get("best", 0) or 0) > old_best and int(data.get("best", 0) or 0) >= 200:
                    _pass_add_xp(uid, 1.0)
                lvl = player_level(rec)
                now = time.time()
                with LOCK:
                    online = sum(1 for p in PLAYERS.values()
                                 if now - float(p.get("ts", 0) or 0) < ONLINE_SEC)
                tg = TOWER_GAMES.get(uid)
                tower_active = None
                if tg:
                    tower_active = {"id": uid, "bet": tg["bet"], "floor": tg["floor"],
                                    "hash": tg["hash"]}
                payload = {"ok": True,
                           "you": {"id": rec["id"], "name": rec["name"], "stars": rec["stars"],
                                   "best": rec["best"], "inv": rec.get("inv", []),
                                   "skins": rec.get("skins", []), "currentSkin": rec.get("currentSkin"),
                                   "avatar": rec.get("avatar") or "snow",
                                   "boostUntil": rec.get("boostUntil", 0), "level": lvl,
                                   "passXp": rec.get("passXp", 0),
                                   "seasonPts": rec.get("seasonPts", 0)},
                                   "towerActive": tower_active,
                           "grant": [],
                           "online": online, "total": len(PLAYERS),
                           "week": SEASON.get("num", "")}
                self._reply(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"))

            elif self.path.startswith("/api/promo"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                code = str(data.get("code", "")).strip().upper()
                reward = 0
                err = None
                if not code:
                    err = "nocode"
                else:
                    with LOCK:
                        pr = PROMOS.get(code)
                        if not pr:
                            err = "nocode"
                        else:
                            used = pr.setdefault("used", [])
                            if uid in used:
                                err = "used"
                            elif len(used) >= int(pr.get("uses", 0)):
                                err = "max"
                            else:
                                used.append(uid)
                                save_json(PROMOS_FILE, PROMOS)
                                reward = int(pr.get("reward", 0))
                if err:
                    self._reply(200, json.dumps({"ok": False, "error": err}).encode("utf-8"))
                    return
                grant_to(uid, "stars", reward)
                try:
                    bot.send_message(int(uid), f"🎄 Новогодний промокод {code} активирован! +{reward} ⭐ уже на балансе — с наступающим 2027!")
                except Exception:
                    pass
                notify_admin(f"🎟 Промокод {code}: {esc(display_name(user))} (@{(user.get('username') or '').lstrip('@')}, ID {uid}) → +{reward} ⭐")
                self._reply(200, json.dumps({"ok": True, "reward": reward}).encode("utf-8"))

            elif self.path.startswith("/api/buygift"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                gid = str(data.get("gift") or "")
                if gid.startswith("tg_"):
                    mlist = refresh_gift_market()
                    mg = next((x for x in mlist if x["id"] == gid[3:]), None)
                    if not mg:
                        self._reply(200, b'{"ok": false, "error": "nogift"}')
                        return
                    if mg.get("total") and mg.get("left") is not None and mg["left"] <= 0:
                        self._reply(200, b'{"ok": false, "error": "soldout"}')
                        return
                    price = int(mg["price"])
                    with LOCK:
                        me = PLAYERS.get(uid)
                        if not me:
                            self._reply(200, b'{"ok": false, "error": "nouser"}')
                            return
                        if int(me.get("stars", 0) or 0) < price:
                            self._reply(200, b'{"ok": false, "error": "stars"}')
                            return
                        me["stars"] = int(me.get("stars", 0) or 0) - price
                        me["ts"] = time.time()
                        save_players()
                        stars = me["stars"]
                    sent = send_real_gift(uid, mg["id"])
                    if sent:
                        try:
                            bot.send_message(int(uid), "🎁 Настоящий подарок Telegram отправлен тебе!\nПроверь чат с ботом ❤️")
                        except Exception:
                            pass
                        notify_admin(f"🎁 Реальный подарок отправлен: {esc(user.get('username') or uid)} — {_gift_display_name(mg['id'])} ({mg['tg']} ⭐ в TG, продан за {price} ⭐)")
                    else:
                        req = {"uid": uid, "type": "buy",
                               "gift": f"{_gift_display_name(mg['id'])} ({mg['tg']} ⭐)",
                               "n": price, "name": display_name(user),
                               "username": (user.get("username") or "").lstrip("@")}
                        add_request(req)
                        notify_admin_request(req)
                    self._reply(200, json.dumps({"ok": True, "stars": stars, "sent": sent}).encode("utf-8"))
                    return
                g = GIFT_CATALOG.get(gid)
                if not g:
                    self._reply(200, b'{"ok": false, "error": "nogift"}')
                    return
                price = int(g["price"])
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if int(me.get("stars", 0) or 0) < price:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) - price
                    if gid not in (me.get("inv") or []):
                        me.setdefault("inv", []).append(gid)
                    me["ts"] = time.time()
                    save_players()
                    stars = me["stars"]
                self._reply(200, json.dumps({"ok": True, "stars": stars}).encode("utf-8"))

            
            elif self.path.startswith("/api/gifts"):
                lst = refresh_gift_market()
                self._reply(200, json.dumps({"ok": True, "gifts": lst}, ensure_ascii=False).encode("utf-8"))


            elif self.path.startswith("/api/giftanim"):
                try:
                    q_str = self.path.split("?", 1)[1] if "?" in self.path else ""
                    gid = dict(parse_qsl(q_str)).get("g", "")
                except Exception:
                    gid = ""
                anim_bytes = get_gift_anim_bytes(gid)
                if not anim_bytes:
                    self._reply(404, b'{"ok": false, "error": "not_found"}')
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "public, max-age=86400")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(anim_bytes)))
                self.send_header("Connection", "close")
                self.end_headers()
                try:
                    self.wfile.write(anim_bytes)
                except Exception:
                    pass
                return

            elif self.path.startswith("/api/giftimg"):
                try:
                    u = dict(parse_qsl(self.path.split("?", 1)[1])).get("u", "")
                except Exception:
                    u = ""
                if not u or len(u) > 80 or not u.endswith(".webp") or not u[:-5].isalnum():
                    self._reply(404, b'{"ok": false}')
                    return
                p = os.path.join(GIFT_IMG_DIR, u)
                if not os.path.exists(p):
                    self._reply(404, b'{"ok": false}')
                    return
                try:
                    with open(p, "rb") as f:
                        data = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/webp")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "public, max-age=86400")
                    self.end_headers()
                    self.wfile.write(data)
                except Exception:
                    pass

            elif self.path.startswith("/api/request"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                req = data.get("req") or {}
                req["uid"] = str(user.get("id", "")) or str(req.get("uid", ""))
                req["username"] = (user.get("username") or "").lstrip("@")
                req["name"] = display_name(user)
                if req.get("type") == "gift":
                    gid = str(req.get("id") or "")
                    uid = str(user.get("id", ""))
                    with LOCK:
                        me = PLAYERS.get(uid)
                        inv = me.get("inv", []) if me else []
                        if not me or not gid or gid not in inv:
                            self._reply(200, b'{"ok": false, "error": "nogift"}')
                            return
                        inv.remove(gid)
                        save_players(immediate=True)
                    req["id_gift"] = gid
                if req.get("type") == "stars":
                    try:
                        n = int(req.get("n", 0) or 0)
                    except Exception:
                        n = 0
                    if n < WD_MIN or n > WD_MAX:
                        self._reply(200, json.dumps({"ok": False, "error": "range"}).encode("utf-8"))
                        return
                    uid = str(user.get("id", ""))
                    with LOCK:
                        me = PLAYERS.get(uid)
                        if not me or int(me.get("stars", 0) or 0) < n:
                            self._reply(200, json.dumps({"ok": False, "error": "stars"}).encode("utf-8"))
                            return
                        me["stars"] = int(me.get("stars", 0) or 0) - n
                        me["ts"] = time.time()
                        save_players()
                    add_request(req)
                    notify_admin_request(req)
                    self._reply(200, json.dumps({"ok": True}).encode("utf-8"))
                    return
                rid = add_request(req)
                if rid:
                    notify_admin_request(req)
                self._reply(200, json.dumps({"ok": True, "id": rid}, ensure_ascii=False).encode("utf-8"))

            elif self.path.startswith("/api/tower/start"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                try:
                    bet = int(data.get("bet") or 0)
                except Exception:
                    bet = 0
                if bet < TOWER_BET_MIN or bet > TOWER_BET_MAX:
                    self._reply(200, b'{"ok": false, "error": "range"}')
                    return
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    stale = TOWER_GAMES.get(uid)
                    if stale and time.time() - stale.get("created", 0) > 900:
                        me["stars"] = int(me.get("stars", 0) or 0) + int(stale.get("bet", 0) or 0)
                        TOWER_GAMES.pop(uid, None)
                        save_players()
                        tw_log("stale_refund", uid, bet=stale.get("bet"), reason="timeout")
                    if uid in TOWER_GAMES:
                        self._reply(200, b'{"ok": false, "error": "busy"}')
                        return
                    if int(me.get("stars", 0) or 0) < bet:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) - bet
                    me["ts"] = time.time()
                    save_players()
                    stars = me["stars"]
                    seed = f"{uid}:{int(time.time() * 1000)}:{os.urandom(8).hex()}"
                    ghash = hashlib.sha256(seed.encode()).hexdigest()
                    TOWER_GAMES[uid] = {"bet": bet, "seed": seed, "hash": ghash,
                                        "floor": 0, "path": [], "created": time.time()}
                tw_save_state()
                tw_log("start", uid, bet=bet, hash=ghash)
                self._reply(200, json.dumps({"ok": True, "stars": stars,
                                             "game": {"bet": bet, "floor": 0, "hash": ghash}}).encode("utf-8"))

            elif self.path.startswith("/api/tower/pick"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                try:
                    door = int(data.get("door", -1))
                except Exception:
                    door = -1
                with LOCK:
                    g = TOWER_GAMES.get(uid)
                    if not g:
                        self._reply(200, b'{"ok": false, "error": "nogame"}')
                        return
                    if door < 0 or door > 2:
                        self._reply(200, b'{"ok": false, "error": "bad"}')
                        return
                    floor = int(g["floor"])
                    if floor >= TOWER_FLOORS:
                        self._reply(200, b'{"ok": false, "error": "top"}')
                        return
                    me = PLAYERS.get(uid)
                    if me:
                        me["ts"] = time.time()
                        save_players()
                    if door != tw_safe(g["seed"], floor):
                        seed, ghash, tbet = g["seed"], g["hash"], g["bet"]
                        safe = tw_safe(g["seed"], floor)
                        tfloor = floor
                        TOWER_GAMES.pop(uid, None)
                        tw_save_state()
                        tw_log("boom", uid, bet=tbet, floor=tfloor, door=door, seed=seed)
                        self._reply(200, json.dumps({"ok": True, "boom": True, "safe": safe,
                                                     "floor": tfloor, "bet": tbet,
                                                     "seed": seed, "hash": ghash}).encode("utf-8"))
                        return
                    floor += 1
                    g["floor"] = floor
                    g.setdefault("path", []).append(door)
                    mult = TOWER_MULTS[floor - 1]
                    tw_save_state()
                    tw_log("pick", uid, door=door, floor=floor, mult=mult)
                    if floor >= TOWER_FLOORS:
                        win = int(g["bet"] * mult)
                        seed, ghash, tbet = g["seed"], g["hash"], g["bet"]
                        me = PLAYERS.get(uid)
                        if me:
                            me["stars"] = int(me.get("stars", 0) or 0) + win
                            me["ts"] = time.time()
                            save_players()
                            stars = me["stars"]
                        else:
                            stars = None
                        qprog(uid, "tower", 1)
                        _pass_add_xp(uid, tbet * 0.5)
                        TOWER_GAMES.pop(uid, None)
                        tw_save_state()
                        tw_log("top", uid, bet=tbet, mult=mult, win=win, seed=seed)
                        feed_win("🏰 <b>Башня</b>", uid, (me.get("name") if me else None) or "Игрок",
                                 int(tbet), float(mult), int(win),
                                 extra="👑 <b>ДЖЕКПОТ!</b> Все 9 этажей пройдены", img="tower")
                        push_live_win("stars", f"+{int(win)} ⭐", "⭐", uid)
                        self._reply(200, json.dumps({"ok": True, "top": True, "mult": mult, "win": win,
                                                     "stars": stars, "seed": seed, "hash": ghash}).encode("utf-8"))
                        return
                    self._reply(200, json.dumps({"ok": True, "floor": floor, "mult": mult}).encode("utf-8"))

            elif self.path.startswith("/api/tower/cashout"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    g = TOWER_GAMES.get(uid)
                    if not g:
                        self._reply(200, b'{"ok": false, "error": "nogame"}')
                        return
                    if int(g["floor"]) < 1:
                        self._reply(200, b'{"ok": false, "error": "nopick"}')
                        return
                    mult = TOWER_MULTS[int(g["floor"]) - 1]
                    win = int(g["bet"] * mult)
                    seed, ghash, tbet = g["seed"], g["hash"], g["bet"]
                    tfloor = int(g["floor"])
                    me = PLAYERS.get(uid)
                    if not me:
                        TOWER_GAMES.pop(uid, None)
                        tw_save_state()
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) + win
                    me["ts"] = time.time()
                    pname = me.get("name") or "Игрок"
                    save_players()
                    stars = me["stars"]
                    qprog(uid, "tower", 1)
                    _pass_add_xp(uid, min(tbet * 0.5, tbet * 0.12 * tfloor))
                    TOWER_GAMES.pop(uid, None)
                    tw_save_state()
                    tw_log("cashout", uid, bet=tbet, floor=tfloor, mult=mult, win=win, seed=seed)
                if win >= FEED_MIN_WIN:
                    threading.Thread(
                        target=feed_win,
                        args=("🏰 <b>Башня</b>", uid, pname, int(tbet), float(mult), int(win)),
                        kwargs={"extra": f"📍 Этаж {tfloor}/9", "img": "tower", "meta": {"floor_txt": f"Этаж {tfloor} из 9"}},
                        daemon=True
                    ).start()
                    push_live_win("stars", f"+{int(win)} ⭐", "⭐", uid)
                self._reply(200, json.dumps({"ok": True, "win": win, "mult": mult,
                                             "stars": stars, "seed": seed, "hash": ghash}).encode("utf-8"))

            elif self.path.startswith("/api/tower/state"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    g = TOWER_GAMES.get(uid)
                    if not g:
                        self._reply(200, b'{"ok": false, "game": false}')
                        return
                    out = {"ok": True, "game": {"bet": g["bet"], "floor": g["floor"],
                                                "hash": g["hash"], "path": g.get("path", [])}}
                self._reply(200, json.dumps(out).encode("utf-8"))

            elif self.path.startswith("/api/arena/state"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                if user:
                    _uid = str(user.get("id", ""))
                    with LOCK:
                        _p = PLAYERS.get(_uid)
                        if _p:
                            _p["ts"] = time.time()
                self._reply(200, json.dumps(arena_state(user), ensure_ascii=False).encode("utf-8"))

            elif self.path.startswith("/api/arena/bet"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                try:
                    stake = int(data.get("stake") or 0)
                except Exception:
                    stake = 0
                if stake < ARENA_MIN or stake > ARENA_MAX:
                    self._reply(200, b'{"ok": false, "error": "range"}')
                    return
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if int(me.get("stars", 0) or 0) < stake:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    r = ARENA.get("round")
                    if r and r["phase"] != "countdown":
                        self._reply(200, b'{"ok": false, "error": "closed"}')
                        return
                    if r and any(pl["uid"] == uid for pl in r["players"]):
                        self._reply(200, b'{"ok": false, "error": "already"}')
                        return
                    if r and len(r["players"]) >= ARENA_MAXP:
                        self._reply(200, b'{"ok": false, "error": "full"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) - stake
                    me["ts"] = time.time()
                    save_players()
                    stars = me["stars"]
                    if not r:
                        r = arena_round_new()
                        ARENA["round"] = r
                    qprog(uid, "arena", 1)
                    r["players"].append({"uid": uid, "name": display_name(user),
                                         "avatar": me.get("avatar") or "snow", "lvl": player_level(me), "stake": stake})
                self._reply(200, json.dumps({"ok": True, "stars": stars}).encode("utf-8"))

            elif self.path.startswith("/api/arena/cancel"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    r = ARENA.get("round")
                    if not r or r["phase"] != "countdown":
                        self._reply(200, b'{"ok": false, "error": "closed"}')
                        return
                    pl = next((x for x in r["players"] if x["uid"] == uid), None)
                    if not pl:
                        self._reply(200, b'{"ok": false, "error": "nobet"}')
                        return
                    r["players"].remove(pl)
                    me = PLAYERS.get(uid)
                    if me:
                        me["stars"] = int(me.get("stars", 0) or 0) + pl["stake"]
                        save_players()
                    if not r["players"]:
                        ARENA["round"] = None
                self._reply(200, b'{"ok": true}')

            elif self.path.startswith("/api/case/open"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                tier = str(data.get("tier") or "basic")
                price = CASE_PRICES.get(tier)
                if not price:
                    self._reply(200, b'{"ok": false, "error": "tier"}')
                    return
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if int(me.get("stars", 0) or 0) < price:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) - price
                    win = _case_roll(tier)
                    if win:
                        me["stars"] = int(me.get("stars", 0) or 0) + win
                    me["ts"] = time.time()
                    save_players()
                    stars = me["stars"]
                qprog(uid, "case", 1)
                _pass_add_xp(uid, price * 0.2)
                if win >= FEED_MIN_WIN:
                    t_names = {"basic": "Обычный", "rare": "Редкий", "legend": "Легендарный"}
                    feed_win("📦 <b>Кейс</b>", uid, display_name(user), int(price),
                             round(win / max(1, price), 2), int(win),
                             extra="👑 <b>ДЖЕКПОТ!</b>" if win >= 500 else "", img="case",
                             meta={"tier_name": t_names.get(tier, tier)})
                strip = []
                table = CASE_PRIZE_TABLE[tier]
                for _ in range(36):
                    r_s = random.random()
                    acc_s = 0.0
                    val_s = 0
                    for w_s, v_s in table:
                        acc_s += w_s
                        if r_s <= acc_s:
                            val_s = v_s
                            break
                    strip.append(val_s)
                strip[28] = win
                if win > 0:
                    push_live_win("stars", f"+{win} ⭐", "⭐", uid)
                self._reply(200, json.dumps({
                    "ok": True,
                    "win": win,
                    "stars": stars,
                    "strip": strip,
                    "winIdx": 28,
                    "odds": [{"v": v, "p": round(w * 100, 2)} for w, v in table],
                }).encode("utf-8"))
            elif self.path.startswith("/api/upgrade/roll"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                try:
                    stake = int(data.get("stake") or 0)
                except Exception:
                    stake = 0
                gid = str(data.get("gift_id") or "")
                g = UPGRADE_GIFTS.get(gid)
                if not g:
                    self._reply(200, b'{"ok": false, "error": "gift"}')
                    return
                if stake < UPG_MIN or stake > UPG_MAX:
                    self._reply(200, b'{"ok": false, "error": "range"}')
                    return
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if int(me.get("stars", 0) or 0) < stake:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    chance = min(0.95, max(0.01, (stake / float(g["price"])) * UPG_EDGE))
                    seed = os.urandom(8).hex()
                    roll = int(hashlib.sha256(f"{uid}:{time.time_ns()}:{seed}".encode()).hexdigest()[:12], 16) % 1000000 / 1000000.0
                    win = roll < chance
                    me["stars"] = int(me.get("stars", 0) or 0) - stake
                    if win:
                        me.setdefault("inv", []).append(gid)
                    me["ts"] = time.time()
                    save_players()
                    stars = me["stars"]
                    ghash = hashlib.sha256(seed.encode()).hexdigest()
                    _pass_add_xp(uid, stake * 0.2)
                if win:
                    push_live_win("gift", g["name"], g["emoji"], uid)
                    threading.Timer(
                        7.2,
                        feed_win,
                        args=("⬆️ <b>Апгрейд</b>", uid, display_name(user), int(stake),
                              round(g["price"] / stake, 2), int(g["price"])),
                        kwargs={"extra": f"🎁 Подарок: <b>{esc(g['name'])}</b>", "img": "upgrade",
                                "meta": {"chance": round(chance * 100, 1)}}
                    ).start()
                self._reply(200, json.dumps({"ok": True, "win": win,
                                             "chance": round(chance * 100, 2),
                                             "mult": round(g["price"] / stake, 2),
                                             "gift": {"id": gid, "name": g["name"],
                                                      "emoji": g["emoji"], "price": g["price"]},
                                             "stars": stars, "seed": seed, "hash": ghash},
                                            ensure_ascii=False).encode("utf-8"))
            elif self.path.startswith("/api/inv/sell"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                gid = str(data.get("gift_id") or "")
                with LOCK:
                    me = PLAYERS.get(uid)
                    inv = me.get("inv", []) if me else []
                    if not me or not gid or gid not in inv:
                        self._reply(200, b'{"ok": false, "error": "nogift"}')
                        return
                    price = 0
                    if gid in UPGRADE_GIFTS:
                        price = int(UPGRADE_GIFTS[gid]["price"])
                    elif gid in GIFT_CATALOG:
                        price = int(GIFT_CATALOG[gid]["price"])
                    else:
                        mlist = refresh_gift_market()
                        mg = next((x for x in mlist if x["id"] == gid or "tg_" + x["id"] == gid), None)
                        if mg:
                            price = int(mg["price"])
                    if price <= 0:
                        self._reply(200, b'{"ok": false, "error": "noprice"}')
                        return
                    inv.remove(gid)
                    me["stars"] = int(me.get("stars", 0) or 0) + price
                    me["ts"] = time.time()
                    save_players(immediate=True)
                    stars = me["stars"]
                    inv_copy = list(inv)
                self._reply(200, json.dumps({"ok": True, "sold": price, "stars": stars, "inv": inv_copy}).encode("utf-8"))

            elif self.path.startswith("/api/wd_history"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    hist = list(WD_HISTORY)
                mine_out = []
                for x in hist:
                    if x.get("uid") != uid:
                        continue
                    try:
                        d = time.strftime("%d.%m %H:%M", time.localtime(int(x.get("t", 0) or 0)))
                    except Exception:
                        d = ""
                    mine_out.append({"n": int(x.get("n", 0) or 0), "d": d})
                mine_out = mine_out[-20:]
                tot = {}
                for x in hist:
                    k = x.get("uid")
                    t = tot.setdefault(k, {"id": k, "name": x.get("name") or "", "total": 0, "cnt": 0, "avatar": "snow"})
                    t["total"] += int(x.get("n", 0) or 0)
                    t["cnt"] += 1
                    if x.get("name"):
                        t["name"] = x["name"]
                with LOCK:
                    for k, t in tot.items():
                        p = PLAYERS.get(k)
                        if p:
                            if p.get("username"):
                                t["name"] = "@" + p["username"]
                            t["avatar"] = p.get("avatar", "snow")
                top = sorted(tot.values(), key=lambda t: -t["total"])[:10]
                self._reply(200, json.dumps({"ok": True, "mine": mine_out, "top": top}, ensure_ascii=False).encode("utf-8"))

            elif self.path.startswith("/api/quests"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    st = _quests_today(uid)
                    me = PLAYERS.get(uid)
                    stars = int(me.get("stars", 0) or 0) if me else None
                    out = {"ok": True, "qs": st["qs"], "bonus": st.get("bonus", False), "stars": stars}
                self._reply(200, json.dumps(out, ensure_ascii=False).encode("utf-8"))
            elif self.path.startswith("/api/dice"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    now_d = time.time()
                    if now_d - float(me.get("_lastDice", 0) or 0) < 1.2:
                        self._reply(200, b'{"ok": false, "error": "fast"}')
                        return
                    me["_lastDice"] = now_d
                    try:
                        bet = int(data.get("bet", 0) or 0)
                    except Exception:
                        bet = 0
                    if bet < DICE_MIN or bet > DICE_MAX:
                        self._reply(200, b'{"ok": false, "error": "bet"}')
                        return
                    if int(me.get("stars", 0) or 0) < bet:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) - bet
                    me["ts"] = time.time()
                    _pass_add_xp(uid, bet * 0.2)
                    win_roll = random.random() < DICE_WIN_CHANCE
                    pairs = [(a + b, a, b) for a in range(1, 7) for b in range(1, 7)]
                    valid = [(s1, s2) for s1 in pairs for s2 in pairs if (s1[0] > s2[0] if win_roll else s1[0] < s2[0])]
                    p_me, p_bot = random.choice(valid)
                    mine, bots = p_me[0], p_bot[0]
                    if win_roll:
                        win = int(bet * DICE_PAYOUT)
                        me["stars"] = int(me.get("stars", 0) or 0) + win
                        res = "win"
                        qprog(uid, "dice", 1)
                        push_live_win("stars", f"+{win} ⭐", "⭐", uid)
                    else:
                        win = 0
                        res = "lose"
                    save_players(immediate=True)
                    stars = me["stars"]
                self._reply(200, json.dumps({
                    "ok": True,
                    "you": mine,
                    "bot": bots,
                    "myDice": [p_me[1], p_me[2]],
                    "botDice": [p_bot[1], p_bot[2]],
                    "chance": int(DICE_WIN_CHANCE * 100),
                    "result": res,
                    "win": win,
                    "stars": stars,
                }, ensure_ascii=False).encode("utf-8"))
            elif self.path.startswith("/api/pass/state"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    _pass_ensure(me)
                    save_players()
                    xp_val = round(float(me.get("passXp", 0) or 0), 2)
                    lvls_out = []
                    for it in PASS_LEVELS:
                        lv_copy = dict(it)
                        lv_copy["reqXp"] = _pass_req_xp(it["lvl"])
                        lvls_out.append(lv_copy)
                    out = {
                        "ok": True,
                        "week": me["passWeek"],
                        "xp": xp_val,
                        "maxXp": _pass_req_xp(len(PASS_LEVELS)),
                        "curLvl": _pass_calc_lvl(xp_val),
                        "royal": _pass_is_royal(me),
                        "price": PASS_PRICE,
                        "claimFree": list(me["passClaimFree"]),
                        "claimRoyal": list(me["passClaimRoyal"]),
                        "levels": lvls_out,
                        "stars": int(me.get("stars", 0) or 0),
                    }
                self._reply(200, json.dumps(out, ensure_ascii=False).encode("utf-8"))

            elif self.path.startswith("/api/pass/buy"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                try:
                    link = bot.create_invoice_link(
                        provider_token="",
                        title="Mishka Pass · Королевский пропуск",
                        description="Доступ к золотым наградам, реальным подаркам и +25% XP",
                        payload="pay_pass",
                        currency="XTR",
                        prices=[LabeledPrice(label="Royal Pass", amount=PASS_PRICE)],
                    )
                    self._reply(200, json.dumps({"ok": True, "invoice": link}).encode("utf-8"))
                except Exception as e:
                    print("pass buy error:", e)
                    self._reply(200, b'{"ok": false}')

            elif self.path.startswith("/api/pass/claim"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                try:
                    lvl = int(data.get("lvl") or 0)
                except Exception:
                    lvl = 0
                track = str(data.get("track") or "free")
                item = next((x for x in PASS_LEVELS if x["lvl"] == lvl), None)
                if not item or track not in ("free", "royal"):
                    self._reply(200, b'{"ok": false, "error": "bad"}')
                    return
                gift_to_send = None
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    _pass_ensure(me)
                    cur_lvl = _pass_calc_lvl(me["passXp"])
                    if cur_lvl < lvl:
                        self._reply(200, b'{"ok": false, "error": "locked"}')
                        return
                    if track == "royal" and not _pass_is_royal(me):
                        self._reply(200, b'{"ok": false, "error": "noroyal"}')
                        return
                    claimed_list = me["passClaimFree"] if track == "free" else me["passClaimRoyal"]
                    if lvl in claimed_list:
                        self._reply(200, b'{"ok": false, "error": "claimed"}')
                        return
                    claimed_list.append(lvl)
                    rew = item[track]
                    if rew["type"] == "stars":
                        me["stars"] = int(me.get("stars", 0) or 0) + int(rew["val"])
                    else:
                        gift_to_send = (rew["gid"], rew["label"])
                    me["ts"] = time.time()
                    save_players()
                    stars = int(me.get("stars", 0) or 0)

                if gift_to_send:
                    gid, glabel = gift_to_send
                    sent = send_real_gift(uid, gid)
                    if sent:
                        try:
                            bot.send_message(int(uid), f"🎄 Новогодняя награда Mishka Pass 2027: подарок {glabel} уже отправлен тебе!")
                        except Exception:
                            pass
                        notify_admin(f"👑 Mishka Pass подарок выдан авто: {esc(display_name(user))} — {glabel}")
                    else:
                        req = {
                            "uid": uid, "type": "gift", "id": gid, "id_gift": gid,
                            "gift": f"Pass: {glabel}", "stars": 0,
                            "name": display_name(user),
                            "username": (user.get("username") or "").lstrip("@"),
                        }
                        add_request(req)
                        notify_admin_request(req)

                self._reply(200, json.dumps({"ok": True, "stars": stars, "gift": bool(gift_to_send)}).encode("utf-8"))

            elif self.path.startswith("/api/pass/claim_all"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                gifts_to_send = []
                claimed_count = 0
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    _pass_ensure(me)
                    cur_lvl = _pass_calc_lvl(me["passXp"])
                    is_roy = _pass_is_royal(me)
                    for item in PASS_LEVELS:
                        lv = item["lvl"]
                        if cur_lvl < lv:
                            continue
                        if lv not in me["passClaimFree"]:
                            me["passClaimFree"].append(lv)
                            rew = item["free"]
                            if rew["type"] == "stars":
                                me["stars"] = int(me.get("stars", 0) or 0) + int(rew["val"])
                            else:
                                gifts_to_send.append((rew["gid"], rew["label"]))
                            claimed_count += 1
                        if is_roy and lv not in me["passClaimRoyal"]:
                            me["passClaimRoyal"].append(lv)
                            rew = item["royal"]
                            if rew["type"] == "stars":
                                me["stars"] = int(me.get("stars", 0) or 0) + int(rew["val"])
                            else:
                                gifts_to_send.append((rew["gid"], rew["label"]))
                            claimed_count += 1
                    if claimed_count == 0:
                        self._reply(200, b'{"ok": false, "error": "nothing"}')
                        return
                    me["ts"] = time.time()
                    save_players()
                    stars = int(me.get("stars", 0) or 0)

                for gid, glabel in gifts_to_send:
                    sent = send_real_gift(uid, gid)
                    if sent:
                        try:
                            bot.send_message(int(uid), f"🎄 Новогодняя награда Mishka Pass 2027: подарок {glabel} уже отправлен тебе!")
                        except Exception:
                            pass
                        notify_admin(f"👑 Mishka Pass подарок выдан авто: {esc(display_name(user))} — {glabel}")
                    else:
                        req = {
                            "uid": uid, "type": "gift", "id": gid, "id_gift": gid,
                            "gift": f"Pass: {glabel}", "stars": 0,
                            "name": display_name(user),
                            "username": (user.get("username") or "").lstrip("@"),
                        }
                        add_request(req)
                        notify_admin_request(req)

                self._reply(200, json.dumps({"ok": True, "stars": stars, "count": claimed_count, "gifts": len(gifts_to_send)}).encode("utf-8"))

            elif self.path.startswith("/api/ref/info"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    friends = []
                    for pid, p in PLAYERS.items():
                        if str(p.get("refBy") or "") == uid:
                            friends.append({
                                "name": p.get("name") or "Игрок",
                                "avatar": p.get("avatar") or "snow",
                                "lvl": player_level(p),
                            })
                    actual_cnt = len(friends)
                    if int(me.get("refCount", 0) or 0) != actual_cnt:
                        me["refCount"] = actual_cnt
                        save_players()
                    out = {
                        "ok": True,
                        "link": "https://" + "t.me/" + BOT_USERNAME + "?start=" + uid,
                        "count": actual_cnt,
                        "earned": round(float(me.get("refEarned", 0) or 0), 2),
                        "joinBonus": REF_JOIN_BONUS,
                        "newbieBonus": REF_NEWBIE_BONUS,
                        "percent": int(REF_PERCENT * 100),
                        "friends": friends[-25:],
                    }
                self._reply(200, json.dumps(out, ensure_ascii=False).encode("utf-8"))
            elif self.path.startswith("/api/bonus/daily"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 3600))
                yday = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 3600 - 86400))
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if me.get("dailyDay") == day:
                        self._reply(200, b'{"ok": false, "error": "claimed"}')
                        return
                    streak = (int(me.get("dailyStreak", 0) or 0) + 1) if me.get("dailyDay") == yday else 1
                    streak = min(7, max(1, streak))
                    reward = 21 if streak == 7 else streak
                    me["dailyDay"] = day
                    me["dailyStreak"] = streak
                    me["stars"] = int(me.get("stars", 0) or 0) + reward
                    me["ts"] = time.time()
                    save_players(immediate=True)
                    stars = me["stars"]
                self._reply(200, json.dumps({"ok": True, "reward": reward, "streak": streak, "stars": stars}).encode("utf-8"))

            elif self.path.startswith("/api/bonus/wheel"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 3600))
                sectors = [(0, 2, 20), (1, 5, 20), (2, 1, 25), (3, 10, 8), (4, 3, 15), (5, 50, 1), (6, 15, 4), (7, 5, 7)]
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if me.get("wheelDay") == day:
                        self._reply(200, b'{"ok": false, "error": "claimed"}')
                        return
                    r = random.random() * 100.0
                    acc = 0.0
                    pick_idx, reward = 2, 1
                    for idx_s, val_s, w_s in sectors:
                        acc += w_s
                        if r <= acc:
                            pick_idx, reward = idx_s, val_s
                            break
                    me["wheelDay"] = day
                    me["stars"] = int(me.get("stars", 0) or 0) + reward
                    me["ts"] = time.time()
                    save_players(immediate=True)
                    stars = me["stars"]
                self._reply(200, json.dumps({"ok": True, "idx": pick_idx, "reward": reward, "stars": stars}).encode("utf-8"))
            elif self.path.startswith("/api/topup"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                try:
                    n = int(data.get("stars") or 0)
                except Exception:
                    n = 0
                if n < TOPUP_MIN or n > TOPUP_MAX:
                    self._reply(200, b'{"ok": false, "error": "range"}')
                    return
                try:
                    link = bot.create_invoice_link(
                        provider_token="",
                        title=f"Пополнение {n} ⭐",
                        description=f"{n} звёзд для Mishka App",
                        payload=f"topup_{n}",
                        currency="XTR",
                        prices=[LabeledPrice(label=f"{n} ⭐", amount=n)],
                    )
                    self._reply(200, json.dumps({"ok": True, "invoice": link}).encode("utf-8"))
                except Exception as e:
                    print("topup error:", e)
                    self._reply(200, b'{"ok": false}')

            elif self.path.startswith("/api/crash/state"):
                user = validate_init_data(data.get("initData", ""))
                if user:
                    _uid = str(user.get("id", ""))
                    with LOCK:
                        _p = PLAYERS.get(_uid)
                        if _p:
                            _p["ts"] = time.time()
                ms = int(time.time() * 1000)
                cur, _start = cr_anchor(ms)
                with LOCK:
                    for k in [k for k in CRASH_BETS if k < cur]:
                        CRASH_BETS.pop(k, None)
                self._reply(200, json.dumps(cr_state_response(user, ms), ensure_ascii=False).encode("utf-8"))

            elif self.path.startswith("/api/crash/bet"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                ms = int(time.time() * 1000)
                idx, ph, t, left, _prev = cr_phase(ms)
                if ph != "bet":
                    self._reply(200, b'{"ok": false, "error": "closed"}')
                    return
                if left < 300:
                    self._reply(200, b'{"ok": false, "error": "closed"}')
                    return
                try:
                    amt = int(data.get("amount") or 0)
                except Exception:
                    amt = 0
                if amt < CRASH_MIN_AMT or amt > CRASH_MAX_AMT:
                    self._reply(200, b'{"ok": false, "error": "range"}')
                    return
                auto = data.get("auto")
                if auto is not None:
                    try:
                        auto = round(max(1.10, min(CRASH_AUTO_MAX, float(auto))), 2)
                    except Exception:
                        auto = None
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    if int(me.get("stars", 0) or 0) < amt:
                        self._reply(200, b'{"ok": false, "error": "stars"}')
                        return
                    rd = CRASH_BETS.setdefault(idx, {})
                    if uid in rd:
                        self._reply(200, b'{"ok": false, "error": "already"}')
                        return
                    me["stars"] = int(me.get("stars", 0) or 0) - amt
                    rd[uid] = {"name": display_name(user), "amt": amt, "auto": auto, "cash": None}
                    qprog(uid, "crash", 1)
                    save_players()
                    stars = me["stars"]
                self._reply(200, json.dumps({"ok": True, "stars": stars}).encode("utf-8"))

            elif self.path.startswith("/api/crash/cashout"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                ms = int(time.time() * 1000)
                idx, ph, t, left, _prev = cr_phase(ms)
                try:
                    ridx = int(data.get("idx") or 0)
                except Exception:
                    ridx = idx
                # Льготное окно 250мс на сетевой пинг при нажатии «Забрать»
                if (ph != "fly" or ridx != idx) and ridx == idx - 1:
                    _, ph_grace, t_grace, _, _ = cr_phase(ms - 250)
                    if ph_grace == "fly":
                        ms = ms - 250
                        idx, ph, t = ridx, "fly", t_grace
                if ph != "fly" or ridx != idx:
                    self._reply(200, b'{"ok": false, "error": "closed"}')
                    return
                m = cr_mult_at(ms)
                fed_crash = None
                with LOCK:
                    rd = CRASH_BETS.get(idx)
                    b = rd.get(uid) if rd else None
                    me = PLAYERS.get(uid)
                    if not b or b.get("cash") is not None or not me:
                        self._reply(200, b'{"ok": false, "error": "nobet"}')
                        return
                    mx = m
                    win = int(b["amt"] * mx)
                    me["stars"] = int(me.get("stars", 0) or 0) + win
                    me["ts"] = time.time()
                    b["cash"] = mx
                    if mx >= 1.30:
                        _pass_add_xp(uid, b["amt"] * 0.2)
                    save_players()
                    if mx >= 2:
                        qprog(uid, "crashx2", 1)
                    stars = me["stars"]
                    if win >= FEED_MIN_WIN:
                        cap_x = f"×{cr_mult_of(idx):.2f}".replace(".", ",")
                        fed_crash = (uid, b.get("name") or "Игрок", int(b["amt"]), float(mx), int(win), cap_x)
                if fed_crash:
                    u_f, nm_f, amt_f, mx_f, win_f, cap_f = fed_crash
                    threading.Thread(
                        target=feed_win,
                        args=("🚀 <b>Краш</b>", u_f, nm_f, amt_f, mx_f, win_f),
                        kwargs={"img": "crash", "meta": {"auto": False, "crash_at": cap_f}},
                        daemon=True
                    ).start()
                    push_live_win("stars", f"+{win_f} ⭐", "⭐", u_f)
                self._reply(200, json.dumps({"ok": True, "win": win, "mult": mx,
                                             "stars": stars}).encode("utf-8"))

            elif self.path.startswith("/api/ach/claim"):
                user = validate_init_data(data.get("initData", ""))
                if not user:
                    self._reply(401, b'{"ok": false, "error": "auth"}')
                    return
                uid = str(user.get("id", ""))
                aid = str(data.get("id") or "")
                ach_rewards = {
                    "run1": 3, "crash1": 5, "arena1": 5, "tower1": 5,
                    "best1k": 10, "mult5": 10, "best3k": 15, "run25": 15,
                    "crash10": 20, "streak7": 20, "best5k": 25,
                }
                rew = ach_rewards.get(aid, 0)
                if not rew:
                    self._reply(200, b'{"ok": false, "error": "bad"}')
                    return
                with LOCK:
                    me = PLAYERS.get(uid)
                    if not me:
                        self._reply(200, b'{"ok": false, "error": "nouser"}')
                        return
                    done = me.setdefault("achDone", [])
                    if aid in done:
                        self._reply(200, json.dumps({"ok": True, "already": True, "stars": int(me.get("stars", 0) or 0)}).encode("utf-8"))
                        return
                    done.append(aid)
                    me["stars"] = int(me.get("stars", 0) or 0) + rew
                    me["ts"] = time.time()
                    save_players(immediate=True)
                    stars = me["stars"]
                push_live_win("stars", f"+{rew} ⭐", "⭐", uid)
                self._reply(200, json.dumps({"ok": True, "reward": rew, "stars": stars}).encode("utf-8"))
            else:
                self._reply(404, b'{"ok": false}')
        except Exception as e:
            print("POST error:", e)
            traceback.print_exc()
            try:
                self._reply(500, b'{"ok": false}')
            except Exception:
                pass

    def log_message(self, *args):
        pass


def run_api():
    ports = []
    try:
        env_port = int(os.environ.get("PORT", 0) or 0)
        if env_port:
            ports.append(env_port)
    except Exception:
        pass
    ports += [8080, 5000, 80]
    for port in ports:
        try:
            ThreadingHTTPServer(("0.0.0.0", port), ApiHandler).serve_forever()
        except Exception as e:
            print("API port", port, "failed:", e)


@bot.message_handler(commands=['start'])
def cmd_start(message):
    ensure_season()
    uid = str(message.from_user.id)
    uname = (message.from_user.username or "").lstrip("@")

    # Обновляем имя пользователя в базе
    with LOCK:
        p = PLAYERS.get(uid)
        if p is not None and uname and p.get("username") != uname:
            p["username"] = uname
            save_players()

        changed = False
        for r in REQUESTS:
            if r.get("uid") == uid and uname and r.get("username") != uname:
                r["username"] = uname
                changed = True
        if changed:
            save_json(REQUESTS_FILE, REQUESTS)

    # Обработка реферальной ссылки (строго 1 раз для нового игрока)
    ref = ""
    try:
        parts = message.text.split(maxsplit=1)
        if len(parts) > 1:
            ref = str(parts[1]).strip()
    except Exception:
        ref = ""

    reward_to_inviter = False
    with LOCK:
        is_brand_new = (uid not in PLAYERS)
        if is_brand_new:
            PLAYERS[uid] = {
                "id": uid,
                "username": uname,
                "name": message.from_user.first_name or "Игрок",
                "stars": REF_NEWBIE_BONUS if (ref and ref.isdigit() and ref != uid and ref in PLAYERS) else 0,
                "best": 0,
                "inv": [],
                "skins": [],
                "currentSkin": "bear",
                "avatar": "snow",
                "boostUntil": 0,
                "passUntil": 0,
                "passWeek": week_num(),
                "passXp": 0.0,
                "passClaimFree": [],
                "passClaimRoyal": [],
                "refBy": ref if (ref and ref.isdigit() and ref != uid and ref in PLAYERS) else "",
                "refCount": 0,
                "refEarned": 0.0,
                "seasonNum": week_num(),
                "seasonStart": 0,
                "seasonPts": 0,
                "ts": time.time(),
            }
            if PLAYERS[uid]["refBy"]:
                inv = PLAYERS[ref]
                inv["stars"] = int(inv.get("stars", 0) or 0) + REF_JOIN_BONUS
                inv["refCount"] = int(inv.get("refCount", 0) or 0) + 1
                inv["refEarned"] = round(float(inv.get("refEarned", 0) or 0) + REF_JOIN_BONUS, 2)
                reward_to_inviter = True
            save_players()

    if reward_to_inviter:
        try:
            bot.send_message(
                int(ref),
                f"🎄 Новый друг <b>{esc(display_name(message.from_user))}</b> зашёл в зимний Mishka Game 2027 по твоей ссылке!\n"
                f"Начислено <b>+{REF_JOIN_BONUS} ⭐</b> + 5% со всех его пополнений.",
                parse_mode="HTML"
            )
        except Exception:
            pass
        try:
            bot.send_message(
                int(uid),
                f"🎁 С наступающим 2027 годом! По приглашению друга тебе начислен праздничный бонус <b>+{REF_NEWBIE_BONUS} ⭐</b>!",
                parse_mode="HTML"
            )
        except Exception:
            pass

    # Кнопка
    markup = InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton(
        "🎮 Открыть игру",
         web_app=telebot.types.WebAppInfo(url=PUBLIC_URL)
    ))

    bot.send_message(
        message.chat.id,
        "🎄 С наступающим 2027 годом! Заходи в зимний мир Mishka Game по кнопке ниже 👇\n❄️ Для пополнения нажми ⭐ в самой игре",
        reply_markup=markup
    )



# ===== MISHKA UPGRADES · КЕЙСЫ =====
CASE_PRICES = {"basic": 25, "rare": 100, "legend": 500}
CASE_PRIZE_TABLE = {
    "basic": [(0.48, 0), (0.28, 5), (0.12, 10), (0.06, 20), (0.03, 40), (0.02, 100), (0.007, 300), (0.003, 1000)],
    "rare": [(0.52, 0), (0.25, 25), (0.10, 50), (0.06, 100), (0.04, 200), (0.02, 400), (0.008, 1000), (0.002, 2500)],
    "legend": [(0.55, 0), (0.22, 100), (0.10, 250), (0.06, 500), (0.04, 1000), (0.02, 2000), (0.008, 5000), (0.002, 15000)],
}


def _case_roll(tier):
    r = random.random()
    acc = 0.0
    for w, v in CASE_PRIZE_TABLE[tier]:
        acc += w
        if r <= acc:
            return v
    return 0
# ===== /MISHKA UPGRADES · КЕЙСЫ =====
# ===== MISHKA UPGRADES · ВОЛНА 2 (ЕЖЕДНЕВНЫЕ ЗАДАНИЯ) =====
QUESTS_FILE = "/data/quests.json"
QUEST_POOL = [
    ("run3",    "Сделай 3 забега в раннере",       "run",     3,   3),
    ("run400",  "Набери 400 очков за один забег",  "runbest", 400, 4),
    ("crash3",  "Сделай 3 ставки в краше",         "crash",   3,   3),
    ("crashx2", "Забери x2.00 или выше в краше",   "crashx2", 1,   4),
    ("tower2",  "Забери выигрыш в Башне 2 раза",   "tower",   2,   4),
    ("case1",   "Вскрой 1 кейс",                   "case",    1,   3),
    ("arena1",  "Сыграй раунд в арене",            "arena",   1,   3),
    ("dice1",   "Выиграй дуэль в костях",       "dice",    1,   4),
]
QUEST_BONUS = 3
QUESTS_MEM = {}


_QUESTS_LOADED = False

def _quests_today(uid):
    global _QUESTS_LOADED
    day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 3600))
    if not _QUESTS_LOADED:
        saved = load_json(QUESTS_FILE, {})
        if isinstance(saved, dict):
            QUESTS_MEM.update(saved)
        _QUESTS_LOADED = True
    st = QUESTS_MEM.get(uid)
    if st and st.get("day") == day:
        return st
    seed = int(hashlib.md5((day + "|" + uid).encode("utf-8")).hexdigest()[:8], 16)
    rnd = random.Random(seed)
    picks = rnd.sample(QUEST_POOL, 3)
    st = {"day": day,
          "qs": [{"id": q[0], "txt": q[1], "kind": q[2], "goal": q[3],
                  "rew": q[4], "prog": 0, "done": False} for q in picks],
          "bonus": False}
    QUESTS_MEM[uid] = st
    return st


def _quests_save(uid, st):
    try:
        with LOCK:
            QUESTS_MEM[uid] = st
            snap = dict(QUESTS_MEM)
        save_json(QUESTS_FILE, snap)
    except Exception:
        pass


def qprog(uid, kind, val=1, mode="inc"):
    try:
        uid = str(uid)
        st = _quests_today(uid)
        changed = False
        for q in st["qs"]:
            if q["done"] or q["kind"] != kind:
                continue
            newv = q["prog"] + val if mode == "inc" else max(q["prog"], int(val))
            if newv > q["prog"]:
                q["prog"] = newv
                changed = True
            if q["prog"] >= q["goal"]:
                q["done"] = True
                changed = True
                p = PLAYERS.get(uid)
                if p:
                    p["stars"] = int(p.get("stars", 0) or 0) + q["rew"]
                    p["ts"] = time.time()
        if changed:
            if all(q["done"] for q in st["qs"]) and not st.get("bonus"):
                st["bonus"] = True
                p = PLAYERS.get(uid)
                if p:
                    p["stars"] = int(p.get("stars", 0) or 0) + QUEST_BONUS
            _quests_save(uid, st)
            save_players()
    except Exception as e:
        print("quest error:", e)
# ===== /MISHKA UPGRADES · ВОЛНА 2 =====
DICE_MIN = 1
DICE_MAX = 100
DICE_PAYOUT = 2.0
DICE_WIN_CHANCE = 0.48
# ===== MISHKA PASS (ПАСС РОЯЛЬ) =====
PASS_PRICE = 150
PASS_STEP_XP = 100
PASS_LEVELS = [
    {"lvl": 1,  "free": {"type": "stars", "val": 2,  "label": "2 ⭐"},  "royal": {"type": "stars", "val": 10, "label": "10 ⭐"}},
    {"lvl": 2,  "free": {"type": "stars", "val": 2,  "label": "2 ⭐"},  "royal": {"type": "stars", "val": 12, "label": "12 ⭐"}},
    {"lvl": 3,  "free": {"type": "stars", "val": 3,  "label": "3 ⭐"},  "royal": {"type": "stars", "val": 15, "label": "15 ⭐"}},
    {"lvl": 4,  "free": {"type": "stars", "val": 3,  "label": "3 ⭐"},  "royal": {"type": "stars", "val": 18, "label": "18 ⭐"}},
    {"lvl": 5,  "free": {"type": "stars", "val": 5,  "label": "5 ⭐"},  "royal": {"type": "gift",  "gid": "5170145012310081615", "label": "Сердечко 💝"}},
    {"lvl": 6,  "free": {"type": "stars", "val": 3,  "label": "3 ⭐"},  "royal": {"type": "stars", "val": 15, "label": "15 ⭐"}},
    {"lvl": 7,  "free": {"type": "stars", "val": 4,  "label": "4 ⭐"},  "royal": {"type": "stars", "val": 20, "label": "20 ⭐"}},
    {"lvl": 8,  "free": {"type": "stars", "val": 4,  "label": "4 ⭐"},  "royal": {"type": "stars", "val": 22, "label": "22 ⭐"}},
    {"lvl": 9,  "free": {"type": "stars", "val": 5,  "label": "5 ⭐"},  "royal": {"type": "stars", "val": 25, "label": "25 ⭐"}},
    {"lvl": 10, "free": {"type": "stars", "val": 8,  "label": "8 ⭐"},  "royal": {"type": "gift",  "gid": "5170144170496491616", "label": "Торт 🎂"}},
    {"lvl": 11, "free": {"type": "stars", "val": 4,  "label": "4 ⭐"},  "royal": {"type": "stars", "val": 25, "label": "25 ⭐"}},
    {"lvl": 12, "free": {"type": "stars", "val": 5,  "label": "5 ⭐"},  "royal": {"type": "stars", "val": 30, "label": "30 ⭐"}},
    {"lvl": 13, "free": {"type": "stars", "val": 5,  "label": "5 ⭐"},  "royal": {"type": "stars", "val": 35, "label": "35 ⭐"}},
    {"lvl": 14, "free": {"type": "stars", "val": 7,  "label": "7 ⭐"},  "royal": {"type": "stars", "val": 40, "label": "40 ⭐"}},
    {"lvl": 15, "free": {"type": "stars", "val": 25, "label": "25 ⭐"}, "royal": {"type": "gift",  "gid": "5170690322832818290", "label": "Кольцо 💍"}},
]

def _pass_req_xp(lvl):
    lvl = int(lvl)
    if lvl <= 0:
        return 0
    return 100 + (lvl - 1) * 200

def _pass_calc_lvl(xp):
    xp = float(xp or 0)
    cur = 0
    for it in PASS_LEVELS:
        if xp >= _pass_req_xp(it["lvl"]):
            cur = it["lvl"]
        else:
            break
    return cur



def _pass_ensure(p):
    wk = week_num()
    if p.get("passWeek") != wk:
        p["passWeek"] = wk
        p["passXp"] = 0.0
        p["passClaimFree"] = []
        p["passClaimRoyal"] = []
    p.setdefault("passXp", 0.0)
    p.setdefault("passClaimFree", [])
    p.setdefault("passClaimRoyal", [])

def _pass_is_royal(p):
    return int(p.get("passUntil", 0) or 0) > int(time.time() * 1000)

def _pass_add_xp(uid, base_xp):
    try:
        uid = str(uid)
        raw = float(base_xp or 0)
        if raw <= 0 or math.isnan(raw) or math.isinf(raw):
            return
        with LOCK:
            p = PLAYERS.get(uid)
            if not p:
                return
            _pass_ensure(p)
            mult = 1.25 if _pass_is_royal(p) else 1.0
            gain = round(min(125.0, raw * mult), 2)
            if gain <= 0:
                return
            max_xp = float(_pass_req_xp(len(PASS_LEVELS)))
            p["passXp"] = round(min(max_xp, float(p.get("passXp", 0) or 0) + gain), 2)
            save_players()
    except Exception as e:
        print("pass xp error:", e)
@bot.message_handler(content_types=['document'])
def admin_upload_html(message):
    global _PENDING_RESTORE
    if message.from_user.id != ADMIN_ID:
        return
    doc = message.document
    if not doc:
        return
    fname = (doc.file_name or "").lower()
    if _PENDING_RESTORE or fname.endswith(".json") or "backup" in fname:
        _PENDING_RESTORE = False
        try:
            file_info = bot.get_file(doc.file_id)
            downloaded = bot.download_file(file_info.file_path)
            snap = json.loads(downloaded.decode("utf-8"))
            if _apply_backup_dict(snap, overwrite=True):
                tg_push_backup(force=True)
                bot.send_message(message.chat.id, f"✅ База восстановлена! Игроков в базе и лидерах: {len(PLAYERS)}.")
            else:
                bot.send_message(message.chat.id, "❌ Файл не похож на снимок mishka_backup.json.")
        except Exception as e:
            bot.send_message(message.chat.id, f"❌ Ошибка восстановления: {e}")
        return
    if not fname.startswith("index"):
        return
    try:
        file_info = bot.get_file(doc.file_id)
        downloaded = bot.download_file(file_info.file_path)
        os.makedirs("/data", exist_ok=True)
        with open("/data/index.html", "wb") as f:
            f.write(downloaded)
        ApiHandler._cached_html = downloaded
        ApiHandler._cached_html_path = "/data/index.html"
        ApiHandler._cached_html_mtime = os.path.getmtime("/data/index.html")
        bot.send_message(message.chat.id, "✅ Готово! Файл index.html сохранён на сервер. Можешь открывать игру!")
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

def run_bot():
    while True:
        try:
            bot.infinity_polling(timeout=25, long_polling_timeout=25, skip_pending=True)
        except Exception as e:
            print("infinity_polling error:", e)
            time.sleep(3)

if __name__ == "__main__":
    threading.Thread(target=_players_flush_loop, daemon=True).start()
    load_all()
    if not PLAYERS:
        tg_restore_backup()
    threading.Thread(target=_backup_loop, daemon=True).start()
    feed_load()
    threading.Thread(target=_ensure_fonts, daemon=True).start()
    threading.Thread(target=refresh_gift_market, args=(True,), daemon=True).start()
    tw_load_state()
    ensure_season()
    threading.Thread(target=crash_auto_loop, daemon=True).start()
    threading.Thread(target=arena_loop, daemon=True).start()
    threading.Thread(target=run_api, daemon=True).start()
    run_bot()
