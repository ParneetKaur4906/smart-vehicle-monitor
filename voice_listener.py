import time
import speech_recognition as sr
from rapidfuzz import fuzz
from alerts import speak
from database import init_db
from voice_commands import handle_command

last_spoken = ""
last_spoken_time = 0.0
MUTE_COOLDOWN_SEC = 2.0


def is_echo(heard: str) -> bool:
    if not last_spoken:
        return False
    if time.time() - last_spoken_time < 8.0:
        if fuzz.partial_ratio(heard.lower(), last_spoken.lower()) >= 55:
            return True
    return False


def listen_loop():
    global last_spoken, last_spoken_time
    init_db()
    r = sr.Recognizer()
    r.pause_threshold = 1.2
    mic = sr.Microphone()

    with mic as source:
        print("[Voice] Calibrating microphone for ambient noise...")
        r.adjust_for_ambient_noise(source, duration=1)

    print("[Voice] Listening (strict plate + echo-blocked, en-IN)! Speak your command directly...")
    while True:
        try:
            with mic as source:
                audio = r.listen(source, timeout=5, phrase_time_limit=12)

            text = r.recognize_google(audio, language="en-IN").strip()
            print(f"[Heard] {text}")

            if is_echo(text):
                print("[Ignored] Own voice echo")
                continue

            reply = handle_command(text)
            if not reply.startswith("Try:"):
                print(f"[Reply] {reply}")
                last_spoken = reply
                speak(reply)
                last_spoken_time = time.time()
                time.sleep(MUTE_COOLDOWN_SEC)
        except sr.WaitTimeoutError:
            continue
        except sr.UnknownValueError:
            continue
        except Exception as e:
            print(f"[Voice Error] {e}")


if __name__ == "__main__":
    listen_loop()
