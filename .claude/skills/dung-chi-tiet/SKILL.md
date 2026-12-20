---
name: dung-chi-tiet
description: Dựng lại một chi tiết cơ khí từ ảnh đã chuẩn bị thành spec JSON + STEP (kích thước ước lượng, mỗi feature có id để cập nhật số đo sau). Dùng khi người dùng muốn "dựng chi tiết", "vẽ lại chi tiết từ ảnh", "reverse engineering", photo to STEP cho một sản phẩm trong san-pham/.
---

# Dựng chi tiết từ ảnh → STEP

Trả lời tiếng Việt, ngắn. Lệnh chạy từ gốc repo. `PY` = đường dẫn trong file `.python-path` (do `setup.ps1` ghi). Bash: `PY=$(tr -d '\r' < .python-path)`; PowerShell: `$PY = (Get-Content .python-path -Raw).Trim()`. Chưa có file → chạy `powershell -ExecutionPolicy Bypass -File setup.ps1` trước.
Chỉ đọc ảnh trong `san-pham/<ma-sp>/anh/<ma-ct>/` (không bao giờ `anh-goc/`).
File: spec `san-pham/<ma-sp>/chi-tiet/<ma-ct>/part.json`, kết quả `.../chi-tiet/<ma-ct>/out/`.

Mục tiêu: khối **nhận ra ngay là chi tiết trong ảnh** – đúng đặc trưng, đúng mặt, đúng tỉ lệ.
Kích thước mm chưa cần đúng (đợt 2 sẽ có số đo), nhưng mô hình không giống ảnh là thất bại.
Bạn không viết mã CAD: chỉ viết spec JSON; `tools/part/build.py` dựng STEP + ảnh xem trước + ảnh so sánh.

## Bắt buộc riêng của repo này
- **Mọi feature có `"id"`** duy nhất, đặt theo nghĩa (`than`, `mat_bich`, `lo_bat_vit`, `vau_trai`),
  vì đợt 2 sẽ ánh xạ số đo vào id. Cấp chi tiết thêm `"title"` (tên tiếng Việt) và `"material"`
  (`"chưa rõ"` nếu không biết). Chưa thêm `"meas"` – mọi kích thước là ước lượng.
- Ghi vào `trang-thai.md`: neo tỉ lệ đã dùng, các đặc trưng chưa chắc, ảnh nên chụp thêm.
- Không gửi file cho người dùng; báo đường dẫn STEP và PNG trên máy.

## Quy trình
1. Đọc các ảnh của chi tiết. Chọn trục mô hình từ ảnh rõ nhất: mặt lắp/mặt đáy trên XY tại Z=0,
   chi tiết nằm phía +Z, trục quay = Z, đặc trưng trái-phải nổi bật (tai, bích) dọc X. Với MỖI ảnh
   ghi một dòng trong suy nghĩ: `ảnh k: camera az=…, el=… ; thấy: …` (az: vị trí camera quanh Z,
   0 = phía +X, 90 = +Y, −90 = −Y "trước", 180 = −X; el: 0 ngang, 90 từ trên, −90 từ dưới).
   Một đặc trưng phải nằm cùng một phía mô hình trong mọi ảnh thấy nó.
2. **Đặc trưng nhận dạng** – liệt kê 3–7 thứ người ta chỉ vào để nhận ra chi tiết; dựng chúng đúng
   họ hình dạng trước các chi tiết nhỏ. Với mỗi lỗ/cửa sổ: kín hay hở ra một mặt. **Chỉ dựng cái chỉ
   được trong ảnh** (≥ 2 ảnh); không thêm ren, then, răng, khía "theo kinh nghiệm". Mờ quá → dựng
   trơn, ghi là chưa chắc, xin ảnh cận.
3. **Tỉ lệ** – trong ảnh vuông góc nhất, đo pixel và viết kích thước theo tỉ lệ với thân chính (cao/rộng
   là lỗi hay gặp nhất). Đổi ra mm bằng một vật neo: đầu vít (M3 ≈ 5,5–6, M4 ≈ 7, M5 ≈ 8,5), thước,
   đồng xu, ngón tay ≈ 18 rộng. Không có neo → kích thước hợp lý, nói rõ.
4. Dựng và so sánh (2–4 ảnh khác phía):
   `"$PY" tools/part/build.py san-pham/<ma-sp>/chi-tiet/<ma-ct>/part.json san-pham/<ma-sp>/chi-tiet/<ma-ct>/out --compare <ảnh A>@az,el <ảnh B>@az,el`
