import json
import shutil

import pytest

from conftest import run_tool


def _pads():
    return [{"id": "pad", "name": "Chốt tì Ø10", "type": "buy", "std": "DIN 6321", "material": "SUJ2",
             "kind": "rest_pad", "at": [50, -30, 0], "axis": "+Z", "d": 10, "h": 6, "host": "base",
             "mirror": ["YZ"]},
            {"id": "pad3", "name": "Chốt tì Ø10", "type": "buy", "std": "DIN 6321", "material": "SUJ2",
             "kind": "rest_pad", "at": [0, 30, 0], "axis": "+Z", "d": 10, "h": 6, "host": "base"}]


def _option(oid, pin_l):
    return {"id": oid, "name": "Chốt tì + chốt trụ vào lỗ vít",
            "scheme": [{"elem": "3 chốt tì", "pts": "1,2,3", "dof": "Tz, Rx, Ry"},
                       {"elem": "Chốt trụ lỗ vít", "pts": "4,5", "dof": "Tx, Ty"}],
            "locators": [{"label": "1", "at": [50, -30, 0], "dir": [0, 0, 1]},
                         {"label": "2", "at": [-50, -30, 0], "dir": [0, 0, 1]},
                         {"label": "3", "at": [0, 30, 0], "dir": [0, 0, 1]},
                         {"label": "4", "at": [41.7, 25, 2], "dir": [1, 0, 0]},
                         {"label": "5", "at": [45, 21.7, 2], "dir": [0, 1, 0]}],
            "components": [{"id": "base", "name": "Tấm đế", "type": "make", "material": "A6061-T6",
                            "color": "alu",
                            "features": [{"op": "add", "shape": "box", "size": [160, 100, 16], "at": [0, 0, -22]}]},
                           *_pads(),
                           {"id": "pin", "name": "Chốt trụ Ø6,55", "type": "make", "material": "SKD11",
                            "kind": "pin_round", "at": [45, 25, -6], "axis": "+Z", "d": 6.55, "l": pin_l,
                            "host": "base"}]}


@pytest.fixture
def asm_out(tmp_path, data_dir):
    r = run_tool("assembly/assembly.py", data_dir / "assembly.json", tmp_path / "asm")
    assert r.returncode == 0, r.stderr
    return tmp_path / "asm"


def _concepts(tmp_path, asm_out, pin_l=10, preliminary=True):
    spec = {"project": "Thử", "part": str(asm_out / "cum_mau_assembly.step"),
            "base": str(asm_out / "cum_mau_base.step"), "preliminary": preliminary,
            "options": [_option("A", pin_l), _option("B", pin_l)]}
    p = tmp_path / "concepts.json"
    p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return p


def test_concepts_on_assembly(tmp_path, asm_out):
    r = run_tool("fixture/fixture.py", "concepts", _concepts(tmp_path, asm_out), tmp_path / "out")
    assert r.returncode == 0, r.stderr
    assert "[nền]" in r.stdout and "[cụm]" in r.stdout
    assert "ERROR" not in r.stdout, r.stdout
    assert (tmp_path / "out" / "concepts.pdf").exists()


def test_pin_hitting_cover_is_error(tmp_path, asm_out):
    r = run_tool("fixture/fixture.py", "concepts", _concepts(tmp_path, asm_out, pin_l=20), tmp_path / "out")
    assert "ERROR" in r.stdout and "giao cắt" in r.stdout


def test_preliminary_stamp_on_concepts(tmp_path, asm_out, monkeypatch):
    import draw
    import fixture
    calls = []
    orig = draw.stamp_preliminary
    monkeypatch.setattr(draw, "stamp_preliminary", lambda sh: (calls.append(1), orig(sh)))
    fixture.cmd_concepts(str(_concepts(tmp_path, asm_out)), str(tmp_path / "out"), True)
    assert len(calls) == 2


def test_no_stamp_without_flag(tmp_path, asm_out, monkeypatch):
    import draw
    import fixture
    calls = []
    monkeypatch.setattr(draw, "stamp_preliminary", lambda sh: calls.append(1))
    fixture.cmd_concepts(str(_concepts(tmp_path, asm_out, preliminary=False)), str(tmp_path / "out"), True)
    assert calls == []
