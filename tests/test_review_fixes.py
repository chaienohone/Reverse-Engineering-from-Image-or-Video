"""Tests for the final-review findings (Important #1–#7)."""
import json
import os
import shutil
import time
import tracemalloc

import cv2
import numpy as np
import pytest
from PIL import Image

from conftest import ROOT, run_tool
from test_fixture_assembly import _option
from test_fixture_gate import _fixture_json, _measure, work  # noqa: F401  (fixture)


# ---- #1 feature without id is never "measured"
def test_unmeasured_counts_features_without_id():
    from spec_check import unmeasured
    spec = {"name": "x", "features": [{"op": "add", "shape": "box", "size": [10, 10, 10]}]}
    assert unmeasured(spec) == {"#0": ["size"]}


def test_assembly_refuses_spec_failing_check(tmp_path, data_dir):
    import assembly as A
    for f in ("tam_de.json", "nap.json", "assembly.json"):
        shutil.copy(data_dir / f, tmp_path / f)
    d = json.loads((tmp_path / "nap.json").read_text(encoding="utf-8"))
    del d["features"][0]["id"]
    (tmp_path / "nap.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(A.AssemblyError) as e:
        A.load(tmp_path / "assembly.json")
    assert "nap" in str(e.value) and "thiếu id" in str(e.value)


# ---- #2 detailed build refuses on ERROR checks and on stale STEP inputs
def test_build_refuses_on_check_error(work):  # noqa: F811
    _measure(work / "tam_de.json", {"lo_vit", "than"})
    r = run_tool("assembly/assembly.py", work / "assembly.json", work / "asm")
    assert r.returncode == 0
    p = _fixture_json(work)
    d = json.loads(p.read_text(encoding="utf-8"))
    d["fixture"]["locators"][0]["at"] = [50, -30, -3]          # locator 3 mm below the part
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    out = work / "out"
    r = run_tool("fixture/fixture.py", "build", p, out)
    assert r.returncode == 3, r.stdout
    assert not (out.exists() and list(out.rglob("*.step")))


def test_build_refuses_stale_step(work):  # noqa: F811
    _measure(work / "tam_de.json", {"lo_vit", "than"})       # spec changed after the assembly STEP was built
    later = time.time() + 5
    os.utime(work / "tam_de.json", (later, later))
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work), work / "out")
    assert r.returncode == 2 and "cũ hơn" in r.stdout


# ---- #7 part/base resolved relative to the spec file
def test_concepts_relative_part_paths(tmp_path, data_dir):
    r = run_tool("assembly/assembly.py", data_dir / "assembly.json", tmp_path / "asm")
    assert r.returncode == 0
    (tmp_path / "dg").mkdir()
    spec = {"project": "rel", "part": "../asm/cum_mau_assembly.step", "base": "../asm/cum_mau_base.step",
            "options": [_option("A", 10), _option("B", 10)]}
    p = tmp_path / "dg" / "concepts.json"
    p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    r = run_tool("fixture/fixture.py", "concepts", p, tmp_path / "dg" / "out", cwd=str(ROOT))
    assert r.returncode == 0, r.stderr[-500:]


# ---- #5 video frames are not all held in memory
def test_extract_frames_memory_bounded(tmp_path):
    from prep_images import extract_frames
    v = tmp_path / "big.mp4"
    w, h = 1920, 1080
    vw = cv2.VideoWriter(str(v), cv2.VideoWriter_fourcc(*"mp4v"), 30, (w, h))
    rng = np.random.default_rng(1)
    base = rng.integers(0, 255, (h, w + 4 * 90, 3), dtype=np.uint8)
    for i in range(90):
        vw.write(np.ascontiguousarray(base[:, i * 4:i * 4 + w]))
    vw.release()
    tracemalloc.start()
    files, _ = extract_frames(v, tmp_path / "out")
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert files
    assert peak < 60e6, peak            # 23 candidates × 6 MB would be ~140 MB


# ---- #6 iPhone Live Photo clips are skipped
def test_live_photo_mov_skipped(tmp_path):
    from prep_images import prepare
    from test_prep import _video
    src = tmp_path / "src"
    src.mkdir()
    Image.new("RGB", (2000, 1500), "blue").save(src / "IMG_0001.jpg")
    _video(src / "IMG_0001.mov", n=60)                   # 2 s clip, same stem
    rep = prepare(src, tmp_path / "out")
    assert [f.name for f in rep["files"]] == ["IMG_0001.jpg"]
    assert any("Live Photo" in w for w in rep["warnings"])


# ---- #3 / #4 Windows setup
def test_skills_setup_command_and_crlf_safe_path():
    for sk in (ROOT / ".claude" / "skills").glob("*/SKILL.md"):
        t = sk.read_text(encoding="utf-8")
        assert "-ExecutionPolicy Bypass -File setup.ps1" in t, sk
        assert "tr -d '\\r' < .python-path" in t, sk


def test_setup_writes_python_path_only_on_success():
    t = (ROOT / "setup.ps1").read_text(encoding="utf-8")
    assert "[System.IO.File]::WriteAllText(" in t        # UTF-8 without BOM, no trailing newline
    i = t.index(".python-path")
    assert "LASTEXITCODE -eq 0" in t[t.rindex("if", 0, i) - 5:i]
