# Reverse-Engineering-from-Image-or-Video

Dựng lại chi tiết cơ khí từ ảnh/video thành file STEP cho Solid Edge, ghép thành cụm lắp, xuất bản
vẽ lắp và thiết kế đồ gá lắp ráp – chạy trên máy của bạn qua **Claude Code desktop**.

## Cài đặt (một lần, trên Windows)
1. Hỏi IT: được cài Claude Code desktop + Python, và được gửi ảnh chi tiết (đã thu nhỏ) lên Claude.
2. Cài Claude Code desktop, clone repo này về máy.
3. Mở PowerShell trong thư mục repo và chạy:
   ```powershell
   powershell -ExecutionPolicy Bypass -File setup.ps1
   ```
   Thấy `ready` và `PYTHON=...` là xong.

## Cách dùng
Mở repo trong Claude Code desktop rồi nhắn, ví dụ:
- "Tạo sản phẩm mới mã ABC, gồm 3 chi tiết: thân, nắp, giá đỡ" → Claude tạo thư mục và hướng dẫn
  chụp ảnh. Bạn chép ảnh/video vào `san-pham/ABC/anh-goc/<chi-tiết>/` và `anh-goc/cum/`.
- "Đã chép ảnh xong" → ảnh được thu nhỏ trên máy (video không bao giờ gửi đi).
- "Dựng chi tiết thân" → STEP + ảnh so sánh.
- "Ghép cụm" → STEP cụm (mở thành .asm trong Solid Edge) + bản vẽ lắp PDF.
- "Thiết kế đồ gá" → 2 phương án (bản vẽ SƠ BỘ). Chọn A hoặc B.
- Khi có số đo: "Đã có số đo: thân dài 120, …" → mọi thứ được dựng lại; đồ gá STEP chỉ được dựng khi
  các kích thước định vị đã đo.

## Dữ liệu
Mọi thứ của sản phẩm nằm trong `san-pham/` **trên máy bạn** – thư mục này không được đưa lên GitHub.
Ảnh gửi cho Claude: 1600 px, đã xóa EXIF/GPS, thường 3–5 MB mỗi chi tiết.
