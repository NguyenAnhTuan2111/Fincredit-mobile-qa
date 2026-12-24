# Danh mục API

Đã phân tích 61 thao tác method/path: 59 route nghiệp vụ cùng GET / và GET /health. Các alias /api/v1, /api và route không prefix không được đếm lặp. Đây là số liệu phân tích, không phải 61 endpoint đã kiểm thử đầy đủ.

Route bảo vệ yêu cầu Bearer token. Quy ước thường dùng: 200 thành công, 201 tạo mới, 400 lỗi dữ liệu, 401 lỗi xác thực, 404 tài nguyên không thuộc quyền/không tồn tại, 409 xung đột, 422 payload không khớp key idempotency, 429 giới hạn tần suất. Điều kiện cụ thể phải đọc handler.

[Ma trận 61 thao tác](api_coverage_matrix.csv) giữ nguyên HTTP method/path và trạng thái bao phủ; các chữ ký, trường JSON và nguồn controller được giữ tiếng Anh để đối chiếu mã.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# API inventory

**61 logical method/path operations:** 59 mounted business routes plus `GET /` and `GET /health`. Business routes use `/api/v1` by default; `/api` and unprefixed aliases, plus a configured `API_PREFIX`, are aliases and are not counted again (`src/app.js`). No live API execution is claimed.

Protected routes require `Authorization: Bearer <access token>`; the six first auth POST routes are public but OTP/reset flows may require a challenge token. Success normally returns HTTP 200 `{success, message, data}`; creation handlers marked below return 201. Root and health use their own JSON; PDF direct mode returns a file. Validation failures generally return 400, missing/invalid session 401, missing owned resource 404, conflicts 409, duplicate idempotency payload mismatch 422, rate limits 429, and server failure 500; health returns 503 when DB is unavailable (`src/utils/api.js`, `src/middlewares/error.middleware.js`, `src/app.js`). Exact fields and conditional validations must be checked in referenced handlers before executing a test. `Idempotency-Key` is optional only on routes using middleware; see route files.

