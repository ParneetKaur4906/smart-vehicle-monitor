import os
import re
import threading
import time
from collections import Counter, defaultdict
from datetime import datetime

import cv2
import easyocr
from rapidfuzz import fuzz
from ultralytics import YOLO

from alerts import send_telegram_alert, speak
from cleanup import cleanup_old_snapshots
from config import CAMERAS, EXIT_TIMEOUT_SEC, FRAME_SKIP, PLATE_MODEL_PATH, SNAPSHOT_DIR, VOTE_FRAMES
from database import get_watchlist, init_db, mark_exited_vehicles, upsert_vehicle_session

VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}


def clean_plate(text: str) -> str:
    p = re.sub(r"[^A-Z0-9]", "", text.upper())
    # Fix common OCR swaps on standard Indian plates (e.g. HRO8AA9898 -> HR08AA9898)
    if len(p) >= 9:
        chars = list(p)
        to_digit = {"O": "0", "Q": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8"}
        for idx in (2, 3):  # district code is always digits
            if chars[idx] in to_digit:
                chars[idx] = to_digit[chars[idx]]
        for idx in range(len(chars) - 4, len(chars)):  # last 4 digits
            if chars[idx] in to_digit:
                chars[idx] = to_digit[chars[idx]]
        p = "".join(chars)
    return p


def preprocess_plate(img):
    """Grayscale + bilateral denoise + CLAHE contrast boost for Indian plates."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 11, 17, 17)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def match_watchlist(plate: str, watchlist: list, threshold: int = 80):
    best_match, best_score = None, 0
    for item in watchlist:
        score = fuzz.ratio(plate, item["plate"])
        if score >= threshold and score > best_score:
            best_score, best_match = score, item
    return best_match


def run_camera(cam: dict, vehicle_model, plate_model, reader):
    cam_name = cam["name"]
    raw_src = cam["source"]
    src = int(raw_src) if str(raw_src).isdigit() else raw_src
    if isinstance(src, str) and src.startswith("rtsp://"):
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"

    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        print(f"[{cam_name}] Could not open source: {raw_src}")
        return

    print(f"[{cam_name}] Started (press 'q' in window to quit)")
    track_votes = defaultdict(list)
    locked_plates = {}
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            print(f"[{cam_name}] End of stream.")
            break

        frame_idx += 1
        if frame_idx % FRAME_SKIP == 0:
            mark_exited_vehicles(EXIT_TIMEOUT_SEC)
            watchlist = get_watchlist()

            results = vehicle_model.track(frame, persist=True, tracker="bytetrack.yaml", verbose=False)[0]
            if results.boxes is not None and results.boxes.id is not None:
                ids = results.boxes.id.int().tolist()
                boxes = results.boxes.xyxy.int().tolist()
                clss = results.boxes.cls.int().tolist()
                confs = results.boxes.conf.tolist()

                for track_id, (x1, y1, x2, y2), cls_id, conf in zip(ids, boxes, clss, confs):
                    if cls_id not in VEHICLE_CLASSES or conf < 0.45:
                        continue

                    vtype = VEHICLE_CLASSES[cls_id]
                    crop = frame[max(0, y1):y2, max(0, x1):x2]
                    if crop.size == 0:
                        continue

                    # Optional dedicated plate cropper
                    plate_img = crop
                    if plate_model is not None:
                        p_res = plate_model(crop, verbose=False)[0]
                        if len(p_res.boxes) > 0:
                            px1, py1, px2, py2 = map(int, p_res.boxes[0].xyxy[0])
                            pcrop = crop[max(0, py1):py2, max(0, px1):px2]
                            if pcrop.size > 0:
                                plate_img = pcrop

                    proc = preprocess_plate(plate_img)
                    ocr_results = reader.readtext(proc)

                    for (_, text, ocr_conf) in ocr_results:
                        plate = clean_plate(text)
                        if len(plate) < 5 or ocr_conf < 0.35:
                            continue
                        track_votes[track_id].append(plate)

                        if len(track_votes[track_id]) >= VOTE_FRAMES:
                            best_plate, _ = Counter(track_votes[track_id]).most_common(1)[0]
                            locked_plates[track_id] = best_plate

                            wl_hit = match_watchlist(best_plate, watchlist)
                            matched_plate = wl_hit["plate"] if wl_hit else best_plate
                            tag = wl_hit["tag"] if wl_hit else ""

                            snap_name = f"{cam_name.replace(' ', '_')}_{matched_plate}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
                            snap_path = str(SNAPSHOT_DIR / snap_name)
                            cv2.imwrite(snap_path, plate_img)

                            _, is_new, _ = upsert_vehicle_session(
                                matched_plate, vtype, cam_name, ocr_conf, snap_path, bool(wl_hit)
                            )

                            if is_new:
                                send_telegram_alert(matched_plate, vtype, ocr_conf, snap_path, tag)
                                if wl_hit:
                                    speak(f"Alert. {wl_hit['owner']} {vtype} {matched_plate} at {cam_name}.")
                                else:
                                    speak(f"{vtype} detected at {cam_name}. Plate {matched_plate}.")
                                print(f"[{cam_name}] NEW {matched_plate} ({vtype}, OCR={ocr_conf:.2f})")

                    label = locked_plates.get(track_id, f"ID:{track_id} {vtype}")
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(frame, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        cv2.imshow(f"Vehicle Agent - {cam_name}", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()


def main():
    init_db()
    cleanup_old_snapshots()

    vehicle_model = YOLO("yolov8n.pt")
    plate_model = YOLO(PLATE_MODEL_PATH) if os.path.exists(PLATE_MODEL_PATH) else None
    if plate_model:
        print(f"[Agent] Loaded dedicated plate detector: {PLATE_MODEL_PATH}")
    else:
        print("[Agent] No dedicated plate model found; using enhanced vehicle-crop preprocessing.")

    reader = easyocr.Reader(["en"], gpu=False)

    if len(CAMERAS) == 1:
        run_camera(CAMERAS[0], vehicle_model, plate_model, reader)
    else:
        threads = [
            threading.Thread(target=run_camera, args=(cam, vehicle_model, plate_model, reader), daemon=True)
            for cam in CAMERAS
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()


if __name__ == "__main__":
    main()
