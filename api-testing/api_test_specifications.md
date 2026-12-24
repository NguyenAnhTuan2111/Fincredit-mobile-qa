# Đặc tả kiểm thử API

15 mục đặc tả API nhóm các biến thể xác thực, quyền sở hữu, dữ liệu khoản vay, liên kết tài sản, tín dụng và trả nợ. Một mục đặc tả có thể bao gồm nhiều request/ca; không đếm 15 mục thành số endpoint được bao phủ toàn bộ.

Đối chiếu HTTP status và success/data cùng dữ liệu PostgreSQL: sai xác thực 401; tài nguyên khác chủ 404; lặp đã trả 409; key giống nhưng payload đổi 422. Với idempotency replay, kiểm tra header Idempotency-Replayed và đúng 1 payment/1 lần giảm gốc.

Đặc tả là thiết kế; kết quả thực thi nằm ở CSV và JSON tương ứng, còn collection Postman chưa chạy. Phần kỹ thuật giữ nguyên tên route, body, biến và assertion để áp dụng đúng.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# API execution specifications

Design specifications; current execution results are tracked separately in `api_execution_results.csv`. Target only `http://127.0.0.1:3000/api/v1`; `<A_TOKEN>`, `<B_TOKEN>`, IDs and keys are placeholders. Store credentials and bearer tokens privately. Unless stated otherwise send JSON, authenticate with the specified bearer, assert `success`, and inspect the linked database checks. Record response status and sanitized fields only. Use unique synthetic users/resources and keys; verify initial state before each independent scenario. All cleanup is state management inside the disposable QA DB only; avoid hard deletion when it would erase payment evidence.

**Shared loan input L1:** `{"loan_name":"QA L1","lender":"QA lender","loan_type_code":"OTHER","principal_amount":60000000,"interest_rate":12,"interest_method":"REDUCING_BALANCE","term_months":12,"start_date":"2027-01-31","payment_day_of_month":31}`. Use only before first due date (or choose a future January 31 and independently recalculate the February date). A has income 20,000,000, no other active loans/overdue history. `OTHER` with a lender avoids unsecured capacity gating. A new loan creates only its first unpaid installment; later installments are generated on payment. API credit DTO ratios are percentages; stored ratios are fractions. IDs are positive values from actual responses.

