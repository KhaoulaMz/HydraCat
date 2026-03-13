import random
from datetime import datetime

class BESSMonitoringSystem:
    def __init__(self):
        # -----------------------------
        # Start and destination positions
        # -----------------------------
        self.start_lat = 37.7749
        self.start_lon = -122.4194

        self.dest_lat = 37.7790
        self.dest_lon = -122.4140

        # -----------------------------
        # Current position
        # -----------------------------
        self.latitude = self.start_lat
        self.longitude = self.start_lon

        # -----------------------------
        # Mission timing (minutes)
        # -----------------------------
        self.battery_minutes = 120
        self.mission_minutes = 90

        self.robot_state = "moving"  # moving | stopped | returning

    def get_live_data(self):

        # -----------------------------
        # Simulate movement
        # -----------------------------
        
        step = 0.00005

        if self.robot_state == "moving":
            if self.latitude < self.dest_lat:
                self.latitude += step
            if self.longitude < self.dest_lon:
                self.longitude += step

        elif self.robot_state == "returning":
            if self.latitude > self.start_lat:
                self.latitude -= step
            if self.longitude > self.start_lon:
                self.longitude -= step

        # if stopped → do nothing

        # -----------------------------
        # Simulate battery drain
        # -----------------------------
        self.battery_minutes = max(self.battery_minutes - 0.1, 0)
        self.mission_minutes = max(self.mission_minutes - 0.1, 0)

        mission_possible = self.battery_minutes > self.mission_minutes

        # -----------------------------
        # Simulate 3 batteries (FULL SIGNALS)
        # -----------------------------
        batteries = {
            "left": {
                "voltage": round(random.uniform(47, 52), 2),
                "current": round(random.uniform(4, 15), 2),
                "temperature": round(random.uniform(24, 35), 2),
                "soc": round(random.uniform(60, 95), 1),
                "soh": round(random.uniform(80, 100), 1),
                "soe": round(random.uniform(55, 90), 1)
            },
            "right": {
                "voltage": round(random.uniform(46, 51), 2),
                "current": round(random.uniform(5, 18), 2),
                "temperature": round(random.uniform(26, 38), 2),
                "soc": round(random.uniform(50, 90), 1),
                "soh": round(random.uniform(75, 100), 1),
                "soe": round(random.uniform(45, 85), 1)
            },
            "control": {
                "voltage": round(random.uniform(48, 54), 2),
                "current": round(random.uniform(6, 20), 2),
                "temperature": round(random.uniform(25, 40), 2),
                "soc": round(random.uniform(70, 98), 1),
                "soh": round(random.uniform(85, 100), 1),
                "soe": round(random.uniform(65, 95), 1)
            }
        }

        # -----------------------------
        # Return structured data
        # -----------------------------
        return {
            "timestamp": datetime.now().strftime("%H:%M:%S"),

            # Overall signals (control battery reference)
            "voltage": batteries["control"]["voltage"],
            "current": batteries["control"]["current"],
            "temperature": batteries["control"]["temperature"],
            "soc": batteries["control"]["soc"],
            "soh": batteries["control"]["soh"],

            # Position
            "latitude": self.latitude,
            "longitude": self.longitude,
            "start_lat": self.start_lat,
            "start_lon": self.start_lon,
            "dest_lat": self.dest_lat,
            "dest_lon": self.dest_lon,

            # Mission logic
            "battery_time": round(self.battery_minutes, 1),
            "mission_time": round(self.mission_minutes, 1),
            "mission_possible": mission_possible,
            # robot state
            "robot_state": self.robot_state,
            # All batteries
            "batteries": batteries
        }
    
    def set_robot_state(self, command):

        if command == "stop":
            self.robot_state = "stopped"

        elif command == "return":
            self.robot_state = "returning"

        elif command == "continue":
            self.robot_state = "moving"

        return {"status": "ok", "state": self.robot_state}