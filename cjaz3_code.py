"""PastiLBot - SukaRise bot, rebuilt from zero with Alireza (@CJ.AZ.1).

Feature 1: place memory. "ربات بیا" (bot owner / room owner / bot admins)
brings the bot to the caller and saves that
spot for this room forever in a JSON file; on startup the bot returns
to the saved spot of the room it entered.
Feature 2: self-dance. "دنس بعدی" (bot owner / room owner / bot admins)
cycles Alireza's 7 dances; the choice is saved per room and resumes
after restart once the bot is back at its spot. "stop"/"استاپ" stops.
Feature 3: DM menu. In private messages ONLY, any text gets
Alireza's exact menu; "1"/"۱"/"قابلیت های ربات" lists features,
"2"/"۲"/"قیمت رنت" gives rent prices, "3"/"۳"/"صاحب ربات کیه"
names the owner, "4"/"۴"/"راهنمای دستورات ربات" sends Alireza's
exact command guide. Numbers in room chat do nothing.
Feature 4: spam. "setspam <text>" sets the room spam text,
"spam [seconds]" starts it, "stopspam" stops it (bot owner / room
owner / room admins / bot admins). Text, on/off and interval are
saved per room and resume after restart. Minimum interval 5s.
Feature 5: welcome/goodbye. On join the bot greets the player in
room chat with the room name; on leave it says goodbye. Never to
itself, never duplicated.
Feature 6: outfit copy. "شبیه @username" copies that player's skin
onto the bot; bare "شبیه" copies the caller's (bot owner / room
owner / bot admins).
Feature 7: dice and jokes for everyone. "تاس" rolls 1-6, "جوک"
tells a random one of the 119 jokes.
Feature 8: bring/take. "بیارش @username" teleports that player to
the caller; "ببرم @username" teleports the caller to that player
(bot owner / room owner / room admins / bot admins). Teleporting
needs the bot to be a room moderator; if the server refuses, the
bot says so in room chat.
Feature 9: bot admins. Only the bot owner can add/remove bot admins
with "ادمین @username" / "حذف ادمین @username"; "لیست ادمین" lists
them for everyone. A bot admin can do everything the bot owner can
do except adding/removing bot admins. The list is saved in state.
Feature 10: AI chat like the Highrise bots. "هوش مصنوعی روشن" /
"هوش مصنوعی خاموش" (bot owner / room owner ONLY) toggles
it per room, saved in state; while on, anyone can ask with a
leading "!" (e.g. "!سلام خوبی؟") and gets a short Persian reply
from the same free keyless provider race as the Highrise bot.
Feature 11: help. Anyone writing "help" (any case) in room chat
gets a short chunked guide to the features.
Feature 12: p/g points. "p1".."p9" teleport any player to that
saved point; "g1".."g9" are for bot owner / room owner / room
admins / bot admins only. "setp1".."setp9" / "setg1".."setg9"
(privileged only) save the caller's current spot. "خاموش تلپورت"
disables p/g teleport, "روشن تلپورت" enables it (privileged
only). Points and on/off are saved per room. The server refuses
teleporting the room owner AND room moderators/admins (only the
room owner may restrict a moderator; ordinary players are fine);
the bot says so clearly instead of retrying every spot.
Feature 13: lock like Highrise lok. "قفل @username" (bot owner /
room owner / room admins / bot admins) locks that player in place:
whenever they move away, the bot teleports them back to the spot
where they were locked. "حذف قفل @username" frees them. Locks are
saved per room. The server refuses teleporting the room owner, so
locking the room owner is refused with a clear message.
Feature 14: status for everyone. "وضعیت" reports the room name,
AI on/off, teleport on/off, spam on/off and other short useful
info (dance, points set, locked players, bot admins, owner).
Feature 15: commands in DM. Every room command also works when
sent to the bot in private messages, with the same access level;
replies go to the DM. The exact 1/2/3/4 DM menu stays for every
other private message.
Feature 16: teleport a player to a point. Privileged roles can
write "p1 @username" / "g1 @username" (up to 9) to teleport that
player to the saved point.
Feature 17: ban to a spot. "setban" (bot owner / room owner /
room admins / bot admins) saves the caller's current spot as the
room's ban spot. "بن @username" bans that player and saves them
in the room's ban list, even when they are not in the room (by
username; the SDK has no username lookup, so an unknown player
is stored by name and matched on entry); if they are in the
room they are teleported to the ban spot at once. Every time a
banned player enters the room they are teleported to the ban
spot immediately, before any welcome message.
"حذف بن @username" / "رفع بن @username" unbans (also while the
player is out of the room), "لیست بن" lists the banned players.
The room owner and room moderators cannot be banned (the server
protects them); the bot says so clearly. A player banned while
out of the room whose role was unknown and who turns out to be
the room owner/moderator is not teleported on entry, is taken
off the ban list, and the bot says why in room chat.
No other features. Token and room come ONLY from env. Never put a
token here.

"""
from __future__ import annotations

import asyncio
import contextvars
import datetime
import json
import math
import os
import random
import re
import threading
import time
import urllib.parse
import urllib.request

from sukarisebot import Bot, Location, Position, User



OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "CJ.AZ.1")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "CJ.AZ.3")
STATE_FILE = os.environ.get("STATE_FILE", "state.json")
ROOM_ID = os.environ.get("SUKARISEBOT_ROOM_ID", "")
FACINGS = {"FrontRight", "FrontLeft", "BackRight", "BackLeft"}
RESTORE_DELAYS = (3, 5, 4)  # first wait, retry wait, walk settle wait
ARRIVE_TOL = 0.4  # strict: dist 1.66 once falsely counted as arrived
MOVE_SETTLE = 2.0
SPAM_MIN_INTERVAL = 5  # seconds; faster spam risks a ban
SPAM_MAX_INTERVAL = 3600
SPAM_DEFAULT_INTERVAL = 15
TAKE_RETRY_DELAY = 0.6  # between "ببرم" teleport attempts
TAKE_RATE_WAIT = 3.0  # teleport rate-limit cooldown before retry pass
LOCK_TOL = 0.3  # locked player farther than this is returned
LOCK_RETURN_THROTTLE = 0.5  # min seconds between return teleports
LOCK_POLL_INTERVAL = 2.0  # backup roster check for locked players

# Alireza's chosen self-dance cycle, in his exact order.
SELF_DANCES = [
    ("فلوس 🕺", "dance-floss", 15),
    ("معنوی ✨", "dance-spiritual", 15),
    ("نشسته باز 🧘", "sit-open", 20),
    ("نشسته لم‌داده 😌", "sit-idle-laidBack", 20),
    ("گوست 👻", "emote-ghost-idle", 19.6),
    ("نشسته بهاری 🌸", "sit-idle-springSun", 20),
    ("نشسته بامزه 🧸", "sit-idle-cute", 20),
    ("تورک 🔥", "dance-twerk", 15),
]


# Feature 7: Alireza's 119 jokes (same list as Highrise bots).
JOKES = ['چرا کامپیوتر سرما خورد؟ چون پنجره\u200cهاش باز بود!', 'چرا ماهی\u200cها توی آب زندگی می\u200cکنن؟ چون شنا بلد نیستن پرواز کنن!', 'به یارو میگن چرا دیر اومدی؟ میگه خواب موندم، خواب دیدم زود اومدم!', 'چرا مرغ از خیابون رد شد؟ خواست به اون طرف برسه، همین!', 'معلم: چرا تکلیفت رو نیاوردی؟ شاگرد: آقا سگمون خوردش، سگمون هم الان تکلیف بلده!', 'چرا اسکلت\u200cها دروغ نمیگن؟ چون دل و روده ندارن!', 'یه روز یه مورچه میره توی یخچال، در رو می\u200cبنده که گرم بشه!', 'چرا کتاب ریاضی ناراحت بود؟ چون پر از مسئله بود!', 'به ماهی میگن چرا حرف نمی\u200cزنی؟ میگه مگه تو زیر آب حرف می\u200cزنی؟', 'چرا ساعت\u200cها هیچ\u200cوقت گرسنه نمی\u200cشن؟ چون همیشه دارن تیک\u200cتاک می\u200cکنن!', 'دکتر: باید ورزش کنی. بیمار: روزی چند بار از روی مبل بلند می\u200cشم!', 'چرا خیارشورها هیچ\u200cوقت پولدار نمی\u200cشن؟ چون همیشه توی شیشه\u200cان!', 'یه نفر میره دکتر میگه هر جا دست می\u200cزنم درد می\u200cکنه، دکتر میگه انگشتت شکسته!', 'چرا زنبورها موهاشون چسبناکه؟ چون از شانه\u200cی عسلی استفاده می\u200cکنن!', 'به یارو میگن اسمت چیه؟ میگه نمی\u200cدونم، مامانم صدام می\u200cکنه بیا اینجا!', 'چرا دوچرخه نمی\u200cتونه وایسه؟ چون دو تا چرخ داره و خسته\u200cست!', 'یه روز یه حلزون میره مسابقه، آخرش میگن آفرین، رکورد کندترین رو زدی!', 'چرا قهوه هیچ\u200cوقت خوابش نمی\u200cبره؟ چون خودش بیدارکننده\u200cست!', 'معلم: پایتخت فرانسه کجاست؟ شاگرد: همون\u200cجا که برج ایفل وایساده!', 'چرا پرنده\u200cها به جنوب میرن؟ چون پیاده خیلی دوره!', 'یه نفر زنگ می\u200cزنه پیتزافروشی میگه یه پیتزا می\u200cخوام، میگن با چی؟ میگه با موتور بیارین!', 'چرا جارو هیچ\u200cوقت تنها نیست؟ چون همیشه یه خاک\u200cانداز کنارشه!', 'به گربه میگن چرا موش نمی\u200cگیری؟ میگه امروز روز استراحتمه!', 'چرا نانوا همیشه خوشحاله؟ چون کارش با خمیره و ور میاد!', 'یه روز یه سیب میفته رو سر نیوتن، نیوتن میگه آخ، جاذبه!', 'چرا ماشین\u200cها هیچ\u200cوقت مریض نمی\u200cشن؟ چون همیشه روغن می\u200cخورن!', 'به یارو میگن چرا عینک می\u200cزنی؟ میگه چشمام ضعیفه، عینک میگه من قوی\u200cام!', 'چرا ابرها هیچ\u200cوقت دعوا نمی\u200cکنن؟ چون همیشه سبک میان و میرن!', 'یه نفر میره باشگاه، فرداش میگه عضله\u200cهام قهر کردن!', 'چرا پنگوئن\u200cها همیشه کت\u200cوشلوار پوشیدن؟ چون مهمونی یخیه!', 'معلم: دو به علاوه دو؟ شاگرد: آقا بستگی داره توی چه حسابی!', 'چرا ماه هیچ\u200cوقت رژیم نمی\u200cگیره؟ چون هر ماه کامل می\u200cشه!', 'یه روز یه لاک\u200cپشت میره آرایشگاه، میگن بشین، سال دیگه نوبتته!', 'چرا تلفن هیچ\u200cوقت خسته نمی\u200cشه؟ چون همیشه شارژه!', 'به یارو میگن چرا می\u200cدوی؟ میگه دارم از تنبلی فرار می\u200cکنم!', 'چرا درخت\u200cها هیچ\u200cوقت گم نمی\u200cشن؟ چون ریشه دارن!', 'یه نفر میگه من خیلی خوش\u200cشانسم، همون موقع کیف پولش میفته!', 'چرا چتر همیشه آماده\u200cست؟ چون بارون رو پیش\u200cبینی می\u200cکنه!', 'به ماهی قرمز میگن آرزوت چیه؟ میگه یه تنگ بزرگ\u200cتر!', 'چرا مداد هیچ\u200cوقت اشتباه نمی\u200cکنه؟ چون پاک\u200cکن کنارشه!', 'یه روز یه کرم ابریشم میره مهمونی، همه میگن چه پروانه\u200cای شدی!', 'چرا یخچال هیچ\u200cوقت دروغ نمیگه؟ چون همیشه سرده و راسته!', 'معلم: چرا دیر کردی؟ شاگرد: راه مدرسه رو گم کردم، ولی خودم رو پیدا کردم!', 'چرا ستاره\u200cها چشمک می\u200cزنن؟ چون دارن با ماه شوخی می\u200cکنن!', 'یه نفر میره نونوایی میگه نون داری؟ نونوا میگه آره، میگه خوش به حالت!', 'چرا کفش\u200cها هیچ\u200cوقت تنها نمی\u200cرن؟ چون همیشه جفتن!', 'به یارو میگن ساعت چنده؟ میگه وقت رفتنه!', 'چرا بادکنک هیچ\u200cوقت ناراحت نیست؟ چون همیشه پر از هواست و سبکه!', 'یه روز یه خرگوش میره کتابخونه میگه کتاب هویج داری؟', 'چرا قاشق و چنگال دوستن؟ چون سر یه سفره بزرگ شدن!', 'معلم: بزرگ\u200cترین حیوان چیه؟ شاگرد: فیل، البته اگه رژیم نگرفته باشه!', 'چرا آینه هیچ\u200cوقت دروغ نمیگه؟ چون هر چی ببینه همونو نشون میده!', 'یه نفر میگه حافظه\u200cم عالیه، فقط یادم نمیاد چی رو یادم رفته!', 'چرا خورشید هیچ\u200cوقت دیر نمی\u200cکنه؟ چون هر روز سر وقت طلوع می\u200cکنه!', 'به گاو میگن چرا ماما می\u200cکنی؟ میگه دارم مامانم رو صدا می\u200cزنم!', 'چرا صندلی هیچ\u200cوقت خسته نمی\u200cشه؟ چون کارش نشستنه!', 'یه روز یه عنکبوت میره اینترنت، میگه وبم رو پیدا کردم!', 'چرا برف سفیده؟ چون رنگ دیگه\u200cای بهش نمیاد!', 'معلم: آب از چی درست شده؟ شاگرد: از خیس بودن!', 'چرا رادیو هیچ\u200cوقت ساکت نمی\u200cشه؟ چون همیشه حرف داره!', 'یه نفر زنگ می\u200cزنه میگه الو، اون\u200cور میگه نه، این\u200cور!', 'چرا کلید هیچ\u200cوقت گم نمی\u200cشه؟ چون همیشه در رو باز می\u200cکنه و برمی\u200cگرده!', 'به یارو میگن چرا چای رو فوت می\u200cکنی؟ میگه می\u200cخوام خنک بشه، چای میگه من داغم!', 'چرا کوه هیچ\u200cوقت جابه\u200cجا نمی\u200cشه؟ چون سنگینه و تنبله!', 'یه روز یه موش میره باشگاه، گربه میگه آفرین، قوی شدی!', 'چرا دفتر هیچ\u200cوقت تموم نمی\u200cشه؟ چون صفحه\u200cهاش زیاده!', 'معلم: چرا زمین گرده؟ شاگرد: چون مربع بود گوشه\u200cهاش اذیت می\u200cکرد!', 'چرا لامپ همیشه روشنه؟ چون ایده داره!', 'یه نفر میگه من شنا بلدم، فقط آب رو دوست ندارم!', 'چرا پروانه\u200cها رنگی\u200cان؟ چون نقاش طبیعت دوستشون داشته!', 'به یارو میگن چرا می\u200cخندی؟ میگه جوک رو تازه فهمیدم، مال دیروز بود!', 'چرا ساعت دیواری هیچ\u200cوقت نمی\u200cخوابه؟ چون عقربه\u200cهاش بیدارن!', 'یه روز یه اردک میره داروخانه میگه بالم داری؟', 'چرا چمدون همیشه آماده\u200cی سفره؟ چون دلش برای جاده تنگ شده!', 'معلم: جمع سه و چهار؟ شاگرد: هفت، البته اگه یکی قایم نشده باشه!', 'چرا دریا شوره؟ چون ماهی\u200cها گریه کردن!', 'یه نفر میره دکتر میگه خوابم نمی\u200cبره، دکتر میگه کمتر بخواب!', 'چرا توپ همیشه می\u200cپره؟ چون انرژی داره و خوشحاله!', 'به یارو میگن چرا کفشات لنگه\u200cبه\u200cلنگه\u200cست؟ میگه مد جدیده!', 'چرا قند شیرینه؟ چون با چای دوست شده!', 'یه روز یه حلزون سوار لاک\u200cپشت می\u200cشه میگه چه سرعتی!', 'چرا پنجره همیشه بازه؟ چون دلش هوای تازه می\u200cخواد!', 'معلم: چرا تکلیف رو با مداد نوشتی؟ شاگرد: که اشتباهام پاک بشن!', 'چرا آتش هیچ\u200cوقت سردش نمی\u200cشه؟ چون خودش گرمه!', 'یه نفر میگه من خیلی سریع\u200cام، حتی سایه\u200cم جا می\u200cمونه!', 'چرا گل\u200cها خوش\u200cبو\u200cان؟ چون عطر طبیعت رو زدن!', 'به یارو میگن چرا داری می\u200cرقصی؟ میگه آهنگ توی سرم پخش می\u200cشه!', 'چرا نردبون همیشه بالاست؟ چون هدفش آسمونه!', 'یه روز یه قورباغه میره مدرسه، معلم میگه قورقور نکن!', 'چرا چای هیچ\u200cوقت تنها خورده نمی\u200cشه؟ چون قند همراهشه!', 'معلم: پایتخت ایران؟ شاگرد: تهران، با ترافیکش!', 'چرا ماهی\u200cها مدرسه میرن؟ چون می\u200cخوان باهوش بشن، ولی حافظه\u200cشون کوتاهه!', 'یه نفر میره آرایشگاه میگه موهام رو کوتاه کن، آرایشگر میگه کدومش رو؟', 'چرا اسب هیچ\u200cوقت دروغ نمیگه؟ چون همیشه شیهه می\u200cکشه و راسته!', 'به یارو میگن چرا عجله داری؟ میگه دیرم شده، ولی نمی\u200cدونم کجا!', 'چرا جوراب\u200cها همیشه یکی\u200cشون گم می\u200cشه؟ چون اون یکی رفته سفر!', 'یه روز یه زنبور میره دکتر، دکتر میگه نیشت رو دربیار اول!', 'چرا کتاب هیچ\u200cوقت خسته نمی\u200cشه؟ چون داستانش ادامه داره!', 'معلم: چرا خمیازه می\u200cکشی؟ شاگرد: مغزم داره خودش رو خنک می\u200cکنه!', 'چرا باران می\u200cباره؟ چون ابرها دلشون گرفته!', 'یه نفر میگه من رژیمم، فقط نگاه کردن به غذا چاقم می\u200cکنه!', 'چرا در همیشه باز و بسته می\u200cشه؟ چون تصمیمش عوض می\u200cشه!', 'به یارو میگن چرا ساکتی؟ میگه دارم به جوک بعدی فکر می\u200cکنم!', 'چرا پروانه روی گل می\u200cشینه؟ چون گل صندلیشه!', 'یه روز یه مورچه فیل رو می\u200cبینه میگه چقدر بزرگ شدی!', 'چرا نان همیشه گرمه؟ چون تازه از تنور اومده و خوشحاله!', 'معلم: دو دوتا؟ شاگرد: چهارتا، اگه یکی فرار نکنه!', 'چرا ستاره\u200cها شب میان؟ چون روز خوابن!', 'یه نفر زنگ می\u200cزنه رستوران میگه غذا آماده\u200cست؟ میگن نه، تو آماده\u200cای؟', 'چرا کاغذ هیچ\u200cوقت پرواز نمی\u200cکنه؟ چون هواپیما نشده هنوز!', 'به یارو میگن چرا می\u200cخندی به دیوار؟ میگه دیوار جوک گفت!', 'چرا یخ آب می\u200cشه؟ چون خورشید بغلش می\u200cکنه!', 'یه روز یه گربه میره ماهی\u200cگیری، ماهی میگه امروز نوبت منه!', 'چرا مدادرنگی\u200cها دوستن؟ چون با هم نقاشی می\u200cکشن!', 'معلم: چرا دیر اومدی؟ شاگرد: ساعت زنگ زد، منم جواب دادم خوابم!', 'چرا درخت سیب میده؟ چون قول داده!', 'یه نفر میگه حافظه\u200cی گوشی\u200cم پره، عکسای جوک\u200cهام زیاده!', 'چرا باد میاد؟ چون درخت\u200cها دارن دست تکون میدن!', 'به یارو میگن اسمت چیه؟ میگه همونی که مامانم صدام می\u200cکنه!']


