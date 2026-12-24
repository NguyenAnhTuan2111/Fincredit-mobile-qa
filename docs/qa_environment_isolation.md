# Cô lập mạng cho QA

REST override hoặc tắt fallback chưa đủ để ngăn mọi SDK gọi ra ngoài. Phiên Android được thực hiện sau khi dừng app, tắt Wi-Fi/cellular, kiểm tra không có default network và không định tuyến IPv4/IPv6 ra ngoài, đồng thời xác minh backend cục bộ qua ADB reverse.

APK QA ghim REST về localhost, vô hiệu Firebase khởi tạo/auto-init theo cấu hình QA. Sau kiểm thử phải force-stop app trước khi khôi phục mạng, bỏ reverse và dọn marker/watchdog. Kiểm tra route không phải bằng chứng packet capture cho mọi traffic.

Không liên hệ production hoặc provider thật để thử chính sách cô lập. Giữ riêng thông tin đăng nhập/log QA. Các bước và bằng chứng lịch sử nằm trong phần kỹ thuật bên dưới.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Phase 06.1: Android QA isolation

**Later retry:** Approved host access allowed a temporary offline-plus-ADB-reverse isolation experiment and a QA APK build. Installation failed for lack of emulator storage, so Android E2E remains blocked. See the [Bằng chứng kiểm tra môi trường mobile](../evidence/phase06_followup); the original assessment below is preserved as history.

Status: **BLOCKED — isolation not established or verified**. This document records inspection on 2026-12-24; it is not a claim that external traffic was observed.

The existing Android debug build can target the local backend with `ENV=dev` and `BASE_URL=http://10.0.2.2:3000/api/v1`. `AppEnv` disables production fallback when a base URL override is set. `RealtimeService.resolveSocketOrigin` derives its origin from the API base URL. This is configuration, not a network boundary: other components can still use external addresses.

`main.dart` initializes the push service. The service initializes Firebase, registers a background handler and obtains a messaging token after login. The previously merged debug Android manifest also includes `com.google.firebase.provider.FirebaseInitProvider`, a native initialization path that runs independently of Dart startup, and an ML Kit initialization provider. Firebase configuration is present. The inspected dependencies do not list Firebase Analytics or Crashlytics explicitly; that observation does not establish absence of every transitive network path. Remote storage and document-viewer code can handle external URLs. Neither a Dart-only flag nor an API base URL is sufficient to prove isolation.

In this execution sandbox, ADB could not start its local listener (`Operation not permitted`), PostgreSQL Unix-socket access returned `Operation not permitted`, and route inspection could not open a netlink socket. A sandboxed localhost HTTP probe also failed; it does not contradict the user's successful host `/health` response. `pg_ctl status` reported no server from this restricted process view, which is not proof about the host process. Storage, actual device state, installed configuration and local/external reachability could not be rechecked from here. Prior Phase 06 data and APK observations are historical.

No QA mode, Android manifest change, firewall change or other application source change was made; the source configuration diff for this follow-up is empty. A code change alone would not resolve the unavailable network boundary, and a QA build could not be installed and verified here. Default production behavior and configuration remain untouched.

Before online mobile testing, use an approved environment that supports a verifiable per-app or emulator egress boundary: allow the required local backend only, block all other IPv4 and IPv6 egress including provider paths, and verify the boundary and emulator-to-backend reachability without contacting production. Inspect the actual merged manifest and native as well as Dart initialization of a QA build; disable external integrations in that build without changing default production behavior. Assess returned external URLs as well. Do not alter system-wide firewall rules, root the emulator or bypass sandbox controls. Recheck local QA fixture ownership and unpaid state before any payment. MT-03/04 additionally require a controlled proxy.

The user's earlier host health output was `success=true, database=connected`; no fresh host health or DB query was obtained in this follow-up. The private fixture and backend log may contain credentials and OTPs; do not put them in evidence.


</details>
