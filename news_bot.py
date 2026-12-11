import os
from datetime import datetime, timedelta, timezone

import requests

BOT_TOKEN = os.getenv("TG_TOKEN", "")
CHAT_ID = os.getenv("TG_CHAT_ID", "")

TZ = timezone(timedelta(hours=5))          # GMT+5
CURRENCIES = {"USD"}                       # XAUUSD uchun
IMPACTS = {"High": "🔴", "Medium": "🟡"}
FEED_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


def tg(text):
    r = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"},
        timeout=15,
    )
    r.raise_for_status()


def load_today(now):
    r = requests.get(FEED_URL, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    out = []
    for e in r.json():
        if e.get("impact") not in IMPACTS:
            continue
        if CURRENCIES and e.get("country") not in CURRENCIES:
            continue
        try:
            t = datetime.fromisoformat(e["date"]).astimezone(TZ)
        except Exception:
            continue
        if t.date() != now.date():
            continue
        out.append((t, e))
    return sorted(out, key=lambda x: x[0])


def fmt(t, e):
    return (f"{IMPACTS[e['impact']]} <b>{e.get('country', '?')} {e.get('title', '?')}</b>\n"
            f"🕒 {t:%H:%M}  |  Prognoz: {e.get('forecast') or '-'}  |  Oldingi: {e.get('previous') or '-'}")


def send_chunks(header, blocks):
    msg = header
    for b in blocks:
        if len(msg) + len(b) + 2 > 3800:
            tg(msg)
            msg = ""
        msg += ("\n\n" if msg else "") + b
    if msg:
        tg(msg)


def main():
    if not BOT_TOKEN or not CHAT_ID:
        raise SystemExit("TG_TOKEN va TG_CHAT_ID o'rnatilmagan")
    now = datetime.now(TZ)
    items = load_today(now)
    if not items:
        tg(f"📅 Bugun ({now:%d.%m}) sariq/qizil yangilik yo'q. Tinch kun.")
        return
    send_chunks(f"📅 <b>Bugungi yangiliklar ({now:%d.%m}) GMT+5</b>",
                [fmt(t, e) for t, e in items])


if __name__ == "__main__":
    main()
