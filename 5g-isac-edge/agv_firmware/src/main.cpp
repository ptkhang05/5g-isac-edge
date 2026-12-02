#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include "motion_guard.h"

// Cấu hình Wi-Fi & Edge Server IP
#include "config_local.h"

// Chân điều khiển động cơ L298N & cảm biến siêu âm HC-SR04 (Fallback)
#define PIN_ENA 14
#define PIN_IN1 27
#define PIN_IN2 26
#define PIN_TRIG 5
#define PIN_ECHO 18

WebSocketsClient webSocket;
bool edgeConnected = false;
bool commandAllowsMotion = false;
unsigned long lastCommandMs = 0;

float readUltrasonicCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  long duration = pulseIn(PIN_ECHO, HIGH, 20000);
  return duration > 0 ? (duration * 0.034f / 2.0f) : -1.0f;
}

void setMotorState(bool moveForward) {
  if (moveForward) {
    digitalWrite(PIN_IN1, HIGH);
    digitalWrite(PIN_IN2, LOW);
    analogWrite(PIN_ENA, 180);
  } else {
    digitalWrite(PIN_IN1, LOW);
    digitalWrite(PIN_IN2, LOW);
    analogWrite(PIN_ENA, 0);
  }
}

void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
  if (type == WStype_CONNECTED || type == WStype_DISCONNECTED) {
    edgeConnected = type == WStype_CONNECTED;
    commandAllowsMotion = false;
    setMotorState(false);
    return;
  }
  if (type == WStype_TEXT) {
    JsonDocument doc;
    commandAllowsMotion = false;
    if (deserializeJson(doc, payload, length) == DeserializationError::Ok) {
      const char* status = doc["status"] | "EMERGENCY_STOP";
      const char* cmd = doc["cmd"] | "EMERGENCY_STOP";
      commandAllowsMotion = strcmp(cmd, "PATH_UPDATE") == 0
          && (strcmp(status, "MOVING") == 0 || strcmp(status, "REROUTING") == 0)
          && doc["path"].is<JsonArray>() && doc["path"].size() > 1;
      lastCommandMs = millis();
    }
    if (!commandAllowsMotion) {
      setMotorState(false);
      Serial.println("[CONTROL] Motion stopped.");
    }
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_ENA, OUTPUT);
  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  setMotorState(false);

  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\n[AGV] WiFi Connected.");

  String path = String("/ws/agv/") + AGV_ID;
  webSocket.begin(EDGE_HOST, EDGE_PORT, path.c_str());
  webSocket.onEvent(onWebSocketEvent);
  webSocket.setReconnectInterval(2000);
}

void loop() {
  webSocket.loop();
  float distCm = readUltrasonicCm();
  // A dropped connection, expired command, invalid sonar or close object stops.
  setMotorState(motion_guard::may_move(edgeConnected, commandAllowsMotion,
                                     millis() - lastCommandMs, distCm));
  delay(50);
}
