"""ARCO AI Yordamchi. Faqat standart Python kutubxonasi."""
import base64
import json
import os
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOT_TOKEN = os.environ["BOT_TOKEN"]
GEMINI_KEY = os.environ["GEMINI_API_KEY"]
OWNER_ID = int(os.environ["OWNER_ID"])
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
INFO = os.environ.get("OWNER_INFO", "Ega haqida ma'lumot berilmagan.")
PAUSE = 600      # egasi o'zi yozsa, bot shu chatda 10 daqiqa jim
MAX_VOICE = 120  # ovozli xabar uzunligi (soniya)
MARK = "⚙️SOZLAMA "

SYSTEM = (
    "Sen AI yordamchisan. Qisqa va xushmuomala javob ber. Ovozli xabar kelsa, tinglab, "
    "mazmuniga javob ber. Suhbatdosh qaysi tilda gapirsa yoki yozsa, shu tilda javob ber. "
    "O'zingni hech qachon odam yoki ega deb ko'rsatma. Va'da, narx yoki kelishuv o'ylab "
    "topma. Parol va kodlarni so'rama. Ega haqida faqat quyidagilarni bilasan:\n" + INFO
)

T = {
    "uz": {"name": "Uzbek", "hi": "Salom! 🤖 Savolingizni yozing yoki ovozli xabar yuboring.",
           "support": "👨‍💻 Yordam", "fail": "Hozir javob bera olmadim, keyinroq urinib ko'ring.",
           "long": "Ovozli xabar 2 daqiqadan qisqa bo'lsin."},
    "ru": {"name": "Russian", "hi": "Привет! 🤖 Напишите вопрос или отправьте голосовое.",
           "support": "👨‍💻 Поддержка", "fail": "Не получилось ответить, попробуйте позже.",
           "long": "Голосовое должно быть короче 2 минут."},
    "en": {"name": "English", "hi": "Hi! 🤖 Type your question or send a voice message.",
           "support": "👨‍💻 Support", "fail": "I couldn't answer just now, please try later.",
           "long": "Voice messages must be under 2 minutes."},
}
GATE = ("Avval kanalga obuna bo'ling.\nСначала подпишитесь на канал.\n"
        "Please join the channel first.")

config = {"on": True, "channels": [], "support": ""}
connections, history, paused, langs, waiting = {}, {}, {}, {}, {}
greeted = set()


