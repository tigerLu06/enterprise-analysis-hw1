# 第一题　企业经营分析

《经济金融机器学习》个人综合作业第一题（20 分）。使用 2019—2024 年企业合成教学数据，完成数据清洗、多表连接、指标计算与经营分析。

## 目录结构

```text
enterprise-analysis-hw1/
├── AGENTS.md                      # 项目规则（AI 助手每次开始前读取）
├── README.md                      # 本文件：如何复跑
├── requirements.txt               # 依赖与版本
├── 第一题-企业经营分析.ipynb       # 唯一分析入口（含实际运行输出）
├── data/                          # 四份课程原始数据，只读，不上传 GitHub
├── outputs/                       # Notebook 另存的结果表与图
│   └── report/                    # 第 7 小题 HTML 分析报告
├── scripts/                       # 实际使用的辅助脚本
└── docs/
    ├── data_dictionary.md         # 输出表数据字典（字段、类型、单位、缺失含义、公式）
    ├── specs/                     # 任务说明书
    ├── ai_logs/                   # AI 交互记录
    ├── review_log.md              # 人工检查与修改记录
    └── lessons.md                 # 迭代经验
```

## 复跑方法

1. 把课程提供的四份数据放入 `data/`：`financial_batch_1.csv`、`financial_batch_2.xlsx`、`enterprise_registry.csv`、`enterprise_profile.xlsx`（不随仓库提供）。
2. 安装依赖：

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

3. 在项目根目录运行 Notebook（重启内核并全部运行）：

   ```bash
   .venv/bin/python -m nbconvert --to notebook --execute --inplace 第一题-企业经营分析.ipynb
   ```

4. 生成独立 HTML 报告：`.venv/bin/python scripts/build_report.py`，输出 `outputs/report/企业经营分析报告.html`。
5. 运行一致性核验：`.venv/bin/python scripts/verify_consistency.py`。

## 原始数据登记

| 文件 | SHA-256 |
| --- | --- |
| `enterprise_profile.xlsx` | `4244b33a7200f3e5954297a08fb2e6596ca0174b7c499fe5fa9ae0cdc6b8293d` |
| `enterprise_registry.csv` | `62fc44ca75814ef3d1d1f3f375e5d2912399cf38c344ec7f511522ee1851eebf` |
| `financial_batch_1.csv` | `1251e13b994d3fd116f580c7caece5d23ff93f86a0222a946d894de80fba46e5` |
| `financial_batch_2.xlsx` | `e81d5c9bbb05bf208a116a183c7ba8464ed4ff9638d80659d66939c10395624b` |

来源：课程材料 `个人综合作业-latest/第一题/data/`，2026-12-04 复制到本地 `data/` 并设为只读。
