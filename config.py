import os
from pathlib import Path

DB_PATH = "vehicles.db"
SNAPSHOT_DIR = Path("snapshots")
SNAPSHOT_DIR.mkdir(exist_ok=True)

# Dedicated license plate YOLO model path (optional).
# If this file exists, agent.py crops plates tightly before OCR.
# Otherwise, it falls back to preprocessing the full vehicle crop.
PLATE_MODEL_PATH = os.getenv("PLATE_MODEL_PATH", "models/license_plate_detector.pt")

# Multi-camera list. Right now uses webcam ("0").
# Uncomment your Hikvision RTSP streams once passwords are reset.
CAMERAS = [
    {"name": "Webcam", "source": os.getenv("VIDEO_SOURCE", "0")},
    # {"name": "Main Gate", "source": "rtsp://admin:PASSWORD@192.168.0.101:554/Streaming/Channels/101"},
    # {"name": "Driveway",  "source": "rtsp://admin:PASSWORD@192.168.0.202:554/Streaming/Channels/101"},
    # {"name": "Street",    "source": "rtsp://admin:PASSWORD@192.168.0.203:554/Streaming/Channels/101"},
]

# Tracking & Exit Settings
FRAME_SKIP = 3
VOTE_FRAMES = 5            # Number of OCR reads before locking consensus plate
EXIT_TIMEOUT_SEC = 45      # Mark vehicle as EXITED if unseen for this many seconds
SNAPSHOT_MAX_DAYS = 30     # Delete snapshots older than 30 days
