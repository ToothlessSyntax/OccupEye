// p10_display.ino
// Receives the occupancy count from the Raspberry Pi over USB serial ("42\n")
// and shows it on a 32x16 P10 HUB12 LED panel.
//
// Library: DMD2  (Arduino IDE -> Tools -> Manage Libraries -> search "DMD2")
//
// Wiring (Arduino Uno -> P10 HUB12 input connector):
//   D11 (MOSI) -> R  (data)
//   D13 (SCK)  -> CLK
//   D8         -> SCLK / LAT (latch)
//   D9         -> OE  (nOE)
//   D6         -> A
//   D7         -> B
//   GND        -> GND   (share ground with the panel's 5V supply)
// Power the panel from its own 5V supply (2-4 A per panel), NOT from the Arduino.

#include <SPI.h>
#include <DMD2.h>
#include <fonts/SystemFont5x7.h>

#define PANELS_WIDE 1
#define PANELS_HIGH 1

// Hardware-SPI driver. Arguments after the panel count: nOE, A, B, SCLK.
SPIDMD dmd(PANELS_WIDE, PANELS_HIGH, 9, 6, 7, 8);

const unsigned long TIMEOUT_MS = 10000;   // show "--" if the Pi goes quiet
String line = "";
int occupancy = 0;
unsigned long lastRx = 0;
int lastShown = -2;

void showText(const char *top, const char *bottom) {
  dmd.clearScreen();
  dmd.drawString(2, 0, top);
  // centre the bottom text on the 32-pixel panel (6 px per character)
  int len = strlen(bottom);
  int x = (32 - len * 6) / 2;
  if (x < 0) x = 0;
  dmd.drawString(x, 8, bottom);
}

void setup() {
  Serial.begin(9600);
  dmd.setBrightness(120);          // 0-255
  dmd.selectFont(SystemFont5x7);
  dmd.begin();
  showText("MESS", "...");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line.trim();
      if (line.length() > 0) {
        occupancy = line.toInt();
        lastRx = millis();
      }
      line = "";
    } else if (line.length() < 8) {
      line += c;
    }
  }

  int toShow = (lastRx != 0 && millis() - lastRx < TIMEOUT_MS) ? occupancy : -1;
  if (toShow != lastShown) {            // only redraw when something changed
    lastShown = toShow;
    if (toShow < 0) {
      showText("MESS", "--");
    } else {
      char buf[8];
      itoa(toShow, buf, 10);
      showText("MESS", buf);
    }
  }
}
