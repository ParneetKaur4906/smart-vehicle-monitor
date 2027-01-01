import cv2
import easyocr
from ultralytics import YOLO
from agent import VehicleAgent
from voice_commands import start_voice_listener

model = YOLO("yolov8n.pt")
reader = easyocr.Reader(["en"], gpu=False)
agent = VehicleAgent(cooldown_seconds=30)

stop_listening = start_voice_listener(agent)
VEHICLE_CLASSES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}

cap = cv2.VideoCapture(0)
frame_count = 0

print("Camera Agent started. Press 'q' in the video window to quit.")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        break

    frame_count += 1
    if frame_count % 10 == 0:
        results = model(frame, verbose=False)[0]

        for box in results.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])

            if cls_id in VEHICLE_CLASSES and conf > 0.5:
                vehicle_type = VEHICLE_CLASSES[cls_id]
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(frame, vehicle_type, (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                crop = frame[y1:y2, x1:x2]
                if crop.size > 0:
                    ocr_results = reader.readtext(crop)
                    for (_, text, ocr_conf) in ocr_results:
                        if ocr_conf > 0.4:
                            agent.handle_detection(vehicle_type, text, crop_image=crop)

    cv2.imshow("Vehicle Announcer Agent", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

stop_listening(wait_for_stop=False)
cap.release()
cv2.destroyAllWindows()
