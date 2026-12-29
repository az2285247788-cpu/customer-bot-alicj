"""PastiLBot - SukaRise room bot for Alireza (@CJ.AZ.1).

Token and room come ONLY from env: SUKARISEBOT_TOKEN, SUKARISEBOT_ROOM_ID.
Never put a token in this file. Bot account owner is Alireza's premium
friend; command owner is @CJ.AZ.1 (OWNER_USERNAME env can override).
"""
from __future__ import annotations
import asyncio, json, os, random, re, time
from sukarisebot import Bot, Location, Position, User

OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "CJ.AZ.1")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "PastiLBot")
STATE_FILE = os.environ.get("STATE_FILE", "state.json")
ROOM_ID = os.environ.get("SUKARISEBOT_ROOM_ID", "")

WELCOME_TEMPLATE = "سلام @{username} به روم {room_name} خوش آمدی❤️ امیدوارم اوقات خوبی را سپری کنی برای اطلاعات بیشتر !help را تایپ کنید ✨️"
HELP_TEXT = ("📖 راهنمای ربات\n!help - دیدن همین راهنما\nجوک - گفتن جوک 😂\nتاس - انداختن تاس 🎲\n"
"عدد ۱ تا ۲۳۰ - دنس خود ربات 💃 (۱۰۰ نشسته، ۱۰۱ فلوس، ۱۰۲ گوست؛ توقف: stop یا استاپ یا !stop یا ۰)\n"
"!دنس بعدی - عوض کردن دنس خود ربات (فقط مالک و ادمین‌ها) 🕺\n"
"com @username - آوردن پلیر پیش خودت 🚀\ngo @username - رفتن ربات پیش پلیر 🚀\n"
"@PastiLBot com - ربات میاد پیشت و جاش رو برای همین روم همیشگی ذخیره می‌کنه 🧠\n"
"lok @username - قفل کردن پلیر 🔒 | onlok @username - باز کردن قفل 🔓\n"
"shot @username - ساکت کردن پلیر 🔇 | onshot @username - باز کردنش 🔊\n"
"set @username - اسکین ربات کپی اسکین اون پلیر می‌شه 👕 | set - کپی اسکین خودت\n"
"!setspam متن - عوض کردن متن اسپم 📢 | !spam 10 - اسپم هر ۱۰ ثانیه | !spam - شروع اسپم | !stopspam - توقف اسپم 🛑\n"
"ad @username - ادمین کردن برای ربات 👑 (فقط مالک) | notad @username - گرفتن ادمینی | listad - لیست ادمین‌ها\n"
"set p1 تا set p9 - ذخیره نقطه برای همه 📍 | p1 تا p9 - رفتن ربات به نقطه | dsetp1 تا dsetp9 - حذف نقطه\n"
"set g1 تا set g9 - ذخیره نقطه ادمین 📍 (فقط مالک و ادمین‌ها) | g1 تا g9 - رفتن به نقطه | dsetg1 تا dsetg9 - حذف نقطه\n"
"p1 @username تا p9 @username و g1 @username تا g9 @username - فرستادن پلیر به نقطه (فقط مالک و ادمین‌ها) 🚀")
DM_MENU_TEXT = ("چیو می‌خوای بدونی؟\n۱ قیمت رنت\n۲ قابلیت‌ها\n۳ صاحب ربات\n"
                "برای خرید ربات دائمی یا رنت ربات پیام بده به @CJ.AZ.1")
DM_PRICE_TEXT = "⏰ ساعتی: ۳۰ گلد\n📅 روزانه: ۱۲۰ گلد\n🗓 ماهانه: ۲۰۰۰ گلد"
DM_FEATURES_TEXT = ("👋 خوش‌آمد گویی\n💃 ۲۳۰ دنس ربات\n😂 جوک\n🎲 تاس\n🔒 قفل کاربر\n"
                    "🔇 خفه کردن کاربر\n📢 اسپم\n📍 نقطه p و g")
DM_OWNER_TEXT = "برای رنت به پیوی @CJ.AZ.1 پیام بدید ❤️"

SELF_DANCES = [("گوست 👻", "emote-ghost-idle", 19.6),
               ("نشسته 🧸", "sit-idle-cute", 20),
               ("فلوس 🕺", "dance-floss", 15)]