5. Đọc `out/<name>_compare.png`: hình bao và tỉ lệ cao/rộng; đủ đặc trưng, đúng phía, đúng số lượng;
   lỗ kín/hở đúng như ảnh. Sửa spec và dựng lại – tối đa 2 vòng. Mọi dòng `WARN` phải xử lý
   (thiếu id, nhiều khối rời = feature không chạm thân, SKIPPED = feature hỏng).
6. Báo: chi tiết là gì, kích thước bao, vật neo, 2–5 điểm chưa chắc nhất, ảnh nên chụp thêm, dòng
   `ĐO: x/y`. Khi đủ chi tiết → skill `ghep-cum`.

## Mức chi tiết
Dựng: hình bao, bậc, bích, tai, vấu, cửa sổ, lỗ (vị trí + số lượng), rãnh, hốc, trục, đầu nối, chân
hàn, đầu vít, hốc nhãn. Bỏ: chữ/logo, ren (lỗ ren dựng theo mũi khoan: M3→Ø2,5, M4→Ø3,3, M5→Ø4,2),
góc thoát khuôn, bo < ~1 mm, phần bên trong không thấy. Ưu tiên khối lăng trụ đơn giản – dễ sửa trong
Solid Edge (synchronous).

## Spec format (`part.json`, units mm)

```json
{"name": "motor_housing",
 "features": [
  {"op":"add","shape":"box","size":[80,60,8],"r":6},
  {"op":"add","shape":"cyl","d":50,"h":40,"at":[0,0,8]},
  {"op":"cut","shape":"hole","d":36,"depth":38,"at":[0,0,48],"axis":"-Z"},
  {"op":"cut","shape":"hole","d":5.5,"cbore":[9,4],"at":[30,20,8],"axis":"-Z","mirror":["YZ","XZ"]},
  {"op":"cut","shape":"sector","d":52,"d_in":40,"a0":225,"span":90,"h":15,"at":[0,0,20]},
  {"op":"add","shape":"star","n":12,"d":10,"d_in":8,"h":50,"at":[0,0,10],"color":"black"},
  {"op":"add","shape":"box","size":[3,0.5,8],"at":[20,0,1],"axis":[0.8,0,-0.6],"xdir":[0,1,0],"color":"metal"}
 ]}
```

**Placement rule (same for every shape):** the shape is built on a local
plane whose normal is `axis` (default `"+Z"`; `"-Z","+X","-X","+Y","-Y"` or
a vector). Its base face is centred on `at` (default origin) and it extends
**from `at` along `axis`** by its height/depth. Local X = world X (world Y for
±X axes) unless `xdir` (vector ⟂ axis) is given; `rot` (deg) spins it about
its axis. Example: hole down from top face Z=48 → `"at":[x,y,48],"axis":"-Z"`.

| shape | params | notes |
|---|---|---|
| `box` | `size:[a,b,h]`, `r` corner radius of a×b outline | a along local X |
| `cyl` | `d`, `h` | |
| `tube` | `d`, `d_in`, `h` | |
| `cone` | `d1` (base), `d2` (top), `h` | |
| `sector` | `d`, `d_in` (0 = pie), `a0`, `span` (deg, from local X), `h` | windows/cut-outs in round walls |
| `star` | `n`, `d`, `d_in`, `tooth` (0–1, default 0.5), `h` | splines, gear teeth, cam lobes, knurl |
| `slot` | `length` (overall), `width`, `h` | stadium along local X |
| `poly` | `pts:[[x,y],...]` (local), `h` | any outline |
| `revolve` | `pts:[[r,z],...]` | profile revolved about `axis`, r ≥ 0 |
| `hole` | `d`, `depth` (number/`"thru"`), `cbore:[d,h]`, `csk:d` | with `op:"cut"` |

For `cut`, `h` may be given as `depth` or `"thru"`.
Ops: `add`, `cut`; `shell` `{"op":"shell","t":2,"open":["+Z"]}`;
`fillet`/`chamfer` `{"op":"fillet","r":2,"sel":"|Z"}` (CadQuery selector:
`|Z` parallel to Z, `>Z` top, `<Z` bottom) – put last; skipped with a WARN if it fails.
`"color"` on `add` features (grey default, black, white, metal, brass,
copper, red, blue, green, yellow, orange, `#rrggbb`) – preview only.
Copies: `"array":{"circ":n,"r":R,"a0":deg}` (circle around `at`),
`"array":{"lin":[nx,ny],"step":[dx,dy]}`, `"mirror":["YZ","XZ","XY"]`
(world planes through origin).

Tips: big→small; let added features overlap the body ~0.5 mm; a window
cut into a wall can reveal an inner part – cut the opening, then `add` the
inner part (e.g. a black `star` rotor) inside it; first feature must be `add`.


**Lưu ý:** ví dụ trên không có `"id"` – trong repo này mỗi feature PHẢI có `"id"` (xem phần đầu).
