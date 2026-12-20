---
name: cap-nhat-so-do
description: Đợt 2 – nhập số đo thật (thước cặp) cho các chi tiết đã dựng từ ảnh, đánh dấu đã đo, rồi dựng lại chi tiết → cụm lắp → bản vẽ lắp → đồ gá. Dùng khi người dùng nói "đã có số đo", "cập nhật kích thước", "số đo chi tiết", measurements, hoặc gửi danh sách kích thước.
---

# Cập nhật số đo (đợt 2)

Trả lời tiếng Việt, ngắn. Lệnh chạy từ gốc repo. `PY` = đường dẫn trong file `.python-path` (do `setup.ps1` ghi). Bash: `PY=$(tr -d '\r' < .python-path)`; PowerShell: `$PY = (Get-Content .python-path -Raw).Trim()`. Chưa có file → chạy `powershell -ExecutionPolicy Bypass -File setup.ps1` trước.
Nguồn số đo: tin nhắn của người dùng hoặc `san-pham/<ma-sp>/so-do.md` (viết tự do, ví dụ
"thân: dài 120, rộng 80, dày 10; lỗ vít Ø6,6 cách mép 15 và 15").

1. Đọc spec `chi-tiet/<ma-ct>/part.json` của chi tiết được nhắc. Ánh xạ từng số đo vào feature `id`
   và tham số (`size`, `d`, `at`, `depth`…). Đổi "cách mép" sang tọa độ `at` theo gốc của spec.
   Số đo mơ hồ (không rõ feature nào, hoặc trái với hình dạng) → hỏi lại trong **một** tin nhắn,
   kèm cách đo đề xuất. Không đoán.
2. Sửa giá trị, thêm tên tham số vào `"meas"` của feature (chỉ tham số đã thực sự đo). Feature có
   `mirror`/`array`: một số đo đúng cho mọi bản sao đối xứng.
3. Dựng lại theo thứ tự, dừng ở bước báo ERROR:
   - mỗi chi tiết đã sửa: `"$PY" tools/part/build.py <part.json> <out>` (dòng `ĐO: x/y`);
   - cụm: `"$PY" tools/assembly/assembly.py san-pham/<ma-sp>/cum-lap/assembly.json san-pham/<ma-sp>/cum-lap/out`
     – `WARN lệch` giờ thường là số đo sai/đọc nhầm → hỏi người dùng đo lại chỗ đó;
   - nếu `trang-thai.md` đã có phương án đồ gá được chọn → skill `do-ga` bước B8.
4. Báo: số tham số đã đo / còn ước lượng cho từng chi tiết, kích thước còn thiếu để dựng đồ gá chi
   tiết (nếu có), các file đã dựng lại. Cập nhật `trang-thai.md`.
