"""Customer bot - rebuilt from scratch, memory-first. Feature 1: welcome."""
from __future__ import annotations
import asyncio, base64, contextvars, random, datetime, hashlib, json, os, re, socket, ssl, threading, time, urllib.parse, urllib.request
from highrise import AnchorPosition, BaseBot, Position, SessionMetadata, User

# Reply sink: when a command arrives by DM/whisper, replies go back
# to that DM/whisper instead of room chat. ContextVar = per-task,
# so a room command and a DM command can never cross replies.
_REPLY_SINK=contextvars.ContextVar("reply_sink",default=None)
class _SeenIds(dict):
    """Insertion-ordered set: membership + add, prunes oldest first."""
    def add(self,key):
        self[key]=None
        while len(self)>1000: self.pop(next(iter(self)))
def _load_dotenv_early(path=".env"):
    # Must run before the env globals below are read (see note).
    try:
        with open(path,encoding="utf-8") as fh:
            for line in fh:
                line=line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k,v=line.split("=",1)
                    os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
    except Exception:
        pass
_load_dotenv_early()
OWNER_USERNAME=os.environ.get("OWNER_USERNAME","89.67.13")
OWNER_ID=os.environ.get("OWNER_ID","675977ca6043fb9d3071f6c4")
POINTS_FILE=os.environ.get("POINTS_FILE","points.json")
ROOM_ID=os.environ.get("HIGHRISE_ROOM_ID","")
WELCOME_TEMPLATE="سلام @{username} به روم {room_name} خوش آمدی❤️ امیدوارم اوقات خوبی را سپری کنی برای اطلاعات بیشتر !help را تایپ کنید ✨️"
HELP_TEXT="📖 راهنمای ربات\n!help - دیدن همین راهنما\n!سؤال - پرسیدن از هوش مصنوعی کوئین\n@ربات سؤالت - پرسیدن از هوش مصنوعی\nجوک - گفتن جوک 😂\nتاس - انداختن تاس 🎲\nعدد ۱ تا ۲۳۰ - دنس لوپ خودت 💃 (۱۰۰ نشسته، ۱۰۱ فلوس، ۱۰۲ گوست؛ توقف: stop یا استاپ یا !stop یا ۰)\n!دنس بعدی - عوض کردن دنس خود ربات (فقط مالک و ادمین‌های روم) 🕺\ncom @username - آوردن پلیر پیش خودت 🚀\ngo @username - رفتن پیش پلیر 🚀\n@ربات com - ربات میاد پیشت و جاش رو برای همین روم همیشگی ذخیره می‌کنه؛ هر بار برگرده همین روم میره سر جاش 🧠\nlok @username - قفل کردن پلیر 🔒 | onlok @username - باز کردن قفل 🔓\nshot @username - ساکت کردن پلیر و بستن میکش 🔇 | onshot @username - باز کردنش 🔊\nset @username - اسکین ربات کپی اسکین اون پلیر می‌شه 👕 | set - کپی اسکین خودت\n!setspam متن - عوض کردن متن اسپم 📢 | !spam 10 - اسپم هر ۱۰ ثانیه یکبار | !spam - شروع اسپم با زمان قبلی | !stopspam - توقف اسپم 🛑\nad @username - ادمین کردن برای ربات 👑 (فقط مالک ربات) | notad @username - گرفتن ادمینی ربات | listad - لیست ادمین‌های ربات\nset p1 تا set p9 - ذخیره نقطه برای همه 📍 | p1 تا p9 - رفتن به نقطه | dsetp1 تا dsetp9 - حذف نقطه\nset g1 تا set g9 - ذخیره نقطه ادمین 📍 (فقط مالک و ادمین‌ها) | g1 تا g9 - رفتن به نقطه | dsetg1 تا dsetg9 - حذف نقطه\np1 @username تا p9 @username و g1 @username تا g9 @username - فرستادن پلیر به نقطه (فقط مالک و ادمین‌ها) 🚀"
# DM text (exact user wording): any DM / "all" / "!help" in DM gets
# ONLY this, no tutorial/manual. Room !help (HELP_TEXT) is unchanged.
MANUAL_TEXT=('🤖 رنت ربات هایرایز\n'
'\n'
'قابلیت های ربات :\n'
'\n'
'👋 خوش\u200cآمد گویی\n'
'🧠 هوش مصنوعی پیشرفته\n'
'💃 ۲۳۰ تا دنس برای پلیر\n'
'😂 جوک گفتن\n'
'🎲 تاس انداختن ( ۱ تا ۶ )\n'
'🔒 قفل کردن کاربر ها توسط مالک\n'
'🔇 خفه کردن کاربر توسط مالک \n'
'📢 اسپم برای بالا بردن روم\n'
'📍 نقطه\u200cهای p و g تلپورت های شخصی و عمومی\n'
'\n'
'قیمت :\n'
'\n'
'⏰ ساعتی: ۳۰ گلد\n'
'📅 روزانه: ۱۲۰ گلد\n'
'🗓 ماهانه: ۲۰۰۰ گلد\n'
'\n'
'برای رنت به پیوی @89.67.13 پیام بدید ❤️')
# DM menu (approved 2026-12-25): non-command DM gets a short menu;
# 1/price keywords -> prices, 2/features -> features, 3/owner ->
# owner. Short texts only (long DMs get silently dropped).
# Owner's own bots: buy/rent both -> CJ.AZ.1. Customer bots:
# rent -> that bot's owner, permanent buy -> CJ.AZ.1 (Alireza).
if OWNER_USERNAME.lower()=="cj.az.1":
    DM_MENU_TEXT=("چیو می‌خوای بدونی؟\n۱ قیمت رنت\n۲ قابلیت‌ها\n۳ صاحب ربات\n"
    "برای خرید ربات دائمی یا رنت ربات پیام بده به @CJ.AZ.1")
else:
    DM_MENU_TEXT=("چیو می‌خوای بدونی؟\n۱ قیمت رنت\n۲ قابلیت‌ها\n۳ صاحب ربات\n"
    f"برای رنت ربات به @{OWNER_USERNAME} پیام بده\n"
    "برای خرید ربات دائمی به @CJ.AZ.1 پیام بده")
DM_PRICE_TEXT="⏰ ساعتی: ۳۰ گلد\n📅 روزانه: ۱۲۰ گلد\n🗓 ماهانه: ۲۰۰۰ گلد"
DM_FEATURES_TEXT=("👋 خوش‌آمد گویی\n🧠 هوش مصنوعی\n💃 ۲۳۰ دنس\n😂 جوک\n"
"🎲 تاس\n🔒 قفل کاربر\n🔇 خفه کردن کاربر\n📢 اسپم\n📍 نقطه p و g")
DM_OWNER_TEXT="برای رنت به پیوی @89.67.13 پیام بدید ❤️"
def _dm_menu_reply(text):
    t=(text or "").strip().replace("ي","ی").replace("ك","ک")
    t=t.translate(str.maketrans("۱۲۳١٢٣","123123"))
    if t=="1" or any(k in t for k in ("قیمت","رنت","چند")):
        return DM_PRICE_TEXT
    if t=="2" or any(k in t for k in ("قابلیت","امکانات")):
        return DM_FEATURES_TEXT
    if t=="3" or any(k in t for k in ("صاحب","مالک")):
        return DM_OWNER_TEXT
    return DM_MENU_TEXT
# Bot's OWN looping dances (bot performs them, not players):
# (display name, emote id, duration seconds) - re-emoted every duration.
SELF_DANCES=[("گوست 👻","emote-ghost-idle",19.6),
             ("نشسته 🧸","sit-idle-cute",20),
             ("فلوس 🕺","dance-floss",15)]
# Player dances: every dance in the game except rare ones (rarity
# checked via Highrise public API 2026-12-23; 54 rare removed, 230
# remain - copied verbatim from bot-old-backup.py). Typing a number
# 1-230 loops that emote on the CALLER until stop/استاپ/!stop/0 or a
# new number. 100=Rest, 101=Floss, 102=Ghost (also in list at #100-102).
EMOTES = [
    ('relaxed', 'idle_layingdown2', 21.5), ('attentive', 'idle_layingdown', 24.6), ('taploop', 'idle-loop-tapdance', 6.3), ('sit', 'idle-loop-sitfloor', 21.7),
    ('shyloop', 'idle-loop-shy', 16.5), ('aerobics', 'idle-loop-aerobics', 8.5), ('relaxing', 'idle-floorsleeping2', 17.3), ('cozynap', 'idle-floorsleeping', 13.9),
    ('irritated', 'idle-angry', 25.4), ('afk', 'emote-afk-idle', 10), ('fastsing', 'emote-sicklycute-sing-fast', 11), ('slowsing', 'emote-sicklycute-sing-slow', 10),
    ('yesemote', 'emote-yes', 1.9), ('thewave', 'emote-wave', 2.5), ('tapdance', 'emote-tapdance', 11.1), ('superrun', 'emote-superrun', 6.3),
    ('snowballfight', 'emote-snowball', 4.6), ('snowangel', 'emote-snowangel', 5.5), ('handshake', 'emote-secrethandshake', 3.9), ('sad', 'emote-sad', 5.4),
    ('roll', 'emote-roll', 3.6), ('rofl', 'emote-rofl', 6.3), ('robot', 'emote-robot', 7.6), ('rainbow', 'emote-rainbow', 2.8),
    ('peekaboo', 'emote-peekaboo', 3.6), ('panic', 'emote-panic', 2.9), ('no', 'emote-no', 2.3), ('ninjarun', 'emote-ninjarun', 4.8),
    ('nightfever', 'emote-nightfever', 5.5), ('model strut', 'emote-modelwalk', 10.0), ('amused', 'emote-laughing2', 5.1), ('laugh', 'emote-laughing', 2.5),
    ('kiss', 'emote-kiss', 2.4), ('superkick', 'emote-kicking', 4.9), ('jetpack', 'emote-jetpack', 16.8), ('hello', 'emote-hello', 2.5),
    ('harlemshake', 'emote-harlemshake', 13.6), ('happy', 'emote-happy', 3.5), ('handstand', 'emote-handstand', 4), ('moonwalk', 'emote-gordonshuffle', 8.1),
    ('gangnamstyle', 'emote-gangnam', 7.3), ('elbowbump', 'emote-elbowbump', 3.8), ('blastoff', 'emote-disappear', 6.2), ('revival', 'emote-death', 6.6),
    ('dab', 'emote-dab', 2.7), ('curtsy', 'emote-curtsy', 2.2), ('confusion', 'emote-confused', 8.1), ('charging', 'emote-charging', 7.6),
    ('boo', 'emote-boo', 4.5), ('fallingapart', 'emote-apart', 4.8), ('thumbsup', 'emoji-thumbsup', 2.3), ('gasp', 'emoji-scared', 3),
    ('punch', 'emoji-punch', 1.8), ('stinky', 'emoji-poop', 4.8), ('mindblown', 'emoji-mind-blown', 2.4), ('lying', 'emoji-lying', 6.3),
    ('levitate', 'emoji-halo', 5.8), ('tummyache', 'emoji-gagging', 5.7), ('clap', 'emoji-clapping', 2.2), ('raisetheroof', 'emoji-celebrate', 3),
    ('arrogance', 'emoji-arrogance', 6.9), ('angry', 'emoji-angry', 6.4), ('savagedance', 'dance-tiktok8', 10.2), ('dontstartnow', 'dance-tiktok2', 10),
    ('smoothwalk', 'dance-smoothwalk', 6.7), ('ringonit', 'dance-singleladies', 21.2), ('letsgoshopping', 'dance-shoppingcart', 3.7), ('russian', 'dance-russian', 9.6),
    ('orangejuicedance', 'dance-orangejustice', 6.5), ('rockout', 'dance-metal', 15.1), ('macarena', 'dance-macarena', 11.7), ('duckwalk', 'dance-duckwalk', 11.7),
    ('kpopdance', 'dance-blackpink', 6.4), ('pushups', 'dance-aerobics', 8.8), ('hyped', 'emote-hyped', 7), ('jinglebell', 'dance-jinglebell', 10.6),
    ('nervous', 'idle-nervous', 22.6), ('toilet', 'idle-toilet', 31.9), ('attention', 'emote-attention', 4.4), ('astronaut', 'emote-astronaut', 14.4),
    ('dancezombie', 'dance-zombie', 12.9), ('ghost', 'emoji-ghost', 3.5), ('hearteyes', 'emote-hearteyes', 4), ('swordfight', 'emote-swordfight', 5.3),
    ('timejump', 'emote-timejump', 3.5), ('snake', 'emote-snake', 4.7), ('heartfingers', 'emote-heartfingers', 4), ('heartshape', 'emote-heartshape', 6.2),
    ('hug', 'emote-hug', 3.5), ('eyeroll', 'emoji-eyeroll', 3), ('embarrassed', 'emote-embarrassed', 7.4), ('float', 'emote-float', 8.1),
    ('telekinesis', 'emote-telekinesis', 9.6), ('sexydance', 'dance-sexy', 12.3), ('puppet', 'emote-puppet', 16.3), ('fighteridle', 'idle-fighter', 17.2),
    ('penguindance', 'dance-pinguin', 10.8), ('creepypuppet', 'dance-creepypuppet', 5.9), ('sleigh', 'emote-sleigh', 11.1), ('rest', 'sit-idle-cute', 20),
    ('floss', 'dance-floss', 15), ('ghostfloat', 'emote-ghost-idle', 19.6), ('maniac', 'emote-maniac', 4.5), ('energyball', 'emote-energyball', 7.2),
    ('singing', 'idle_singing', 9.8), ('frog', 'emote-frog', 14.1), ('cute', 'emote-cute', 3.3), ('tiktokdance9', 'dance-tiktok9', 11.5),
    ('weirddance', 'dance-weird', 21.1), ('tiktokdance10', 'dance-tiktok10', 7.5), ('pose7', 'emote-pose7', 4), ('pose8', 'emote-pose8', 4.8),
    ('casualdance', 'idle-dance-casual', 8.8), ('pose1', 'emote-pose1', 2.3), ('pose3', 'emote-pose3', 4.5), ('pose5', 'emote-pose5', 4.2),
    ('cutey', 'emote-cutey', 2.7), ('punkguitar', 'emote-punkguitar', 8.7), ('zombierun', 'emote-zombierun', 8.7), ('fashionista', 'emote-fashionista', 5.1),
    ('gravity', 'emote-gravity', 8.5), ('icecreamdance', 'dance-icecream', 6.3), ('wrongdance', 'dance-wrong', 11.9), ('uwu', 'idle-uwu', 24.8),
    ('tiktokdance4', 'idle-dance-tiktok4', 15.1), ('advancedshy', 'emote-shy2', 4.8), ('anime_dance', 'dance-anime', 7.8), ('kawaii', 'dance-kawai', 9.7),
    ('scritchy', 'idle-wild', 26.6), ('iceskating', 'emote-iceskating', 7), ('surprisebig', 'emote-pose6', 5), ('celebrationstep', 'emote-celebrationstep', 3),
    ('creepycute', 'emote-creepycute', 7.3), ('frustrated', 'emote-frustrated', 5.6), ('pose10', 'emote-pose10', 3.5), ('sitrelaxed', 'sit-relaxed', 29.6),
    ('laidback', 'sit-open', 26), ('stargaze', 'emote-stargaze', 1.1), ('slap', 'emote-slap', 2.7), ('boxer', 'emote-boxer', 6.6),
    ('headblowup', 'emote-headblowup', 11.3), ('tiktok7', 'idle-dance-tiktok7', 13), ('shrink', 'emote-shrink', 8.7), ('ditzypose', 'emote-pose9', 4),
    ('teleporting', 'emote-teleporting', 11.5), ('touch', 'dance-touch', 11.3), ('airguitar', 'idle-guitar', 13.5), ('thisisforyou', 'emote-gift', 4.5),
    ('pushit', 'dance-employee', 6.5), ('sweetsmooch', 'emote-kissing', 5), ('tiktok11', 'dance-tiktok11', 9.2), ('cutesalute', 'emote-cutesalute', 2.4),
    ('salut', 'emote-salute', 3), ('tough', 'idle_tough', 26.7), ('fail3', 'emote-fail3', 6.7), ('theatricaltest', 'emote-theatrical-test', 10.855672),
    ('runvertical', 'run-vertical', 1), ('disappointed', 'emote-receive-disappointed', 5.3), ('walkvertical', 'walk-vertical', 1), ('confused2', 'emote-confused2', 7.1),
    ('mine', 'mining-mine', 3), ('miningsuccess', 'mining-success', 2.5), ('miningfail', 'mining-fail', 2.8), ('fishingpull', 'fishing-pull', 1),
    ('fishing', 'fishing-idle', 16), ('fishingcast', 'fishing-cast', 1.5), ('catch', 'fishing-pull-small', 1), ('hipshake', 'dance-hipshake', 12),
    ('fruity', 'dance-fruity', 17.6), ('cheer', 'dance-cheerleader', 11.5), ('magnetic', 'dance-tiktok14', 10.5), ('fairytwirl', 'emote-looping', 8.6),
    ('fairyfloat', 'idle-floating', 26.1), ('karma', 'dance-wild', 20), ('moonlithowl', 'emote-howl', 10), ('howl', 'idle-howl', 10),
    ('trampoline', 'emote-trampoline', 15), ('launch', 'emote-launch', 8.4), ('stargazing', 'emote-stargazer', 6.5), ('hotcocoa', 'emote-holding-hot-cocoa', 3.87),
    ('mittens', 'emote-mittens', 3.17), ('groundsit', 'emote-pose-sit', 6), ('coolstand', 'emote-pose-stand1', 4), ('gothpose1', 'emote-pose-goth1', 10),
    ('gothpose2', 'emote-pose-goth2', 10), ('gothpose3', 'emote-pose-goth3', 10), ('bloompose1', 'emote-bloomify-pose1', 6.5), ('bloompose2', 'emote-bloomify-pose2', 7.5),
    ('bloompose3', 'emote-bloomify-pose3', 4), ('sugarpose1', 'emote-sugarbite-pose1', 10.5), ('sugarpose2', 'emote-sugarbite-pose2', 10.6), ('sugarpose3', 'emote-sugarbite-pose3', 10.5),
    ('punkpose1', 'emote-punkandlaces-pose1', 3.5), ('punkpose2', 'emote-punkandlaces-pose2', 3.5), ('punkpose3', 'emote-punkandlaces-pose3', 3.5), ('back off', 'emote-offdutyangels-backoff', 5.8),
    ('come here', 'emote-offdutyangels-comehere', 5.8), ('kawaiipose', 'emote-kawaiipose', 7.0), ('celebrateright', 'emote-collab-celebrate-right', 15), ('shy', 'emote-shy', 4.5),
    ('tired', 'emote-tired', 4.4), ('smooch', 'emote-kissing-bound', 5.8), ('party', 'emote-celebrate', 3.9), ('coolguy', 'emote-coolguy', 4),
    ('riflethrow', 'emote-rifle-throw', 6.6), ('swingsneakidle', 'emote-swing-sneak-Idle', 2.5), ('swingnet3', 'emote-swing-net-3', 2), ('swingcelebrate', 'emote-swing-celebrate', 1.6),
    ('swingnet2', 'emote-swing-net-2', 2.5), ('swingnet', 'emote-swing-net', 2.6), ('idlesleep', 'sit-idle-sleep', 17.3), ('yoga', 'emote-yoga-treePose', 5),
    ('yogawarrior', 'emote-yoga-warrior2', 5), ('yogawarrior3', 'emote-yoga-warrior3', 5.5), ('stand2', 'emote-pose-stand2', 5), ('stormmood', 'emote-rainstruck-fail', 6.5),
    ('stormgroove', 'emote-rainstruck-success', 5.5), ('zen', 'emote-meditate-idle', 15.0), ('sixseven', 'emote-sixseven', 4.7), ('scubadance', 'emote-scuba-dance', 8.5),
    ('spiling tea right', 'emote-collab-celebrate-right', 15), ('shyidle', 'idle-loop-shy', 16.5), ('emote-wink-star', 'emote-wink-star', 7), ('head in clouds', 'emote-cloud-idle', 15),
    ('pumpkindance', 'emote-solo-pumpkindance-left', 8), ('pumpkindancetogether', 'emote-collab-pumpkindance-left', 8), ('scaredtodeath', 'emote-jumpscared1', 8), ('boogotyou', 'emote-jumpscared2', 7),
    ('theexorcism', 'emote-jumpscared3', 3), ('summoning', 'emote-summoning', 7),
]
EMOTE_ALIASES = {100: ('rest', 'sit-idle-cute', 20), 101: ('floss', 'dance-floss', 15), 102: ('ghostfloat', 'emote-ghost-idle', 19.6)}
MEMORY_SYNC=os.environ.get("MEMORY_SYNC","1")!="0"
MEMORY_MQTT_HOST=os.environ.get("MEMORY_MQTT_HOST","broker.emqx.io")
try: MEMORY_MQTT_PORT=int(os.environ.get("MEMORY_MQTT_PORT","1883"))
except Exception: MEMORY_MQTT_PORT=1883

