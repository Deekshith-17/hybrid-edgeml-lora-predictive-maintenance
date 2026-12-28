import sys
import json
import time
import serial
import requests

SERVER_URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ARDUINO_PORT = sys.argv[2] if len(sys.argv) > 2 else "COM3"
LORA_PORT = sys.argv[3] if len(sys.argv) > 3 else ""

print(f"Target Cloud/Local Server: {SERVER_URL}")
print(f"Listening for Arduino Uno on {ARDUINO_PORT}...")

ser_uno = serial.Serial(ARDUINO_PORT, 115200, timeout=1)
ser_lora = serial.Serial(LORA_PORT, 115200, timeout=0.1) if LORA_PORT else None

while True:
    try:
        line = ser_uno.readline().decode(errors="ignore").strip()
        if line.startswith("{"):
            pkt = json.loads(line)
            requests.post(f"{SERVER_URL}/api/telemetry", json=pkt, timeout=2)

        if ser_lora:
            l_line = ser_lora.readline().decode(errors="ignore").strip()
            if "ALERT RECEIVED:" in l_line:
                json_part = l_line.split("ALERT RECEIVED:", 1)[1].split("|")[0].strip()
                alert_pkt = json.loads(json_part)
                requests.post(f"{SERVER_URL}/api/lora_alert", json=alert_pkt, timeout=2)
    except Exception as e:
        time.sleep(0.2)
