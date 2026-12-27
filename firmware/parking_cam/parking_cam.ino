// ESP32-CAM periodic camera. Takes one photo per interval and sends it to the laptop.
// It does not detect cars. The laptop does all image analysis.
//
// NOT YET COMPILED OR RUN ON A BOARD. See docs/bench.md before trusting it.
// Pins are for the AI Thinker ESP32-CAM only. Check the marking on your board.

#include <Arduino.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>
#include <esp_camera.h>
#include <mbedtls/md.h>
#include <sys/time.h>
#include <time.h>

#include "secrets.h"

const uint32_t INTERVAL_S = 300;                  // 5 minutes; use 600 for 10
const uint32_t RETRY_WAIT_S[] = {10, 30, 60};
const uint32_t CLOCK_CHECK_S = 3600;

Preferences store;
bool clockReady = false;
bool stopped = false;
uint32_t lastClockCheck = 0;
time_t nextShot = 0;

String hex(const uint8_t *data, size_t length) {
  String text;
  char pair[3];
  for (size_t i = 0; i < length; i++) {
    snprintf(pair, sizeof(pair), "%02x", data[i]);
    text += pair;
  }
  return text;
}

String sha256(const uint8_t *data, size_t length) {
  uint8_t out[32];
  mbedtls_md(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), data, length, out);
  return hex(out, sizeof(out));
}

String sign(const String &message) {
  uint8_t out[32];
  mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
                  (const uint8_t *)DEVICE_KEY, strlen(DEVICE_KEY),
                  (const uint8_t *)message.c_str(), message.length(), out);
  return hex(out, sizeof(out));
}

bool startCamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;
  c.ledc_timer = LEDC_TIMER_0;
  c.pin_pwdn = 32;
  c.pin_reset = -1;
  c.pin_xclk = 0;
  c.pin_sccb_sda = 26;
  c.pin_sccb_scl = 27;
  c.pin_d7 = 35;
  c.pin_d6 = 34;
  c.pin_d5 = 39;
  c.pin_d4 = 36;
  c.pin_d3 = 21;
  c.pin_d2 = 19;
  c.pin_d1 = 18;
  c.pin_d0 = 5;
  c.pin_vsync = 25;
  c.pin_href = 23;
  c.pin_pclk = 22;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size = FRAMESIZE_HD;  // 1280 x 720, same as the layout
  c.jpeg_quality = 12;
  c.fb_count = 1;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
  return psramFound() && esp_camera_init(&c) == ESP_OK;
}

bool connectWifi() {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(500);
  return WiFi.status() == WL_CONNECTED;
}

// Days since 1970 for a UTC date.
long daysFrom(int y, int m, int d) {
  y -= m <= 2;
  long era = y / 400;
  long yoe = y - era * 400;
  long doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  return era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468;
}

// Reads {"now":"2026-12-26T04:30:00Z"} from the laptop.
bool setClock() {
  HTTPClient http;
  http.begin(String(SERVER) + "/api/device/time");
  int status = http.GET();
  String body = status == 200 ? http.getString() : "";
  http.end();
  int at = body.indexOf("20");
  int y, mo, d, h, mi, s;
  if (at < 0 || sscanf(body.c_str() + at, "%d-%d-%dT%d:%d:%d", &y, &mo, &d, &h, &mi, &s) != 6) {
    return false;
  }
  timeval now = {(time_t)(daysFrom(y, mo, d) * 86400L + h * 3600L + mi * 60L + s), 0};
  settimeofday(&now, nullptr);
  lastClockCheck = millis();
  return true;
}

// Returns the HTTP status, or a negative number if the laptop did not answer.
int sendPhoto(camera_fb_t *photo, const String &seq, const String &taken) {
  String message = String(DEVICE_ID) + "\n" + seq + "\n" + taken + "\n" +
                   sha256(photo->buf, photo->len);
  HTTPClient http;
  http.setTimeout(10000);
  http.begin(String(SERVER) + "/api/device/stills");
  http.addHeader("Content-Type", "image/jpeg");
  http.addHeader("X-Device-Id", DEVICE_ID);
  http.addHeader("X-Seq", seq);
  http.addHeader("X-Captured-At", taken);
  http.addHeader("X-Signature", sign(message));
  int status = http.POST(photo->buf, photo->len);
  http.end();
  return status;
}

void takeAndSend() {
  camera_fb_t *old = esp_camera_fb_get();  // the first picture may be an old one
  if (old) esp_camera_fb_return(old);
  camera_fb_t *photo = esp_camera_fb_get();
  if (!photo) {
    Serial.println("Camera gave no picture");
    return;
  }
  time_t now = time(nullptr);
  char taken[25];
  strftime(taken, sizeof(taken), "%Y-%m-%dT%H:%M:%SZ", gmtime(&now));

  // Save the number before sending, so it is never used twice after a restart.
  uint32_t seq = store.getUInt("seq", 0) + 1;
  store.putUInt("seq", seq);

  for (int attempt = 0; attempt <= 3; attempt++) {
    if (attempt) delay(RETRY_WAIT_S[attempt - 1] * 1000);
    int status = connectWifi() ? sendPhoto(photo, String(seq), taken) : -1;
    Serial.printf("%s photo %u, %u bytes: %d\n", taken, seq, photo->len, status);
    if (status == 401 || status == 409) {
      stopped = true;  // wrong key or repeated number: a person must look
      Serial.println("Stopped. Check the key and the sequence number.");
    }
    if (status == 422) clockReady = false;
    if (status > 0 && status != 503) break;
  }
  esp_camera_fb_return(photo);
}

void setup() {
  Serial.begin(115200);
  store.begin("parking", false);
  if (!startCamera()) {
    Serial.println("Camera or PSRAM not found. Check the board type and the cable.");
    stopped = true;
  }
}

void loop() {
  if (stopped) {
    delay(1000);
    return;
  }
  if (!clockReady || millis() - lastClockCheck > CLOCK_CHECK_S * 1000UL) {
    clockReady = connectWifi() && setClock();
    if (!clockReady) {  // never send a photo with an unknown time
      delay(10000);
      return;
    }
  }
  time_t now = time(nullptr);
  if (nextShot == 0 || now > nextShot + (time_t)INTERVAL_S) {
    nextShot = (now / INTERVAL_S + 1) * INTERVAL_S;  // on the clock: :00, :05, :10
  }
  if (now >= nextShot) {
    nextShot += INTERVAL_S;
    takeAndSend();
  }
  delay(200);
}
