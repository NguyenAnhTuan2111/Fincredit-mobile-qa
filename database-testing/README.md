# Kiểm tra PostgreSQL

SQL kiểm tra quyền sở hữu, orphan, trùng lặp, khoản vay/schedule/payment, đối soát số tiền và hồ sơ tín dụng. Hai script audit dùng transaction READ ONLY rồi ROLLBACK; script constraint có thao tác tạm trên fixture riêng và rollback cuối cùng, không được coi là read-only.

Phase 05 có 14 dòng PASS và một application-level fault NOT RUN trong bảng lịch sử. Gap rollback ứng dụng được xác minh sau bằng P08-05 trên PostgreSQL thực và retest ở Phase 10; không viết ngược kết quả mới thành Phase 05 PASS.

Runner concurrency tạo fixture mới và có thể ghi đè bằng chứng cũ. Client intervals chồng lấn chưa chứng minh transaction server cùng thực thi; Phase 10 có bằng chứng hai PID cùng chờ loan lock riêng. Đọc [hướng dẫn tái lập](../docs/reproduction_guide.md) trước mọi thao tác live.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# FINCREDIT database verification

**Later evidence:** application-level rollback subsequently passed in P08-05 and its Phase 10 regression on real PostgreSQL. The Phase 05 CSV and discussion below remain historical. See the [final summary](../reports/final_test_summary_report.md) and [reproduction guide](../docs/reproduction_guide.md) for current coverage and rerun constraints.

Phase 05 uses the existing **local disposable PostgreSQL 16** `fincredit_qa` database, not PGlite or production. `database_execution_results.csv` is the current Phase 05 result table; Phase 04 evidence and historical counts remain unchanged. SQL operates only on QA/demo data already present. No real money is transferred.

## Reproduce read-only audits

From the workspace root, with the QA cluster running:

```bash
QA_DIR="$(cat /tmp/fincredit-phase02-location)"
psql -X -q -w -h "$QA_DIR/socket" -p 55432 -d fincredit_qa -v ON_ERROR_STOP=1 \
  -f qa-portfolio/database-testing/phase05_data_integrity.sql
psql -X -q -w -h "$QA_DIR/socket" -p 55432 -d fincredit_qa -v ON_ERROR_STOP=1 \
  -f qa-portfolio/database-testing/phase05_financial_reconciliation.sql
```

Both scripts use `BEGIN READ ONLY` and `ROLLBACK`. Broad checks report exact population counts and separate the bundled seed user, Phase 02 users, the Phase 04 password fixture and labeled Phase 04/05 synthetic users. Seed records are not used as an independent financial oracle. Financial expected values use known synthetic fixture inputs and PostgreSQL DECIMAL. The queries select the latest fixture per test label; they do not assume all future installment rows exist at origination or that every imported loan starts with original principal as its opening outstanding.

## Controlled rollback and constraint checks

```bash
psql -X -q -w -h "$QA_DIR/socket" -p 55432 -d fincredit_qa -v ON_ERROR_STOP=1 \
  -f qa-portfolio/database-testing/phase05_constraint_testing.sql
```

This script is **not read-only**. It uses the latest dedicated `QA Synthetic P05 CON-01` fixture; it checks duplicate schedule and foreign-key rejection inside exception subtransactions, updates that fixture's outstanding value by one in the same transaction, then issues `ROLLBACK`. Explicit, checked-absent negative IDs avoid nontransactional sequence consumption. It prints SQLSTATE and before/during/after row fingerprints; no credential or personal data is needed. Do not run against production or an unrelated database. The SQL verifies database-level rollback only. Existing `test/api.test.js` injects a temporary PGlite trigger, which this phase forbids; no acceptable non-trigger failure hook was found. Application-level mid-operation rollback is **NOT RUN**.

## Concurrency and direct credit snapshots

```bash
python3 qa-portfolio/database-testing/run_concurrency_tests.py
```

The runner is hardcoded to the local API and private QA socket, disables proxy use, reads local OTPs only into memory, and creates five new synthetic users/loans plus payment records each run. Four fresh trials cover no key, repeat no key, same key and different keys. It uses a synchronization barrier, stores sanitized client start/end times, and snapshots PostgreSQL before and after. Client-interval overlap does not prove simultaneous server execution. The direct credit fixture checks score, missing income and each DTI boundary by reading PostgreSQL after each update. The runner overwrites `evidence/database/concurrency_and_credit_sanitized.json`; archive prior sanitized evidence before intentional reruns. No cleanup is automatic.

For the retained Phase 05 evidence run:

```bash
python3 qa-portfolio/database-testing/validate_phase05.py
python3 qa-portfolio/api-testing/validate_phase04.py
```

`validate_phase05.py` validates saved observations and updates `sql_assertions_sanitized.json`; it does not execute SQL or HTTP. The read-only SQL selects current data, so if rerunning only part of the evidence workflow, preserve the prior evidence and update all dependent evidence and reports together. All paths refer to the shared workspace root. For database results see `database_execution_results.csv`; scope and caveats are in `../reports/final_test_summary_report.md`.


</details>
