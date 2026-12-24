# Kiểm thử PostgreSQL

Các truy vấn dùng để kiểm tra tính toàn vẹn, đối chiếu số tiền và quan hệ khoản vay, lịch trả nợ, thanh toán trên dữ liệu QA tổng hợp.

- `functional_database_checks.sql` và `functional_database_results.csv`: kiểm tra và kết quả cho bộ chức năng gốc.
- `data_integrity_checks.sql`: kiểm tra tính toàn vẹn dữ liệu.
- `financial_reconciliation.sql`: đối chiếu tính toán tài chính.
- `constraint_checks.sql`: kiểm tra ràng buộc và rollback trên fixture riêng; có thao tác ghi tạm thời.
- `database_test_specifications.md` và `database_execution_results.csv`: đặc tả và kết quả lịch sử.

Các SQL phụ thuộc schema và fixture QA ban đầu; repository không cung cấp đủ ứng dụng hoặc dữ liệu để chạy độc lập. Kết quả lịch sử gồm 14 PASS và một kiểm tra lỗi ở cấp ứng dụng NOT RUN; khoảng trống đó được kiểm tra sau ở phạm vi riêng, không thay đổi kết quả lịch sử. Xem [báo cáo tổng kết](../reports/final_test_summary_report.md).
