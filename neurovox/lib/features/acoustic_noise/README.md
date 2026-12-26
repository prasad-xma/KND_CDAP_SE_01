## component 01

Acoustic Robustness & Noise Handling: the quality gate that every recording
passes through before it reaches Component 2 (phonation) or Component 3 (DDK).

### Files
- `quality_gate.dart`: `QualityGate.check(...)`, the single entry point other screens call
- `services/quality_gate_api_service.dart`: HTTP client (port 8001): `check(...)` for `POST /quality/check` (bytes on web, file path elsewhere), `roomCheck(...)` for `POST /quality/room_check` (and `check(...)` can send the room clip as `room_audio`), `fetchThresholds()`, `plotUrl(...)`; `GateServerException` when the server can't be reached
- `gate_colors.dart`: `GateColors`, the dark palette both screens use
- `models/quality_report.dart`: `QualityReport` (report.json: decision, score, message, plus the measured quality, voice check and biomarker changes), `GateThresholds` (from `GET /health`), `QualityTask`, `QualityGateRejected`, `RoomCheckResult` (room check: decision, reason, message, contrast and level vs their limits), `CaptureAdvice` ("move closer" tip when the SNR above 80 Hz is below 20 dB; advice only, PASS/FAIL unchanged; `report.adviceMessage`)
- `take_recorder.dart`: `TakeRecorder`, one 5 s take with the 5 -> 0 countdown (stops at 4.8 s), shared by both screens below; the room check uses it with a 3 -> 0 countdown (stops at 2.8 s)
- `live_gate_check_screen.dart`: Home's **Live Mic Test** tile. **Room check** first (button: 3 s with the user silent; says whether a TV, music, people talking or a fan can be heard, with contrast and level vs their limits). The latest room clip is sent with each take: the gate uses it as the noise sample (measurement SNR, gentle noise reduction when the SNR is below 15 dB). While recording, a "Too quiet" hint appears under the level meter when the voice stays below −45 dBFS. Then record one take and see the gate's decision, the "move closer" tip when the server's SNR is below 20 dB, each check against its threshold, what enhancement did, and the waveform/spectrogram plots (`GET /quality/plots/<clip_id>/<name>`). Gate only, no Component 2/3.

### Run
All three servers at once: `powershell -ExecutionPolicy Bypass -File parkinson-speech-ai/start_servers.ps1`, or one by one:
```
cd parkinson-speech-ai
uvicorn component1_robustness.api:app --reload --host 0.0.0.0 --port 8001   # gate
uvicorn component2_phonation.api:app --reload --host 0.0.0.0 --port 8000    # phonation
uvicorn component3_ddk.api:app --reload --host 0.0.0.0 --port 8002          # DDK
cd ../neurovox && flutter run -d chrome
```
DDK takes are "pa" and "ta" recorded separately (speech-motor test), each gated as `ddk`.
The app sends its own recording to Component 2/3 after a PASS; the gate's
`audio_for_next_stage` (raw or enhanced) is not used by any screen.

### Usage
```dart
try {
  await QualityGate.check(task: QualityTask.vowel, filePath: path); // or bytes: on web
  // PASS -> send to Component 2/3
} on QualityGateRejected catch (e) {
  // FAIL -> show e.report.userMessage and ask for a new recording
}
```

`guided_test_screen.dart` (currently not opened anywhere; Home's **Start Test** button does nothing): a 2-step test.
Step 1 of 2 is one "aaaa" take (gate task `vowel`, then Component 2). Step 2 of 2
is one "pa-ta-ka" take (gate task `ddk`; the motor result is "coming soon" until
Component 3 has an API). A rejected take shows the gate's message, and the user
re-records that step. A passed take shows the "move closer" tip under the gate line when there is one.

Also wired into `features/phonation/phonation_test_screen.dart`. Each of
the 3 vowel takes is gated as soon as it is recorded. A rejected take is
discarded and the user re-records that same take. Component 3 can do the same
with `QualityTask.ddk`.

Set `QualityGate.enabled = false` to bypass the gate while developing without the server.
