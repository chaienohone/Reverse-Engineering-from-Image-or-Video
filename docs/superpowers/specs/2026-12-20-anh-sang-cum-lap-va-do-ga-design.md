# Thiết kế: Từ ảnh chi tiết → STEP → cụm lắp → đồ gá (chạy trên máy công ty)

Ngày: 2026-12-20 · Trạng thái: chờ duyệt

## 1. Mục đích và lý do

Người dùng là kỹ sư dùng **Solid Edge** ở công ty. Họ có chi tiết cơ khí thật nhưng không có
bản vẽ, và **chưa có số đo** (số đo sẽ có sau). Họ muốn:

1. Chụp ảnh / quay video từng chi tiết → Claude dựng lại thành **STEP** (mở trong Solid Edge,
   lưu thành `.PAR` ở đó).
2. Claude **ghép các chi tiết thành cụm lắp** (dựa vào ảnh sản phẩm đã lắp hoàn chỉnh) và xuất
   **bản vẽ lắp**.
3. Claude **đề xuất / thiết kế đồ gá lắp ráp** cho cụm đó.

Mô hình 3D không phải là đích – nó là dữ liệu đầu vào cho thiết kế đồ gá. Vì chưa có số đo, quy
trình chia **hai đợt**:

- **Đợt 1 (ngay, không số đo):** STEP ước lượng → cụm lắp sơ bộ → bản vẽ lắp sơ bộ → **2 phương
  án nguyên lý đồ gá** (bản vẽ ý tưởng, đóng dấu SƠ BỘ).
- **Đợt 2 (khi có số đo):** cập nhật kích thước → dựng lại chi tiết, cụm, bản vẽ → **STEP đồ gá
  chi tiết** (từng chi tiết đồ gá + cụm đồ gá) với khe hở định vị chuẩn.

Bối cảnh quan trọng: IT công ty đã cảnh báo vì một lần upload ~587 MB lên Claude. Vì vậy hệ thống
**chạy trên máy Windows của công ty qua Claude Code desktop**, và giảm tối đa dữ liệu gửi ra ngoài.

## 2. Mục tiêu

- STEP từng chi tiết **nhận ra ngay là chi tiết trong ảnh** (đúng đặc trưng, đúng mặt, đúng tỉ lệ).
- STEP cụm lắp với các chi tiết đúng vị trí, được đối chiếu với ảnh sản phẩm đã lắp.
- Bản vẽ lắp PDF (TCVN) có hình chiếu, hình iso, số vị trí (balloon) và bảng kê chi tiết.
- Đợt 1: 2 phương án đồ gá dạng bản vẽ ý tưởng. Đợt 2: STEP đồ gá chi tiết.
- Đợt 2 chỉ cần **sửa số**, không vẽ lại: mỗi chi tiết là một bảng thông số (JSON) có thể
  dựng lại; cụm lắp và đồ gá dựng lại theo.
- Mỗi lần dùng ảnh chỉ gửi **vài MB / chi tiết** (ảnh ~1600 px), không gửi video hay ảnh gốc.

## 3. Ngoài phạm vi (non-goals)

- Xuất trực tiếp `.PAR` (định dạng độc quyền – người dùng *Save As* trong Solid Edge).
- Kích thước chính xác từ ảnh; quét 3D / photogrammetry.
- Ren, chữ/logo, bo góc < ~1 mm, chi tiết bên trong không nhìn thấy.
- Dùng trong khung chat claude.ai (chỉ Claude Code với repo này).
- Bản vẽ chế tạo từng chi tiết (chỉ bản vẽ lắp; kích thước người dùng tự ghi trong Solid Edge).

## 4. Điều được coi là thất bại (anti-goals)

- Đồ gá được trình bày như **dùng được để gia công** trong khi kích thước định vị vẫn là ước lượng.
- Gửi video / ảnh gốc độ phân giải cao lên Claude, hoặc **đẩy dữ liệu sản phẩm lên GitHub**
  khi người dùng không chủ động chọn.
- Thêm đặc trưng "theo kinh nghiệm" mà ảnh không cho thấy (ren, then, răng…).
- Đợt 2 phải dựng lại từ đầu vì dữ liệu đợt 1 không còn / không sửa được.

## 5. Ràng buộc

