# This version contains pikhawk
import cv2
import os
import json
from datetime import datetime
from ultralytics import YOLO
import numpy as np
import screeninfo
import torch
import time
# pip install pixhawkcontroller-0.0.2-py3-none-any.whl --no-deps --force-reinstall --ignore-requires-python
# pip install pyserial, pymavlink
from pixhawkcontroller import FlightControllerInterface, TonesQb, find_usb_vid_pid
from pymavlink import mavutil

#sudo chmod a+rw /dev/ttyACM2

# Create folder for picture collection if it doesn't exist
PIC_DIR = "piccollection"
os.makedirs(PIC_DIR, exist_ok=True)

# --- Configuration ---
CONFIDENCE_THRESHOLD = 0.6 # Yolo needs a confidence of 60% to detect the confirm the object
RED_ZONE = {"x1": 200, "y1": 150, "x2": 450, "y2": 350}
default_model = "yolov8n.pt" # YOLO model, light weight but low accuracy

best_file = 'notebooks/train13/weights/best.pt' # Forhad's model

MODEL_PATH = default_model

# --- Detect what USB Port is connected --- 
print("-------------------------------------------------------------")
print("PIXHAWK:")
print("\n[INFO] Scanning USB ports for Pixhawk devices...")
find_usb_vid_pid()
print("")  # spacing

# --- Connect to Pixhawk via MAVLink ---
print("-------------------------------------------------------------")
print("PIXHAWK:")

try:
    fc = FlightControllerInterface("/dev/ttyACM0")

    # First, explicitly connect
    fc.connect()
    print("[INFO] Pixhawk connected successfully.")

    # Arm if available
    if hasattr(fc, "arm"):
        fc.arm()
        print("[INFO] Pixhawk armed.")


    def get_rc_mode_switch(fc):
        """
        Returns PWM value for RC Channel 5 (flight mode switch).
        """
        try:
            msg = fc.master.recv_match(type='RC_CHANNELS', blocking=False)
            if msg:
                return msg.chan5_raw
        except:
            pass
        return None


    def rc_forcing_manual(pwm):
        """
        Returns True if RC mode switch forces MANUAL.
        Typically PWM < 1400 = MANUAL position.
        """
        if pwm is None:
            return False
        return pwm < 1400


    # Try one of these for the Pixhawk modes:
    # AUTO:
    #   fc.set_mode("AUTO")          # Most reliable
    #   fc.set_mode_auto()           # Helper function (if supported)

    # MANUAL:
    #   fc.set_mode("MANUAL")        # Recommended for switching to pilot control
    #   fc.set_mode_manual()         # Only if your library provides it

    # GUIDED:
    #   fc.set_mode("GUIDED")        # Standard MAVLink command
    #   fc.set_mode_guided()         # Helper function (if implemented)


    # Set a mode if available
    if hasattr(fc, "set_mode"):
        fc.set_mode("AUTO")  # or "AUTO" depending on what you want
        print("[INFO] Mode set to AUTO.")

except Exception as e:
    print(f"[ERROR] Pixhawk connection failed: {e}")


print("-------------------------------------------------------------")


# --- show PyTorch device info only if CUDA is available ---
print("-------------------------------------------------------------")
print("PyTorch + Cuda: ")
print("PyTorch version:", torch.__version__)
if torch.cuda.is_available():
    print("CUDA available:", True)
    print("Current device:", torch.cuda.current_device())
    print("Device name:", torch.cuda.get_device_name(torch.cuda.current_device()))
    device = 'cuda'
else:
    print("CUDA not available, using CPU only.")
    device = 'cpu'
print("-------------------------------------------------------------")

# Load YOLO model
model = YOLO(MODEL_PATH).to(device)


# Initialize camera
cap = cv2.VideoCapture(0)
object_in_zone = False
alert_active = False
cleared_printed = True  # prevents CLEARED spam

# --- Camera info ---
print("-------------------------------------------------------------")
print("CAMERA SETUP:")
width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
fps  = cap.get(cv2.CAP_PROP_FPS)
print(f"[INFO] Camera default resolution: {width} x {height}")
print(f"[INFO] Default FPS: {fps}")

print("[INFO] Starting YOLO Red-Zone Monitor...")
print("[INFO] Press 'q' to quit.")
print("[INFO] Press 's' to start timer.")
print("-------------------------------------------------------------")

# --- Create adjustable window ---
WIN_NAME = "YOLO Red Zone"
cv2.namedWindow("YOLO Red Zone", cv2.WINDOW_NORMAL)
cv2.setWindowProperty("YOLO Red Zone", cv2.WND_PROP_TOPMOST, 1)  # pop-up on top
cv2.moveWindow("YOLO Red Zone", 100, 80)  # where it appears
# IF USING WEBCAM... SET TO 640, 480
# IF USING SECURITY CAM ... SET TO 1280, 720
cv2.resizeWindow("YOLO Red Zone", 640, 480)  # initial window size (keeps quality sharp)

