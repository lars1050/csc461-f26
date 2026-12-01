// sensor_test.ino -- check the photocells and that L and R are wired the right way round.
// Open Tools > Serial Monitor at 9600 baud and follow the prompts:
//   1. keep your hands away while it reads normal light
//   2. cover the sensor marked L, then uncover it
//   3. cover the sensor marked R, then uncover it
// It then prints PASS or what is wrong. After the check it keeps printing readings,
// so you can also watch them in Tools > Serial Plotter (close the Monitor first).
// Press the board's RESET button to run the check again.

const uint8_t PIN_L = A0;   // must match swipe_logger.ino
const uint8_t PIN_R = A1;
const int MIN_LIGHT = 50;  // normal light should read at least this much

int baseL, baseR;

int avgRead(uint8_t pin) {
  long sum = 0;
  for (int i = 0; i < 20; i++) { sum += analogRead(pin); delay(10); }
  return sum / 20;
}

bool darkened(int now, int base) { return now < base * 0.7; }   // 30% darker than normal

// Ask the user to cover one sensor; return 'L', 'R' or 'B' (both) for what went dark.
char waitForCover(const __FlashStringHelper *name) {
  Serial.print(F("Cover the sensor marked ")); Serial.print(name);
  Serial.println(F(" with your finger..."));
  unsigned long lastPrompt = millis();
  while (true) {
    int l = analogRead(PIN_L), r = analogRead(PIN_R);
    bool dl = darkened(l, baseL), dr = darkened(r, baseR);
    if (dl || dr) {
      delay(300);                                   // let the reading settle
      l = analogRead(PIN_L); r = analogRead(PIN_R);
      dl = darkened(l, baseL); dr = darkened(r, baseR);
      char seen = (dl && dr) ? 'B' : (dl ? 'L' : 'R');
      Serial.print(F("   dark: L=")); Serial.print(l); Serial.print(F(" R=")); Serial.println(r);
      Serial.println(F("   Now uncover it."));
      while (darkened(analogRead(PIN_L), baseL) || darkened(analogRead(PIN_R), baseR)) delay(50);
      delay(500);
      return seen;
    }
    if (millis() - lastPrompt > 5000) {             // nothing yet: remind them
      Serial.print(F("   still waiting... (L=")); Serial.print(l);
      Serial.print(F(" R=")); Serial.print(r); Serial.println(F(")"));
      lastPrompt = millis();
    }
    delay(50);
  }
}

void setup() {
  Serial.begin(9600);
  delay(500);
  Serial.println(F("# sensor_test"));
  Serial.println(F("Keep your hands away from the sensors..."));
  delay(1500);
  baseL = avgRead(PIN_L);
  baseR = avgRead(PIN_R);
  Serial.print(F("Normal light: L=")); Serial.print(baseL);
  Serial.print(F(" R=")); Serial.println(baseR);

  bool ok = true;
  if (baseL < MIN_LIGHT || baseR < MIN_LIGHT) {
    Serial.println(F("PROBLEM: a sensor reads very low in normal light."));
    Serial.println(F("   Check its wiring, or add a little light to the station."));
    ok = false;
  }

  if (ok) {
    char first = waitForCover(F("L"));
    char second = waitForCover(F("R"));
    if (first == 'L' && second == 'R') {
      Serial.println(F("PASS: both sensors work and L/R are the right way round."));
    } else if (first == 'R' && second == 'L') {
      Serial.println(F("PROBLEM: L and R are SWAPPED. Swap the wires on A0 and A1,"));
      Serial.println(F("   or the L/R labels on the rig, then press RESET to test again."));
      ok = false;
    } else {
      Serial.println(F("PROBLEM: covering one sensor did not darken only that sensor."));
      Serial.println(F("   Check that the sensors are not touching or shading each other,"));
      Serial.println(F("   then press RESET to test again."));
      ok = false;
    }
  }
  if (!ok) Serial.println(F("Tell the instructor before recording at this station."));
  Serial.println(F("Live readings follow (Serial Plotter shows them as lines):"));
  delay(1000);
}

void loop() {
  Serial.print(F("L:")); Serial.print(analogRead(PIN_L));
  Serial.print(F(" R:")); Serial.println(analogRead(PIN_R));
  delay(500);
}
