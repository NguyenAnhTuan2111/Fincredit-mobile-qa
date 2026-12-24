# Hướng dẫn xem và tái lập

**Lưu ý:** Evidence trong bản công khai đã được sắp xếp lại theo nội dung. Runner lịch sử vẫn dùng cấu trúc `phase` ban đầu và có thể ghi file vào đường dẫn cũ; cần dùng bản sao lịch sử và kiểm tra lại cấu hình trước khi chạy. Một số runner/validator lịch sử còn yêu cầu `api_inventory.md`, `phase08_testing_backlog.csv` và tài liệu môi trường đã được lưu riêng, nên không chạy trực tiếp từ bản công khai này.

Có thể xem báo cáo, CSV, Excel và bằng chứng mà không có mã nguồn ứng dụng. Từ thư mục repository công khai, chạy `python3 api-testing/validate_publication.py` để kiểm tra artifact; lệnh này không gọi API hay chạy suite.

Muốn tái lập live cần mã nguồn backend/Flutter được cấp quyền, snapshot tương thích, dependency sẵn có, PostgreSQL 16 và thiết lập QA riêng. Repository chỉ chứa artifact QA, không phải ứng dụng chạy độc lập. Với runner lịch sử, checkout phải tên qa-portfolio cạnh Mobile_programming_api và Mobile_programming. Tên repository GitHub vẫn có thể là fincredit-mobile-qa.

Các runner có thể ghi đè bằng chứng, đọc fixture/log riêng và phụ thuộc ngày cố định. Không import trực tiếp run_api_tests.py vì CLI chạy ở mức module. Phase 10 adapter chỉ nạp định nghĩa ca, đổi đích API/DB và tránh đường ghi lịch sử. Chỉ chạy lại trong bản sao riêng đã lưu trữ bằng chứng cũ.

verify_phase11_runtime.py là helper vận hành của thiết lập gốc: phải xác minh PID, cwd, config và listener trước khi restart đúng backend. Không dùng như lệnh khởi động chung. Các lệnh chi tiết, giới hạn quyền và sơ đồ thư mục gốc được giữ nguyên bên dưới.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Review and reproduction guide

## Review without application access

The evidence, CSVs, workbook and reports can be inspected without running the app. In the proposed public checkout, run the read-only artifact audit:

```bash
python3 api-testing/validate_publication.py
```

This validates the publication manifest, document/evidence links, metrics, CSV/workbook agreement and selected secret patterns. It does not send API requests or regenerate historical evidence. It writes only its current validation result under `evidence/publication/`.

## Live execution dependencies

Live tests require authorized access to the Flutter and Express applications. Neither application tree, dependency directory, `.env`, private fixture file nor existing Git history is distributed here. Small source diff excerpts document the fix and test faults; they are not a complete application release. Match the backend revision and required prior changes against `evidence/regression/source_hashes.json`; an arbitrary upstream revision is not guaranteed to reproduce these observations.

Use this workspace layout for the existing runners, which derive sibling application paths and historically reference `qa-portfolio/`:

```text
workspace/
  Mobile_programming_api/   # authorized backend snapshot + installed dependencies
  Mobile_programming/       # authorized Flutter app, only for historical mobile work
  qa-portfolio/             # clone this artifact repository using this directory name
```

The GitHub repository name can remain `fincredit-mobile-qa-portfolio`; the local checkout directory for execution is `qa-portfolio`. Runtime requirements include Python 3.12, Node >=20 (the observed environment used Node 26), PostgreSQL 16 client/server binaries, and the backend's existing Node dependencies. Flutter, Android SDK and ADB are required only for the documented mobile environment. There is no Appium setup. Fresh internet installation or full suites are not needed just to review the portfolio.

The private local setup must already exist: `/tmp/fincredit-phase02-location` contains the owned `/tmp/fincredit-qa-...` directory; PostgreSQL listens on its private socket at port 55432 and has `fincredit_qa`; backend credentials stay local, and OTP delivery uses its private console log. The original environment setup and isolation notes are retained locally outside this repository. Examples containing `<WORKSPACE>` or `<QA_RUNTIME>` in publication copies are normalized paths, not literal values to execute.

Configure only loopback HTTP, the private QA socket/database and synthetic users. Keep SMTP, Firebase, R2 and OCR/eKYC provider credentials absent. The existing `local.environment.example.json` contains blank secret fields and an intentionally invalid token for a negative case. No usable credential or private fixture file is supplied.

## Controlled reruns

Existing historical runners can overwrite their recorded evidence, depend on specific fixture labels/credentials, and some validators expect old status snapshots. `run_api_tests.py` has CLI execution at module load; do not import it normally. The Phase 10 adapter deliberately loads only its case definitions, redirects the API/log/database, creates new A/B fixtures and avoids historical save paths. Older Phase 04/06/08 validators are historical tools, not the final acceptance command for CLOSED BUG-001 and later mobile statuses.

For an intentional repeat, use a separate writable copy of the artifacts and archive the original evidence first. With the authorized applications, backend fix and private QA setup in place, from the workspace root:

```bash
python3 qa-portfolio/api-testing/run_phase10.py
```

This reproduces the Phase 10 functional/advanced/retest/mutation scope, creates synthetic users and disposable local databases/backends, and overwrites `evidence/regression/` in that copy. It needs local PostgreSQL create/drop-database privileges. It does not run mobile or external-provider flows. Do not run `record_phase10_results.py` unless reviewing the new evidence and intentionally updating that copy's CSV results. `sync_workbook.py` updates the workbook from CSVs.

`verify_phase11_runtime.py` is an operational helper for the original private setup, not a generic start command: it requires a verifiable PID file, expected backend command/cwd, QA-only dotenv configuration and listener ownership before restarting that specific backend. It creates one new paid synthetic fixture and logs out its session. Do not use it when those ownership checks do not match.

Financial cases with fixed 2027 dates explicitly stop once stale. Recompute independent expectations before changing dates; do not remove the guard to force a PASS. Historical read-only SQL queries select known fixture labels and describe point-in-time populations; exact row counts need the original fixture setup.

## Limits

No standalone one-command reproduction is claimed. Private source access, compatible versions, process permissions and the original setup contract are prerequisites. Public normalization can change historical file bytes and machine-local hash keys; original hash-preservation statements refer to the retained private originals. Use the final publication validator for the public copy instead of expecting old byte-for-byte historical validators to pass after normalization. No additional execution is required for publication.


</details>
