# Đánh giá mutation có chọn lọc

Kết quả: 5 KILLED, 0 SURVIVED/INVALID/EQUIVALENT/NOT RUN; điểm 5/5=100% chỉ cho năm mutation chọn sẵn. Thay đổi lần lượt dư nợ, kiểm tra chủ, cộng DISTINCT theo giá tài sản, biên DTI > thành >= và guard xóa khoản đã trả. Assertion bắt được lần lượt 50m thay 55m, HTTP 200 thay 404, LTV 60 thay 30, MEDIUM thay LOW và xóa mất payment. Mỗi nhóm có baseline trước/sau PASS; mutation chỉ trên bản sao với DB dùng một lần. Không tính lỗi setup/startup là kill; không coi mutation là lỗi thật mới.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# Phase 10 — Selected mutation testing

**Result: 5 KILLED, 0 SURVIVED, 0 INVALID, 0 EQUIVALENT, 0 NOT RUN.** The selected mutation score is **5 / (5 + 0) × 100 = 100%**. This evaluates five targeted fault types and does not measure the entire codebase.

All runs used actual loopback HTTP and PostgreSQL 16. Runtime source was copied into a disposable directory without `.env` or Git metadata; existing dependencies were referenced without installation. The main working source was never mutated. Each row was executed with one source change only, a passing selected baseline before mutation, and a passing clean-source rerun after restoring the changed file. Each of those three runs used its own fresh disposable database and backend.

| ID | Mutation | Existing selected cases | Specific failed assertion | Actual vs expected | Result |
|---|---|---|---|---|---|
| MUT-01 | Subtract principal twice from outstanding | TC-18 | post-payment balance | 50m vs 55m | KILLED |
| MUT-02 | Remove owner filter from owned-loan lookup | TC-02 setup, TC-04 | cross-user loan status | HTTP 200 vs 404 | KILLED |
| MUT-03 | Sum distinct asset values instead of distinct asset identities | TC-15 | two-asset API LTV percent | 60% vs 30% | KILLED |
| MUT-04 | Change DTI risk threshold `> .35` to `>= .35` | TC-26 | DTI threshold risk | MEDIUM vs LOW at exactly .35 | KILLED |
| MUT-05 | Remove new paid-loan hard-delete history guard | P08-02 | paid hard delete preserves existing payment records | HTTP 200, 0 payments vs 409, 1 payment | KILLED |

The individual mutation diffs and sanitized before/mutant/restored executions are in [mutation evidence](../evidence/regression/mutation_execution.json), with [CSV results](../manual-testing/mutation_test_results.csv). The original evaluation has been retained; there was no surviving mutant or post-survival assertion improvement.

The original Phase 08 P08-02 function stopped at a policy-investigation exception when it observed payment history disappearing. For this phase, the now-explicit history-preservation requirement is expressed as an assertion at that same point; the remaining existing case steps and preservation assertion are reused. This adapter applies identically to its clean and mutant runs and does not edit the historical runner or evidence. This ensures MUT-05 is detected by a business assertion rather than counting a diagnostic exception as a kill. Functional groups likewise reuse existing functions with controlled local routing/log/database configuration; historical CLI/output code is not executed.

All five clean baselines and all five restored baselines passed. Each failure occurred after valid synthetic setup and an actual business request; no startup or setup failure was counted as KILLED. Final source hashes confirmed restoration of the copied tree and preservation of all 36 runtime source files in the working tree. The 15 mutation databases/backends and source copy were cleaned up. See [cleanup records](../evidence/regression/cleanup.json), [source integrity](../evidence/regression/main_source_integrity.json), and [quality control](../evidence/regression/quality_control.json).

These mutations are synthetic test faults, not confirmed application defects. The result does not resolve eKYC/mobile/E2E blockers, approve soft-close policy or establish production readiness.


</details>
