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

# 新表逐列复查类别与范围（04-3 第 22、32 页教师备注：连接后重查类型/类别/数值范围）
for c in ["industry", "district", "enterprise_type"]:
    display(firm_year[c].value_counts(sort=True))
display(firm_year.select([*AMOUNTS, "employees"]).describe())
assert firm_year.filter(col("revenue") < 0).is_empty()
assert firm_year.filter(col("employees") < 0).is_empty()

# 期间网格诊断（04-5 第 5—7 页）：按企业存续期间 ∩ 2019—2024 列出“应有记录”的企业年度，
# 区分“缺整期报告”与“有报告但收入缺值”；网格只用于诊断，不补零、不进入分析样本
span = registry_clean.select(
    "firm_id",
    pl.max_horizontal(pl.lit(2019), col("established_date").dt.year()).alias("y0"),
    pl.min_horizontal(pl.lit(2024),
                      col("exit_date").dt.year().fill_null(2024)).alias("y1"))
period_grid = (span.with_columns(
    pl.int_ranges("y0", col("y1") + 1).alias("report_year"))
    .explode("report_year")
    .select("firm_id", col("report_year").cast(pl.Int64)))
grid_check = period_grid.join(
    firm_year.select("firm_id", "report_year", "revenue")
    .with_columns(pl.lit(True).alias("record_exists")),
    on=["firm_id", "report_year"], how="left", validate="1:1")
missing_period = grid_check.filter(col("record_exists").is_null())
missing_revenue_value = grid_check.filter(
    col("record_exists").fill_null(False) & col("revenue").is_null())
outside_span = firm_year.join(period_grid, on=["firm_id", "report_year"],
                              how="anti")
print(f"存续期间网格应有企业年度：{period_grid.height}；"
      f"缺整期报告：{missing_period.height}；有报告但收入缺值："
      f"{missing_revenue_value.height}；无法确定存续期间的报告（未匹配登记）："
      f"{outside_span.height}")
assert outside_span["registry_matched"].is_null().all()
display(missing_period.group_by("report_year").len().sort("report_year"))
missing_period.select("firm_id", "report_year").write_csv(
    OUTPUT / "missing_period_grid.csv")

# 分步样本流量（04-2 P09）：记录数、企业数在每一步如何变化
sample_flow = pl.DataFrame([
    {"step": "第一批财报原始", "rows": fin1_clean.height,
     "firms": fin1_clean["firm_id"].n_unique()},
    {"step": "第二批财报原始", "rows": fin2_clean.height,
     "firms": fin2_clean["firm_id"].n_unique()},
    {"step": "两批上下拼接", "rows": financial_stacked.height,
     "firms": financial_stacked["firm_id"].n_unique()},
    {"step": "删除完全一致副本", "rows": financial_all.height,
     "firms": financial_all["firm_id"].n_unique()},
    {"step": "左连接登记表（行数不变）", "rows": panel_registry.height,
     "firms": panel_registry["firm_id"].n_unique()},
    {"step": "左连接年度属性（企业年度表）", "rows": firm_year.height,
     "firms": firm_year["firm_id"].n_unique()},
])
display(sample_flow)
sample_flow.write_csv(OUTPUT / "sample_flow.csv")

firm_year.write_csv(OUTPUT / "firm_year_panel.csv")
save_and_verify_parquet(firm_year, OUTPUT / "firm_year_panel.parquet")
print("已保存并完成读回核验：outputs/firm_year_panel.csv、outputs/firm_year_panel.parquet ✓")
