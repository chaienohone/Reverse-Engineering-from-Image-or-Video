import json
import shutil

import pytest

from conftest import run_tool


@pytest.fixture
def asm_dir(tmp_path, data_dir):
    for f in ("tam_de.json", "nap.json", "assembly.json"):
        shutil.copy(data_dir / f, tmp_path / f)
    return tmp_path


def _edit(path, fn):
    d = json.loads(path.read_text(encoding="utf-8"))
    fn(d)
    path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _insts(asm_dir):
    import assembly as A
    asm = A.load(asm_dir / "assembly.json")
    return A, asm, A.build_instances(asm)


def test_nap_sits_on_than(asm_dir):
    A, asm, insts = _insts(asm_dir)
    import cadquery as cq
    bb = cq.Compound.makeCompound([i["solid"] for i in insts]).BoundingBox()
    assert abs(bb.zlen - 14) < 1e-6
    nb = [i for i in insts if i["id"] == "nap"][0]["solid"].BoundingBox()
    assert abs(nb.zmin - 10) < 1e-6 and abs(nb.zmax - 14) < 1e-6


def test_instance_dict_shape(asm_dir):
    A, asm, insts = _insts(asm_dir)
    it = insts[0]
    assert {"id", "inst", "n_inst", "solid", "spec", "info"} <= set(it)
    assert it["spec"]["name"] == "Tấm đế" and it["spec"]["type"] == "make"
    assert it["spec"]["material"] == "chưa rõ" and it["spec"]["color"] == "alu"


def test_coaxial_ok(asm_dir):
    A, asm, insts = _insts(asm_dir)
    rep = A.coaxial_report(asm, insts)
    assert len(rep) == 1 and rep[0].startswith("OK")


def test_coaxial_detects_scale_mismatch(asm_dir):
    _edit(asm_dir / "nap.json", lambda d: d["features"][1].update(at=[42, 25, 0]))
    A, asm, insts = _insts(asm_dir)
    rep = A.coaxial_report(asm, insts)
    assert rep[0].startswith("WARN") and "lệch 6.0" in rep[0]


def test_interference_detected(asm_dir):
    _edit(asm_dir / "assembly.json", lambda d: d["parts"][1]["place"][0].update(offset=[0, 0, -2]))
    A, asm, insts = _insts(asm_dir)
    rep = A.interference(insts)
    assert len(rep) == 1 and rep[0].startswith("ERROR nap#1 chồng lấn than#1")


def test_no_interference_when_touching(asm_dir):
    A, asm, insts = _insts(asm_dir)
    assert A.interference(insts) == []


def test_bad_ref_message(asm_dir):
    _edit(asm_dir / "assembly.json", lambda d: d["parts"][1]["place"][0]["align"].update(b="than.lo_vt"))
    import assembly as A
    with pytest.raises(A.AssemblyError) as e:
        A.build_instances(A.load(asm_dir / "assembly.json"))
    assert "lo_vt" in str(e.value) and "lo_vit" in str(e.value)


def test_bad_ref_cli_no_traceback(asm_dir, tmp_path):
    _edit(asm_dir / "assembly.json", lambda d: d["parts"][1]["place"][0]["align"].update(b="than.lo_vt"))
    r = run_tool("assembly/assembly.py", asm_dir / "assembly.json", tmp_path / "out")
    assert r.returncode == 2
    assert "Traceback" not in r.stderr and "lo_vt" in r.stdout


def test_rotation_then_at(asm_dir):
    def f(d):
        d["parts"][1]["place"] = [{"rot": [["X", 180]], "at": [0, 0, 20]}]
    _edit(asm_dir / "assembly.json", f)
    A, asm, insts = _insts(asm_dir)
    nb = [i for i in insts if i["id"] == "nap"][0]["solid"].BoundingBox()
    assert abs(nb.zmin - 16) < 1e-6 and abs(nb.zmax - 20) < 1e-6


def test_qty_two_instances(asm_dir):
    def f(d):
        d["parts"][1]["place"].append({"at": [0, 0, 30]})
    _edit(asm_dir / "assembly.json", f)
    A, asm, insts = _insts(asm_dir)
    naps = [i for i in insts if i["id"] == "nap"]
    assert [i["inst"] for i in naps] == [1, 2] and all(i["n_inst"] == 2 for i in naps)


def test_preliminary(asm_dir):
    import assembly as A
    assert A.preliminary(A.load(asm_dir / "assembly.json")) is True


def test_cli_outputs(asm_dir, tmp_path):
    out = tmp_path / "out"
    r = run_tool("assembly/assembly.py", asm_dir / "assembly.json", out)
    assert r.returncode == 0, r.stderr
    for f in ("cum_mau_assembly.step", "cum_mau_base.step", "cum_mau_iso.png", "step/than.step", "step/nap.step"):
        assert (out / f).exists(), f
    import cadquery as cq
    assert len(cq.importers.importStep(str(out / "cum_mau_assembly.step")).solids().vals()) == 2
    assert r.stdout.strip().splitlines()[-1].endswith("SƠ BỘ")


def test_cli_compare(asm_dir, tmp_path):
    from PIL import Image
    ph = tmp_path / "cum.jpg"
    Image.new("RGB", (400, 300), "white").save(ph)
    out = tmp_path / "out"
    r = run_tool("assembly/assembly.py", asm_dir / "assembly.json", out, "--compare", f"{ph}@-60,30")
    assert r.returncode == 0, r.stderr
    assert (out / "cum_mau_compare.png").exists()