JOKES = ['چرا کامپیوتر سرما خورد؟ چون پنجره\u200cهاش باز بود!', 'چرا ماهی\u200cها توی آب زندگی می\u200cکنن؟ چون شنا بلد نیستن پرواز کنن!', 'به یارو میگن چرا دیر اومدی؟ میگه خواب موندم، خواب دیدم زود اومدم!', 'چرا مرغ از خیابون رد شد؟ خواست به اون طرف برسه، همین!', 'معلم: چرا تکلیفت رو نیاوردی؟ شاگرد: آقا سگمون خوردش، سگمون هم الان تکلیف بلده!', 'چرا اسکلت\u200cها دروغ نمیگن؟ چون دل و روده ندارن!', 'یه روز یه مورچه میره توی یخچال، در رو می\u200cبنده که گرم بشه!', 'چرا کتاب ریاضی ناراحت بود؟ چون پر از مسئله بود!', 'به ماهی میگن چرا حرف نمی\u200cزنی؟ میگه مگه تو زیر آب حرف می\u200cزنی؟', 'چرا ساعت\u200cها هیچ\u200cوقت گرسنه نمی\u200cشن؟ چون همیشه دارن تیک\u200cتاک می\u200cکنن!', 'دکتر: باید ورزش کنی. بیمار: روزی چند بار از روی مبل بلند می\u200cشم!', 'چرا خیارشورها هیچ\u200cوقت پولدار نمی\u200cشن؟ چون همیشه توی شیشه\u200cان!', 'یه نفر میره دکتر میگه هر جا دست می\u200cزنم درد می\u200cکنه، دکتر میگه انگشتت شکسته!', 'چرا زنبورها موهاشون چسبناکه؟ چون از شانه\u200cی عسلی استفاده می\u200cکنن!', 'به یارو میگن اسمت چیه؟ میگه نمی\u200cدونم، مامانم صدام می\u200cکنه بیا اینجا!', 'چرا دوچرخه نمی\u200cتونه وایسه؟ چون دو تا چرخ داره و خسته\u200cست!', 'یه روز یه حلزون میره مسابقه، آخرش میگن آفرین، رکورد کندترین رو زدی!', 'چرا قهوه هیچ\u200cوقت خوابش نمی\u200cبره؟ چون خودش بیدارکننده\u200cست!', 'معلم: پایتخت فرانسه کجاست؟ شاگرد: همون\u200cجا که برج ایفل وایساده!', 'چرا پرنده\u200cها به جنوب میرن؟ چون پیاده خیلی دوره!', 'یه نفر زنگ می\u200cزنه پیتزافروشی میگه یه پیتزا می\u200cخوام، میگن با چی؟ میگه با موتور بیارین!', 'چرا جارو هیچ\u200cوقت تنها نیست؟ چون همیشه یه خاک\u200cانداز کنارشه!', 'به گربه میگن چرا موش نمی\u200cگیری؟ میگه امروز روز استراحتمه!', 'چرا نانوا همیشه خوشحاله؟ چون کارش با خمیره و ور میاد!', 'یه روز یه سیب میفته رو سر نیوتن، نیوتن میگه آخ، جاذبه!', 'چرا ماشین\u200cها هیچ\u200cوقت مریض نمی\u200cشن؟ چون همیشه روغن می\u200cخورن!', 'به یارو میگن چرا عینک می\u200cزنی؟ میگه چشمام ضعیفه، عینک میگه من قوی\u200cام!', 'چرا ابرها هیچ\u200cوقت دعوا نمی\u200cکنن؟ چون همیشه سبک میان و میرن!', 'یه نفر میره باشگاه، فرداش میگه عضله\u200cهام قهر کردن!', 'چرا پنگوئن\u200cها همیشه کت\u200cوشلوار پوشیدن؟ چون مهمونی یخیه!', 'معلم: دو به علاوه دو؟ شاگرد: آقا بستگی داره توی چه حسابی!', 'چرا ماه هیچ\u200cوقت رژیم نمی\u200cگیره؟ چون هر ماه کامل می\u200cشه!', 'یه روز یه لاک\u200cپشت میره آرایشگاه، میگن بشین، سال دیگه نوبتته!', 'چرا تلفن هیچ\u200cوقت خسته نمی\u200cشه؟ چون همیشه شارژه!', 'به یارو میگن چرا می\u200cدوی؟ میگه دارم از تنبلی فرار می\u200cکنم!', 'چرا درخت\u200cها هیچ\u200cوقت گم نمی\u200cشن؟ چون ریشه دارن!', 'یه نفر میگه من خیلی خوش\u200cشانسم، همون موقع کیف پولش میفته!', 'چرا چتر همیشه آماده\u200cست؟ چون بارون رو پیش\u200cبینی می\u200cکنه!', 'به ماهی قرمز میگن آرزوت چیه؟ میگه یه تنگ بزرگ\u200cتر!', 'چرا مداد هیچ\u200cوقت اشتباه نمی\u200cکنه؟ چون پاک\u200cکن کنارشه!', 'یه روز یه کرم ابریشم میره مهمونی، همه میگن چه پروانه\u200cای شدی!', 'چرا یخچال هیچ\u200cوقت دروغ نمیگه؟ چون همیشه سرده و راسته!', 'معلم: چرا دیر کردی؟ شاگرد: راه مدرسه رو گم کردم، ولی خودم رو پیدا کردم!', 'چرا ستاره\u200cها چشمک می\u200cزنن؟ چون دارن با ماه شوخی می\u200cکنن!', 'یه نفر میره نونوایی میگه نون داری؟ نونوا میگه آره، میگه خوش به حالت!', 'چرا کفش\u200cها هیچ\u200cوقت تنها نمی\u200cرن؟ چون همیشه جفتن!', 'به یارو میگن ساعت چنده؟ میگه وقت رفتنه!', 'چرا بادکنک هیچ\u200cوقت ناراحت نیست؟ چون همیشه پر از هواست و سبکه!', 'یه روز یه خرگوش میره کتابخونه میگه کتاب هویج داری؟', 'چرا قاشق و چنگال دوستن؟ چون سر یه سفره بزرگ شدن!', 'معلم: بزرگ\u200cترین حیوان چیه؟ شاگرد: فیل، البته اگه رژیم نگرفته باشه!', 'چرا آینه هیچ\u200cوقت دروغ نمیگه؟ چون هر چی ببینه همونو نشون میده!', 'یه نفر میگه حافظه\u200cم عالیه، فقط یادم نمیاد چی رو یادم رفته!', 'چرا خورشید هیچ\u200cوقت دیر نمی\u200cکنه؟ چون هر روز سر وقت طلوع می\u200cکنه!', 'به گاو میگن چرا ماما می\u200cکنی؟ میگه دارم مامانم رو صدا می\u200cزنم!', 'چرا صندلی هیچ\u200cوقت خسته نمی\u200cشه؟ چون کارش نشستنه!', 'یه روز یه عنکبوت میره اینترنت، میگه وبم رو پیدا کردم!', 'چرا برف سفیده؟ چون رنگ دیگه\u200cای بهش نمیاد!', 'معلم: آب از چی درست شده؟ شاگرد: از خیس بودن!', 'چرا رادیو هیچ\u200cوقت ساکت نمی\u200cشه؟ چون همیشه حرف داره!', 'یه نفر زنگ می\u200cزنه میگه الو، اون\u200cور میگه نه، این\u200cور!', 'چرا کلید هیچ\u200cوقت گم نمی\u200cشه؟ چون همیشه در رو باز می\u200cکنه و برمی\u200cگرده!', 'به یارو میگن چرا چای رو فوت می\u200cکنی؟ میگه می\u200cخوام خنک بشه، چای میگه من داغم!', 'چرا کوه هیچ\u200cوقت جابه\u200cجا نمی\u200cشه؟ چون سنگینه و تنبله!', 'یه روز یه موش میره باشگاه، گربه میگه آفرین، قوی شدی!', 'چرا دفتر هیچ\u200cوقت تموم نمی\u200cشه؟ چون صفحه\u200cهاش زیاده!', 'معلم: چرا زمین گرده؟ شاگرد: چون مربع بود گوشه\u200cهاش اذیت می\u200cکرد!', 'چرا لامپ همیشه روشنه؟ چون ایده داره!', 'یه نفر میگه من شنا بلدم، فقط آب رو دوست ندارم!', 'چرا پروانه\u200cها رنگی\u200cان؟ چون نقاش طبیعت دوستشون داشته!', 'به یارو میگن چرا می\u200cخندی؟ میگه جوک رو تازه فهمیدم، مال دیروز بود!', 'چرا ساعت دیواری هیچ\u200cوقت نمی\u200cخوابه؟ چون عقربه\u200cهاش بیدارن!', 'یه روز یه اردک میره داروخانه میگه بالم داری؟', 'چرا چمدون همیشه آماده\u200cی سفره؟ چون دلش برای جاده تنگ شده!', 'معلم: جمع سه و چهار؟ شاگرد: هفت، البته اگه یکی قایم نشده باشه!', 'چرا دریا شوره؟ چون ماهی\u200cها گریه کردن!', 'یه نفر میره دکتر میگه خوابم نمی\u200cبره، دکتر میگه کمتر بخواب!', 'چرا توپ همیشه می\u200cپره؟ چون انرژی داره و خوشحاله!', 'به یارو میگن چرا کفشات لنگه\u200cبه\u200cلنگه\u200cست؟ میگه مد جدیده!', 'چرا قند شیرینه؟ چون با چای دوست شده!', 'یه روز یه حلزون سوار لاک\u200cپشت می\u200cشه میگه چه سرعتی!', 'چرا پنجره همیشه بازه؟ چون دلش هوای تازه می\u200cخواد!', 'معلم: چرا تکلیف رو با مداد نوشتی؟ شاگرد: که اشتباهام پاک بشن!', 'چرا آتش هیچ\u200cوقت سردش نمی\u200cشه؟ چون خودش گرمه!', 'یه نفر میگه من خیلی سریع\u200cام، حتی سایه\u200cم جا می\u200cمونه!', 'چرا گل\u200cها خوش\u200cبو\u200cان؟ چون عطر طبیعت رو زدن!', 'به یارو میگن چرا داری می\u200cرقصی؟ میگه آهنگ توی سرم پخش می\u200cشه!', 'چرا نردبون همیشه بالاست؟ چون هدفش آسمونه!', 'یه روز یه قورباغه میره مدرسه، معلم میگه قورقور نکن!', 'چرا چای هیچ\u200cوقت تنها خورده نمی\u200cشه؟ چون قند همراهشه!', 'معلم: پایتخت ایران؟ شاگرد: تهران، با ترافیکش!', 'چرا ماهی\u200cها مدرسه میرن؟ چون می\u200cخوان باهوش بشن، ولی حافظه\u200cشون کوتاهه!', 'یه نفر میره آرایشگاه میگه موهام رو کوتاه کن، آرایشگر میگه کدومش رو؟', 'چرا اسب هیچ\u200cوقت دروغ نمیگه؟ چون همیشه شیهه می\u200cکشه و راسته!', 'به یارو میگن چرا عجله داری؟ میگه دیرم شده، ولی نمی\u200cدونم کجا!', 'چرا جوراب\u200cها همیشه یکی\u200cشون گم می\u200cشه؟ چون اون یکی رفته سفر!', 'یه روز یه زنبور میره دکتر، دکتر میگه نیشت رو دربیار اول!', 'چرا کتاب هیچ\u200cوقت خسته نمی\u200cشه؟ چون داستانش ادامه داره!', 'معلم: چرا خمیازه می\u200cکشی؟ شاگرد: مغزم داره خودش رو خنک می\u200cکنه!', 'چرا باران می\u200cباره؟ چون ابرها دلشون گرفته!', 'یه نفر میگه من رژیمم، فقط نگاه کردن به غذا چاقم می\u200cکنه!', 'چرا در همیشه باز و بسته می\u200cشه؟ چون تصمیمش عوض می\u200cشه!', 'به یارو میگن چرا ساکتی؟ میگه دارم به جوک بعدی فکر می\u200cکنم!', 'چرا پروانه روی گل می\u200cشینه؟ چون گل صندلیشه!', 'یه روز یه مورچه فیل رو می\u200cبینه میگه چقدر بزرگ شدی!', 'چرا نان همیشه گرمه؟ چون تازه از تنور اومده و خوشحاله!', 'معلم: دو دوتا؟ شاگرد: چهارتا، اگه یکی فرار نکنه!', 'چرا ستاره\u200cها شب میان؟ چون روز خوابن!', 'یه نفر زنگ می\u200cزنه رستوران میگه غذا آماده\u200cست؟ میگن نه، تو آماده\u200cای؟', 'چرا کاغذ هیچ\u200cوقت پرواز نمی\u200cکنه؟ چون هواپیما نشده هنوز!', 'به یارو میگن چرا می\u200cخندی به دیوار؟ میگه دیوار جوک گفت!', 'چرا یخ آب می\u200cشه؟ چون خورشید بغلش می\u200cکنه!', 'یه روز یه گربه میره ماهی\u200cگیری، ماهی میگه امروز نوبت منه!', 'چرا مدادرنگی\u200cها دوستن؟ چون با هم نقاشی می\u200cکشن!', 'معلم: چرا دیر اومدی؟ شاگرد: ساعت زنگ زد، منم جواب دادم خوابم!', 'چرا درخت سیب میده؟ چون قول داده!', 'یه نفر میگه حافظه\u200cی گوشی\u200cم پره، عکسای جوک\u200cهام زیاده!', 'چرا باد میاد؟ چون درخت\u200cها دارن دست تکون میدن!', 'به یارو میگن اسمت چیه؟ میگه همونی که مامانم صدام می\u200cکنه!']
EMOTES = [('relaxed', 'idle_layingdown2', 21.5), ('attentive', 'idle_layingdown', 24.6), ('taploop', 'idle-loop-tapdance', 6.3), ('sit', 'idle-loop-sitfloor', 21.7), ('shyloop', 'idle-loop-shy', 16.5), ('aerobics', 'idle-loop-aerobics', 8.5), ('relaxing', 'idle-floorsleeping2', 17.3), ('cozynap', 'idle-floorsleeping', 13.9), ('irritated', 'idle-angry', 25.4), ('afk', 'emote-afk-idle', 10), ('fastsing', 'emote-sicklycute-sing-fast', 11), ('slowsing', 'emote-sicklycute-sing-slow', 10), ('yesemote', 'emote-yes', 1.9), ('thewave', 'emote-wave', 2.5), ('tapdance', 'emote-tapdance', 11.1), ('superrun', 'emote-superrun', 6.3), ('snowballfight', 'emote-snowball', 4.6), ('snowangel', 'emote-snowangel', 5.5), ('handshake', 'emote-secrethandshake', 3.9), ('sad', 'emote-sad', 5.4), ('roll', 'emote-roll', 3.6), ('rofl', 'emote-rofl', 6.3), ('robot', 'emote-robot', 7.6), ('rainbow', 'emote-rainbow', 2.8), ('peekaboo', 'emote-peekaboo', 3.6), ('panic', 'emote-panic', 2.9), ('no', 'emote-no', 2.3), ('ninjarun', 'emote-ninjarun', 4.8), ('nightfever', 'emote-nightfever', 5.5), ('model strut', 'emote-modelwalk', 10.0), ('amused', 'emote-laughing2', 5.1), ('laugh', 'emote-laughing', 2.5), ('kiss', 'emote-kiss', 2.4), ('superkick', 'emote-kicking', 4.9), ('jetpack', 'emote-jetpack', 16.8), ('hello', 'emote-hello', 2.5), ('harlemshake', 'emote-harlemshake', 13.6), ('happy', 'emote-happy', 3.5), ('handstand', 'emote-handstand', 4), ('moonwalk', 'emote-gordonshuffle', 8.1), ('gangnamstyle', 'emote-gangnam', 7.3), ('elbowbump', 'emote-elbowbump', 3.8), ('blastoff', 'emote-disappear', 6.2), ('revival', 'emote-death', 6.6), ('dab', 'emote-dab', 2.7), ('curtsy', 'emote-curtsy', 2.2), ('confusion', 'emote-confused', 8.1), ('charging', 'emote-charging', 7.6), ('boo', 'emote-boo', 4.5), ('fallingapart', 'emote-apart', 4.8), ('thumbsup', 'emoji-thumbsup', 2.3), ('gasp', 'emoji-scared', 3), ('punch', 'emoji-punch', 1.8), ('stinky', 'emoji-poop', 4.8), ('mindblown', 'emoji-mind-blown', 2.4), ('lying', 'emoji-lying', 6.3), ('levitate', 'emoji-halo', 5.8), ('tummyache', 'emoji-gagging', 5.7), ('clap', 'emoji-clapping', 2.2), ('raisetheroof', 'emoji-celebrate', 3), ('arrogance', 'emoji-arrogance', 6.9), ('angry', 'emoji-angry', 6.4), ('savagedance', 'dance-tiktok8', 10.2), ('dontstartnow', 'dance-tiktok2', 10), ('smoothwalk', 'dance-smoothwalk', 6.7), ('ringonit', 'dance-singleladies', 21.2), ('letsgoshopping', 'dance-shoppingcart', 3.7), ('russian', 'dance-russian', 9.6), ('orangejuicedance', 'dance-orangejustice', 6.5), ('rockout', 'dance-metal', 15.1), ('macarena', 'dance-macarena', 11.7), ('duckwalk', 'dance-duckwalk', 11.7), ('kpopdance', 'dance-blackpink', 6.4), ('pushups', 'dance-aerobics', 8.8), ('hyped', 'emote-hyped', 7), ('jinglebell', 'dance-jinglebell', 10.6), ('nervous', 'idle-nervous', 22.6), ('toilet', 'idle-toilet', 31.9), ('attention', 'emote-attention', 4.4), ('astronaut', 'emote-astronaut', 14.4), ('dancezombie', 'dance-zombie', 12.9), ('ghost', 'emoji-ghost', 3.5), ('hearteyes', 'emote-hearteyes', 4), ('swordfight', 'emote-swordfight', 5.3), ('timejump', 'emote-timejump', 3.5), ('snake', 'emote-snake', 4.7), ('heartfingers', 'emote-heartfingers', 4), ('heartshape', 'emote-heartshape', 6.2), ('hug', 'emote-hug', 3.5), ('eyeroll', 'emoji-eyeroll', 3), ('embarrassed', 'emote-embarrassed', 7.4), ('float', 'emote-float', 8.1), ('telekinesis', 'emote-telekinesis', 9.6), ('sexydance', 'dance-sexy', 12.3), ('puppet', 'emote-puppet', 16.3), ('fighteridle', 'idle-fighter', 17.2), ('penguindance', 'dance-pinguin', 10.8), ('creepypuppet', 'dance-creepypuppet', 5.9), ('sleigh', 'emote-sleigh', 11.1), ('rest', 'sit-idle-cute', 20), ('floss', 'dance-floss', 15), ('ghostfloat', 'emote-ghost-idle', 19.6), ('maniac', 'emote-maniac', 4.5), ('energyball', 'emote-energyball', 7.2), ('singing', 'idle_singing', 9.8), ('frog', 'emote-frog', 14.1), ('cute', 'emote-cute', 3.3), ('tiktokdance9', 'dance-tiktok9', 11.5), ('weirddance', 'dance-weird', 21.1), ('tiktokdance10', 'dance-tiktok10', 7.5), ('pose7', 'emote-pose7', 4), ('pose8', 'emote-pose8', 4.8), ('casualdance', 'idle-dance-casual', 8.8), ('pose1', 'emote-pose1', 2.3), ('pose3', 'emote-pose3', 4.5), ('pose5', 'emote-pose5', 4.2), ('cutey', 'emote-cutey', 2.7), ('punkguitar', 'emote-punkguitar', 8.7), ('zombierun', 'emote-zombierun', 8.7), ('fashionista', 'emote-fashionista', 5.1), ('gravity', 'emote-gravity', 8.5), ('icecreamdance', 'dance-icecream', 6.3), ('wrongdance', 'dance-wrong', 11.9), ('uwu', 'idle-uwu', 24.8), ('tiktokdance4', 'idle-dance-tiktok4', 15.1), ('advancedshy', 'emote-shy2', 4.8), ('anime_dance', 'dance-anime', 7.8), ('kawaii', 'dance-kawai', 9.7), ('scritchy', 'idle-wild', 26.6), ('iceskating', 'emote-iceskating', 7), ('surprisebig', 'emote-pose6', 5), ('celebrationstep', 'emote-celebrationstep', 3), ('creepycute', 'emote-creepycute', 7.3), ('frustrated', 'emote-frustrated', 5.6), ('pose10', 'emote-pose10', 3.5), ('sitrelaxed', 'sit-relaxed', 29.6), ('laidback', 'sit-open', 26), ('stargaze', 'emote-stargaze', 1.1), ('slap', 'emote-slap', 2.7), ('boxer', 'emote-boxer', 6.6), ('headblowup', 'emote-headblowup', 11.3), ('tiktok7', 'idle-dance-tiktok7', 13), ('shrink', 'emote-shrink', 8.7), ('ditzypose', 'emote-pose9', 4), ('teleporting', 'emote-teleporting', 11.5), ('touch', 'dance-touch', 11.3), ('airguitar', 'idle-guitar', 13.5), ('thisisforyou', 'emote-gift', 4.5), ('pushit', 'dance-employee', 6.5), ('sweetsmooch', 'emote-kissing', 5), ('tiktok11', 'dance-tiktok11', 9.2), ('cutesalute', 'emote-cutesalute', 2.4), ('salut', 'emote-salute', 3), ('tough', 'idle_tough', 26.7), ('fail3', 'emote-fail3', 6.7), ('theatricaltest', 'emote-theatrical-test', 10.855672), ('runvertical', 'run-vertical', 1), ('disappointed', 'emote-receive-disappointed', 5.3), ('walkvertical', 'walk-vertical', 1), ('confused2', 'emote-confused2', 7.1), ('mine', 'mining-mine', 3), ('miningsuccess', 'mining-success', 2.5), ('miningfail', 'mining-fail', 2.8), ('fishingpull', 'fishing-pull', 1), ('fishing', 'fishing-idle', 16), ('fishingcast', 'fishing-cast', 1.5), ('catch', 'fishing-pull-small', 1), ('hipshake', 'dance-hipshake', 12), ('fruity', 'dance-fruity', 17.6), ('cheer', 'dance-cheerleader', 11.5), ('magnetic', 'dance-tiktok14', 10.5), ('fairytwirl', 'emote-looping', 8.6), ('fairyfloat', 'idle-floating', 26.1), ('karma', 'dance-wild', 20), ('moonlithowl', 'emote-howl', 10), ('howl', 'idle-howl', 10), ('trampoline', 'emote-trampoline', 15), ('launch', 'emote-launch', 8.4), ('stargazing', 'emote-stargazer', 6.5), ('hotcocoa', 'emote-holding-hot-cocoa', 3.87), ('mittens', 'emote-mittens', 3.17), ('groundsit', 'emote-pose-sit', 6), ('coolstand', 'emote-pose-stand1', 4), ('gothpose1', 'emote-pose-goth1', 10), ('gothpose2', 'emote-pose-goth2', 10), ('gothpose3', 'emote-pose-goth3', 10), ('bloompose1', 'emote-bloomify-pose1', 6.5), ('bloompose2', 'emote-bloomify-pose2', 7.5), ('bloompose3', 'emote-bloomify-pose3', 4), ('sugarpose1', 'emote-sugarbite-pose1', 10.5), ('sugarpose2', 'emote-sugarbite-pose2', 10.6), ('sugarpose3', 'emote-sugarbite-pose3', 10.5), ('punkpose1', 'emote-punkandlaces-pose1', 3.5), ('punkpose2', 'emote-punkandlaces-pose2', 3.5), ('punkpose3', 'emote-punkandlaces-pose3', 3.5), ('back off', 'emote-offdutyangels-backoff', 5.8), ('come here', 'emote-offdutyangels-comehere', 5.8), ('kawaiipose', 'emote-kawaiipose', 7.0), ('celebrateright', 'emote-collab-celebrate-right', 15), ('shy', 'emote-shy', 4.5), ('tired', 'emote-tired', 4.4), ('smooch', 'emote-kissing-bound', 5.8), ('party', 'emote-celebrate', 3.9), ('coolguy', 'emote-coolguy', 4), ('riflethrow', 'emote-rifle-throw', 6.6), ('swingsneakidle', 'emote-swing-sneak-Idle', 2.5), ('swingnet3', 'emote-swing-net-3', 2), ('swingcelebrate', 'emote-swing-celebrate', 1.6), ('swingnet2', 'emote-swing-net-2', 2.5), ('swingnet', 'emote-swing-net', 2.6), ('idlesleep', 'sit-idle-sleep', 17.3), ('yoga', 'emote-yoga-treePose', 5), ('yogawarrior', 'emote-yoga-warrior2', 5), ('yogawarrior3', 'emote-yoga-warrior3', 5.5), ('stand2', 'emote-pose-stand2', 5), ('stormmood', 'emote-rainstruck-fail', 6.5), ('stormgroove', 'emote-rainstruck-success', 5.5), ('zen', 'emote-meditate-idle', 15.0), ('sixseven', 'emote-sixseven', 4.7), ('scubadance', 'emote-scuba-dance', 8.5), ('spiling tea right', 'emote-collab-celebrate-right', 15), ('shyidle', 'idle-loop-shy', 16.5), ('emote-wink-star', 'emote-wink-star', 7), ('head in clouds', 'emote-cloud-idle', 15), ('pumpkindance', 'emote-solo-pumpkindance-left', 8), ('pumpkindancetogether', 'emote-collab-pumpkindance-left', 8), ('scaredtodeath', 'emote-jumpscared1', 8), ('boogotyou', 'emote-jumpscared2', 7), ('theexorcism', 'emote-jumpscared3', 3), ('summoning', 'emote-summoning', 7)]
EMOTE_ALIASES = {100: ('rest', 'sit-idle-cute', 20), 101: ('floss', 'dance-floss', 15),
                 102: ('ghostfloat', 'emote-ghost-idle', 19.6)}

