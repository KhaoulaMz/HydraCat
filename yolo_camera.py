# --- CORE IMPORTS ---
import cv2
import os
import json
from datetime import datetime
from ultralytics import YOLO
import numpy as np
import screeninfo
import torch
import time

# --- PIXHAWK CONTROLLER (Forhad's file) ---
from pixhawkcontroller import FlightControllerInterface

# To run MAVProxy, in a terminal:
#   mavproxy.py


# -------------------------------------------------------------
# 1. PIC FOLDER
# -------------------------------------------------------------
PIC_DIR = "piccollection"
os.makedirs(PIC_DIR, exist_ok=True)

CONFIDENCE_THRESHOLD = 0.6
RED_ZONE = {"x1": 200, "y1": 150, "x2": 450, "y2": 350}

MODEL_PATH = "yolov8n.pt"

# -------------------------------------------------------------
# 2. CONNECT TO PIXHAWK USING FlightControllerInterface
# -------------------------------------------------------------

print("-------------------------------------------------------------")
print("PIXHAWK:")

fc = None  # Flight controller interface

try:
    # Auto-detect Cube Orange+ over USB using VID/PID from pixhawkcontroller.py
    fc = FlightControllerInterface()        # uses default vid='2DAE', pid='1058'
    fc.connect()                            # waits for HEARTBEAT, sets family, populates info
    fc.print_info()                         # print detailed FC info (vendor, FW, type, etc.)

    # Optional: quick telemetry snapshot (mode, GPS, battery, etc.)
    fc.print_telemetry()

    # Arm and start in AUTO mode (mission-following)
    fc.arm()
    time.sleep(1.0)
    fc.set_mode("AUTO")                     # Rover AUTO = follow mission waypoints

except Exception as e:
    print(f"[WARNING] Could not initialize Pixhawk via FlightControllerInterface: {e}")
    fc = None


# -------------------------------------------------------------
# 3. CUDA / TORCH
# -------------------------------------------------------------
print("-------------------------------------------------------------")
print("PyTorch + Cuda: ")
print("PyTorch version:", torch.__version__)

if torch.cuda.is_available():
    print("CUDA available:", True)
    print("Device:", torch.cuda.get_device_name(torch.cuda.current_device()))
    device = 'cuda'
else:
    print("CUDA not available, using CPU.")
    device = 'cpu'

# Load YOLO model
model = YOLO(MODEL_PATH).to(device)


# -------------------------------------------------------------
# 4. CAMERA INIT
# -------------------------------------------------------------
cap = cv2.VideoCapture(0)
object_in_zone = False
alert_active = False
cleared_printed = True
flip_vertical = False

print("-------------------------------------------------------------")
print("CAMERA SETUP:")
width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
fps = cap.get(cv2.CAP_PROP_FPS)
print(f"[INFO] Camera: {width}x{height}, {fps} FPS")

print("[INFO] Press 'q' to quit | 's' start timer | 'p' flip | 'a' request AUTO mode")

WIN_NAME = "YOLO Red Zone"
cv2.namedWindow(WIN_NAME, cv2.WINDOW_NORMAL)
cv2.setWindowProperty(WIN_NAME, cv2.WND_PROP_TOPMOST, 1)
cv2.resizeWindow(WIN_NAME, 640, 480)

monitor = screeninfo.get_monitors()[0]
screen_w, screen_h = monitor.width, monitor.height

target_w, target_h = 640, 480

stopwatch_on = False
start_time = None
last_detected_labels = []