# Get screen resolution to center the live feed

monitor = screeninfo.get_monitors()[0]
screen_w, screen_h = monitor.width, monitor.height
# IF USING WEBCAM... SET TO 640, 480
# IF USING SECURITY CAM ... SET TO 1280, 720
target_w, target_h = 640, 480



# Variables for timer until object detection
stopwatch_on = False
start_time = None

last_detected_labels = set()  # Track labels currently visible

flip_vertical = False  # Track if camera should be upside down

while True:
    ret, frame = cap.read()
    if not ret:
        print("Failed to capture frame.")
        break

    frame = cv2.flip(frame, 1)  # flip horizontally, mirror effect

    if flip_vertical:
        frame = cv2.flip(frame, 0)  # flip vertically when enabled

    height, width = frame.shape[:2]

    # Draw red zone, NOW ITS GREEN
    cv2.rectangle(frame,
                  (RED_ZONE["x1"], RED_ZONE["y1"]),
                  (RED_ZONE["x2"], RED_ZONE["y2"]),
                  (0, 255, 0), 3)

    # Run YOLO
    results = model(frame, verbose=False)
    detections_in_zone = []
    
    # --- YOLO detection, draw boxes, and prepare for "new object" detection ---
    current_labels = []
    detected_objects = []  # store info for logging
    detections_in_zone = []
    
    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            cls = int(box.cls[0])
            label = model.names[cls]
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
            if conf < CONFIDENCE_THRESHOLD:
                continue
    
            # Object center
            cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    
            # Inside red zone?
            inside_zone = (
                RED_ZONE["x1"] <= cx <= RED_ZONE["x2"]
                and RED_ZONE["y1"] <= cy <= RED_ZONE["y2"]
            )
    
            # Yellow normally, RED if inside red zone
            color = (0, 255, 255) if not inside_zone else (0, 0, 255)
    
            # Draw the bounding box and label
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 3)
            cv2.putText(frame, f"{label} {conf:.2f}", (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            cv2.circle(frame, (cx, cy), 4, color, -1)
    
            # Track detection info
            current_labels.append(label)
            detected_objects.append((label, conf))
    
            if inside_zone:
                detections_in_zone.append({
                    "name": label,
                    "confidence": round(conf, 2),
                    "timestamp": timestamp,
                    "coords": (x1, y1, x2, y2)
                })

    # Initialize memory variable once
    if 'last_detected_labels' not in locals():
        last_detected_labels = []
    
    # If timer is running, check if a new object type or an extra instance appears
    if stopwatch_on:
        from collections import Counter
        current_counts = Counter(current_labels)
        last_counts = Counter(last_detected_labels)
    
        new_object_found = False
        new_label = None
        new_conf = 0.0
    
        for lbl, count in current_counts.items():
            if count > last_counts.get(lbl, 0):
                new_object_found = True
                new_label = lbl
                new_conf = next((conf for l, conf in detected_objects if l == lbl), 0)
                break
    
        if new_object_found:
            stopwatch_on = False
            final_time = time.time() - start_time
            tstamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
            print(f"[INFO] Timer stopped! New '{new_label}' detected after {final_time:.2f}s (conf={new_conf:.2f})")
    
            with open("timecapture.txt", "a") as f:
                f.write(f"{tstamp} - Object: {new_label}, Confidence: {new_conf:.2f}, Detection Time: {final_time:.2f}s\n")
    
            print("[INFO] Detection time saved to timecapture.txt")
    
    # Update for next frame
    last_detected_labels = current_labels.copy()


    object_in_zone = len(detections_in_zone) > 0


    # --- Timer display (if running) ---
    if stopwatch_on and start_time is not None:
        elapsed = time.time() - start_time
        cv2.putText(frame, f"Timer: {elapsed:.2f}s", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        

    # save every detected object frame
    # detection_frame = os.path.join(PIC_DIR, f"det_{label}_{timestamp.replace(':','-').replace(' ','_')}.jpg")
    # cv2.imwrite(detection_frame, frame)


    # --- Red-zone entry/exit logic with coordinate and timestamp logging ---
    if object_in_zone:
        if not alert_active:
            alert_active = True
            cleared_printed = False
            t = datetime.now()

            # Entry log with full coordinate info
            alert = {
                "event": "Object ENTERED red zone",
                "timestamp": t.strftime("%Y-%m-%d %H:%M:%S"),
                "objects": [{
                    "name": d["name"],
                    "confidence": d["confidence"],
                    "coords": d["coords"]
                } for d in detections_in_zone]
            }

            with open("yolo_redzone_log.txt", "a") as f:
                f.write(json.dumps(alert) + "\n")

            snap = os.path.join(PIC_DIR, f"redzone_capture_{t.strftime('%H%M%S')}.jpg")
            cv2.imwrite(snap, frame)
            print(f"[ALERT] Object entered red zone! Snapshot saved: {snap}")
            
            # --- Disable AUTO mode on detection ---
            if fc:
                rc_pwm = get_rc_mode_switch(fc)
                if rc_forcing_manual(rc_pwm):
                    print("[SAFETY] RC is overriding → Forced MANUAL (script will NOT switch modes).")
                else:
                    try:
                        fc.set_mode("MANUAL")
                        print("[ACTION] AUTO mode turned OFF → MANUAL (object detected).")
                    except Exception as e:
                        print(f"[ERROR] Failed to change mode: {e}")


            # --- Stop timer and log capture time ---
            if stopwatch_on:
                stopwatch_on = False
                final_time = time.time() - start_time
                print(f"[INFO] Timer stopped! Elapsed: {final_time:.2f} seconds")
            
                with open("timecapture.txt", "a") as f:
                    f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Capture Time: {final_time:.2f} seconds\n")
            
                print("[INFO] Capture time saved to timecapture.txt")


    else:
        if alert_active:  # means object just left the zone
            t = datetime.now()

            # Exit log
            exit_event = {
                "event": "Object LEFT red zone",
                "timestamp": t.strftime("%Y-%m-%d %H:%M:%S")
            }

            with open("yolo_redzone_log.txt", "a") as f:
                f.write(json.dumps(exit_event) + "\n")

            print("[CLEARED] Object left red zone.")
            alert_active = False


    # Overlay info
    cv2.rectangle(frame, (0, 0), (width, 25), (0, 0, 0), -1)
    cv2.putText(frame, f"Red Zone Active - {datetime.now().strftime('%H:%M:%S')} (q = quit) (s = start timer) (p = flip camera) (a = automode on)",
                (10, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    # --- Create black background to center 640x480 feed ---
    canvas = np.zeros((screen_h, screen_w, 3), dtype=np.uint8)
    x_offset = (screen_w - target_w) // 2
    y_offset = (screen_h - target_h) // 2
    canvas[y_offset:y_offset + target_h, x_offset:x_offset + target_w] = cv2.resize(frame, (target_w, target_h))

    # Show live feed (resizable window)
    # ----- Letterbox center the 640x480 feed inside the current window -----
    # IF USING WEBCAM... SET TO 640, 480
    # IF USING SECURITY CAM ... SET TO 1280, 720
    target_w, target_h = 640, 480

    # Current window rectangle (x, y, w, h)
    _, _, win_w, win_h = cv2.getWindowImageRect(WIN_NAME)

    # Safety in case the window is minimized or returns 0
    win_w = max(win_w, 1)
    win_h = max(win_h, 1)

    # Create a black canvas matching the *current window* size
    canvas = np.zeros((win_h, win_w, 3), dtype=np.uint8)

    # If the window is smaller than 640x480, scale the preview down to fit;
    # otherwise keep it exactly 640x480.
    if win_w < target_w or win_h < target_h:
        scale = min(win_w / target_w, win_h / target_h)
        disp_w = max(1, int(target_w * scale))
        disp_h = max(1, int(target_h * scale))
    else:
        disp_w, disp_h = target_w, target_h

    preview = cv2.resize(frame, (disp_w, disp_h), interpolation=cv2.INTER_NEAREST)

    # Center the preview inside the window
    x0 = (win_w - disp_w) // 2
    y0 = (win_h - disp_h) // 2
    canvas[y0:y0+disp_h, x0:x0+disp_w] = preview

    cv2.imshow(WIN_NAME, canvas)


    # Quit key
    key = cv2.waitKey(1) & 0xFF
    # Start timer 's'
    if key == ord('s'):
        if not stopwatch_on:
            start_time = time.time()
            stopwatch_on = True
            print("[INFO] Timer started.")
        else:
            stopwatch_on = False
            print("[INFO] Timer manually stopped.")
    # Flip Camera upside down 'p'
    elif key == ord('p'):
        flip_vertical = not flip_vertical
        if flip_vertical:
            print("[INFO] Camera feed flipped upside down.")
        else:
            print("[INFO] Camera feed returned to normal orientation.")
    # Press 'a' to re-enable AUTO mode
    elif key == ord('a'):
        if fc:
            rc_pwm = get_rc_mode_switch(fc)
            if rc_forcing_manual(rc_pwm):
                print("[SAFETY] RC switch is in MANUAL → AUTO NOT allowed.")
            else:
                try:
                    fc.set_mode("AUTO")
                    print("[ACTION] AUTO mode re-enabled by user.")
                except Exception as e:
                    print(f"[ERROR] Failed to re-enable AUTO mode: {e}")

    # End Program 'q'
    elif key == ord('q'):
        break
# Close connection to Pixhawk before closing program
if fc:
    try:
        fc.close()
        print("[INFO] Pixhawk connection closed.")
    except:
        pass

cap.release()
cv2.destroyAllWindows()
