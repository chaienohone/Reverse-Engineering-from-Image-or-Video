"""prep_images.py – chuẩn bị ảnh trên máy, trước khi Claude xem.

  python tools/prep/prep_images.py <file|thư mục> <thư mục ra>

Ảnh: xoay theo EXIF, thu nhỏ cạnh dài 1600 px (không phóng to), JPEG q85, xóa EXIF/GPS.
Video: chọn tối đa 20 khung rõ nét, khác góc nhau; video không bao giờ được gửi đi.
"""
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:  # HEIC sẽ báo lỗi khi gặp
    pillow_heif = None

for _s in (sys.stdout, sys.stderr):  # bảng mã console Windows (cp1252) không in được tiếng Việt
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp", ".bmp", ".tif", ".tiff"}
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".m4v"}
MAX_SIDE = 1600
QUALITY = 85
SHARP_ABS = 100.0      # dưới mức này (Laplacian var, ảnh 640 px) coi là mờ
MIN_HASH_DIST = 12     # bit khác nhau tối thiểu giữa 2 khung được chọn (dHash 64 bit)
WARN_MB = 10.0


def _save_jpeg(img: Image.Image, dst: Path, max_side: int, quality: int) -> Path:
    img = img.convert("RGB")
    if max(img.size) > max_side:
        k = max_side / max(img.size)
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, "JPEG", quality=quality, optimize=True)   # không truyền exif -> không có EXIF
    return dst


def prepare_image(src: Path, dst_dir: Path, max_side: int = MAX_SIDE, quality: int = QUALITY) -> Path:
    src, dst_dir = Path(src), Path(dst_dir)
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        return _save_jpeg(im, dst_dir / (src.stem + ".jpg"), max_side, quality)


def _gray640(frame):
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    k = 640 / max(g.shape)
    return cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else g


def _dhash(gray):
    s = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    return (s[:, 1:] > s[:, :-1]).flatten()


def extract_frames(video: Path, dst_dir: Path, n_max: int = 20, max_side: int = MAX_SIDE):
    video, dst_dir = Path(video), Path(dst_dir)
    warns, tmp = [], None
    path = video
    if not str(video).isascii():          # OpenCV trên Windows không mở được đường dẫn có dấu
        tmp = Path(tempfile.mkdtemp())
        path = tmp / ("v" + video.suffix.lower())
        shutil.copyfile(video, path)
    try:
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            return [], [f"WARN không mở được video {video.name}"]
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        step = max(1, round(fps * 0.25))
        cands, i = [], 0
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            if i % step == 0:
                g = _gray640(fr)
                cands.append((i, cv2.Laplacian(g, cv2.CV_64F).var(), _dhash(g), fr))
            i += 1
        cap.release()
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    if not cands:
        return [], [f"WARN video {video.name} không có khung hình"]
    med = float(np.median([c[1] for c in cands]))
    keep = [c for c in cands if c[1] >= 0.5 * med] or [max(cands, key=lambda c: c[1])]
    if max(c[1] for c in cands) < SHARP_ABS:
        warns.append(f"WARN video {video.name} có vẻ mờ – nên quay chậm, đủ sáng, lấy nét vào chi tiết")
    chosen = []
    for c in sorted(keep, key=lambda c: -c[1]):
        if all((c[2] != o[2]).sum() >= MIN_HASH_DIST for o in chosen):
            chosen.append(c)
            if len(chosen) >= n_max:
                break
    if len(chosen) < 3:
        warns.append(f"WARN video {video.name}: ít góc nhìn, nên quay chậm vòng quanh chi tiết")
    files = []
    for idx, _, _, fr in sorted(chosen, key=lambda c: c[0]):
        img = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        files.append(_save_jpeg(img, dst_dir / f"{video.stem}_f{idx:04d}.jpg", max_side, QUALITY))
    return files, warns


def prepare(src: Path, dst_dir: Path) -> dict:
    src, dst_dir = Path(src), Path(dst_dir)
    items = sorted(p for p in src.rglob("*") if p.is_file()) if src.is_dir() else [src]
    files, warns = [], []
    for p in items:
        ext = p.suffix.lower()
        try:
            if ext in IMAGE_EXT:
                files.append(prepare_image(p, dst_dir))
            elif ext in VIDEO_EXT:
                f, w = extract_frames(p, dst_dir)
                files += f
                warns += w
        except Exception as e:  # một file hỏng không làm dừng cả thư mục
            warns.append(f"WARN bỏ qua {p.name}: {type(e).__name__}: {str(e)[:100]}")
    total = sum(f.stat().st_size for f in files)
    if total / 1e6 > WARN_MB:
        warns.append(f"WARN tổng {total / 1e6:.1f} MB > {WARN_MB:g} MB – nên bớt ảnh trùng góc")
    return {"files": files, "bytes": total, "warnings": warns}


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    rep = prepare(Path(argv[0]), Path(argv[1]))
    for w in rep["warnings"]:
        print(w)
    print(f"OK {len(rep['files'])} ảnh, {rep['bytes'] / 1e6:.1f} MB -> {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
