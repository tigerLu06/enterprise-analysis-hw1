# 财报为左表，按 firm_id 左连接登记表（多对一）
# 匹配标记遵循 04-2/04-3/04-5 约定：匹配为 True，未匹配保持 null（不强行填 False）
registry_join = registry_clean.select(
    "firm_id", "firm_name", "established_date", "exit_date"
).with_columns(pl.lit(True).alias("registry_matched"))

panel_registry = financial_all.join(
    registry_join, on="firm_id", how="left", validate="m:1"
)

# 新表完整复查（04-3 第 32—33 页）：行数、完整重复、业务键、左表原字段逐值守恒、右表匹配子集一致
assert panel_registry.height == financial_all.height, "连接改变了财报行数"
if panel_registry.is_duplicated().any():
    raise ValueError("连接登记表后出现完整重复：停止并回查")
assert check_key(panel_registry, ["report_id"], "连接登记后新表")
assert check_key(panel_registry, ["firm_id", "report_year"], "连接登记后新表")

before_fin = financial_all.sort("report_id")
after_fin = panel_registry.select(financial_all.columns).sort("report_id")
assert after_fin.schema == before_fin.schema
assert after_fin.equals(before_fin), "左连接改动了财报原有字段数值或缺失位置"
assert abs(panel_registry["revenue"].sum() - financial_all["revenue"].sum()) < 1e-8

matched_reg_firms = (
    panel_registry.filter(col("registry_matched").fill_null(False))
    .select(registry_join.columns).unique().sort("firm_id")
)
expected_reg_firms = registry_join.join(
    financial_all.select("firm_id").unique(), on="firm_id", how="semi"
).sort("firm_id")
assert matched_reg_firms.equals(expected_reg_firms)
print(f"连接前 {financial_all.height} 行，连接后 {panel_registry.height} 行："
      f"左表原字段逐值守恒、右表匹配列逐值一致 ✓")

# 双向未匹配核查（04-3 第 21 页 anti join）
registry_unmatched = panel_registry.filter(col("registry_matched").is_null())
registry_outside_fin = registry_clean.join(
    financial_all.select("firm_id").unique(), on="firm_id", how="anti")
registry_unmatched.write_csv(OUTPUT / "registry_unmatched.csv")
print(f"未匹配登记信息的报告数：{registry_unmatched.height}，"
      f"涉及企业 {registry_unmatched['firm_id'].unique().sort().to_list()}；"
      f"登记表未出现在财报中的企业数：{registry_outside_fin.height}")
display(registry_unmatched.select("firm_id", "report_id", "report_year",
                                  "firm_name", "established_date",
                                  "registry_matched"))

# 时间逻辑核查（只标注不删除）：报告年度早于成立年份或晚于退出年份
timing = panel_registry.filter(
    (col("report_year") < col("established_date").dt.year())
    | (col("report_year") > col("exit_date").dt.year()))
print(f"报告年度早于成立年份或晚于退出年份的报告：{timing.height} 份")
display(timing.select("firm_id", "report_id", "report_year",
                      "established_date", "exit_date").head(10))
