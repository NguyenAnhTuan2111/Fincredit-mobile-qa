# Kế hoạch kiểm thử

Mục tiêu là xác minh các rủi ro tài chính và phân quyền quan trọng bằng HTTP, PostgreSQL và quan sát Android có bằng chứng. Dùng dữ liệu tổng hợp, môi trường QA cục bộ cô lập; không gọi production, không dùng CCCD thật hay chuyển tiền thật.

Thiết kế gốc: 26 ca chức năng và 8 ca mobile; 22 kịch bản nâng cao được ghi riêng. Kỹ thuật gồm EP, BVA, bảng quyết định, chuyển trạng thái và oracle độc lập. Truy vết bằng BR/TC/MT/P08, RTM, CSV và Excel.

PASS chỉ khi toàn bộ mục tiêu ca gốc được kiểm chứng; BLOCKED nếu thiếu điều kiện; không thay E2E mobile bằng kết quả API. Bản tổng kết cuối vẫn ghi 8 ca mobile và 3 E2E mobile BLOCKED. Không dùng tỷ lệ design coverage làm tỷ lệ thực thi hay quyết định phát hành.

> Bản trình bày tiếng Việt phục vụ đọc nhanh. Mở phần kỹ thuật gốc để xem toàn bộ bảng, điều kiện, số liệu và lệnh; kết quả lịch sử không thay đổi.

<details>
<summary>Tài liệu kỹ thuật gốc (English)</summary>

# FINCREDIT lean test plan

## Overview and objectives

FINCREDIT records synthetic personal loans, collateral, manual repayment status and credit health. The goal is to identify reproducible defects in critical authentication, financial calculations, ownership and state consistency. Manual payment is a bookkeeping action, not a funds transfer. Rules are implementation-derived pending product approval.

## Scope and methods

In scope: manual functional and Android-specific testing; REST API and PostgreSQL verification; integration across Flutter, Express, PostgreSQL and Socket.IO; financial calculations; basic authentication and authorization; targeted regression for changed or previously failed areas. Use equivalence partitions, boundary values, decision tables, state transitions, positive/negative cases and risk-based selection. Compare calculations to independent oracles and pre/post database state.

Out of scope: Appium, real bank transfers, production systems or customer data, external OCR/eKYC/R2/SMTP/FCM providers, performance/load testing, and claims of regulatory compliance. Frame skips are not a performance test.

## Environment and test data

Dedicated local PostgreSQL 16 QA cluster; Express on `http://127.0.0.1:3000/api/v1`; Android emulator uses `http://10.0.2.2:3000/api/v1`. A and B are independent synthetic users; additional fresh synthetic users isolate financial fixtures. Original environment setup and fixture details are retained outside the public repository; credentials, OTPs and tokens remain private. At Phase 03 check backend/DB were responsive, but no emulator was attached. App was previously built and launched. Limited emulator storage and temporary `/tmp` cluster persistence may affect execution.

## Risk and entry criteria

P0 first: authentication, ownership, schedules, payment atomicity/retry, outstanding balance, DTI/LTV. P1: resilience and scoring. Entry: confirm local health and DB socket, validate fixture ownership and target URL, device boot for mobile, and record initial state. Consult the case CSV for current execution status. For network response-loss scenarios, a controlled local proxy and sanitized request/commit evidence are required; otherwise mark BLOCKED rather than guessing whether a request was sent.

## Exit criteria and reporting

Complete prioritized cases or record NOT RUN/BLOCKED with reason; reconcile API and database for every executed payment flow; retest confirmed fixes and perform targeted regression; record reproducible evidence and open defects. Sprint completion is not equivalent to production sign-off. Report each actual failure with unique ID, sanitized steps, expected/actual, environment, severity, priority and evidence in `bug_reports.csv`; never invent a defect. Actual results and status must be updated in CSV first and synchronized to the workbook; do not mark PASS from design alone.

Deliverables: business rules, case CSVs and workbook, API and database specifications, E2E flows, RTM, defect template, execution report and sanitized evidence. Known limits: no independent approved requirements, external integrations untested, no real money movement, local API/DB are temporary, Android UI smoke remains not run, test environment interruptions may prevent certain cases.


</details>
