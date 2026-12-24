# Phase 10 — Retest và hồi quy

Hoàn thành phạm vi cục bộ: BUG-001 VERIFIED/CLOSED. Thêm guard payment và FOR UPDATE trên khoản vay trong transaction, giữ quyền sở hữu và xóa khoản chưa trả. Developer PGlite 2/2 PASS riêng; QA PostgreSQL thực có 6 nhóm PASS bao phủ 7 mục tiêu. Hồi quy 26/26 PASS, 165 request và 552 assertion thuộc runner; nâng cao bị ảnh hưởng 6 PASS/1 BLOCKED. Hai thứ tự tranh chấp đều có bằng chứng hai PID chờ khóa. Năm mutant đều KILLED; 144 kiểm tra cấu trúc đạt, 52 tệp lịch sử nguyên vẹn, 17 môi trường tạm dọn sạch. Backend port 3000 chưa reload trong Phase 10, đã được restart và xác nhận sau ở Phase 11.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Phase 10 — Defect verification and regression

**Status: COMPLETE for the requested local regression and selected mutation scope.** BUG-001 is **VERIFIED / CLOSED** after developer tests and separate real-PostgreSQL QA retests. This does not complete the blocked mobile/E2E workflows or constitute release approval. Executed 2026-12-24, Asia/Ho_Chi_Minh.

## Root cause and minimal fix

`deleteLoan` previously issued a hard `DELETE FROM loans` with only an owner filter. The schema's loan-to-schedule and schedule-to-payment `ON DELETE CASCADE` relationships then removed recorded payment history. Phase 08 reproduced this twice. The frontend already guarded against this operation, but the backend did not.

The only runtime source change is in `src/controllers/loan.controller.js`: within its existing transaction, select the owned loan `FOR UPDATE`, check for an actual payment joined through that loan's schedules, and reject hard deletion with the existing HTTP 409 error convention before changing notifications or financial rows. The existing owner-filtered delete remains in place. The loan lock is acquired before schedule operations, matching repayment's lock order. Under the existing PostgreSQL READ COMMITTED transactions, a deletion waiting on a repayment's loan lock checks history after that repayment commits. A deletion that commits first causes the competing payment's loan lookup to fail instead of recording a successful payment that could later disappear.

[Exact application source diff](../evidence/regression/bug001_source_fix.diff). No foreign-key cascade, payment calculation, soft-close policy or unrelated business logic was changed. The loan lock also serializes the existing soft-close path; no product-policy outcome for soft-close is asserted.

Developer evidence is separate: `node --test test/paid_loan_delete.test.js` passed **2/2** tests using PGlite and actual loopback HTTP. They cover partially/fully paid rejection, exact preservation, unpaid deletion and foreign-user rejection. [Developer result](../evidence/regression/developer_test_result.txt). The concurrency and independent QA conclusions below use actual PostgreSQL 16, not PGlite. Separate test implementations and execution environments were used by the same operator; no second human reviewer is implied.

## Independent QA retest

All six fresh-fixture QA groups passed; together they cover all seven requested retest objectives. [Actual HTTP responses, expected/actual assertions and complete financial snapshots](../evidence/regression/bug001_qa_retest.json).

| Group | Actual result |
|---|---|
| Partially repaid loan and subsequent repayment | Hard delete 409; complete loan/schedule/payment/link snapshots unchanged; next repayment 200, two payments and 50m outstanding |
| Fully repaid loan | Hard delete 409; CLOSED loan, schedules and recorded payment unchanged |
| Unpaid loan | Hard delete 200; loan, initial schedule and links absent; no payment history existed |
| Foreign-user deletion of paid loan | 404; owner's full financial snapshot unchanged |
| Repayment queued before deletion | Both backend transactions observed waiting on the held loan lock; pay 200, delete 409; one 5.6m payment retained, 55m outstanding |
| Deletion queued before repayment | Both backend transactions observed waiting on the held loan lock; delete 200, pay 404; no successfully recorded payment to lose |

Concurrency was coordinated by a separate PostgreSQL transaction holding only the synthetic loan row lock. The runner captured two distinct backend PIDs, active loan-lock SQL and PostgreSQL lock wait events before releasing that coordinator. This proves simultaneous in-flight server transactions and lock contention; the critical sections intentionally run serially. Two deterministic orderings are a focused safety check, not a load or exhaustive interleaving test.

