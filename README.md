# Quản lý quân số và huấn luyện – V2.0

## Tính năng
- Đăng nhập JWT và phân quyền `admin`, `editor`, `viewer`.
- Hồ sơ quân nhân: thêm, sửa, tìm kiếm.
- Điểm danh theo ngày, cập nhật trạng thái từng người.
- Nội dung/kế hoạch huấn luyện.
- Nhập điểm theo quân nhân và nội dung.
- Tự động tính điểm trung bình từng người; xếp loại: Giỏi (>=9), Khá (>=7), Đạt (>=5), Chưa đạt (<5).
- Báo cáo quân số theo khoảng ngày, thống kê theo đơn vị.
- Báo cáo huấn luyện theo nội dung và từng quân nhân.
- Xuất CSV tương thích Excel.
- Nhật ký thao tác cơ bản và API quản lý tài khoản.

## Chạy thử trên Windows
Cần Python 3.11+.
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
$env:INITIAL_ADMIN_PASSWORD="MatKhauManh-CanDoi"
$env:SECRET_KEY="chuoi-bi-mat-ngau-nhien-dai-hon-32-ky-tu"
uvicorn main:app --host 127.0.0.1 --port 8000
```
Mở `http://127.0.0.1:8000`. Tài khoản `admin`, mật khẩu là giá trị `INITIAL_ADMIN_PASSWORD` đã đặt. Tài liệu API tại `/docs`.

## Triển khai nhiều người dùng
1. Chỉ triển khai trên máy chủ nội bộ hoặc hạ tầng đã được cơ quan/đơn vị phê duyệt.
2. Cài Docker và Docker Compose.
3. Sao chép `.env.example` thành `.env`, đặt mật khẩu mạnh ngẫu nhiên cho DB, SECRET_KEY và admin.
4. Chạy `docker compose up -d --build`.
5. Cấu hình HTTPS reverse proxy, firewall, sao lưu PostgreSQL và kiểm thử khôi phục.
6. Tạo tài khoản cá nhân qua API `/docs` bằng tài khoản admin; không dùng chung tài khoản.

## An toàn thông tin
Đây là bản ứng dụng mẫu, chưa được chứng nhận hoặc phê duyệt để lưu dữ liệu quân sự, bí mật nhà nước hay dữ liệu mật. Không nhập dữ liệu mật hoặc thông tin định danh nhạy cảm. Chỉ sử dụng dữ liệu thử nghiệm hoặc dữ liệu đã được phép trên hạ tầng được đơn vị phê duyệt. Trước vận hành thật cần rà soát pháp lý, phân quyền, bảo mật, sao lưu, nhật ký và kiểm thử bởi bộ phận CNTT/an toàn thông tin.
