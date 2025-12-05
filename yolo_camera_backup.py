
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

# --- MAVLINK ---
from pymavlink import mavutil
from pixhawkcontroller import *

# To run mav proxy go to terminal and enter this:
# mavproxy.py


# -------------------------------------------------------------
# 1. PIC FOLDER
# -------------------------------------------------------------
PIC_DIR = "piccollection"
os.makedirs(PIC_DIR, exist_ok=True)

CONFIDENCE_THRESHOLD = 0.6
RED_ZONE = {"x1": 200, "y1": 150, "x2": 450, "y2": 350}

MODEL_PATH = "yolov8n.pt"

# -------------------------------------------------------------
# 2. CONNECT TO PIXHAWK VIA MAVLINK (SAFE + RELIABLE)
# -------------------------------------------------------------

def connect_pixhawk():
    possible_ports = ["/dev/ttyACM0", "/dev/ttyACM1", "/dev/ttyUSB0"]
    master = None

    for port in possible_ports:
        try:
            print(f"[INFO] Trying Pixhawk on {port}...")
            master = mavutil.mavlink_connection(port, baud=115200)
            master.wait_heartbeat(timeout=5)
            print(f"[INFO] Connected on {port}")
            return master
        except:
            pass

    print("[ERROR] Could not connect to Pixhawk on ANY port.")
    return None


def arm_pixhawk(master):
    try:
        
        master.arducopter_arm()  # works for ArduPilot vehicles, including Rover
        print("[INFO] Pixhawk armed.")
    except Exception as e:
        print(f"[ERROR] Failed to arm Pixhawk: {e}")


def set_mode(master, mode_name):
    try:
        mode_id = master.mode_mapping()[mode_name]
        master.mav.set_mode_send(
            master.target_system,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            mode_id
        )
        print(f"[MODE] Set to {mode_name}")
    except Exception as e:
        print(f"[ERROR] Failed to set mode {mode_name}: {e}")


# --- RC OVERRIDE HELPERS ---

def get_rc_mode_switch(master):
    """
    Reads the current PWM value from RC Channel 5 (flight-mode switch).
    This tells the script which mode the RC transmitter is commanding.
    Returns the raw PWM integer or None if unavailable.
    """
    try:
        msg = master.recv_match(type='RC_CHANNELS', blocking=False)
        if msg:
            return msg.chan6_raw
    except:
        pass
    return None


def rc_forcing_manual(pwm):
    """
    Returns True if the RC mode switch is currently forcing MANUAL mode.
    For most radios, PWM < 1400 = manual position.
    Used to ensure the script never overrides the pilot's manual control.
    """
    if pwm is None:
        return False
    return pwm > 1500


def print_pixhawk_connection_info(master, port_used):
    """
    Prints all useful connection details about the Pixhawk / ArduPilot system.
    """

    print("\n-------------------------------------------------------------")
    print("📡 PIXHAWK CONNECTION DETAILS")
    print("-------------------------------------------------------------")

    print(f"[INFO] Connected Port: {port_used}")
    print(f"[INFO] Baud Rate: {master.baud}")

    # HEARTBEAT info (vehicle type, autopilot type, system/component ID)
    hb = master.wait_heartbeat(timeout=5)
    print("\n[HEARTBEAT]")
    print(f"  System ID:       {hb.get_srcSystem()}")
    print(f"  Component ID:    {hb.get_srcComponent()}")

    # Vehicle type
    vehicle_type = mavutil.mavlink.enums['MAV_TYPE'][hb.type].name \
        if hb.type in mavutil.mavlink.enums['MAV_TYPE'] else "UNKNOWN"
    print(f"  Vehicle Type:    {vehicle_type}")

    # Autopilot type
    autopilot_type = mavutil.mavlink.enums['MAV_AUTOPILOT'][hb.autopilot].name \
        if hb.autopilot in mavutil.mavlink.enums['MAV_AUTOPILOT'] else "UNKNOWN"
    print(f"  Autopilot Type:  {autopilot_type}")

    # Flight modes available
    print("\n[AVAILABLE MODES]")
    try:
        for mode, mode_id in master.mode_mapping().items():
            print(f"  {mode:<10} → {mode_id}")
    except:
        print("  Unable to read flight mode mapping.")

    # Parameter count
    print("\n[PARAMETERS]")
    try:
        master.param_fetch_all()
        params = master.params
        print(f"  Total Parameters Loaded: {len(params)}")

        # Optional: print common rover parameters
        common = ["RTL_SPEED", "CRUISE_SPEED", "CRUISE_THROTTLE", "FLTMODE_CH"]
        for p in common:
            if p in params:
                print(f"  {p:<15} = {params[p]}")
    except:
        print("  Unable to fetch parameters.")

    # Link health
    print("\n[LINK STATUS]")
    print(f"  Link OK: {master.target_system is not None}")

    print("-------------------------------------------------------------\n")


print("-------------------------------------------------------------")
print("PIXHAWK:")

master = connect_pixhawk()

if master:
    arm_pixhawk(master)
    set_mode(master, "AUTO")   # starting mode
else:
    print("[WARNING] Continuing without Pixhawk control.")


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

print("[INFO] Press 'q' to quit | 's' start timer | 'p' flip | 'a' AUTO mode")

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

    # Draw green zone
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
    # RED-ZONE TRIGGER → FORCE MANUAL MODE (IF RC ALLOWS)
    # -------------------------------------------------------------
    if object_in_zone:
        if not alert_active:
            alert_active = True
            ts = datetime.now()

            print("[ALERT] Object entered the red zone!")

            if master:
                rc_pwm = get_rc_mode_switch(master)
                if rc_forcing_manual(rc_pwm):
                    # RC is already forcing MANUAL – do not try to change modes
                    print("[SAFETY] RC switch is in MANUAL → script will NOT change mode.")
                else:
                    print("[ACTION] Switching to MANUAL mode (AUTO off)")
                    set_mode(master, "MANUAL")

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
        f"Red Zone - {datetime.now().strftime('%H:%M:%S')} | q quit | s timer | p flip | a AUTO",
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

    elif key == ord('a'):  # RE-ENABLE AUTO MODE (IF RC ALLOWS)
        if master:
            rc_pwm = get_rc_mode_switch(master)
            if rc_forcing_manual(rc_pwm):
                print("[SAFETY] RC switch is forcing MANUAL → cannot switch to AUTO.")
            else:
                print("[ACTION] Switching to AUTO mode")
                set_mode(master, "AUTO")

    elif key == ord('s'):  # Start timer
        start_time = time.time()
        stopwatch_on = True
        print("[INFO] Timer started.")


# -------------------------------------------------------------
# CLEANUP
# -------------------------------------------------------------
if master:
    try:
        master.close()
        print("[INFO] Pixhawk connection closed.")
    except:
        pass

cap.release()
cv2.destroyAllWindows() 
