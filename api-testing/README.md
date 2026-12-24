# Kiểm thử API

Bộ ca chức năng được thực thi bằng Python HTTP runner; kết quả được đối chiếu thêm với PostgreSQL. Postman Collection gồm 31 request đã thiết kế nhưng **chưa chạy**.

- `api_test_specifications.md`: phạm vi và đặc tả API.
- `api_execution_results.csv`: kết quả thực thi lịch sử.
- `FINCREDIT.postman_collection.json` và `local.environment.example.json`: collection và cấu hình mẫu, không chứa thông tin đăng nhập thực.
- `run_api_tests.py` và `runner_status.py`: mã runner lịch sử để tham khảo. Runner phụ thuộc ứng dụng, fixture và môi trường QA riêng; không thể chạy độc lập từ repository này và có thể ghi đè bằng chứng.

Xem [báo cáo tổng kết](../reports/final_test_summary_report.md) và [hướng dẫn tái lập](../docs/reproduction_guide.md).
