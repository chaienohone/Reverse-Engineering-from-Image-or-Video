import json
import shutil

import pytest


@pytest.fixture
def asm_dir(tmp_path, data_dir):
    for f in ("tam_de.json", "nap.json", "assembly.json"):
        shutil.copy(data_dir / f, tmp_path / f)
    return tmp_path


def _all_measured(path):
    from spec_check import feature_params
    d = json.loads(path.read_text(encoding="utf-8"))
    for f in d["features"]:
        f["meas"] = feature_params(f)
    path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _draw(asm_dir, tmp_path):
    import assembly as A
    import drawing
    asm = A.load(asm_dir / "assembly.json")
    insts = A.build_instances(asm)
    pdf = tmp_path / "out" / "cum_ban_ve_lap.pdf"
    pdf.parent.mkdir(exist_ok=True)
    return drawing.make_drawing(asm, insts, pdf), pdf


@pytest.fixture
def stamp_calls(monkeypatch):
    import draw
    calls = []
    orig = draw.stamp_preliminary
    monkeypatch.setattr(draw, "stamp_preliminary", lambda sh: (calls.append(1), orig(sh)))
    return calls


def test_drawing_pdf_two_pages(asm_dir, tmp_path, stamp_calls):
    size, pdf = _draw(asm_dir, tmp_path)
    assert pdf.read_bytes().count(b"/Type /Page\n") + pdf.read_bytes().count(b"/Type /Page ") == 2
    assert (pdf.parent / "cum_ban_ve_lap.png").exists()
    assert size == "A4"


def test_preliminary_stamp_on_every_page(asm_dir, tmp_path, stamp_calls):
    _draw(asm_dir, tmp_path)
    assert len(stamp_calls) == 2


def test_no_stamp_when_all_measured(asm_dir, tmp_path, stamp_calls):
    _all_measured(asm_dir / "tam_de.json")
    _all_measured(asm_dir / "nap.json")
    _draw(asm_dir, tmp_path)
    assert stamp_calls == []


def test_large_part_uses_a3(asm_dir, tmp_path):
    for f in ("tam_de.json", "nap.json"):
        d = json.loads((asm_dir / f).read_text(encoding="utf-8"))
        d["features"][0]["size"][:2] = [600, 400]
        (asm_dir / f).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    size, _ = _draw(asm_dir, tmp_path)
    assert size == "A3"


def test_sheet_a3_dimensions():
    import draw
    sh = draw.Sheet(True, size="A3")
    assert (sh.W, sh.H) == (420, 297)


def test_bom_rows(asm_dir):
    import assembly as A
    import fixlib
    insts = A.build_instances(A.load(asm_dir / "assembly.json"))
    rows = fixlib.bom(insts)
    assert [(r["name"], r["qty"]) for r in rows] == [("Tấm đế", 1), ("Nắp", 1)]


def test_assembly_cli_writes_drawing(asm_dir, tmp_path):
    from conftest import run_tool
    r = run_tool("assembly/assembly.py", asm_dir / "assembly.json", tmp_path / "o")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "o" / "cum_mau_ban_ve_lap.pdf").exists()
