# Tổng quan hệ thống

Flutter/Dart gọi Express REST API; PostgreSQL lưu khoản vay, kỳ trả nợ, payment, tài sản và hồ sơ tín dụng. JWT và phiên refresh trong DB bảo vệ API; bcrypt dùng cho mật khẩu. Socket.IO nhận cập nhật từ PostgreSQL LISTEN/NOTIFY. Firebase, R2, SMTP và OCR/eKYC là tích hợp có điều kiện.

Kiểm thử thực tế dùng PostgreSQL 16; PGlite chỉ là dependency kiểm thử phía phát triển. Cần Node >=20 và đúng snapshot backend để tái lập. Thanh toán MANUAL ghi nhận thông tin trả nợ, không chứng minh chuyển tiền hay tất toán ngân hàng.

Danh mục BR-01–BR-20 là tập quy tắc được chọn từ triển khai, không phải yêu cầu sản phẩm/pháp lý đã phê duyệt. Xem [quy tắc](business_rules.md), [RTM](../manual-testing/RTM.csv) và [báo cáo cuối](../reports/final_test_summary_report.md).

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# System overview

Flutter/Dart client (`Mobile_programming/`) calls an Express REST API (`Mobile_programming_api/src/app.js`) backed by PostgreSQL via `pg`. JWT access tokens and database-backed refresh sessions protect routes; passwords use bcrypt. Socket.IO authenticates clients and PostgreSQL LISTEN/NOTIFY sends updates to user rooms (`src/sockets/socket.server.js`, `src/config/db.js`, `lib/services/realtime_service.dart`). Firebase messaging, Cloudflare R2, SMTP and OCR/eKYC provider adapters are conditional integrations. PGlite is an in-memory test dependency, not the application database. Docker Compose specifies PostgreSQL 16. Dart SDK constraint is ^3.12.2; Node >=20 (`pubspec.yaml`, `package.json`).

## Business rules observed in implementation

These are implementation-derived behavior, not independently approved product requirements or legal interpretations. `BUSINESS_FLOW_AND_LOGIC.md` and backend README describe intended behavior; source takes precedence where they differ. Use isolated synthetic users and data.

| # | Behavior to verify | Source / function |
|---|---|---|
| 1 | Password accepts 8 characters minimum and at most 72 bytes. | `src/services/auth.service.js`, `password` |
| 2 | Token must verify and session/user remain valid; sessions may be revoked. | `src/services/auth.service.js`, `authenticate`; `src/controllers/auth.controller.js` |
| 3 | Lock policy constants are five failed logins and 15 minutes. | `src/config/constants.js`; `AuthService.login` |
| 4 | Loans are retrieved by both user and loan ID. | `src/services/loan.service.js`, `ownedLoan` |
| 5 | New loan principal > 0, term integer 1–600 months, start date valid. | `loan.service.js`, `loanInput`; `src/utils/api.js` |
| 6 | Rate input is percent, stored divided by 100; generic upper limit 100%. | `loanInput`, `constants.js` |
| 7 | OTHER loan without lender has a 20% annual input cap. | `loanInput`; this is an application rule, not legal advice. |
| 8 | Initial remaining principal is between zero and principal; later manual changes are rejected except settlement. | `loanInput` |
| 9 | CONSUMER/CREDIT_CARD unsecured capacity considers income, active count, aggregate principal and DTI. Constants: income >= 3m, amount 5m–500m, 12x income, <=3 active, DTI <=0.60. | `validateUnsecuredLoanCapacity`, `src/config/constants.js` |
| 10 | Collateral type caps: real estate 80%, vehicle 70%, savings 95%, other 70%; cap enforcement depends on linking context. | `linkCollateralToLoan`, `constants.js` |
| 11 | A collateral can secure multiple loans; linked debt and priority are tracked. | `linkCollateralToLoan`; `loan_collaterals` |
| 12 | Generated installments distribute principal, round to two decimals, calculate flat/reducing interest, and cap day to month end. | `buildSchedule`, `addMonths` |
| 13 | Payment records full schedule amount as MANUAL; row locks and a transaction protect updates. | `src/controllers/schedule.controller.js`, `markAsPaid` |
| 14 | Outstanding loan and schedule states change as payments are processed. | `markAsPaid`, `refreshLoanStatus` |
| 15 | DTI uses next unpaid installment per active/overdue loan divided by income; missing income or plan produces unknown score. | `src/services/credit.service.js`, `calculateProfile` |
| 16 | LTV divides secured outstanding by distinct linked asset values; excludes unsecured loans. | `calculateProfile` |
| 17 | Score is clamped to 300–850; DTI, utilization, late payments and LTV contribute. | `calculateProfile` |
| 18 | High risk if DTI > 0.5, overdue > 0 or LTV > 0.85; medium if DTI > 0.35 or LTV > 0.70, otherwise low; unknown if DTI unavailable. | `calculateProfile` |
| 19 | Credit report period accepts YYYY-MM or YYYY-Q1..Q4, disallows future/pre-activity periods and duplicate user/period. | `generateReport` |
| 20 | Applying a debt strategy locks the user and deactivates prior active strategy in one transaction. | `src/controllers/debt.controller.js`, `applyStrategy` |
| 21 | Idempotency is optional; supplied key length 8–128, per user/method/path; mismatch 422 and in-progress 409. | `src/middlewares/idempotency.middleware.js` |
| 22 | Simulation stores supplied estimates after range checks; server does not independently derive these values in the create controller. | `src/controllers/simulation.controller.js`, `createSimulation` |

No bank account or actual money-transfer ledger was identified. A manual payment records repayment information; it is not evidence of bank settlement. Float conversion of PostgreSQL DECIMAL to JavaScript number warrants boundary testing (`src/config/db.js`).


</details>