| ID | Linked cases | Method and exact endpoint | Auth / setup / body | Expected status and assertions | DB effect / state management |
|---|---|---|---|---|---|
| API-01 | TC-01 | POST `/auth/register` | Public; distinct synthetic email per attempt; `{ "full_name":"QA Length", "email":"<fresh>@example.invalid", "password":"<7-or-8-ascii-or-73-byte>" }` | 400 for 7 ASCII or 73 bytes; 201 for 8 ASCII and challenge present. Never record challenge or OTP. | Only valid registration creates inactive user and OTP; keep test identities separate. |
| API-02 | TC-02 | POST `/auth/login` | Public; verified A; `{ "identifier":"<A_EMAIL>", "password":"<A_PASSWORD>" }`; no device headers for baseline. | 200; success, access token present, identity matches A; actual tokens private. | Session row created; keep for other cases. |
| API-03 | TC-03 | GET `/user/profile` | No bearer, then invalid bearer; no body. | Both 401 with `success:false`; no user profile. | No financial mutation; use disposable invalid token. |
| API-04 | TC-04 | GET `/loans/<A_LOAN_ID>` | B bearer; A owns loan; no body. | 404; then A bearer receives 200 and its own loan. | DB-01 owner unchanged. |
| API-05 | TC-05 | DELETE `/auth/sessions/<TARGET_SESSION_ID>`; GET `/user/profile` | A has two sessions; use other A session to revoke target; GET using revoked target token. | DELETE 200, target GET 401; other session remains valid. | Target refresh session revoked; retain separate active A login. |
| API-06 | TC-06, TC-16 | POST `/loans`; GET `/payment-schedules?loan_id=<LOAN_ID>` | A bearer; body L1; optional fresh idempotency key. | POST 201; GET 200 array with one first installment: principal 5m, interest 0.6m, total 5.6m, remaining 55m, due 2027-02-28. For TC-16 also create a separate L1 variant with principal 100.01 and term 3: first principal 33.34, interest 1.00 and total 34.34; after two payments final principal 33.33. | One loan and first schedule; DB-01..03. Retain for dependent cases. |
| API-07 | TC-07 | POST `/loans` | A bearer; L1 with `principal_amount` 0 and -1, distinct requests. | Each 400; `success:false`. | No loan/schedule for either variant; compare pre/post counts scoped to test run. |
| API-08 | TC-08 | POST `/loans` | A bearer; L1 with `term_months` 0, 1, 600, 601; fresh idempotency keys. | 0/601 -> 400; 1/600 -> 201. | Two valid loans; isolate from credit calculations. |
| API-09 | TC-09 | POST `/loans` | A bearer; L1 with lender and rates -0.01, 0, 100, 100.01; separately omit lender for OTHER at 20 and 20.01. | With lender 0/100 -> 201, outside -> 400; no lender 20 -> 201, 20.01 -> 400. | Successful variants create separate loans; invalid variants do not. |
| API-10 | TC-10 | POST `/loans`; PUT `/loans/<LOAN_ID>` | A bearer; L1 with `remaining_principal` -1, 0, 60000001; on fresh active L1 PUT `{"remaining_principal":1}`. | Creates -1/>principal -> 400; zero -> 201; active loan update -> 409. | No invalid mutation; inspect `loans.outstanding_amount`. |
| API-11 | TC-11 | PUT `/user/profile`; POST `/loans` | Fresh A-like user; profile body `{"monthly_income":2999999}` then `3000000`; loan L1 adapted to `loan_type_code:"CONSUMER"`, `principal_amount:5000000`, `interest_rate:0`; no collateral. | At 2,999,999 loan -> 400; at 3,000,000 -> 201 if no other loan and projected DTI is 416666.67 / 3000000 < .60. | Profile updated; only second request creates loan. Keep this user separate from L1. |
| API-12 | TC-12, TC-14 | POST `/collaterals`; POST `/collaterals/<ASSET_ID>/link` | A bearer; `{"asset_name":"QA property","asset_type":"REAL_ESTATE","estimated_value":100000000}`; link `{"loan_id":<L1_ID>}`. For TC-14 use separate active loans of 60m and 20m, then separate setup 60m and 20000000.01. | Create 201, owned link 200. Shared debt exactly 80m accepted, >80m rejected 400; check asset ownership and pair links. | DB-07; failed link creates no row. Use separate clean resources per boundary. |
| API-13 | TC-13 | POST `/collaterals/<A_ASSET_ID>/link` | B bearer and B-owned loan body `{"loan_id":<B_LOAN_ID>}`. | 404; no asset data. | DB-07: no cross-owner association. |
| API-14 | TC-15, TC-23–TC-26 | POST `/credit-profile/recalculate`; GET `/credit-profile` | A bearer; no body required. TC-15 create/link two distinct 100m assets to sole 60m loan. Other cases use the independent fixtures in functional CSV. | Both 200. DB fractions .28 DTI and .30/.60 LTV map to API 28.00 and 30.00/60.00; score 794 for known no-history .28 case; null income gives null score/UNKNOWN; threshold classification per TC-26. | Profile upsert; DB-08. Isolate test users to avoid hidden loan/history contamination. |
| API-15 | TC-17–TC-22 | POST `/payment-schedules/<SCHEDULE_ID>/pay`; GET `/payment-schedules?loan_id=<LOAN_ID>`; GET `/loans/<LOAN_ID>` | A bearer; fresh unpaid L1 first schedule, body `{}` or `{"note":"qa-replay"}`; for replay use the same `Idempotency-Key` length 8–128; mismatch change note under same key. For final-state use separate one-term loan. | First 200; same key/body 200 plus `Idempotency-Replayed:true` and same body; changed body 422; repeat paid without key 409. First payment: PAID, loan 55m, next installment 5.55m; one-term loan closes. | DB-03..06; one payment per tested schedule, no second principal reduction. Save before/after snapshots without sensitive fields. |

For API-15 retries, an in-flight request can legitimately yield 409 before the first response is stored; wait for completion before asserting replay. Do not assume API HTTP 200 proves financial reconciliation. Avoid using the client's internal retry key as an observable unless captured through an isolated authorized proxy.


</details>