def _safe_float(v) -> float:
    try:
        return float(v or 0)
    except Exception:
        return 0.0


def _valid_pos(v) -> bool:
    return isinstance(v, dict) and all(isinstance(v.get(k), (int, float)) for k in ("x", "y", "z"))


def _memory_topic(bot_key: str) -> str:
    digest = hashlib.sha256(f"cjaz-memory-v1:{bot_key}".encode()).hexdigest()
    return f"cj-az-memory/v1/{digest[:40]}"


def _mqtt_packet(ptype: int, flags: int, body: bytes) -> bytes:
    out = bytes([(ptype << 4) | flags])
    n = len(body)
    while True:
        b = n % 128
        n //= 128
        out += bytes([b | (0x80 if n else 0)])
        if not n:
            break
    return out + body


def _mqtt_str(text: str) -> bytes:
    raw = text.encode()
    return len(raw).to_bytes(2, "big") + raw


def _mqtt_read_packet(sock: socket.socket):
    first = sock.recv(1)
    if not first:
        return None, b""
    mult, length = 1, 0
    while True:
        b = sock.recv(1)
        if not b:
            return None, b""
        length += (b[0] & 0x7F) * mult
        mult *= 128
        if not (b[0] & 0x80):
            break
    body = b""
    while len(body) < length:
        chunk = sock.recv(length - len(body))
        if not chunk:
            break
        body += chunk
    return first[0] >> 4, body


def _mqtt_connect(sock: socket.socket, client_id: str) -> None:
    variable = _mqtt_str("MQTT") + bytes([4, 0x02]) + (30).to_bytes(2, "big")
    sock.sendall(_mqtt_packet(1, 0, variable + _mqtt_str(client_id)))
    ptype, body = _mqtt_read_packet(sock)  # CONNACK
    if ptype != 2 or len(body) < 2 or body[1] != 0:
        raise ConnectionError("mqtt connack refused")


