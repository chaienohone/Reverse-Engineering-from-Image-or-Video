"""drawing.py – bản vẽ lắp (PDF TCVN): 3 hình chiếu + iso, số vị trí, bảng kê.

Khổ A4; nếu tỉ lệ nhỏ hơn 1:2 thì dựng lại khổ A3. Còn kích thước ước lượng -> dấu SƠ BỘ
trên mọi trang.
"""
import datetime
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _sub in ("part", "fixture"):
    _p = str(HERE.parent / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import matplotlib  # noqa: E402
matplotlib.use("Agg")
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

import draw as D  # noqa: E402
import fixlib as F  # noqa: E402
import fixture as FX  # noqa: E402

MIN_A4_SCALE = 0.5


def _page1(asm, insts, bl, size):
    sh = D.Sheet(True, size=size)
    V, sc = FX.view_block(sh, insts, None, (sh.fx0, sh.fy0 + 35, sh.fx1, sh.fy1), False,
                          gap=15, iso=True, mL=26)
    return sh, V, sc


def make_drawing(asm: dict, insts: list, out_pdf) -> str:
    import assembly as A
    out_pdf = Path(out_pdf)
    prelim = A.preliminary(asm)
    bl = F.bom(insts)
    title = asm.get("title", asm.get("name", "Cụm lắp"))
    date = datetime.date.today().strftime("%d/%m/%Y")
    size = "A4"
    sh, V, sc = _page1(asm, insts, bl, size)
    if V["front"].k < MIN_A4_SCALE:
        D.plt.close(sh.fig)
        size = "A3"
        sh, V, sc = _page1(asm, insts, bl, size)
    with PdfPages(out_pdf) as pdf:
        FX.place_balloons(sh, V, insts, bl)
        sh.title_block(title, material="—", scale=sc, sheet="1/2", subtitle="BẢN VẼ LẮP", date=date)
        if prelim:
            D.stamp_preliminary(sh)
        sh.png(out_pdf.with_suffix(".png"), dpi=80)
        sh.save(pdf)
        sh = D.Sheet(True, size=size)
        sh.text(sh.fx0 + 3, sh.fy1 - 8, "BẢNG KÊ CHI TIẾT", 4.2, weight="bold")
        cols = [("VT", 12, "c"), ("Tên gọi", 90, "l"), ("SL", 12, "c"), ("Vật liệu", 60, "l"),
                ("Ghi chú", 80, "l")]
        D.table(sh, sh.fx0 + 3, sh.fy1 - 14, cols,
                [[l["pos"], l["name"], l["qty"], l["material"], l["note"]] for l in bl], h=2.3, row_h=6.0)
        sh.title_block(title, material="—", scale="—", sheet="2/2", subtitle="BẢNG KÊ", date=date)
        if prelim:
            D.stamp_preliminary(sh)
        sh.save(pdf)
    return size
