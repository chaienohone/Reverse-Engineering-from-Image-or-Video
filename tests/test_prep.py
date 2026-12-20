import re
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from conftest import run_tool


def _exif_image(path, size=(4000, 3000)):
    img = Image.new("RGB", size, (120, 140, 160))
    ex = Image.Exif()
    ex[0x0112] = 6                                  # Orientation: rotate 90 CW
    ex[0x8825] = {1: "N", 2: (10.0, 0.0, 0.0)}      # GPS IFD
    img.save(path, exif=ex)
    return path


def _video(path, n=120, blur=range(0, 0), all_blur=False):
    """Camera panning across a textured scene of random blocks (like walking around a part)."""
    w, h = 320, 240
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (w, h))
    rng = np.random.default_rng(0)
    scene = rng.integers(0, 60, (h, w + 12 * n, 3), dtype=np.uint8)
    for _ in range(n * 2):
        x, y = int(rng.integers(0, scene.shape[1] - 60)), int(rng.integers(0, h - 60))
        scene[y:y + int(rng.integers(20, 120)), x:x + int(rng.integers(20, 120))] += np.uint8(rng.integers(40, 190))
    for i in range(n):
        fr = np.ascontiguousarray(scene[:, i * 12:i * 12 + w])
        if all_blur or i in blur:
            fr = cv2.GaussianBlur(fr, (31, 31), 0)
        vw.write(fr)
    vw.release()
    return path


def _dhash(path):
    g = cv2.cvtColor(cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2GRAY)
    s = cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA)
    return (s[:, 1:] > s[:, :-1]).flatten()


def _sharp(path):
    g = cv2.cvtColor(cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2GRAY)
    return cv2.Laplacian(g, cv2.CV_64F).var()


def test_resize_and_strip_exif(tmp_path):
    from prep_images import prepare_image
    out = prepare_image(_exif_image(tmp_path / "a.jpg"), tmp_path / "out")
    im = Image.open(out)
    assert im.size == (1200, 1600)
    assert len(im.getexif()) == 0


def test_small_image_not_upscaled(tmp_path):
    from prep_images import prepare_image
    p = tmp_path / "s.png"
    Image.new("RGB", (800, 600), "red").save(p)
    out = prepare_image(p, tmp_path / "out")
    assert out.suffix == ".jpg"
    assert Image.open(out).size == (800, 600)


def test_heic_input(tmp_path):
    import pillow_heif
    from prep_images import prepare_image
    p = tmp_path / "iphone.heic"
    pillow_heif.from_pillow(Image.new("RGB", (3024, 4032), (10, 200, 30))).save(str(p))
    out = prepare_image(p, tmp_path / "out")
    assert out.suffix == ".jpg"
    assert max(Image.open(out).size) <= 1600


def test_unicode_path(tmp_path):
    from prep_images import prepare
    src = tmp_path / "Dự án" / "ảnh gốc"
    src.mkdir(parents=True)
    Image.new("RGB", (2000, 1500), "blue").save(src / "mặt trước.jpg")
    _video(src / "quay vòng.mp4")
    rep = prepare(src, tmp_path / "Dự án" / "ảnh")
    assert any(f.name.startswith("mặt trước") for f in rep["files"])
    assert any(f.name.startswith("quay vòng_f") for f in rep["files"])


def test_video_selects_sharp_distinct(tmp_path):
    from prep_images import extract_frames
    v = _video(tmp_path / "v.mp4", blur=range(40, 60))
    files, warns = extract_frames(v, tmp_path / "out")
    assert 3 <= len(files) <= 20
    sharp_min = min(_sharp(f) for f in files)
    blurred = cv2.GaussianBlur(cv2.imread(str(files[0])), (31, 31), 0)
    assert sharp_min > cv2.Laplacian(cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var() * 2
    hs = [_dhash(f) for f in files]
    for i in range(len(hs)):
        for j in range(i + 1, len(hs)):
            assert (hs[i] != hs[j]).sum() >= 10


def test_all_blurry_video_returns_one(tmp_path):
    from prep_images import extract_frames
    v = _video(tmp_path / "b.mp4", n=30, all_blur=True)
    files, warns = extract_frames(v, tmp_path / "out")
    assert len(files) >= 1
    assert any("mờ" in w for w in warns)


def test_cli_reports_total(tmp_path):
    Image.new("RGB", (3000, 2000), "green").save(tmp_path / "x.jpg")
    r = run_tool("prep/prep_images.py", tmp_path / "x.jpg", tmp_path / "out")
    assert r.returncode == 0, r.stderr
    last = r.stdout.strip().splitlines()[-1]
    assert re.match(r"^OK \d+ ảnh, [\d.]+ MB", last), last