# Feature 3: DM menu, Alireza's exact texts (2026-12-29).
DM_MENU_TEXT = (
    "سلام عزیزم ❤️✨️\n"
    "\n"
    "چی رو میخوای بدونی؟\n"
    "\n"
    "1 قابلیت های ربات چیه؟ 🔱\n"
    "2 قیمت رنت چنده؟ 💲\n"
    "3 صاحب ربات کیه؟ 💡\n"
    "4 راهنمای دستورات ربات 📖\n"
    "\n"
    "برای رنت به @CJ.AZ.1 پیام بده ❤️"
)
DM_FEATURES_TEXT = (
    "قابلیت های ربات 🔱\n"
    "\n"
    "🧠 حافظه جا — با دستور «ربات بیا» میام پیشت و جام رو برای همون "
    "روم ذخیره می‌کنم\n"
    "🕺 دنس بعدی — ۸ تا دنس دارم و با «دنس بعدی» عوض می‌شن\n"
    "💌 منوی پیوی — همین منویی که الان داری می‌بینی؛ گزینه ۴ "
    "راهنمای دستورات رباته 📖\n"
    "📣 اسپم — با setspam متن رو عوض کن، با spam 15 شروع کن، "
    "با stopspam متوقفش کن\n"
    "👋 خوش‌آمدگویی و خداحافظی — وقتی وارد روم می‌شی بهت خوش‌آمد "
    "می‌گم و وقتی می‌ری خداحافظی می‌کنم\n"
    "👕 شبیه بقیه شدن — با «شبیه @username» اسکینم کپی اون پلیر می‌شه\n"
    "🎲 تاس — با «تاس» برات تاس می‌ندازم\n"
    "😂 جوک — با «جوک» برات جوک می‌گم\n"
    "🚶 بیارش و ببرم — با «بیارش @username» اون پلیر رو میارم پیشت "
    "و با «ببرم @username» تو رو می‌برم پیش اون پلیر\n"
    "🛡️ ادمین ربات — فقط صاحب ربات با «ادمین @username» ادمین "
    "می‌کنه و با «حذف ادمین @username» حذف می‌کنه؛ «لیست ادمین» "
    "لیست ادمین‌ها رو نشون می‌ده\n"
    "🤖 هوش مصنوعی — با «هوش مصنوعی روشن» فعال می‌شه و با "
    "«هوش مصنوعی خاموش» غیرفعال؛ وقتی روشنه با ! اول پیام "
    "ازش بپرس، مثل !سلام خوبی؟\n"
    "❓ راهنما — توی روم بنویس help تا راهنمای قابلیت‌ها رو بگم\n"
    "📍 نقطه‌های تلپورت — با p1 تا p9 برو به اون نقطه (برای همه)؛ "
    "g1 تا g9 مخصوص مالک‌ها و ادمین‌هاست؛ با setp1 و setg1 نقطه "
    "تنظیم می‌شه؛ «خاموش تلپورت» و «روشن تلپورت» تلپورت رو "
    "خاموش و روشن می‌کنه\n"
    "🔒 قفل کردن پلیر — با «قفل @username» اون پلیر قفل می‌شه و "
    "نمی‌تونه راه بره؛ با «حذف قفل @username» آزاد می‌شه\n"
    "🚫 بن کردن پلیر — با setban نقطه بن رو تنظیم کن؛ با "
    "«بن @username» اون پلیر بن می‌شه، حتی اگه تو روم نباشه؛ "
    "اگه تو روم باشه همون لحظه می‌ره به نقطه بن و هر بار "
    "وارد روم شد فوری همون‌جا تلپورت می‌شه؛ با «رفع بن @username» "
    "یا «حذف بن @username» از بن درمیاد و «لیست بن» بن‌شده‌ها رو "
    "نشون می‌ده\n"
    "📊 وضعیت — بنویس «وضعیت» تا بگم تو چه رومی‌ام، هوش مصنوعی، "
    "تلپورت و اسپم روشنن یا خاموش و آیدی بن‌شده‌های این روم رو "
    "نشون بدم\n"
    "💌 دستورها توی پیوی — هر دستوری که توی روم کار می‌کنه، توی "
    "پیوی من هم کار می‌کنه\n"
    "📍 تلپورت پلیر به نقطه — مالک‌ها و ادمین‌ها با p1 @username "
    "یا g1 @username اون پلیر رو می‌برن به اون نقطه\n"
    "\n"
    "میتونی منو رنت کنی از @CJ.AZ.1 😍"
)
DM_PRICE_TEXT = (
    "ساعتی : 200k ⏰️\n"
    "روزی : 1mil 🎀\n"
    "هفته‌ای : 4mil 📅\n"
    "\n"
    "میتونی منو رنت کنی از @CJ.AZ.1 😍"
)
DM_OWNER_TEXT = (
    "صاحب من @CJ.AZ.1 است 🔱\n"
    "\n"
    "میتونی منو رنت کنی از @CJ.AZ.1 😍"
)
DM_COMMANDS_TEXT = (
    "ربات بیا . ربات جاش عوض میشه\n"
    "شبیه @username . اسکینش شبیه میشه \n"
    "دنس بعدی . دنس ربات عوض میشه \n"
    "\n"
    "بیارش @username . پلیر رو میاره پیشت \n"
    "قفل @username . پلیر رو قفل میکنه نتونه راه بره\n"
    "حذف قفل @username . پلیر رو آزاد میکنه راه بره\n"
    "\n"
    "g1 تا g9 . موقعیت های تنطیم شده برای تلپورت \n"
    "p1 @username تا p9 @username\n"
    "g1 @username تا g9 @username\n"
    "setp1 تا setp9\n"
    "setg1 تا setg9\n"
    "خاموش تلپورت\n"
    "روشن تلپورت\n"
    "setspam . متن اسپم رو عوض میکنه\n"
    "spam 15 . شروع فرستادن اسپم هر ۱۵ ثانیه یکبار\n"
    "stopspam . اسپم متوقف میشه \n"
    "\n"
    "هوش مصنوعی روشن\n"
    "هوش مصنوعی خاموش\n"
    "اول پیامت ! رو بزار میتونی با هوش مصنوعی ربات چت کنی اگر هوش مصنوعی روشن باشه \n"
    "\n"
    "وضعیت . بهت نشون میده چی فعاله و چی فعال نیست\n"
    "\n"
    "تاس . بین ۱ تا ۶ تاس میندازه \n"
    "جوک . بهت جوک میگه"
)


# Feature 11: in-room help, short chunks (room chat length limits).
HELP_CHUNKS = [
    "📖 راهنمای ربات:\n"
    "🎲 تاس — تاس می‌ندازم\n"
    "😂 جوک — جوک می‌گم\n"
    "🤖 !سؤالت — وقتی هوش مصنوعی روشنه ازش بپرس\n"
    "📍 p1 تا p9 — تلپورت به اون نقطه (برای همه)\n"
    "💌 همه دستورها توی پیوی ربات هم کار می‌کنن",
    "🛡️ لیست ادمین — لیست ادمین‌های ربات\n"
    "📊 وضعیت — وضعیت ربات و روم رو می‌گم\n"
    "💌 پیوی ربات — منوی قابلیت‌ها، قیمت رنت، صاحب ربات و "
    "راهنمای دستورات (گزینه ۴) 📖",
    "— مالک‌ها و ادمین‌ها —\n"
    "🧠 ربات بیا — میام پیشت و جام رو ذخیره می‌کنم\n"
    "🕺 دنس بعدی — دنسم عوض می‌شه، ۸ تا دنس دارم (stop = توقف)\n"
    "👕 شبیه @username — اسکینم کپی اون پلیر می‌شه",
    "🚶 بیارش @username — اون پلیر رو میارم پیشت\n"
    "🚶 ببرم @username — تو رو می‌برم پیش اون پلیر\n"
    "🔒 قفل @username — اون پلیر قفل می‌شه، نمی‌تونه راه بره\n"
    "🔓 حذف قفل @username — اون پلیر آزاد می‌شه\n"
    "🚫 setban — تنظیم نقطه بن توی جای فعلیت\n"
    "🚫 بن @username — بن می‌شه، حتی اگه تو روم نباشه؛ "
    "هر بار وارد شد می‌ره به نقطه بن\n"
    "🚫 رفع بن @username / حذف بن @username / لیست بن\n"
    "📣 setspam متن / spam 15 / stopspam — اسپم",
    "📍 g1 تا g9 — تلپورت مخصوص مالک‌ها و ادمین‌ها\n"
    "📍 setp1 و setg1 — تنظیم نقطه p1 و g1 (تا ۹)\n"
    "📍 خاموش تلپورت / روشن تلپورت — خاموش و روشن کردن تلپورت p/g\n"
    "📍 p1 @username / g1 @username — اون پلیر رو ببر به اون نقطه",
    "— فقط مالک ربات —\n"
    "🛡️ ادمین @username / حذف ادمین @username\n"
    "— فقط مالک ربات و مالک روم —\n"
    "🤖 هوش مصنوعی روشن / هوش مصنوعی خاموش",
]


def _dm_key(text: str) -> str:
    # Compare ignoring spaces/ZWNJ/punctuation and Arabic ي/ك forms,
    # so "قابلیت‌های ربات" and "قابلیت های ربات" both match.
    key = (text or "").strip().lower()
    key = key.replace("ي", "ی").replace("ك", "ک")
    for ch in " \t\r\n‌؟?.,!،":
        key = key.replace(ch, "")
    return key


def _dm_reply(text: str) -> str:
    key = _dm_key(text)
    if key in ("1", "۱", "قابلیتهایربات", "قابلیتهایرباتچیه"):
        return DM_FEATURES_TEXT
    if key in ("2", "۲", "قیمترنت", "قیمترنتچنده"):
        return DM_PRICE_TEXT
    if key in ("3", "۳", "صاحبرباتکیه", "صاحبربات"):
        return DM_OWNER_TEXT
    if key in ("4", "۴", "راهنمایدستوراتربات"):
        return DM_COMMANDS_TEXT
    return DM_MENU_TEXT


_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
                        "01234567890123456789")


def _command_text(message: str) -> str:
    """Normalized command text: no leading "!", single spaces,
    ZWNJ as space, Persian/Arabic digits as Latin."""
    text = " ".join((message or "").strip().lstrip("!").split())
    return text.replace("‌", " ").translate(_DIGITS)


def _is_command(message: str) -> bool:
    """True when a DM text is a known room command (feature 15).

    Anything else in DM keeps Alireza's exact 1/2/3/4 menu.
    """
    raw = (message or "").strip()
    text = _command_text(message)
    if text in ("ربات بیا", "دنس بعدی", "stop", "استاپ", "تاس",
                "جوک", "لیست ادمین", "شبیه", "وضعیت", "help",
                "هوش مصنوعی روشن", "هوش مصنوعی خاموش",
                "خاموش تلپورت", "روشن تلپورت", "stopspam",
                "setspam", "spam", "لیست بن"):
        return True
    if text.lower() in ("help", "stop", "setban"):
        return True
    if text.startswith(("شبیه ", "بیارش ", "ببرم ", "ادمین ",
                        "حذف ادمین ", "قفل ", "حذف قفل ",
                        "بن ", "حذف بن ", "رفع بن ",
                        "setspam ", "spam ")):
        return True
    if re.fullmatch(r"set[pg][1-9]", text.lower()):
        return True
    if re.fullmatch(r"[pg][1-9](\s+@?\S+)?", text.lower()):
        return True
    # "!" question for the AI (feature 10), like in room chat.
    return raw.startswith("!") and len(raw) > 1


def _dance_index(room: dict) -> int:
    saved = room.get("self_dance")
    for i, (_, emote_id, _) in enumerate(SELF_DANCES):
        if saved == emote_id:
            return i
    return 0


def _valid_spot(spot) -> Position | None:
    """Return a Position only if the saved spot is sane, else None."""
    try:
        x, y, z = float(spot["x"]), float(spot["y"]), float(spot["z"])
    except Exception:
        return None
    if not all(math.isfinite(v) and abs(v) <= 1000 for v in (x, y, z)):
        return None
    facing = spot.get("facing", "FrontRight")
    if facing not in FACINGS:
        facing = "FrontRight"
    return Position(x, y, z, facing)


def _is_restrict_moderator_error(error: Exception) -> bool:
    """Server: "Only the room owner can restrict a room moderator".

    Live 2026-12-30, proven by comparison in the same room: the
    bot IS a room moderator and "بیارش @Mohammad_11" (ordinary
    player) worked, but "p1" moving Alireza himself was refused
    with exactly this error - he is a room ADMIN there, not the
    owner. Teleporting counts as restricting, so a moderator bot
    may move ordinary players only; room moderators (and the
    owner) are protected from everyone except the room owner.
    The bot is never the room owner and bots cannot change room
    privileges (SDK set_privileges always refused), so there is
    no server-side workaround; another destination cannot help.
    """
    text = f"{type(error).__name__}: {error}".lower()
    return "restrict a room moderator" in text or \
        "only the room owner can restrict" in text


def _teleport_stop_error(error: Exception) -> bool:
    """True when another destination spot cannot fix the refusal:
    rights (room owner/moderator protected / bot not moderator),
    the moved player gone, a dropped connection, or a rate limit."""
    if _is_restrict_moderator_error(error):
        return True
    text = f"{type(error).__name__}: {error}".lower()
    return any(word in text for word in (
        "moderator rights", "not a moderator", "no permission",
        "forbidden", "not in this room", "not in the room",
        "no such user", "user not found", "timeout",
        "notconnected", "not connected", "connection",
        "disconnected", "name resolution", "молчит",
        "не подключ", "rate", "too many", "лимит"))



