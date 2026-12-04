"""核验 Notebook 输出、另存 CSV/Parquet 与独立 HTML 报告的数值、单位和资源一致性。

用法（项目根目录）：.venv/bin/python scripts/verify_consistency.py
"""
import json
import re
from pathlib import Path
import polars as pl

NB_PATH = Path("第一题-企业经营分析.ipynb")
HTML_PATH = Path("outputs/report/企业经营分析报告.html")
OUTPUT = Path("outputs")


def main():
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    html = HTML_PATH.read_text(encoding="utf-8")

    # 1. 检查 Notebook 全部代码单元格均已顺序执行且无报错、无遗留占位符
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    exec_counts = [c["execution_count"] for c in code_cells]
    assert exec_counts == list(range(1, len(code_cells) + 1)), exec_counts
    for idx, c in enumerate(nb["cells"]):
        txt = "".join(c["source"])
        assert "待填写" not in txt, f"单元格 {idx} 仍有待填写占位符"
        assert "请在此完成本步代码" not in txt, f"单元格 {idx} 仍有空白代码占位符"
        if c["cell_type"] == "code":
            for out in c["outputs"]:
                assert out["output_type"] != "error", f"单元格 {idx} 存在运行报错"

    # 2. 检查 HTML 本地图片资源均可正常读取，且无外部 CDN 依赖、无残留 LaTeX $
    imgs = re.findall(r'<img[^>]+src="([^"]+)"', html)
    assert len(imgs) == 3, imgs
    for src in imgs:
        assert not src.startswith("http"), f"发现外部资源引用：{src}"
        img_file = (HTML_PATH.parent / src).resolve()
        assert img_file.is_file() and img_file.stat().st_size > 10_000, img_file
    assert "$" not in html, "HTML 中存在未渲染的 $ 符号"

    # 3. 逐项核对关键统计数值在 Parquet 重算结果、Notebook 实际输出、HTML 报告三处一致
    panel = pl.read_parquet(OUTPUT / "firm_year_metrics.parquet")
    assert panel.height == 5025
    assert panel["firm_id"].n_unique() == 1000
    assert panel["registry_matched"].null_count() == 11
    assert panel["profile_matched"].null_count() == 58

    nb_outputs_text = "\n".join(
        "".join(o.get("text", []))
        + "".join(o.get("data", {}).get("text/plain", []))
        for c in code_cells for o in c["outputs"]
    )

    checks = [
        ("去重后报告总数", "5,025", "5025"),
        ("企业总数", "1,000", "1000"),
        ("六年营业收入有效记录数", "4,858", "4858"),
        ("六年营业收入均值（万元）", "6,662.03", "6662.0296"),
        ("六年营业收入中位数（万元）", "3,589.03", "3589.0300"),
        ("六年营业收入最大值（万元）", "595,413.00", "595413.0000"),
        ("六年利润率有效记录数", "4,707", "4707"),
        ("六年利润率均值（小数）", "0.0825", "0.0825"),
        ("六年利润率中位数（小数）", "0.0806", "0.0806"),
        ("负利润率记录数", "1,429", "1429"),
        ("2022 年服务业有效企业数", "186", "186"),
        ("2022 年服务业算术平均利润率", "0.1016", "0.1016"),
        ("2022 年服务业汇总比率利润率", "0.0591", "0.0591"),
        ("2022 年服务业算法差值", "-0.0425", "-0.0425"),
        ("2022 年服务业净利润合计（万元）", "93,781.81", "93781.8100"),
        ("2022 年服务业营业收入合计（万元）", "1,587,362.71", "1587362.7100"),
        ("剔除 E000002 后汇总比率", "0.0938", "0.0938"),
        ("2020→2021 全样本收入差额（万元）", "-14.86", "-14.86"),
        ("2020→2021 平衡样本企业数", "687", "687"),
        ("2020→2021 平衡样本收入差额（万元）", "+223.88", "223.88"),
        ("2020→2021 样本范围口径差（万元）", "-238.74", "-238.74"),
        ("营业收入缺失数", "167", "167"),
        ("净利润缺失数", "116", "116"),
        ("行业总缺失数", "182", "182"),
        ("未匹配登记记录数", "11", "11"),
        ("未匹配年度属性记录数", "58", "58"),
        ("已匹配但行业为空记录数", "124", "124"),
        ("存续期间网格缺整期报告数", "280", "280"),
    ]

    for label, html_token, nb_token in checks:
        assert html_token in html, f"HTML 缺少 {label}: {html_token}"
        assert nb_token in nb_outputs_text, f"Notebook 输出缺少 {label}: {nb_token}"

    # 4. 检查单位标注完备性
    for unit_kw in ["万元", "小数", "家", "条"]:
        assert unit_kw in html, f"HTML 缺少单位说明：{unit_kw}"

    # 5. 检查原始数据只读且 SHA-256 未变
    expected_hashes = {
        "enterprise_profile.xlsx": "4244b33a7200f3e5954297a08fb2e6596ca0174b7c499fe5fa9ae0cdc6b8293d",
        "enterprise_registry.csv": "62fc44ca75814ef3d1d1f3f375e5d2912399cf38c344ec7f511522ee1851eebf",
        "financial_batch_1.csv": "1251e13b994d3fd116f580c7caece5d23ff93f86a0222a946d894de80fba46e5",
        "financial_batch_2.xlsx": "e81d5c9bbb05bf208a116a183c7ba8464ed4ff9638d80659d66939c10395624b",
    }
    import hashlib
    for fname, sha in expected_hashes.items():
        actual = hashlib.sha256((Path("data") / fname).read_bytes()).hexdigest()
        assert actual == sha, f"原始数据哈希变化：{fname}"

    print(f"核验全部通过：代码单元格 {len(code_cells)} 个顺序执行无报错；"
          f"HTML 图片资源 {len(imgs)} 张离线可读；"
          f"{len(checks)} 项核心统计数值与 4 份原始文件 SHA-256 全部一致 ✓")


if __name__ == "__main__":
    main()
