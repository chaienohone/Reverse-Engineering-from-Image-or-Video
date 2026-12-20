---
name: do-ga
description: Thiết kế đồ gá lắp ráp cho một cụm lắp: đợt 1 (kích thước ước lượng) chỉ đưa 2 phương án nguyên lý dạng bản vẽ A4 đóng dấu SƠ BỘ; đợt 2 (đã đo) dựng STEP từng chi tiết đồ gá + STEP cụm đồ gá. Dùng cho "đồ gá", "jig", "fixture", "gá lắp", "đồ gá lắp ráp" của một sản phẩm trong san-pham/.
---

# Đồ gá lắp ráp cho cụm

Trả lời tiếng Việt, ngắn. Lệnh chạy từ gốc repo. `PY` = đường dẫn trong file `.python-path` (do `setup.ps1` ghi). Bash: `PY=$(tr -d '\r' < .python-path)`; PowerShell: `$PY = (Get-Content .python-path -Raw).Trim()`. Chưa có file → chạy `powershell -ExecutionPolicy Bypass -File setup.ps1` trước.
Đầu vào: `san-pham/<ma-sp>/cum-lap/out/<name>_assembly.step` (cụm) và `<name>_base.step` (chi tiết
nền), `sequence` trong `assembly.json`. Mọi file đồ gá nằm trong `san-pham/<ma-sp>/do-ga/` (không tạo thư mục ở gốc repo).
Không đọc mã công cụ: chép template JSON, sửa số, chạy lệnh.

**Cố định:** sản xuất loạt lớn, đế zero-point, 1 cụm mỗi lần gá, TCVN, khổ A4, khung tên chung, đúng
**2 phương án**. Mặc định **không kẹp/cam/nam châm/lò xo/chân không**: định vị và giữ bằng trọng lực +
chốt/bạc/thành tổ. Chỉ dùng kẹp khi thao tác cần (B1).

## B1 – Thao tác
Lấy từ `sequence` (thao tác + hướng lực từng bước). Thiếu → hỏi đúng một câu "Trên đồ gá này sẽ làm
thao tác gì?" (bắt vít từ trên xuống / ép-lắp chi tiết khác vào / tán-dán-hàn điểm / kiểm tra-đo).
- Lực hướng xuống (−Z) vào điểm tì → không kẹp.
- Lực ngang, nhấc lên (+Z), mô-men xoay, rung, hoặc nền không tự đứng vững → CẦN KẸP.

## B2 – Phân tích
`"$PY" tools/fixture/fixture.py analyze san-pham/<ma-sp>/cum-lap/out/<name>_base.step san-pham/<ma-sp>/do-ga/phan-tich` → đọc các dòng in (mặt phẳng, HOLE/BOSS,
ARC) và `san-pham/<ma-sp>/do-ga/phan-tich/part_views.png`. Ghi: kích thước bao, mặt tì, lỗ/vấu dùng định vị được (không định vị vào
lỗ ren), thành mỏng, chỗ các bước lắp tác động. Định vị **chi tiết nền**; đồ gá **không được va vào bất
kỳ chi tiết nào của cụm** (công cụ kiểm trên cả cụm) và không cản đường dụng cụ ở mọi bước.

## B3 – Định vị 3-2-1
Đúng 6 bậc tự do, không định vị thừa. Không kẹp → mỗi bậc giữ **cả hai chiều** bằng hình học (chốt/bạc
trong lỗ/vấu: một tròn + một trám/ô van; hoặc thành tổ khe hở 0,1 + vát dẫn 0,5×45°).
**A = tổ thả vào (thành)**, **B = chốt tì + chốt/bạc trên lỗ chức năng** (chính xác hơn).
Chống lắp ngược: nếu nền lắp xoay 180° hoặc lật được, thêm một chốt/khối bất đối xứng.

## B4 – Giữ/kẹp
Không kẹp: trọng tâm nằm trong vùng điểm tì +Z (công cụ kiểm cho cả **[nền]** lúc mới đặt và **[cụm]**
khi lắp đủ); mọi lực thao tác đẩy vào một điểm tì – đặt điểm tì ngay dưới mỗi điểm vít/ép.
CẦN KẸP: tối đa 2 kẹp nhanh (`toggle_v` ép xuống, `toggle_h` đẩy ngang) ở cả hai phương án, ép thẳng
vào điểm tì đối diện, không trên thành mỏng, không cản đường nạp/dụng cụ; ghi vào `clamps`.
Thao tác viên: nạp/lấy từ trên, chừa ≥ 15 mm hoặc rãnh ngón tay ở 2 phía đối diện.

