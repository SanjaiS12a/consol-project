# TextileOS Flutter Mobile App (Phase 2)

Light-theme offline-first Android app for **Managers / Stage Leads** (`+50`, `+100`, `Done` taps queued in SQLite via `Drift`) and **Owners** (Tamil KPI home).

## Run on Physical Android Device (USB Debugging)

```bash
cd mobile
flutter pub get
dart run build_runner build --delete-conflicting-outputs
flutter run --dart-define=TEXTILEOS_API_URL=http://<YOUR_PC_LAN_IP>:8000
```
