# 按 firm_id + report_year 左连接企业年度属性（一对一），匹配标记保留可空 Boolean
profile_join = profile_clean.with_columns(
    pl.lit(True).alias("profile_matched"))

firm_year_joined = panel_registry.join(
    profile_join, on=["firm_id", "report_year"], how="left", validate="1:1"
)

# 新表完整复查（04-3 第 32—35 页）：行数、完整重复、双键唯一、左表原列逐值守恒、右表匹配子集一致
assert firm_year_joined.height == panel_registry.height, "连接改变了行数"
if firm_year_joined.is_duplicated().any():
    raise ValueError("连接年度属性后出现完整重复：停止并回查")
if not check_key(firm_year_joined, ["firm_id", "report_year"], "企业年度表"):
    raise ValueError("企业年度键不唯一：停止")
assert check_key(firm_year_joined, ["report_id"], "企业年度表")

before_reg = panel_registry.sort("firm_id", "report_year")
after_reg = firm_year_joined.select(panel_registry.columns).sort("firm_id", "report_year")
assert after_reg.schema == before_reg.schema
assert after_reg.equals(before_reg), "左连接年度属性改动了原有记录"

expected_prof = profile_join.join(
    panel_registry.select("firm_id", "report_year"),
    on=["firm_id", "report_year"], how="semi"
).sort("firm_id", "report_year")
actual_prof = (
    firm_year_joined.filter(col("profile_matched").fill_null(False))
    .select(profile_join.columns).sort("firm_id", "report_year")
)
assert actual_prof.equals(expected_prof)
print("左表原有全部列逐值守恒、右表已匹配年度属性列逐值一致 ✓")

PANEL_COLUMNS = [
    "firm_id", "firm_name", "report_year", "report_id", *AMOUNTS,
    "employees", "industry", "district", "enterprise_type",
    "established_date", "exit_date", "registry_matched", "profile_matched"]
firm_year = firm_year_joined.select(PANEL_COLUMNS).sort("firm_id", "report_year")

# 双向未匹配与缺期核查（04-3 第 31 页 + 04-5 第 4—7 页“区分未匹配、字段为空与缺整期财报”）
profile_unmatched = firm_year.filter(col("profile_matched").is_null())
profile_outside_fin = profile_clean.join(
    firm_year.select("firm_id", "report_year"),
    on=["firm_id", "report_year"], how="anti"
)
profile_unmatched.write_csv(OUTPUT / "profile_unmatched.csv")

print(f"企业总数：{firm_year['firm_id'].n_unique()}")
print(f"企业年度记录数：{firm_year.height}")
print(f"未匹配年度属性的记录数：{profile_unmatched.height}")
print("已匹配属性但行业为空的记录数：",
      firm_year.filter(col("profile_matched").fill_null(False)
                       & col("industry").is_null()).height)
print(f"年度属性表存在但缺少整期财报的企业年度数（04-5 缺整期诊断，不补零）："
      f"{profile_outside_fin.height}")
display(profile_unmatched.select("firm_id", "report_year", "report_id",
                                 "industry", "profile_matched").head(10))
print("企业年度表各列空值数与前 10 行：")
display(firm_year.null_count())
display(firm_year.head(10))

firm_year.write_csv(OUTPUT / "firm_year_panel.csv")
save_and_verify_parquet(firm_year, OUTPUT / "firm_year_panel.parquet")
print("已保存并完成读回核验：outputs/firm_year_panel.csv、outputs/firm_year_panel.parquet ✓")
