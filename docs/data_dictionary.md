# 数据字典（输出表）

> 依据 04-2 P03“名称反映含义，字典保存口径”与 04-3 第 35 页“交付企业表、问题明细、字典和处理说明”编写。记录原字段→标准字段映射、类型、单位、缺失含义、派生公式与来源。所有表由 `第一题-企业经营分析.ipynb` 从 `data/` 原件重建，原件只读不覆盖。

## 1. 原始输入 → 清洗表

| 原始文件 | 清洗表（`outputs/`） | 一行代表 | 业务键 | 行数（原始 → 清洗） |
| --- | --- | --- | --- | --- |
| `enterprise_registry.csv` | `registry_clean.parquet/.csv` | 一家企业 | `firm_id` | 998 → 998 |
| `enterprise_profile.xlsx`（`data` 表） | `profile_clean.parquet/.csv` | 一家企业一个报告年 | `firm_id + report_year` | 5,244 → 5,244 |
| `financial_batch_1.csv` | `financial_batch_1_clean.parquet/.csv` | 一份财务报告（含 3 对完整副本，本步不去重） | `report_id`；`firm_id + report_year` | 3,195 → 3,195 |
| `financial_batch_2.xlsx`（`data` 表） | `financial_batch_2_clean.parquet/.csv` | 同上（含 3 对完整副本） | 同上 | 3,485 → 3,485 |

原始列名均已是 snake_case 英文，读取后**未改名**；`amount_unit` 只用于换算，换算后金额统一为万元，清洗表不再保留该列（原单位可按 `report_id` 回查原件，见第 5 小题第三步）。

## 2. 企业年度表 `firm_year_panel` 与指标表 `firm_year_metrics`

一行 = 一家企业一个报告年度；键 `firm_id + report_year`（`report_id` 同样唯一）；5,025 行、1,000 家企业。

| 字段 | 类型 | 单位 / 取值 | 来源与处理 | 缺失含义 |
| --- | --- | --- | --- | --- |
| `firm_id` | String | `E` + 6 位数字 | 财报；保持文本 | 不允许缺失 |
| `firm_name` | String | — | 登记表左连接（m:1） | 登记表未收录该企业（`registry_matched` 为 null） |
| `report_year` | Int64 | 2019—2024 | 财报；报告所属年度，**不是成立年或公布年** | 不允许缺失 |
| `report_id` | String | `REP-E######-YYYY-n` | 财报；保持文本 | 不允许缺失 |
| `revenue` | Float64 | 万元，≥ 0 | 元 ÷ 10,000、万元 × 1、百万元 × 100；负值置空 | 原值缺失/占位符、单位不明或为负 |
| `net_profit` | Float64 | 万元，可负 | 同上换算 | 原值缺失或单位不明 |
| `assets` | Float64 | 万元，≥ 0 | 同上；负值置空；恒等式差额 > 0.03 万元置空 | 单位不明、为负或恒等式异常 |
| `liabilities` | Float64 | 万元，≥ 0 | 同上 | 单位不明、为负或恒等式异常 |
| `equity` | Float64 | 万元，可负 | 同上 | 单位不明或恒等式异常 |
| `employees` | Int64 | 人，非负整数 | 非整数或负数置空 | 原值不合规 |
| `industry` | String | 信息业 / 制造业 / 商贸业 / 服务业 | 年度属性表左连接（1:1），报告当年年末属性 | 未匹配属性（`profile_matched` 为 null）或已匹配但原值为空 |
| `district` | String | 东区 / 南区 / 西区 | 同上 | 未匹配属性 |
| `enterprise_type` | String | 国有 / 外资 / 民营 | 同上 | 未匹配属性 |
| `established_date` | Date | YYYY-MM-DD | 登记表 | 登记表未收录 |
| `exit_date` | Date | YYYY-MM-DD | 登记表 | **暂未记录退出**（不等于永久存续），或登记表未收录 |
| `registry_matched` | Boolean（可空） | True / null | 连接标记 | null = 未匹配到登记记录；**不填 False**（04-2 布尔标记约定） |
| `profile_matched` | Boolean（可空） | True / null | 连接标记 | null = 未匹配到年度属性记录 |
| `revenue_prev_year` | Float64 | 万元 | 同一企业**相邻上一年度**收入（年份差 = 1） | 首条记录、上一年度缺整期或上年收入缺失 |
| `profit_margin` | Float64 | 小数比率 | `net_profit / revenue`，仅 `revenue > 0` | 条件不满足或分子缺失 |
| `debt_ratio` | Float64 | 小数比率 | `liabilities / assets`，仅 `assets > 0` | 条件不满足或分子缺失 |
| `revenue_per_employee` | Float64 | 万元/人 | `revenue / employees`，仅 `employees > 0` | 条件不满足或分子缺失 |
| `revenue_growth` | Float64 | 小数比率 | `revenue / revenue_prev_year − 1`，仅上年收入 > 0 | 条件不满足或本年收入缺失 |

## 3. 问题明细与诊断文件

| 文件 | 内容 |
| --- | --- |
| `financial_issue_log.csv` | 第 2 小题每个被置为缺失的单元格：来源文件、`report_id`、字段、原始文本值、原因 |
| `financial_full_duplicates.csv` | 两批拼接后全部业务字段完全一致的副本（3,307 行，对应 1,652 份报告） |
| `registry_unmatched.csv` | 未匹配登记信息的 11 份报告（E000081、E000559） |
| `profile_unmatched.csv` | 未匹配年度属性的 58 份报告 |
| `missing_period_grid.csv` | 按企业存续期间 ∩ 2019—2024 构造期间网格后，**缺整期报告**的企业年度（仅诊断，不补零） |
| `sample_flow.csv` | 分步样本流量：每步记录数与企业数 |
