# Tổng quan cơ sở dữ liệu

Runtime QA ở Phase 11 xác nhận 21 bảng public. Các nhóm chính là users và phiên xác thực; loans; payment_schedules/payments; assets/loan_collaterals; credit_profiles/reports; notifications; idempotency và các bảng hỗ trợ.

Khóa ngoại có cascade là nguyên nhân kỹ thuật khiến BUG-001 xóa cả lịch sử khi thiếu kiểm tra ở backend. Bản sửa bổ sung guard và khóa giao dịch, không thay đổi hàng loạt cascade. Các phép tính tiền được đối chiếu bằng oracle độc lập; cần lưu ý chuyển DECIMAL sang JavaScript number.

Các kiểm tra DB-01–09, DB-10 và concurrency là những nhóm xác minh riêng, không đồng nghĩa bao phủ tất cả cột/ràng buộc của 21 bảng. Kết quả Phase 05 về application rollback là lịch sử; gap này được kiểm tra sau ở P08-05 và Phase 10.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Database overview

**Evidence update:** Phase 11 confirmed 21 public tables in the local QA database. Later SQL audits and application-rollback tests are reconciled in the [final summary](../reports/final_test_summary_report.md). The inventory below describes the analyzed schema, not exhaustive execution coverage.

Runtime uses PostgreSQL (`src/config/db.js`); tests substitute PGlite. The checked-in `credit_health_db.sql` defines **21 tables**, not the 19 stated by `Mobile_programming_api/README.md`. No live database schema was inspected. `schema_migrations` is created only when a nonempty migrations directory exists; none exists in this snapshot.

| Table(s) | Primary keys and relationships / role |
|---|---|
| `users` | user_id PK; unique email, phone, identity number; monthly_income |
| `loan_types` | loan_type_id PK; unique type code/name |
| `loans` | loan_id PK; user_id → users; loan_type_id → loan_types; principal, rate, outstanding, term, dates, status |
| `assets` | asset_id PK; user_id → users, nullable loan_id → loans; asset_value |
| `loan_collaterals` | composite (loan_id, asset_id) PK; references loans/assets; secured_amount and priority |
| `loan_documents` | document_id PK; loan_id → loans |
| `payment_schedules` | schedule_id PK; loan_id → loans; UNIQUE (loan_id, installment_number); due, principal, interest, total, remaining balance |
| `payments` | payment_id PK; schedule_id → payment_schedules; amount, paid date and reference |
| `credit_profiles` | profile_id PK; unique user_id → users; score, DTI/LTV, utilization, on-time rate |
| `credit_reports` | report_id PK; user_id → users; period and snapshot financial fields |
| `notifications` | notification_id PK; user_id → users, optional schedule_id → payment_schedules |
| `debt_strategies`, `simulations` | strategy_id and simulation_id PK; user_id → users; simulations also loan_id → loans |
| `refresh_tokens`, `user_biometrics`, `otp_verifications` | token_id, biometric_id, otp_id PK respectively; user_id → users |
| `notification_preferences`, `storage_uploads`, `device_tokens` | preference_id, file_key, token_id PK respectively; user_id → users; preference user and FCM token unique |
| `idempotency_keys` | composite user/method/path/key PK; request hash, result and expiry; inspect SQL for exact constraints |
| `collateral_appraisals` | appraisal_id PK; user_id → users; valuation metadata |

Source: `Mobile_programming_api/credit_health_db.sql`; inspect exact nullability, cascades and defaults before writing queries. Foreign keys do not automatically guarantee cross-table same-owner consistency. SQL uses decimal amounts, while `db.js` parses DECIMAL/BIGINT as JS numbers, risking precision at large values. Five realtime triggers notify on notifications, loans, schedules, payments and credit profiles. `withTransaction` commits or rolls back; loan creation/edit, schedule payment and credit operations use locks and transactions. Idempotency result persistence is a separate operation (`src/middlewares/idempotency.middleware.js`); crash/retry consistency deserves testing.

## Suggested read-only verification opportunities

Run only against a disposable local test database; parameterize IDs and capture sanitized evidence: (1) loan owner; (2) schedule owner via loan; (3) duplicate installment numbers; (4) sum principal versus opening outstanding; (5) payment amount versus schedule total; (6) duplicate payment records; (7) loan outstanding after payment; (8) asset/loan owner consistency; (9) collateral capacity; (10) unique credit profile per user; (11) report period duplicates; (12) active strategy count; (13) idempotency key/replay state; (14) orphan detection; (15) transaction rollback after a controlled failure. Derive expected amounts independently; do not treat a query result as a pass without an oracle.

Base schema is initialized via `psql -v ON_ERROR_STOP=1 -f credit_health_db.sql` against a **new disposable DB**, or Compose's first initialization of a fresh volume. The SQL includes demo records and must be reviewed before use. `npm run db:migrate` only processes files in `migrations/` and currently skips; it does not initialize the base schema. Compose uses a named persistent volume and does not reload changed SQL on every start; never delete an existing volume to force initialization without explicit authorization.


</details>