_FA_DIGITS = str.maketrans("۱۲۳۴۵۶۷۸۹۰١٢٣٤٥٦٧٨٩٠", "12345678901234567890")

def _norm(text: str) -> str:
    return (text or "").strip().replace("ي", "ی").replace("ك", "ک").translate(_FA_DIGITS)

def _dm_menu_reply(text: str) -> str:
    t = _norm(text)
    if t == "1" or any(k in t for k in ("قیمت", "رنت", "چند")):
        return DM_PRICE_TEXT
    if t == "2" or any(k in t for k in ("قابلیت", "امکانات")):
        return DM_FEATURES_TEXT
    if t == "3" or any(k in t for k in ("صاحب", "مالک")):
        return DM_OWNER_TEXT
    return DM_MENU_TEXT

class PastiLBot(Bot):
    def __init__(self) -> None:
        super().__init__()
        self._state = self._load_state()
        self._dance_task: asyncio.Task | None = None
        self._dance_emote: tuple[str, float] | None = None
        self._spam_task: asyncio.Task | None = None
        self._locks: dict[str, asyncio.Task] = {}
        self._priv_cache: dict[str, tuple[float, bool]] = {}
        self._welcomed_at: dict[str, float] = {}

    # ---- state (memory first: per-room com spot, points, admins) ----
    def _load_state(self) -> dict:
        try:
            with open(STATE_FILE, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                data.setdefault("rooms", {}); data.setdefault("admins", [])
                return data
        except Exception:
            pass
        return {"rooms": {}, "admins": []}

    def _save(self) -> None:
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self._state, fh, ensure_ascii=False)
        os.replace(tmp, STATE_FILE)

    def _room_key(self) -> str:
        if ROOM_ID:
            return ROOM_ID
        if self.session is not None:
            return self.session.room_info.room_name or "default"
        return "default"

    def _room(self) -> dict:
        return self._state["rooms"].setdefault(
            self._room_key(), {"welcomes": 0, "visitors": {}, "points": {}})

    # ---- helpers ----
    @property
    def _bot_id(self) -> str:
        return self.session.user_id if self.session else ""

    def _pos_of(self, username: str) -> Position | None:
        entry = self.room.find(username)
        if entry is not None and isinstance(entry.location, Position):
            return entry.location
        return None

    def _user_of(self, username: str) -> User | None:
        entry = self.room.find(username)
        return entry.user if entry is not None else None

    async def _is_privileged(self, user: User) -> bool:
        if user.username.lower() == OWNER_USERNAME.lower():
            return True
        if user.username.lower() in [a.lower() for a in self._state["admins"]]:
            return True
        if self.session is not None and user.id == self.session.room_info.owner_id:
            return True
        cached = self._priv_cache.get(user.id)
        if cached and time.time() - cached[0] < 300:
            return cached[1]
        try:
            priv = await self.api.privileges(user.id)
            ok = bool(priv.moderator or priv.designer)
        except Exception:
            ok = False
        self._priv_cache[user.id] = (time.time(), ok)
        return ok

    async def _reply(self, text: str, sink) -> None:
        # sink: None=room chat, ("whisper", user_id), ("dm", conversation_id)
        try:
            if sink is None:
                await asyncio.wait_for(self.api.chat(text), timeout=15)
            elif sink[0] == "whisper":
                await asyncio.wait_for(self.api.whisper(sink[1], text), timeout=15)
            else:
                await asyncio.wait_for(self.api.send_message(sink[1], text), timeout=15)
            print(f"[reply] sent: {text[:60]!r}", flush=True)
        except Exception as e:
            print(f"[reply] failed: {e!r}", flush=True)

    # ---- lifecycle ----
    async def on_start(self, session) -> None:
        print(f"[bot] online in {session.room_info.room_name} subs={sorted(self._subscriptions())}", flush=True)
        asyncio.create_task(self._reply("🤖 ربات آنلاینه داداش، دستور بده", None))
        room = self._room()
        spot = room.get("com_spot")
        if spot:
            dest = Position(spot["x"], spot["y"], spot["z"], spot.get("facing", "FrontRight"))
            asyncio.create_task(self._restore_spot(dest))
        idx = int(room.get("self_dance", 0)) % len(SELF_DANCES)
        name, emote_id, dur = SELF_DANCES[idx]
        self._start_dance(emote_id, dur)
        if room.get("spam_on"):
            self._start_spam()

    async def _restore_spot(self, dest: Position) -> None:
        # End standing exactly on the saved spot: walk, then teleport
        # self exact as the last action (accepted teleport = success
        # when own position is not observable, like the Highrise fix).
        for kind in ("move", "teleport"):
            try:
                if kind == "move":
                    await self.api.move_to(dest)
                else:
                    await self.api.teleport_user(self._bot_id, dest)
                print(f"[restore] {kind} to saved spot accepted", flush=True)
                if kind == "teleport":
                    return
            except Exception as e:
                print(f"[restore] {kind} failed: {e!r}", flush=True)
            await asyncio.sleep(2)

    async def on_user_join(self, user: User, position: Location) -> None:
        if self.session is not None and user.id == self.session.user_id:
            return
        now = time.time()
        if now - self._welcomed_at.get(user.id, 0) < 15:
            return
        self._welcomed_at[user.id] = now
        room = self._room()
        room["welcomes"] = int(room.get("welcomes", 0)) + 1
        room.setdefault("visitors", {})[user.username] = now
        self._save()
        room_name = self.session.room_info.room_name if self.session else "ما"
        await self._reply(WELCOME_TEMPLATE.format(username=user.username, room_name=room_name), None)

    async def on_user_leave(self, user: User) -> None:
        pass

    async def on_user_move(self, user: User, position: Location) -> None:
        pass

    async def on_chat(self, user: User, message: str) -> None:
        print(f"[chat] {user.username}: {message!r}", flush=True)
        if self.session is not None and user.id == self.session.user_id:
            return
        handled = await self._handle(user, message, None)
        print(f"[chat] handled={handled} for {message!r}", flush=True)

    async def on_whisper(self, user: User, message: str) -> None:
        print(f"[whisper] {user.username}: {message!r}", flush=True)
        await self._handle(user, message, ("whisper", user.id))

    async def on_message(self, user_id: str, conversation_id: str, is_new_conversation: bool) -> None:
        try:
            msgs = await self.api.messages(conversation_id)
        except Exception as e:
            print(f"[dm] read failed: {e!r}", flush=True); return
        if not msgs:
            return
        latest = msgs[0]
        text = getattr(latest, "content", "") or ""
        sender = getattr(latest, "sender_id", user_id)
        if self.session is not None and sender == self.session.user_id:
            return
        # Commands in DM work like the room; anything else gets the menu.
        user = User(id=user_id, username="")
        handled = await self._handle(user, text, ("dm", conversation_id), dm=True)
        if not handled:
            await self._reply(_dm_menu_reply(text), ("dm", conversation_id))

    async def on_error(self, error: Exception, event) -> None:
        print(f"[error] {error!r}", flush=True)

    # ---- dance / spam loops ----
    def _start_dance(self, emote_id: str, duration: float) -> None:
        self._stop_dance()
        self._dance_emote = (emote_id, duration)
        self._dance_task = asyncio.create_task(self._dance_loop(emote_id, duration))

    def _stop_dance(self) -> None:
        if self._dance_task and not self._dance_task.done():
            self._dance_task.cancel()
        self._dance_task = None; self._dance_emote = None

    async def _dance_loop(self, emote_id: str, duration: float) -> None:
        while True:
            try:
                await asyncio.wait_for(self.api.emote(emote_id), timeout=15)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print(f"[dance] emote failed: {e!r}", flush=True)
                await asyncio.sleep(5); continue
            await asyncio.sleep(max(duration, 2.0))

    def _start_spam(self) -> None:
        self._stop_spam()
        self._spam_task = asyncio.create_task(self._spam_loop())

    def _stop_spam(self) -> None:
        if self._spam_task and not self._spam_task.done():
            self._spam_task.cancel()
        self._spam_task = None

    async def _spam_loop(self) -> None:
        while True:
            room = self._room()
            text = room.get("spam_text") or ""
            interval = max(int(room.get("spam_interval", 30)), 5)
            if text:
                await self._reply(text, None)
            await asyncio.sleep(interval)

    async def _lock_loop(self, user_id: str, spot: Position) -> None:
        # No freeze action in the SDK: keep teleporting the player
        # back to the locked spot (needs bot moderator rights).
        while True:
            await asyncio.sleep(1.0)
            entry = self.room.get(user_id)
            if entry is None:
                continue
            loc = entry.location
            if isinstance(loc, Position):
                dist = ((loc.x - spot.x) ** 2 + (loc.z - spot.z) ** 2) ** 0.5
                if dist > 0.85 or abs(loc.y - spot.y) > 0.51:
                    try:
                        await self.api.teleport_user(user_id, spot)
                    except Exception as e:
                        print(f"[lok] teleport failed: {e!r}", flush=True)
                        await asyncio.sleep(4)

    # ---- command handling ----
    async def _handle(self, user: User, message: str, sink, dm: bool = False) -> bool:
        text = _norm(message)
        low = text.lower()
        room = self._room()

        if low in ("!help", "-help", "راهنما"):
            await self._reply(HELP_TEXT, sink); return True
        if low in ("جوک", "!جوک"):
            await self._reply(random.choice(JOKES), sink); return True
        if low in ("تاس", "!تاس"):
            await self._reply(f"🎲 {random.randint(1, 6)}", sink); return True
        if low in ("stop", "استاپ", "!stop", "0"):
            self._stop_dance(); return True
        if re.fullmatch(r"\d{1,3}", low):
            n = int(low)
            if dm:
                return False  # exact 1/2/3 in DM = menu, not dances
            if 1 <= n <= len(EMOTES):
                name, emote_id, dur = EMOTE_ALIASES.get(n, EMOTES[n - 1])
                self._start_dance(emote_id, dur)
                return True
            return False
        if low == "listad":
            admins = self._state["admins"]
            await self._reply("👑 ادمین‌های ربات: " + (", ".join("@" + a for a in admins) if admins else "هیچ‌کس"), sink)
            return True

        privileged_cmds = ("!دنس بعدی", "com", "go", "lok", "onlok", "shot", "onshot",
                           "set", "!setme", "!setspam", "!spam", "!stopspam", "ad", "notad")
        first = low.split(" ")[0] if low else ""
        is_point = bool(re.fullmatch(r"(set\s+)?[pg][1-9](\s+@\S+)?|dset[pg][1-9]", low))
        mention_com = low in (f"@{BOT_USERNAME.lower()} com", f"@{BOT_USERNAME.lower()}com")
        if first not in privileged_cmds and not is_point and not mention_com:
            return False
        # p-points are for everyone (go + set); g-points privileged.
        if re.fullmatch(r"(set\s+)?p[1-9]|dsetp[1-9]", low):
            try:
                return await self._privileged(user, text, low, sink)
            except Exception as e:
                print(f"[cmd] {low!r} failed: {e!r}", flush=True)
                return True
        if not await self._is_privileged(user):
            return True  # silent refusal for non-privileged

        try:
            return await self._privileged(user, text, low, sink)
        except Exception as e:
            print(f"[cmd] {low!r} failed: {e!r}", flush=True)
            await self._reply("نشد داداش، دوباره امتحان کن", sink)
            return True

    async def _privileged(self, user: User, text: str, low: str, sink) -> bool:
        room = self._room()
        parts = text.split()
        first = low.split(" ")[0]

        if low == "!دنس بعدی":
            idx = (int(room.get("self_dance", 0)) + 1) % len(SELF_DANCES)
            room["self_dance"] = idx; self._save()
            name, emote_id, dur = SELF_DANCES[idx]
            self._start_dance(emote_id, dur)
            await self._reply(f"دنس ربات شد: {name}", sink); return True

        if low in (f"@{BOT_USERNAME.lower()} com", f"@{BOT_USERNAME.lower()}com"):
            pos = self._pos_of(user.username)
            if pos is None:
                await self._reply("جای تو رو نمی‌بینم داداش", sink); return True
            room["com_spot"] = {"x": pos.x, "y": pos.y, "z": pos.z, "facing": pos.facing}
            self._save()
            await self._restore_spot(pos)
            await self._reply("اومدم پیشت و جام رو برای این روم ذخیره کردم 🧠", sink)
            return True

        if first in ("com", "go", "lok", "onlok", "shot", "onshot") and len(parts) >= 2:
            target_name = parts[1].lstrip("@")
            target = self._user_of(target_name)
            if target is None:
                await self._reply(f"@{target_name} تو روم نیست", sink); return True
            if first == "go":
                pos = self._pos_of(target_name)
                if pos: await self.api.move_to(pos)
            elif first == "com":
                pos = self._pos_of(user.username)
                if pos: await self.api.teleport_user(target.id, pos)
            elif first == "lok":
                pos = self._pos_of(target_name)
                if pos is None: return True
                old = self._locks.pop(target.id, None)
                if old: old.cancel()
                self._locks[target.id] = asyncio.create_task(self._lock_loop(target.id, pos))
                await self._reply(f"@{target_name} قفل شد 🔒", sink)
            elif first == "onlok":
                task = self._locks.pop(target.id, None)
                if task: task.cancel()
                await self._reply(f"قفل @{target_name} باز شد 🔓", sink)
            elif first == "shot":
                await self.api.mute(target.id, 86400)
                await self._reply(f"@{target_name} ساکت شد 🔇", sink)
            elif first == "onshot":
                await self.api.mute(target.id, 1)  # 1-second mute = unmute
                await self._reply(f"@{target_name} آزاد شد 🔊", sink)
            return True

        if first == "set" or low == "!setme":
            if len(parts) >= 2 and not re.fullmatch(r"[pg][1-9]", parts[1].lower()):
                target = self._user_of(parts[1].lstrip("@"))
                if target is None:
                    await self._reply("اون پلیر تو روم نیست", sink); return True
                target_id = target.id
            elif len(parts) == 1 or low == "!setme":
                target_id = user.id
            else:
                target_id = None
            if target_id:
                items = await self.api.outfit_of(target_id)
                await self.api.wear(items)
                await self._reply("اسکین ربات عوض شد 👕", sink)
                return True
            # set p1..p9 / set g1..g9 falls through to points below

        if first == "!setspam":
            room["spam_text"] = text[len(parts[0]):].strip(); self._save()
            await self._reply("متن اسپم عوض شد 📢", sink); return True
        if first == "!spam":
            if len(parts) >= 2 and parts[1].isdigit():
                room["spam_interval"] = max(int(parts[1]), 5)
            room["spam_on"] = True; self._save(); self._start_spam()
            await self._reply("اسپم شروع شد 📢", sink); return True
        if low == "!stopspam":
            room["spam_on"] = False; self._save(); self._stop_spam()
            await self._reply("اسپم قطع شد 🛑", sink); return True

        if first in ("ad", "notad") and len(parts) >= 2:
            if user.username.lower() != OWNER_USERNAME.lower():
                return True
            name = parts[1].lstrip("@")
            admins = self._state["admins"]
            if first == "ad" and name.lower() not in [a.lower() for a in admins]:
                admins.append(name)
            if first == "notad":
                self._state["admins"] = [a for a in admins if a.lower() != name.lower()]
            self._save()
            await self._reply("انجام شد 👑", sink); return True

        # points p1-p9 (everyone may go; set/go privileged here) & g1-g9
        m = re.fullmatch(r"set\s+([pg])([1-9])", low)
        if m:
            pos = self._pos_of(user.username)
            if pos is None: return True
            room.setdefault("points", {})[m.group(1) + m.group(2)] = {
                "x": pos.x, "y": pos.y, "z": pos.z, "facing": pos.facing}
            self._save()
            await self._reply(f"نقطه {m.group(1)}{m.group(2)} ذخیره شد 📍", sink); return True
        m = re.fullmatch(r"dset([pg])([1-9])", low)
        if m:
            room.setdefault("points", {}).pop(m.group(1) + m.group(2), None)
            self._save()
            await self._reply("نقطه حذف شد 📍", sink); return True
        m = re.fullmatch(r"([pg])([1-9])(?:\s+@(\S+))?", low)
        if m:
            spot = room.get("points", {}).get(m.group(1) + m.group(2))
            if not spot:
                await self._reply("این نقطه ذخیره نشده", sink); return True
            dest = Position(spot["x"], spot["y"], spot["z"], spot.get("facing", "FrontRight"))
            if m.group(3):
                target = self._user_of(m.group(3))
                if target: await self.api.teleport_user(target.id, dest)
            else:
                await self.api.move_to(dest)
            return True
        return False

if __name__ == "__main__":
    PastiLBot().start()  # token + room from env only
