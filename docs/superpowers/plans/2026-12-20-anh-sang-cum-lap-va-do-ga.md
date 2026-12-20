# Ảnh → STEP → cụm lắp → đồ gá – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Biến repo thành "xưởng làm việc" chạy trên máy Windows công ty qua Claude Code desktop: ảnh/video → ảnh nhỏ → STEP từng chi tiết → STEP cụm lắp + bản vẽ lắp → 2 phương án đồ gá (đợt 1, SƠ BỘ) → STEP đồ gá (đợt 2, chỉ khi kích thước định vị đã đo).

**Architecture:** Mã Python của 2 plugin `photo-to-step` và `fixture-design` được chép vào `tools/part/` và `tools/fixture/` rồi mở rộng; thêm `tools/prep/` (ảnh/video) và `tools/assembly/` (ghép cụm, bản vẽ lắp, kiểm tra số đo). Skill trong `.claude/skills/` hướng dẫn Claude từng bước; dữ liệu sản phẩm nằm trong `san-pham/` (bị `.gitignore`).

**Tech Stack:** Python 3.12, CadQuery (OCP), matplotlib, Pillow + pillow-heif, OpenCV (`opencv-python-headless`), cairosvg, pytest. Chạy thật trên Windows; test chạy được cả Linux.

**Spec:** `docs/superpowers/specs/2026-12-20-anh-sang-cum-lap-va-do-ga-design.md`

**Nguồn mã chép:** thư mục plugin `photo-to-step` trong tài khoản (trong phiên cloud:
`/root/.claude/plugins/synced/5e160587-93ae-4e64-8f30-c132c7d95896_5dcd1051-386f-4acd-869b-7d36fb73708e/photo-to-step/skills/`),
gồm `photo-to-step/scripts/{partlib,build,render}.py`, `photo-to-step/SKILL.md`,
`fixture-design/scripts/{fixlib,draw,fixture}.py`, `fixture-design/scripts/setup.ps1`,
`fixture-design/templates/*.json`, `fixture-design/SKILL.md`.

## Global Constraints

- STEP AP214, đơn vị mm; cụm lắp xuất bằng `cq.Assembly` (có cây sản phẩm, mỗi chi tiết một tên).
- Bản vẽ: TCVN, chiếu góc thứ nhất, khung tên chung, PDF; dấu đóng: `SƠ BỘ – KÍCH THƯỚC ƯỚC LƯỢNG`.
- Ảnh gửi Claude: cạnh dài **1600 px**, JPEG q85, **không EXIF/GPS**; video không bao giờ gửi.
- `san-pham/` bị `.gitignore`; không công cụ nào đọc `anh-goc/` ngoài `tools/prep`.
- Mọi câu trả lời cho người dùng bằng **tiếng Việt**; thông báo lỗi/cảnh báo của công cụ cũng bằng tiếng Việt, có tiền tố `ERROR` / `WARN` / `OK`.
- Mã chép giữ nguyên hành vi cũ (test hồi quy ở Task 1); chỉ thêm, không đổi định dạng JSON cũ.
- Feature/chi tiết tham chiếu theo dạng `"<part_id>.<feature_id>"`, bản sao mảng/đối xứng: `"<part_id>.<feature_id>#<k>"` (k từ 1).

## Review Focus

