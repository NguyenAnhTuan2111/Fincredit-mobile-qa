# Báo cáo tổng kết kiểm thử FINCREDIT

Phạm vi API/DB cục bộ đã hoàn thành; BUG-001 VERIFIED/CLOSED; chưa đủ xác nhận phát hành. Đã phân tích 61 thao tác API, 21 bảng và 20 quy tắc suy ra từ mã. Bộ gốc 26 chức năng + 8 mobile; 22 nâng cao tách riêng. Phase 08: 20 PASS/1 FAIL/1 BLOCKED. Phase 10: 26 chức năng PASS, 6 nhóm retest PASS, 6 nâng cao PASS/P08-03 BLOCKED. 5/5 mutant KILLED chỉ trong mẫu đã chọn. Android smoke 4 PASS/1 BLOCKED; 8 mobile và 3 full mobile E2E BLOCKED; 3 subset API–DB lịch sử PASS. Postman 31 request chưa chạy. Phase 11 đã restart đúng backend, xác minh 409 và dữ liệu không đổi bằng fixture mới; không chạy lại suite. Giới hạn còn lại: eKYC/provider/storage, UI tài chính mobile, full E2E, soft-close, nhiều họ API chưa kiểm thử và concurrency hữu hạn.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Final Test Summary — FINCREDIT

**Final status: scoped local API/database testing completed; mobile financial coverage remains incomplete.** BUG-001 is VERIFIED/CLOSED. The portfolio is ready for review and publication after approval of its sanitized public-file manifest. This is not release approval. Execution evidence: 2026-12-24, Asia/Ho_Chi_Minh.

## System, scope and method

The system is a Flutter Android app calling an Express REST API, with PostgreSQL 16 and Socket.IO/LISTEN-NOTIFY events. Analysis identified 61 logical method/path operations and 21 tables. Conditional external providers were excluded from local execution. All financial test fixtures were synthetic; manual repayments record information rather than transfer funds.

Testing combined risk-based selection, boundary values, equivalence classes, decision tables, state transitions, independent arithmetic, HTTP response checks and PostgreSQL before/after snapshots. Twenty selected rules are implementation-derived, not independently approved product policy. The original design comprises 26 functional and 8 mobile cases; 22 advanced scenarios are separate. Retests, requests, assertions, concurrency trials and mutations are not additional unique cases. The RTM maps all 20 rules to cases: 15 have fully executed original case sets and 5 remain partial.

## Reconciled results

| Snapshot / execution layer | Verified result | Primary evidence |
|---|---|---|
| Phase 04 original functional | 26 PASS | [Original execution](../evidence/functional/api_run_sanitized.json) |
| Phase 08 advanced | 20 PASS, 1 FAIL, 1 BLOCKED | [Original advanced evidence](../evidence/advanced/advanced_execution.json) |
| Phase 10 functional regression | 26 PASS; 165 suite requests, 552 assertions, 0 failed | [Regression evidence](../evidence/regression/functional_regression.json) |
| Phase 10 defect retest | 6 groups PASS, covering 7 objectives | [QA retest](../evidence/regression/bug001_qa_retest.json) |
| Affected advanced regression | P08-01/02/04/05/06/13 PASS; P08-03 BLOCKED | [Advanced regression](../evidence/regression/advanced_regression.json) |
| Android smoke | 4 PASS, 1 BLOCKED | [Smoke CSV](../manual-testing/smoke_test_results.csv) |
| Original mobile / full mobile E2E | 8 BLOCKED / 3 BLOCKED | [Mobile cases](../manual-testing/mobile_test_cases.csv), [E2E layer results](../manual-testing/e2e_execution_results.csv) |
| Historical API-to-PostgreSQL E2E subsets | 3 PASS | [Subset evidence](../evidence/mobile-initial/api_db_subset_sanitized.json) |
| Selected mutation evaluation | 5 KILLED / 5 valid selected mutants | [Mutation evidence](../evidence/regression/mutation_execution.json) |
| Postman collection | 31 requests designed; not executed | [Collection](../api-testing/FINCREDIT.postman_collection.json) |

The advanced historical P08-02 **FAIL** remains unchanged; its latest Phase 10 retest is **PASS**. P08-03 remains BLOCKED because soft-close policy lacks approval. The 165 requests/552 assertions describe the Phase 10 functional runner only, excluding its separate A/B setup, health checks and other groups. Machine-readable figures are in [final metrics](../evidence/publication/final_metrics.json).

## API and PostgreSQL verification

The 61-operation matrix is an analyzed inventory, not an executed-coverage percentage. Its retained Phase 08 classification is 3 TESTED, 17 PARTIALLY TESTED, 3 SETUP ONLY and 38 NOT TESTED. API aliases are not counted twice. Later focused retests do not establish broad coverage of untested endpoint families. [Coverage matrix](../docs/api_coverage_matrix.csv).

