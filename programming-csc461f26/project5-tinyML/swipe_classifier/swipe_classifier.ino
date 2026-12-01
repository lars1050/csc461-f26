// swipe_classifier.ino -- Metro 328, photocells on A0 (left) and A1 (right).
// Runs a trained model on the board: every gesture is classified as
// LEFT, RIGHT or HOVER and printed in the Serial Monitor (9600 baud).
//
// The model comes from train/export.py, which writes model_tree.h and
// model_ann.h into this folder. Choose which one to run with USE_ANN below.
// Sampling, trigger and re-arm work exactly as in swipe_logger.ino, so the
// model sees windows just like the ones it was trained on.

// 0 = decision tree (model_tree.h), 1 = neural network (model_ann.h)
#define USE_ANN 0

// 1 = also print the 50 model inputs for each window (for debugging)
#define PRINT_INPUTS 0

#if USE_ANN
#include "model_ann.h"
#else
#include "model_tree.h"
#endif

// photocell pins
const uint8_t PIN_L = A0;
const uint8_t PIN_R = A1;

/*
WINDOW
1 second of data from each photocell. At 50 Hz, this is 50 samples per cell.
These settings must match swipe_logger.ino, or the model sees different data.

FEATURES (must match train/features.py)
For each sensor: shade = 1 - reading / baseline, averaged over pairs of
readings -> 25 values per sensor, one per 40 ms. 50 model inputs in total.
*/

// sampling settings. 50 Hz (20ms). 1 second (50 (N) samples).
const uint16_t PERIOD_MS = 20;
const uint8_t  N = 50;

// ring buffer saves 10 pre-samples prior to trigger and collects 40 samples after
const uint8_t  PRE   = 10;

// shaded = MAX(10% below normal light, cell reading 15 below normal)
const float    DROP_FRAC = 0.10;
const int      MIN_DROP  = 15;

const uint8_t  QUIET = 10;      // samples of normal light needed to re-arm (0.2 s)

// features: average PAIR readings -> N_STEPS values per sensor
const uint8_t  PAIR = 2;
const uint8_t  N_STEPS = N / PAIR;          // 25
const uint8_t  N_FEATURES = 2 * N_STEPS;    // 50

// ring buffer for left, right photocell. head is next write position
int bufL[N];
int bufR[N];
uint8_t head = 0;

// base line readings for normal lighting conditions
float baseL;
float baseR;

// recording status (no blocks or keep/drop here: every gesture is classified)
bool capturing = false;
bool armed = false;

uint8_t remaining = 0;      // samples left to record in the current window
uint8_t quiet = 0;          // readings of normal light in a row (to re-arm)
unsigned long nextSample;   // time the next reading is due

float x[N_FEATURES];        // model inputs for the current window


bool isDark(int v, float base) {
  // shadow detected if 10% drop OR MIN_DROP in current reading if 10% too small
  float need = base * DROP_FRAC;
  if (need < MIN_DROP) need = MIN_DROP;
  return (base - v) > need;
}

// Same steps as make_features() in train/features.py.
void makeFeatures() {
  // the logger saved baselines as whole numbers, so use them the same way here
  float bl = (int)baseL, br = (int)baseR;
  if (bl < 1) bl = 1;
  if (br < 1) br = 1;
  for (uint8_t s = 0; s < N_STEPS; s++) {
    uint8_t i = (head + s * PAIR) % N;          // oldest reading first
    uint8_t j = (i + 1) % N;
    x[s]           = 1.0f - (bufL[i] + bufL[j]) / (2.0f * bl);
    x[N_STEPS + s] = 1.0f - (bufR[i] + bufR[j]) / (2.0f * br);
  }
}

void classifyWindow() {
  makeFeatures();
  unsigned long t0 = micros();
  uint8_t k = predictClass(x);
  unsigned long us = micros() - t0;

  Serial.print(F("-> "));
  Serial.print(CLASS_NAMES[k]);
  Serial.print(F("   (" MODEL_NAME ", "));
  Serial.print(us);
  Serial.println(F(" us)"));

#if PRINT_INPUTS
  Serial.print(F("# inputs"));
  for (uint8_t i = 0; i < N_FEATURES; i++) { Serial.print(','); Serial.print(x[i], 3); }
  Serial.println();
#endif
}

void setup() {
  Serial.begin(9600);
  baseL = analogRead(PIN_L);
  baseR = analogRead(PIN_R);
  nextSample = millis();
  Serial.println(F("# swipe_classifier using the " MODEL_NAME));
  Serial.println(F("# make a gesture: swipe left, swipe right or hover"));
}

void loop() {
  unsigned long now = millis();

  // continue to next loop iteration
  if ((long)(now - nextSample) < 0) return;

  // ready for a sample
  nextSample += PERIOD_MS;
  if ((long)(now - nextSample) > 0)
    nextSample = now;   // don't race to catch up after a pause

  // get a sample
  int l = analogRead(PIN_L);
  int r = analogRead(PIN_R);
  bufL[head] = l;
  bufR[head] = r;
  head = (head + 1) % N;

  if (!capturing) {
    // haven't started a gesture yet. is there a shadow?
    bool dark = isDark(l, baseL) || isDark(r, baseR);

    if (!dark) {
      baseL += 0.02 * (l - baseL);  // update baselines only in normal light
      baseR += 0.02 * (r - baseR);
      if (++quiet >= QUIET) { quiet = QUIET; armed = true; }
    } else {
      quiet = 0;      // hand still there
    }

    // starting a gesture
    if (dark && armed) {
      capturing = true;
      armed = false;
      remaining = N - PRE;            // record the rest of the window
    }

  } else if (--remaining == 0) {
    // window complete: classify it, then wait for normal light before the next one
    capturing = false;
    classifyWindow();
    quiet = 0;
  }
}
