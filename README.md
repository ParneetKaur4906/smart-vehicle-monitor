An end-to-end, real-time **Automatic License Plate Recognition (ALPR)** and vehicle monitoring system optimized for **Indian-format license plates**. It combines computer vision, stateful tracking, natural-language voice control, a live analytics dashboard, and a two-way Telegram bot—all running locally.

---

## ✨ Key Features

- **Real-Time Vehicle Detection & Tracking** — Powered by **YOLOv8 + ByteTrack** to detect vehicles and track them persistently across frames without duplicate logging.
- **Indian Plate OCR Optimization** — Custom preprocessing (CLAHE & bilateral filtering), smart character normalization (`O→0`, `I→1`, `S→5`, `B→8`), strict Indian plate regex validation (`^[A-Z]{2}\d{2}[A-Z]{1,2}\d{4}$`), and multi-frame majority voting to eliminate OCR noise.
- **Hands-Free Voice Control (`en-IN`)** — Manage your watchlist and query logs using natural speech (e.g., *"Add HR08X5643 as family car"*, *"Last seen HR08X5643"*, *"Show watchlist"*, *"Clear watchlist"*), complete with fuzzy plate matching, phonetic resilience for Indian names, and built-in **echo suppression** so the mic ignores its own voice.
- **Stateful Storage & Auto-Cleanup** — Local **SQLite** database tracks `first_seen`, `last_seen`, dwell time, and `INSIDE / EXITED` status, with an automated **30-day snapshot retention** policy.
- **Interactive Analytics Dashboard** — Built with **Streamlit** for live logs, watchlist management, and vehicle activity insights.
- **Remote Telegram Bot** — Check status and interact with your system remotely from your phone.
- **Camera-Ready Architecture** — Works out of the box with a local webcam and is ready for **Hikvision RTSP** IP cameras and custom YOLO plate detector weights (`models/license_plate_detector.pt`).

---
## 🤖 Agentic AI Architecture

Unlike a traditional script that only logs raw frames, **Smart Vehicle Monitor** operates as an **autonomous local AI agent** built around a continuous **Observe → Reason → Act → Remember** loop:

- **Observe (Perception):** Continuously monitors live camera/RTSP streams (`agent.py`) using **YOLOv8 + ByteTrack** and listens hands-free via microphone (`voice_listener.py`) in `en-IN`.
- **Reason (Decision & Disambiguation):** Validates noisy real-world inputs before acting—applying character normalization, strict Indian plate regex matching, multi-frame majority voting, fuzzy watchlist matching, phonetic cleanup, and **echo suppression** so the agent never triggers itself.
- **Act (Multi-Channel Execution):** Autonomously triggers voice feedback (`alerts.py`), logs entry/exit dwell times, captures snapshots, runs 30-day storage cleanup (`cleanup.py`), and executes two-way user commands via **voice** or **Telegram** (`telegram_bot.py`).
- **Remember (Stateful Memory):** Maintains persistent context in **SQLite** (`vehicles.db`)—tracking every vehicle's `INSIDE / EXITED` state, owner labels, watchlist rules, and full timestamp history across restarts.

---
## 🏗️ Architecture

```text
Camera / RTSP Stream
        │
        ▼
  agent.py (YOLOv8 + ByteTrack + EasyOCR)
        │
        ├──► Snapshots (30-day auto-cleanup)
        └──► SQLite Database (vehicles.db)
                ├──► dashboard.py      (Streamlit Analytics & Watchlist UI)
                ├──► voice_listener.py (en-IN Mic Listener + RapidFuzz Echo Block)
                └──► telegram_bot.py   (Two-Way Remote Bot)
