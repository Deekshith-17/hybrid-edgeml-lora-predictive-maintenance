#include <ESP8266WiFi.h>
#include <ESP8266HTTPClient.h>
#include <WiFiClientSecure.h>
#include <SPI.h>
#include <Wire.h>
#include <LoRa.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

// 1. Set your Mobile Hotspot / Wi-Fi credentials
const char* WIFI_SSID = "YOUR_HOTSPOT_NAME";
const char* WIFI_PASS = "YOUR_HOTSPOT_PASSWORD";

// 2. Paste your Render Cloud URL here (e.g., "https://fleet-guard-ml.onrender.com")
String CLOUD_URL = "https://your-app-name.onrender.com";

Adafruit_SSD1306 display(128, 64, &Wire, -1);
const int BUZZER = D4;
bool sirenActive = false;

void postJson(String endpoint, String payload) {
  if (WiFi.status() != WL_CONNECTED) return;
  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;
  http.begin(client, CLOUD_URL + endpoint);
  http.addHeader("Content-Type", "application/json");
  http.POST(payload);
  http.end();
}

void setup() {
  Serial.begin(115200);
  pinMode(BUZZER, OUTPUT);
  Wire.begin(D2, D3);

  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  display.clearDisplay();
  display.setTextColor(WHITE);
  display.setCursor(0, 0);
  display.println("LORA + CLOUD GATEWAY");
  display.println("Connecting WiFi...");
  display.display();

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 10000) {
    delay(300);
  }

  LoRa.setPins(D8, D0, D1);
  if (!LoRa.begin(868E6)) {
    display.println("LoRa Init Failed!");
    display.display();
    while (1);
  }

  display.clearDisplay();
  display.setCursor(0, 0);
  display.println("LORA PAGER ONLINE");
  display.println(WiFi.status() == WL_CONNECTED ? "Cloud Link: READY" : "Mode: OFF-GRID LORA");
  display.display();
}

void loop() {
  // Path A: Forward live sensor JSON from Arduino Serial directly to Render Cloud (No Laptop Needed!)
  if (Serial.available()) {
    String line = Serial.readStringUntil('\n');
    line.trim();
    if (line.startsWith("{")) {
      postJson("/api/telemetry", line);
    }
  }

  // Path B: Off-Grid LoRa Emergency Siren + Cloud Alert Sync
  int packetSize = LoRa.parsePacket();
  if (packetSize) {
    String msg = "";
    while (LoRa.available()) msg += (char)LoRa.read();
    int rssi = LoRa.packetRssi();

    display.clearDisplay();
    display.setCursor(0, 0);
    display.println("!! EMERGENCY SIREN !!");
    display.println(msg);
    display.print("RSSI: "); display.print(rssi); display.println(" dBm");
    display.display();

    sirenActive = true;
    postJson("/api/lora_alert", msg);
  }

  // Continuous Emergency Siren (works 100% WITHOUT internet; press FLASH button to silence)
  if (sirenActive) {
    digitalWrite(BUZZER, HIGH); delay(250);
    digitalWrite(BUZZER, LOW);  delay(150);
    if (digitalRead(0) == LOW) {
      sirenActive = false;
      digitalWrite(BUZZER, LOW);
    }
  }
}
