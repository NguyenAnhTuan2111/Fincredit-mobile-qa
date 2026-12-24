# Thiết lập môi trường QA cục bộ

Cụm PostgreSQL 16 QA độc lập dùng Unix socket riêng, port 55432 và database fincredit_qa; không thay đổi server khác ở 5432. Đường dẫn runtime riêng nằm trong /tmp/fincredit-phase02-location. Runtime /tmp có thể mất khi dọn hệ thống hoặc khởi động lại.

Backend QA bind 127.0.0.1:3000; cấu hình riêng không phát hành, OTP ghi console riêng; không cấu hình SMTP/Firebase/R2/OCR/eKYC bên ngoài. Phase 11 đã restart đúng backend và xác nhận guard BUG-001 trả 409.

Các lệnh kỹ thuật bên dưới thuộc thiết lập gốc, có phụ thuộc riêng và placeholder đã chuẩn hóa. Đọc [hướng dẫn tái lập](reproduction_guide.md) trước khi chạy. Với phiên Android QA, dùng QA_MODE và ADB reverse/cô lập đã xác minh, không tự bật fallback production.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Phase 02 environment setup

## Actual environment and isolation

On 2026-12-24 a separate PostgreSQL 16 cluster was initialized with `initdb`, not the existing server on port 5432. Its directory is recorded in `/tmp/fincredit-phase02-location`. It serves **only a Unix socket** in a mode-0700 directory on PostgreSQL port 55432, uses local peer authentication, and contains the dedicated `fincredit_qa` database. `/tmp` is temporary and may be cleaned by the operating system. Do not run this setup against an existing database. The base SQL was reviewed and loaded with `psql -1 -v ON_ERROR_STOP=1`; it contains bundled demo records and lookup data. Schema initialization completed successfully.

Verification against PostgreSQL returned 21 public base tables, 21 primary-key constraints, 23 foreign-key constraints, all 8 selected core tables, and 5 loan types. These are counts, not proof that every constraint is semantically correct. No production data or endpoint was used.

The private `Mobile_programming_api/.env` has mode 600 and is ignored by Git. It contains the socket path, QA database and user, a locally generated JWT secret, `NODE_ENV=development`, `HOST=127.0.0.1`, `PORT=3000`, `/api/v1`, and console OTP. SMTP, Firebase, R2, OCR and eKYC credentials/URLs were omitted; the backend was launched with a clean process environment so inherited credentials cannot enable these integrations. The bundled seed creates notification events; non-production email output is written only to the private backend log. Logs may contain OTPs or sample identifiers and must not be uploaded.

Node v26.13.0, npm 11.20.0, PostgreSQL 16.16, Flutter 3.47.7, Dart 3.13.5 and Java 21 are present. Node >=20 is required. Backend dependencies were present. Docker 29.10.2 is reachable outside the sandbox; no standard `postgres` local image was listed, and Docker was not used. Host 5432 was already in use and local OS user authentication failed; no existing database was altered. Port 3000 was checked before starting. Android SDK, ADB and an AVD (`medium_phone`) exist; see execution report for runtime status.

## Reconnect and service commands

Private paths below are local-only. Never paste the contents of the `.env`, backend log, or fixture file into an issue or portfolio. Verify that the recorded directory still exists and belongs to this QA session before use.

```bash
QA_DIR="$(cat /tmp/fincredit-phase02-location)"
/usr/lib/postgresql/16/bin/pg_ctl -D "$QA_DIR/data" status
psql -X -h "$QA_DIR/socket" -p 55432 -d fincredit_qa -c 'SELECT 1'
curl -sS http://127.0.0.1:3000/health
```

If the database is stopped but its directory remains:

```bash
/usr/lib/postgresql/16/bin/pg_ctl -D "$QA_DIR/data" -l "$QA_DIR/postgres.log" -o "-k $QA_DIR/socket -p 55432 -c listen_addresses=''" -w start
```

If the backend is stopped, start it in a terminal and leave it running; it reads the ignored `.env`:

```bash
cd '<WORKSPACE>/Mobile_programming_api'
env -i PATH="$PATH" HOME="$HOME" node server.js > "$QA_DIR/backend.log" 2>&1
```

The backend base URL on the host is `http://127.0.0.1:3000/api/v1`. For Android emulator use `http://10.0.2.2:3000/api/v1`; `AppEnv` and `RealtimeService.resolveSocketOrigin` derive both REST and Socket.IO origins from this override, with production fallback disabled. Android's network security configuration permits HTTP to this emulator address. A physical device needs a reachable local interface and suitable Android network security configuration; do not silently revert to production.

When finished, stop the backend with Ctrl+C in its terminal or `kill "$(cat "$QA_DIR/backend.pid")"` after confirming the PID belongs to this QA server. Stop only this cluster with `/usr/lib/postgresql/16/bin/pg_ctl -D "$QA_DIR/data" -m fast stop`. Do not remove any other database, container or volume. No teardown was performed in this phase.


</details>
