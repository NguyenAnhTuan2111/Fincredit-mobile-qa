# Kiểm thử API

Bằng chứng API thực tế được tạo bởi Python HTTP runner và psql. Postman Collection có 31 request được thiết kế nhưng chưa chạy; không trình bày nó như collection đã PASS.

Bộ gốc có 26 ca. Phiên bản đã hiệu chỉnh TC-02/07 được dùng trong Phase 10; toàn bộ 26 ca hồi quy PASS. Sáu kịch bản nâng cao bị ảnh hưởng PASS; P08-03 vẫn BLOCKED. HTTP request/assertion và bước setup không được cộng thành ca mới.

Runner/validator cũ có đường ghi và giả định snapshot lịch sử, có thể không phù hợp trạng thái BUG-001 CLOSED hiện tại. Đọc [hướng dẫn tái lập](../docs/reproduction_guide.md), không chạy suite chỉ để xem portfolio. Thiết lập riêng phải đúng local QA và không có credential bên ngoài.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# FINCREDIT API testing

**Final review:** use the [final summary](../reports/final_test_summary_report.md) for latest results and the [reproduction guide](../docs/reproduction_guide.md) before running any historical tool below. Postman was designed but not executed; Python/SQL supplied the retained execution evidence. Old output paths and snapshot-specific validators are preserved for traceability.

Phase 04 used **Python `urllib` and PostgreSQL `psql`**, not Postman/Newman. Neither Postman CLI nor Newman was found in PATH. The 31-request Postman v2.1 collection is a reusable design artifact; **the collection itself was not executed**. API results are in `api_execution_results.csv`; sanitized HTTP/assertion evidence and read-only database evidence are in `../evidence/functional/`.

## Safe execution

1. Verify the dedicated QA services using the original private environment documentation, and confirm `/health` reports connected. The private Phase 02 fixture file and log under the directory in `/tmp/fincredit-phase02-location` must exist. The runner has a hardcoded loopback target, disables HTTP proxies, checks the QA directory name, and uses the documented private Unix socket and `fincredit_qa` database.
2. From the workspace root run:

```bash
python3 qa-portfolio/api-testing/run_api_tests.py
```

The runner performs real mutations and creates **new synthetic users and financial records** on every run. It reads console OTPs from the private backend log in memory; it does not record credentials, OTPs, challenge or bearer tokens. It overwrites its sanitized result JSON on rerun. Check the fixture date before execution: the 2027-01-31 oracle is valid only before 2027-02-28. Do not aim it at production or an existing non-QA database.
3. Run read-only database queries and evaluate them:

```bash
QA_DIR="$(cat /tmp/fincredit-phase02-location)"
psql -X -q -w -h "$QA_DIR/socket" -p 55432 -d fincredit_qa -v ON_ERROR_STOP=1 \
  -f qa-portfolio/database-testing/phase04_readonly_verification.sql \
  > qa-portfolio/evidence/functional/database_readonly_sanitized.jsonl
python3 qa-portfolio/database-testing/validate_phase04_evidence.py
```

The DB file selects the most recent synthetic fixtures by controlled test labels. Assertions are separate from the runner's own assertion count. Manually investigate unexpected outcomes before assigning an application defect. No data cleanup is automatic.
4. Review new outcomes and defects before updating authoritative CSV files. The included `sync_execution_results.py` reads the most recent runner evidence into functional CSV/RTM; it does **not** investigate failures or create defect reports. Then run `python3 qa-portfolio/api-testing/sync_workbook.py` and the Phase 04 validation script. Never delete unreviewed evidence.

## Using the Postman collection

Import `FINCREDIT.postman_collection.json` and `local.environment.example.json`, then create a **private** local environment with synthetic credentials. Keep tokens and passwords out of shared exports and reports. The collection pre-request guard requires `http://127.0.0.1:3000/api/v1` and `http://127.0.0.1:3000`; `root_url` is used for `/health`. Login A/B scripts capture tokens only in the active environment.

Run folders selectively, not as an unconditional collection-wide sequence: loan/payment tests are stateful. Folder 03 creates L1 and folder 05 consumes its first schedule; replay and mismatch requests in folder 06 each require a **separate** fresh unpaid schedule and a distinct >=8-character key. For cross-user collateral linking set `loan_id_b` to a loan owned by B. For session revocation, configure a second valid A session and the target `session_id`. For credit folder 07, `credit_token` must identify a fresh verified synthetic user with income 20m, no other active loans or payment history; its fixture assets are separate. The fixed financial oracle assumes execution before 2027-02-28. SQL reconciliation is manual and independent; pm.test cannot establish database consistency by itself. Clear private active-environment values after use without exporting them.

The Phase 03 validator checked the original all-NOT-RUN design snapshot; after execution use `validate_phase04.py`, since statuses intentionally changed. API execution results do not constitute mobile UI or real-funds-transfer tests.


</details>
