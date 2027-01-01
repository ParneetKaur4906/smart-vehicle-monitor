import asyncio
import os
import subprocess
import tempfile
import requests
import edge_tts

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
VOICE_NAME = "en-IN-NeerjaNeural"


def send_telegram_alert(plate: str, vehicle_type: str, confidence: float, snapshot_path: str = "", tag: str = ""):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return False

    label = f" [{tag}]" if tag else ""
    caption = (
        f"Vehicle Detected{label}\n"
        f"Plate: {plate}\n"
        f"Type: {vehicle_type}\n"
        f"Confidence: {confidence:.2f}"
    )

    try:
        if snapshot_path and os.path.exists(snapshot_path):
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendPhoto"
            with open(snapshot_path, "rb") as photo:
                requests.post(
                    url,
                    data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption},
                    files={"photo": photo},
                    timeout=10,
                )
        else:
            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
            requests.post(
                url,
                data={"chat_id": TELEGRAM_CHAT_ID, "text": caption},
                timeout=10,
            )
        return True
    except Exception as e:
        print(f"[Telegram Alert Error] {e}")
        return False


async def _tts_async(text: str, output_path: str):
    communicate = edge_tts.Communicate(text, VOICE_NAME)
    await communicate.save(output_path)


def speak(text: str):
    """Speak text using edge-tts + macOS afplay (non-blocking fallback)."""
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp_path = f.name
        asyncio.run(_tts_async(text, tmp_path))
        subprocess.Popen(["afplay", tmp_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        print(f"[TTS Error] {e}")
