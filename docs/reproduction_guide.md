# Hướng dẫn xem và tái lập

Có thể xem test case, kết quả và bằng chứng mà không cần chạy ứng dụng. Kiểm tra tính nhất quán của bản portfolio bằng:

```bash
python3 tools/validate_portfolio.py
```

Lệnh kiểm tra artifact và ghi kết quả vào `evidence/publication/publication_validation.json`; không gọi API hay chạy test suite. Kiểm tra bí mật chỉ theo các mẫu được chọn, không đảm bảo phát hiện mọi thông tin nhạy cảm.

Để chạy lại kiểm thử thực tế cần quyền truy cập mã nguồn Flutter/Express tương thích, PostgreSQL, fixture tổng hợp và cấu hình QA riêng. Runner API trong repository là bản lịch sử, phụ thuộc đường dẫn và fixture của môi trường ban đầu, có thể tạo dữ liệu và ghi đè bằng chứng. Một số runner, validator và tài liệu vận hành theo giai đoạn đã được lưu ngoài bản công khai; cần khôi phục đúng bản lịch sử và kiểm tra các phụ thuộc trước khi chạy. Không khẳng định repository có thể tự tái lập suite chỉ bằng một lệnh.

Các truy vấn SQL cũng phụ thuộc schema và fixture tương ứng. Giữ bản sao bằng chứng lịch sử trước khi chạy lại và phân biệt kết quả mới với kết quả đã công bố.
