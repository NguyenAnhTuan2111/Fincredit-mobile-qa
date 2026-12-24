# Tổng hợp thiết kế kiểm thử

Thiết kế có 20 quy tắc, 26 ca chức năng và 8 ca Android. Ở snapshot Phase 03, cả 34 ca mới đều NOT RUN; trạng thái hiện tại được theo dõi ở CSV/RTM và báo cáo giai đoạn tương ứng. Ba luồng E2E tái sử dụng ca đã có, không cộng thành test case mới.

Oracle tài chính: gốc 60m, lãi 12%/năm, 12 tháng, dư nợ giảm dần; kỳ đầu 5m gốc + .6m lãi = 5.6m; còn 55m; kỳ sau 5.55m. Ngày bắt đầu 2027-01-31, trả ngày 31: hạn 2027-02-28 rồi 2027-03-31. Khoản 100.01/3 có gốc 33.34, 33.34, 33.33; lãi đầu 1.00; tổng đầu 34.34; còn 66.67.

DTI=5.6m/20m=.28; LTV=60m/100m=.60 và 60m/200m=.30 với hai asset_id. Điểm fixture không có lịch sử là 794; thu nhập 0 cho null/UNKNOWN. DTI đúng .35 là LOW, vừa trên .35 MEDIUM, đúng .50 MEDIUM, vừa trên .50 HIGH.

Mất mạng không tự chứng minh commit; cần proxy xác định thời điểm và snapshot DB. Tự cập nhật Socket.IO phải phân biệt với manual refresh. File CSV là nguồn dữ liệu của workbook.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Test design summary

Twenty implementation-derived business rules, 26 functional cases and 8 Android cases are designed. At the end of Phase 03 all 34 new cases were NOT RUN; Phase 04 execution status is maintained in the CSV and execution report. Previous Phase 02 smoke results remain separate. Fifteen API specification entries and eight read-only database verification specifications support execution; three E2E workflows link existing cases. One API entry can contain several variants and one functional case can cover several rules.

Design techniques: equivalence partitioning, boundary-value analysis, decision tables, state transitions, positive/negative testing and risk-based testing. The RTM links all 20 selected rules to at least one designed case: **20/20 = 100% design coverage**, not execution coverage. All 19 selected P0 rules have at least one designed case; this does not establish comprehensive boundary or real-device coverage. At the Phase 03 design snapshot rule execution coverage was **0/20**; Phase 02 smoke evidence is reported separately. Uncovered high-priority rules among the selected catalog: none. Depth gaps remain for every unsecured-capacity dimension, concurrency, precise money rounding, credit score extrema and other endpoint families.

## Independent financial oracle

L1 is an OTHER loan with a synthetic lender, 60,000,000 principal, 12% annual reducing rate, 12 months, start 2027-01-31, payment day 31; use only before the first due date and with a fresh user. Expected first principal 60m / 12 = 5m; first interest 60m × .12 / 12 = 0.6m; first total 5.6m; remaining debt after paying first = 55m. Next interest = 55m × .12 / 12 = 0.55m; next total = 5.55m. The first due date is 2027-02-28 and second 2027-03-31. For a separate 100.01 principal, 12% reducing-rate, 3-month loan, independently round 100.01 / 3 = 33.3366… to 33.34; first interest 100.01 × .12 / 12 = 1.0001 rounds to 1.00; first total is 34.34 and remaining balance 66.67. After two 33.34 principal payments, the final principal is 33.33. The database initially contains only the first schedule, not all twelve. For independent verification, calculations above are derived from test inputs, not copied output.

With income 20m, first obligation 5.6m gives DTI .28 (API: 28.00%). With secured debt 60m and one 100m asset LTV .60 (API 60.00%); with two distinct 100m assets, LTV .30 (API 30.00%). With .28 DTI, no card utilization, no due/paid history and LTV <= .70, the score oracle is 850 − 200×.28 = 794. The score is bounded at 300–850. For risk threshold case, 5.6m / 16m = .35 (LOW); 5.6m / 15,999,999 > .35 (MEDIUM); 5.6m / 11.2m = .5 (MEDIUM); 5.6m / 11,199,999 > .5 (HIGH). No overdue data or LTV should override the DTI thresholds. Comparisons use raw calculation before database rounding and stored risk; displayed percentages can round equal at boundaries.

## Mobile interruption design

`payment_schedule_controller.dart:markAsPaid` blocks repeated taps while paying and reloads on success. `api_client.dart` generates an idempotency key per request and reuses it within its retry closure; a new manual action may have a new key. Backend paid-state validation still guards repeated payments. A proxy is needed to prove sent/rejected/committed-response-lost states; an offline toggle alone cannot prove server commit timing. Realtime driver reconnects, but a reconnect itself is not assumed to force a refresh: verify an event or use manual refresh before reconciliation. Do not assert recovery or reconnect success without execution.

## Artifact consistency

The four CSVs are authoritative for case IDs, statuses, results and defects. The workbook is a formatted snapshot generated from those same rows; regenerate or update it whenever CSV results change. API/database specs and E2E flows are design references, not executed results. Historical Phase 02 pass results and timeouts remain in their original evidence.


</details>
