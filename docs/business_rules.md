# Danh mục quy tắc nghiệp vụ

Có 20 quy tắc được chọn từ mã nguồn, đánh mã BR-01–BR-20. Nguồn triển khai là cơ sở thiết kế test nhưng chưa có xác nhận chính sách sản phẩm độc lập. P0/P1 là mức ưu tiên QA, không phải chứng nhận tuân thủ.

Các nội dung chính: mật khẩu 8 ký tự và tối đa 72 byte; phiên hợp lệ; cách ly chủ sở hữu; gốc tối thiểu 0.01, kỳ hạn 1–600; lãi suất và dư nợ hợp lệ; giới hạn vay tín chấp; liên kết tài sản đúng chủ; sinh kỳ cuốn chiếu; làm tròn/ngày cuối tháng; thanh toán nguyên kỳ và chống trùng; DTI/LTV; điểm/rủi ro; idempotency.

Giữ mã BR, tên hàm, biến JSON và trạng thái nghiệp vụ bằng tiếng Anh. Bảng bên dưới dùng mô tả tiếng Việt; tài liệu kỹ thuật gốc chứa điều kiện đầy đủ.

| Mã | Quy tắc | Ưu tiên |
|---|---|---|
| BR-01 | Độ dài mật khẩu | P0 |
| BR-02 | Xác thực và hiệu lực phiên | P0 |
| BR-03 | Cách ly quyền sở hữu | P0 |
| BR-04 | Kiểm tra số tiền gốc | P0 |
| BR-05 | Kiểm tra kỳ hạn | P0 |
| BR-06 | Kiểm tra lãi suất | P0 |
| BR-07 | Dư nợ gốc | P0 |
| BR-08 | Điều kiện vay tín chấp | P0 |
| BR-09 | Tạo và liên kết tài sản bảo đảm | P0 |
| BR-10 | Giới hạn LTV tài sản | P0 |
| BR-11 | Sinh kỳ trả nợ | P0 |
| BR-12 | Ngày đến hạn và làm tròn | P0 |
| BR-13 | Thanh toán thủ công toàn kỳ | P0 |
| BR-14 | Ngăn thanh toán trùng | P0 |
| BR-15 | Chuyển trạng thái sau thanh toán | P0 |
| BR-16 | DTI và dữ liệu còn thiếu | P0 |
| BR-17 | LTV theo tài sản khác ID | P0 |
| BR-18 | Giới hạn điểm tín dụng | P1 |
| BR-19 | Ngưỡng rủi ro tín dụng | P0 |
| BR-20 | Replay và payload không khớp | P0 |

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Business rules catalog

These 20 rules describe behavior inferred from source; none is asserted to be an independently approved product requirement. Project documents describe intent, but do not establish acceptance approval. Amounts are synthetic; source paths are relative to `Mobile_programming_api/`. P0 = critical; P1 = high supporting value.