# ---- feature 10: AI chat, same method as the Highrise bot ----
# Many free, keyless, OpenAI-compatible hosts RACE in two staggered
# waves: free tiers limit per network/IP, so one host can be
# exhausted while others work; first good answer wins.
# (name, url, model, extra headers); model None = Pollinations GET.
_AI_WAVE1 = [
    ("freeai-fast", "https://api.free.ai/v1/chat/completions", "auto-fast", None),
    ("ch-at", "https://ch.at/v1/chat/completions", "gpt-4o", None),
    ("kilo-small", "https://api.kilo.ai/api/gateway/chat/completions", "kilo-auto/small", None),
    ("ovh-oss", "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "gpt-oss-120b", None),
    ("apisfreellm", "https://api.apisfreellm.com/v1/chat/completions", "free-ai", None),
    ("rewind-qwen", "https://api.rewind.ai/v1/chat/completions/", "qwen/qwen-2.5-7b-instruct", {"Origin": "https://rewind.ai"}),
]
_AI_WAVE2 = [
    ("freeai-chat", "https://api.free.ai/v1/chat/completions", "auto-chat", None),
    ("kilo-free", "https://api.kilo.ai/api/gateway/chat/completions", "kilo-auto/free", None),
    ("blockrun", "https://blockrun.ai/api/v1/chat/completions", "nvidia/nemotron-3.5-lightning", None),
    ("ovh-qwen", "https://oai.endpoints.kepler.ai.cloud.ovh.net/v1/chat/completions", "Qwen3.5-397B-A17B", None),
    ("rewind-4omini", "https://api.rewind.ai/v1/chat/completions/", "gpt-4o-mini", {"Origin": "https://rewind.ai"}),
    ("llm7-codestral", "https://api.llm7.io/v1/chat/completions", "codestral-latest", None),
    ("freeai-mistral", "https://api.free.ai/v1/chat/completions", "mistral", None),
    ("kilo-openrouter", "https://api.kilo.ai/api/gateway/chat/completions", "openrouter/free", None),
    ("llm7-oss", "https://api.llm7.io/v1/chat/completions", "gpt-oss:20b", None),
    ("pollinations", "https://text.pollinations.ai/openai", "openai-fast", None),
    ("pollinations-get", "https://text.pollinations.ai/", None, None),
]
AI_SYSTEM = ("تو ربات ساکورایز علیرضا هستی. فارسی، برادرانه و کوتاه "
             "جواب بده، حداکثر ۳۵۰ کاراکتر، بدون مارک‌داون.")
_AI_BAD = ("free limit reached", "payment required", "rate limit",
           "too many requests", "unauthorized", "api key required",
           "<html", "<!doctype", "insufficient_quota", "quota exceeded")


def _local_answer(q: str) -> str | None:
    # Instant small-talk/time/math: never depends on an AI host.
    q = q.strip().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    if q in ("ساعت", "ساعت چنده", "وقت"):
        return "ساعت " + datetime.datetime.now().strftime("%H:%M") + " هست داداش ⏰"
    if q in ("تاریخ", "امروز چندمه"):
        return "امروز " + datetime.date.today().isoformat() + " هست داداش 📅"
    chat = {"سلام": "سلام داداش ❤️ خوبی؟",
            "سلام داداش": "سلام عزیزم ❤️",
            "سلام خوبی؟": "سلام داداش ❤️ خوبم، تو خوبی؟",
            "سلام خوبی": "سلام داداش ❤️ خوبم، تو خوبی؟",
            "خوبی": "مرسی داداش، خوبم ❤️ تو خوبی؟",
            "خوبی؟": "مرسی داداش، خوبم ❤️ تو خوبی؟",
            "چطوری": "خوبم داداش ❤️ تو چطوری؟",
            "اسمت چیه": "من ربات علیرضام داداش 🤖",
            "کی هستی": "ربات علیرضام داداش 🤖",
            "مرسی": "قربونت داداش ❤️", "ممنون": "قربونت داداش ❤️",
            "خداحافظ": "خداحافظ داداش ❤️", "بای": "بای داداش ❤️"}
    if q in chat:
        return chat[q]
    m = re.fullmatch(r"([0-9.]+)\s*([+\-*/x×])\s*([0-9.]+)", q)
    if m and len(q) < 30:
        a, b = float(m.group(1)), float(m.group(3))
        op = m.group(2)
        try:
            r = {"+": a + b, "-": a - b, "*": a * b, "x": a * b,
                 "×": a * b, "/": a / b}[op]
        except Exception:
            return "تقسیم بر صفر نمی‌شه داداش 😅"
        return f"{q} = {r:g} داداش ✅"
    return None


def _ai_clean(text) -> str | None:
    if not isinstance(text, str):
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"[*_`#>]+", "", text).strip()
    if len(text) < 2 or any(b in text.lower() for b in _AI_BAD):
        return None
    return text[:350]