| Method | Path relative to /api/v1 | Purpose | Inputs / validation focus | Auth | Success | Priority | Source |
|---|---|---|---|---|---|---|---|
| POST | `/auth/register` | Register | full_name, email, password | Public/challenge | 201 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/verify-otp` | Verify OTP | otp, flow_type; challenge token as applicable | Public/challenge | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/resend-otp` | Resend OTP | flow/challenge as applicable | Public/challenge | 200 | P1 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/login` | Login | identifier, password; optional device headers | Public/challenge | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/refresh-token` | Refresh session | refreshToken or refresh_token | Public/challenge | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/reset-password` | Reset password | new_password; verified challenge | Public/challenge | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| GET | `/auth/session` | Current session | — | Bearer | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| GET | `/auth/sessions` | List sessions | — | Bearer | 200 | P1 | `src/routes/auth.routes.js`, `auth.controller.js` |
| DELETE | `/auth/sessions/:sessionId` | Revoke session | positive sessionId | Bearer | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/logout` | Logout | — | Bearer | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| POST | `/auth/change-password` | Change password | current_password, new_password | Bearer | 200 | P0 | `src/routes/auth.routes.js`, `auth.controller.js` |
| GET | `/user/profile` | Get profile | — | Bearer | 200 | P0 | `src/routes/user.routes.js`, `user.controller.js` |
| PUT | `/user/profile` | Update profile | full_name, monthly_income, date_of_birth, address, occupation, workplace, contract_type | Bearer | 200 | P1 | `src/routes/user.routes.js`, `user.controller.js` |
| PUT | `/user/security-settings` | Security flags | is_biometric_enabled, auto_lock_enabled booleans | Bearer | 200 | P1 | `src/routes/user.routes.js`, `user.controller.js` |
| GET | `/user/financial-profile-pdf` | Export PDF | direct=1 optional | Bearer | 200 | P1 | `src/routes/user.routes.js`, `user.controller.js` |
| POST | `/user/ekyc-verify` | Verify identity | provider-specific body | Bearer | 200 | P1 | `src/routes/user.routes.js`, `user.controller.js` |
| POST | `/user/fcm-token` | Register device token | fcm_token, platform | Bearer | 200 | P1 | `src/routes/user.routes.js`, `user.controller.js` |
| DELETE | `/user/fcm-token` | Remove device token | fcm_token body or query | Bearer | 200 | P1 | `src/routes/user.routes.js`, `user.controller.js` |
| GET | `/loans` | List loans | status, lender, keyword filters | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| POST | `/loans` | Create loan | loan_name, principal_amount, interest_rate, term_months, start_date; type and optional terms | Bearer | 201 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| POST | `/loans/ocr-scan` | OCR adapter | image_path | Bearer | 200 | P1 | `src/routes/loan.routes.js`, `loan.controller.js` |
| GET | `/loans/:loanId` | Loan detail | positive loanId | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| PUT | `/loans/:loanId` | Update loan | positive loanId; loan fields | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| DELETE | `/loans/:loanId` | Close or delete | soft_delete boolean; false = hard delete | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| GET | `/loans/:loanId/assets` | Loan collateral | positive loanId | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| GET | `/loans/:loanId/documents` | Loan documents | positive loanId | Bearer | 200 | P1 | `src/routes/loan.routes.js`, `loan.controller.js` |
| GET | `/collaterals` | List assets | optional loan_id | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| POST | `/collaterals` | Create asset | asset_name, asset_type, estimated_value or asset_value; optional loan_id | Bearer | 201 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| POST | `/collaterals/:assetId/link` | Link to loan | assetId; loan_id | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| DELETE | `/collaterals/:assetId` | Delete asset | positive assetId | Bearer | 200 | P0 | `src/routes/loan.routes.js`, `loan.controller.js` |
| GET | `/credit-profile` | Credit profile | — | Bearer | 200 | P0 | `src/routes/credit.routes.js`, `credit.controller.js` |
| POST | `/credit-profile/recalculate` | Recalculate | — | Bearer | 200 | P0 | `src/routes/credit.routes.js`, `credit.controller.js` |
| GET | `/credit-reports` | List reports | — | Bearer | 200 | P1 | `src/routes/credit.routes.js`, `credit.controller.js` |
| POST | `/credit-reports/generate` | Generate report | report_period YYYY-MM or YYYY-Q1..Q4 | Bearer | 201 | P1 | `src/routes/credit.routes.js`, `credit.controller.js` |
| GET | `/credit-reports/:id` | Report detail | positive id | Bearer | 200 | P1 | `src/routes/credit.routes.js`, `credit.controller.js` |
| DELETE | `/credit-reports/:id` | Delete report | positive id | Bearer | 200 | P1 | `src/routes/credit.routes.js`, `credit.controller.js` |
| GET | `/debt-strategies` | List strategies | — | Bearer | 200 | P1 | `src/routes/debt.routes.js`, `debt.controller.js` |
| GET | `/debt-strategies/active` | Active strategy | — | Bearer | 200 | P1 | `src/routes/debt.routes.js`, `debt.controller.js` |
| POST | `/debt-strategies/apply` | Apply strategy | strategy_type AVALANCHE/SNOWBALL; optional estimates | Bearer | 201 | P1 | `src/routes/debt.routes.js`, `debt.controller.js` |
| PATCH | `/debt-strategies/:strategyId/cancel` | Cancel strategy | positive strategyId | Bearer | 200 | P1 | `src/routes/debt.routes.js`, `debt.controller.js` |
| GET | `/payment-schedules` | List schedules | loan_id, status, period, page, limit, paginated | Bearer | 200 | P0 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| GET | `/payment-schedules/summary` | Summary | optional loan_id | Bearer | 200 | P0 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| POST | `/payment-schedules/sync` | Sync schedules | — | Bearer | 200 | P1 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| GET | `/payment-schedules/:scheduleId` | Schedule detail | positive scheduleId | Bearer | 200 | P0 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| POST | `/payment-schedules/:scheduleId/pay` | Record full payment | optional transaction_reference, note | Bearer | 200 | P0 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| PUT | `/payment-schedules/:scheduleId` | Change due date | due_date | Bearer | 200 | P1 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| GET | `/notifications` | List notifications | — | Bearer | 200 | P1 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| DELETE | `/notifications` | Dismiss all | — | Bearer | 200 | P2 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| DELETE | `/notifications/:id` | Dismiss notification | positive id | Bearer | 200 | P2 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| GET | `/notifications/preference` | Get preferences | — | Bearer | 200 | P2 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| PUT | `/notifications/preference` | Update preferences | push_enabled, email_enabled, balance_fluctuation_enabled, monthly_statement_enabled, reminder_days | Bearer | 200 | P2 | `src/routes/schedule.routes.js`, `schedule.controller.js` |
| GET | `/simulations` | List simulations | — | Bearer | 200 | P1 | `src/routes/simulation.routes.js`, `simulation.controller.js` |
| POST | `/simulations` | Save simulation | loan_id, simulation_type; optional amounts and estimates | Bearer | 201 | P1 | `src/routes/simulation.routes.js`, `simulation.controller.js` |
| DELETE | `/simulations/:simulationId` | Delete simulation | positive simulationId | Bearer | 200 | P2 | `src/routes/simulation.routes.js`, `simulation.controller.js` |
| POST | `/storage/presigned-url` | Get upload URL | folder, file_name, content_type; optional is_public | Bearer | 200 | P1 | `src/routes/storage.routes.js`, `storage.controller.js` |
| POST | `/storage/confirm-upload` | Confirm upload | file_key, folder; optional metadata | Bearer | 200 | P1 | `src/routes/storage.routes.js`, `storage.controller.js` |
| GET | `/storage/view-url` | Get view URL | file_key; optional expires_in | Bearer | 200 | P1 | `src/routes/storage.routes.js`, `storage.controller.js` |
| GET | `/storage/files` | List files | optional folder | Bearer | 200 | P2 | `src/routes/storage.routes.js`, `storage.controller.js` |
| DELETE | `/storage/file` | Delete file | file_key query or body | Bearer | 200 | P1 | `src/routes/storage.routes.js`, `storage.controller.js` |

| GET | `/` (origin root) | Service identification | — | Public | 200 JSON | P1 | `src/app.js` |
| GET | `/health` (origin root) | DB connectivity probe | — | Public | 200 / 503 JSON | P0 | `src/app.js` |

Controller paths above are under `src/controllers/`; loan rules live in `src/services/loan.service.js`, authentication rules in `src/services/auth.service.js`, and credit rules in `src/services/credit.service.js`. Test first: login and access isolation; create loan and invalid input; create/link collateral; schedule payment and duplicate retry; credit recalculation. Provider-dependent calls require explicit isolated test integrations.


</details>