- Windows (máy công ty), Claude Code desktop, Python cài cục bộ (CadQuery, OpenCV) –
  **cần IT cho phép** cài đặt và cho phép gửi ảnh chi tiết lên Anthropic.
- Đầu ra: STEP AP214, đơn vị mm, hệ tọa độ dễ dùng trong Solid Edge (chế độ synchronous).
- Bản vẽ: TCVN, phép chiếu góc thứ nhất, khung tên chung (không logo công ty), PDF.
- Claude chỉ "nhìn" ảnh ~1568 px cạnh dài – ảnh lớn hơn không giúp gì.

## 6. Các hướng đã cân nhắc

| Hướng | Mô tả | Đánh đổi |
|---|---|---|
| **1. Repo = xưởng làm việc, Claude Code** *(đã chọn)* | Công cụ + skill trong repo; dữ liệu mỗi sản phẩm một thư mục | Dữ liệu đợt 1 còn nguyên cho đợt 2; chỉ dùng được qua Claude Code |
| 2. Plugin mới cho claude.ai | Tải ảnh vào chat bất kỳ | Không có chỗ lưu lâu dài; phải tự giữ zip hồ sơ giữa 2 đợt |
| 3. Không xây gì | Dùng 2 plugin sẵn có, tự ghép trong Solid Edge | Rẻ nhất, nhưng mất phần ghép cụm và đồ gá chỉ thấy 1 chi tiết |

Người dùng chọn **Hướng 1**, chạy **trên máy công ty** (không phải cloud) để dữ liệu ra ngoài ít
nhất. Lý do: quy trình hai đợt cần dữ liệu được lưu lâu dài và sửa được.

## 7. Thiết kế

### 7.1 Cấu trúc repo

```
.claude/skills/            # hướng dẫn Claude cho từng bước (tiếng Việt khi trả lời)
tools/                     # Python: tiền xử lý ảnh, dựng chi tiết, ghép cụm, bản vẽ, đồ gá
  setup.ps1                # cài Python env + CadQuery + OpenCV một lần
CLAUDE.md                  # tổng quan quy trình, quy ước, nơi lưu dữ liệu
san-pham/                  # DỮ LIỆU – bị .gitignore mặc định, chỉ nằm trên máy
  <ma-sp>/
    anh-goc/               # ảnh/video gốc – KHÔNG BAO GIỜ đưa cho Claude
    anh/                   # ảnh đã thu nhỏ – thứ duy nhất Claude xem
    chi-tiet/<ma-ct>/part.json, out/
    cum-lap/assembly.json, out/
    do-ga/                 # concepts.json, fixture.json, out/
    so-do.md               # số đo người dùng nhập (đợt 2)
    trang-thai.md          # đang ở bước nào, điều gì còn chưa chắc
```

Công cụ dựng chi tiết và đồ gá **được chép (vendor) từ plugin photo-to-step / fixture-design**
hiện có trong tài khoản, rồi mở rộng – để repo tự chạy được trên máy công ty, không phụ thuộc
đường dẫn plugin.

### 7.2 Bước 0 – Chuẩn bị ảnh (chạy cục bộ, không gửi gì)

`tools/prep_images.py <vào> <ra>`: video → tách ~10–20 khung hình rõ nét nhất, khác góc nhau
(bỏ khung mờ, bỏ khung gần trùng); ảnh → xoay theo EXIF, thu nhỏ cạnh dài 1600 px, JPEG ~q85,
xóa EXIF/GPS. In tổng dung lượng sẽ gửi. Skill **chỉ cho Claude đọc ảnh trong `anh/`**.

### 7.3 Bước 1 – Dựng từng chi tiết

Như photo-to-step (JSON spec → STEP + bản vẽ xem trước + ảnh so sánh, tối đa 2 vòng sửa), bổ sung:

- Mỗi feature có `id` ngắn, đặt tên theo nghĩa (`lo_bat_vit_tren`, `mat_bich`) để đợt 2 ánh xạ số đo.
- Mỗi kích thước mang nguồn: ước lượng (`est`, mặc định) hay đo (`meas`).
- Ghi vào `trang-thai.md`: kích thước neo tỉ lệ, các đặc trưng chưa chắc, ảnh nên chụp thêm.

### 7.4 Bước 2 – Ghép cụm lắp

