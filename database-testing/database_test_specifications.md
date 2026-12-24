# Đặc tả kiểm tra dữ liệu

Các nhóm DB kiểm tra: đúng chủ sở hữu và tham chiếu; lịch sinh kỳ; gốc/lãi/tổng/làm tròn; payment khớp schedule; số lần thanh toán và dư nợ; kỳ cuối đóng khoản; tài sản liên kết; DTI/LTV/điểm/risk; ràng buộc; transaction/rollback.

Dùng snapshot trước/sau có fixture xác định và oracle độc lập, không coi toàn bộ dữ liệu demo là kỳ vọng tài chính. Phân biệt DB rollback do ROLLBACK trực tiếp với application rollback sau lỗi giữa chừng. Với concurrency, lưu trạng thái DB cuối và giới hạn bằng chứng server/client.

DB-01–DB-09 đã có xác minh tích lũy; DB-10 lịch sử một phần được bổ sung bằng P08-05 và Phase 10. Phần kỹ thuật giữ query, điều kiện và nguồn gốc kỳ vọng.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Database verification specifications

Design specifications; see `phase04_verification_results.csv` for execution coverage. PostgreSQL only; run read-only queries against the isolated `fincredit_qa` database and synthetic IDs. SQL uses `:loan_id`, `:schedule_id`, `:user_id`, `:before_outstanding` as placeholders: replace with safely parameterized values in the chosen client; do not paste credentials or real data into evidence. Capture pre/post baselines for mutation scenarios. The schema generates schedules on a rolling basis: **do not expect all future installments at loan creation**. Numeric amounts are exact PostgreSQL DECIMAL; calculate independent expected results using the functional-case inputs.

| ID | Linked cases | Query or verification specification | Expected result |
|---|---|---|---|
| DB-01 | TC-04, TC-06, TC-07, TC-10, TC-11 | `SELECT loan_id,user_id,principal_amount,outstanding_amount,status FROM loans WHERE loan_id=:loan_id;` Compare with synthetic owner A and pre/post row counts scoped to the test ID. | Loan belongs only to intended owner; rejected operations add/change no relevant row; foreign user cannot retrieve it. |
| DB-02 | TC-06, TC-16 | `SELECT installment_number,principal_amount,interest_amount,total_amount,remaining_balance FROM payment_schedules WHERE loan_id=:loan_id ORDER BY installment_number;` Independently compute principal as 60m/12=5m, first interest as 60m×0.12/12=0.6m. | First row 5m principal, 0.6m interest, 5.6m total, 55m remaining; reconcile generated principal and remaining rather than summing nonexistent future rows. For TC-16 fractional loan, first principal 33.34, interest 1.00, total 34.34, remaining 66.67; final principal 33.33 after two payments. |
| DB-03 | TC-06, TC-17, TC-18 | `SELECT loan_id,installment_number,COUNT(*) FROM payment_schedules WHERE loan_id=:loan_id GROUP BY loan_id,installment_number HAVING COUNT(*)>1;` Inspect dates with `SELECT installment_number,due_date FROM payment_schedules WHERE loan_id=:loan_id ORDER BY installment_number;`. | Zero duplicate groups; for Jan 31, 2027 first due Feb 28, 2027 and after first payment second due Mar 31, 2027. |
| DB-04 | TC-18, TC-22 | `SELECT s.schedule_id,s.total_amount,p.paid_amount,p.payment_method,s.status FROM payment_schedules s JOIN payments p ON p.schedule_id=s.schedule_id WHERE s.schedule_id=:schedule_id;` | One MANUAL row; paid_amount equals schedule total; schedule PAID. |
| DB-05 | TC-18–TC-21 | `SELECT schedule_id,COUNT(*) AS payment_count FROM payments WHERE schedule_id=:schedule_id GROUP BY schedule_id;` Compare baseline. | Exactly one after first successful payment, replay and rejected repeat; zero for a request proven not committed. |
| DB-06 | TC-18–TC-22 | `SELECT l.outstanding_amount,l.status,s.principal_amount FROM loans l JOIN payment_schedules s ON s.loan_id=l.loan_id WHERE s.schedule_id=:schedule_id;` Compare with `:before_outstanding`. | After exactly one payment: outstanding = before − principal (60m − 5m = 55m); same after replay. One-term settled loan: 0 and CLOSED. |
| DB-07 | TC-12–TC-14 | `SELECT lc.loan_id,lc.asset_id,l.user_id AS loan_owner,a.user_id AS asset_owner FROM loan_collaterals lc JOIN loans l ON l.loan_id=lc.loan_id JOIN assets a ON a.asset_id=lc.asset_id WHERE lc.loan_id=:loan_id;` Check `assets.loan_id` for the same owner too. | Every linked pair belongs to same synthetic owner, no B-to-A pair; exactly one intended pair, rejected cap link absent. |
| DB-08 | TC-15, TC-23–TC-26 | Query input rows independently: `SELECT loan_id,outstanding_amount,status FROM loans WHERE user_id=:user_id;` and `SELECT s.loan_id,s.installment_number,s.due_date,s.total_amount,s.status FROM payment_schedules s JOIN loans l ON l.loan_id=s.loan_id WHERE l.user_id=:user_id ORDER BY s.loan_id,s.due_date,s.installment_number;` and `SELECT DISTINCT a.asset_id,a.asset_value FROM assets a JOIN loan_collaterals lc ON lc.asset_id=a.asset_id JOIN loans l ON l.loan_id=lc.loan_id WHERE l.user_id=:user_id AND l.status IN ('ACTIVE','OVERDUE') AND a.user_id=:user_id;` Compare with `SELECT monthly_income FROM users WHERE user_id=:user_id;` and `SELECT credit_score,dti_ratio,ltv_ratio,risk_level FROM credit_profiles WHERE user_id=:user_id;`. | Select earliest unpaid installment per active/overdue positive-outstanding loan, then manually sum / income. Count each distinct asset ID once, not each distinct numeric value. In isolated fixtures, DTI .28; one 100m asset gives LTV .60; two distinct 100m assets give .30. Compare risk to TC-26. For legacy `assets.loan_id` links include their asset IDs by union and deduplicate by asset ID. |

DB-08's simple link query covers fixtures created through `/collaterals/<id>/link`; the final sentence accounts for legacy-only links. Verify API and DB ratios use different units (percentage versus fraction). `DB-03` and the primary/foreign keys reduce but do not by themselves prove concurrency safety.


</details>