## B5 – Vật liệu
Đế A6061-T6 anod cứng; khối định vị C45 / SKD11; chi tiết tiếp xúc là hàng mua tiêu chuẩn tôi cứng
(chốt tì DIN 6321 SUJ2, chốt ISO 8734, bạc SKD11 58 HRC); vít DIN 912 12.9; chốt định vị ISO 8734.

## B6 – Đế
Tọa độ = tọa độ cụm (mm). Mặt tì thường z=0; mặt trên tấm đế dưới phần lồi thấp nhất (thường z=−6,
đế dày 16). Zero-point: 2 `pull_stud` Ø20/M10 cách 100, đối xứng tâm X. Ít chi tiết tự chế, khối lăng
trụ, 1–2 lần gá gia công.

## B7 – Đợt 1: 2 phương án (luôn dừng ở đây khi còn kích thước ước lượng)
1. Chép `tools/fixture/templates/concepts_example.json` → `san-pham/<ma-sp>/do-ga/concepts.json`; đặt `"part"` = `"../cum-lap/out/<name>_assembly.step"`,
   `"base"` = `"../cum-lap/out/<name>_base.step"` (đường dẫn trong JSON tính từ chính file JSON), **`"preliminary": true`**. Chạy
   `"$PY" tools/fixture/fixture.py concepts san-pham/<ma-sp>/do-ga/concepts.json san-pham/<ma-sp>/do-ga/out` → sửa mọi dòng ERROR/WARN
   (giao cắt chi tiết, locator không chạm, trọng tâm ngoài vùng đỡ). Đọc MỘT ảnh `san-pham/<ma-sp>/do-ga/out/concept_B.png`,
   tối đa 1 vòng sửa.
2. Báo đường dẫn `san-pham/<ma-sp>/do-ga/out/concepts.pdf`; so sánh A với B ngắn gọn + đề xuất; hỏi chọn A hay B.
   **Dừng.** Ghi lựa chọn vào `trang-thai.md`.

## B8 – Đợt 2: đồ gá chi tiết (chỉ khi kích thước định vị đã đo)
1. Chép `tools/fixture/templates/fixture_example.json` → `san-pham/<ma-sp>/do-ga/fixture.json` (`part`/`base` như concepts.json); đưa components/locators
   (và clamps) của phương án đã chọn vào `fixture`, thêm vít `shcs` + 2 chốt định vị cho mỗi khối,
   `notes`, `dims`. Thêm **bắt buộc**: `"assembly": "../cum-lap/assembly.json"` và
   `"requires_meas": [...]` = mọi feature `<chi_tiet>.<id>` mà đồ gá tì/định vị vào.
2. `"$PY" tools/fixture/fixture.py build san-pham/<ma-sp>/do-ga/fixture.json san-pham/<ma-sp>/do-ga/out3d`.
   Exit 2 + `ERROR ... chưa đo` → **không làm tiếp**: đọc cho người dùng danh sách kích thước cần đo
   (theo tên chi tiết + đặc trưng, bằng lời thường) → skill `cap-nhat-so-do`.
   Exit 2 + `ERROR STEP ... cũ hơn` → chạy lại skill `ghep-cum` bước 2 rồi build lại.
   Exit 3 (`ERROR` giao cắt / locator không chạm) → sửa tọa độ theo kích thước đã đo, build lại; không
   giao file khi còn ERROR.
3. Thành công: đọc `san-pham/<ma-sp>/do-ga/out3d/ban_ve_lap.png` một lần (kiểm tra nội bộ). Báo đường dẫn
   `<asm>_assembly.step` và `<asm>_step_tung_chi_tiet.zip` + số chi tiết + kết quả kiểm tra.
   Khe hở mặc định: định vị +0,05 mm trên kích thước đo; trám: rãnh 1,0 mm; mặt chỉ đỡ 0,1.

## JSON (xem template để có ví dụ đầy đủ)
Option: `id, name, scheme[{elem,pts,dof}], locators[{label,at,dir}], clamps[{label,at,dir}], components[]`.
Locator `dir` = hướng đồ gá đẩy vào chi tiết; `at` trên bề mặt chi tiết.
Component: `id, name, type make|buy, material, std, color, mirror` + `features` hoặc `kind`.
`kind`: `rest_pad` (at=điểm tiếp xúc, axis→chi tiết, d,h,shank_d) · `pin_round`/`pin_diamond` (at=mặt trên
host trên trục, d,l; trám xdir→chốt tròn, b) · `bush` (at=mặt trên host, D,bore,h,slot,lead) ·
`pull_stud` (đáy đế, axis −Z) · `shcs` (M,L, at=dưới đầu vít, axis vào vật liệu, host=có ren, thru, sunk) ·
`dowel` (d,L, host list) · `toggle_v` · `toggle_h`. `host` nhận lỗ lắp.
