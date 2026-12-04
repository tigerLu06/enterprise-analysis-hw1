"""把各小题代码写入题目 Notebook 对应的代码单元格（AI 辅助编写，执行前人工核对）。

用法（项目根目录）：.venv/bin/python scripts/fill_notebook.py
以课程发放的空白 Notebook 副本为模板，只替换“# 请在此完成本步代码”占位单元格，
并在指定位置插入作答单元格；题目原有的 Markdown 不改动。各单元格源码在
scripts/notebook_cells/ 中，写入后需重新执行 Notebook 保存实际输出。
"""
import json
from pathlib import Path

NB_PATH = Path("第一题-企业经营分析.ipynb")
CELLS = Path("scripts/notebook_cells")
TEMPLATE = CELLS / "_题目原件.ipynb"  # 课程发放的空白 Notebook 副本


def load_cells():
    return json.loads(TEMPLATE.read_text(encoding="utf-8"))


def code_cell(src):
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": src.strip("\n").splitlines(True)}


def md_cell(src):
    return {"cell_type": "markdown", "metadata": {},
            "source": src.strip("\n").splitlines(True)}


def read(name):
    return (CELLS / name).read_text(encoding="utf-8")


def main():
    nb = load_cells()
    cells = nb["cells"]
    # 以原始题目单元格的开头文字定位，避免依赖序号
    def find(prefix, start=0):
        for i in range(start, len(cells)):
            if "".join(cells[i]["source"]).startswith(prefix):
                return i
        raise KeyError(prefix)

    plan = []  # (anchor_index, action, payload)
    placeholder = "# 请在此完成本步代码并保留实际运行输出。"
    holder_ids = [i for i, c in enumerate(cells)
                  if c["cell_type"] == "code"
                  and "".join(c["source"]).strip() == placeholder]
    code_files = ["q2_1_registry.py", "q2_2_profile.py", "q2_3_batch1.py",
                  "q2_3_batch2.py", "q3_1_stack.py", "q3_2_registry.py",
                  "q3_3_profile.py", "q4_metrics.py", "q5_1_coverage.py",
                  "q5_2_distribution.py", "q5_3_spotcheck.py",
                  "q6_1_industry.py", "q6_2_scope.py", "q7_1_numbers.py"]
    assert len(holder_ids) == len(code_files), (len(holder_ids), len(code_files))
    for idx, name in zip(holder_ids, code_files):
        cells[idx] = code_cell(read(name))

    # 在题目给出的工具导入单元格末尾追加绘图与显示设置
    setup_idx = find("from pathlib import Path")
    setup_src = "".join(cells[setup_idx]["source"]).rstrip("\n")
    if "# ---- 以下为本人追加" not in setup_src:
        setup_src += "\n\n" + read("q2_0_setup_extra.py")
    cells[setup_idx] = code_cell(setup_src)

    # 插入作答 Markdown / 工具函数单元格（从后往前插，保证序号不乱）
    inserts = [
        (find("## 第 1 小题"), md_cell(read("a1_answer.md"))),
        (setup_idx, code_cell(read("q2_0_helpers.py"))),
        (setup_idx, md_cell(read("q2_0_helpers.md"))),
        (find("> 请简述处理了哪些问题"), md_cell(read("a2_answer.md"))),
        (find("### 第三步\u3000连接企业年度属性") + 1,
         md_cell(read("a3_evidence.md"))),
        (find("### 第二步\u3000统计营业收入与利润率分布") + 1,
         md_cell(read("a5_2_answer.md"))),
        (find("### 第三步\u3000抽查两份报告") + 1, md_cell(read("a5_3_answer.md"))),
        (find("## 第 6 小题") + 1, md_cell(read("a6_1_answer.md"))),
        (find("> 请结合两张统计表与折线图"), md_cell(read("a6_answer.md"))),
        (find("## 第 7 小题") + 1, md_cell(read("a7_answer.md"))),
        (find("### 第二步\u3000检查结果并制作 HTML 报告"),
         md_cell(read("a7_2_answer.md"))),
    ]
    # 每个插入都放在锚点单元格之后；同一锚点按列表顺序依次插入，
    # 后插入的排在前面（稳定排序保证同锚点按列表顺序处理）
    for anchor, cell in sorted(inserts, key=lambda x: x[0], reverse=True):
        cells.insert(anchor + 1, cell)

    nb["metadata"]["kernelspec"] = {"display_name": "Python 3",
                                    "language": "python", "name": "python3"}
    # nbformat 4.5 起每个单元格需要 id
    nb["nbformat"], nb["nbformat_minor"] = 4, 5
    for i, cell in enumerate(cells):
        cell["id"] = f"cell-{i:02d}"
    NB_PATH.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
    print("已写入", NB_PATH, "单元格数", len(cells))


if __name__ == "__main__":
    main()
