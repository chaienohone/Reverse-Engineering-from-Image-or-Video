import json
import shutil

from conftest import run_tool
from test_fixture_assembly import _option
from test_fixture_gate import _measure


def test_end_to_end(tmp_path, data_dir):
    w = tmp_path
    for f in ("tam_de.json", "nap.json", "assembly.json"):
        shutil.copy(data_dir / f, w / f)
    for part in ("tam_de", "nap"):
        r = run_tool("part/build.py", w / f"{part}.json", w / "ct" / part)
        assert r.returncode == 0 and (w / "ct" / part / f"{part}.step").exists()
    r = run_tool("assembly/assembly.py", w / "assembly.json", w / "asm")
    assert r.returncode == 0 and r.stdout.strip().endswith("SƠ BỘ")
    assert (w / "asm" / "cum_mau_ban_ve_lap.pdf").exists()
    concepts = {"project": "E2E", "part": str(w / "asm" / "cum_mau_assembly.step"),
                "base": str(w / "asm" / "cum_mau_base.step"), "preliminary": True,
                "options": [_option("A", 10), _option("B", 10)]}
    (w / "concepts.json").write_text(json.dumps(concepts, ensure_ascii=False), encoding="utf-8")
    r = run_tool("fixture/fixture.py", "concepts", w / "concepts.json", w / "dg")
    assert r.returncode == 0 and "ERROR" not in r.stdout
    o = _option("B", 10)
    fx = {"part": concepts["part"], "base": concepts["base"], "asm_name": "DG_E2E",
          "assembly": "assembly.json", "requires_meas": ["than.lo_vit", "than.than"],
          "fixture": {"locators": o["locators"], "components": o["components"]}}
    (w / "fixture.json").write_text(json.dumps(fx, ensure_ascii=False), encoding="utf-8")
    r = run_tool("fixture/fixture.py", "build", w / "fixture.json", w / "dg3d")
    assert r.returncode == 2
    _measure(w / "tam_de.json", {"lo_vit", "than"})
    _measure(w / "nap.json", {"lo_vit", "than"})
    r = run_tool("assembly/assembly.py", w / "assembly.json", w / "asm")
    assert r.returncode == 0 and r.stdout.strip().endswith("ĐÃ ĐO")
    r = run_tool("fixture/fixture.py", "build", w / "fixture.json", w / "dg3d")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (w / "dg3d" / "DG_E2E_step_tung_chi_tiet.zip").exists()
