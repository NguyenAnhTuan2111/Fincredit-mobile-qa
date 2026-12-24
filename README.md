# FINCREDIT

Kiểm thử ứng dụng quản lý tín dụng sử dụng Flutter Android, Express REST API và PostgreSQL. Nội dung chính gồm thiết kế test case, kiểm thử API, đối chiếu dữ liệu bằng SQL, báo cáo lỗi và kiểm thử lại sau sửa lỗi. Đã quan sát đăng nhập và hồ sơ trên Android; các luồng tài chính mobile còn bị chặn bởi hồ sơ/eKYC.

**Xem nhanh:** [Google Sheets — Test case & kết quả](https://docs.google.com/spreadsheets/d/1M-KFMwxJ7cbuqdwTxRUISnxCWRgvgxevfejOArR-3Cg/edit) · [Báo cáo tổng kết](reports/final_test_summary_report.md) · [BUG-001](manual-testing/bug_reports.csv).

## Phạm vi và công cụ

- Thiết kế test case từ hành vi ứng dụng và quy tắc đọc được trong mã nguồn; các quy tắc này chưa phải yêu cầu sản phẩm được phê duyệt độc lập.
- Kiểm tra HTTP status, nội dung response, quyền truy cập và dữ liệu PostgreSQL trước/sau thao tác.
- Đối chiếu số tiền thanh toán và dư nợ với phép tính kỳ vọng.
- Ghi nhận lỗi mất lịch sử thanh toán, kiểm thử lại và hồi quy bản sửa.
- Kiểm tra smoke trên máy ảo Android; tách kết quả này khỏi kiểm thử API/DB.

Công cụ đã dùng: Python để gửi HTTP request và kiểm tra kết quả, SQL/psql, PostgreSQL, Android Emulator/ADB và CSV/Google Sheets. Postman Collection là tài liệu thiết kế request, **chưa được chạy**; kết quả API được ghi nhận bằng Python và SQL.

Kiểm thử sử dụng môi trường QA cục bộ và dữ liệu tổng hợp. Thao tác thanh toán chỉ ghi nhận dữ liệu, không chuyển tiền thật.

## Thiết kế test case

Bộ gốc gồm **26 test case chức năng và 8 test case mobile**. RTM liên kết test case với 20 quy tắc nghiệp vụ đã chọn. Ví dụ thiết kế gồm dữ liệu hợp lệ/không hợp lệ, giá trị biên, người dùng khác chủ sở hữu và đối chiếu số tiền kỳ vọng.

[Test plan](docs/test_plan.md) · [Quy tắc nghiệp vụ](docs/business_rules.md) · [Functional cases](manual-testing/functional_test_cases.csv) · [Mobile cases](manual-testing/mobile_test_cases.csv) · [RTM](manual-testing/RTM.csv).

## Kết quả chính

| Phạm vi | Kết quả đã ghi nhận |
|---|---|
| Bộ chức năng ban đầu | 26 PASS |
| Hồi quy bộ chức năng sau sửa lỗi | 26 PASS; là cùng bộ ca được chạy lại |
| Retest BUG-001 | 6 nhóm PASS, bao phủ 7 mục tiêu xác minh |
| Android smoke | 4 PASS, 1 BLOCKED |
| Bộ mobile gốc | 8 BLOCKED |
| E2E mobile đầy đủ | 3 BLOCKED |

Kết quả API/DB không thay thế kết quả mobile. Ba subset E2E API–DB lịch sử PASS không có nghĩa E2E mobile đã hoàn thành. Ngoài bộ gốc còn có 22 kịch bản nâng cao riêng: ban đầu 20 PASS, 1 FAIL, 1 BLOCKED. FAIL gốc được giữ nguyên; kết quả retest sau sửa lỗi được ghi riêng.

[Kết quả hồi quy](manual-testing/regression_test_results.csv) · [Android smoke](manual-testing/smoke_test_results.csv) · [Kết quả theo lớp E2E](manual-testing/e2e_execution_results.csv).

## Ví dụ đối chiếu dữ liệu tài chính

Với fixture khoản vay dư nợ giảm dần 60 triệu VND, gốc kỳ đầu 5 triệu và lãi 0,6 triệu, số tiền thanh toán kỳ vọng là **5,6 triệu**. Sau thanh toán, dư nợ kỳ vọng là **55 triệu** và kỳ tiếp theo là **5,55 triệu**. Kiểm tra cả API response và dữ liệu PostgreSQL; đây là ví dụ tính toán theo fixture, không phải công thức áp dụng cho mọi khoản vay.

[Thiết kế kỳ vọng](docs/test_design_summary.md) · [Bằng chứng đối chiếu SQL](evidence/database/financial_reconciliation_sanitized.jsonl).

## Lỗi tiêu biểu — BUG-001

**Xóa khoản vay đã có thanh toán làm mất lịch sử thanh toán — High / P0 theo đánh giá QA của dự án.**

Sau khi ghi nhận thanh toán, gọi API xóa khoản vay vẫn nhận HTTP 200; khoản vay, lịch trả nợ và bản ghi thanh toán bị xóa theo quan hệ cascade. Đã tái hiện hai lần. Kỳ vọng bảo toàn lịch sử dựa trên mục tiêu kiểm thử và guard đã có ở frontend.

Sau bản sửa backend, yêu cầu xóa khoản vay đã có thanh toán trả **HTTP 409** và dữ liệu được giữ nguyên. Retest còn kiểm tra khoản chưa thanh toán, người dùng khác chủ sở hữu và khả năng thanh toán tiếp. Trạng thái lỗi hiện tại là **VERIFIED/CLOSED**.

[Báo cáo lỗi](manual-testing/bug_reports.csv) · [Bằng chứng FAIL gốc](evidence/advanced/advanced_execution.json) · [Retest QA](evidence/regression/bug001_qa_retest.json) · [Báo cáo hồi quy](reports/phase10_regression_report.md).

## Giới hạn và bằng chứng

Chưa hoàn thành UI tài chính mobile và E2E mobile do hồ sơ/eKYC. Chưa xác minh đầy đủ provider/storage bên ngoài, mọi endpoint hoặc khả năng chịu tải. Phạm vi phân tích API/database không phải tỷ lệ bao phủ thực thi. Portfolio chưa xác nhận ứng dụng sẵn sàng phát hành.

Các thử nghiệm chuyên sâu được lưu cùng bằng chứng lịch sử để truy vết, không dùng làm điểm giới thiệu chính: mutation có chọn lọc, fault injection, mất response có kiểm soát và tranh chấp giao dịch. Không suy rộng các thử nghiệm hữu hạn này thành đánh giá toàn bộ độ tin cậy, hiệu năng hoặc bảo mật hệ thống.

AI hỗ trợ đọc mã, viết test và tài liệu. Kết quả được dẫn tới bằng chứng HTTP/SQL/UI đã lưu; người trình bày cần tự đọc hiểu và giải thích các ca mình chọn. Kiểm thử phía phát triển và QA dùng triển khai/môi trường riêng nhưng cùng người vận hành, không có reviewer độc lập thứ hai.

## Tài liệu repository

| Thư mục | Nội dung |
|---|---|
| `docs/` | Test plan, nghiệp vụ, tổng quan, ma trận API và hướng dẫn tái lập |
| `manual-testing/` | Test case, RTM, bug report và kết quả CSV |
| `api-testing/` | Python runner lịch sử, Postman Collection và kết quả |
| `database-testing/` | SQL và kết quả đối chiếu dữ liệu |
| `mobile-testing/` | Helper kiểm thử mobile lịch sử |
| `evidence/` | Bằng chứng đã khử bí mật, giữ các kết quả lịch sử |
| `reports/` | Báo cáo tổng kết và báo cáo kỹ thuật chi tiết |
| `tools/` | Công cụ kiểm tra tính nhất quán portfolio |

[Hướng dẫn xem/tái lập](docs/reproduction_guide.md) · [Manifest công khai](docs/publication_manifest.txt) · [Kết quả kiểm tra artifact](evidence/publication/publication_validation.json).