class _WsSock:
    """Minimal WebSocket client (stdlib) so MQTT can run over
    wss://broker.emqx.io:8084/mqtt - the same endpoint the bus app
    uses from browsers. sendall()=one binary frame, recv() is
    buffered, so the MQTT packet code above works unchanged."""

    def __init__(self, host: str, port: int, path: str = "/mqtt"):
        raw = socket.create_connection((host, port), timeout=6)
        self.sock = ssl.create_default_context().wrap_socket(
            raw, server_hostname=host)
        self.sock.settimeout(6)
        self.buf = b""
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\n"
               "Upgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
               "Sec-WebSocket-Protocol: mqtt\r\n\r\n")
        self.sock.sendall(req.encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("ws handshake closed")
            resp += chunk
        if b" 101" not in resp.split(b"\r\n", 1)[0]:
            raise ConnectionError("ws handshake refused")
        self.buf = resp.split(b"\r\n\r\n", 1)[1]

    def settimeout(self, t):
        self.sock.settimeout(t)

    def sendall(self, data: bytes) -> None:
        mask = os.urandom(4)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        n = len(data)
        if n < 126:
            head = bytes([0x82, 0x80 | n])
        elif n < 65536:
            head = bytes([0x82, 0x80 | 126]) + n.to_bytes(2, "big")
        else:
            head = bytes([0x82, 0x80 | 127]) + n.to_bytes(8, "big")
        self.sock.sendall(head + mask + masked)

    def _read_exact(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("ws closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self, n: int) -> bytes:
        while not self.buf:
            head = self._read_exact(2)
            opcode, length = head[0] & 0x0F, head[1] & 0x7F
            if length == 126:
                length = int.from_bytes(self._read_exact(2), "big")
            elif length == 127:
                length = int.from_bytes(self._read_exact(8), "big")
            payload = self._read_exact(length) if length else b""
            if opcode == 9:  # ping -> pong
                mask = os.urandom(4)
                self.sock.sendall(bytes([0x8A, 0x80 | len(payload)]) + mask +
                                  bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))
                continue
            if opcode == 8:
                raise ConnectionError("ws close frame")
            self.buf = payload
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# (host, wss port) - retained-capable public brokers first.
MEMORY_BROKERS = [("test.mosquitto.org", 8081),
                  ("broker.hivemq.com", 8884),
                  ("broker.emqx.io", 8084)]


def _mqtt_open(host: str, wss_port: int):
    try:
        return _WsSock(host, wss_port)
    except Exception:
        sock = socket.create_connection((host, MEMORY_MQTT_PORT), timeout=6)
        sock.settimeout(6)
        return sock


def _mqtt_client_id() -> str:
    # MUST be unique per connection: after a deploy all 5 bots restart
    # in the same second with similar container pids, and identical
    # client ids make the broker kick the other bots' fetch/publish
    # connections - exactly when memory restore matters most.
    return "cjaz-mem-" + os.urandom(6).hex()


def _mqtt_publish_one(host: str, wss_port: int, topic: str, payload: bytes) -> None:
    with _mqtt_open(host, wss_port) as sock:
        sock.settimeout(6)
        _mqtt_connect(sock, _mqtt_client_id())
        # PUBLISH QoS1 + RETAIN, packet id 1; wait PUBACK so a dropped
        # connection is noticed instead of silently losing the memory.
        body = _mqtt_str(topic) + (1).to_bytes(2, "big") + payload
        sock.sendall(_mqtt_packet(3, 0x03, body))
        ptype, _ = _mqtt_read_packet(sock)
        if ptype != 4:
            raise ConnectionError("mqtt puback missing")
        sock.sendall(_mqtt_packet(14, 0, b""))


def _mqtt_publish_retained(topic: str, payload: bytes) -> None:
    errors = []
    for host, wss_port in MEMORY_BROKERS:
        try:
            _mqtt_publish_one(host, wss_port, topic, payload)
        except Exception as exc:  # one broker down must not block others
            errors.append(exc)
    if len(errors) == len(MEMORY_BROKERS):
        raise errors[0]


_MQTT_RETAINED_WAIT = 2.5  # seconds to wait for retained msg after SUBACK


def _mqtt_fetch_one(host: str, wss_port: int, topic: str):
    """Returns ("ok", payload) if a retained snapshot exists, or
    ("empty", None) if the broker answered SUBACK and definitively
    has no retained message. Raises on connection/protocol errors,
    so callers can tell 'no memory stored' apart from 'could not
    check' - publishing over an unchecked broker wipes its copy."""
    with _mqtt_open(host, wss_port) as sock:
        sock.settimeout(4)
        _mqtt_connect(sock, _mqtt_client_id())
        body = (1).to_bytes(2, "big") + _mqtt_str(topic) + bytes([0])
        sock.sendall(_mqtt_packet(8, 0x02, body))
        sock.settimeout(1)
        deadline = time.time() + 6
        suback_at = None
        while time.time() < deadline:
            if suback_at is not None and time.time() - suback_at > _MQTT_RETAINED_WAIT:
                break
            try:
                ptype, pkt = _mqtt_read_packet(sock)
            except (socket.timeout, TimeoutError):
                continue
            if ptype == 9:  # SUBACK: retained PUBLISH follows at once, if any
                if suback_at is None:
                    suback_at = time.time()
                continue
            if ptype == 3 and len(pkt) > 2:  # PUBLISH (retained)
                tlen = int.from_bytes(pkt[:2], "big")
                payload = pkt[2 + tlen:]
                try:
                    sock.sendall(_mqtt_packet(14, 0, b""))
                except Exception:
                    pass
                return "ok", payload
            if ptype is None:
                raise ConnectionError("mqtt fetch closed")
        if suback_at is None:
            raise ConnectionError("mqtt suback missing")
        return "empty", None


def _mqtt_fetch_all(topic: str):
    """Ask EVERY broker in parallel. Returns (snapshots, responded,
    errors): all retained payloads found, how many brokers answered
    (snapshot or confirmed-empty), how many errored/timed out.
    Callers merge ALL snapshots field-by-field: picking only the
    newest by __sync_ts__ lost memory when a wiped/empty snapshot
    (newest ts, published by a bot whose own fetch had failed)
    hid an older full copy on another broker."""
    snapshots: list[bytes] = []
    counts = {"responded": 0, "errors": 0}
    lock = threading.Lock()
    def ask(host, wss_port):
        try:
            status, payload = _mqtt_fetch_one(host, wss_port, topic)
            with lock:
                counts["responded"] += 1
                if status == "ok" and payload:
                    snapshots.append(payload)
        except Exception:
            with lock:
                counts["errors"] += 1
    threads = [threading.Thread(target=ask, args=b, daemon=True)
               for b in MEMORY_BROKERS]
    for t in threads:
        t.start()
    deadline = time.time() + 10
    for t in threads:
        t.join(max(0, deadline - time.time()))
    # threads still running at the cap count as errors
    counts["errors"] += sum(1 for t in threads if t.is_alive())
    return snapshots, counts["responded"], counts["errors"]


def _mqtt_fetch_retained(topic: str) -> bytes | None:
    """Compat wrapper: newest snapshot among all brokers, or None."""
    snapshots, _responded, _errors = _mqtt_fetch_all(topic)
    best, best_ts = None, -1.0
    for raw in snapshots:
        try:
            ts = _safe_float(json.loads(raw.decode()).get("__sync_ts__"))
        except Exception:
            continue
        if ts > best_ts:
            best, best_ts = raw, ts
    return best


JOKES=['چرا کامپیوتر سرما خورد؟ چون پنجره\u200cهاش باز بود!', 'چرا ماهی\u200cها توی آب زندگی می\u200cکنن؟ چون شنا بلد نیستن پرواز کنن!', 'به یارو میگن چرا دیر اومدی؟ میگه خواب موندم، خواب دیدم زود اومدم!', 'چرا مرغ از خیابون رد شد؟ خواست به اون طرف برسه، همین!', 'معلم: چرا تکلیفت رو نیاوردی؟ شاگرد: آقا سگمون خوردش، سگمون هم الان تکلیف بلده!', 'چرا اسکلت\u200cها دروغ نمیگن؟ چون دل و روده ندارن!', 'یه روز یه مورچه میره توی یخچال، در رو می\u200cبنده که گرم بشه!', 'چرا کتاب ریاضی ناراحت بود؟ چون پر از مسئله بود!', 'به ماهی میگن چرا حرف نمی\u200cزنی؟ میگه مگه تو زیر آب حرف می\u200cزنی؟', 'چرا ساعت\u200cها هیچ\u200cوقت گرسنه نمی\u200cشن؟ چون همیشه دارن تیک\u200cتاک می\u200cکنن!', 'دکتر: باید ورزش کنی. بیمار: روزی چند بار از روی مبل بلند می\u200cشم!', 'چرا خیارشورها هیچ\u200cوقت پولدار نمی\u200cشن؟ چون همیشه توی شیشه\u200cان!', 'یه نفر میره دکتر میگه هر جا دست می\u200cزنم درد می\u200cکنه، دکتر میگه انگشتت شکسته!', 'چرا زنبورها موهاشون چسبناکه؟ چون از شانه\u200cی عسلی استفاده می\u200cکنن!', 'به یارو میگن اسمت چیه؟ میگه نمی\u200cدونم، مامانم صدام می\u200cکنه بیا اینجا!', 'چرا دوچرخه نمی\u200cتونه وایسه؟ چون دو تا چرخ داره و خسته\u200cست!', 'یه روز یه حلزون میره مسابقه، آخرش میگن آفرین، رکورد کندترین رو زدی!', 'چرا قهوه هیچ\u200cوقت خوابش نمی\u200cبره؟ چون خودش بیدارکننده\u200cست!', 'معلم: پایتخت فرانسه کجاست؟ شاگرد: همون\u200cجا که برج ایفل وایساده!', 'چرا پرنده\u200cها به جنوب میرن؟ چون پیاده خیلی دوره!', 'یه نفر زنگ می\u200cزنه پیتزافروشی میگه یه پیتزا می\u200cخوام، میگن با چی؟ میگه با موتور بیارین!', 'چرا جارو هیچ\u200cوقت تنها نیست؟ چون همیشه یه خاک\u200cانداز کنارشه!', 'به گربه میگن چرا موش نمی\u200cگیری؟ میگه امروز روز استراحتمه!', 'چرا نانوا همیشه خوشحاله؟ چون کارش با خمیره و ور میاد!', 'یه روز یه سیب میفته رو سر نیوتن، نیوتن میگه آخ، جاذبه!', 'چرا ماشین\u200cها هیچ\u200cوقت مریض نمی\u200cشن؟ چون همیشه روغن می\u200cخورن!', 'به یارو میگن چرا عینک می\u200cزنی؟ میگه چشمام ضعیفه، عینک میگه من قوی\u200cام!', 'چرا ابرها هیچ\u200cوقت دعوا نمی\u200cکنن؟ چون همیشه سبک میان و میرن!', 'یه نفر میره باشگاه، فرداش میگه عضله\u200cهام قهر کردن!', 'چرا پنگوئن\u200cها همیشه کت\u200cوشلوار پوشیدن؟ چون مهمونی یخیه!', 'معلم: دو به علاوه دو؟ شاگرد: آقا بستگی داره توی چه حسابی!', 'چرا ماه هیچ\u200cوقت رژیم نمی\u200cگیره؟ چون هر ماه کامل می\u200cشه!', 'یه روز یه لاک\u200cپشت میره آرایشگاه، میگن بشین، سال دیگه نوبتته!', 'چرا تلفن هیچ\u200cوقت خسته نمی\u200cشه؟ چون همیشه شارژه!', 'به یارو میگن چرا می\u200cدوی؟ میگه دارم از تنبلی فرار می\u200cکنم!', 'چرا درخت\u200cها هیچ\u200cوقت گم نمی\u200cشن؟ چون ریشه دارن!', 'یه نفر میگه من خیلی خوش\u200cشانسم، همون موقع کیف پولش میفته!', 'چرا چتر همیشه آماده\u200cست؟ چون بارون رو پیش\u200cبینی می\u200cکنه!', 'به ماهی قرمز میگن آرزوت چیه؟ میگه یه تنگ بزرگ\u200cتر!', 'چرا مداد هیچ\u200cوقت اشتباه نمی\u200cکنه؟ چون پاک\u200cکن کنارشه!', 'یه روز یه کرم ابریشم میره مهمونی، همه میگن چه پروانه\u200cای شدی!', 'چرا یخچال هیچ\u200cوقت دروغ نمیگه؟ چون همیشه سرده و راسته!', 'معلم: چرا دیر کردی؟ شاگرد: راه مدرسه رو گم کردم، ولی خودم رو پیدا کردم!', 'چرا ستاره\u200cها چشمک می\u200cزنن؟ چون دارن با ماه شوخی می\u200cکنن!', 'یه نفر میره نونوایی میگه نون داری؟ نونوا میگه آره، میگه خوش به حالت!', 'چرا کفش\u200cها هیچ\u200cوقت تنها نمی\u200cرن؟ چون همیشه جفتن!', 'به یارو میگن ساعت چنده؟ میگه وقت رفتنه!', 'چرا بادکنک هیچ\u200cوقت ناراحت نیست؟ چون همیشه پر از هواست و سبکه!', 'یه روز یه خرگوش میره کتابخونه میگه کتاب هویج داری؟', 'چرا قاشق و چنگال دوستن؟ چون سر یه سفره بزرگ شدن!', 'معلم: بزرگ\u200cترین حیوان چیه؟ شاگرد: فیل، البته اگه رژیم نگرفته باشه!', 'چرا آینه هیچ\u200cوقت دروغ نمیگه؟ چون هر چی ببینه همونو نشون میده!', 'یه نفر میگه حافظه\u200cم عالیه، فقط یادم نمیاد چی رو یادم رفته!', 'چرا خورشید هیچ\u200cوقت دیر نمی\u200cکنه؟ چون هر روز سر وقت طلوع می\u200cکنه!', 'به گاو میگن چرا ماما می\u200cکنی؟ میگه دارم مامانم رو صدا می\u200cزنم!', 'چرا صندلی هیچ\u200cوقت خسته نمی\u200cشه؟ چون کارش نشستنه!', 'یه روز یه عنکبوت میره اینترنت، میگه وبم رو پیدا کردم!', 'چرا برف سفیده؟ چون رنگ دیگه\u200cای بهش نمیاد!', 'معلم: آب از چی درست شده؟ شاگرد: از خیس بودن!', 'چرا رادیو هیچ\u200cوقت ساکت نمی\u200cشه؟ چون همیشه حرف داره!', 'یه نفر زنگ می\u200cزنه میگه الو، اون\u200cور میگه نه، این\u200cور!', 'چرا کلید هیچ\u200cوقت گم نمی\u200cشه؟ چون همیشه در رو باز می\u200cکنه و برمی\u200cگرده!', 'به یارو میگن چرا چای رو فوت می\u200cکنی؟ میگه می\u200cخوام خنک بشه، چای میگه من داغم!', 'چرا کوه هیچ\u200cوقت جابه\u200cجا نمی\u200cشه؟ چون سنگینه و تنبله!', 'یه روز یه موش میره باشگاه، گربه میگه آفرین، قوی شدی!', 'چرا دفتر هیچ\u200cوقت تموم نمی\u200cشه؟ چون صفحه\u200cهاش زیاده!', 'معلم: چرا زمین گرده؟ شاگرد: چون مربع بود گوشه\u200cهاش اذیت می\u200cکرد!', 'چرا لامپ همیشه روشنه؟ چون ایده داره!', 'یه نفر میگه من شنا بلدم، فقط آب رو دوست ندارم!', 'چرا پروانه\u200cها رنگی\u200cان؟ چون نقاش طبیعت دوستشون داشته!', 'به یارو میگن چرا می\u200cخندی؟ میگه جوک رو تازه فهمیدم، مال دیروز بود!', 'چرا ساعت دیواری هیچ\u200cوقت نمی\u200cخوابه؟ چون عقربه\u200cهاش بیدارن!', 'یه روز یه اردک میره داروخانه میگه بالم داری؟', 'چرا چمدون همیشه آماده\u200cی سفره؟ چون دلش برای جاده تنگ شده!', 'معلم: جمع سه و چهار؟ شاگرد: هفت، البته اگه یکی قایم نشده باشه!', 'چرا دریا شوره؟ چون ماهی\u200cها گریه کردن!', 'یه نفر میره دکتر میگه خوابم نمی\u200cبره، دکتر میگه کمتر بخواب!', 'چرا توپ همیشه می\u200cپره؟ چون انرژی داره و خوشحاله!', 'به یارو میگن چرا کفشات لنگه\u200cبه\u200cلنگه\u200cست؟ میگه مد جدیده!', 'چرا قند شیرینه؟ چون با چای دوست شده!', 'یه روز یه حلزون سوار لاک\u200cپشت می\u200cشه میگه چه سرعتی!', 'چرا پنجره همیشه بازه؟ چون دلش هوای تازه می\u200cخواد!', 'معلم: چرا تکلیف رو با مداد نوشتی؟ شاگرد: که اشتباهام پاک بشن!', 'چرا آتش هیچ\u200cوقت سردش نمی\u200cشه؟ چون خودش گرمه!', 'یه نفر میگه من خیلی سریع\u200cام، حتی سایه\u200cم جا می\u200cمونه!', 'چرا گل\u200cها خوش\u200cبو\u200cان؟ چون عطر طبیعت رو زدن!', 'به یارو میگن چرا داری می\u200cرقصی؟ میگه آهنگ توی سرم پخش می\u200cشه!', 'چرا نردبون همیشه بالاست؟ چون هدفش آسمونه!', 'یه روز یه قورباغه میره مدرسه، معلم میگه قورقور نکن!', 'چرا چای هیچ\u200cوقت تنها خورده نمی\u200cشه؟ چون قند همراهشه!', 'معلم: پایتخت ایران؟ شاگرد: تهران، با ترافیکش!', 'چرا ماهی\u200cها مدرسه میرن؟ چون می\u200cخوان باهوش بشن، ولی حافظه\u200cشون کوتاهه!', 'یه نفر میره آرایشگاه میگه موهام رو کوتاه کن، آرایشگر میگه کدومش رو؟', 'چرا اسب هیچ\u200cوقت دروغ نمیگه؟ چون همیشه شیهه می\u200cکشه و راسته!', 'به یارو میگن چرا عجله داری؟ میگه دیرم شده، ولی نمی\u200cدونم کجا!', 'چرا جوراب\u200cها همیشه یکی\u200cشون گم می\u200cشه؟ چون اون یکی رفته سفر!', 'یه روز یه زنبور میره دکتر، دکتر میگه نیشت رو دربیار اول!', 'چرا کتاب هیچ\u200cوقت خسته نمی\u200cشه؟ چون داستانش ادامه داره!', 'معلم: چرا خمیازه می\u200cکشی؟ شاگرد: مغزم داره خودش رو خنک می\u200cکنه!', 'چرا باران می\u200cباره؟ چون ابرها دلشون گرفته!', 'یه نفر میگه من رژیمم، فقط نگاه کردن به غذا چاقم می\u200cکنه!', 'چرا در همیشه باز و بسته می\u200cشه؟ چون تصمیمش عوض می\u200cشه!', 'به یارو میگن چرا ساکتی؟ میگه دارم به جوک بعدی فکر می\u200cکنم!', 'چرا پروانه روی گل می\u200cشینه؟ چون گل صندلیشه!', 'یه روز یه مورچه فیل رو می\u200cبینه میگه چقدر بزرگ شدی!', 'چرا نان همیشه گرمه؟ چون تازه از تنور اومده و خوشحاله!', 'معلم: دو دوتا؟ شاگرد: چهارتا، اگه یکی فرار نکنه!', 'چرا ستاره\u200cها شب میان؟ چون روز خوابن!', 'یه نفر زنگ می\u200cزنه رستوران میگه غذا آماده\u200cست؟ میگن نه، تو آماده\u200cای؟', 'چرا کاغذ هیچ\u200cوقت پرواز نمی\u200cکنه؟ چون هواپیما نشده هنوز!', 'به یارو میگن چرا می\u200cخندی به دیوار؟ میگه دیوار جوک گفت!', 'چرا یخ آب می\u200cشه؟ چون خورشید بغلش می\u200cکنه!', 'یه روز یه گربه میره ماهی\u200cگیری، ماهی میگه امروز نوبت منه!', 'چرا مدادرنگی\u200cها دوستن؟ چون با هم نقاشی می\u200cکشن!', 'معلم: چرا دیر اومدی؟ شاگرد: ساعت زنگ زد، منم جواب دادم خوابم!', 'چرا درخت سیب میده؟ چون قول داده!', 'یه نفر میگه حافظه\u200cی گوشی\u200cم پره، عکسای جوک\u200cهام زیاده!', 'چرا باد میاد؟ چون درخت\u200cها دارن دست تکون میدن!', 'به یارو میگن اسمت چیه؟ میگه همونی که مامانم صدام می\u200cکنه!']
# --- AI providers: many free, keyless, OpenAI-compatible hosts ---
# Why so many: on Railway the old sequential chain failed in-room
# (2026-12-24 screenshot) even though free.ai answers in <1s from
# elsewhere - free tiers limit per network/IP and Railway egress is
# shared, so one host can be exhausted/blocked while others work.
# Pollinations anonymous = 100 replies/day per network (402 seen),
# LLM7/Pollinations POST can hang. So providers now RACE in two
# staggered waves: the next provider only fires if the earlier ones
# have not answered yet, first good answer wins. A provider that is
# rate-limited/hanging on Railway can no longer block the rest.
# (name, url, model, extra headers); model None = Pollinations GET.
_AI_WAVE1=[
 ("freeai-fast","https://api.free.ai/v1/chat/completions","auto-fast",None),
 ("ch-at","https://ch.at/v1/chat/completions","gpt-4o",None),
 ("kilo-small","https://api.kilo.ai/api/gateway/chat/completions","kilo-auto/small",None),
 ("ovh-oss","https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions","gpt-oss-120b",None),
 ("apisfreellm","https://api.apisfreellm.com/v1/chat/completions","free-ai",None),
 ("rewind-qwen","https://api.rewind.ai/v1/chat/completions/","qwen/qwen-2.5-7b-instruct",{"Origin":"https://rewind.ai"}),
]
_AI_WAVE2=[
 ("freeai-chat","https://api.free.ai/v1/chat/completions","auto-chat",None),
 ("kilo-free","https://api.kilo.ai/api/gateway/chat/completions","kilo-auto/free",None),
 ("blockrun","https://blockrun.ai/api/v1/chat/completions","nvidia/nemotron-3.5-lightning",None),
 ("ovh-qwen","https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions","Qwen3.5-397B-A17B",None),
 ("rewind-4omini","https://api.rewind.ai/v1/chat/completions/","gpt-4o-mini",{"Origin":"https://rewind.ai"}),
 ("llm7-codestral","https://api.llm7.io/v1/chat/completions","codestral-latest",None),
 ("freeai-mistral","https://api.free.ai/v1/chat/completions","mistral",None),
 ("kilo-openrouter","https://api.kilo.ai/api/gateway/chat/completions","openrouter/free",None),
 ("llm7-oss","https://api.llm7.io/v1/chat/completions","gpt-oss:20b",None),
 ("pollinations","https://text.pollinations.ai/openai","openai-fast",None),
 ("pollinations-get","https://text.pollinations.ai/",None,None),
]
AI_SYSTEM="تو ربات هایرایز علیرضا هستی. فارسی، برادرانه و کوتاه جواب بده، حداکثر ۴۵۰ کاراکتر، بدون مارک‌داون."
def _local_answer(q):
    q=q.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹","0123456789"))
    if q in ("ساعت","ساعت چنده","وقت"): return "ساعت "+datetime.datetime.now().strftime("%H:%M")+" هست داداش ⏰"
    if q in ("تاریخ","امروز چندمه"): return "امروز "+datetime.date.today().isoformat()+" هست داداش 📅"
    # instant small-talk: never depends on any AI host being up
    _chat={"سلام":"سلام داداش ❤️ خوبی؟","سلام داداش":"سلام عزیزم ❤️","خوبی":"مرسی داداش، خوبم ❤️ تو خوبی؟",
     "چطوری":"خوبم داداش ❤️ تو چطوری؟","اسمت چیه":"من ربات علیرضام داداش 🤖","کی هستی":"ربات علیرضام داداش 🤖",
     "مرسی":"قربونت داداش ❤️","ممنون":"قربونت داداش ❤️","خداحافظ":"خداحافظ داداش ❤️","بای":"بای داداش ❤️"}
    if q in _chat: return _chat[q]
    m=re.fullmatch(r"([0-9.]+)\s*([+\-*/x×])\s*([0-9.]+)",q)
    if m and len(q)<30:
        a,b=float(m.group(1)),float(m.group(3)); op=m.group(2)
        try: r={"+":a+b,"-":a-b,"*":a*b,"x":a*b,"×":a*b,"/":a/b}[op]
        except Exception: return "تقسیم بر صفر نمی‌شه داداش 😅"
        return f"{q} = {r:g} داداش ✅"
    return None
_AI_BAD=("free limit reached","payment required","rate limit","too many requests",
 "unauthorized","api key required","<html","<!doctype","insufficient_quota","quota exceeded")
def _ai_clean(text):
    if not isinstance(text,str): return None
    text=re.sub(r"<think>.*?</think>","",text,flags=re.S)
    text=re.sub(r"[*_`#>]+","",text).strip()
    if len(text)<2 or any(b in text.lower() for b in _AI_BAD): return None
    return text[:450]
def _ai_one(provider,msgs,timeout):
    name,url,model,extra=provider
    try:
        headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}
        if extra: headers.update(extra)
        if model is None:  # Pollinations plain-text GET
            flat=AI_SYSTEM+"\n"+"\n".join(m["content"] for m in msgs[1:])
            req=urllib.request.Request(url+urllib.parse.quote(flat[:1500]),headers=headers)
            with urllib.request.urlopen(req,timeout=timeout) as r:
                return _ai_clean(r.read().decode(errors="ignore"))
        headers["Content-Type"]="application/json"
        # Optional own key (e.g. an Iranian gateway) via Railway
        # Variables only - never hardcode a key in this file.
        key=os.environ.get("AI_API_KEY","").strip()
        if key and name=="custom": headers["Authorization"]="Bearer "+key
        data=json.dumps({"model":model,"messages":msgs,"max_tokens":400,"temperature":0.7}).encode()
        req=urllib.request.Request(url,data=data,headers=headers)
        with urllib.request.urlopen(req,timeout=timeout) as r:
            out=json.loads(r.read().decode(errors="ignore"))
        msg=(out.get("choices") or [{}])[0].get("message") or {}
        content=msg.get("content")
        if isinstance(content,list):
            content=" ".join(str(c.get("text","")) for c in content if isinstance(c,dict))
        return _ai_clean(content)
    except Exception as e:
        print("[ai]",name,e); return None
def _ai_race(providers,msgs,deadline,per_timeout,stagger=1.2):
    """Staggered race: provider i fires after i*stagger seconds only
    if nobody has answered yet; first good answer wins."""
    import concurrent.futures as _cf
    done=threading.Event()
    def run(i,provider):
        if i and done.wait(i*stagger): return None
        if done.is_set(): return None
        ans=_ai_one(provider,msgs,per_timeout)
        if ans: done.set()
        return ans
    pool=_cf.ThreadPoolExecutor(max_workers=max(1,len(providers)))
    try:
        futs=[pool.submit(run,i,p) for i,p in enumerate(providers)]
        end=time.time()+deadline; pending=set(futs)
        while pending and time.time()<end:
            finished,pending=_cf.wait(pending,timeout=max(0.1,end-time.time()),
                                       return_when=_cf.FIRST_COMPLETED)
            for f in finished:
                try: ans=f.result()
                except Exception: ans=None
                if ans: return ans
        return None
    finally:
        done.set(); pool.shutdown(wait=False,cancel_futures=True)
def _ai_call(q,history):
    msgs=[{"role":"system","content":AI_SYSTEM}]+list(history or [])+[{"role":"user","content":q}]
    wave1=list(_AI_WAVE1)
    base=os.environ.get("AI_BASE_URL","").strip().rstrip("/")
    if base:  # owner's own (e.g. Iranian) gateway, if configured
        wave1.insert(0,("custom",base+"/chat/completions",
                        os.environ.get("AI_MODEL","auto").strip() or "auto",None))
    ans=_ai_race(wave1,msgs,deadline=14,per_timeout=12)
    if ans: return ans
    ans=_ai_race(_AI_WAVE2,msgs,deadline=18,per_timeout=15)
    if ans: return ans
    time.sleep(2)  # brief pause, then one last wave-1 retry
    ans=_ai_race(wave1,msgs,deadline=12,per_timeout=10,stagger=0.6)
    if ans: return ans
    return "داداش الان هوش مصنوعی جواب نمی‌ده، یه کم دیگه بپرس ❤️"

class Bot(BaseBot):
    """Memory-first: self.memory = {"rooms": {room_id: {...}},
    "com_spots": {room_id: spot}, "__sync_ts__": ts}
    Local file (POINTS_FILE, atomic write) is primary; MQTT retained
    snapshot (per-bot obscure topic, no secrets) restores memory for
    bots without a volume. Newer timestamp wins, rooms are unioned.
    com_spots is the permanent per-room registry of @bot com spots:
    never pruned, union-merged, so returning to ANY previously
    visited room (after any number of moves) restores that room's
    exact com spot."""
    def __init__(self):
        super().__init__()
        self.room_name=""; self.room_owner_id=""; self.bot_id=""; self.session_room_id=""
        self._sync_timer=None; self._sync_lock=threading.Lock(); self.bot_username=os.environ.get("BOT_USERNAME","").strip().lower(); self._ai_last={}; self._ai_hist={}; self._ai_sem=asyncio.Semaphore(3)
        self._seen_dm_ids=_SeenIds(); self._dm_busy=set(); self._dm_last={}; self._dm_locks={}; self._dm_baseline=set(); self._dm_last_event={}; self._dm_poll_task=None; self._dm_poll_baseline=False; self._dm_poll_cycle=0; self._dm_attempts={}; self._dm_retry_after={}; self._welcomed_at={}; self._present_ids=set(); self._left_at={}; self._pos_task=None; self._restore_failed=False; self._last_pos_save=0.0; self._walk_gen=0
        self._dance_idx=0; self._dance_task=None; self._dance_wake=None; self._dance_hold=0; self.positions={}; self._walk_task=None
        self.locked={}; self.muted_users=set(); self._lok_tasks={}
        self._spam_task=None
        self._user_dance_tasks={}; self._user_dance_nums={}
        # Memory-restore state. _remote_ready=False means "we have not
        # yet merged the MQTT retained snapshots after this (re)start":
        # until then NOTHING is published to MQTT (publishing a fresh
        # container's empty/stale memory over the retained copy is
        # what wiped some bots' memory after deploys) and the spawn
        # point is never saved as last_pos. Local file saves still
        # happen; the publish is queued via _sync_dirty.
        self._remote_ready=not MEMORY_SYNC; self._sync_dirty=False; self._sync_failures=0
        self._restoring=True; self._com_since_start=False; self._started_at=time.time()
        self._remote_task=None; self._remote_attempts=0; self._restore_dest_used=None
        self.memory={"rooms":{},"bot_admins":{},"bot_admins_ts":0,"com_spots":{},"__sync_ts__":0}
        try:
            with open(POINTS_FILE,encoding="utf-8") as fh:
                loaded=json.load(fh)
            if isinstance(loaded,dict):
                if isinstance(loaded.get("rooms"),dict): self.memory["rooms"]=loaded["rooms"]
                if isinstance(loaded.get("bot_admins"),dict): self.memory["bot_admins"]=loaded["bot_admins"]
                self.memory["bot_admins_ts"]=_safe_float(loaded.get("bot_admins_ts"))
                if isinstance(loaded.get("com_spots"),dict): self.memory["com_spots"]=loaded["com_spots"]
                self.memory["__sync_ts__"]=_safe_float(loaded.get("__sync_ts__"))
        except Exception:
            # Keep a corrupt file aside instead of overwriting it on
            # the next save; MQTT merge restores memory meanwhile.
            try:
                if os.path.getsize(POINTS_FILE)>0 and not os.path.exists(POINTS_FILE+".corrupt"):
                    with open(POINTS_FILE,"rb") as src, open(POINTS_FILE+".corrupt","wb") as dst:
                        dst.write(src.read())
            except Exception: pass
        self._backfill_com_spots()

    # ---------- memory ----------
    def _room_key(self):
        # NEVER the bare room-owner id: two rooms with the same
        # owner would share one spot/points slot and overwrite
        # each other. Composite owner+name is the last resort.
        if ROOM_ID: return ROOM_ID
        if getattr(self,"session_room_id",""): return self.session_room_id
        if self.room_owner_id or self.room_name:
            return f"{self.room_owner_id}:{self.room_name}"
        return "default"
    def _room(self):
        rooms=self.memory.setdefault("rooms",{})
        return rooms.setdefault(self._room_key(),{"welcomes":0,"visitors":{}})
    def _com_spots(self):
        spots=self.memory.setdefault("com_spots",{})
        if not isinstance(spots,dict): spots={}; self.memory["com_spots"]=spots
        return spots
    def _backfill_com_spots(self):
        """Migration: every room's existing home (@bot com spot from
        before the registry existed) becomes a permanent com_spot.
        Newer ts wins; nothing is ever removed here."""
        spots=self._com_spots()
        for room_key,room in (self.memory.get("rooms") or {}).items():
            if not isinstance(room,dict): continue
            home=room.get("home")
            if not _valid_pos(home): continue
            cur=spots.get(room_key)
            if not _valid_pos(cur) or _safe_float(home.get("ts"))>_safe_float(cur.get("ts")):
                spots[room_key]=dict(home)
        return spots
    def _prune_visitors(self):
        # Visitors grow forever; an unbounded snapshot eventually
        # exceeds broker packet limits and sync silently stops.
        # Keep the 300 most recent per room. com_spots/points/home
        # are NEVER pruned.
        try:
            for room in (self.memory.get("rooms") or {}).values():
                if not isinstance(room,dict): continue
                visitors=room.get("visitors")
                if isinstance(visitors,dict) and len(visitors)>300:
                    keep=sorted(visitors.items(),
                                key=lambda kv:_safe_float((kv[1] or {}).get("last_join")) if isinstance(kv[1],dict) else 0,
                                reverse=True)[:300]
                    room["visitors"]=dict(keep)
        except Exception: pass
    def _save(self,sync=True,bump_ts=True):
        if bump_ts: self.memory["__sync_ts__"]=time.time()
        self._prune_visitors()
        try:
            d=os.path.dirname(os.path.abspath(POINTS_FILE)); os.makedirs(d,exist_ok=True)
            tmp=POINTS_FILE+".tmp"
            with open(tmp,"w",encoding="utf-8") as fh:
                json.dump(self.memory,fh,ensure_ascii=False); fh.flush(); os.fsync(fh.fileno())
            os.replace(tmp,POINTS_FILE)
            try:
                dfd=os.open(d,os.O_RDONLY); os.fsync(dfd); os.close(dfd)
            except Exception: pass
        except Exception as e: print("[memory] save failed",e)
        if sync and MEMORY_SYNC:
            if self.bot_id and self._remote_ready: self._schedule_sync()
            else: self._sync_dirty=True  # publish after remote merge
    def _sync_payload(self):
        try:
            mem=json.loads(json.dumps(self.memory,ensure_ascii=False))
            for room in (mem.get("rooms") or {}).values():
                if isinstance(room,dict) and isinstance(room.get("visitors"),dict) and len(room["visitors"])>30:
                    keep=sorted(room["visitors"].items(),
                                key=lambda kv:_safe_float((kv[1] or {}).get("last_join")) if isinstance(kv[1],dict) else 0,
                                reverse=True)[:30]
                    room["visitors"]=dict(keep)
            return json.dumps(mem,ensure_ascii=False).encode()
        except Exception:
            return json.dumps(self.memory,ensure_ascii=False).encode()
    def _publish_payload(self,topic,payload):
        try:
            _mqtt_publish_retained(topic,payload); self._sync_failures=0
        except Exception as e:
            print("[memory] sync failed",e)
            self._sync_dirty=True; self._sync_failures+=1
            if self._sync_failures<=20 and self._remote_ready:
                timer=threading.Timer(30,self._flush_sync_now); timer.daemon=True; timer.start()
    def _schedule_sync(self):
        if not self._remote_ready:
            self._sync_dirty=True; return
        with self._sync_lock:
            if self._sync_timer: self._sync_timer.cancel()
            payload=self._sync_payload()
            topic=_memory_topic(self.bot_id)
            self._sync_dirty=False
            def pub(): self._publish_payload(topic,payload)
            self._sync_timer=threading.Timer(2,pub); self._sync_timer.daemon=True; self._sync_timer.start()
    def _flush_sync_now(self):
        """Publish the memory snapshot immediately (no 2s debounce):
        used right after @bot com so the spot survives even if the
        bot is moved/restarted a second later. Non-blocking. Before
        the remote merge completes this only queues the publish -
        the retained snapshot must never be overwritten by memory
        that has not absorbed it yet."""
        if not MEMORY_SYNC: return None
        if not self.bot_id or not self._remote_ready:
            self._sync_dirty=True; return None
        with self._sync_lock:
            if self._sync_timer: self._sync_timer.cancel(); self._sync_timer=None
            payload=self._sync_payload()
            topic=_memory_topic(self.bot_id)
            self._sync_dirty=False
        t=threading.Thread(target=self._publish_payload,args=(topic,payload),daemon=True); t.start(); return t
    def _merge_room(self,local,remote,remote_newer):
        """Field-level merge of one room: a stale/partial snapshot must
        never erase home/last_pos/points (that made the bot forget its
        spot after a restart). home/last_pos: newer ts wins. points/
        visitors: union. Scalar settings: newer snapshot wins."""
        if not isinstance(local,dict): return remote if isinstance(remote,dict) else {}
        if not isinstance(remote,dict): return local
        out=dict(remote) if remote_newer else dict(local)
        other=local if remote_newer else remote
        for k,v in other.items(): out.setdefault(k,v)
        for key in ("home","last_pos"):
            lv,rv=local.get(key),remote.get(key)
            cands=[v for v in (lv,rv) if _valid_pos(v)]
            if cands: out[key]=max(cands,key=lambda v:_safe_float(v.get("ts")))
            elif key in out and not _valid_pos(out.get(key)): out.pop(key,None)
        for key in ("points","visitors"):
            merged={}
            for src in (remote,local) if not remote_newer else (local,remote):
                if isinstance(src.get(key),dict): merged.update(src[key])
            if merged: out[key]=merged
        try: out["welcomes"]=max(int(local.get("welcomes") or 0),int(remote.get("welcomes") or 0))
        except Exception: pass
        return out
    @staticmethod
    def _admins_stamp(mem):
        # When the admin list last CHANGED. Old snapshots have no
        # stamp: fall back to sync ts only if they actually carry
        # admins, so an old empty snapshot can never wipe the list.
        stamp=_safe_float((mem or {}).get("bot_admins_ts"))
        if stamp: return stamp
        if isinstance((mem or {}).get("bot_admins"),dict) and mem["bot_admins"]:
            return _safe_float(mem.get("__sync_ts__"))
        return 0.0
    def _merge_snapshot(self,remote,base_ts):
        """Union one remote snapshot into local memory, field by
        field. Nothing present on either side is ever erased:
        rooms/com_spots/points/visitors union, home/last_pos newer
        spot-ts wins, admins by last-change stamp, scalar room
        settings from the newer snapshot."""
        if not isinstance(remote,dict) or not isinstance(remote.get("rooms"),dict): return False
        remote_newer=_safe_float(remote.get("__sync_ts__"))>base_ts
        rooms={}
        local_rooms=self.memory.get("rooms") or {}
        for k in set(local_rooms)|set(remote["rooms"]):
            rooms[k]=self._merge_room(local_rooms.get(k),remote["rooms"].get(k),remote_newer)
        admins=self.memory.get("bot_admins") or {}
        admins_ts=_safe_float(self.memory.get("bot_admins_ts"))
        if isinstance(remote.get("bot_admins"),dict) and self._admins_stamp(remote)>self._admins_stamp(self.memory):
            admins=dict(remote["bot_admins"]); admins_ts=self._admins_stamp(remote)
        # com_spots: union of every room ever com'd in, newer ts
        # per room wins; a stale/partial snapshot can never erase
        # another room's spot. Remote rooms' home also backfills.
        spots={}
        for src in (self.memory.get("com_spots"),remote.get("com_spots")):
            if not isinstance(src,dict): continue
            for k,v in src.items():
                if not _valid_pos(v): continue
                cur=spots.get(k)
                if not _valid_pos(cur) or _safe_float(v.get("ts"))>_safe_float(cur.get("ts")):
                    spots[k]=dict(v)
        ts=max(_safe_float(self.memory.get("__sync_ts__")),_safe_float(remote.get("__sync_ts__")))
        self.memory={"rooms":rooms,"bot_admins":admins,"bot_admins_ts":admins_ts,"com_spots":spots,"__sync_ts__":ts}
        self._backfill_com_spots()
        return True
    def _memory_rich(self):
        return bool(self._com_spots()) or any(
            isinstance(r,dict) and (_valid_pos(r.get("home")) or r.get("points"))
            for r in (self.memory.get("rooms") or {}).values())
    async def _load_remote(self):
        """Fetch retained snapshots from ALL brokers and union-merge
        every one. Returns True when it is safe to publish again
        (>=2 brokers answered, so the merged union is a superset of
        what publishing would overwrite). Until then publishing
        stays gated and a background loop keeps retrying - a bot
        without a volume must never overwrite its only memory copy
        with a fresh container's empty memory."""
        if not MEMORY_SYNC:
            self._remote_ready=True; return True
        if not self.bot_id:
            self.bot_id=str(getattr(getattr(self,"highrise",None),"my_id","") or "")
        if not self.bot_id: return False
        self._remote_attempts+=1
        try:
            snapshots,responded,errors=await asyncio.wait_for(
                asyncio.to_thread(_mqtt_fetch_all,_memory_topic(self.bot_id)),timeout=12)
        except Exception as e:
            print("[memory] remote load failed",e); return False
        base_ts=_safe_float(self.memory.get("__sync_ts__"))
        parsed=[]
        for raw in snapshots:
            try:
                remote=json.loads(raw.decode())
                if isinstance(remote,dict): parsed.append(remote)
            except Exception: pass
        # oldest first, so newer snapshots win scalar settings
        parsed.sort(key=lambda r:_safe_float(r.get("__sync_ts__")))
        merged=0
        for remote in parsed:
            if self._merge_snapshot(remote,base_ts): merged+=1
        if merged: self._save(sync=False,bump_ts=False)
        need=min(2,len(MEMORY_BROKERS))
        ready=responded>=need and (merged>0 or self._memory_rich()
                                   or responded>=len(MEMORY_BROKERS))
        if not ready and self._remote_attempts>=6 and responded>=1 and (merged or self._memory_rich()):
            # One broker keeps answering and we already absorbed its
            # snapshot (or local volume memory is the truth): accept
            # rather than never syncing again.
            ready=True
        print(f"[memory] remote load attempt={self._remote_attempts} snapshots={merged} responded={responded} errors={errors} ready={ready}")
        if ready:
            self._remote_ready=True; self._remote_attempts=0
            # Heal every broker with the merged union (also flushes
            # anything queued while gated, e.g. a com spot).
            self._save(sync=False)
            self._flush_sync_now()
        return ready
    def _maybe_late_restore(self):
        """Remote memory arrived after on_start already gave up on a
        saved spot (or walked to a stale one): go to the real com
        spot now, unless the owner already com'd the bot since
        start (his newest instruction wins)."""
        if self._com_since_start or time.time()-self._started_at>900: return False
        dest=self._restore_dest()
        if not _valid_pos(dest): return False
        key=(dest["x"],dest["y"],dest["z"])
        if key==self._restore_dest_used and not self._restore_failed: return False
        pos=self.positions.get(self.bot_id)
        if isinstance(pos,Position) and ((pos.x-dest["x"])**2+(pos.z-dest["z"])**2)**0.5<=0.85 and abs(pos.y-dest["y"])<=0.51:
            self._restore_dest_used=key; return False
        print("[restore] late memory merge, walking to saved spot",dest)
        self._restore_failed=False; self._restore_dest_used=key
        self._start_walk_home(Position(dest["x"],dest["y"],dest["z"],dest.get("facing","FrontRight")))
        return True
    async def _remote_retry_loop(self):
        for _ in range(40):
            await asyncio.sleep(15)
            if self._remote_ready: return
            try:
                if await self._load_remote():
                    # Settings that only existed in remote memory
                    # (self-dance choice, active spam) apply now.
                    self._dance_idx=self._saved_dance_idx()
                    if self._spam_state()["active"] and (not self._spam_task or self._spam_task.done()):
                        self._start_spam()
                    self._maybe_late_restore(); return
            except Exception as e: print("[memory] remote retry failed",e)
        print("[memory] remote load gave up; publishing stays gated, local file only")
    def _ensure_remote_retry(self):
        if self._remote_ready or not MEMORY_SYNC: return
        if not self._remote_task or self._remote_task.done():
            self._remote_task=asyncio.create_task(self._remote_retry_loop())

    # ---------- helpers ----------
    async def _send_long(self,send,text,retries=3,limit=450):
        chunks=[];cur=""
        for line in text.split("\n"):
            while len(line)>limit:
                if cur: chunks.append(cur);cur=""
                chunks.append(line[:limit]);line=line[limit:]
            if cur and len(cur)+len(line)+1>limit: chunks.append(cur);cur=line
            else: cur=(cur+"\n"+line) if cur else line
        if cur: chunks.append(cur)
        sent=0
        for c in chunks:
            for _try in range(max(1,retries)):
                try:
                    res=await asyncio.wait_for(send(c),timeout=10)
                    # SDK send_message returns an Error object instead
                    # of raising; counting it as sent hid real DM
                    # failures (rent text "sent" but never arrived).
                    if res is not None and type(res).__name__=="Error":
                        raise RuntimeError(getattr(res,"message",str(res)))
                    sent+=1; break
                except Exception as e:
                    print(f"[send] chunk failed try={_try} err={e!r}",flush=True)
                    await asyncio.sleep(0.5*(_try+1))
        return sent
    def _welcome_text(self,username):
        return WELCOME_TEMPLATE.format(username=username,room_name=(self.room_name or "").strip() or "ما")
    def _is_self(self,user):
        # The OWNER is never "self": even if bot_id/bot_username were
        # somehow misresolved to the owner, he still gets welcomed
        # (and his commands are not mistaken for the bot's own).
        if self._is_owner(user): return False
        if self.bot_id and str(user.id)==str(self.bot_id): return True
        uname=(user.username or "").lower()
        return bool(uname and self.bot_username and uname==self.bot_username)
    def _record_visit(self,user):
        # Bookkeeping must NEVER block the welcome itself: a malformed
        # memory snapshot (e.g. from MQTT sync) used to raise here,
        # before the chat was ever sent, and the welcome was lost.
        try:
            room=self._room()
            try: room["welcomes"]=int(room.get("welcomes") or 0)+1
            except Exception: room["welcomes"]=1
            visitors=room.get("visitors")
            if not isinstance(visitors,dict): visitors={}; room["visitors"]=visitors
            v=visitors.get(str(user.id))
            if not isinstance(v,dict): v={"username":user.username or "","joins":0}; visitors[str(user.id)]=v
            v["username"]=user.username or v.get("username","")
            try: v["joins"]=int(v.get("joins") or 0)+1
            except Exception: v["joins"]=1
            v["last_join"]=time.time()
            self._save()
        except Exception as e: print("[welcome] record failed",e)
    async def _send_welcome(self,user,source):
        # Retry: a single transient chat failure (rate limit while
        # spam/dance messages are flying, reconnect blip) used to
        # swallow the welcome silently forever.
        await asyncio.sleep(1)
        for attempt,delay in enumerate((0,1.5,3)):
            if delay: await asyncio.sleep(delay)
            try:
                await self.highrise.chat(self._welcome_text(user.username or ""))
                print(f"[welcome] sent @{user.username} via {source}")
                return
            except Exception as e:
                print(f"[welcome] attempt {attempt+1} failed @{user.username}: {e}")
        # All attempts failed: clear the dedupe mark so a rejoin (or
        # the missed-join recovery below) can try again.
        self._welcomed_at.pop(str(user.id),None)
    def _queue_welcome(self,user,source="join"):
        # Dedupe duplicate join events (server can fire join twice,
        # and join+first-move/chat recovery can race): one welcome
        # per arrival. Leaving clears the mark, so a real rejoin is
        # welcomed again; the 15s window also expires on its own.
        now=time.time(); uid=str(user.id)
        if now-self._welcomed_at.get(uid,0)<15:
            print(f"[welcome] duplicate suppressed @{user.username} via {source}")
            return False
        self._welcomed_at[uid]=now
        self._record_visit(user)
        asyncio.create_task(self._send_welcome(user,source))
        return True
    def _recover_missed_join(self,user,source):
        # If the join event was missed (user entered while the bot
        # was reconnecting/starting), their first move/chat proves
        # they are here: welcome them then. Users already present
        # when the bot started are seeded in on_start, so they are
        # NOT welcomed mid-stay, and a stray move right after a
        # leave does not re-welcome someone who just left.
        uid=str(user.id)
        if uid in self._present_ids or self._is_self(user): return
        self._present_ids.add(uid)
        if time.time()-self._left_at.get(uid,0)<5: return
        print(f"[welcome] missed join recovered @{user.username} via {source}")
        self._queue_welcome(user,source)

    # ---------- bot self-dance loop ----------
    def _saved_dance_idx(self):
        try:
            idx=int(self._room().get("self_dance",0))
        except Exception:
            idx=0
        return idx if 0<=idx<len(SELF_DANCES) else 0
    def _start_dance_loop(self):
        """Start (once) the loop that keeps the bot itself dancing:
        send current emote, wait its duration, repeat forever.
        !دنس بعدی wakes it so the new dance starts immediately."""
        if self._dance_wake is None: self._dance_wake=asyncio.Event()
        if self._dance_task and not self._dance_task.done():
            self._dance_wake.set(); return
        async def _loop():
            while True:
                if self._dance_hold>0:
                    await asyncio.sleep(0.5); continue
                name,emote_id,duration=SELF_DANCES[self._dance_idx]
                ok=True
                try: await self.highrise.send_emote(emote_id)
                except Exception as e:
                    ok=False; print("[dance]",emote_id,e)
                try:
                    await asyncio.wait_for(self._dance_wake.wait(),
                                           timeout=duration if ok else 5)
                except (asyncio.TimeoutError,TimeoutError):
                    pass
                self._dance_wake.clear()
        self._dance_task=asyncio.create_task(_loop())
    async def _next_dance(self):
        self._dance_idx=(self._dance_idx+1)%len(SELF_DANCES)
        self._room()["self_dance"]=self._dance_idx; self._save()
        self._start_dance_loop()  # wakes loop -> new emote right away
        name=SELF_DANCES[self._dance_idx][0]
        await self._chat(f"دنس ربات شد: {name}")


    # ---------- player dances (numbered, looping, silent) ----------
    # Old behavior: typing 1-230 loops that emote on the caller until
    # stop/استاپ/!stop/0 or a new number; NO chat confirmation at all
    # (silent). A bot can only make a player perform an emote the
    # player owns (or that is free) - a refused first send starts no
    # loop. Repeat interval = emote duration clamped to 3-30s so
    # short emotes do not flood the room. Max 20 loops at once.
    MAX_USER_DANCE_LOOPS=20
    def _stop_user_dance(self,user_id):
        task=self._user_dance_tasks.pop(user_id,None)
        self._user_dance_nums.pop(user_id,None)
        if task and not task.done():
            task.cancel(); return True
        return False
    async def _start_user_dance(self,user,num,emote_id,duration):
        """Returns "ok", "cap" (too many loops) or "error" (refused).
        First emote is sent immediately and awaited, so a refusal is
        known here instead of being swallowed inside the loop task."""
        if user.id not in self._user_dance_tasks:
            active=sum(1 for t in self._user_dance_tasks.values() if not t.done())
            if active>=self.MAX_USER_DANCE_LOOPS: return "cap"
        self._stop_user_dance(user.id)
        interval=max(2.5,min(float(duration or 5)*0.92,28.0))
        try:
            await asyncio.wait_for(self.highrise.send_emote(emote_id,user.id),timeout=10)
        except Exception as exc:  # e.g. player does not own this emote
            print(f"[dance] #{num} {emote_id} refused for @{user.username}: {exc!r}",flush=True)
            return "error"
        async def _loop():
            try:
                while True:
                    await asyncio.sleep(interval)
                    # Never give up on a transient refusal/timeout:
                    # keep re-emoting until stop/new number/leave.
                    # (Breaking here made dances suddenly stop.)
                    try:
                        await asyncio.wait_for(self.highrise.send_emote(emote_id,user.id),timeout=10)
                    except asyncio.CancelledError:
                        raise
                    except Exception as exc:
                        print(f"[dance] loop #{num} {emote_id} retry for @{user.username}: {exc!r}",flush=True)
                        await asyncio.sleep(1)
            except asyncio.CancelledError:
                raise
            finally:
                if self._user_dance_tasks.get(user.id) is asyncio.current_task():
                    self._user_dance_tasks.pop(user.id,None)
                    self._user_dance_nums.pop(user.id,None)
        self._user_dance_tasks[user.id]=asyncio.create_task(_loop())
        self._user_dance_nums[user.id]=num
        return "ok"
    async def _player_dance_cmd(self,user,msg):
        """Number / stop / دنس handling. True if consumed. Silent:
        never chats (old _silent_room_reply dropped dance replies)."""
        low=msg.strip().lower()
        if low in ("دنس","!dance","dance"):
            # Old behavior (not random): the BOT itself dances. New bot
            # already loops its chosen self-dance, so just re-emote it
            # right now (unless held while walking home).
            if self._dance_hold<=0: self._start_dance_loop()
            return True
        if low in ("دنس‌ها","دنسها","!emotes","لیست دنس"):
            return True  # count/how-to is in !help; stay silent
        if low in ("stop","استاپ","!stop"):
            self._stop_user_dance(user.id); return True
        num_text=msg.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789"))
        if num_text.isascii() and num_text.isdigit() and len(num_text)<=4:
            num=int(num_text)
            if num==0:
                self._stop_user_dance(user.id); return True
            if 1<=num<=len(EMOTES) or num in EMOTE_ALIASES:
                name,emote_id,duration=EMOTE_ALIASES.get(num) or EMOTES[num-1]
                await self._start_user_dance(user,num,emote_id,duration)
            # out of range: silent too (old reply was dropped)
            return True
        return False

    # ---------- go / com ----------
    def _is_owner(self,user):
        return user.id==OWNER_ID or (user.username or "").lower()==OWNER_USERNAME.lower()
    def _admins(self):
        # bot admins: GLOBAL per bot (not per room), {user_id: username}
        # in memory file + MQTT sync (ids/usernames only, no secrets)
        a=self.memory.setdefault("bot_admins",{})
        if not isinstance(a,dict): a={}; self.memory["bot_admins"]=a
        return a
    def _is_bot_admin(self,user):
        admins=self._admins()
        if str(user.id) in admins: return True
        uname=(user.username or "").lower()
        return bool(uname) and any(str(v).lower()==uname for v in admins.values())
    async def _is_admin(self,user):
        # bot owner, bot admins (same powers as owner), room owner/admins
        if self._is_owner(user) or self._is_bot_admin(user): return True
        if self.room_owner_id and user.id==self.room_owner_id: return True
        try:
            perm=await asyncio.wait_for(self.highrise.get_room_privilege(user.id),timeout=5)
            return bool(getattr(perm,"moderator",None) or getattr(perm,"designer",None))
        except Exception: return False
    async def _room_users(self):
        try:
            r=await asyncio.wait_for(self.highrise.get_room_users(),timeout=5)
            out=[]
            for u,pos in getattr(r,"content",None) or []:
                if isinstance(pos,Position): self.positions[u.id]=pos
                out.append((u,pos))
            return out
        except Exception: return []
    async def _find(self,name):
        name=(name or "").strip().lstrip("@").lower()
        for u,pos in await self._room_users():
            if (u.username or "").lower()==name or u.id==name: return u,pos
        return None,None
    async def _pos_of(self,user):
        for u,pos in await self._room_users():
            if u.id==user.id and isinstance(pos,Position): return pos
        return self.positions.get(user.id)
    def _reply_send(self):
        sink=_REPLY_SINK.get()
        if sink is not None: return sink
        return lambda m:self.highrise.chat(m)
    async def _chat(self,text):
        for _try in range(3):
            try:
                res=await asyncio.wait_for(self._reply_send()(text),timeout=10)
                if res is not None and type(res).__name__=="Error":
                    raise RuntimeError(getattr(res,"message",str(res)))
                return
            except Exception as e:
                print(f"[chat] send failed try={_try} err={e!r}",flush=True)
                await asyncio.sleep(0.5*(_try+1))
    async def _resolve_bot_username(self):
        """SessionMetadata has NO username field - find our own name by
        matching session user_id in the room list, then the web API.
        Without this @CJ.AZ.x com and mentions can never match us."""
        if self.bot_username: return self.bot_username
        if not self.bot_id:
            self.bot_id=str(getattr(self.highrise,"my_id","") or "")
        if self.bot_id:
            for u,_pos in await self._room_users():
                if u.id==self.bot_id and u.username:
                    self.bot_username=u.username.lower(); return self.bot_username
            try:
                webapi=getattr(self,"webapi",None)
                if webapi is not None:
                    resp=await asyncio.wait_for(webapi.get_user(self.bot_id),timeout=5)
                    self.bot_username=(resp.user.username or "").lower()
            except Exception: pass
        return self.bot_username
    def _restore_dest(self):
        """Spawn spot for THIS room: the exact @bot com spot saved
        for this room is authoritative and permanent - a newer
        last_pos (bot later moved/teleported elsewhere in the room,
        spawn point, ...) must never override it. Only a room that
        was never com'd in falls back to its last standing spot."""
        self._backfill_com_spots()
        spot=self._com_spots().get(self._room_key())
        if _valid_pos(spot): return spot
        room=self._room()
        if _valid_pos(room.get("home")): return room["home"]
        # Room-key changed for the SAME room (e.g. HIGHRISE_ROOM_ID
        # set to the world id instead of ownedRoomId): recover the
        # com spot by exact room name, but only when unambiguous -
        # two same-named rooms must never steal each other's spot.
        if self.room_name:
            all_spots=[v for v in self._com_spots().values() if _valid_pos(v)]
            matches=[v for v in all_spots
                     if (v.get("room_name") or "")==self.room_name
                     or (not v.get("room_name") and len(all_spots)==1)]
            spots={(v["x"],v["y"],v["z"]) for v in matches}
            if matches:  # newest same-name spot wins; refusing left bot at spawn
                adopted=dict(max(matches,key=lambda v:_safe_float(v.get("ts"))))
                print("[restore] adopted com spot by room name",self.room_name,adopted)
                self._com_spots()[self._room_key()]=dict(adopted)
                room["home"]=dict(adopted); self._save()
                return adopted
        if _valid_pos(room.get("last_pos")): return room["last_pos"]
        return None
    def _save_last_pos(self,p,force=False):
        # Never overwrite the saved spot with the spawn point: not
        # after a failed restore, not while the restore walk is
        # still running, and not before the remote memory merge
        # finished (bot is standing at spawn then, and publishing
        # that as last_pos displaced bots after deploys).
        if self._dance_hold>0 or self._restore_failed or self._restoring or not self._remote_ready: return
        now=time.time()
        if not force and now-self._last_pos_save<2: return
        old=self._room().get("last_pos")
        if force or not _valid_pos(old) or abs(old["x"]-p.x)+abs(old["z"]-p.z)>0.1:
            self._room()["last_pos"]={"x":p.x,"y":p.y,"z":p.z,"facing":getattr(p,"facing","FrontRight"),"ts":now}
            self._last_pos_save=now; self._save()
    async def _pos_saver(self):
        while True:
            await asyncio.sleep(10)
            try:
                _backoff=min(180,30*(2**getattr(self,"_restore_fail_count",0)))
                if (self._restore_failed and not self._com_since_start
                        and time.time()-getattr(self,"_restore_retry_at",0)>=_backoff):
                    self._restore_retry_at=time.time()
                    self._restore_fail_count=getattr(self,"_restore_fail_count",0)+1
                    dest=self._restore_dest()
                    if _valid_pos(dest):
                        print("[restore] retrying walk to saved spot",dest)
                        self._start_walk_home(Position(dest["x"],dest["y"],dest["z"],dest.get("facing","FrontRight")))
            except Exception: pass
            try:
                if self._dance_hold>0 or self._restore_failed or self._restoring or not self._remote_ready: continue
                if not self.bot_id: self.bot_id=str(getattr(self.highrise,"my_id","") or "")
                for u,p in await self._room_users():
                    if self.bot_id and u.id==self.bot_id and isinstance(p,Position):
                        self._save_last_pos(p)
            except Exception: pass
    def _start_walk_home(self,dest):
        # Hold the self-dance SYNCHRONOUSLY, before the task runs and
        # before the dance loop can send an emote that stops the walk.
        if self._walk_task and not self._walk_task.done(): self._walk_task.cancel()
        self._walk_gen+=1; self._dance_hold=1; self._restoring=True
        self._walk_task=asyncio.create_task(self._walk_home(dest,preheld=True,gen=self._walk_gen))
        return self._walk_task
    async def _walk_home(self,dest,preheld=False,gen=None):
        # Restore MUST end standing on the saved spot. Verified by
        # observed position whenever observable. Live diag: when the
        # bot is alone, get_room_users returns [] (bot excluded) and
        # no SDK own-position API exists, so position can be
        # unobservable; then an accepted teleport-self-exact (no
        # Error) is the success criterion and retrying stops, so the
        # bot is not moved off the spot. Last action is always
        # teleport self exact.
        if not preheld:
            self._walk_gen+=1; gen=self._walk_gen; self._dance_hold=1; self._restoring=True
        if gen is None: gen=self._walk_gen
        facing=getattr(dest,"facing","FrontRight")
        if facing not in ("FrontRight","FrontLeft","BackRight","BackLeft"): facing="FrontRight"
        dest=Position(dest.x,dest.y,dest.z,facing)
        state={"observable":False,"teleport_exact_accepted":False}
        def _xyz(pos):
            try: return (float(pos.x),float(pos.y),float(pos.z))
            except Exception:
                try: return (float(pos["x"]),float(pos["y"]),float(pos["z"]))
                except Exception: return None
        def _at(pos):
            c=_xyz(pos)
            return c is not None and abs(c[1]-dest.y)<=0.51 and ((c[0]-dest.x)**2+(c[2]-dest.z)**2)**0.5<=0.85
        async def _own_pos():
            users=await self._room_users()
            uname=(getattr(self,"bot_username","") or "").strip().lower()
            by_id=by_name=None
            for u,p in users:
                if _xyz(p) is None: continue
                if self.bot_id and str(getattr(u,"id",""))==str(self.bot_id): by_id=p
                if uname and str(getattr(u,"username","") or "").strip().lower()==uname: by_name=p
            found=by_id if by_id is not None else by_name
            if found is None:
                for k,p in list(self.positions.items()):
                    if _xyz(p) is not None and str(k)==str(self.bot_id): found=p; break
            if found is None:
                vals=[p for p in self.positions.values() if _xyz(p) is not None]
                if len(vals)==1: found=vals[0]
            if found is not None: state["observable"]=True
            return found
        async def _observe(seconds):
            deadline=time.time()+seconds; last=None; still=time.time(); none_since=None
            while time.time()<deadline:
                if gen!=self._walk_gen: return False
                pos=await _own_pos()
                if _at(pos): return True
                c=_xyz(pos)
                if c is not None:
                    none_since=None
                    if last is None or ((c[0]-last[0])**2+(c[2]-last[2])**2)**0.5>0.05:
                        last=c; still=time.time()
                    elif time.time()-still>=3: return False
                else:
                    if none_since is None: none_since=time.time()
                    elif time.time()-none_since>=4: return False
                await asyncio.sleep(0.7)
            return _at(await _own_pos())
        async def _act(kind,target,label):
            if gen!=self._walk_gen: return False
            pos=await _own_pos()
            print(f"[restore] {label} from={pos} dest={dest}",flush=True)
            try:
                if kind=="teleport":
                    res=await asyncio.wait_for(self.highrise.teleport(self.bot_id,target),timeout=8)
                else:
                    res=await asyncio.wait_for(self.highrise.walk_to(target),timeout=8)
                if res is not None and type(res).__name__=="Error":
                    print(f"[restore] {label} refused: {getattr(res,'message',res)}",flush=True); return False
            except Exception as e:
                print(f"[restore] {label} failed: {e!r}",flush=True); return False
            if kind=="teleport" and target.x==dest.x and target.y==dest.y and target.z==dest.z: state["teleport_exact_accepted"]=True
            return await _observe(6 if kind=="teleport" else 20)
        try:
            if not self.bot_id: self.bot_id=str(getattr(self.highrise,"my_id","") or "")
            if _at(await _own_pos()):
                ok=True
            else:
                ok=False
                offsets=[(0.8,0),(-0.8,0),(0,0.8),(0,-0.8),(0.8,0.8),(-0.8,-0.8)]
                plan=[("walk",dest,"walk exact"),("walk",dest,"walk exact retry"),
                      ("teleport",dest,"teleport self exact")]
                plan+=[("walk",Position(dest.x+ox,dest.y,dest.z+oz,facing),f"walk offset {ox},{oz}") for ox,oz in offsets]
                plan+=[("teleport",Position(dest.x+ox,dest.y,dest.z+oz,facing),f"teleport offset {ox},{oz}") for ox,oz in offsets[:4]]
                plan.append(("teleport",dest,"teleport self exact final"))
                for kind,target,label in plan:
                    if gen!=self._walk_gen: return False
                    if await _act(kind,target,label): ok=True; break
                    if label=="walk exact retry":
                        c=_xyz(await _own_pos())
                        if c is not None:
                            mid=Position((c[0]+dest.x)/2,dest.y,(c[2]+dest.z)/2,facing)
                            await _act("walk",mid,"walk midpoint")
                            if await _act("walk",dest,"walk exact after midpoint"): ok=True; break
            if ok:
                self._restore_failed=False; self._restore_fail_count=0
                self._room()["last_pos"]={"x":dest.x,"y":dest.y,"z":dest.z,"facing":facing,"ts":time.time()}
                self._save(); print("[restore] back at saved spot",flush=True)
                return True
            if state["teleport_exact_accepted"] and not state["observable"]:
                self._restore_failed=False; self._restore_fail_count=0
                self._room()["last_pos"]={"x":dest.x,"y":dest.y,"z":dest.z,"facing":facing,"ts":time.time()}
                self._save()
                print("[restore] back at saved spot (teleport accepted; own position not observable, room_users empty)",flush=True)
                return True
            print("[restore] could not reach saved spot, keeping it in memory",flush=True)
            self._restore_failed=True
            return False
        except asyncio.CancelledError:
            raise
        finally:
            if gen==self._walk_gen:
                self._dance_hold=0; self._restoring=False; self._start_dance_loop()
    async def _bot_come(self,user):
        pos=await self._pos_of(user)
        if not isinstance(pos,Position):
            await self._chat("داداش جات رو پیدا نکردم، یه قدم راه برو دوباره بگو 😅"); return
        # Save this exact spot permanently FOR THIS ROOM: registry
        # (com_spots) + room home + last_pos, written to file now
        # and published to MQTT immediately, so moving the bot to a
        # thousand other rooms and back still returns it right here.
        # Only a new @bot com in this same room replaces it.
        if not self.bot_id: self.bot_id=str(getattr(self.highrise,"my_id","") or "")
        self._com_since_start=True
        spot={"x":pos.x,"y":pos.y,"z":pos.z,"facing":getattr(pos,"facing","FrontRight"),"ts":time.time(),"room_id":self._room_key(),"room_name":self.room_name or ""}
        room=self._room(); room["home"]=dict(spot); room["last_pos"]=dict(spot)
        self._com_spots()[self._room_key()]=dict(spot)
        self._save(sync=False); self._flush_sync_now()
        self._restore_failed=False; self._restore_dest_used=(pos.x,pos.y,pos.z)
        self._start_walk_home(Position(pos.x,pos.y,pos.z,getattr(pos,"facing","FrontRight")))
        await self._chat("🧠 اومدم پیشت داداش و جام رو برای همین روم همیشگی ذخیره کردم! هر بار برگردم این روم میام سر جام 😎")
    async def _go_com(self,user,msg):
        low=msg.strip().lower()
        m=re.fullmatch(r"@?([A-Za-z0-9_.-]+)\s+com[!.,]?",low)
        if m:
            # @bot com: only mentioned bot, owner only; other bots silent
            await self._resolve_bot_username()
            if not self.bot_username or m.group(1)!=self.bot_username.lower(): return True
            if not (self._is_owner(user) or self._is_bot_admin(user)):
                await self._chat("⛔ این دستور فقط برای مالک و ادمین‌های رباته داداش 😄"); return True
            await self._bot_come(user); return True
        m=re.fullmatch(r"com\s+@?([A-Za-z0-9_.-]+)[!.,]?",low)
        if m:
            if not await self._is_admin(user):
                await self._chat("⛔ این دستور فقط برای مالک و ادمین‌های رومه!"); return True
            target,_=await self._find(m.group(1))
            if target is None: await self._chat("این پلیر توی روم نیست 😅"); return True
            pos=await self._pos_of(user)
            if not isinstance(pos,Position): await self._chat("جات رو پیدا نکردم، یه قدم راه برو دوباره تلاش کن 😅"); return True
            try:
                await self.highrise.teleport(target.id,Position(pos.x,pos.y,pos.z,getattr(pos,"facing","FrontRight")))
                await self._chat(f"🚀 @{target.username} اومد پیشت!")
            except Exception: await self._chat("نتونستم بیارمش 😅 شاید ربات دسترسی Designer روم رو نداره.")
            return True
        m=re.fullmatch(r"go\s+@?([A-Za-z0-9_.-]+)[!.,]?",low)
        if m:
            if not await self._is_admin(user):
                await self._chat("⛔ این دستور فقط برای مالک ربات و روم و ادمین‌های رومه!"); return True
            target,pos=await self._find(m.group(1))
            if target is None: await self._chat("این پلیر توی روم نیست 😅"); return True
            if target.id==user.id: await self._chat("داداش خودت همین‌جایی 😂"); return True
            if not isinstance(pos,Position): pos=self.positions.get(target.id)
            if not isinstance(pos,Position): await self._chat("جاش رو پیدا نکردم، یه قدم راه بره دوباره تلاش کن 😅"); return True
            try:
                await self.highrise.teleport(user.id,Position(pos.x,pos.y,pos.z,getattr(pos,"facing","FrontRight")))
                await self._chat(f"🚀 @{user.username} رفت پیش @{target.username}!")
            except Exception: await self._chat("نتونستم ببرمت 😅 شاید ربات دسترسی Designer روم رو نداره.")
            return True
        return False


    # ---------- p / g points ----------
    def _points(self):
        pts=self._room().setdefault("points",{})
        if not isinstance(pts,dict): pts={}; self._room()["points"]=pts
        return pts
    async def _points_cmd(self,user,msg):
        # Old behavior, extended 1-9: p = everyone, g = bot owner /
        # bot admins / room owner / room admins. All silent.
        # set pN/gN saves caller's spot, pN/gN teleports caller there,
        # dsetpN/dsetgN deletes, pN/gN @user (privileged) sends target.
        # Per-room memory, so each room keeps its own points.
        low=msg.strip().lower().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩","01234567890123456789"))
        m=(re.fullmatch(r"set\s*([pg])([1-9])[!.,]?",low)
           or re.fullmatch(r"dset\s*([pg])([1-9])[!.,]?",low)
           or re.fullmatch(r"([pg])([1-9])(?:\s+@?([A-Za-z0-9_.-]+))?[!.,]?",low))
        if not m: return False
        kind,num=m.group(1),m.group(2); key=kind+num
        target_name=m.group(3) if m.lastindex and m.lastindex>=3 else None
        # g points and sending another player: privileged only
        if kind=="g" or target_name:
            if not await self._is_admin(user): return True
        if low.startswith("set"):
            pos=await self._pos_of(user)
            if isinstance(pos,Position):
                self._points()[key]={"x":pos.x,"y":pos.y,"z":pos.z,
                    "facing":getattr(pos,"facing","FrontRight") or "FrontRight","ts":time.time()}
                self._save()
            return True
        if low.startswith("dset"):
            if self._points().pop(key,None) is not None: self._save()
            return True
        saved=self._points().get(key)
        if not _valid_pos(saved): return True
        dest=Position(saved["x"],saved["y"],saved["z"],
                      saved.get("facing") if isinstance(saved.get("facing"),str) and saved.get("facing") else "FrontRight")
        if target_name:
            target,_=await self._find(target_name)
            if target is None: return True
            uid=target.id
        else:
            uid=user.id
        try: await self.highrise.teleport(uid,dest)
        except Exception: pass
        return True

    # ---------- set outfit ----------
    async def _copy_outfit(self,target):
        try:
            result=await asyncio.wait_for(self.highrise.get_user_outfit(target.id),timeout=10)
            outfit=getattr(result,"outfit",None)
            if not outfit:
                await self._chat(f"نتونستم اسکین @{target.username} رو بگیرم داداش 😅"); return
            resp=await asyncio.wait_for(self.highrise.set_outfit(outfit),timeout=10)
            await self._chat(f"😎 اسکینم شد کپی @{target.username} داداش!" if resp is None else
                             f"نتونستم همه‌ی اسکین @{target.username} رو کپی کنم داداش 😅 شاید بعضی آیتم‌ها رو ربات نداره.")
        except Exception as e:
            print("[set] outfit failed",e)
            await self._chat(f"نتونستم اسکین @{target.username} رو کپی کنم داداش 😅")
    async def _set_outfit(self,user,msg):
        low=msg.strip().lower()
        # set @user = copy that player; set / !setme = copy caller.
        # Old aliases kept: !setyou @user, @user !setyou
        m=(re.fullmatch(r"!?set(?:\s+@?([A-Za-z0-9_.-]+))?[!.,]?",low)
           or re.fullmatch(r"!setme[!.,]?",low)
           or re.fullmatch(r"!setyou(?:\s+@?([A-Za-z0-9_.-]+))?[!.,]?",low)
           or re.fullmatch(r"@([A-Za-z0-9_.-]+)\s+!setyou[!.,]?",low))
        if not m: return False
        if not await self._is_admin(user):
            await self._chat("⛔ این دستور فقط برای مالک و ادمین‌های رومه!"); return True
        name=m.group(1) if m.lastindex else None
        if not name:
            await self._copy_outfit(user); return True
        target,_=await self._find(name)
        if target is None:
            # caller may not be in room list cache; match caller by name
            if name.lower()==(user.username or "").lower(): target=user
            else:
                await self._chat("این پلیر توی روم نیست 😅 درستش: set @username"); return True
        if self.bot_id and target.id==self.bot_id:
            await self._chat("داداش اسکین خودمم که 😂"); return True
        await self._copy_outfit(target); return True

    # ---------- lok / shot ----------
    def _protected(self,target):
        return (self.bot_id and target.id==self.bot_id) or target.id==OWNER_ID or (target.username or "").lower()==OWNER_USERNAME.lower() or self._is_bot_admin(target)
    async def _lok_loop(self,uid):
        # freeze: whenever locked player drifts from locked spot, teleport back
        try:
            while uid in self.locked:
                await asyncio.sleep(0.8)
                dest=self.locked.get(uid); cur=self.positions.get(uid)
                if dest is None: break
                if isinstance(cur,Position) and ((cur.x-dest.x)**2+(cur.z-dest.z)**2)**0.5>0.35:
                    try: await self.highrise.teleport(uid,Position(dest.x,dest.y,dest.z,getattr(dest,"facing","FrontRight")))
                    except Exception: pass
                    self.positions[uid]=dest
        except asyncio.CancelledError:
            pass
    async def _lok_shot(self,user,msg):
        low=msg.strip().lower()
        m=re.fullmatch(r"(lok|onlok|shot|onshot)(?:\s+@?([A-Za-z0-9_.-]+))?[!.,]?",low)
        if not m: return False
        action,name=m.group(1),m.group(2)
        if not name:
            await self._chat(f"داداش درستش اینه: {action} @آیدی 😄"); return True
        if not await self._is_admin(user):
            await self._chat("⛔ این دستور فقط برای مالک و ادمین‌های رومه!"); return True
        target,pos=await self._find(name)
        if target is None:
            # onlok/onshot for someone who left: still clear local state by name lookup fail
            await self._chat("این پلیر توی روم نیست 😅"); return True
        if self._protected(target):
            await self._chat("⛔ روی مالک و خود ربات نمی‌شه داداش 😄"); return True
        if action=="lok":
            if not isinstance(pos,Position): pos=self.positions.get(target.id)
            if not isinstance(pos,Position):
                await self._chat("جاش رو پیدا نکردم، یه قدم راه بره دوباره تلاش کن 😅"); return True
            self.locked[target.id]=Position(pos.x,pos.y,pos.z,getattr(pos,"facing","FrontRight"))
            old=self._lok_tasks.pop(target.id,None)
            if old and not old.done(): old.cancel()
            self._lok_tasks[target.id]=asyncio.create_task(self._lok_loop(target.id))
            await self._chat(f"🔒 @{target.username} قفل شد! دیگه نمی‌تونه راه بره 😂 باز کردن: onlok @{target.username}")
        elif action=="onlok":
            was=self.locked.pop(target.id,None)
            task=self._lok_tasks.pop(target.id,None)
            if task and not task.done(): task.cancel()
            await self._chat(f"🔓 قفل @{target.username} باز شد!" if was else f"@{target.username} قفل نبود داداش 😄")
        elif action=="shot":
            try:
                await self.highrise.moderate_room(target.id,"mute",604800)  # 7 days
            except Exception as e:
                print("[shot] mute failed",e)
                await self._chat("نتونستم ساکتش کنم 😅 شاید ربات دسترسی لازم رو نداره."); return True
            self.muted_users.add(target.id)  # only after mute succeeds
            try: await self.highrise.remove_user_from_voice(target.id)
            except Exception as e: print("[shot] voice remove failed",e)
            await self._chat(f"🔇 @{target.username} ساکت شد! نه پیام می‌تونه بده نه میکروفونش باز می‌شه. باز کردن: onshot @{target.username}")
        else:  # onshot: NEVER send an un-mute action (invalid, disconnects bot); 1s mute replaces long mute then expires
            self.muted_users.discard(target.id)
            try: await self.highrise.moderate_room(target.id,"mute",1)
            except Exception as e: print("[onshot] mute-1s failed",e)
            try: await self.highrise.add_user_to_voice(target.id)
            except Exception as e: print("[onshot] voice add failed",e)
            await self._chat(f"🔊 @{target.username} باز شد، دوباره می‌تونه حرف بزنه!")
        return True

    # ---------- spam ----------
    # !setspam <text> sets text; !spam [seconds] starts it repeating
    # EVERY <seconds> seconds (interval, NOT a count) until
    # !stopspam / stop spam. Text+interval+active live in per-room
    # memory, so a restart resumes an active spam as it was.
    def _spam_state(self):
        room=self._room(); spam=room.get("spam")
        if not isinstance(spam,dict): spam={}
        if not (isinstance(spam.get("text"),str) and spam["text"].strip()):
            spam["text"]="🔥 به روم 89.67.13 خوش اومدین! 🔥"
        try: spam["interval"]=max(1,min(3600,int(spam.get("interval") or 5)))
        except Exception: spam["interval"]=5
        spam["active"]=bool(spam.get("active"))
        room["spam"]=spam
        return spam
    def _start_spam(self,interval=None):
        spam=self._spam_state()
        if interval is not None:
            try: spam["interval"]=max(1,min(3600,int(interval)))
            except Exception: pass
        spam["active"]=True; self._save()
        if self._spam_task and not self._spam_task.done(): self._spam_task.cancel()
        async def _loop():
            while True:
                try: await self.highrise.chat(self._spam_state()["text"][:450])
                except asyncio.CancelledError: raise
                except Exception: pass  # one failed send never kills the loop
                await asyncio.sleep(self._spam_state()["interval"])
        self._spam_task=asyncio.create_task(_loop())
        return spam["interval"]
    def _stop_spam(self):
        spam=self._spam_state(); was=spam["active"] or bool(self._spam_task and not self._spam_task.done())
        spam["active"]=False; self._save()
        if self._spam_task and not self._spam_task.done(): self._spam_task.cancel()
        self._spam_task=None
        return was
    async def _spam_cmd(self,user,msg):
        low=msg.strip().lower()
        is_set=re.fullmatch(r"!setspam(?:\s+(.+))?",msg.strip(),re.S|re.I)
        is_start=re.fullmatch(r"!spam(?:\s+([0-9۰-۹]+))?[!.,]?",low)
        is_stop=low in ("!stopspam","stopspam!","stop spam","استاپ اسپم","اسپم استاپ")
        if not (is_set or is_start or is_stop):
            if low.startswith("!spam") or low.startswith("!setspam"):
                await self._chat("داداش درستش اینه: !setspam متن | !spam 10 یعنی هر ۱۰ ثانیه یکبار | !stopspam 😄"); return True
            return False
        if not await self._is_admin(user):
            await self._chat("⛔ این دستور فقط برای مالک و ادمین‌های رومه!"); return True
        if is_set:
            text=(is_set.group(1) or "").strip()[:450]
            if not text:
                await self._chat("داداش بعد از !setspam متن جدید رو بنویس 😄"); return True
            self._spam_state()["text"]=text; self._save()
            await self._chat(f"✅ متن اسپم عوض شد داداش: «{text}» برای شروع بنویس !spam")
            return True
        if is_stop:
            await self._chat("🛑 اسپم متوقف شد داداش!" if self._stop_spam() else "داداش اسپمی در حال پخش نیست 😄")
            return True
        interval=None
        if is_start.group(1):
            interval=int(is_start.group(1)[:6].translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹","0123456789")))
        interval=self._start_spam(interval)
        await self._chat(f"📢 اسپم شروع شد داداش، هر {interval} ثانیه یکبار می‌فرستم تا وقتی بگی !stopspam")
        return True


    # ---------- bot admins ----------
    # ad @user / notad @user: ONLY bot owner (89.67.13). A bot admin
    # can do everything the bot owner can (go/com, lok/shot, set,
    # spam, !دنس بعدی, @bot com) but cannot add/remove admins.
    # listad: show the list.
    async def _admin_cmd(self,user,msg):
        low=msg.strip().lower()
        if low in ("listad","!listad"):
            names=sorted({str(v) for v in self._admins().values() if v},key=str.lower)
            await self._chat("👑 ادمین‌های ربات: "+", ".join("@"+n for n in names) if names
                             else "داداش ربات هنوز ادمینی نداره 😄 با ad @آیدی ادمینش کن")
            return True
        m=re.fullmatch(r"!?(ad|notad)(?:\s+@?([A-Za-z0-9_.-]+))?[!.,]?",low)
        if not m: return False
        action,name=m.group(1),m.group(2)
        if not self._is_owner(user):
            await self._chat("⛔ ادمین کردن فقط کار مالک رباته داداش 😄"); return True
        if not name:
            await self._chat(f"داداش درستش اینه: {action} @آیدی 😄"); return True
        if name.lower()==OWNER_USERNAME.lower():
            await self._chat("داداش خودت مالکی، ادمین نمی‌خوای 😂"); return True
        await self._resolve_bot_username()
        if self.bot_username and name.lower()==self.bot_username.lower():
            await self._chat("داداش خود رباتم که 😂"); return True
        target,_=await self._find(name)
        admins=self._admins()
        if action=="ad":
            uname=target.username if target else name
            if any(str(v).lower()==name.lower() for v in admins.values()):
                await self._chat(f"@{uname} از قبل ادمین رباته داداش 👑"); return True
            # not in room yet: keep by username, works when they join
            admins[str(target.id) if target else "name:"+name.lower()]=uname
            self.memory["bot_admins_ts"]=time.time(); self._save()
            await self._chat(f"👑 @{uname} ادمین ربات شد! هر کاری مالک ربات می‌کنه اونم می‌تونه انجام بده 😎")
            return True
        removed=None
        for k,v in list(admins.items()):
            if str(v).lower()==name.lower() or (target and str(k)==str(target.id)):
                removed=v; del admins[k]
        if removed is None:
            await self._chat(f"@{name} ادمین ربات نیست داداش 😄"); return True
        self.memory["bot_admins_ts"]=time.time(); self._save()
        await self._chat(f"🚫 @{removed} از ادمینی ربات خارج شد داداش")
        return True

    # ---------- events ----------
    def _ensure_dm_poll(self):
        if not self._dm_poll_task or self._dm_poll_task.done():
            self._dm_poll_task=asyncio.create_task(self._dm_poll_loop())
    async def on_start(self,session_metadata:SessionMetadata):
        self._ensure_dm_poll()
        try:
            self.room_name=session_metadata.room_info.room_name or ""
            self.room_owner_id=session_metadata.room_info.owner_id or ""
            self.session_room_id=str(getattr(session_metadata.room_info,"room_id","") or getattr(session_metadata.room_info,"id","") or "")
            self.bot_id=str(getattr(session_metadata,"user_id","") or "")
        except Exception: pass
        if not self.bot_id: self.bot_id=str(getattr(self.highrise,"my_id","") or "")
        if self.bot_id and self.bot_id==OWNER_ID:
            # Bot identity misresolved to the owner would make every
            # handler ignore him (incl. welcome). Never allow that.
            print("[welcome] bot_id == owner id, clearing bad identity")
            self.bot_id=""
        if self.bot_username and self.bot_username==OWNER_USERNAME.lower():
            self.bot_username=""
        # Every (re)start: bot is at spawn and memory must re-merge
        # before anything is published or spawn is saved as last_pos.
        self._restoring=True; self._started_at=time.time()
        if MEMORY_SYNC: self._remote_ready=False
        await self._load_remote()
        self._ensure_remote_retry()
        await self._resolve_bot_username()
        if self._room().get("room_name")!=self.room_name:
            self._room()["room_name"]=self.room_name; self._save()
        self._dance_idx=self._saved_dance_idx()
        home=self._restore_dest()
        print("[restore] saved spot:",home,"remote_ready=",self._remote_ready)
        if _valid_pos(home):
            # walk back to saved spot first (dance held synchronously)
            self._restore_dest_used=(home["x"],home["y"],home["z"])
            self._start_walk_home(Position(home["x"],home["y"],home["z"],home.get("facing","FrontRight")))
        else:
            self._restore_dest_used=None; self._restoring=False
        # Seed who is already here: they get no welcome for this
        # stay, and their moves/chats must not trigger the
        # missed-join recovery. A join event delivered after this
        # still welcomes normally (join does not check this set).
        for u,_pos in await self._room_users():
            if not self._is_self(u): self._present_ids.add(str(u.id))
        self._start_dance_loop()
        if self._spam_state()["active"]: self._start_spam()  # resume after restart
        if not self._pos_task or self._pos_task.done():
            self._pos_task=asyncio.create_task(self._pos_saver())
        self._ensure_dm_poll()
        print(f"Welcome bot is online! bot=@{self.bot_username or '?'} room={self.room_name}")
    async def on_user_move(self,user:User,destination:Position|AnchorPosition):
        self._recover_missed_join(user,"move")
        if isinstance(destination,Position):
            self.positions[user.id]=destination
            if self.bot_id and user.id==self.bot_id: self._save_last_pos(destination)
        dest=self.locked.get(user.id)
        if dest is not None and isinstance(destination,Position) and ((destination.x-dest.x)**2+(destination.z-dest.z)**2)**0.5>0.35:
            self.positions[user.id]=dest
            try: await self.highrise.teleport(user.id,Position(dest.x,dest.y,dest.z,getattr(dest,"facing","FrontRight")))
            except Exception: pass
    async def on_user_leave(self,user:User):
        self._present_ids.discard(str(user.id))
        self._welcomed_at.pop(str(user.id),None)  # rejoin = welcomed again
        self._left_at[str(user.id)]=time.time()
        self.locked.pop(user.id,None); self.positions.pop(user.id,None)
        self._stop_user_dance(user.id)
        task=self._lok_tasks.pop(user.id,None)
        if task and not task.done(): task.cancel()
    async def on_voice_change(self,users,seconds_left:int=0):
        for voice_user,status in users or []:
            if status=="voice" and voice_user.id in self.muted_users:
                try: await self.highrise.remove_user_from_voice(voice_user.id)
                except Exception: pass
    async def on_user_join(self,user:User,position:Position|AnchorPosition):
        if isinstance(position,Position): self.positions[user.id]=position
        if self._is_self(user): return  # only the bot itself; owner included
        self._present_ids.add(str(user.id))
        self._left_at.pop(str(user.id),None)
        print(f"[welcome] join @{user.username}")
        self._queue_welcome(user,"join")
    async def _answer(self,user,q):
        q=(q or "").strip(" !؟?،,")
        if not q: return
        local=_local_answer(q)
        if local:  # instant answers never wait on the AI cooldown
            await self._chat(local); return
        now=time.time()
        if now-self._ai_last.get(user.id,0)<4: return
        self._ai_last[user.id]=now
        async with self._ai_sem:
            hist=self._ai_hist.get(user.id,[])[-6:]
            ans=await asyncio.to_thread(_ai_call,q,hist)
        hist=hist+[{"role":"user","content":q},{"role":"assistant","content":ans}]
        self._ai_hist[user.id]=hist[-6:]
        await self._send_long(self._reply_send(),ans)
    async def _dm_manual(self,send,uid="",text=""):
        # Non-command DM/whisper gets the short menu reply for
        # `text` (menu / prices / features / owner). Cooldown only
        # suppresses the SAME reply repeated within 2s, so tapping
        # ۱ then ۲ then ۳ quickly still answers each. Marked only
        # after a successful send.
        reply=_dm_menu_reply(text)
        now=time.time()
        last=self._dm_last.get(uid) if uid else None
        if last and last[1]==reply and now-last[0]<2:
            print(f"[dm] menu cooldown uid={uid}",flush=True); return True
        # DM chunks <=200 chars: a single 360-char DM was acked by
        # the server (send_message ok) yet never appeared in the
        # user's inbox -- long DMs can be silently dropped.
        sent=await self._send_long(send,reply,retries=2,limit=200)
        print(f"[dm] menu reply sent={sent} uid={uid}",flush=True)
        if sent and uid: self._dm_last[uid]=(time.time(),reply)
        return bool(sent)
    async def _dm_user(self,user_id):
        # on_message carries only user_id; rebuild a User so owner /
        # bot-admin / room-admin checks work exactly like in-room.
        if user_id==OWNER_ID: return User(OWNER_ID,OWNER_USERNAME)
        for u,_pos in await self._room_users():
            if u.id==user_id: return u
        uname=self._admins().get(str(user_id)) or ""
        if not uname:
            try:
                webapi=getattr(self,"webapi",None)
                if webapi is not None:
                    resp=await asyncio.wait_for(webapi.get_user(user_id),timeout=5)
                    uname=(resp.user.username or "")
            except Exception: pass
        return User(user_id,uname)


    async def _handle_dm_text(self,user,text,send,uid):
        """DM/whisper: commands work exactly like in-room (replies go
        back to the DM); anything else gets the menu reply. Exact
        1/2/3 in DM mean the menu, not dances 1-3."""
        if (text or "").strip().translate(
                str.maketrans("۱۲۳١٢٣","123123")) in ("1","2","3"):
            print(f"[dm] uid={uid} menu choice text={(text or '')[:40]!r}",flush=True)
            return await self._dm_manual(send,uid,text)
        token=_REPLY_SINK.set(send)
        try:
            handled=await self._handle_text(user,(text or "").strip())
        finally:
            _REPLY_SINK.reset(token)
        print(f"[dm] uid={uid} handled={handled} text={(text or '')[:40]!r}",flush=True)
        if not handled:
            return await self._dm_manual(send,uid,text)
        return True
    async def on_whisper(self,user:User,message:str):
        try:
            if self._is_self(user): return  # owner is never "self"
            await self._handle_dm_text(
                user,message,
                lambda m:self.highrise.send_whisper(user.id,m),
                "w:"+str(user.id))
        except Exception as e:
            print(f"[dm] whisper failed err={e!r}",flush=True)
    async def _dm_verify(self,conversation_id,m,before_ids,user_id):
        # SDK send_message returns None on server ack -- NOT proof
        # of delivery (observed 2026-12-25: ack ok, rent text never
        # in inbox). Read the conversation back: our message must
        # actually be there, from us, with new id.
        for delay in (0.5,1.0,1.5):
            await asyncio.sleep(delay)
            try:
                resp=await asyncio.wait_for(
                    self.highrise.get_messages(conversation_id),timeout=4)
                if resp is not None and type(resp).__name__=="Error":
                    raise RuntimeError(getattr(resp,"message",str(resp)))
                for msg in (getattr(resp,"messages",None) or []):
                    if self._msg_id(msg) in before_ids: continue
                    if str(getattr(msg,"sender_id",""))==str(user_id):
                        continue
                    if (getattr(msg,"content","") or "")==m:
                        return True
            except Exception as e:
                print(f"[dm] verify failed err={e!r}",flush=True)
        return False
    def _dm_send(self,conversation_id,user_id):
        """Verified DM sender: ack alone is not delivery. After
        send_message, read back; if absent, bulk; verify again."""
        async def send(m):
            before=set()
            try:
                resp=await asyncio.wait_for(
                    self.highrise.get_messages(conversation_id),timeout=4)
                before={self._msg_id(x) for x in (getattr(resp,"messages",None) or [])}
            except Exception: pass
            try:
                res=await asyncio.wait_for(self.highrise.send_message(conversation_id,m),timeout=5)
                if res is not None and type(res).__name__=="Error":
                    raise RuntimeError(getattr(res,"message",str(res)))
                if await self._dm_verify(conversation_id,m,before,user_id):
                    print(f"[dm] send_message verified conv={conversation_id}",flush=True)
                    return res
                print("[dm] send_message acked but NOT in conversation; trying bulk",flush=True)
            except Exception as e:
                print(f"[dm] send_message failed err={e!r}; trying bulk",flush=True)
            try:
                res=await asyncio.wait_for(self.highrise.send_message_bulk([user_id],m),timeout=5)
                if res is not None and type(res).__name__=="Error":
                    raise RuntimeError(getattr(res,"message",str(res)))
                if await self._dm_verify(conversation_id,m,before,user_id):
                    print(f"[dm] bulk verified user={user_id}",flush=True)
                    return res
                print("[dm] bulk acked but NOT in conversation; trying whisper",flush=True)
            except Exception as e:
                print(f"[dm] bulk failed err={e!r}; trying whisper",flush=True)
            await asyncio.wait_for(self.highrise.send_whisper(user_id,m),timeout=5)
            print(f"[dm] whisper fallback ok user={user_id}",flush=True)
            return None
        return send
    @staticmethod
    def _msg_id(msg):
        mid=getattr(msg,"message_id",None) or getattr(msg,"id",None)
        if mid: return str(mid)
        return f"noid:{getattr(msg,'createdAt',None)}:{getattr(msg,'content','')}"
    @staticmethod
    def _msg_ts(msg):
        # SDK Message.createdAt is datetime|None, but be liberal:
        # ISO strings / epoch numbers / naive datetimes (assume UTC)
        # all parse. The old code called .timestamp() blindly, so a
        # string/None timestamp silently became 0 and the baseline
        # freshness check then rejected the triggering message.
        ca=getattr(msg,"createdAt",None)
        if ca is None: return 0.0
        if isinstance(ca,(int,float)):
            return float(ca)/1000.0 if ca>1e11 else float(ca)
        if isinstance(ca,str):
            try:
                ca=datetime.datetime.fromisoformat(ca.replace("Z","+00:00"))
            except Exception:
                return 0.0
        try:
            if ca.tzinfo is None:
                ca=ca.replace(tzinfo=datetime.timezone.utc)
            return ca.timestamp()
        except Exception:
            return 0.0
    async def on_message(self,user_id:str,conversation_id:str,is_new_conversation:bool):
        print(f"[dm] event user={user_id} conv={conversation_id} new={is_new_conversation}",flush=True)
        await self._process_dm(user_id,conversation_id,trigger="event")
    async def _dm_poll_loop(self):
        # Polling fallback: the inbox MessageEvent does not always
        # fire (observed 2026-12-24: DM command answered, then an
        # ordinary DM after a redeploy got silence -- no event, so
        # no rent text). Poll conversations and process any new
        # last_message from a user through the exact same path;
        # shared seen-ids + per-conversation lock dedupe vs events.
        print("[dm] poll loop started",flush=True)
        while True:
            _t0=time.time()
            try:
                await self._dm_poll_once()
                _dt=time.time()-_t0
                if _dt>10: print(f"[dm] poll cycle slow dt={_dt:.1f}s",flush=True)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"[dm] poll failed err={e!r}",flush=True)
            await asyncio.sleep(6)
    async def _dm_poll_once(self):
        # Light polling: ONE page per list per cycle (recent
        # conversations are first). Full 5-page pagination only
        # every 20th cycle -- paging 10 lists every 6s flooded the
        # bot API (~100 req/min) and could throttle DM sends.
        self._dm_poll_cycle+=1
        pages=5 if self._dm_poll_cycle%20==1 else 1
        convs=[]; seen_conv=set()
        for not_joined in (False,True):
            last_id=None
            for _page in range(pages):
                try:
                    resp=await asyncio.wait_for(
                        self.highrise.get_conversations(not_joined,last_id),timeout=5)
                    if resp is not None and type(resp).__name__=="Error":
                        raise RuntimeError(getattr(resp,"message",str(resp)))
                    page=getattr(resp,"conversations",None) or []
                except Exception as e:
                    print(f"[dm] get_conversations({not_joined}) failed err={e!r}",flush=True)
                    break
                if not page: break
                for conv in page:
                    cid=str(getattr(conv,"id","") or "")
                    if cid and cid not in seen_conv:
                        seen_conv.add(cid); convs.append(conv)
                new_last=str(getattr(page[-1],"id","") or "")
                if not new_last or new_last==last_id: break
                last_id=new_last
        first=not self._dm_poll_baseline
        self._dm_poll_baseline=True
        print(f"[dm] poll cycle={self._dm_poll_cycle} convs={len(convs)} first={first}",flush=True)
        for conv in convs:
            last=getattr(conv,"last_message",None)
            if last is None: continue
            sender=str(getattr(last,"sender_id","") or "")
            if not sender or (self.bot_id and sender==self.bot_id and sender!=OWNER_ID):
                continue
            if time.time()<self._dm_retry_after.get(self._msg_id(last),0): continue
            if self._msg_id(last) in self._seen_dm_ids:
                if self._msg_id(last) in self._dm_retry_after:
                    # cooldown passed and still unanswered: retry it
                    self._seen_dm_ids.pop(self._msg_id(last),None)
                    self._dm_retry_after.pop(self._msg_id(last),None)
                else:
                    continue
            conv_id=str(getattr(conv,"id","") or "")
            if not conv_id: continue
            if first and time.time()-self._msg_ts(last)>900:
                # First poll after (re)start: old history is baseline,
                # never replay it. A FRESH last message (<3 min) is
                # one sent while the bot was restarting: answer it.
                self._seen_dm_ids.add(self._msg_id(last))
                self._dm_baseline.add(conv_id)
                continue
            if conv_id in self._dm_busy: continue
            print(f"[dm] poll found new message conv={conv_id} sender={sender}",flush=True)
            # Never await inline: one slow/hung conversation must not
            # stop polling (and answering) every other conversation.
            self._dm_busy.add(conv_id)
            asyncio.create_task(self._process_dm(sender,conv_id,trigger="poll",hint=last))
    async def _process_dm(self,user_id,conversation_id,trigger="event",hint=None):
        # Serialize per conversation: event + poll + duplicate/burst
        # events must not race the seen-set and double-answer or
        # lose a message.
        lock=self._dm_locks.setdefault(conversation_id,asyncio.Lock())
        try:
            async with lock:
                try:
                    await asyncio.wait_for(
                        self._process_dm_locked(user_id,conversation_id,trigger,hint),
                        timeout=90)
                except Exception as e:
                    print(f"[dm] process failed trigger={trigger} err={e!r}",flush=True)
        finally:
            self._dm_busy.discard(conversation_id)
    async def _process_dm_locked(self,user_id,conversation_id,trigger,hint):
        print(f"[dm] {trigger} user={user_id} conv={conversation_id}",flush=True)
        if self.bot_id and user_id==self.bot_id and user_id!=OWNER_ID: return
        if hint is not None and self._msg_id(hint) in self._seen_dm_ids:
            return  # event path already handled this exact message
        send=self._dm_send(conversation_id,user_id)
        uid="m:"+str(user_id)
        # Fetch the conversation. NEVER assume list order (SDK says
        # newest first, but sort by parsed timestamp; stable sort
        # keeps SDK order for equal/unknown timestamps).
        texts=None; last_sender=[]
        for attempt in range(2):
            sender_msgs=[]
            try:
                resp=await asyncio.wait_for(
                    self.highrise.get_messages(conversation_id),timeout=4)
                if resp is not None and type(resp).__name__=="Error":
                    raise RuntimeError(getattr(resp,"message",str(resp)))
                sender_msgs=[m for m in (getattr(resp,"messages",None) or [])
                             if str(getattr(m,"sender_id",""))==str(user_id)]
            except Exception as e:
                print(f"[dm] get_messages failed attempt={attempt} err={e!r}",flush=True)
                sender_msgs=[]
            last_sender=list(sender_msgs)
            # Ascending by time. SDK list is newest-first, so on
            # equal/unknown timestamps the SMALLER original index is
            # newer: sort ties by descending index so [-1] is always
            # the newest message (all-None timestamps included).
            sender_msgs=[m for _i,m in sorted(
                enumerate(sender_msgs),
                key=lambda t:(self._msg_ts(t[1]),-t[0]))]
            if conversation_id not in self._dm_baseline:
                if sender_msgs:
                    # First fetch after (re)start: mark history seen,
                    # process ONLY the newest sender message. No
                    # freshness gate: an event/poll-fresh trigger
                    # means that newest message IS the new one;
                    # gating on clock/timestamp parsing is what
                    # silently dropped ordinary DMs before.
                    for m in sender_msgs: self._seen_dm_ids.add(self._msg_id(m))
                    self._dm_baseline.add(conversation_id)
                    newest=sender_msgs[-1]
                    if hint is not None and self._msg_id(hint)!=self._msg_id(newest):
                        newest=hint
                    texts=[(self._msg_id(newest),getattr(newest,"content","") or "")]
                    break
            else:
                unseen=[m for m in sender_msgs if self._msg_id(m) not in self._seen_dm_ids]
                if unseen:
                    for m in unseen: self._seen_dm_ids.add(self._msg_id(m))
                    # Burst: answer in chronological order (cap 5).
                    texts=[(self._msg_id(m),getattr(m,"content","") or "") for m in unseen[-5:]]
                    break
                if hint is not None and self._msg_id(hint) not in self._seen_dm_ids:
                    # Fetch lags behind the poller's last_message:
                    # trust the hint content directly.
                    self._seen_dm_ids.add(self._msg_id(hint))
                    texts=[(self._msg_id(hint),getattr(hint,"content","") or "")]
                    break
            if attempt<1: await asyncio.sleep(0.5)
        if texts is None:
            if hint is not None and self._msg_id(hint) not in self._seen_dm_ids:
                self._seen_dm_ids.add(self._msg_id(hint))
                self._dm_baseline.add(conversation_id)
                texts=[(self._msg_id(hint),getattr(hint,"content","") or "")]
            else:
                # Fetch failed / never caught up. NEVER stay silent
                # on a DM trigger: rent-text fallback (2s cooldown
                # in _dm_manual + 3s duplicate guard here).
                self._dm_baseline.add(conversation_id)
                for m in last_sender: self._seen_dm_ids.add(self._msg_id(m))
                if time.time()-self._dm_last_event.get(conversation_id,0)<3:
                    print("[dm] no fresh message, recent trigger; skipping duplicate",flush=True)
                    return
                print("[dm] no fresh message; rent text fallback",flush=True)
                self._dm_last_event[conversation_id]=time.time()
                if not await self._dm_manual(send,uid):
                    # Un-mark the newest sender message so the next
                    # poll retries instead of silence forever.
                    if last_sender:
                        self._seen_dm_ids.pop(self._msg_id(last_sender[-1]),None)
                return
        self._dm_last_event[conversation_id]=time.time()
        user=await self._dm_user(user_id)
        for mid,text in texts:
            try:
                ok=await self._handle_dm_text(user,text,send,uid)
            except Exception as e:
                print(f"[dm] handle failed mid={mid} err={e!r}",flush=True); ok=False
            if ok:
                self._dm_attempts.pop(mid,None)
            else:
                # Send failed: un-mark so next poll retries this
                # exact message (bounded: 5 attempts, then give up
                # loudly instead of retrying forever).
                n=self._dm_attempts.get(mid,0)+1
                self._dm_attempts[mid]=n
                if n<5:
                    self._seen_dm_ids.pop(mid,None)
                    print(f"[dm] send failed, will retry attempt={n} mid={mid}",flush=True)
                else:
                    self._dm_attempts[mid]=0
                    self._dm_retry_after[mid]=time.time()+300
                    print(f"[dm] send failed {n}x, retry after cooldown mid={mid}",flush=True)
    async def on_chat(self,user:User,message:str):
        if self._is_self(user): return
        self._recover_missed_join(user,"chat")
        await self._handle_text(user,(message or "").strip())
    async def _handle_text(self,user,msg):
        """Shared in-room / DM command handling. True if the text was
        a command (even a silent one); False = plain text. Replies go
        to room chat, or back to the DM when _REPLY_SINK is set."""
        if msg.lower() in ("!help","-help","راهنما"):
            await self._send_long(self._reply_send(),HELP_TEXT); return True
        if msg in ("جوک","!جوک"):
            await self._chat("😂 "+random.choice(JOKES)); return True
        if msg in ("ربات","!ربات"):
            await self._chat(random.choice(["ها داداش؟ 😄","جانم؟ ❤️","چته؟ 😂","بنال داداش 😎","جونم؟ ✨"])); return True
        if msg in ("تاس","!تاس"):
            await self._chat(f"🎲 تاس اومد: {random.randint(1,6)}"); return True
        if re.sub(r"\s+"," ",msg.replace("\u200c"," ")).strip() in ("!دنس بعدی","دنس بعدی"):
            if not await self._is_admin(user):
                await self._chat("⛔ این دستور فقط برای مالک و ادمین‌های رومه!"); return True
            await self._next_dance(); return True
        if await self._player_dance_cmd(user,msg): return True
        if await self._admin_cmd(user,msg): return True
        if await self._spam_cmd(user,msg): return True
        if await self._points_cmd(user,msg): return True
        if await self._set_outfit(user,msg): return True
        if await self._lok_shot(user,msg): return True
        if await self._go_com(user,msg): return True
        if msg.startswith("!") and len(msg)>1:
            await self._answer(user,msg[1:]); return True
        # mention bot with question: @CJ.AZ.x ... (any CJ.AZ bot mention handled by that bot name if known, else generic)
        m=re.match(r"@([A-Za-z0-9._]+)[\s,،:]+(.+)",msg,re.S)
        if m: await self._resolve_bot_username()
        if m and (not self.bot_username or m.group(1).lower()==self.bot_username.lower()):
            # only if mentioned name looks like a bot (CJ.AZ.) or matches us
            if self.bot_username or m.group(1).lower().startswith("cj.az."):
                await self._answer(user,m.group(2)); return True
        return False
