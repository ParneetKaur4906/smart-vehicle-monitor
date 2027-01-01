import os
import time
import requests
from config import CAMERAS
from database import add_to_watchlist, get_inside_vehicles, get_last_seen, get_today_count, init_db

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
API = f"https://api.telegram.org/bot{TOKEN}"


def send_reply(chat_id, text: str, photo_path: str = ""):
    if photo_path and os.path.exists(photo_path):
        with open(photo_path, "rb") as img:
            requests.post(
                f"{API}/sendPhoto",
                data={"chat_id": chat_id, "caption": text},
                files={"photo": img},
                timeout=10,
            )
    else:
        requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text}, timeout=10)


def handle_message(chat_id, text: str):
    parts = text.strip().split()
    if not parts:
        return
    cmd = parts[0].lower()

    if cmd == "/status":
        cams = ", ".join(c["name"] for c in CAMERAS)
        cnt = get_today_count()
        inside = len(get_inside_vehicles())
        send_reply(chat_id, f"Status: Online\nCameras: {cams}\nToday's vehicles: {cnt}\nCurrently inside: {inside}")

    elif cmd == "/inside":
        rows = get_inside_vehicles()
        if not rows:
            send_reply(chat_id, "No vehicles currently marked inside.")
        else:
            lines = [f"- {r['plate']} ({r['camera_name']}, {r['dwell_sec']}s)" for r in rows]
            send_reply(chat_id, "Currently Inside:\n" + "\n".join(lines))

    elif cmd == "/last" and len(parts) >= 2:
        rec = get_last_seen(parts[1])
        if not rec:
            send_reply(chat_id, f"No record found for {parts[1].upper()}.")
        else:
            msg = (
                f"Plate: {rec['plate']}\n"
                f"Camera: {rec['camera_name']}\n"
                f"Status: {rec['status']}\n"
                f"First Seen: {rec['first_seen']}\n"
                f"Last Seen: {rec['last_seen']}\n"
                f"Dwell: {rec['dwell_sec']} sec"
            )
            send_reply(chat_id, msg, rec.get("snapshot_path", ""))

    elif cmd == "/watchlist" and len(parts) >= 3 and parts[1].lower() == "add":
        plate = parts[2].upper()
        owner = " ".join(parts[3:]) if len(parts) > 3 else "Remote"
        add_to_watchlist(plate, owner=owner, tag="Alert")
        send_reply(chat_id, f"Added {plate} ({owner}) to watchlist.")

    else:
        send_reply(
            chat_id,
            "Commands:\n/status\n/inside\n/last <PLATE>\n/watchlist add <PLATE> [Owner]",
        )


def run_bot():
    if not TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your environment first.")
    init_db()
    print("[Telegram Bot] Listening for commands...")
    offset = 0
    while True:
        try:
            res = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 20}, timeout=25).json()
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message", {})
                if "text" in msg:
                    handle_message(msg["chat"]["id"], msg["text"])
        except Exception as e:
            print(f"[Bot Error] {e}")
            time.sleep(3)


if __name__ == "__main__":
    run_bot()
