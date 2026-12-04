# 财报为左表，按 firm_id 左连接登记表（多对一）
registry_join = registry_clean.select(
    "firm_id", "firm_name", "established_date", "exit_date"
).with_columns(pl.lit(True).alias("registry_matched"))

panel_registry = financial_all.join(
    registry_join, on="firm_id", how="left", validate="m:1"
).with_columns(col("registry_matched").fill_null(False))

assert panel_registry.height == financial_all.height, "连接改变了财报行数"
assert panel_registry["report_id"].n_unique() == financial_all.height
print(f"连接前 {financial_all.height} 行，连接后 {panel_registry.height} 行：行数不变")

registry_unmatched = panel_registry.filter(~col("registry_matched"))
print(f"未匹配登记信息的报告数：{registry_unmatched.height}，"
      f"涉及企业 {registry_unmatched['firm_id'].unique().sort().to_list()}")
display(registry_unmatched.select("firm_id", "report_id", "report_year",
                                  "firm_name", "established_date"))

# 时间逻辑核查（只标注不删除）：报告年度早于成立年份或晚于退出年份
timing = panel_registry.filter(
    (col("report_year") < col("established_date").dt.year())
    | (col("report_year") > col("exit_date").dt.year()))
print(f"报告年度早于成立年份或晚于退出年份的报告：{timing.height} 份")
display(timing.select("firm_id", "report_id", "report_year",
                      "established_date", "exit_date").head(10))