| ID | Module | Rule | Input conditions | Expected behavior | Source | Origin | Risk | Priority |
|---|---|---|---|---|---|---|---|---|
| BR-01 | Authentication | Password length | Registration or password change | 8 characters minimum, at most 72 UTF-8 bytes | src/services/auth.service.js:password | Implementation-derived; no independent approval | High | P0 |
| BR-02 | Authentication | Authentication and session validity | Login and protected requests | Valid active user and unrevoked session required; invalid token rejected | src/services/auth.service.js:authenticate; src/middlewares/auth.middleware.js | Implementation-derived; no independent approval | High | P0 |
| BR-03 | Authorization | Ownership isolation | User B requests or links user A resource | Owner-scoped lookup rejects foreign resource | src/services/loan.service.js:ownedLoan,linkCollateralToLoan; src/controllers/schedule.controller.js:ownedSchedule | Implementation-derived; no independent approval | High | P0 |
| BR-04 | Loans | Principal validation | Loan create: principal_amount | Finite number >= 0.01; invalid input rejected | src/services/loan.service.js:loanInput; src/utils/api.js:number | Implementation-derived; no independent approval | High | P0 |
| BR-05 | Loans | Term validation | Loan create: term_months | Integer from 1 through 600 | src/services/loan.service.js:loanInput | Implementation-derived; no independent approval | High | P0 |
| BR-06 | Loans | Interest rate validation | Loan create: interest_rate in percent | 0–100 inclusive; OTHER with no lender <=20 | src/services/loan.service.js:loanInput; src/config/constants.js | Implementation-derived; no independent approval | High | P0 |
| BR-07 | Loans | Outstanding principal | Create or edit remaining_principal | Create 0..principal; non-settlement direct change rejected | src/services/loan.service.js:loanInput | Implementation-derived; no independent approval | High | P0 |
| BR-08 | Loans | Unsecured eligibility | Unsecured CONSUMER/CREDIT_CARD active loan | Minimum income 3m, principal 5m–500m, <=3 active, total <=12x income and projected DTI <=0.60 | src/services/loan.service.js:validateUnsecuredLoanCapacity; src/config/constants.js | Implementation-derived; no independent approval | High | P0 |
| BR-09 | Collateral | Collateral creation and linking | Owned asset and loan | Valid asset type/value and owner; linked row created | src/controllers/loan.controller.js:addCollateral,linkCollateral | Implementation-derived; no independent approval | High | P0 |
| BR-10 | Collateral | Collateral LTV cap | Single-asset enforced create or shared asset link | Debt <= asset value and type cap: real estate .80, vehicle .70, savings .95, other .70 | src/services/loan.service.js:linkCollateralToLoan | Implementation-derived; no independent approval | High | P0 |
| BR-11 | Schedules | Installment generation | New active loan | Create first installment; subsequent installments created after payment when needed | src/services/loan.service.js:buildSchedule,createLoan; src/controllers/schedule.controller.js:markAsPaid | Implementation-derived; no independent approval | High | P0 |
| BR-12 | Schedules | Dates and rounding | Month-end and fractional amortization | Cap day to month end and round amounts to two decimal places | src/services/loan.service.js:addMonths,buildSchedule | Implementation-derived; no independent approval | High | P0 |
| BR-13 | Repayment | Full manual repayment | Owned pending schedule on active/overdue loan | Insert payment for total, mark paid and reduce outstanding by scheduled principal atomically | src/controllers/schedule.controller.js:markAsPaid | Implementation-derived; no independent approval | High | P0 |
| BR-14 | Repayment | Duplicate repayment prevention | Second request for paid schedule without replay | 409 and no second payment | src/controllers/schedule.controller.js:markAsPaid | Implementation-derived; no independent approval | High | P0 |
| BR-15 | Repayment | Payment state transitions | Pay last or non-final installment | PAID schedule; non-final creates next installment; zero debt closes loan | src/controllers/schedule.controller.js:markAsPaid; src/services/loan.service.js:refreshLoanStatus | Implementation-derived; no independent approval | High | P0 |
| BR-16 | Credit | DTI and missing data | Income and next unpaid schedules | Sum next dues / positive income; unknown if income or required due missing | src/services/credit.service.js:calculateProfile | Implementation-derived; no independent approval | High | P0 |
| BR-17 | Credit | LTV with distinct assets | Active secured loans and collateral values | Secured debt / distinct linked asset values; null if no value | src/services/credit.service.js:calculateProfile | Implementation-derived; no independent approval | High | P0 |
| BR-18 | Credit | Credit score bounds | Recalculate with known DTI | Score clamped 300–850; insufficient DTI yields null | src/services/credit.service.js:calculateProfile | Implementation-derived; no independent approval | Medium | P1 |
| BR-19 | Credit | Credit risk thresholds | DTI, overdue, LTV | HIGH >.5 DTI or overdue or >.85 LTV; MEDIUM >.35 DTI or >.70 LTV; else LOW; unknown if DTI missing | src/services/credit.service.js:calculateProfile | Implementation-derived; no independent approval | High | P0 |
| BR-20 | Idempotency | Replay and mismatch | Same user, route, key and payload | Key optional, length 8–128; replay response, different payload 422, in-flight 409 | src/middlewares/idempotency.middleware.js:idempotencyMiddleware | Implementation-derived; no independent approval | High | P0 |


</details>
