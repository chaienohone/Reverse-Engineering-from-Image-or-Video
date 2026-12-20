---
name: chuan-bi-anh
description: Tạo sản phẩm mới và chuẩn bị ảnh/video trên máy (thu nhỏ 1600 px, xóa EXIF/GPS, tách khung từ video) trước khi Claude xem. Dùng khi người dùng nói "sản phẩm mới", "tạo sản phẩm", "chuẩn bị ảnh", "tôi vừa chụp/quay xong", new product, prepare photos.
---

# Chuẩn bị ảnh (bước 0 – không gửi gì ra ngoài)

Trả lời tiếng Việt, ngắn. Lệnh chạy từ gốc repo. `PY` = đường dẫn trong file `.python-path` (do `setup.ps1` ghi). Bash: `PY=$(tr -d '\r' < .python-path)`; PowerShell: `$PY = (Get-Content .python-path -Raw).Trim()`. Chưa có file → chạy `powershell -ExecutionPolicy Bypass -File setup.ps1` trước.

**Quy tắc dữ liệu (bắt buộc):** KHÔNG BAO GIỜ đọc/mở file trong `san-pham/*/anh-goc/` (ảnh gốc, video).
Chỉ đọc ảnh trong `san-pham/*/anh/` – đã thu nhỏ bởi công cụ. Không `git add` gì trong `san-pham/`.

1. Hỏi mã sản phẩm (ví dụ `ABC`) và tên các chi tiết rời (mã ngắn không dấu: `than`, `nap`…) nếu chưa có.
2. Tạo thư mục:
   ```
   san-pham/<ma-sp>/anh-goc/<ma-ct>/   (một thư mục mỗi chi tiết)
   san-pham/<ma-sp>/anh-goc/cum/       (ảnh/video sản phẩm đã lắp hoàn chỉnh)
   san-pham/<ma-sp>/{anh,chi-tiet,cum-lap,do-ga}/
   san-pham/<ma-sp>/trang-thai.md      (bước hiện tại, điều chưa chắc, phương án đã chọn)
   ```
3. Nhắn người dùng chép ảnh/video vào đúng thư mục `anh-goc/...`, kèm cách chụp: 6 hướng thẳng
   (trước, sau, trái, phải, trên, dưới), máy cách ~50 cm rồi zoom; nền trơn tương phản; đặt thước
   hoặc đồng xu cạnh chi tiết; video thì quay chậm một vòng quanh chi tiết.
4. Khi người dùng báo đã chép xong, với mỗi thư mục con `X` của `anh-goc`:
   `"$PY" tools/prep/prep_images.py san-pham/<ma-sp>/anh-goc/X san-pham/<ma-sp>/anh/X`
5. Báo lại: số ảnh và số MB mỗi chi tiết (dòng `OK ...`), các `WARN` (video mờ, ít góc, > 10 MB)
   và đề nghị chụp bổ sung nếu cần. Ghi vào `trang-thai.md`: "Bước 0 xong".
   Tiếp theo dùng skill `dung-chi-tiet` cho từng chi tiết.
