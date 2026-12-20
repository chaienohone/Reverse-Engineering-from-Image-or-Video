---
name: ghep-cum
description: Ghép các chi tiết đã dựng thành cụm lắp (assembly.json → STEP cụm cho Solid Edge, kiểm tra chồng lấn/đồng trục, so sánh với ảnh sản phẩm đã lắp, bản vẽ lắp PDF). Dùng khi người dùng nói "ghép cụm", "lắp ráp", "bản vẽ lắp", assembly, khi mọi chi tiết của sản phẩm đã có spec.
---

# Ghép cụm lắp + bản vẽ lắp

Trả lời tiếng Việt, ngắn. Lệnh chạy từ gốc repo. `PY` = đường dẫn trong file `.python-path` (do `setup.ps1` ghi). Bash: `PY=$(tr -d '\r' < .python-path)`; PowerShell: `$PY = (Get-Content .python-path -Raw).Trim()`. Chưa có file → chạy `powershell -ExecutionPolicy Bypass -File setup.ps1` trước.
Ảnh tham chiếu: `san-pham/<ma-sp>/anh/cum/` (không bao giờ `anh-goc/`).
File: `san-pham/<ma-sp>/cum-lap/assembly.json`, kết quả `san-pham/<ma-sp>/cum-lap/out/`.

## assembly.json
```json
{"name": "abc", "title": "Cụm ABC", "base": "than",
 "parts": [
   {"id": "than", "spec": "../chi-tiet/than/part.json", "color": "alu"},
   {"id": "nap", "spec": "../chi-tiet/nap/part.json", "color": "blue",
    "place": [{"rot": [["X", 180]], "align": {"a": "lo_vit#1", "b": "than.lo_vit#1"}, "offset": [0, 0, 0]}]}],
 "check_coaxial": [["nap.lo_vit#2", "than.lo_vit#2"]],
 "sequence": [{"step": 1, "parts": ["than"], "op": "đặt lên đồ gá"},
              {"step": 2, "parts": ["nap"], "op": "bắt vít từ trên xuống", "dir": [0, 0, -1]}]}
```
- `spec` tương đối với assembly.json. `base` = chi tiết nền (đặt lên đồ gá đầu tiên), đặt tại gốc.
- `place` là danh sách – mỗi phần tử một bản (số lượng = độ dài). Thứ tự: `rot` (các `[trục, độ]`
  quanh gốc, lần lượt) → `align`: tịnh tiến để điểm feature `a` (của chính chi tiết) trùng điểm
  feature `b` (`<chi_tiet>.<feature>[#k]`, chi tiết đã đặt trước) → cộng `offset`. Không `align` →
  cộng `at`. `#k` = bản sao thứ k của feature có `mirror`/`array` (k từ 1).
- Điểm của feature là `at` của nó: lỗ khoan từ mặt trên có `at` trên mặt đó → align lỗ-với-lỗ đặt
  hai mặt chạm nhau khi hai lỗ khoan từ hai mặt áp nhau.
- `check_coaxial`: mọi cặp lỗ/trục phải đồng trục khi lắp (thêm cặp thứ 2, 3… ngoài cặp đã align).

## Quy trình
1. Đọc ảnh cụm. Xác định chi tiết nền, vị trí và hướng từng chi tiết, cặp lỗ/mặt trùng nhau.
2. Viết assembly.json rồi chạy:
   `"$PY" tools/assembly/assembly.py san-pham/<ma-sp>/cum-lap/assembly.json san-pham/<ma-sp>/cum-lap/out --compare <ảnh cụm A>@az,el <ảnh cụm B>@az,el`
3. Xử lý: `ERROR ... chồng lấn` → sửa vị trí; `WARN ... lệch x mm` → tỉ lệ ước lượng giữa các
   chi tiết không khớp: sửa kích thước trong part.json (tin chi tiết có vật neo rõ hơn), dựng lại chi
   tiết, ghi vào `trang-thai.md`. Tối đa 2 vòng. Đọc `out/<name>_compare.png` và
   `out/<name>_ban_ve_lap.png` một lần.
4. Hỏi người dùng **một lần, một tin nhắn**: thứ tự lắp và thao tác ở mỗi bước (bắt vít, ép, tán, dán,
   kiểm tra…) kèm hướng lực. Ghi vào `sequence`, chạy lại bước 2.
5. Báo: đường dẫn `<name>_assembly.step` (Solid Edge mở thành .asm, Save As .par từng chi tiết),
   `<name>_ban_ve_lap.pdf`, dòng cuối (`SƠ BỘ` / `ĐÃ ĐO`), các điểm chỉnh tỉ lệ. Tiếp → skill `do-ga`.