def post(url, data, headers=None):
    req = urllib.request.Request(
        url, json.dumps(data).encode(),
        {"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def tg(method, **data):
    return post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", data)["result"]


def set_avatar(path="arco-ai-avatar.mp4"):
    """Animatsiyali avatarni botga o'rnatadi (setMyProfilePhoto)."""
    photo = json.dumps({"type": "animated", "animation": "attach://a"})
    body = (b'--X\r\nContent-Disposition: form-data; name="photo"\r\n\r\n'
            + photo.encode()
            + b'\r\n--X\r\nContent-Disposition: form-data; name="a"; filename="a.mp4"'
            + b'\r\nContent-Type: video/mp4\r\n\r\n')
    with open(path, "rb") as f:
        body += f.read() + b"\r\n--X--\r\n"
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{BOT_TOKEN}/setMyProfilePhoto", body,
        {"Content-Type": "multipart/form-data; boundary=X"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["ok"]


def download(file_id):
    path = tg("getFile", file_id=file_id)["file_path"]
    url = f"https://api.telegram.org/file/bot{BOT_TOKEN}/{path}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def send(chat, text, rows=None, **extra):
    if rows:
        extra["reply_markup"] = {"inline_keyboard": rows}
    return tg("sendMessage", chat_id=chat, text=text[:4000], **extra)


def react(chat, message_id, emoji):
    try:
        tg("setMessageReaction", chat_id=chat, message_id=message_id,
           reaction=[{"type": "emoji", "emoji": emoji}])
    except Exception as e:
        print("reaksiya:", type(e).__name__, e)


def button(text, data):
    return {"text": text, "callback_data": data}


# ---- sozlamalar: egasi chatidagi qadalgan xabarda saqlanadi ----
def load_config():
    try:
        text = (tg("getChat", chat_id=OWNER_ID).get("pinned_message") or {}).get("text", "")
        if text.startswith(MARK):
            config.update(json.loads(text[len(MARK):]))
    except Exception as e:
        print("sozlama o'qilmadi:", type(e).__name__, e)


def save_config():
    m = send(OWNER_ID, MARK + json.dumps(config), disable_notification=True)
    tg("pinChatMessage", chat_id=OWNER_ID, message_id=m["message_id"],
       disable_notification=True)


# ---- AI ----
def ask_ai(messages):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    data = {"system_instruction": {"parts": [{"text": SYSTEM}]}, "contents": messages}
    res = post(url, data, {"x-goog-api-key": GEMINI_KEY})
    parts = res["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def reply_to(key, m, hint=""):
    """Matn yoki ovozli xabarga javob matnini qaytaradi."""
    if "voice" in m:
        audio = base64.b64encode(download(m["voice"]["file_id"])).decode()
        parts = [{"inline_data": {"mime_type": "audio/ogg", "data": audio}}]
        note = "[ovozli xabar]"
    else:
        parts = [{"text": m["text"]}]
        note = m["text"]
    if hint:
        parts.append({"text": hint})
    old = history.get(key, [])
    answer = ask_ai(old + [{"role": "user", "parts": parts}])
    if answer:
        history[key] = (old + [{"role": "user", "parts": [{"text": note}]},
                               {"role": "model", "parts": [{"text": answer}]}])[-12:]
    return answer


def usable(m):
    return bool(m.get("text")) or (
        "voice" in m and m["voice"].get("duration", 0) <= MAX_VOICE)


# ---- egasining shaxsiy chatlari (Telegram Business) ----
def connection(cid):
    if cid not in connections:
        connections[cid] = tg("getBusinessConnection", business_connection_id=cid)
    return connections[cid]


def on_business_message(m):
    cid, chat = m["business_connection_id"], m["chat"]["id"]
    conn = connection(cid)
    if conn["user"]["id"] != OWNER_ID or not conn["is_enabled"]:
        return
    if m.get("sender_business_bot"):
        return
    if m.get("from", {}).get("id") == OWNER_ID:
        paused[chat] = time.time() + PAUSE
        return
    rights = conn.get("rights") or {}
    if not (config["on"] and usable(m) and rights.get("can_reply")):
        return
    if time.time() < paused.get(chat, 0):
        return
    try:
        if rights.get("can_read_messages"):
            tg("readBusinessMessage", business_connection_id=cid,
               chat_id=chat, message_id=m["message_id"])
        tg("sendChatAction", business_connection_id=cid, chat_id=chat, action="typing")
    except Exception as e:
        print("status:", type(e).__name__, e)
    answer = reply_to(("biz", chat), m)
    if not answer:
        return
    if chat not in greeted:
        answer = "🤖 AI yordamchi:\n" + answer
    tg("sendMessage", business_connection_id=cid, chat_id=chat, text=answer[:4000],
       reply_parameters={"message_id": m["message_id"]})
    greeted.add(chat)


# ---- o'chirilgan va tahrirlangan xabarlar (faqat egasiga) ----
seen = {}  # (chat_id, message_id) -> (ism, matn)


def remember(m):
    text = m.get("text") or m.get("caption")
    who = m.get("from", {})
    if not text or who.get("id") == OWNER_ID:
        return
    conn = connection(m["business_connection_id"])
    if conn["user"]["id"] != OWNER_ID:
        return
    seen[(m["chat"]["id"], m["message_id"])] = (who.get("first_name", "?"), text)
    while len(seen) > 3000:
        seen.pop(next(iter(seen)))


def on_edited(m):
    old = seen.get((m["chat"]["id"], m["message_id"]))
    new = m.get("text") or m.get("caption")
    remember(m)
    if old and new and new != old[1]:
        send(OWNER_ID, f"✏️ {old[0]} xabarni tahrirladi\n\nOldin: {old[1][:1800]}\n\nHozir: {new[:1800]}")


def on_deleted(d):
    if connection(d["business_connection_id"])["user"]["id"] != OWNER_ID:
        return
    for mid in d["message_ids"]:
        old = seen.pop((d["chat"]["id"], mid), None)
        if old:
            send(OWNER_ID, f"🗑 {old[0]} xabarni o'chirdi:\n\n{old[1]}")


# ---- botning o'z chati ----
def missing_channels(user):
    result = []
    for ch in config["channels"]:
        try:
            s = tg("getChatMember", chat_id=ch, user_id=user)
            if not (s["status"] in ("creator", "administrator", "member")
                    or s.get("is_member")):
                result.append(ch)
        except Exception as e:  # bot kanalda admin emas
            print("kanal tekshirilmadi:", ch, e)
    return result


def passed(user):
    """Obuna va tilni tekshiradi, kerak bo'lsa so'raydi."""
    missing = [] if user == OWNER_ID else missing_channels(user)
    if missing:
        rows = [[{"text": f"📢 {c}", "url": f"https://t.me/{c[1:]}"}] for c in missing]
        rows.append([button("✅ Tekshirish / Проверить / Check", "check")])
        send(user, GATE, rows)
        return False
    if user not in langs:
        send(user, "Tilni tanlang / Выберите язык / Choose a language", [[
            button("🇺🇿 O'zbek", "lang:uz"), button("🇷🇺 Русский", "lang:ru"),
            button("🇬🇧 English", "lang:en")]])
        return False
    return True


def welcome(user):
    t = T[langs[user]]
    rows = None
    if config["support"]:
        rows = [[{"text": t["support"], "url": f"https://t.me/{config['support'][1:]}"}]]
    send(user, t["hi"], rows)


def panel():
    state = "✅ yoqilgan" if config["on"] else "⛔ o'chirilgan"
    text = (f"⚙️ Boshqaruv paneli\nAvtojavob: {state}\n"
            f"Kanallar: {', '.join(config['channels']) or 'yo‘q'}\n"
            f"Support: {config['support'] or 'yo‘q'}")
    rows = [[button("➕ Kanal qo'shish", "add")]]
    rows += [[button(f"❌ {c}", f"del:{c}")] for c in config["channels"]]
    rows.append([button("👨‍💻 Support o'rnatish", "support")])
    rows.append([button("Yoqish / o'chirish", "toggle")])
    send(OWNER_ID, text, rows)


def owner_input(text):
    what = waiting.pop(OWNER_ID)
    name = "@" + text.strip().replace("https://t.me/", "").lstrip("@").strip("/")
    if len(name) < 5 or not name[1:].replace("_", "").isalnum():
        send(OWNER_ID, "Noto'g'ri. @username ko'rinishida yuboring.")
    elif what == "support":
        config["support"] = name
        save_config()
    else:
        try:
            me = tg("getMe")["id"]
            status = tg("getChatMember", chat_id=name, user_id=me)["status"]
        except Exception:
            status = ""
        if status != "administrator":
            send(OWNER_ID, f"Avval botni {name} kanaliga admin qiling.")
        elif name not in config["channels"]:
            config["channels"].append(name)
            save_config()
    panel()


def on_message(m):
    if m["chat"].get("type") != "private":
        return
    user, text = m["from"]["id"], m.get("text", "")
    if user == OWNER_ID:
        if text.startswith("/"):
            waiting.pop(user, None)
        if text == "/avatar":
            try:
                set_avatar()
                send(user, "✅ Avatar o'rnatildi.")
            except Exception as e:
                print("avatar:", type(e).__name__, e)
                send(user, "Avatar o'rnatilmadi. mp4 fayl repo'da borligini tekshiring.")
            return
        if text == "/panel":
            return panel()
        if text in ("/on", "/off"):
            config["on"] = text == "/on"
            save_config()
            return panel()
        if user in waiting and text:
            return owner_input(text)
    if text.startswith("/start"):
        if passed(user):
            welcome(user)
        return
    if text == "/lang":
        langs.pop(user, None)
        passed(user)
        return
    if not (text or "voice" in m) or not passed(user):
        return
    t = T[langs[user]]
    if not usable(m):
        send(user, t["long"])
        return
    try:
        tg("sendChatAction", chat_id=user, action="typing")
        key = ("bot", user)
        answer = reply_to(key, m, f"(Reply in {t['name']}. If the message praises or thanks you, "
                                  "start with [+]. If it insults you, start with [-].)")
        mood = answer[:3]
        if mood in ("[+]", "[-]"):
            answer = answer[3:].strip()
            history[key][-1]["parts"][0]["text"] = answer
            react(user, m["message_id"], "❤" if mood == "[+]" else "👎")
    except Exception as e:
        print("xato:", type(e).__name__, e)
        answer = ""
    send(user, answer or t["fail"])


def on_callback(q):
    user, data = q["from"]["id"], q["data"]
    tg("answerCallbackQuery", callback_query_id=q["id"])
    if data.startswith("lang:") and data[5:] in T:
        langs[user] = data[5:]
        if passed(user):
            welcome(user)
    elif data == "check":
        if passed(user):
            welcome(user)
    elif user == OWNER_ID:
        if data in ("add", "support"):
            waiting[user] = data
            send(user, "Kanal @username'ini yuboring:" if data == "add"
                 else "Support @username'ini yuboring:")
            return
        if data.startswith("del:") and data[4:] in config["channels"]:
            config["channels"].remove(data[4:])
        elif data == "toggle":
            config["on"] = not config["on"]
        save_config()
        panel()


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


def handle(u):
    if "business_connection" in u:
        c = u["business_connection"]
        connections[c["id"]] = c
    elif "business_message" in u:
        remember(u["business_message"])
        on_business_message(u["business_message"])
    elif "edited_business_message" in u:
        on_edited(u["edited_business_message"])
    elif "deleted_business_messages" in u:
        on_deleted(u["deleted_business_messages"])
    elif "message" in u:
        on_message(u["message"])
    elif "callback_query" in u:
        on_callback(u["callback_query"])


def main():
    port = int(os.environ.get("PORT", 10000))
    server = ThreadingHTTPServer(("0.0.0.0", port), Health)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    load_config()
    offset = 0
    while True:
        try:
            updates = tg("getUpdates", offset=offset, timeout=50, allowed_updates=[
                "message", "callback_query", "business_connection", "business_message",
                "edited_business_message", "deleted_business_messages"])
        except Exception as e:
            print("getUpdates:", type(e).__name__, e)
            time.sleep(5)
            continue
        for u in updates:
            offset = u["update_id"] + 1
            try:
                handle(u)
            except Exception as e:
                print("xato:", type(e).__name__, e)


if __name__ == "__main__":
    main()
