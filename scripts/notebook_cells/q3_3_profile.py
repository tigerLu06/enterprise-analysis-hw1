# 按 firm_id + report_year 左连接企业年度属性（一对一）
profile_join = profile_clean.with_columns(
    pl.lit(True).alias("profile_matched"))

firm_year = panel_registry.join(
    profile_join, on=["firm_id", "report_year"], how="left", validate="1:1"
).with_columns(col("profile_matched").fill_null(False))

assert firm_year.height == panel_registry.height, "连接改变了行数"
if not check_key(firm_year, ["firm_id", "report_year"], "企业年度表"):
    raise ValueError("企业年度键不唯一：停止")

PANEL_COLUMNS = [
    "firm_id", "firm_name", "report_year", "report_id", *AMOUNTS,
    "employees", "industry", "district", "enterprise_type",
    "established_date", "exit_date", "registry_matched", "profile_matched"]
firm_year = firm_year.select(PANEL_COLUMNS).sort("firm_id", "report_year")

profile_unmatched = firm_year.filter(~col("profile_matched"))
print(f"企业总数：{firm_year['firm_id'].n_unique()}")
print(f"企业年度记录数：{firm_year.height}")
print(f"未匹配年度属性的记录数：{profile_unmatched.height}")
print("已匹配属性但行业为空的记录数：",
      firm_year.filter(col("profile_matched") & col("industry").is_null()).height)
display(profile_unmatched.select("firm_id", "report_year", "report_id",
                                 "industry").head(10))
display(firm_year.head(10))

firm_year.write_csv(OUTPUT / "firm_year_panel.csv")
firm_year.write_parquet(OUTPUT / "firm_year_panel.parquet")
print("已保存：outputs/firm_year_panel.csv、outputs/firm_year_panel.parquet")
