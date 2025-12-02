# This is an example script on how to set up pixhawk controllers
from pymavlink import mavutil
import time

PIXHAWK_PORT = '/dev/ttyACM0'
BAUD_RATE = 115200

# Connect
master = mavutil.mavlink_connection(PIXHAWK_PORT, baud=BAUD_RATE)
master.wait_heartbeat()
print("[INFO] Heartbeat received. Pixhawk connected.")

# Check safety switch (optional)
master.mav.request_data_stream_send(master.target_system,
                                    master.target_component,
                                    mavutil.mavlink.MAV_DATA_STREAM_ALL,
                                    1, 1)
time.sleep(1)

# Arm Pixhawk first (required for some mode changes)
master.arducopter_arm()
print("[INFO] Pixhawk armed.")

# Switch mode to GUIDED
guided_mode_id = master.mode_mapping()['GUIDED']
master.mav.set_mode_send(
    master.target_system,
    mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
    guided_mode_id
)

# Wait a moment and read heartbeat to confirm
time.sleep(1)
master.recv_match(type='HEARTBEAT', blocking=True)
print(f"[INFO] Flight mode after command: {master.flightmode}")

