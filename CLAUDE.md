# meteor-scatter

Meteor detection by radio (forward scatter) from Cedro-CE with an RTL-SDR. Phase 1: passive, using distant
FM broadcast stations. Phase 2: the user's own CW beacon (they hold a class C licence and a beacon licence).

## Talking to the user
- Answer in **Brazilian Portuguese**. Code, comments and commit messages in English; README and drawings in Portuguese.

## Workflow
- New work on a branch; merge into `main` only when the user asks ("faz o merge"), with `git merge --no-ff`.
- Run `python3 -m pytest -q` (no radio needed); new behaviour gets a test in `tests/`.

## Rules
- Keep it light for a Raspberry Pi: Python standard library + numpy, matplotlib (from apt), rtl-sdr tools.
- Any transmitter design must stay inside the frequency, power and mode of the user's beacon licence.
- Beacon sketch (`beacon/PU7NOW_Beacon/PU7NOW_Beacon.ino`, Arduino Nano): no `String`, no dynamic memory, texts in
  `F("...")`; serial messages in Portuguese. Host test `sh beacon/tests/run.sh` (runs inside pytest when g++ exists).
  No RF and PTT off outside the window or without a known time (TIME_RTC/TIME_GPS); keying only through the soft-keying KEY pin.
