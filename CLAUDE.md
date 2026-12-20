# Xưởng reverse engineering: ảnh → STEP → cụm lắp → đồ gá

Trả lời người dùng bằng **tiếng Việt**, ngắn gọn. Người dùng là kỹ sư dùng **Solid Edge** trên máy
Windows công ty; mọi đầu ra 3D là STEP AP214 (mm) – Solid Edge mở và *Save As* `.par`/`.asm`.

## Quy trình hai đợt
```
Đợt 1 (chưa có số đo – kích thước ước lượng từ ảnh)
  chuan-bi-anh → dung-chi-tiet (mỗi chi tiết) → ghep-cum → do-ga (2 phương án, SƠ BỘ, dừng)
Đợt 2 (có số đo)
  cap-nhat-so-do → dựng lại chi tiết → cụm → bản vẽ lắp → do-ga (STEP đồ gá chi tiết)
```

| Skill | Khi nào |
|---|---|
| `chuan-bi-anh` | sản phẩm mới; người dùng vừa chụp/quay xong |
| `dung-chi-tiet` | dựng một chi tiết từ ảnh thành spec JSON + STEP |
| `ghep-cum` | mọi chi tiết đã có spec → cụm lắp + bản vẽ lắp |
| `do-ga` | thiết kế đồ gá cho cụm (đợt 1: phương án; đợt 2: STEP) |
| `cap-nhat-so-do` | người dùng có số đo thật |

## Quy tắc dữ liệu (bắt buộc)
- **Không bao giờ đọc/mở `san-pham/*/anh-goc/`** (ảnh gốc, video). Chỉ đọc ảnh trong `san-pham/*/anh/`,
  đã được `tools/prep/prep_images.py` thu nhỏ 1600 px và xóa EXIF/GPS. Lý do: hạn chế dữ liệu gửi ra
  ngoài công ty (IT đã cảnh báo về upload dung lượng lớn).
- `san-pham/` bị `.gitignore`: không `git add -f`, không đẩy dữ liệu sản phẩm lên GitHub.
- Đồ gá chi tiết (STEP để gia công) chỉ được dựng khi kích thước định vị đã đo – công cụ tự chặn
  (`requires_meas`); không tìm cách vượt qua chốt chặn.

## Cấu trúc
```
tools/prep/      prep_images.py   ảnh/video → ảnh nhỏ
tools/part/      build.py         part.json → STEP + preview + so sánh ảnh; spec_check.py (id, meas)
tools/assembly/  assembly.py      assembly.json → STEP cụm + kiểm tra + bản vẽ lắp (drawing.py)
tools/fixture/   fixture.py       analyze | concepts | build ; templates/*.json
san-pham/<ma-sp>/ anh-goc/ anh/ chi-tiet/<ma-ct>/ cum-lap/ do-ga/ so-do.md trang-thai.md
```
Python: đường dẫn trong `.python-path` (do `setup.ps1` ghi). Test: `"$PY" -m pytest -q`.

## Quy ước spec
- Mỗi feature có `"id"` duy nhất, đặt theo nghĩa; `"meas": [tham số đã đo]`, còn lại là ước lượng.
- Tham chiếu chéo: `<chi_tiet>.<feature>[#k]` (k = bản sao thứ k của mirror/array, từ 1).
- Bản vẽ: TCVN, chiếu góc thứ nhất; còn kích thước ước lượng → dấu `SƠ BỘ – KÍCH THƯỚC ƯỚC LƯỢNG`.
- Ghi tiến độ và điều chưa chắc vào `san-pham/<ma-sp>/trang-thai.md` sau mỗi bước.
