import os
import time
from datetime import datetime, timedelta, timezone

import requests

# ================== SOZLAMALAR ==================
BOT_TOKEN = os.getenv("TG_TOKEN", "")
CHAT_ID = os.getenv("TG_CHAT_ID", "")

TZ = timezone(timedelta(hours=5))          # GMT+5
CURRENCIES = {"USD", "EUR", "GBP"}         # hammasi uchun: set()
IMPACTS = {"High": "🔴", "Medium": "🟡"}
WARN_BEFORE = [15, 5]                      # necha daqiqa oldin
RESUME_AFTER = 15
REFRESH_EVERY = 60 * 60
DAILY_SUMMARY_HOUR = 6                     # None = o'chirish
FEED_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
# =================================================

events = []
sent = set()
last_refresh = 0.0
last_summary_day = None


def tg(text):
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"},
            timeout=15,
        )
    except Exception as e:
        print("Telegram xato:", e)


def load_events():
    global events, last_refresh
    try:
        r = requests.get(FEED_URL, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print("Kalendar yuklanmadi:", e)
        last_refresh = time.time() - REFRESH_EVERY + 300
        return
    out = []
    for e in data:
        if e.get("impact") not in IMPACTS:
            continue
        if CURRENCIES and e.get("country") not in CURRENCIES:
            continue
        try:
            t = datetime.fromisoformat(e["date"]).astimezone(TZ)
        except Exception:
            continue
        out.append({
            "time": t,
            "title": e.get("title", "?"),
            "cur": e.get("country", "?"),
            "icon": IMPACTS[e["impact"]],
            "forecast": e.get("forecast") or "-",
            "previous": e.get("previous") or "-",
        })
    events = sorted(out, key=lambda x: x["time"])
    last_refresh = time.time()
    print(f"{len(events)} ta yangilik yuklandi")


def fmt(e):
    return (f"{e['icon']} <b>{e['cur']} {e['title']}</b>\n"
            f"🕒 {e['time']:%H:%M} (GMT+5)  |  Prognoz: {e['forecast']}  |  Oldingi: {e['previous']}")


def daily_summary(now):
    today = [e for e in events if e["time"].date() == now.date()]
    if not today:
        tg(f"📅 Bugun ({now:%d.%m}) sariq/qizil yangilik yo'q. Tinch kun.")
        return
    tg(f"📅 <b>Bugungi yangiliklar ({now:%d.%m})</b>\n\n" + "\n\n".join(fmt(e) for e in today))


def tick():
    global last_summary_day
    now = datetime.now(TZ)

    if DAILY_SUMMARY_HOUR is not None and now.hour >= DAILY_SUMMARY_HOUR and last_summary_day != now.date():
        last_summary_day = now.date()
        daily_summary(now)

    for e in events:
        diff = (e["time"] - now).total_seconds() / 60
        key_base = f"{e['time'].isoformat()}|{e['cur']}|{e['title']}"

        for m in WARN_BEFORE:
            key = f"{key_base}|pre{m}"
            if key not in sent and 0 < diff <= m:
                sent.add(key)
                tg(f"⚠️ <b>{m} daqiqadan keyin yangilik!</b>\nSavdoni to'xtating, pozitsiyalarni yoping.\n\n{fmt(e)}")

        key = f"{key_base}|now"
        if key not in sent and -1 <= diff <= 0:
            sent.add(key)
            tg(f"🚨 <b>Yangilik chiqdi</b>\n\n{fmt(e)}")

        key = f"{key_base}|post"
        if key not in sent and -(RESUME_AFTER + 1) <= diff <= -RESUME_AFTER:
            sent.add(key)
            tg(f"⏳ {RESUME_AFTER} daqiqa o'tdi: {e['cur']} {e['title']}. Yana 15 daqiqa kuting, keyin qayting.")


def main():
    if not BOT_TOKEN or not CHAT_ID:
        raise SystemExit("TG_TOKEN va TG_CHAT_ID o'rnatilmagan")
    hours = float(os.getenv("RUN_HOURS") or 0)
    end = time.time() + hours * 3600 if hours else None
    tg("✅ Yangilik boti ishga tushdi (🔴 va 🟡).")
    load_events()
    while end is None or time.time() < end:
        if time.time() - last_refresh >= REFRESH_EVERY:
            load_events()
        tick()
        time.sleep(20)
    tg("🛑 Yangilik boti to'xtadi (vaqt tugadi).")


if __name__ == "__main__":
    main()