## Regression results

[Regression CSV](../manual-testing/regression_test_results.csv) has **39 rows: 38 PASS, 1 BLOCKED**, divided into the following groups.

| Group | Result | Evidence |
|---|---|---|
| Existing corrected functional API/DB suite | 26 PASS; 165 recorded suite HTTP requests, 552 assertions, 0 failures | [Functional evidence](../evidence/regression/functional_regression.json) |
| BUG-001 QA groups | 6 PASS | [Retest evidence](../evidence/regression/bug001_qa_retest.json) |
| P08-01, 02, 04, 05, 06, 13 | 6 PASS | [Advanced evidence](../evidence/regression/advanced_regression.json) |
| P08-03 soft-close policy | BLOCKED; not rerun | Approved product rule still unavailable |

The 165 suite requests and 552 assertions include that runner's per-case fixture creation but exclude its separately recorded A/B registration/OTP setup, health probes, advanced tests, retests and mutation runs. Every functional fixture is newly registered for this phase; original case functions and their independent numerical assertions were reused. The corrected TC-02 and TC-07 implementations from Phase 08 are retained. Historical runner CLI/save paths were not invoked, so no old evidence was overwritten.

Affected advanced scenarios preserve paid-loan modification guards, reject paid hard deletion while retaining unpaid deletion, enforce ownership, roll back a real mid-payment failure, protect closed-loan repayment/replay, and recalculate DTI/LTV correctly. P08-05 used its own additional disposable database, forced an exception only after the transaction's payment insert existed, verified exact financial rollback, and removed its trigger/function/database/server.

No additional actual application defect was confirmed. Expected failures under deliberate mutations are test-suite observations, not newly reported application defects.

## Mutation evaluation

Five one-at-a-time mutations were tested on a disposable source copy, each with a fresh PostgreSQL database and loopback backend. Each selected clean baseline passed, its mutant was detected by a specific business assertion, and the restored clean baseline passed. **5 KILLED / 5 valid executed non-equivalent mutants = 100% selected mutation score.** [Detailed mutation report](mutation_testing_report.md). This score applies only to these five chosen changes.

## Preservation, configuration and cleanup

The baseline source tree for mutation experiments included the BUG-001 fix and the user's pre-existing edits. Hashes of all **36 runtime JavaScript files** remained unchanged throughout the experiments. Mutation diffs exist only in disposable copies/evidence. [Source integrity](../evidence/regression/main_source_integrity.json). Hash checks preserved **52 historical files**, including Phase 04/06/07/08/09 evidence and reports and the original result CSVs. The original Phase 08 P08-02 FAIL and both reproductions remain intact. BUG-001's original description/evidence remain, with CLOSED/VERIFIED added as the latest retest result. [Historical preservation](../evidence/regression/historical_preservation.json).

Sixteen primary disposable databases/backends were stopped and dropped, plus P08-05's additional rollback database/backend. Temporary triggers, copied source and private temporary backend logs were removed. The original QA PostgreSQL and port-3000 backend were left running; that pre-existing backend was not restarted to load the source change. All actual Phase 10 application verification ran against freshly started processes with the fixed source. No emulator actions or external provider workflows were run, no dependencies installed, and no commit or push performed.

CSV sources, RTM latest-phase columns and workbook regression/mutation tabs were synchronized. Final validation passed **144/144 structural checks**; LibreOffice opened and converted a workbook copy successfully (exit 0). The initial sandbox workbook-open attempt failed because of environment restrictions; its output is retained separately, and the temporary-profile retry succeeded. Final automated consistency checks, workbook-open verification, redaction checks and live cleanup observations are retained in [quality control](../evidence/regression/quality_control.json) and [final environment checks](../evidence/regression/final_environment_checks.json). Redaction uses selected patterns and field omission; it is not an exhaustive secret audit.

## Remaining limits and final reporting

The Phase 09 Android smoke remains **4 PASS / 1 BLOCKED**. All eight original mobile cases and three full mobile E2Es remain BLOCKED; their historical API/database subsets remain separate PASS results. The eKYC/provider/storage prerequisites and P08-03 product policy remain unresolved. No blocked mobile or unrelated provider workflow was rerun. The portfolio is ready for final reporting with these explicit limitations; it does not support full mobile completion or release sign-off. Phase 11 has not started.


</details>