PostgreSQL checks covered financial records, ownership, foreign keys, orphan and duplicate detection, constraints and rollback. Phase 05's historical database table has 14 PASS rows and one application-fault NOT RUN row; the latter gap was subsequently addressed by P08-05 and its Phase 10 regression on real PostgreSQL. It is not silently rewritten as a Phase 05 result. Historical DB-01–09 verification and partial DB-10 coverage are described in [Kết quả kiểm thử database](../database-testing/database_execution_results.csv). No claim is made that every field or constraint in all 21 tables was exhaustively tested.

## Financial, transaction and concurrency outcomes

Independent arithmetic reconciled 60m opening principal, 5m first principal and 0.6m interest, a 5.6m first payment, 55m remaining principal and 5.55m next installment. Fractional fixtures checked rounding and final remainder conservation; month-end fixtures checked February and rolling dates. DTI 28% and LTV 60%/30% were verified against stored fractions .28/.60/.30 and distinct collateral identities. Risk tests covered values exactly at and just above .35/.50 DTI; missing income remained unknown. These are application calculations, not regulatory validation.

Real PostgreSQL application-level rollback was tested after payment insertion with a scoped temporary trigger in a separate disposable database. Controlled response loss verified backend commit before a local proxy discarded the response; retries retained one payment and principal reduction. This establishes API-level recovery only. [Phase 08](phase08_execution_report.md).

Phase 05 payment trials demonstrated overlapping client intervals and consistent final records, without proving simultaneous server execution. Phase 10 went further for BUG-001: two backend PIDs were observed waiting for the same loan lock before coordinator release. Pay-first produced pay 200/delete 409 with retained history; delete-first produced delete 200/pay 404 without a successful payment. These bounded orderings verify serialization in those trials, not load behavior or all races.

## BUG-001 lifecycle and regression

Advanced exploration reproduced twice that hard-deleting a paid loan returned 200 and cascaded away its schedules and recorded payment. The expected preservation rule was supported by the app's existing deletion guard and the stated financial-history objective. Root cause: backend deletion lacked the history check.

The minimal fix locks the owned loan before checking recorded payments and returns 409 for paid hard deletion within the same transaction. Foreign ownership and valid unpaid deletion are preserved; foreign-key cascades and soft-close policy were not changed. [Source diff](../evidence/regression/bug001_source_fix.diff).

Developer PGlite tests passed separately from fresh real-PostgreSQL QA checks. Six QA groups cover partial/full payment rejection, exact non-mutation, unpaid deletion, foreign deletion, repayment after rejection and both concurrent orderings. All 26 functional regressions and six affected advanced regressions passed. BUG-001 is CLOSED with VERIFIED retest evidence; no additional actual defect was confirmed. Developer and QA execution were separated by implementation/environment, using the same operator rather than a second independent reviewer. [Defect record](../manual-testing/bug_reports.csv), [Phase 10 report](phase10_regression_report.md).

## Selected mutations and Android observations

Five mutations changed outstanding arithmetic, ownership filtering, equal-value collateral deduplication, a DTI boundary and paid-delete protection. Each selected baseline and restored baseline passed; each mutant failed a specific business assertion. Score: 5/(5+0) = **100% for these five selected mutations only**. No startup/setup failure was counted as a kill; deliberate mutations are not application defects. [Mutation report](mutation_testing_report.md).

Android smoke confirmed launch/login controls, local QA authentication including OTP and profile income matching PostgreSQL. The main financial UI remains blocked by incomplete profile/eKYC. MT-07 observed session revocation and return to login but did not capture the required protected-request denial; it remains BLOCKED. No API-level PASS was substituted for a complete mobile flow. [Kết quả Android smoke](../manual-testing/smoke_test_results.csv).

## Final environment, preservation and QA conclusion

Phase 11 verified the identified existing QA process, private configuration, loopback listener and database before restarting only that backend. A newly registered synthetic fixture on port 3000 recorded one payment, then received 409 on hard delete with an unchanged PostgreSQL snapshot. Its session was logged out. Health remains connected; 21 tables were verified. This is a targeted loaded-fix confirmation, not another test suite or unique case. [Runtime evidence](../evidence/publication/runtime_verification.json).

Phase 10 passed 144 structural checks, preserved 52 historical files and cleaned 17 disposable database/backend environments. Final publication checks inspect relative links, CSV/workbook agreement, statuses, selected secret patterns, screenshots and the explicit public-file set. Original historical evidence stays private and unchanged; sanitized publication copies may normalize local paths. [Kết quả kiểm tra artifact công khai](../evidence/publication/publication_validation.json).

Remaining risks are unresolved eKYC/provider/storage prerequisites, blocked mobile financial and full mobile E2E flows, unapproved soft-close policy, untested endpoint families and bounded concurrency/mutation samples. The 31-request Postman collection was never executed. AI assisted test development, source inspection and writing; reported results require actual retained execution evidence. Final reporting is complete within this scope, with no claim of production or complete release readiness.


</details>