1. **Ảnh HEIC từ iPhone** – phải đọc được và ra JPEG như ảnh thường (test ở Task 2).
2. **Đường dẫn có dấu tiếng Việt / khoảng trắng trên Windows** (`cv2.imread`/`VideoCapture` hỏng với đường dẫn không ASCII) – ảnh và video trong `D:\Dự án\ảnh gốc\` vẫn xử lý được (test ở Task 2).
3. **Video toàn khung mờ hoặc rất ngắn** – vẫn trả ít nhất 1 ảnh tốt nhất kèm `WARN`, không trả rỗng (test ở Task 2).
4. **Tham chiếu feature sai tên** trong `assembly.json` – lỗi nêu đúng tên sai và liệt kê id hợp lệ của chi tiết đó, không văng traceback (test ở Task 4).
5. **Đợt 2 đổi/xóa id feature** mà `fixture.json` vẫn trỏ tới (`requires_meas`) – build đồ gá phải dừng với `ERROR`, không lặng lẽ cho qua (test ở Task 7).

---

## File Structure

```
.gitignore                      # san-pham/, __pycache__/, .pytest_cache/, tests/_out/
CLAUDE.md                       # tổng quan quy trình + quy ước (Task 8)
README.md                       # cài đặt cho người dùng (Task 8)
requirements.txt                # cadquery matplotlib cairosvg pillow pillow-heif opencv-python-headless numpy pytest
setup.ps1                       # Windows: tìm/cài Python 3.12 + requirements, in PYTHON=<path>
tools/part/partlib.py           # chép nguyên
tools/part/render.py            # chép nguyên
tools/part/build.py             # chép, + gọi spec_check, in WARN
tools/part/spec_check.py        # MỚI: id feature, trạng thái đo
tools/prep/prep_images.py       # MỚI: ảnh/video → ảnh 1600 px
tools/assembly/assembly.py      # MỚI: assembly.json → STEP cụm + kiểm tra + so sánh ảnh
tools/assembly/drawing.py       # MỚI: bản vẽ lắp PDF
tools/fixture/fixlib.py         # chép, + cog cho base
tools/fixture/draw.py           # chép, + khổ A3, + dấu SƠ BỘ
tools/fixture/fixture.py        # chép, + base/preliminary/requires_meas
tools/fixture/templates/*.json  # chép
.claude/skills/chuan-bi-anh/SKILL.md
.claude/skills/dung-chi-tiet/SKILL.md
.claude/skills/ghep-cum/SKILL.md
.claude/skills/do-ga/SKILL.md
.claude/skills/cap-nhat-so-do/SKILL.md
tests/conftest.py               # thêm tools/* vào sys.path, fixture tmp_out
tests/data/                     # spec mẫu: tam_de.json, nap.json, assembly.json
tests/test_*.py
```

Mã chép dùng import phẳng (`from partlib import build`, `import fixlib as F`) – giữ nguyên;
`tests/conftest.py` chèn `tools/part`, `tools/fixture`, `tools/assembly`, `tools/prep` vào `sys.path`.
`tools/assembly/*.py` tự chèn `../part` và `../fixture` vào `sys.path` như mã cũ.

---

### Task 1: Chép mã plugin, môi trường, test hồi quy

**Files:**
- Create: các file chép như trên, `requirements.txt`, `setup.ps1`, `.gitignore`, `tests/conftest.py`, `tests/data/tam_de.json`, `tests/data/nap.json`
- Test: `tests/test_vendored.py`

**Interfaces:**
- Produces: `partlib.build(spec: dict) -> (cq.Shape, list[str], list)`; `fixlib.build(fx: dict) -> list[dict]` (instance dict: `id, inst, n_inst, spec, solid, info`); `fixlib.load_part(path) -> Shape|None`; `draw.Sheet`; `fixture.view_block`, `fixture.place_balloons`; CLI `build.py part.json out/ [--compare img@az,el ...]`, `fixture.py analyze|concepts|build src out`.
- Dữ liệu test: `tam_de.json` = tấm đế 120×80×10, 4 lỗ Ø6.6 thru tại (±45, ±25) – một feature `lo_vit` với `mirror ["YZ","XZ"]`, mọi feature có `id`. `nap.json` = nắp 120×80×4, cùng 4 lỗ `lo_vit` Ø5.5 thru, khoan **từ đáy lên** (`at` z=0, `axis` "+Z"), đáy nắp ở z=0. Lỗ của tấm đế khoan từ mặt trên (`at` z=10, `axis` "-Z").

- [ ] **Step 1:** Chép file nguyên văn; `setup.ps1` dựa trên bản plugin nhưng `pip install -r requirements.txt` và in `PYTHON=<path>`. Cài môi trường: `pip install -r requirements.txt`.
- [ ] **Step 2: Viết test hồi quy**

```python
def test_build_part_cli(tmp_path):      # chạy build.py tests/data/tam_de.json tmp_path
    # assert (tmp_path/"tam_de.step").exists() and (tmp_path/"tam_de_preview.png").exists()
    # assert "OK  bbox X120.0 Y80.0 Z10.0" in stdout and "WARN" not in stdout
def test_partlib_holes():               # build(spec) -> 1 solid, volume == 120*80*10 - 4*pi*3.3**2*10 (±1)
def test_fixture_concepts_template(tmp_path):
    # chạy fixture.py concepts với templates/concepts_example.json sửa "part" -> STEP tam_de build ra
    # assert concepts.pdf tồn tại, exit code 0
```

- [ ] **Step 3:** `pytest tests/test_vendored.py -v` → PASS (mã chép, không cần sửa ngoài đường dẫn).
- [ ] **Step 4:** Commit `chore: vendor photo-to-step and fixture-design tools`.

---

### Task 2: Chuẩn bị ảnh / video (`tools/prep/prep_images.py`)

**Files:** Create `tools/prep/prep_images.py`; Test `tests/test_prep.py`

**Interfaces:**
- Produces:
  - `prepare_image(src: Path, dst_dir: Path, max_side: int = 1600, quality: int = 85) -> Path` – xoay theo EXIF, thu nhỏ (không phóng to ảnh nhỏ), lưu `<stem>.jpg` không EXIF. Đọc HEIC/HEIF qua `pillow_heif.register_heif_opener()`.
  - `extract_frames(video: Path, dst_dir: Path, n_max: int = 20, max_side: int = 1600) -> tuple[list[Path], list[str]]` – trả (ảnh, cảnh báo). Tên `<stem>_f###.jpg` theo thứ tự thời gian.
  - `prepare(src: Path, dst_dir: Path) -> dict` – `src` là file hoặc thư mục (đệ quy); ảnh: `.jpg .jpeg .png .heic .heif .webp .bmp .tif .tiff`; video: `.mp4 .mov .avi .mkv .m4v`; trả `{"files": [...], "bytes": int, "warnings": [...]}`.
  - CLI: `python tools/prep/prep_images.py <src> <dst_dir>` → in từng `WARN`, dòng cuối `OK <n> ảnh, <x.x> MB -> <dst_dir>`; thêm `WARN tổng > 10 MB` khi vượt.
- Thuật toán chọn khung (do test không quyết định):
  ```
  lấy mẫu mỗi max(1, round(fps*0.25)) khung; độ nét = var(Laplacian(gray thu nhỏ 640px))
  bỏ khung có độ nét < 0.5 * trung vị; nếu không còn khung nào -> giữ 1 khung nét nhất + WARN "video mờ"
  sắp theo độ nét giảm dần; nhận khung nếu dHash 64-bit cách mọi khung đã nhận >= 10 bit; dừng ở n_max
  nếu nhận < 3 khung -> WARN "ít góc nhìn, nên quay chậm vòng quanh chi tiết"
  ```
- Đường dẫn không ASCII: đọc ảnh bằng `cv2.imdecode(np.fromfile(p, np.uint8))`; với video, nếu `str(path).isascii()` là False thì chép sang `tempfile.mkdtemp()` tên `v.<ext>` trước khi `cv2.VideoCapture`, xóa sau.

- [ ] **Step 1: Viết test**

```python
def test_resize_and_strip_exif(tmp_path):     # ảnh 4000x3000 có EXIF GPS + Orientation=6
    # out = prepare_image(...); Image.open(out).size == (1200, 1600); out.getexif() rỗng
def test_small_image_not_upscaled(tmp_path):  # 800x600 -> giữ 800x600
def test_heic_input(tmp_path):                # tạo HEIC bằng pillow_heif.from_pillow(...).save -> ra .jpg, cạnh dài <= 1600
def test_unicode_path(tmp_path):              # thư mục "Dự án/ảnh gốc" chứa 1 jpg + 1 mp4 -> prepare chạy, files > 0
def test_video_selects_sharp_distinct(tmp_path):
    # mp4 120 khung 30fps (cv2.VideoWriter 'mp4v'): hình chữ nhật xoay dần; khung 40-59 làm mờ GaussianBlur(31)
    # files, warns = extract_frames(...); 3 <= len(files) <= 20; không khung nào thuộc 40-59
    # (ghi chỉ số khung vào tên tạm hoặc so độ nét); mọi cặp dHash cách >= 10
def test_all_blurry_video_returns_one(tmp_path):   # mọi khung mờ -> len(files) == 1 và có WARN chứa "mờ"
def test_cli_reports_total(tmp_path):         # stdout dòng cuối khớp r"^OK \d+ ảnh, [\d.]+ MB"
```

- [ ] **Step 2:** `pytest tests/test_prep.py -v` → FAIL (module chưa có).
- [ ] **Step 3:** Cài đặt theo Interfaces.
- [ ] **Step 4:** `pytest tests/test_prep.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: local photo/video preparation (1600px, no EXIF)`.

---

### Task 3: Id feature và trạng thái đo (`tools/part/spec_check.py`)

**Files:** Create `tools/part/spec_check.py`; Modify `tools/part/build.py`; Test `tests/test_spec_check.py`

**Interfaces:**
- Quy ước JSON (thêm vào spec chi tiết, partlib bỏ qua): mỗi feature có `"id"` (snake_case, duy nhất trong chi tiết); tùy chọn `"meas": ["d","at",...]` – danh sách tham số **đã đo**; tham số không nằm trong `meas` là ước lượng. Cấp chi tiết: `"title"` (tên hiển thị tiếng Việt), `"material"` (mặc định `"chưa rõ"`).
- Produces:
  - `check_spec(spec: dict) -> list[str]` – `ERROR feature #i thiếu id`, `ERROR id trùng: <id>`, `ERROR meas của <id> có tham số không tồn tại: <p>`.
  - `feature_params(f: dict) -> list[str]` – tham số kích thước/vị trí của feature: mọi khóa có giá trị số hoặc list số, trừ `op, shape, axis, xdir, color, id, meas, name, mirror, array` (với `array`, thêm `"array"` như một tham số).
  - `unmeasured(spec: dict, ids: list[str] | None = None) -> dict[str, list[str]]` – `{feature_id: [tham số chưa đo]}`, chỉ feature còn thiếu; `ids=None` = mọi feature; id không tồn tại → `KeyError` với thông điệp liệt kê id hợp lệ.
  - `feature_frame(spec: dict, ref: str) -> tuple[cq.Vector, cq.Vector]` – `ref` = `"<feature_id>"` hoặc `"<feature_id>#k"`; trả (điểm `at`, vectơ `axis`) của bản sao thứ k theo `partlib._placements` (k=1 là bản gốc).
- `build.py`: gọi `check_spec` trước khi dựng; in mỗi lỗi là `WARN: ...`; dòng cuối thêm `ĐO: <số feature đủ đo>/<tổng>`.

- [ ] **Step 1: Viết test**

```python
def test_missing_and_duplicate_ids():          # 2 lỗi đúng chữ
def test_unmeasured_default_all_estimated():   # tam_de: unmeasured(spec)["lo_vit"] chứa "d" và "at"
def test_unmeasured_after_meas():              # lo_vit.meas=["d","at","depth"] -> "lo_vit" không còn trong kết quả
def test_unknown_id_lists_valid():             # KeyError, str chứa "lo_vit" và "than"
def test_feature_frame_mirror_copies():        # tam_de "lo_vit#1".. "#4" -> 4 điểm (±45, ±25, z) khác nhau, axis song song Z
def test_build_cli_prints_measured_count(tmp_path):  # stdout chứa "ĐO: 0/2"
```

- [ ] **Step 2:** chạy → FAIL. **Step 3:** cài đặt. **Step 4:** `pytest tests/test_spec_check.py tests/test_vendored.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: feature ids and measured/estimated tracking`.

---

### Task 4: Ghép cụm (`tools/assembly/assembly.py`)

**Files:** Create `tools/assembly/assembly.py`, `tests/data/assembly.json`; Test `tests/test_assembly.py`

**Interfaces:**
- Consumes: `partlib.build`, `spec_check.feature_frame`, `spec_check.unmeasured`, `render.render`, `render.face_colors`.
- Định dạng `assembly.json` (đường dẫn `spec` tương đối với file assembly):
  ```json
  {"name": "cum_mau", "title": "Cụm mẫu", "base": "than",
   "parts": [
     {"id": "than", "spec": "tam_de.json", "color": "alu"},
     {"id": "nap", "spec": "nap.json", "color": "blue",
      "place": [{"rot": [["X", 0]], "align": {"a": "lo_vit#1", "b": "than.lo_vit#1"}}]}],
   "check_coaxial": [["nap.lo_vit#2", "than.lo_vit#2"]],
   "sequence": [{"step": 1, "parts": ["than"], "op": "đặt lên đồ gá"},
                {"step": 2, "parts": ["nap"], "op": "bắt vít từ trên xuống", "dir": [0, 0, -1]}]}
  ```
  `place` là list – mỗi phần tử một bản (số lượng = độ dài; thiếu `place` = 1 bản tại gốc). Thứ tự áp dụng: `rot` (list `[trục, độ]` quanh gốc, lần lượt) → nếu có `align`: tịnh tiến sao cho điểm `a` (của chính chi tiết, sau xoay) trùng điểm `b` (của chi tiết khác đã đặt) → cộng `at` (nếu không có `align`) hoặc `offset`.
- Produces:
  - `load(path: Path) -> dict` – đọc assembly + mọi spec; lỗi tham chiếu → `AssemblyError` (tiếng Việt, nêu ref sai + id hợp lệ của chi tiết đó).
  - `build_instances(asm: dict) -> list[dict]` – instance dict tương thích `fixlib`: `{"id": part_id, "inst": k, "n_inst": n, "solid": Shape đã đặt, "spec": {"name": title, "type": "make", "material", "color"}, "info": {}}`.
  - `interference(insts, tol_mm3=0.5) -> list[str]` – `ERROR <a>#i chồng lấn <b>#j <v> mm3`.
  - `coaxial_report(asm, insts) -> list[str]` – với mỗi cặp: khoảng cách giữa 2 trục; `OK` nếu ≤ 0.5 mm, ngược lại `WARN ... lệch <d> mm – tỉ lệ ước lượng không khớp, sửa kích thước chi tiết`.
  - `preliminary(asm) -> bool` – True nếu bất kỳ chi tiết nào còn `unmeasured`.
  - CLI `python tools/assembly/assembly.py <assembly.json> <out_dir> [--compare img@az,el ...]` → ghi `<name>_assembly.step` (cq.Assembly, tên con `<id>` hoặc `<id>_<k>`), `step/<id>[_k].step`, `<name>_base.step` (chi tiết `base`), `<name>_iso.png`, `<name>_compare.png` khi có `--compare` (tái dùng `build.compare_sheet` với compound + màu theo chi tiết); in các dòng kiểm tra rồi `OK <n> chi tiết, SƠ BỘ|ĐÃ ĐO`.

- [ ] **Step 1: Viết test**

```python
def test_nap_sits_on_than(tmp_path):     # bbox cụm Z == 14 (10 + 4); nap nằm z 10..14
def test_coaxial_ok():                   # coaxial_report -> 1 dòng bắt đầu "OK"
def test_coaxial_detects_scale_mismatch():  # sửa nap lo_vit at x 45 -> 42 -> dòng "WARN" chứa "lệch 3.0"
def test_interference_detected():        # offset [0,0,-2] -> 1 dòng "ERROR nap#1 chồng lấn than#1"
def test_bad_ref_message():              # align b="than.lo_vt" -> AssemblyError, str chứa "lo_vt" và "lo_vit"
def test_qty_two_instances():            # 2 phần tử place -> 2 instance inst 1,2
def test_cli_outputs(tmp_path):          # các file trên tồn tại; importStep(assembly.step) có 2 solid; stdout kết thúc "SƠ BỘ"
```

- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `pytest tests/test_assembly.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: assembly builder with alignment, interference and coaxial checks`.

---

### Task 5: Bản vẽ lắp (`tools/assembly/drawing.py`, mở rộng `draw.py`)

**Files:** Create `tools/assembly/drawing.py`; Modify `tools/fixture/draw.py`, `tools/assembly/assembly.py` (CLI gọi bản vẽ); Test `tests/test_drawing.py`

**Interfaces:**
- Consumes: `assembly.build_instances`, `assembly.preliminary`, `fixture.view_block`, `fixture.place_balloons`, `fixlib.bom`.
- `draw.Sheet(landscape=True, size="A4")` – `size` ∈ `{"A4","A3"}` (A3 = 420×297); khung tên ghi đúng khổ.
- `draw.stamp_preliminary(sheet)` – chữ đỏ `SƠ BỘ – KÍCH THƯỚC ƯỚC LƯỢNG`, cao 9 mm, xoay 30°, alpha 0.35, giữa khung.
- `drawing.make_drawing(asm: dict, insts: list[dict], out_pdf: Path) -> str` – trả khổ đã dùng. Trang 1: 3 hình chiếu + iso (`view_block(..., part=None, iso=True)`), balloon, kích thước bao; trang 2: bảng kê (VT, Tên gọi, SL, Vật liệu, Ghi chú). Chọn khổ: dựng A4; nếu tỉ lệ `k` từ `fit_scale` < 0.5 thì dựng lại A3. Dấu SƠ BỘ trên **mọi trang** khi `preliminary(asm)`. Ghi thêm `<name>_ban_ve_lap.png` (dpi 80) cho Claude tự kiểm.
- CLI assembly ghi thêm `<name>_ban_ve_lap.pdf`.

- [ ] **Step 1: Viết test**

```python
def test_drawing_pdf_two_pages(tmp_path):     # pypdf/fitz không cần: đếm "/Type /Page" trong bytes == 2
def test_preliminary_stamp_text(tmp_path):    # matplotlib text: patch draw.stamp_preliminary đếm số lần gọi == 2
def test_no_stamp_when_all_measured(tmp_path):  # mọi feature meas đủ -> số lần gọi == 0
def test_large_part_uses_a3(tmp_path):        # tấm đế 600x400 -> make_drawing trả "A3"
def test_bom_rows(tmp_path):                  # fixlib.bom(insts) -> 2 dòng, tên "Tấm đế"/"Nắp", SL 1
```

- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `pytest tests/test_drawing.py tests/test_vendored.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: assembly drawing (A4/A3, balloons, parts list, preliminary stamp)`.

---

### Task 6: Đồ gá cho cụm – phương án sơ bộ

**Files:** Modify `tools/fixture/fixture.py`, `tools/fixture/fixlib.py`; Test `tests/test_fixture_assembly.py`

**Interfaces:**
- Consumes: STEP cụm và STEP `base` từ Task 4; `draw.stamp_preliminary`.
- Khóa mới trong `concepts.json` / `fixture.json` (khóa cũ giữ nguyên):
  - `"part"`: STEP **cụm** (va chạm, khoảng cách locator kiểm trên cả cụm – `load_part` đã gộp nhiều solid).
  - `"base"`: STEP chi tiết nền (tùy chọn). Khi có: kiểm trọng tâm cho **cả** `base` (lúc mới đặt vào) và cụm; dòng in thêm hậu tố ` [nền]` / ` [cụm]`.
  - `"preliminary": true` → `stamp_preliminary` trên mọi trang `concepts.pdf`.
- `fixlib.cog_check(part, fx, tag: str = "") -> list[str]` – thêm hậu tố tag; `fixlib.check(insts, part, fx, base=None)`.

- [ ] **Step 1: Viết test**

```python
def test_concepts_on_assembly(tmp_path):
    # concepts.json 2 PA: tì 3 chốt dưới tam_de + 2 chốt Ø6.6 vào lo_vit#1, lo_vit#4 (xuyên qua tấm đế, không chạm nắp)
    # chạy concepts -> exit 0, stdout có "[nền]" và "[cụm]", không có "ERROR"
def test_pin_hitting_cover_is_error(tmp_path):   # chốt dài 20 đâm vào nắp -> "ERROR" + "giao cắt"
def test_preliminary_stamp_on_concepts(tmp_path):  # đếm số lần gọi stamp == số phương án
```

- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `pytest tests/test_fixture_assembly.py tests/test_vendored.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: fixture concepts for an assembly (base + full CoG, preliminary stamp)`.

---

### Task 7: Chốt chặn "đồ gá chi tiết chỉ khi đã đo"

**Files:** Modify `tools/fixture/fixture.py`; Test `tests/test_fixture_gate.py`

**Interfaces:**
- Consumes: `assembly.load`, `spec_check.unmeasured`.
- Khóa mới bắt buộc trong `fixture.json` cho lệnh `build`: `"assembly": "<đường dẫn assembly.json>"`, `"requires_meas": ["than.lo_vit", "than.day", ...]` (các feature đồ gá chạm/định vị). Thiếu một trong hai → `ERROR fixture.json thiếu "assembly"/"requires_meas"`, exit 2.
- Trước khi dựng: với mỗi ref, gọi `unmeasured`; ref không tồn tại → `ERROR không tìm thấy <ref>` (nêu id hợp lệ); còn tham số chưa đo → mỗi dòng `ERROR <ref> chưa đo: d, at`. Có bất kỳ ERROR nào → **không ghi file nào**, exit 2, dòng cuối `Cần đo thêm <n> kích thước trước khi dựng đồ gá chi tiết.`

- [ ] **Step 1: Viết test**

```python
def test_build_blocked_when_estimated(tmp_path):   # exit 2; stdout chứa "than.lo_vit chưa đo"; out dir không có *.step
def test_build_ok_when_measured(tmp_path):         # đặt meas đủ cho lo_vit + day -> exit 0; *_assembly.step tồn tại
def test_renamed_feature_blocks(tmp_path):         # requires_meas "than.lo_cu" -> exit 2, "không tìm thấy than.lo_cu"
def test_missing_keys(tmp_path):                   # bỏ "requires_meas" -> exit 2
```

- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `pytest -v` (toàn bộ) → PASS.
- [ ] **Step 5:** Commit `feat: block detailed fixture build until locating dimensions are measured`.

---

### Task 8: Skill, CLAUDE.md, README và chạy thử toàn chuỗi

**Files:** Create 5 `SKILL.md`, `CLAUDE.md`, sửa `README.md`; Test `tests/test_skills.py`, `tests/test_end_to_end.py`

**Interfaces:**
- Consumes: mọi CLI ở Task 1–7.
- Mỗi `SKILL.md` có frontmatter `name`, `description` (tiếng Việt + từ khóa tiếng Anh); lệnh dùng `$PY` (đường dẫn in bởi `setup.ps1`) và đường dẫn tương đối gốc repo. Nội dung:
  - `chuan-bi-anh`: hỏi mã sản phẩm → tạo `san-pham/<ma-sp>/{anh-goc,anh,chi-tiet,cum-lap,do-ga}`, `trang-thai.md`; người dùng chép ảnh/video vào `anh-goc/<ma-ct>/` và `anh-goc/cum/`; chạy prep cho từng thư mục; **chỉ đọc ảnh trong `anh/`, không bao giờ mở `anh-goc/`**; báo số MB.
  - `dung-chi-tiet`: quy trình photo-to-step (chép từ SKILL.md plugin, bước 2–7), thêm: mọi feature có `id` có nghĩa, ghi neo tỉ lệ + điểm chưa chắc vào `trang-thai.md`; không `SendUserFile` – báo đường dẫn file trên máy.
  - `ghep-cum`: đọc ảnh `anh/cum/`, viết `assembly.json` (align theo lỗ/mặt), chạy assembly, sửa đến khi không `ERROR`, `WARN` lệch trục → sửa kích thước chi tiết (≤ 2 vòng); hỏi **một lần** thứ tự lắp + thao tác từng bước, ghi vào `sequence`.
  - `do-ga`: quy trình fixture-design B1–B7 với `part` = STEP cụm, `base` = STEP nền, thao tác lấy từ `sequence`; đợt 1 luôn `"preliminary": true` và dừng ở `concepts.pdf`, ghi lựa chọn A/B vào `trang-thai.md`; `build` chỉ khi Task 7 cho qua – nếu bị chặn, đọc danh sách cần đo cho người dùng.
  - `cap-nhat-so-do`: đọc `so-do.md`/tin nhắn, ánh xạ số đo vào `id` (hỏi lại khi mơ hồ), cập nhật giá trị + `meas`, dựng lại: chi tiết → cụm → bản vẽ → (đồ gá nếu đã chọn phương án).
- `CLAUDE.md`: sơ đồ quy trình 2 đợt, cấu trúc thư mục, quy tắc dữ liệu (không đọc `anh-goc/`, không commit `san-pham/`), trả lời tiếng Việt, bảng skill → khi nào dùng.
- `README.md` (tiếng Việt): cài Claude Code desktop, clone repo, `powershell -File setup.ps1`, cách bắt đầu ("Tạo sản phẩm mới mã ABC"), lưu ý IT/dữ liệu.

- [ ] **Step 1: Viết test**

```python
def test_skills_frontmatter_and_paths():
    # mọi .claude/skills/*/SKILL.md có name+description; mọi chuỗi "tools/....py" nhắc tới đều tồn tại
def test_end_to_end(tmp_path):
    # build tam_de, nap -> assembly CLI -> drawing pdf -> concepts (preliminary) -> build bị chặn (exit 2)
    # -> đánh dấu meas -> assembly lại (stdout "ĐÃ ĐO") -> build exit 0, zip STEP từng chi tiết tồn tại
def test_gitignore_excludes_data():   # "san-pham/" nằm trong .gitignore
```

- [ ] **Step 2:** FAIL. **Step 3:** viết skill/tài liệu. **Step 4:** `pytest -v` → toàn bộ PASS.
- [ ] **Step 5: Kiểm tra thủ công trên Windows (người dùng)** – chạy `setup.ps1`; trong Claude Code desktop: "Tạo sản phẩm mới mã TEST" với 1 video + 3 ảnh; xác nhận dòng `OK ... MB` < 10 MB và STEP mở được trong Solid Edge thành `.asm`.
- [ ] **Step 6:** Commit `docs: skills, CLAUDE.md and README for the two-phase workflow`.