def _ai_one(provider, msgs, timeout):
    name, url, model, extra = provider
    try:
        headers = {"User-Agent": "Mozilla/5.0",
                   "Accept": "application/json"}
        if extra:
            headers.update(extra)
        if model is None:  # Pollinations plain-text GET
            flat = AI_SYSTEM + "\n" + "\n".join(
                m["content"] for m in msgs[1:])
            req = urllib.request.Request(
                url + urllib.parse.quote(flat[:1500]), headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return _ai_clean(r.read().decode(errors="ignore"))
        headers["Content-Type"] = "application/json"
        # Optional own key via env only - never hardcode a key here.
        key = os.environ.get("AI_API_KEY", "").strip()
        if key and name == "custom":
            headers["Authorization"] = "Bearer " + key
        data = json.dumps({"model": model, "messages": msgs,
                           "max_tokens": 400,
                           "temperature": 0.7}).encode()
        req = urllib.request.Request(url, data=data, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read().decode(errors="ignore"))
        msg = (out.get("choices") or [{}])[0].get("message") or {}
        content = msg.get("content")
        if isinstance(content, list):
            content = " ".join(str(c.get("text", ""))
                               for c in content if isinstance(c, dict))
        return _ai_clean(content)
    except Exception as e:
        print("[ai]", name, e, flush=True)
        return None


def _ai_race(providers, msgs, deadline, per_timeout, stagger=1.2):
    """Staggered race: provider i fires after i*stagger seconds only
    if nobody has answered yet; first good answer wins."""
    import concurrent.futures as _cf
    done = threading.Event()

    def run(i, provider):
        if i and done.wait(i * stagger):
            return None
        if done.is_set():
            return None
        ans = _ai_one(provider, msgs, per_timeout)
        if ans:
            done.set()
        return ans

    pool = _cf.ThreadPoolExecutor(max_workers=max(1, len(providers)))
    try:
        futs = [pool.submit(run, i, p) for i, p in enumerate(providers)]
        end = time.time() + deadline
        pending = set(futs)
        while pending and time.time() < end:
            finished, pending = _cf.wait(
                pending, timeout=max(0.1, end - time.time()),
                return_when=_cf.FIRST_COMPLETED)
            for f in finished:
                try:
                    ans = f.result()
                except Exception:
                    ans = None
                if ans:
                    return ans
        return None
    finally:
        done.set()
        pool.shutdown(wait=False, cancel_futures=True)


def _ai_call(q, history):
    msgs = ([{"role": "system", "content": AI_SYSTEM}]
            + list(history or [])
            + [{"role": "user", "content": q}])
    wave1 = list(_AI_WAVE1)
    base = os.environ.get("AI_BASE_URL", "").strip().rstrip("/")
    if base:  # owner's own gateway, if configured via env
        wave1.insert(0, ("custom", base + "/chat/completions",
                         os.environ.get("AI_MODEL", "auto").strip()
                         or "auto", None))
    ans = _ai_race(wave1, msgs, deadline=14, per_timeout=12)
    if ans:
        return ans
    ans = _ai_race(_AI_WAVE2, msgs, deadline=18, per_timeout=15)
    if ans:
        return ans
    time.sleep(2)  # brief pause, then one last wave-1 retry
    ans = _ai_race(wave1, msgs, deadline=12, per_timeout=10, stagger=0.6)
    if ans:
        return ans
    return "داداش الان هوش مصنوعی جواب نمی‌ده، یه کم دیگه بپرس ❤️"


class CJAZ3Bot(Bot):
    def __init__(self) -> None:
        super().__init__()
        # SDK registers a built-in !help command; remove it.
        commands = getattr(self, "_commands", None)
        if commands is not None:
            commands._by_name.clear()
            commands._commands.clear()
        self._state = self._load_state()
        self._priv_cache: dict[str, tuple[float, bool]] = {}
        self._restore_task: asyncio.Task | None = None
        self._restore_gen = 0  # increments on every (re)connect
        self._seen: dict[str, tuple[float, Location]] = {}
        self._move_lock = asyncio.Lock()
        self._dance_task: asyncio.Task | None = None
        self._dm_handled: dict[str, str] = {}  # conversation -> msg id
        self._spam_task: asyncio.Task | None = None
        self._greeted: dict[str, float] = {}  # user id -> welcome time
        self._farewelled: dict[str, float] = {}  # user id -> bye time
        self._floor_seen: dict[str, Position] = {}  # last floor pos
        self._ai_last: dict[str, float] = {}
        self._ai_hist: dict[str, list] = {}
        self._ai_sem = asyncio.Semaphore(3)
        self._lock_last: dict[str, float] = {}  # lock return throttle
        self._lock_task: asyncio.Task | None = None
        self._lock_inflight: set[str] = set()
        self._lock_absent_logged: set[str] = set()
        # Banned players already sent to the ban spot for this
        # stay in the room, so a duplicate join event does not
        # yank them again after they walked away.
        self._ban_join_done: set[str] = set()
        # Feature 15: while a DM command runs, replies go to that
        # conversation instead of room chat; count them so silent
        # commands can still confirm in DM.
        self._dm_ctx: contextvars.ContextVar = contextvars.ContextVar(
            "pastil_dm_ctx", default=None)

    # ---- place memory: one permanent spot per room ----
    def _load_state(self) -> dict:
        print(f"[place] state file {os.path.abspath(STATE_FILE)} "
              f"exists={os.path.exists(STATE_FILE)}", flush=True)
        try:
            with open(STATE_FILE, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                if not isinstance(data.get("rooms"), dict):
                    data["rooms"] = {}
                if not isinstance(data.get("admins"), list):
                    data["admins"] = []
                if not isinstance(data.get("known_users"), dict):
                    data["known_users"] = {}
                return data
        except Exception:
            pass
        return {"rooms": {}, "admins": [], "known_users": {}}

    def _save(self) -> None:
        try:
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._state, fh, ensure_ascii=False)
            os.replace(tmp, STATE_FILE)
        except Exception as e:
            print(f"[place] save failed: {e!r}", flush=True)

    def _room_key(self) -> str:
        if ROOM_ID:
            return ROOM_ID
        if self.session is not None:
            return self.session.room_info.room_name or "default"
        return "default"

    def _room(self) -> dict:
        return self._state["rooms"].setdefault(self._room_key(), {})

    @property
    def _bot_id(self) -> str:
        return self.session.user_id if self.session else ""


    # --- robust outfit copy (شبیه) ---
    _OUTFIT_CAT = re.compile(
        r"^(body-flesh|eyebrow|eye|nose|mouth|shirt|pants|skirt|"
        r"dress|fullsuit)(?:[-_]|$)")
    _BODY_PARTS = ("body-flesh", "eye", "eyebrow", "nose", "mouth")

    @classmethod
    def _outfit_cat(cls, item_id):
        m = cls._OUTFIT_CAT.match(str(item_id))
        return m.group(1) if m else None

    @classmethod
    def _clean_outfit(cls, items, own_items, add_coverage=True):
        """Clothing only (drop pet/non-clothing), no dup id/category;
        KEEP account-bound clothing: a PREMIUM bot may wear any
        catalog item, so hat/wings/necklace must stay. Fill missing
        body parts from bot's own outfit. Coverage (shirt/pants) is
        only added when add_coverage: a custom "cl-..." item already
        counts as the shirt (or pants) slot server-side even though
        its id has no shirt-/pants- prefix, so blindly adding the
        bot's own shirt on top causes a "two shirt items" rejection
        and must not happen when the outfit may already cover."""
        out, seen_ids, seen_cats = [], set(), set()
        for it in items or []:
            if getattr(it, "type", "") != "clothing":
                continue
            if it.id in seen_ids:
                continue
            cat = cls._outfit_cat(it.id)
            if cat is not None and cat in seen_cats:
                continue
            seen_ids.add(it.id)
            if cat is not None:
                seen_cats.add(cat)
            out.append(it)
        own_by_cat = {}
        for it in own_items or []:
            if getattr(it, "type", "") != "clothing":
                continue
            cat = cls._outfit_cat(it.id)
            if cat is not None and cat not in own_by_cat:
                own_by_cat[cat] = it
        for part in cls._BODY_PARTS:
            if part not in seen_cats and part in own_by_cat:
                out.append(own_by_cat[part]); seen_cats.add(part)
        covered = ({"shirt", "pants"} <= seen_cats or
                   {"shirt", "skirt"} <= seen_cats or
                   "dress" in seen_cats or "fullsuit" in seen_cats)
        if add_coverage and not covered:
            for cat in ("shirt", "pants"):
                if cat not in seen_cats and cat in own_by_cat:
                    out.append(own_by_cat[cat]); seen_cats.add(cat)
        return out

    async def _wear_raw(self, items):
        """Send SetOutfitRequest directly, skipping only the SDK's
        client-side category check. That check guesses categories
        from id prefixes, so a custom "cl-..." shirt looks like no
        shirt at all and the SDK refuses ("body not covered")
        before the server ever sees the outfit -- yet adding a
        real shirt then fails server-side with "two shirt items",
        because the server knows cl-... IS the shirt. The server
        still validates everything; this just lets it decide."""
        body = {"outfit": [{
            "type": getattr(it, "type", "clothing"),
            "amount": getattr(it, "amount", 1),
            "id": it.id,
            "account_bound": bool(getattr(it, "account_bound", False)),
            "active_palette": getattr(it, "active_palette", None),
        } for it in items]}
        await asyncio.wait_for(
            self.api._requester.request(
                "SetOutfitRequest", "info", body), timeout=15)

    async def _wear_robust(self, items, own_items):
        """Copy ALL outfit items. Try full outfit, then the same
        outfit sent raw (custom cl-... shirt: SDK prefix check
        blocks it, server accepts it as the shirt), then cleaned
        variants that differ only in added coverage (own pants /
        own shirt). If the server still rejects the cl-... item,
        replace ONLY it with the bot's own shirt and keep every
        hat/wing/necklace/tattoo. Accessories are only dropped
        as a last resort if every variant fails unknown."""
        print("[outfit] items=" + repr(
            [(getattr(i, "id", "?"), getattr(i, "type", "?"),
              bool(getattr(i, "account_bound", False)))
             for i in (items or [])]), flush=True)
        try:
            await asyncio.wait_for(self.api.wear(items), timeout=15)
            return len(items or [])
        except Exception as e:
            print(f"[outfit] full wear failed: {e!r}", flush=True)
            last = e
        base = self._clean_outfit(items, own_items, add_coverage=False)
        # Raw send of the complete copied outfit: the only way a
        # cl-... shirt (no shirt- prefix) reaches the server,
        # which counts it as the shirt slot. Copies EVERYTHING.
        try:
            await self._wear_raw(base)
            print(f"[outfit] raw wear ok ({len(base)} items)",
                  flush=True)
            return len(base)
        except Exception as e:
            last = e
            print(f"[outfit] raw wear failed: {e!r}", flush=True)
        own_by_cat = {}
        for it in own_items or []:
            if getattr(it, "type", "") != "clothing":
                continue
            cat = self._outfit_cat(it.id)
            if cat in ("shirt", "pants") and cat not in own_by_cat:
                own_by_cat[cat] = it
        base_ids = {i.id for i in base}
        variants = [list(base)]
        for cats in (("pants",), ("shirt",), ("shirt", "pants")):
            extra = [own_by_cat[c] for c in cats
                     if c in own_by_cat and own_by_cat[c].id not in base_ids]
            if extra:
                variants.append(list(base) + extra)
        # If the server itself rejects the custom cl-... shirt,
        # replace ONLY it with the bot's own shirt (+ own pants
        # if the copied pants do not count as coverage either),
        # keeping every hat/wing/necklace/tattoo/bag.
        no_cl = [i for i in base
                 if not str(i.id).startswith("cl-")]
        if len(no_cl) < len(base) and "shirt" in own_by_cat:
            for cats in (("shirt",), ("shirt", "pants")):
                extra = [own_by_cat[c] for c in cats
                         if c in own_by_cat
                         and own_by_cat[c].id not in
                         {i.id for i in no_cl}]
                if extra:
                    variants.append(list(no_cl) + extra)
        essential = set(self._BODY_PARTS) | {
            "shirt", "pants", "skirt", "dress", "fullsuit"}
        # Phase 1: variants; only drop added coverage on a slot
        # conflict, or an item the server explicitly names.
        for variant in variants:
            current = list(variant)
            added = {i.id for i in current} - base_ids
            for _ in range(len(current) + 2):
                if not current:
                    break
                try:
                    await asyncio.wait_for(self.api.wear(current),
                                           timeout=15)
                    print(f"[outfit] cleaned wear ok "
                          f"({len(current)} items)", flush=True)
                    return len(current)
                except Exception as e:
                    last = e
                    print(f"[outfit] cleaned wear failed "
                          f"({len(current)} items): {e!r}", flush=True)
                    msg = str(e).lower()
                    drop = None
                    # Slot conflict: drop OUR added item of that
                    # slot, keep every copied accessory.
                    for slot in ("shirt", "pants", "skirt", "dress",
                                 "fullsuit"):
                        if f"two {slot}" in msg:
                            for it in current:
                                if (it.id in added and
                                        self._outfit_cat(it.id) == slot):
                                    drop = it
                                    break
                        if drop is not None:
                            break
                    if drop is None and "two " in msg:
                        # Conflict but not with an added item: the
                        # copied outfit itself has two of a basic
                        # slot; drop the later basic duplicate,
                        # never an accessory.
                        seen = set()
                        for it in current:
                            cat = self._outfit_cat(it.id)
                            if cat in essential and cat in seen:
                                drop = it
                                break
                            if cat is not None:
                                seen.add(cat)
                    if drop is None and "two " in msg:
                        for slot in ("shirt", "pants", "skirt",
                                     "dress", "fullsuit"):
                            if f"two {slot}" in msg:
                                for it in current:
                                    if self._outfit_cat(it.id) == slot:
                                        drop = it
                                        break
                            if drop is not None:
                                break
                    if drop is None:
                        for it in current:
                            if it.id and it.id in str(e) \
                                    and it.id in added:
                                drop = it
                                break
                    if drop is None:
                        break  # try next coverage variant
                    print(f"[outfit] dropping added/duplicate "
                          f"{drop.id}", flush=True)
                    current = [i for i in current if i is not drop]
                    added.discard(drop.id)
        # Phase 2 (last resort): unknown rejection on every variant.
        # Drop one non-essential item at a time from the fullest
        # variant, accessories last in list order reversed.
        current = list(variants[-1])
        for _ in range(len(current) + 2):
            if not current:
                break
            try:
                await asyncio.wait_for(self.api.wear(current),
                                       timeout=15)
                print(f"[outfit] fallback wear ok "
                      f"({len(current)} items)", flush=True)
                return len(current)
            except Exception as e:
                last = e
                print(f"[outfit] fallback wear failed "
                      f"({len(current)} items): {e!r}", flush=True)
                drop = None
                msg = str(e).lower()
                if "two " in msg:
                    for slot in ("shirt", "pants", "skirt",
                                 "dress", "fullsuit"):
                        if f"two {slot}" in msg:
                            for it in current:
                                if self._outfit_cat(it.id) == slot:
                                    drop = it
                                    break
                        if drop is not None:
                            break
                if drop is None:
                    for it in current:
                        if it.id and it.id in str(e):
                            drop = it
                            break
                if drop is None:
                    for it in reversed(current):
                        if self._outfit_cat(it.id) not in essential:
                            drop = it
                            break
                if drop is None:
                    break
                print(f"[outfit] dropping {drop.id}", flush=True)
                current = [i for i in current if i is not drop]
        raise last

    async def _is_privileged(self, user: User) -> bool:
        # Bot owner, bot admins, room owner, room admins (moderators).
        if user.username.lower() == OWNER_USERNAME.lower():
            return True
        if self._is_bot_admin(user):
            return True
        if self.session is not None and user.id == self.session.room_info.owner_id:
            return True
        cached = self._priv_cache.get(user.id)
        if cached and time.time() - cached[0] < 300:
            return cached[1]
        try:
            priv = await asyncio.wait_for(self.api.privileges(user.id), timeout=15)
            ok = bool(priv.moderator)
        except Exception as e:
            print(f"[place] privileges check failed for {user.username}: {e!r}",
                  flush=True)
            ok = False
        self._priv_cache[user.id] = (time.time(), ok)
        return ok

    def _is_bot_owner(self, user: User) -> bool:
        return user.username.lower() == OWNER_USERNAME.lower()

    def _is_bot_admin(self, user: User) -> bool:
        return user.username.lower() in [str(a).lower()
                                          for a in
                                          self._state.get("admins", [])]

    def _is_owner(self, user: User) -> bool:
        # Owner-level commands (ربات بیا / دنس بعدی / شبیه): bot
        # owner, room owner, and bot admins. A bot admin can do
        # everything the bot owner can do except adding/removing
        # bot admins (feature 9).
        if self._is_bot_owner(user) or self._is_bot_admin(user):
            return True
        return self.session is not None and \
            user.id == self.session.room_info.owner_id

    def _is_room_owner(self, user: User) -> bool:
        return self.session is not None and \
            user.id == self.session.room_info.owner_id

    def _teleport_fail_message(self, error: Exception,
                               moved_user: User,
                               target_label: str,
                               bring: bool = False,
                               point_name: str = "",
                               moved_label: str = "") -> str:
        """Clear Persian reason for a refused teleport.

        Live 2026-12-30: Alireza was a room ADMIN (not the room
        owner), the target was not the room owner either, yet
        "ببرم" only said "نشد ببرمت". The server's misleading
        "needs moderator rights" error has two different causes
        and they must not be confused: teleporting the room
        OWNER is always refused, but if the moved player is not
        the room owner, that same error means the BOT is not a
        moderator of this room (e.g. a rented/new room where it
        was never made moderator). Other refusals (disconnect,
        target gone, blocked destination, rate limit) also get
        their own clear message; the exact server error is in
        the [teleport] log line.
        """
        text = f"{type(error).__name__}: {error}".lower()
        if _is_restrict_moderator_error(error):
            # Moved player is a room moderator/admin (live: Alireza
            # himself, room admin, "p1"): only the room owner may
            # restrict/move a moderator, and the bot is only a
            # moderator. Ordinary players teleport fine ("بیارش"
            # worked in the same room), so say exactly that.
            if self._is_room_owner(moved_user):
                return ("مالک روم رو نمی‌تونم تلپورت کنم 😕 "
                        "سرور اجازه نمی‌ده")
            return (f"@{moved_label or target_label} مدیر رومه، "
                    f"سرور نمی‌ذاره تلپورتش کنم 😕 فقط مالک روم "
                    f"می‌تونه مدیر رو جابه‌جا کنه؛ پلیرهای عادی "
                    f"رو می‌تونم")
        if "moderator rights" in text or "not a moderator" in text \
                or "no permission" in text or "forbidden" in text:
            if self._is_room_owner(moved_user):
                return ("مالک روم رو نمی‌تونم تلپورت کنم 😕 "
                        "سرور اجازه نمی‌ده")
            return ("مدیر این روم نیستم، نمی‌تونم تلپورت کنم 😕 "
                    "اول مدیرم کن")
        if "not in this room" in text or "not in the room" in text \
                or "no such user" in text or "user not found" in text:
            return f"@{target_label} تو روم نیست، نشد 😕"
        if "timeout" in text or "notconnected" in text \
                or "not connected" in text or "connection" in text \
                or "disconnected" in text \
                or "name resolution" in text or "молчит" in text \
                or "не подключ" in text:
            return ("ارتباطم با سرور قطع شده 😕 "
                    "یه کم صبر کن دوباره بزن")
        if "rate" in text or "too many" in text or "лимит" in text:
            return "سرور می‌گه صبر کن 😕 چند ثانیه دیگه دوباره بزن"
        if "occupied" in text or "blocked" in text \
                or "invalid" in text or "unreachable" in text \
                or "destination" in text:
            if point_name:
                return (f"جای نقطه {point_name} بسته‌ست 😕 "
                        f"یه جای خلوت‌تر وایسا و با set{point_name} "
                        f"دوباره تنظیمش کن")
            if bring:
                return "جای کنارت بسته‌ست 😕 یه جای دیگه وایسا دوباره بزن"
            return (f"جای کنار @{target_label} بسته‌ست 😕 "
                    f"بهش بگو یه قدم جابه‌جا بشه")
        if point_name:
            return (f"سرور تلپورت به نقطه {point_name} رو قبول "
                    f"نکرد 😕 یه بار دیگه بزن؛ اگه باز نشد، "
                    f"نقطه رو با set{point_name} یه جای دیگه "
                    f"تنظیم کن")
        return "سرور تلپورت رو قبول نکرد 😕 یه بار دیگه بزن"

    # ---- feature 15: commands in DM ----
    def _remember_user(self, user: User, save: bool = True) -> None:
        # A DM event carries only the sender id, never the username,
        # so remember id -> username for everyone seen in the room;
        # that is how the bot owner / bot admins are recognized in
        # DM with the same access level as in room chat.
        if not user.id or not user.username:
            return
        known = self._state.setdefault("known_users", {})
        if known.get(user.id) == user.username:
            return
        known[user.id] = user.username
        while len(known) > 500:  # keep the file small, newest last
            known.pop(next(iter(known)))
        if save:
            self._save()

    async def _resolve_dm_user(self, user_id: str) -> User:
        # Fresh room roster first (exact username), then remembered
        # users; an unknown sender still gets everyone-level access,
        # and room-owner / room-admin checks work by id alone.
        try:
            fresh = await asyncio.wait_for(
                self.api.list_room_users(), timeout=15)
            for entry in fresh:
                self._seen[entry.user.id] = (time.time(),
                                              entry.location)
                self._remember_user(entry.user, save=False)
                if entry.user.id == user_id:
                    self._save()
                    return entry.user
        except Exception as e:
            print(f"[dm] roster failed: {e!r}", flush=True)
        self._save()
        known = self._state.get("known_users", {})
        return User(id=user_id, username=str(known.get(user_id, "")))

    async def _dm_access_ok(self, user: User, message: str) -> bool:
        # Same access level as room chat; in DM a denied command
        # gets a clear reply instead of room chat's silence.
        text = _command_text(message)
        if text in ("هوش مصنوعی روشن", "هوش مصنوعی خاموش"):
            return self._is_bot_owner(user) or \
                self._is_room_owner(user)
        if text.startswith(("ادمین ", "حذف ادمین ")):
            return self._is_bot_owner(user)
        if text in ("ربات بیا", "دنس بعدی", "stop", "استاپ",
                    "شبیه") or text.startswith("شبیه "):
            return self._is_owner(user)
        if text in ("خاموش تلپورت", "روشن تلپورت", "stopspam",
                    "setspam", "spam", "لیست بن") or \
                text.lower() == "setban" or \
                text.startswith(("بیارش ", "ببرم ", "قفل ",
                                 "حذف قفل ", "بن ", "حذف بن ",
                                 "رفع بن ",
                                 "setspam ", "spam ")) or \
                re.fullmatch(r"set[pg][1-9]", text.lower()):
            return await self._is_privileged(user)
        target = re.fullmatch(r"([pg])[1-9](\s+@?\S+)?",
                              text.lower())
        if target:
            # Bare p = everyone; bare g and p/g with a target
            # player = privileged roles only.
            if target.group(1) == "p" and not target.group(2):
                return True
            return await self._is_privileged(user)
        return True  # everyone: help, status, dice, joke, AI, list

    def _reply_coro(self, text: str):
        # Reply sink for command handling: DM conversation while a
        # DM command runs, room chat otherwise.
        ctx = self._dm_ctx.get()
        if ctx is None:
            return self.api.chat(text)

        async def send():
            ctx["replies"] += 1
            await self.api.send_message(ctx["conversation_id"], text)
        return send()

    async def _dm_ack(self, text: str) -> None:
        # Confirm a normally-silent command, in DM only.
        ctx = self._dm_ctx.get()
        if ctx is not None:
            await self._call("dm", self._reply_coro(text))

    # ---- feature 2: self-dance cycle ----
    def _start_dance(self) -> None:
        self._stop_dance()
        room = self._room()
        idx = _dance_index(room)
        room["self_dance"] = SELF_DANCES[idx][1]
        self._save()
        self._dance_task = asyncio.create_task(self._dance_loop(idx))

    def _stop_dance(self) -> None:
        if self._dance_task and not self._dance_task.done():
            self._dance_task.cancel()
        self._dance_task = None

    async def _dance_loop(self, idx: int) -> None:
        name, emote_id, duration = SELF_DANCES[idx]
        try:
            # Let place-memory restore finish first so walking and
            # emoting never fight; then dance at the saved spot.
            restore = self._restore_task
            if restore is not None and not restore.done():
                try:
                    await asyncio.shield(restore)
                except Exception:
                    pass
            while True:
                ok = await self._call("dance", self.api.emote(emote_id))
                print(f"[dance] {name} ({emote_id}) ok={ok}", flush=True)
                await asyncio.sleep(max(duration, 2.0) if ok else 5)
        except asyncio.CancelledError:
            raise

    # ---- feature 4: spam ----
    def _spam_interval(self, room: dict) -> float:
        try:
            value = float(room.get("spam_interval",
                                   SPAM_DEFAULT_INTERVAL))
        except Exception:
            value = SPAM_DEFAULT_INTERVAL
        return min(max(value, SPAM_MIN_INTERVAL), SPAM_MAX_INTERVAL)

    def _start_spam(self) -> None:
        self._stop_spam_task()
        room = self._room()
        if not room.get("spam_on") or not room.get("spam_text"):
            return
        self._spam_task = asyncio.create_task(self._spam_loop())

    def _stop_spam_task(self) -> None:
        if self._spam_task and not self._spam_task.done():
            self._spam_task.cancel()
        self._spam_task = None

    async def _spam_loop(self) -> None:
        try:
            while True:
                room = self._room()
                text = room.get("spam_text") or ""
                if not room.get("spam_on") or not text:
                    return
                ok = await self._call("spam", self.api.chat(text))
                print(f"[spam] sent ok={ok}: {text!r}", flush=True)
                await asyncio.sleep(self._spam_interval(room))
        except asyncio.CancelledError:
            raise

    def _resume_room_features(self) -> None:
        if self._room().get("self_dance_on", True):
            self._start_dance()
        self._start_spam()
        self._start_lock_watcher()

    async def _call(self, label: str, coro) -> bool:
        try:
            await asyncio.wait_for(coro, timeout=15)
            return True
        except Exception as e:
            print(f"[{label}] failed: {e!r}", flush=True)
            return False

    async def _own_position(self) -> Position | None:
        try:
            fresh = await asyncio.wait_for(
                self.api.list_room_users(), timeout=15)
            for entry in fresh:
                if entry.user.id == self._bot_id or \
                        entry.user.username.lower() == BOT_USERNAME.lower():
                    if isinstance(entry.location, Position):
                        return entry.location
        except Exception as e:
            print(f"[place] own position failed: {e!r}", flush=True)
        return None

    @staticmethod
    def _dist(a: Position, b: Position) -> float:
        return math.hypot(a.x - b.x, a.z - b.z)

    async def _go_to_spot(self, dest: Position) -> Position | None:
        # Walk ONLY, one move at a time, and VERIFY real position from
        # the server after each walk: ack alone is not arrival, and a
        # loose tolerance once declared "arrived" 1.66 away while the
        # bot visibly stood elsewhere. Exact dest first, then small
        # offsets, then midpoint multi-step. Returns the bot's real
        # final Position when verified within ARRIVE_TOL of a target
        # (with dest facing), else None. Teleport stays removed: it
        # made the server end the connection.
        targets = [dest]
        for dx, dz in [(0.7, 0.0), (-0.7, 0.0), (0.0, 0.7), (0.0, -0.7),
                       (1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]:
            targets.append(Position(dest.x + dx, dest.y, dest.z + dz,
                                    dest.facing))
        if dest.y != 0.0:
            targets += [Position(t.x, 0.0, t.z, t.facing) for t in targets]
        async with self._move_lock:
            own = await self._own_position()
            print(f"[place] own before walk: {own!r} dest x={dest.x} "
                  f"y={dest.y} z={dest.z} facing={dest.facing}",
                  flush=True)
            if own is not None and self._dist(own, dest) <= ARRIVE_TOL \
                    and own.facing == dest.facing:
                print("[place] already at dest", flush=True)
                return own
            for target in targets:
                print(f"[place] walk to x={target.x} y={target.y} "
                      f"z={target.z} facing={target.facing}", flush=True)
                if not await self._call("move", self.api.move_to(target)):
                    await asyncio.sleep(1.0)
                    continue
                await asyncio.sleep(MOVE_SETTLE)
                own = await self._own_position()
                print(f"[place] own after walk: {own!r}", flush=True)
                if own is not None and \
                        self._dist(own, target) <= ARRIVE_TOL:
                    if own.facing != dest.facing:
                        # nudge in place to apply facing
                        await self._call("move", self.api.move_to(
                            Position(own.x, own.y, own.z, dest.facing)))
                        await asyncio.sleep(MOVE_SETTLE)
                        own = await self._own_position() or own
                    print(f"[place] walk verified at x={own.x} "
                          f"z={own.z} facing={own.facing}", flush=True)
                    return own
                print("[place] walk ack but not there yet", flush=True)
            # multi-step: midpoint then dest
            own = await self._own_position()
            if own is not None:
                mid = Position((own.x + dest.x) / 2, dest.y,
                               (own.z + dest.z) / 2, dest.facing)
                print(f"[place] multi-step via x={mid.x} z={mid.z}",
                      flush=True)
                if await self._call("move", self.api.move_to(mid)):
                    await asyncio.sleep(MOVE_SETTLE)
                    if await self._call("move", self.api.move_to(dest)):
                        await asyncio.sleep(MOVE_SETTLE)
                        own = await self._own_position()
                        print(f"[place] own after multi-step: {own!r}",
                              flush=True)
                        if own is not None and \
                                self._dist(own, dest) <= ARRIVE_TOL:
                            return own
        print("[place] walk failed to verify arrival", flush=True)
        return None

    async def _restore(self, dest: Position, gen: int) -> None:
        # Return to the bot's OWN saved standing spot after EVERY
        # (re)connect: live, the server ended the connection right
        # after a verified restore, the bot respawned at the room
        # entrance, and a one-shot "already arrived" flag left it
        # there. Arrival means verified own position within
        # ARRIVE_TOL of the exact dest with matching facing.
        # NEVER clear the saved spot.
        try:
            for attempt in range(1, 6):
                if gen != self._restore_gen:
                    print("[place] restore superseded by reconnect",
                          flush=True)
                    return
                await asyncio.sleep(RESTORE_DELAYS[0] if attempt == 1 else RESTORE_DELAYS[1])
                own = await self._own_position()
                if own is not None:
                    d = self._dist(own, dest)
                    print(f"[place] restore attempt {attempt}: own "
                          f"x={own.x} z={own.z} facing={own.facing} "
                          f"dest x={dest.x} z={dest.z} "
                          f"facing={dest.facing} dist={d:.2f}", flush=True)
                    if d <= ARRIVE_TOL and own.facing == dest.facing:
                        print("[place] restore arrived (verified)",
                              flush=True)
                        return
                reached = await self._go_to_spot(dest)
                if reached is not None and \
                        self._dist(reached, dest) <= ARRIVE_TOL:
                    print("[place] restore arrived (verified)",
                          flush=True)
                    return
                print(f"[place] restore attempt {attempt} not at "
                      f"exact spot yet", flush=True)
            print("[place] restore gave up this run, spot kept",
                  flush=True)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[place] restore error: {e!r}", flush=True)

    # ---- lifecycle ----
    async def on_start(self, session) -> None:
        print(f"[bot] online in {session.room_info.room_name} "
              f"subs={sorted(self._subscriptions())}", flush=True)
        # Seed roster silently: players already here get no welcome,
        # but do get a goodbye when they leave.
        try:
            entries = await asyncio.wait_for(
                self.api.list_room_users(), timeout=15)
            for entry in entries:
                self._seen[entry.user.id] = (time.time(), entry.location)
                if isinstance(entry.location, Position):
                    # Seed last floor spot too, so "ببرم" to a
                    # player who later sits still knows where
                    # they were standing.
                    self._floor_seen[entry.user.id] = entry.location
                self._remember_user(entry.user, save=False)
            # A banned player already here when the bot (re)enters
            # goes straight to the ban spot, before anything else.
            for entry in entries:
                if not self._is_self(entry.user):
                    await self._enforce_ban(entry.user,
                                            source="start")
            self._save()
        except Exception as e:
            print(f"[welcome] roster seed failed: {e!r}", flush=True)
        # Every entry into the room re-checks the saved spot, even
        # after a reconnect that followed a verified restore.
        self._restore_gen += 1
        gen = self._restore_gen
        spot = self._room().get("com_spot")
        print(f"[place] restore check room={self._room_key()} "
              f"spot={spot!r}", flush=True)
        if not spot:
            self._resume_room_features()
            return
        dest = _valid_spot(spot)
        if dest is None:
            print("[place] saved spot invalid, clearing it", flush=True)
            self._room().pop("com_spot", None)
            self._save()
            self._resume_room_features()
            return
        if self._restore_task and not self._restore_task.done():
            self._restore_task.cancel()
        self._restore_task = asyncio.create_task(self._restore(dest, gen))
        self._resume_room_features()

    # Roster tracking: without these handlers the SDK never sends
    # join/leave/move events and caller positions go stale.
    # Feature 5: welcome on join, goodbye on leave — never to the
    # bot itself and never duplicated for a repeated event.
    def _is_self(self, user: User) -> bool:
        return (bool(self._bot_id) and user.id == self._bot_id) or \
            user.username.lower() == BOT_USERNAME.lower()

    async def on_user_join(self, user: User, position: Location) -> None:
        already_here = user.id in self._seen
        self._seen[user.id] = (time.time(), position)
        if isinstance(position, Position):
            self._floor_seen[user.id] = position
        if not self._is_self(user):
            # Fastest path for a banned player: teleport to the
            # ban spot FIRST, before remembering/saving the user,
            # before the lock check and before any welcome. Not
            # even a welcome message may go out before it.
            if await self._enforce_ban(user, source="join",
                                       already_here=already_here):
                self._remember_user(user)
                return
            self._remember_user(user)
            # A locked player who rejoins goes straight back to
            # the locked spot.
            self._lock_last.pop(user.id, None)
            await self._enforce_lock(user, position, source="join")
        else:
            self._remember_user(user)
        if self._is_self(user) or already_here:
            return
        if time.time() - self._greeted.get(user.id, 0) < 30:
            return
        self._greeted[user.id] = time.time()
        room_name = ""
        if self.session is not None:
            room_name = (self.session.room_info.room_name or "").strip()
        # Room names can carry color codes like <#FFFF30>; strip
        # them (and tidy spaces) so the welcome stays clean.
        room_name = re.sub(r"<#[0-9A-Fa-f]{3,8}>", "", room_name)
        room_name = " ".join(room_name.split())
        if room_name:
            text = (f"سلام @{user.username} به روم {room_name} "
                    f"خوش آمدی ❤️ امیدوارم اوقات خوبی را سپری کنی ✨️")
        else:
            text = (f"سلام @{user.username} خوش آمدی ❤️ "
                    f"امیدوارم اوقات خوبی را سپری کنی ✨️")
        ok = await self._call("welcome", self.api.chat(text))
        print(f"[welcome] {user.username} ok={ok}", flush=True)

    async def on_user_leave(self, user: User) -> None:
        was_here = self._seen.pop(user.id, None) is not None
        # Next entry is a fresh entry: ban teleport applies again.
        self._ban_join_done.discard(user.id)
        if self._is_self(user):
            return
        if time.time() - self._farewelled.get(user.id, 0) < 30:
            return
        # A leave for someone we never saw may be a stale/duplicate
        # event after reconnect; only farewell known room members,
        # unless we have greeted them before.
        if not was_here and user.id not in self._greeted:
            return
        self._farewelled[user.id] = time.time()
        text = f"خداحافظ @{user.username} 👋 امیدوارم بازم ببینمت ❤️"
        ok = await self._call("goodbye", self.api.chat(text))
        print(f"[goodbye] {user.username} ok={ok}", flush=True)

    # ---- feature 17: ban to a spot (بن) ----
    def _banned(self) -> dict:
        banned = self._room().setdefault("banned", {})
        if not isinstance(banned, dict):
            banned = self._room()["banned"] = {}
        return banned

    def _ban_spot(self) -> Position | None:
        return _valid_spot(self._room().get("ban_spot"))

    def _ban_entry_for(self, user: User):
        """Saved ban uid for this player, remapping a changed id
        by username (same lesson as the lock id remap). The remap
        is NOT saved here: on the join fast path the teleport
        goes out before any disk write."""
        banned = self._banned()
        if isinstance(banned.get(user.id), dict):
            return user.id
        for uid, info in list(banned.items()):
            if isinstance(info, dict) and str(
                    info.get("username", "")).lower() == \
                    user.username.lower():
                banned[user.id] = banned.pop(uid)
                self._ban_join_done.discard(uid)
                print(f"[ban] id remap @{user.username}: {uid} -> "
                      f"{user.id}", flush=True)
                return user.id
        return None

    async def _teleport_to_ban_spot(self, uid: str):
        """(ok, error): exact ban spot first, then spots beside
        it and floor height, with NO sleep between attempts, so
        a banned player entering the room is moved as fast as
        the server allows. Rights/disconnect/rate-limit refusals
        stop at once; another spot cannot fix them."""
        dest = self._ban_spot()
        if dest is None:
            return False, None
        offsets = [(0.0, 0.0), (0.8, 0.0), (-0.8, 0.0),
                   (0.0, 0.8), (0.0, -0.8), (1.2, 1.2),
                   (-1.2, 1.2), (1.2, -1.2), (-1.2, -1.2)]
        heights = [dest.y]
        if dest.y != 0.0:
            heights.append(0.0)
        last_error = None
        for y in heights:
            for dx, dz in offsets:
                spot = Position(dest.x + dx, y, dest.z + dz,
                                dest.facing)
                try:
                    await asyncio.wait_for(
                        self.api.teleport_user(uid, spot), timeout=15)
                    return True, None
                except Exception as e:
                    last_error = e
                    print(f"[ban] teleport of {uid} to x={spot.x} "
                          f"y={spot.y} z={spot.z} refused: "
                          f"{type(e).__name__}: {e} ({e!r})",
                          flush=True)
                    if _teleport_stop_error(e):
                        return False, e
        return False, last_error

    async def _enforce_ban(self, user: User, source: str = "join",
                           already_here: bool = False) -> bool:
        """True when the player is banned (handled: no welcome).
        Teleports them to the ban spot immediately; a duplicate
        join event during the same stay does not yank them again
        after they walked away from the spot."""
        if self._is_self(user):
            return False
        uid = self._ban_entry_for(user)
        if uid is None:
            return False
        if already_here and uid in self._ban_join_done:
            print(f"[ban] @{user.username} duplicate join, "
                  f"already sent to ban spot this stay",
                  flush=True)
            return True
        if self._is_room_owner(user):
            # Banned while out of the room, role unknown then:
            # the room owner can never be teleported/banned.
            self._banned().pop(uid, None)
            self._ban_join_done.discard(uid)
            self._save()
            print(f"[ban] @{user.username} is the room owner, "
                  f"ban removed, not teleported source={source}",
                  flush=True)
            await self._call("ban", self.api.chat(
                "مالک روم رو نمی‌تونم بن کنم 😕 سرور اجازه نمی‌ده"))
            return True
        if self._ban_spot() is None:
            print(f"[ban] @{user.username} banned but no ban "
                  f"spot set (setban) source={source}", flush=True)
            return True
        ok, error = await self._teleport_to_ban_spot(uid)
        print(f"[ban] @{user.username} entry source={source} "
              f"teleported to ban spot ok={ok} error={error!r}",
              flush=True)
        if ok:
            self._ban_join_done.add(uid)
            self._save()  # persist a possible id remap
        elif error is not None and \
                _is_restrict_moderator_error(error):
            # Banned while out of the room, role unknown then:
            # a room moderator can never be teleported/banned.
            self._banned().pop(uid, None)
            self._ban_join_done.discard(uid)
            self._save()
            print(f"[ban] @{user.username} is a room moderator, "
                  f"ban removed, not teleported source={source}",
                  flush=True)
            await self._call("ban", self.api.chat(
                f"@{user.username} مدیر رومه، نمی‌تونم بنش کنم 😕 "
                f"سرور فقط به مالک روم اجازه می‌ده مدیر رو "
                f"محدود کنه"))
        return True

    # ---- feature 13: lock (قفل), like Highrise lok ----
    def _locked(self) -> dict:
        locked = self._room().setdefault("locked", {})
        if not isinstance(locked, dict):
            locked = self._room()["locked"] = {}
        return locked

    def _lock_entry_for(self, user: User):
        """(uid, spot) for a locked user, remapping a changed id.

        Live, a locked player could walk freely: if the move-event
        user id ever differs from the id saved at lock time (from
        the roster), the old code silently found no lock and did
        nothing. Match by username as a fallback and re-key.
        """
        locked = self._locked()
        info = locked.get(user.id)
        if isinstance(info, dict):
            return user.id, _valid_spot(info)
        for uid, info in list(locked.items()):
            if isinstance(info, dict) and str(
                    info.get("username", "")).lower() == \
                    user.username.lower():
                locked[user.id] = locked.pop(uid)
                self._lock_last.pop(uid, None)
                self._save()
                print(f"[lock] id remap @{user.username}: {uid} -> "
                      f"{user.id}", flush=True)
                return user.id, _valid_spot(locked[user.id])
        return None, None

    async def _enforce_lock(self, user: User,
                            position: Location,
                            source: str = "move") -> bool:
        # Locked player moved away: teleport them back to the spot
        # where they were locked. Called from move events AND from
        # a periodic roster poll, because live the player walked
        # freely - move events alone did not return them (they may
        # not arrive, or arrive while a long handler blocks the
        # SDK's sequential event queue). Every step is logged.
        if self._is_self(user):
            return False
        uid, spot = self._lock_entry_for(user)
        if uid is None:
            return False
        if spot is None:
            print(f"[lock] @{user.username} locked but saved spot "
                  f"invalid: {self._locked().get(uid)!r} "
                  f"source={source}", flush=True)
            return False
        if not isinstance(position, Position):
            print(f"[lock] @{user.username} location is not a floor "
                  f"position: {position!r} source={source}",
                  flush=True)
            return False
        dist = self._dist(position, spot)
        print(f"[lock] check @{user.username} source={source} "
              f"pos x={position.x} y={position.y} z={position.z} "
              f"spot x={spot.x} y={spot.y} z={spot.z} "
              f"dist={dist:.2f}", flush=True)
        if dist <= LOCK_TOL:
            return False
        if uid in self._lock_inflight:
            print(f"[lock] return of @{user.username} already in "
                  f"flight, skipping source={source}", flush=True)
            return False
        now = time.time()
        wait = LOCK_RETURN_THROTTLE - (now - self._lock_last.get(uid, 0))
        if wait > 0:
            print(f"[lock] return of @{user.username} throttled "
                  f"{wait:.2f}s source={source}", flush=True)
            return False
        self._lock_last[uid] = now
        self._lock_inflight.add(uid)
        try:
            await asyncio.wait_for(
                self.api.teleport_user(uid, spot), timeout=15)
            print(f"[lock] @{user.username} returned to "
                  f"x={spot.x} z={spot.z} source={source} ok=True",
                  flush=True)
            return True
        except Exception as e:
            # e.g. bot not moderator: keep the lock, back off a
            # little, and log the exact server refusal. A locked
            # room moderator can never be returned (only the room
            # owner may restrict a moderator), so back off long
            # instead of spamming the same refusal every poll.
            self._lock_last[uid] = now + (
                300.0 if _is_restrict_moderator_error(e) else 1.0)
            print(f"[lock] return of @{user.username} refused "
                  f"source={source}: {e!r}", flush=True)
            return False
        finally:
            self._lock_inflight.discard(uid)

    def _start_lock_watcher(self) -> None:
        if self._lock_task and not self._lock_task.done():
            return
        self._lock_task = asyncio.create_task(self._lock_watch_loop())
        print("[lock] watcher started", flush=True)

    async def _lock_watch_loop(self) -> None:
        # Backup enforcement: every LOCK_POLL_INTERVAL seconds,
        # read fresh positions from the server and return any
        # locked player who is away from their spot, even if no
        # move event arrived for them.
        try:
            while True:
                await asyncio.sleep(LOCK_POLL_INTERVAL)
                locked = self._locked()
                if not locked:
                    continue
                try:
                    fresh = await asyncio.wait_for(
                        self.api.list_room_users(), timeout=15)
                except Exception as e:
                    print(f"[lock] poll roster failed: {e!r}",
                          flush=True)
                    continue
                present = set()
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    uid, spot = self._lock_entry_for(entry.user)
                    if uid is None:
                        continue
                    present.add(uid)
                    self._lock_absent_logged.discard(uid)
                    await self._enforce_lock(entry.user,
                                             entry.location,
                                             source="poll")
                for uid, info in list(self._locked().items()):
                    if uid not in present and \
                            uid not in self._lock_absent_logged:
                        self._lock_absent_logged.add(uid)
                        name = info.get("username", "?") \
                            if isinstance(info, dict) else "?"
                        print(f"[lock] poll: @{name} locked but not "
                              f"in room roster", flush=True)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[lock] watcher error: {e!r}", flush=True)

    async def on_user_move(self, user: User, position: Location) -> None:
        self._seen[user.id] = (time.time(), position)
        if isinstance(position, Position):
            self._floor_seen[user.id] = position
        if user.username.lower() == OWNER_USERNAME.lower():
            print(f"[place] move event {user.username}: {position!r}",
                  flush=True)
        await self._enforce_lock(user, position)

    async def on_error(self, error: Exception, event) -> None:
        print(f"[bot] error: {error!r}", flush=True)

    # ---- feature 3: DM menu (private messages ONLY) ----
    async def on_message(self, user_id: str, conversation_id: str,
                         is_new_conversation: bool) -> None:
        # The event carries no text: read the newest message, then
        # reply with send_message. Never answer our own message, or
        # the reply would trigger another event and loop forever.
        try:
            if user_id and user_id == self._bot_id:
                print("[dm] own event ignored", flush=True)
                return
            msgs = await asyncio.wait_for(
                self.api.messages(conversation_id), timeout=15)
            if not msgs:
                print(f"[dm] empty conversation {conversation_id}",
                      flush=True)
                return
            latest = msgs[0]
            sender = getattr(latest, "sender_id", "") or ""
            if sender and sender == self._bot_id:
                print("[dm] latest is our own message, ignored",
                      flush=True)
                return
            msg_id = getattr(latest, "message_id", "") or ""
            if msg_id and self._dm_handled.get(conversation_id) == msg_id:
                print(f"[dm] duplicate event for {msg_id}, ignored",
                      flush=True)
                return
            text = getattr(latest, "content", "") or ""
            print(f"[dm] from {user_id}: {text!r} "
                  f"new={is_new_conversation}", flush=True)
            if msg_id:
                self._dm_handled[conversation_id] = msg_id
            # Feature 15: a known room command runs in DM with the
            # same access level; the exact 1/2/3/4 menu options and
            # every other private message keep the menu reply.
            menu_reply = _dm_reply(text)
            if menu_reply is DM_MENU_TEXT and _is_command(text):
                sender_id = sender or user_id
                user = await self._resolve_dm_user(sender_id)
                print(f"[dm] command from @{user.username or '?'} "
                      f"({sender_id}): {text!r}", flush=True)
                if not await self._dm_access_ok(user, text):
                    await asyncio.wait_for(
                        self.api.send_message(
                            conversation_id,
                            "این دستور برای تو نیست 😕"), timeout=15)
                    print(f"[dm] command denied for "
                          f"@{user.username or '?'}: {text!r}",
                          flush=True)
                    return
                await self.on_chat(user, text,
                                   _dm_conversation=conversation_id)
                return
            reply = menu_reply
            await asyncio.wait_for(
                self.api.send_message(conversation_id, reply), timeout=15)
            print(f"[dm] replied to {user_id}: {reply.splitlines()[0]!r}",
                  flush=True)
        except Exception as e:
            print(f"[dm] error: {e!r}", flush=True)

    async def on_chat(self, user: User, message: str,
                      _dm_conversation: str | None = None) -> None:
        self._remember_user(user)
        if _dm_conversation is None:
            await self._handle_chat(user, message)
            return
        ctx = {"conversation_id": _dm_conversation, "replies": 0}
        token = self._dm_ctx.set(ctx)
        try:
            await self._handle_chat(user, message)
            if ctx["replies"] == 0:
                # Silent-in-room command: confirm in DM.
                await self._call("dm", self._reply_coro("انجام شد ✅"))
        finally:
            self._dm_ctx.reset(token)

    async def _handle_chat(self, user: User, message: str) -> None:
        print(f"[chat] {user.username}: {message!r}", flush=True)
        text = " ".join((message or "").strip().lstrip("!").split())
        # Feature 4: spam commands (privileged roles).
        raw = (message or "").strip()
        if raw.startswith("!"):
            raw = raw[1:].lstrip()
        parts = raw.split(None, 1)
        cmd = parts[0].lower() if parts else ""
        arg = parts[1].strip() if len(parts) > 1 else ""
        # Feature 10: AI toggle (bot owner / room owner ONLY, not
        # bot admins) and "!" questions for everyone while on.
        # Known "!" commands (spam, dance, outfit, teleport, ...)
        # keep working: they are excluded here and handled below.
        ai_text = text.replace("‌", " ")
        if ai_text in ("هوش مصنوعی روشن", "هوش مصنوعی خاموش"):
            if not (self._is_bot_owner(user)
                    or self._is_room_owner(user)):
                print(f"[ai] toggle denied for {user.username}",
                      flush=True)
                return
            on = ai_text.endswith("روشن")
            self._room()["ai_on"] = on
            self._save()
            reply = ("هوش مصنوعی روشن شد 🤖 با ! اول پیام ازم بپرس"
                     if on else "هوش مصنوعی خاموش شد 🤖")
            ok = await self._call("ai", self._reply_coro(reply))
            print(f"[ai] {'on' if on else 'off'} by {user.username} "
                  f"ok={ok}", flush=True)
            return
        # Feature 11: help for everyone, any case.
        if text.lower() == "help":
            for chunk in HELP_CHUNKS:
                ok = await self._call("help", self._reply_coro(chunk))
                print(f"[help] chunk for {user.username} ok={ok}",
                      flush=True)
                await asyncio.sleep(0.4)
            return
        # Feature 14: status for everyone.
        if text.replace("‌", " ") == "وضعیت":
            room = self._room()
            room_name = ""
            if self.session is not None:
                room_name = (self.session.room_info.room_name
                             or "").strip()
            room_name = re.sub(r"<#[0-9A-Fa-f]{3,8}>", "", room_name)
            room_name = " ".join(room_name.split()) or "نامشخص"
            def on_off(value):
                return "روشن ✅" if value else "خاموش ❌"
            dance_name = SELF_DANCES[_dance_index(room)][0]
            if not room.get("self_dance_on", True):
                dance_name += " (متوقف)"
            points = room.get("points") or {}
            points_set = sorted(points) if isinstance(points, dict) \
                else []
            locked = room.get("locked") or {}
            locked_names = [str(v.get("username", "?"))
                            for v in locked.values()
                            if isinstance(v, dict)] \
                if isinstance(locked, dict) else []
            banned = room.get("banned") or {}
            banned_names = [str(v.get("username", "?"))
                            for v in banned.values()
                            if isinstance(v, dict)] \
                if isinstance(banned, dict) else []
            admins = [str(a) for a in self._state.get("admins", [])]
            spam_line = on_off(room.get("spam_on"))
            if room.get("spam_on"):
                spam_line += (f" (هر {int(self._spam_interval(room))}"
                              f" ثانیه)")
            reply = (
                f"📊 وضعیت ربات @{BOT_USERNAME}\n"
                f"🏠 روم: {room_name}\n"
                f"👑 صاحب ربات: @{OWNER_USERNAME}\n"
                f"🤖 هوش مصنوعی: {on_off(room.get('ai_on'))}\n"
                f"📍 تلپورت p/g: "
                f"{on_off(room.get('teleport_on', True))}\n"
                f"📣 اسپم: {spam_line}\n"
                f"🕺 دنس: {dance_name}\n"
                f"📍 نقطه‌های تنظیم‌شده: "
                f"{'، '.join(points_set) if points_set else 'هیچ‌کدام'}\n"
                f"🔒 پلیرهای قفل‌شده: "
                f"{'، '.join('@' + n for n in locked_names) if locked_names else 'هیچ‌کس'}\n"
                f"🚫 پلیرهای بن‌شده: "
                f"{'، '.join('@' + n for n in banned_names) if banned_names else 'هیچ‌کس'}\n"
                f"🛡️ ادمین‌های ربات: "
                f"{'، '.join('@' + a for a in admins) if admins else 'هیچ‌کس'}")
            ok = await self._call("status", self._reply_coro(reply))
            print(f"[status] for {user.username} ok={ok}", flush=True)
            return
        # Feature 12: p/g teleport points.
        pg_text = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹",
                                               "0123456789"))
        pg_lower = pg_text.lower()
        toggle_text = pg_text.replace("‌", " ")
        set_match = re.fullmatch(r"set([pg])([1-9])", pg_lower)
        # Feature 16: "p1 @username" / "g1 @username" teleports
        # that player to the point (privileged roles only).
        go_match = re.fullmatch(r"([pg])([1-9])(?:\s+@?(\S+))?",
                                pg_text, re.IGNORECASE)
        if toggle_text in ("خاموش تلپورت", "روشن تلپورت") \
                or set_match or go_match:
            room = self._room()
            if toggle_text in ("خاموش تلپورت", "روشن تلپورت"):
                if not await self._is_privileged(user):
                    print(f"[points] toggle denied for "
                          f"{user.username}", flush=True)
                    return
                on = toggle_text.startswith("روشن")
                room["teleport_on"] = on
                self._save()
                reply = ("تلپورت روشن شد 📍" if on
                         else "تلپورت خاموش شد 📍")
                ok = await self._call("points", self._reply_coro(reply))
                print(f"[points] teleport {'on' if on else 'off'} "
                      f"by {user.username} ok={ok}", flush=True)
                return
            if set_match:
                kind, num = set_match.group(1), set_match.group(2)
                name = f"{kind}{num}"
                if not await self._is_privileged(user):
                    print(f"[points] set{name} denied for "
                          f"{user.username}", flush=True)
                    return
                pos = None
                try:
                    fresh = await asyncio.wait_for(
                        self.api.list_room_users(), timeout=15)
                    for entry in fresh:
                        self._seen[entry.user.id] = (time.time(),
                                                      entry.location)
                        if entry.user.id == user.id and \
                                isinstance(entry.location, Position):
                            pos = entry.location
                except Exception as e:
                    print(f"[points] roster failed: {e!r}", flush=True)
                if pos is None:
                    seen = self._seen.get(user.id)
                    if seen and isinstance(seen[1], Position):
                        pos = seen[1]
                if pos is None:
                    pos = self._floor_seen.get(user.id)
                if pos is None:
                    await self._call("points", self._reply_coro(
                        f"نشد نقطه {name} رو تنظیم کنم 😕"))
                    return
                points = room.setdefault("points", {})
                if not isinstance(points, dict):
                    points = room["points"] = {}
                points[name] = {"x": pos.x, "y": pos.y, "z": pos.z,
                                "facing": pos.facing}
                self._save()
                print(f"[points] {name} set by {user.username} at "
                      f"x={pos.x} y={pos.y} z={pos.z}", flush=True)
                await self._call("points", self._reply_coro(
                    f"نقطه {name} تنظیم شد 📍"))
                return
            # go_match: bare p for everyone; bare g and p/g with a
            # target player are privileged only.
            kind, num = go_match.group(1).lower(), go_match.group(2)
            target_name = (go_match.group(3) or "").strip()
            name = f"{kind}{num}"
            if (kind == "g" or target_name) and \
                    not await self._is_privileged(user):
                print(f"[points] {name} denied for {user.username}",
                      flush=True)
                return
            if not room.get("teleport_on", True):
                await self._call("points", self._reply_coro(
                    "تلپورت خاموشه 😕"))
                print(f"[points] {name} while off by "
                      f"{user.username}", flush=True)
                return
            points = room.get("points") or {}
            dest = _valid_spot(points.get(name)) \
                if isinstance(points, dict) else None
            if dest is None:
                await self._call("points", self._reply_coro(
                    f"نقطه {name} تنظیم نشده 😕"))
                print(f"[points] {name} not set, asked by "
                      f"{user.username}", flush=True)
                return
            move_user, move_label = user, user.username
            if target_name:
                move_user = None
                try:
                    fresh = await asyncio.wait_for(
                        self.api.list_room_users(), timeout=15)
                    for entry in fresh:
                        self._seen[entry.user.id] = (
                            time.time(), entry.location)
                        self._remember_user(entry.user, save=False)
                        if entry.user.username.lower() == \
                                target_name.lower():
                            move_user = entry.user
                except Exception as e:
                    print(f"[points] roster failed: {e!r}",
                          flush=True)
                if move_user is None:
                    found = self.room.find(target_name)
                    if found is not None:
                        move_user = found.user
                if move_user is None:
                    print(f"[points] @{target_name} not in room",
                          flush=True)
                    await self._call("points", self._reply_coro(
                        f"@{target_name} تو روم نیست، نشد 😕"))
                    return
                move_label = move_user.username
                if self._is_self(move_user):
                    # Never teleport the bot itself: place memory
                    # owns where the bot stands.
                    await self._call("points", self._reply_coro(
                        "منو نمی‌تونم تلپورت کنم، بنویس «ربات بیا» 😕"))
                    return
            # Live 2026-12-30: setp1 said the point was set, then
            # "p1" only said "نشد ببرمت به نقطه p1" although
            # Alireza was a room admin (not owner) and the bot IS
            # a room moderator. One exact attempt is not enough:
            # the exact spot can be occupied (he was standing on
            # it), blocked, or at a height the server refuses.
            # Like "ببرم", try the exact point first, then spots
            # beside it, then floor height; log the server's
            # exact error per attempt. Rights / disconnect /
            # rate-limit refusals cannot be fixed by another
            # spot, so stop and say which one it is clearly.
            print(f"[points] {name} teleport of {move_label} by "
                  f"{user.username} caller_room_owner="
                  f"{self._is_room_owner(user)} moved_room_owner="
                  f"{self._is_room_owner(move_user)} dest "
                  f"x={dest.x} y={dest.y} z={dest.z} "
                  f"facing={dest.facing}", flush=True)
            offsets = [(0.0, 0.0), (0.8, 0.0), (-0.8, 0.0),
                       (0.0, 0.8), (0.0, -0.8), (1.2, 1.2),
                       (-1.2, 1.2), (1.2, -1.2), (-1.2, -1.2)]
            heights = [dest.y]
            if dest.y != 0.0:
                heights.append(0.0)
            last_error = None
            ack_not_arrived = False
            arrived_ok = False
            attempt = 0
            for y in heights:
                if arrived_ok or last_error is not None and \
                        _teleport_stop_error(last_error):
                    break
                for dx, dz in offsets:
                    attempt += 1
                    spot = Position(dest.x + dx, y, dest.z + dz,
                                    dest.facing)
                    try:
                        await asyncio.wait_for(
                            self.api.teleport_user(move_user.id,
                                                   spot),
                            timeout=15)
                    except Exception as e:
                        last_error = e
                        print(f"[points] {name} attempt={attempt} "
                              f"dest x={spot.x} y={spot.y} "
                              f"z={spot.z} refused: "
                              f"{type(e).__name__}: {e} ({e!r})",
                              flush=True)
                        if _teleport_stop_error(e):
                            break
                        await asyncio.sleep(TAKE_RETRY_DELAY)
                        continue
                    # Ack is not arrival: verify moved position.
                    arrived = None
                    try:
                        fresh = await asyncio.wait_for(
                            self.api.list_room_users(), timeout=15)
                        for entry in fresh:
                            self._seen[entry.user.id] = (
                                time.time(), entry.location)
                            if entry.user.id == move_user.id and \
                                    isinstance(entry.location,
                                               Position):
                                arrived = entry.location
                    except Exception as e:
                        print(f"[points] {name} verify failed: "
                              f"{e!r}", flush=True)
                    print(f"[points] {name} attempt={attempt} dest "
                          f"x={spot.x} y={spot.y} z={spot.z} ack, "
                          f"{move_label} now={arrived!r}",
                          flush=True)
                    if arrived is None or \
                            self._dist(arrived, dest) <= 2.0:
                        arrived_ok = True
                        break
                    ack_not_arrived = True
                    await asyncio.sleep(TAKE_RETRY_DELAY)
            if not arrived_ok:
                print(f"[points] {name} teleport of {move_label} "
                      f"all attempts failed "
                      f"last_error={last_error!r} "
                      f"ack_not_arrived={ack_not_arrived}",
                      flush=True)
                if last_error is not None:
                    reply = self._teleport_fail_message(
                        last_error, move_user, move_label,
                        point_name=name)
                elif ack_not_arrived:
                    reply = (f"سرور قبول کرد ولی به نقطه {name} "
                             f"جابه‌جا نشدی 😕 یه بار دیگه بزن؛ "
                             f"اگه باز نشد، نقطه رو با set{name} "
                             f"یه جای دیگه تنظیم کن")
                else:
                    reply = (f"نشد ببرمت به نقطه {name} 😕 "
                             f"نقطه رو با set{name} یه جای دیگه "
                             f"تنظیم کن")
                await self._call("points", self._reply_coro(reply))
                return
            print(f"[points] {move_label} teleported to {name} "
                  f"x={dest.x} z={dest.z} by {user.username}",
                  flush=True)
            await self._call("points", self._reply_coro(
                f"@{move_label} رفت به نقطه {name} 📍"))
            return
        raw_msg = (message or "").strip()
        if raw_msg.startswith("!") and len(raw_msg) > 1:
            question = raw_msg[1:].strip()
            q_text = " ".join(question.split()).replace("‌", " ")
            known = (
                q_text in ("ربات بیا", "دنس بعدی", "تاس", "جوک",
                           "لیست ادمین", "شبیه", "stop", "استاپ",
                           "وضعیت", "help",
                           "هوش مصنوعی روشن", "هوش مصنوعی خاموش")
                or q_text.startswith(("شبیه ", "بیارش ", "ببرم ",
                                      "ادمین ", "حذف ادمین ",
                                      "قفل ", "حذف قفل ",
                                      "بن ", "حذف بن ",
                                      "رفع بن "))
                or q_text in ("لیست بن",)
                or cmd in ("setspam", "spam", "stopspam", "setban"))
            if question and not known:
                if not self._room().get("ai_on"):
                    print(f"[ai] question while off from "
                          f"{user.username}: {question!r}", flush=True)
                    await self._call("ai", self._reply_coro(
                        "هوش مصنوعی خاموشه 🤖"))
                    return
                q = question.strip(" !؟?،,") or question
                local = _local_answer(q)
                if local:  # instant, never waits on AI cooldown
                    ok = await self._call("ai", self._reply_coro(local))
                    print(f"[ai] local for {user.username} ok={ok}: "
                          f"{local!r}", flush=True)
                    return
                now = time.time()
                if now - self._ai_last.get(user.id, 0) < 4:
                    print(f"[ai] cooldown {user.username}", flush=True)
                    return
                self._ai_last[user.id] = now
                async with self._ai_sem:
                    hist = self._ai_hist.get(user.id, [])[-6:]
                    ans = await asyncio.to_thread(_ai_call, q, hist)
                hist = hist + [{"role": "user", "content": q},
                               {"role": "assistant", "content": ans}]
                self._ai_hist[user.id] = hist[-6:]
                ok = await self._call("ai", self._reply_coro(ans))
                print(f"[ai] answer for {user.username} ok={ok}: "
                      f"{ans!r}", flush=True)
                return
        # Feature 17: ban to a spot (privileged roles).
        # "setban" saves the caller's current spot as the ban
        # spot; "بن @username" bans + teleports at once (and on
        # every later entry, see _enforce_ban); "حذف بن @username" /
        # "رفع بن @username"
        # unbans; "لیست بن" lists the banned players.
        ban_text = text.replace("‌", " ")
        if ban_text.lower() == "setban" or ban_text == "لیست بن" \
                or ban_text.startswith(("بن ", "حذف بن ", "رفع بن ")):
            if not await self._is_privileged(user):
                print(f"[ban] '{ban_text}' denied for "
                      f"{user.username}", flush=True)
                return
            if ban_text == "لیست بن":
                names = [str(v.get("username", "?"))
                         for v in self._banned().values()
                         if isinstance(v, dict)]
                reply = ("🚫 بن‌شده‌ها: " + "، ".join(
                    f"@{n}" for n in names)) if names \
                    else "🚫 کسی بن نیست"
                ok = await self._call("ban", self._reply_coro(reply))
                print(f"[ban] list by {user.username} ok={ok}: "
                      f"{names!r}", flush=True)
                return
            if ban_text.lower() == "setban":
                pos = None
                try:
                    fresh = await asyncio.wait_for(
                        self.api.list_room_users(), timeout=15)
                    for entry in fresh:
                        self._seen[entry.user.id] = (time.time(),
                                                      entry.location)
                        if entry.user.id == user.id and \
                                isinstance(entry.location, Position):
                            pos = entry.location
                except Exception as e:
                    print(f"[ban] setban roster failed: {e!r}",
                          flush=True)
                if pos is None:
                    seen = self._seen.get(user.id)
                    if seen and isinstance(seen[1], Position):
                        pos = seen[1]
                if pos is None:
                    pos = self._floor_seen.get(user.id)
                if pos is None:
                    await self._call("ban", self._reply_coro(
                        "نشد نقطه بن رو تنظیم کنم 😕 وقتی تو روم "
                        "وایسادی دوباره setban بزن"))
                    return
                self._room()["ban_spot"] = {
                    "x": pos.x, "y": pos.y, "z": pos.z,
                    "facing": pos.facing}
                self._save()
                print(f"[ban] ban spot set by {user.username} at "
                      f"x={pos.x} y={pos.y} z={pos.z}", flush=True)
                await self._call("ban", self._reply_coro(
                    "نقطه بن تنظیم شد 🚫"))
                return
            unban = ban_text.startswith(("حذف بن ", "رفع بن "))
            verb = ("حذف بن" if ban_text.startswith("حذف بن ")
                    else "رفع بن" if unban else "بن")
            target_name = ban_text[len(verb):].strip() \
                .lstrip("@").strip()
            if not target_name:
                return
            banned = self._banned()
            if unban:
                hit = next((uid for uid, info in banned.items()
                            if isinstance(info, dict) and
                            str(info.get("username", "")).lower()
                            == target_name.lower()), None)
                if hit is None:
                    await self._call("ban", self._reply_coro(
                        f"@{target_name} بن نیست 😕"))
                    print(f"[ban] unban @{target_name} by "
                          f"{user.username}: not banned", flush=True)
                    return
                label = banned[hit].get("username", target_name)
                del banned[hit]
                self._ban_join_done.discard(hit)
                self._save()
                print(f"[ban] @{label} unbanned by {user.username}",
                      flush=True)
                await self._call("ban", self._reply_coro(
                    f"@{label} از بن دراومد ✅"))
                return
            if self._ban_spot() is None:
                await self._call("ban", self._reply_coro(
                    "اول نقطه بن رو تنظیم کن 😕 برو جای دلخواه "
                    "وایسا و بنویس setban"))
                print(f"[ban] ban @{target_name} by "
                      f"{user.username}: no ban spot set",
                      flush=True)
                return
            target_entry = None
            try:
                fresh = await asyncio.wait_for(
                    self.api.list_room_users(), timeout=15)
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    if entry.user.username.lower() == \
                            target_name.lower():
                        target_entry = entry
            except Exception as e:
                print(f"[ban] roster failed: {e!r}", flush=True)
            if target_entry is None:
                found = self.room.find(target_name)
                if found is not None:
                    target_entry = found
            if target_entry is None:
                # Ban works even while the player is out of the
                # room: save them in this room's ban list and
                # teleport them to the ban spot on entry. The
                # SDK has no username lookup, so a player the
                # bot has seen before is saved under their real
                # id (known_users), anyone else by name only and
                # matched by username on entry (_ban_entry_for).
                if target_name.lower() == BOT_USERNAME.lower():
                    await self._call("ban", self._reply_coro(
                        "خودمو نمی‌تونم بن کنم 😕"))
                    return
                existing = next(
                    (info for info in banned.values()
                     if isinstance(info, dict) and str(
                         info.get("username", "")).lower()
                     == target_name.lower()), None)
                already = existing is not None
                known_id = next(
                    (uid for uid, name in self._state.get(
                        "known_users", {}).items()
                     if str(name).lower() == target_name.lower()),
                    None)
                label = target_name
                if known_id is not None:
                    label = str(self._state["known_users"]
                                [known_id])
                    if self.session is not None and \
                            known_id == \
                            self.session.room_info.owner_id:
                        print(f"[ban] room owner @{label} cannot "
                              f"be banned", flush=True)
                        await self._call("ban", self._reply_coro(
                            "مالک روم رو نمی‌تونم بن کنم 😕 "
                            "سرور اجازه نمی‌ده"))
                        return
                    # Role check when possible; if it fails, ban
                    # anyway and _enforce_ban handles a moderator
                    # on entry with a clear message.
                    try:
                        priv = await asyncio.wait_for(
                            self.api.privileges(known_id),
                            timeout=15)
                    except Exception as e:
                        priv = None
                        print(f"[ban] privileges check for "
                              f"@{label} failed: {e!r}",
                              flush=True)
                    if priv is not None and getattr(
                            priv, "moderator", None):
                        print(f"[ban] room moderator @{label} "
                              f"cannot be banned", flush=True)
                        await self._call("ban", self._reply_coro(
                            f"@{label} مدیر رومه، نمی‌تونم بنش "
                            f"کنم 😕 سرور فقط به مالک روم اجازه "
                            f"می‌ده مدیر رو محدود کنه"))
                        return
                    key = known_id
                else:
                    key = f"name:{target_name.lower()}"
                if already:
                    # Keep the originally saved username casing.
                    label = str(existing.get("username", label))
                else:
                    banned[key] = {"username": label}
                self._save()
                print(f"[ban] @{label} banned by {user.username} "
                      f"while out of room already={already} "
                      f"key={key}", flush=True)
                reply = (f"@{label} از قبل بنه 🚫 وقتی وارد روم "
                         f"بشه می‌ره به نقطه بن" if already else
                         f"@{label} بن شد 🚫 الان تو روم نیست؛ "
                         f"وقتی وارد روم بشه فوری می‌ره به "
                         f"نقطه بن")
                await self._call("ban", self._reply_coro(reply))
                return
            label = target_entry.user.username
            if self._is_self(target_entry.user):
                await self._call("ban", self._reply_coro(
                    "خودمو نمی‌تونم بن کنم 😕"))
                return
            if self._is_room_owner(target_entry.user):
                print(f"[ban] room owner @{label} cannot be banned",
                      flush=True)
                await self._call("ban", self._reply_coro(
                    "مالک روم رو نمی‌تونم بن کنم 😕 سرور اجازه نمی‌ده"))
                return
            # Room moderators/admins are protected the same way:
            # only the room owner may restrict a moderator, so the
            # ban teleport would always be refused. If the check
            # itself fails, ban as below and report the refusal.
            try:
                priv = await asyncio.wait_for(
                    self.api.privileges(target_entry.user.id),
                    timeout=15)
            except Exception as e:
                priv = None
                print(f"[ban] privileges check for @{label} "
                      f"failed: {e!r}", flush=True)
            if priv is not None and getattr(priv, "moderator", None):
                print(f"[ban] room moderator @{label} cannot be "
                      f"banned", flush=True)
                await self._call("ban", self._reply_coro(
                    f"@{label} مدیر رومه، نمی‌تونم بنش کنم 😕 "
                    f"سرور فقط به مالک روم اجازه می‌ده مدیر رو "
                    f"محدود کنه"))
                return
            already = any(
                isinstance(info, dict) and str(
                    info.get("username", "")).lower()
                == label.lower() for info in banned.values())
            # Drop a by-name entry saved while they were out of
            # the room; the real id entry replaces it.
            for uid, info in list(banned.items()):
                if uid != target_entry.user.id and isinstance(
                        info, dict) and str(
                        info.get("username", "")).lower() == \
                        label.lower():
                    banned.pop(uid)
                    self._ban_join_done.discard(uid)
            banned[target_entry.user.id] = {"username": label}
            self._save()
            ok, error = await self._teleport_to_ban_spot(
                target_entry.user.id)
            if ok:
                self._ban_join_done.add(target_entry.user.id)
            print(f"[ban] @{label} banned by {user.username} "
                  f"already={already} teleported ok={ok} "
                  f"error={error!r}", flush=True)
            if ok:
                reply = (f"@{label} از قبل بنه 🚫" if already
                         else f"@{label} بن شد 🚫")
            elif error is not None:
                reply = (f"@{label} بن شد ولی نشد الان ببرمش به "
                         f"نقطه بن 😕 " + self._teleport_fail_message(
                             error, target_entry.user, label,
                             point_name="ban", moved_label=label))
            else:
                reply = (f"@{label} بن شد ولی نشد الان ببرمش به "
                         f"نقطه بن 😕 یه بار دیگه بن بزن")
            await self._call("ban", self._reply_coro(reply))
            return
        # Feature 13: lock/unlock a player (privileged roles).
        # "قفل @username" locks them where they stand; every move
        # away teleports them back (see _enforce_lock).
        # "حذف قفل @username" frees them.
        lock_text = text.replace("‌", " ")
        if lock_text.startswith(("قفل ", "حذف قفل ")):
            unlock = lock_text.startswith("حذف قفل ")
            verb = "حذف قفل" if unlock else "قفل"
            if not await self._is_privileged(user):
                print(f"[lock] '{verb}' denied for {user.username}",
                      flush=True)
                return
            target_name = lock_text[len(verb):].strip() \
                .lstrip("@").strip()
            if not target_name:
                return
            locked = self._locked()
            if unlock:
                hit = next((uid for uid, info in locked.items()
                            if isinstance(info, dict) and
                            str(info.get("username", "")).lower()
                            == target_name.lower()), None)
                if hit is None:
                    await self._call("lock", self._reply_coro(
                        f"@{target_name} قفل نیست 😕"))
                    print(f"[lock] unlock @{target_name} by "
                          f"{user.username}: not locked", flush=True)
                    return
                label = locked[hit].get("username", target_name)
                del locked[hit]
                self._lock_last.pop(hit, None)
                self._save()
                print(f"[lock] @{label} unlocked by {user.username}",
                      flush=True)
                await self._call("lock", self._reply_coro(
                    f"@{label} آزاد شد 🔓"))
                return
            # Lock: fresh server position of the target.
            target_entry = None
            try:
                fresh = await asyncio.wait_for(
                    self.api.list_room_users(), timeout=15)
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    if entry.user.username.lower() == \
                            target_name.lower():
                        target_entry = entry
            except Exception as e:
                print(f"[lock] roster failed: {e!r}", flush=True)
            if target_entry is None:
                found = self.room.find(target_name)
                if found is not None:
                    target_entry = found
            if target_entry is None:
                print(f"[lock] @{target_name} not in room", flush=True)
                await self._call("lock", self._reply_coro(
                    f"@{target_name} تو روم نیست، نشد 😕"))
                return
            label = target_entry.user.username
            if self._is_self(target_entry.user):
                await self._call("lock", self._reply_coro(
                    "خودمو نمی‌تونم قفل کنم 😕"))
                return
            if self._is_room_owner(target_entry.user):
                # Server refuses teleporting the room owner, so a
                # lock on them could never hold; say so clearly.
                print(f"[lock] room owner @{label} cannot be locked",
                      flush=True)
                await self._call("lock", self._reply_coro(
                    "مالک روم رو نمی‌تونم قفل کنم 😕 سرور اجازه نمی‌ده"))
                return
            # Same protection for room moderators/admins: only the
            # room owner may restrict a moderator, so the return
            # teleport would always be refused and the lock could
            # never hold. Check privileges first; if that check
            # itself fails, lock as before (enforcement backs off
            # long on the restrict refusal).
            try:
                priv = await asyncio.wait_for(
                    self.api.privileges(target_entry.user.id),
                    timeout=15)
            except Exception as e:
                priv = None
                print(f"[lock] privileges check for @{label} "
                      f"failed: {e!r}", flush=True)
            if priv is not None and getattr(priv, "moderator", None):
                print(f"[lock] room moderator @{label} cannot be "
                      f"locked", flush=True)
                await self._call("lock", self._reply_coro(
                    f"@{label} مدیر رومه، نمی‌تونم قفلش کنم 😕 "
                    f"سرور فقط به مالک روم اجازه می‌ده مدیر رو "
                    f"محدود کنه"))
                return
            pos = target_entry.location \
                if isinstance(target_entry.location, Position) else None
            if pos is None:
                pos = self._floor_seen.get(target_entry.user.id)
            if pos is None:
                await self._call("lock", self._reply_coro(
                    f"نشد @{label} رو قفل کنم 😕"))
                return
            already = target_entry.user.id in locked
            locked[target_entry.user.id] = {
                "username": label, "x": pos.x, "y": pos.y, "z": pos.z,
                "facing": pos.facing}
            self._lock_last.pop(target_entry.user.id, None)
            self._save()
            print(f"[lock] @{label} locked by {user.username} at "
                  f"x={pos.x} y={pos.y} z={pos.z} already={already}",
                  flush=True)
            self._start_lock_watcher()
            await self._call("lock", self._reply_coro(
                f"@{label} قفل شد 🔒" if not already
                else f"@{label} از قبل قفله 🔒"))
            return
        # Feature 9: bot admins. Only the bot owner adds/removes;
        # everyone can see the list. Commands exactly as Alireza
        # named them: "ادمین @username", "حذف ادمین @username",
        # "لیست ادمین".
        admin_text = text.replace("‌", " ")
        if admin_text == "لیست ادمین":
            admins = [str(a) for a in self._state.get("admins", [])]
            if admins:
                reply = "🛡️ ادمین‌های ربات: " + "، ".join(
                    f"@{a}" for a in admins)
            else:
                reply = "🛡️ ربات ادمین نداره"
            ok = await self._call("admin", self._reply_coro(reply))
            print(f"[admin] list by {user.username} ok={ok}: "
                  f"{admins!r}", flush=True)
            return
        add_admin = admin_text.startswith("ادمین ")
        remove_admin = admin_text.startswith("حذف ادمین ")
        if add_admin or remove_admin:
            if not self._is_bot_owner(user):
                print(f"[admin] denied for {user.username}", flush=True)
                return
            prefix = "حذف ادمین " if remove_admin else "ادمین "
            target_name = admin_text[len(prefix):].strip() \
                .lstrip("@").strip()
            if not target_name:
                return
            # Canonical case from the room when the player is here;
            # otherwise keep the typed name so the owner can add
            # someone who is not in the room right now.
            try:
                fresh = await asyncio.wait_for(
                    self.api.list_room_users(), timeout=15)
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    if entry.user.username.lower() == \
                            target_name.lower():
                        target_name = entry.user.username
            except Exception as e:
                print(f"[admin] roster failed: {e!r}", flush=True)
            admins = self._state.setdefault("admins", [])
            existing = next((a for a in admins
                             if str(a).lower() == target_name.lower()),
                            None)
            if add_admin:
                if target_name.lower() in (OWNER_USERNAME.lower(),
                                           BOT_USERNAME.lower()):
                    reply = f"@{target_name} خودش صاحب/خود رباته 😄"
                elif existing is not None:
                    reply = f"@{existing} از قبل ادمین رباته 🛡️"
                else:
                    admins.append(target_name)
                    self._save()
                    reply = f"@{target_name} ادمین ربات شد 🛡️"
                print(f"[admin] add @{target_name} by "
                      f"{user.username}: {reply!r}", flush=True)
            else:
                if existing is None:
                    reply = f"@{target_name} ادمین ربات نیست 😕"
                else:
                    admins.remove(existing)
                    self._save()
                    reply = f"@{existing} از ادمینی ربات حذف شد 🛡️"
                print(f"[admin] remove @{target_name} by "
                      f"{user.username}: {reply!r}", flush=True)
            await self._call("admin", self._reply_coro(reply))
            return
        if cmd in ("setspam", "spam", "stopspam"):
            if not await self._is_privileged(user):
                print(f"[spam] {cmd} denied for {user.username}",
                      flush=True)
                return
            room = self._room()
            if cmd == "setspam":
                if not arg:
                    print("[spam] setspam without text ignored",
                          flush=True)
                    await self._dm_ack("متن اسپم رو بنویس: setspam متن 📣")
                    return
                room["spam_text"] = arg
                self._save()
                print(f"[spam] text set by {user.username}: {arg!r}",
                      flush=True)
                await self._dm_ack("متن اسپم تنظیم شد 📣")
                return
            if cmd == "stopspam":
                room["spam_on"] = False
                self._save()
                self._stop_spam_task()
                print(f"[spam] stopped by {user.username}", flush=True)
                await self._dm_ack("اسپم متوقف شد 🛑")
                return
            # cmd == "spam": optional interval in seconds (Latin or
            # Persian digits); no number keeps previous/default.
            if arg:
                digits = arg.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹",
                                                     "0123456789"))
                try:
                    room["spam_interval"] = min(
                        max(float(digits), SPAM_MIN_INTERVAL),
                        SPAM_MAX_INTERVAL)
                except ValueError:
                    print(f"[spam] bad interval {arg!r} ignored",
                          flush=True)
                    await self._dm_ack(
                        "فاصله اسپم باید عدد باشه، مثل spam 15 📣")
                    return
            if not room.get("spam_text"):
                print("[spam] no spam text set yet, not starting",
                      flush=True)
                await self._dm_ack(
                    "اول متن اسپم رو تنظیم کن: setspam متن 📣")
                return
            room["spam_on"] = True
            room["spam_interval"] = self._spam_interval(room)
            self._save()
            print(f"[spam] started by {user.username} every "
                  f"{room['spam_interval']}s: {room['spam_text']!r}",
                  flush=True)
            self._start_spam()
            await self._dm_ack(
                f"اسپم شروع شد 📣 هر {int(room['spam_interval'])} ثانیه")
            return
        # Feature 7: dice and jokes (everyone).
        if text in ("تاس", "جوک"):
            if text == "تاس":
                reply = f"🎲 تاس اومد: {random.randint(1, 6)}"
            else:
                reply = "😂 " + random.choice(JOKES)
            ok = await self._call("fun", self._reply_coro(reply))
            print(f"[{text}] for {user.username} ok={ok}: {reply!r}",
                  flush=True)
            return
        if text == "دنس بعدی":
            if not self._is_owner(user):
                print(f"[dance] 'دنس بعدی' denied for {user.username}",
                      flush=True)
                return
            room = self._room()
            idx = (_dance_index(room) + 1) % len(SELF_DANCES)
            room["self_dance"] = SELF_DANCES[idx][1]
            room["self_dance_on"] = True
            self._save()
            print(f"[dance] next by {user.username}: "
                  f"{SELF_DANCES[idx][0]} ({SELF_DANCES[idx][1]})",
                  flush=True)
            self._start_dance()
            await self._dm_ack(f"دنس بعدی: {SELF_DANCES[idx][0]}")
            return
        if text.lower() in ("stop", "استاپ"):
            if not self._is_owner(user):
                print(f"[dance] stop denied for {user.username}",
                      flush=True)
                return
            self._room()["self_dance_on"] = False
            self._save()
            self._stop_dance()
            print(f"[dance] stopped by {user.username}", flush=True)
            await self._dm_ack("دنس متوقف شد 🛑")
            return
        # Feature 6: outfit copy (bot owner / room owner / bot admins).
        shabih = text.replace("‌", " ")
        if shabih == "شبیه" or shabih.startswith("شبیه "):
            if not self._is_owner(user):
                print(f"[outfit] 'شبیه' denied for {user.username}",
                      flush=True)
                return
            target_name = shabih[len("شبیه"):].strip().lstrip("@").strip()
            target_id, target_label = user.id, user.username
            if target_name:
                target_id, target_label = "", target_name
                try:
                    fresh = await asyncio.wait_for(
                        self.api.list_room_users(), timeout=15)
                    for entry in fresh:
                        self._seen[entry.user.id] = (time.time(),
                                                      entry.location)
                        if entry.user.username.lower() == \
                                target_name.lower():
                            target_id = entry.user.id
                            target_label = entry.user.username
                except Exception as e:
                    print(f"[outfit] roster failed: {e!r}", flush=True)
                if not target_id:
                    found = self.room.find(target_name)
                    if found is not None:
                        target_id = found.user.id
                        target_label = found.user.username
                if not target_id:
                    print(f"[outfit] @{target_name} not in room",
                          flush=True)
                    await self._call("outfit", self._reply_coro(
                        f"@{target_name} تو روم نیست، نشد 😕"))
                    return
            try:
                items = await asyncio.wait_for(
                    self.api.outfit_of(target_id), timeout=15)
                own_items = []
                if self._bot_id:
                    try:
                        own_items = await asyncio.wait_for(
                            self.api.outfit_of(self._bot_id), timeout=15)
                    except Exception as e:
                        print(f"[outfit] own outfit failed: {e!r}",
                              flush=True)
                worn = await self._wear_robust(items, own_items)
            except Exception as e:
                print(f"[outfit] copy @{target_label} failed: {e!r}",
                      flush=True)
                await self._call("outfit", self._reply_coro(
                    f"نشد اسکینم شبیه @{target_label} بشه 😕"))
                return
            print(f"[outfit] copied @{target_label} by {user.username} "
                  f"({worn} items)", flush=True)
            await self._call("outfit", self._reply_coro(
                f"اسکینم شبیه @{target_label} شد 👕"))
            return
        # Feature 8: bring/take (privileged roles).
        # "بیارش @username" teleports that player to the caller;
        # "ببرم @username" teleports the caller to that player.
        # SDK teleport_user needs the bot to be a room MODERATOR
        # (designer alone is not enough); a server refusal is
        # reported in room chat instead of failing silently.
        move_cmd = text.replace("‌", " ")
        if move_cmd.startswith(("بیارش ", "ببرم ")):
            bring = move_cmd.startswith("بیارش ")
            verb = "بیارش" if bring else "ببرم"
            if not await self._is_privileged(user):
                print(f"[teleport] '{verb}' denied for {user.username}",
                      flush=True)
                return
            target_name = move_cmd[len(verb):].strip().lstrip("@").strip()
            if not target_name:
                return
            # Live: bot IS a room moderator and "بیارش" works, but
            # the server refuses every teleport OF the room owner
            # with the misleading "needs moderator rights" error.
            # SDK api.teleport_user: "the bot follows the same rules
            # as a human moderator"; api.moderate: a moderator
            # cannot punish/move the room owner. No other SDK
            # method moves another user (move_to/sit_on move only
            # the bot; paired emotes unavailable). So still TRY
            # one real teleport below; on a rights refusal, fall
            # tell the caller clearly; the bot itself stays put.
            # Fresh server positions for caller and target alike:
            # roster positions have gone stale live before.
            caller_pos = target_entry = None
            try:
                fresh = await asyncio.wait_for(
                    self.api.list_room_users(), timeout=15)
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    if isinstance(entry.location, Position):
                        self._floor_seen[entry.user.id] = \
                            entry.location
                    if entry.user.id == user.id and \
                            isinstance(entry.location, Position):
                        caller_pos = entry.location
                    if entry.user.username.lower() == target_name.lower():
                        target_entry = entry
            except Exception as e:
                print(f"[teleport] '{verb}' roster failed for "
                      f"{user.username} -> @{target_name}: {e!r}",
                      flush=True)
            if target_entry is None:
                found = self.room.find(target_name)
                if found is not None:
                    target_entry = found
            if target_entry is None:
                print(f"[teleport] @{target_name} not in room",
                      flush=True)
                await self._call("teleport", self._reply_coro(
                    f"@{target_name} تو روم نیست، نشد 😕"))
                return
            target_label = target_entry.user.username
            if bring and self._is_self(target_entry.user):
                # Never teleport the bot itself: place memory owns
                # where the bot stands ("ربات بیا" moves it).
                await self._call("teleport", self._reply_coro(
                    "منو نمی‌تونم بیارم، بنویس «ربات بیا» 😕"))
                return
            if caller_pos is None:
                seen = self._seen.get(user.id)
                if seen and isinstance(seen[1], Position):
                    caller_pos = seen[1]
            target_pos = target_entry.location \
                if isinstance(target_entry.location, Position) else None
            if target_pos is not None:
                self._floor_seen[target_entry.user.id] = target_pos
            elif not bring:
                # Sitting target: location is an AnchorPosition with
                # no floor coordinates; use last known floor spot.
                target_pos = self._floor_seen.get(target_entry.user.id)
                if target_pos is None:
                    seen = self._seen.get(target_entry.user.id)
                    if seen and isinstance(seen[1], Position):
                        target_pos = seen[1]
                print(f"[teleport] 'ببرم @{target_label}' target "
                      f"sitting, last floor pos={target_pos!r}",
                      flush=True)
            print(f"[teleport] '{verb} @{target_label}' by "
                  f"{user.username} caller_room_owner="
                  f"{self._is_room_owner(user)} target_room_owner="
                  f"{self._is_room_owner(target_entry.user)} "
                  f"caller_pos={caller_pos!r} "
                  f"target_loc={target_entry.location!r} "
                  f"target_pos={target_pos!r}", flush=True)
            if bring:
                move_id, dest = target_entry.user.id, caller_pos
                if dest is None:
                    print(f"[teleport] 'بیارش @{target_label}' no "
                          f"destination position (caller sitting?)",
                          flush=True)
                    await self._call("teleport", self._reply_coro(
                        "جای کنارت رو نمی‌دونم 😕 "
                        "وقتی وایسادی دوباره بزن"))
                    return
                try:
                    await asyncio.wait_for(
                        self.api.teleport_user(move_id, dest), timeout=15)
                except Exception as e:
                    print(f"[teleport] 'بیارش @{target_label}' by "
                          f"{user.username} refused: "
                          f"{type(e).__name__}: {e} ({e!r})", flush=True)
                    await self._call("teleport", self._reply_coro(
                        self._teleport_fail_message(
                            e, target_entry.user, target_label,
                            bring=True)))
                    return
                print(f"[teleport] 'بیارش @{target_label}' by "
                      f"{user.username} ok", flush=True)
                await self._call("teleport", self._reply_coro(
                    f"@{target_label} رو آوردم پیشت ✅"))
                return
            # "ببرم": live, "بیارش" worked but one exact teleport of
            # the caller onto the target was refused. Try beside the
            # target first (exact spot is occupied), then exact,
            # farther offsets and floor height; log the server's
            # exact error per attempt; wait out a possible teleport
            # rate limit and retry once with fresh positions; verify
            # the caller really arrived near the target.
            if target_pos is None:
                # Target is sitting and the bot never saw them
                # standing (e.g. they were already seated when
                # the bot joined): AnchorPosition has no floor
                # coordinates and no API gives the furniture's
                # spot, so say exactly that instead of a bare
                # "نشد ببرمت".
                print(f"[teleport] 'ببرم @{target_label}' no "
                      f"destination position (target sitting, "
                      f"floor spot unknown)", flush=True)
                await self._call("teleport", self._reply_coro(
                    f"@{target_label} نشسته و جاش رو نمی‌دونم 😕 "
                    f"وقتی وایساد دوباره بزن"))
                return
            print(f"[teleport] 'ببرم @{target_label}' by "
                  f"{user.username} caller_pos={caller_pos!r} "
                  f"target_pos={target_pos!r}", flush=True)
            offsets = [(0.8, 0.0), (-0.8, 0.0), (0.0, 0.8), (0.0, -0.8),
                       (0.0, 0.0), (1.2, 1.2), (-1.2, 1.2),
                       (1.2, -1.2), (-1.2, -1.2)]
            last_error = None
            ack_not_arrived = False
            for pass_no in (1, 2):
                if pass_no == 2:
                    await asyncio.sleep(TAKE_RATE_WAIT)
                    try:
                        fresh = await asyncio.wait_for(
                            self.api.list_room_users(), timeout=15)
                        for entry in fresh:
                            self._seen[entry.user.id] = (
                                time.time(), entry.location)
                            if isinstance(entry.location, Position):
                                self._floor_seen[entry.user.id] = \
                                    entry.location
                            if entry.user.id == target_entry.user.id and \
                                    isinstance(entry.location, Position):
                                target_pos = entry.location
                    except Exception as e:
                        last_error = e
                        print(f"[teleport] 'ببرم' refresh failed: "
                              f"{type(e).__name__}: {e} ({e!r})",
                              flush=True)
                    print(f"[teleport] 'ببرم @{target_label}' retry "
                          f"pass, target_pos={target_pos!r}",
                          flush=True)
                heights = [target_pos.y]
                if target_pos.y != 0.0:
                    heights.append(0.0)
                attempt = 0
                for y in heights:
                    for dx, dz in offsets:
                        attempt += 1
                        dest = Position(target_pos.x + dx, y,
                                        target_pos.z + dz,
                                        target_pos.facing)
                        try:
                            await asyncio.wait_for(
                                self.api.teleport_user(user.id, dest),
                                timeout=15)
                        except Exception as e:
                            last_error = e
                            print(f"[teleport] 'ببرم @{target_label}' "
                                  f"pass={pass_no} attempt={attempt} "
                                  f"dest x={dest.x} y={dest.y} "
                                  f"z={dest.z} refused: "
                                  f"{type(e).__name__}: {e} ({e!r})",
                                  flush=True)
                            if "moderator rights" in str(e).lower() \
                                    or _is_restrict_moderator_error(e):
                                # Rights refusal: caller is the room
                                # owner or a room moderator/admin
                                # (both protected), OR the bot is
                                # not moderator of this room.
                                # Other spots cannot fix either;
                                # say which one it is clearly; the
                                # bot does NOT walk anywhere
                                # (Alireza: bot stays put).
                                await self._call(
                                    "teleport", self._reply_coro(
                                        self._teleport_fail_message(
                                            e, user, target_label,
                                            moved_label=user.username)))
                                print(f"[teleport] 'ببرم @{target_label}'"
                                      f" rights refusal, bot stays",
                                      flush=True)
                                return
                            await asyncio.sleep(TAKE_RETRY_DELAY)
                            continue
                        # Ack is not arrival: verify caller position.
                        arrived = None
                        try:
                            fresh = await asyncio.wait_for(
                                self.api.list_room_users(), timeout=15)
                            for entry in fresh:
                                if entry.user.id == user.id and \
                                        isinstance(entry.location,
                                                   Position):
                                    arrived = entry.location
                        except Exception as e:
                            print(f"[teleport] 'ببرم' verify failed: "
                                  f"{e!r}", flush=True)
                        print(f"[teleport] 'ببرم @{target_label}' "
                              f"pass={pass_no} attempt={attempt} "
                              f"dest x={dest.x} y={dest.y} z={dest.z} "
                              f"ack, caller now={arrived!r}",
                              flush=True)
                        if arrived is None or \
                                self._dist(arrived, target_pos) <= 2.0:
                            await self._call("teleport", self._reply_coro(
                                f"بردمت پیش @{target_label} ✅"))
                            return
                        ack_not_arrived = True
                        await asyncio.sleep(TAKE_RETRY_DELAY)
            print(f"[teleport] 'ببرم @{target_label}' by "
                  f"{user.username} all attempts failed "
                  f"last_error={last_error!r} "
                  f"ack_not_arrived={ack_not_arrived}", flush=True)
            if last_error is not None:
                reply = self._teleport_fail_message(
                    last_error, user, target_label,
                    moved_label=user.username)
            elif ack_not_arrived:
                reply = ("سرور قبول کرد ولی جابه‌جا نشدی 😕 "
                         "یه بار دیگه بزن")
            else:
                reply = "نشد ببرمت 😕 یه بار دیگه بزن"
            await self._call("teleport", self._reply_coro(reply))
            return
        if text != "ربات بیا":
            return
        try:
            # Bot owner, room owner and bot admins (no room admins).
            if not self._is_owner(user):
                print(f"[place] 'ربات بیا' denied for {user.username}",
                      flush=True)
                return
            # Roster positions went stale live (same coordinates after
            # the caller moved), so always ask the server fresh.
            roster = self.room.find(user.username)
            print(f"[place] roster {user.username}: "
                  f"{roster.location!r}" if roster else
                  f"[place] roster {user.username}: missing", flush=True)
            seen = self._seen.get(user.id)
            print(f"[place] last move event {user.username}: "
                  f"{seen[1]!r} age={time.time() - seen[0]:.1f}s"
                  if seen else
                  f"[place] last move event {user.username}: none",
                  flush=True)
            pos = None
            try:
                fresh = await asyncio.wait_for(
                    self.api.list_room_users(), timeout=15)
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    if entry.user.id == user.id:
                        print(f"[place] fresh server {user.username}: "
                              f"{entry.location!r}", flush=True)
                        if isinstance(entry.location, Position):
                            pos = entry.location
            except Exception as e:
                print(f"[place] fresh position failed: {e!r}", flush=True)
            if pos is None and seen and isinstance(seen[1], Position) \
                    and time.time() - seen[0] < 120:
                pos = seen[1]
                print("[place] using last move event position", flush=True)
            if pos is None:
                print(f"[place] caller {user.username} position not found",
                      flush=True)
                await self._dm_ack(
                    "تو روم نیستی، نشد بیام پیشت 😕")
                return
            if self._restore_task and not self._restore_task.done():
                self._restore_task.cancel()
            print(f"[place] caller spot x={pos.x} y={pos.y} z={pos.z} "
                  f"facing={pos.facing}; walking there, then saving "
                  f"the BOT's own final standing spot", flush=True)
            was_dancing = self._room().get("self_dance_on", True)
            self._stop_dance()
            reached = await self._go_to_spot(pos)
            if was_dancing:
                self._start_dance()
            final = reached or await self._own_position() or pos
            self._room()["com_spot"] = {"x": final.x, "y": final.y,
                                        "z": final.z,
                                        "facing": final.facing}
            self._save()
            print(f"[place] bot standing spot saved for "
                  f"{self._room_key()} by {user.username} at "
                  f"x={final.x} y={final.y} z={final.z} "
                  f"facing={final.facing} verified={reached is not None}",
                  flush=True)
            await self._dm_ack("اومدم پیشت و جام رو ذخیره کردم 🧠")
        except Exception as e:
            print(f"[place] 'ربات بیا' error: {e!r}", flush=True)
