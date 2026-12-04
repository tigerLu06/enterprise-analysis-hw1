# ---- 以下为本人追加：显示、绘图与路径设置 ----
import json
from IPython.display import display

FIGURES = OUTPUT / "figures"
FIGURES.mkdir(exist_ok=True)
pl.Config.set_tbl_width_chars(200)
pl.Config.set_tbl_cols(20)
pl.Config.set_fmt_str_lengths(40)
plt.rcParams["font.sans-serif"] = [
    "PingFang SC", "Heiti SC", "Arial Unicode MS", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
print("polars", pl.__version__, "| 数据目录", DATA.resolve().name,
      "| 文件", sorted(p.name for p in DATA.iterdir()
                     if not p.name.startswith(".")))
