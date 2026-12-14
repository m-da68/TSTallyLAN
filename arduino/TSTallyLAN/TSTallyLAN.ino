// D2..D5: Program cameras 1..4; D6..D9: Preview cameras 1..4.
// INPUT (not INPUT_PULLUP): electrical interface must be verified separately.
const byte programPins[] = {2, 3, 4, 5};
const byte previewPins[] = {6, 7, 8, 9};

void setup() {
  for (byte i = 0; i < 4; ++i) {
    pinMode(programPins[i], INPUT);
    pinMode(previewPins[i], INPUT);
  }
  Serial.begin(115200);
}

void loop() {
  // A complete snapshot every 100 ms, even if nothing has changed.
  Serial.print(F("TALLY,"));
  for (byte i = 0; i < 4; ++i) Serial.print(digitalRead(programPins[i]));
  Serial.print(',');
  for (byte i = 0; i < 4; ++i) Serial.print(digitalRead(previewPins[i]));
  Serial.println();
  delay(100);
}