# -------------------------------------------------------------
# 5. MAIN LOOP
# -------------------------------------------------------------
while True:
    ret, frame = cap.read()
    if not ret:
        print("[ERROR] Failed to capture frame.")
        break

    frame = cv2.flip(frame, 1)

    if flip_vertical:
        frame = cv2.flip(frame, 0)

    height, width = frame.shape[:2]

    # Draw green (target) red zone
    cv2.rectangle(frame, (RED_ZONE["x1"], RED_ZONE["y1"]),
                  (RED_ZONE["x2"], RED_ZONE["y2"]), (0, 255, 0), 3)

    # Run YOLO
    results = model(frame, verbose=False)

    detections_in_zone = []
    current_labels = []
    detected_objects = []

    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            cls = int(box.cls[0])
            label = model.names[cls]
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            if conf < CONFIDENCE_THRESHOLD:
                continue

            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2

            inside_zone = (
                RED_ZONE["x1"] <= cx <= RED_ZONE["x2"] and
                RED_ZONE["y1"] <= cy <= RED_ZONE["y2"]
            )

            color = (0, 0, 255) if inside_zone else (0, 255, 255)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            cv2.putText(frame, f"{label} {conf:.2f}",
                        (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            cv2.circle(frame, (cx, cy), 4, color, -1)

            current_labels.append(label)
            detected_objects.append((label, conf))

            if inside_zone:
                detections_in_zone.append({
                    "name": label,
                    "confidence": round(conf, 2),
                    "timestamp": ts,
                    "coords": (x1, y1, x2, y2)
                })

    # Track labels
    last_detected_labels = current_labels.copy()

    object_in_zone = len(detections_in_zone) > 0

    # -------------------------------------------------------------
    # RED-ZONE TRIGGER → REQUEST MANUAL MODE
    # -------------------------------------------------------------
    if object_in_zone:
        if not alert_active:
            alert_active = True
            ts = datetime.now()

            print("[ALERT] Object entered the red zone!")

            if fc:
                print("[ACTION] Requesting MANUAL mode (AUTO off)")
                try:
                    changed = fc.set_mode("MANUAL")  # Rover MANUAL = pilot/RC control
                    if not changed:
                        print("[WARN] Pixhawk rejected MANUAL mode. "
                              "Possible reasons: RC mode switch overriding, prechecks, or vehicle state.")
                    else:
                        fc.print_telemetry()
                except Exception as e:
                    print(f"[ERROR] Failed to request MANUAL mode: {e}")

            # Save snapshot
            snap = os.path.join(PIC_DIR, f"redzone_{ts.strftime('%H%M%S')}.jpg")
            cv2.imwrite(snap, frame)
            print(f"[INFO] Snapshot saved: {snap}")

    else:
        if alert_active:
            print("[CLEARED] Red zone cleared.")
            alert_active = False

    # -------------------------------------------------------------
    # Draw top info bar
    # -------------------------------------------------------------
    cv2.rectangle(frame, (0, 0), (width, 25), (0, 0, 0), -1)
    cv2.putText(
        frame,
        f"Red Zone - {datetime.now().strftime('%H:%M:%S')} | q quit | s timer | p flip | a request AUTO",
        (10, 18),
        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
        (0, 255, 0), 1
    )

    # -------------------------------------------------------------
    # Window rendering (resize safe)
    # -------------------------------------------------------------
    _, _, win_w, win_h = cv2.getWindowImageRect(WIN_NAME)

    win_w = max(win_w, 1)
    win_h = max(win_h, 1)
    canvas = np.zeros((win_h, win_w, 3), dtype=np.uint8)

    scale = min(win_w / target_w, win_h / target_h)
    disp_w = max(1, int(target_w * scale))
    disp_h = max(1, int(target_h * scale))

    preview = cv2.resize(frame, (disp_w, disp_h), interpolation=cv2.INTER_NEAREST)

    x0 = (win_w - disp_w) // 2
    y0 = (win_h - disp_h) // 2
    canvas[y0:y0+disp_h, x0:x0+disp_w] = preview

    cv2.imshow(WIN_NAME, canvas)

    # -------------------------------------------------------------
    # KEY HANDLING
    # -------------------------------------------------------------
    key = cv2.waitKey(1) & 0xFF

    if key == ord('q'):
        break

    elif key == ord('p'):
        flip_vertical = not flip_vertical
        print("[INFO] Camera flipped:", flip_vertical)

    elif key == ord('a'):  # REQUEST AUTO MODE AGAIN
        if fc:
            print("[ACTION] Requesting AUTO mode (resume mission)")
            try:
                changed = fc.set_mode("AUTO")   # Rover AUTO = mission waypoints
                if not changed:
                    print("[WARN] Pixhawk rejected AUTO mode. "
                          "Check RC mode switch, mission state, or prechecks.")
                else:
                    fc.print_telemetry()
            except Exception as e:
                print(f"[ERROR] Failed to request AUTO mode: {e}")

    elif key == ord('s'):  # Start timer
        start_time = time.time()
        stopwatch_on = True
        print("[INFO] Timer started.")


# -------------------------------------------------------------
# CLEANUP
# -------------------------------------------------------------
if fc:
    try:
        # Optional: disarm before closing, if you want
        fc.check_arm_status()
        fc.close()
        print("[INFO] Pixhawk connection closed.")
    except Exception as e:
        print(f"[WARN] Error while closing Pixhawk connection: {e}")

cap.release()
cv2.destroyAllWindows()
