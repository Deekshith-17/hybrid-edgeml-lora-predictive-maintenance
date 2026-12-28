# Hybrid Edge-ML Fleet Telemetry (Cloud-Ready & Hardware-Only Edition)

## 1. Deploy to Render (24/7 Cloud Hosting Without Laptop Running)
1. Upload this folder to a free GitHub repository.
2. Sign up at https://render.com -> New -> Web Service -> Connect your GitHub repo.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
5. Open your Render HTTPS URL on any phone or laptop!

## 2. Default Logins
- **Administrator:** `deekshith` / `admin123`
- **Engineers:** `swapnil`, `manjunath`, `rohit`, `akshat` / `team123`
- **Viewer (Read-Only):** `judge` / `view123`

## 3. Hardware Connection (Laptop-Free Mode)
- Flash `hardware_bridge/esp8266_cloud_gateway.ino` onto your ESP8266 NodeMCU with your hotspot credentials and Render URL.
- Connect Arduino Uno TX -> ESP8266 RX (via 1k/2k divider) so the ESP8266 pushes live sensor data directly to your Render cloud dashboard without needing your laptop!