- `assembly.json`: danh sách chi tiết (id, đường dẫn spec, số lượng) + vị trí mỗi chi tiết so với
  chi tiết nền (dịch chuyển + xoay; có thể mô tả bằng ràng buộc dạng "tâm lỗ A trùng tâm lỗ B,
  mặt X áp mặt Y" và công cụ tự tính ra vị trí).
- Dựng STEP cụm **có cấu trúc assembly** (mỗi chi tiết là một part có tên riêng trong cây sản phẩm), để Solid Edge mở thành file `.asm` với các `.par` riêng; kèm STEP từng chi tiết.
- Kiểm tra: **chồng lấn thể tích** giữa các chi tiết (báo lỗi), và **ảnh so sánh** cụm với ảnh sản
  phẩm đã lắp. Khi tỉ lệ ước lượng của các chi tiết mâu thuẫn nhau (lỗ không trùng lỗ), dùng
  ràng buộc lắp để chỉnh tỉ lệ cho nhất quán và ghi lại.
- Claude hỏi người dùng (một lần, ngắn) về **thứ tự lắp và thao tác ở mỗi bước** (bắt vít, ép,
  tán…) – cần cho đồ gá.

### 7.5 Bước 3 – Bản vẽ lắp

PDF A3 (hoặc A4 nếu nhỏ) TCVN: 3 hình chiếu + iso, kích thước bao, số vị trí, bảng kê (STT, tên,
số lượng, vật liệu – "chưa rõ" nếu không biết). **Đợt 1 có dấu "SƠ BỘ – KÍCH THƯỚC ƯỚC LƯỢNG".**

### 7.6 Bước 4 – Đồ gá cho cụm

Mở rộng fixture-design để nhận **cụm lắp** thay vì một chi tiết:
- Định vị **chi tiết nền** (3-2-1, chốt/bạc/thành tổ), và khi thao tác cần, thêm dẫn hướng/tì cho
  các chi tiết lắp sau; hướng lực theo thao tác của từng bước lắp; không cản đường dụng cụ.
- Kiểm tra va chạm với **cả cụm** ở từng bước lắp, không chỉ chi tiết nền.
- **Đợt 1:** chỉ dừng ở `concepts.pdf` – 2 phương án (A: tổ thả vào; B: chốt/bạc trên lỗ chức
  năng), có dấu SƠ BỘ. Người dùng chọn A/B, lựa chọn được ghi vào `trang-thai.md`.
- **Đợt 2:** dựng STEP đồ gá chi tiết cho phương án đã chọn.
- **Quy tắc cứng:** chỉ dựng STEP đồ gá chi tiết khi mọi kích thước **liên quan tới định vị**
  (lỗ/mặt mà đồ gá chạm vào, khoảng cách giữa chúng) đã là `meas`. Nếu chưa, liệt kê chính xác
  số đo còn thiếu.

### 7.7 Đợt 2 – Cập nhật số đo

Người dùng viết số đo tự do vào `so-do.md` hoặc trong chat (ví dụ "chi tiết A: dài 120, lỗ Ø8,2
cách mép 15"). Claude ánh xạ vào `id` feature, hỏi lại khi mơ hồ, đánh dấu `meas`, rồi dựng lại
theo thứ tự: chi tiết → cụm (kiểm tra chồng lấn) → bản vẽ lắp → đồ gá. Có thể đo dần từng chi tiết;
bản vẽ chỉ bỏ dấu SƠ BỘ khi mọi kích thước đã là `meas`.

## 8. Những điều để lại cho người xây dựng (builder)

- Cách chia skill (một skill điều phối hay mỗi bước một skill) và thư viện vẽ PDF.
- Thuật toán chọn khung hình từ video; cách giải ràng buộc lắp; cách kiểm tra chồng lấn.
- Mức độ thay đổi so với mã gốc của hai plugin.

## 9. Các quyết định do Claude đưa ra (người dùng chưa xác nhận)

- Dữ liệu sản phẩm bị `.gitignore` mặc định (chỉ công cụ lên GitHub).
- Tiền xử lý dùng OpenCV qua pip (không cần cài riêng ffmpeg).
- Ảnh 1600 px, xóa EXIF/GPS.
- Chép mã từ 2 plugin vào repo thay vì gọi plugin.
- Bản vẽ lắp khổ A3, khung tên chung.
- Quy tắc "đồ gá chi tiết chỉ khi kích thước định vị đã đo".
