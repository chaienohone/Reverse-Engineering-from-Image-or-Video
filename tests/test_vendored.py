import json
import math

from conftest import run_tool


def test_build_part_cli(tmp_path, data_dir):
    r = run_tool("part/build.py", data_dir / "tam_de.json", tmp_path)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "tam_de.step").exists()
    assert (tmp_path / "tam_de_preview.png").exists()
    assert "OK  bbox X120.0 Y80.0 Z10.0" in r.stdout
    assert "WARN" not in r.stdout


def test_partlib_holes(data_dir):
    from partlib import build
    spec = json.load(open(data_dir / "tam_de.json", encoding="utf-8"))
    part, warnings, _ = build(spec)
    assert len(part.Solids()) == 1
    expected = 120 * 80 * 10 - 4 * math.pi * 3.3 ** 2 * 10
    assert abs(part.Volume() - expected) < 1


def test_fixture_concepts_template(tmp_path, data_dir):
    r = run_tool("part/build.py", data_dir / "tam_de.json", tmp_path / "p")
    assert r.returncode == 0, r.stderr
    from conftest import TOOLS
    spec = json.load(open(TOOLS / "fixture/templates/concepts_example.json", encoding="utf-8"))
    spec["part"] = str(tmp_path / "p" / "tam_de.step")
    cj = tmp_path / "concepts.json"
    cj.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    r = run_tool("fixture/fixture.py", "concepts", cj, tmp_path / "out")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "out" / "concepts.pdf").exists()
