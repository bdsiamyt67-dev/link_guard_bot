"""Telegram Link Guard Bot - গ্রুপের লিঙ্ক অটো ডিলিট করে।
শুধু Python 3 লাগে, আলাদা কোনো লাইব্রেরি লাগে না।
"""
import json
import os
import re
import time
import urllib.parse
import urllib.request

# ===== সেটিংস =====
BOT_TOKEN = os.getenv("BOT_TOKEN", "9069696245:AAEqEuwtzAzLWpx2YSaAuC6FKrjYlo72ccI")

# যেসব সাইটের লিঙ্ক ডিলিট হবে না। যেমন: {"youtube.com", "youtu.be"}
ALLOWED_DOMAINS = set()

WARNING = "⚠️ {name}, এই গ্রুপে লিঙ্ক দেওয়া নিষেধ।"
# ==================

API = f"https://api.telegram.org/bot{BOT_TOKEN}/"
LINK_RE = re.compile(
    r"(?:https?://|www\.)\S+|\b(?:t\.me|telegram\.me|youtu\.be|bit\.ly)/\S+",
    re.IGNORECASE,
)


def call(method, **params):
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(API + method, data=data, timeout=60) as res:
            return json.load(res).get("result")
    except urllib.error.HTTPError as e:
        print(method, "error:", e.read().decode(errors="ignore"))
    except Exception as e:
        print(method, "error:", type(e).__name__)
        time.sleep(3)
    return None


def find_links(msg):
    links = []
    for text_key, ent_key in (("text", "entities"), ("caption", "caption_entities")):
        text = msg.get(text_key, "")
        links += LINK_RE.findall(text)
        # Telegram entity-র offset UTF-16 হিসেবে গোনা হয়
        raw = text.encode("utf-16-le")
        for ent in msg.get(ent_key, []):
            if ent["type"] == "text_link":
                links.append(ent["url"])
            elif ent["type"] == "url":
                start = ent["offset"] * 2
                end = start + ent["length"] * 2
                links.append(raw[start:end].decode("utf-16-le"))
    for row in msg.get("reply_markup", {}).get("inline_keyboard", []):
        links += [button["url"] for button in row if "url" in button]
    return links


def is_allowed(link):
    link = link if "://" in link else "http://" + link
    try:
        host = (urllib.parse.urlparse(link).hostname or "").lower()
    except ValueError:
        return False
    return any(host == d or host.endswith("." + d) for d in ALLOWED_DOMAINS)


def is_admin(msg):
    chat_id = msg["chat"]["id"]
    # anonymous অ্যাডমিন বা লিঙ্ক করা চ্যানেলের পোস্ট
    if msg.get("sender_chat", {}).get("id") == chat_id or msg.get("is_automatic_forward"):
        return True
    if "sender_chat" in msg:
        return False
    member = call("getChatMember", chat_id=chat_id, user_id=msg["from"]["id"])
    return bool(member) and member["status"] in ("creator", "administrator")


def handle(msg):
    if msg["chat"]["type"] not in ("group", "supergroup"):
        return
    links = find_links(msg)
    if not links or all(is_allowed(x) for x in links) or is_admin(msg):
        return
    chat_id = msg["chat"]["id"]
    if call("deleteMessage", chat_id=chat_id, message_id=msg["message_id"]):
        sender = msg.get("sender_chat") or msg.get("from", {})
        name = sender.get("first_name") or sender.get("title", "ইউজার")
        call("sendMessage", chat_id=chat_id, text=WARNING.format(name=name))


def main():
    me = call("getMe")
    if not me:
        raise SystemExit("টোকেন ভুল অথবা ইন্টারনেট নেই।")
    print("বট চালু হয়েছে: @" + me["username"])
    offset = 0
    while True:
        updates = call(
            "getUpdates",
            offset=offset,
            timeout=50,
            allowed_updates=json.dumps(["message", "edited_message"]),
        )
        for update in updates or []:
            offset = update["update_id"] + 1
            msg = update.get("message") or update.get("edited_message")
            if msg:
                try:
                    handle(msg)
                except Exception as e:
                    print("handle error:", e)


if __name__ == "__main__":
    main()
