# 按 04-5 第 8—10 页：先验证企业年度键唯一并按 (firm_id, report_year) 排序，
# 同时记录上一条观测年份 previous_year，仅当 gap == 1（相邻上一年度）且上期收入 > 0 时计算同比
assert check_key(firm_year, ["firm_id", "report_year"], "计算指标前复核")
sorted_panel = firm_year.sort("firm_id", "report_year").with_columns(
    col("report_year").shift(1).over("firm_id").alias("previous_year"),
    col("revenue").shift(1).over("firm_id").alias("previous_obs_revenue"),
).with_columns(
    pl.when((col("report_year") - col("previous_year")) == 1)
    .then(col("previous_obs_revenue")).otherwise(None)
    .alias("revenue_prev_year")
)

# 交叉验证：shift+gap==1 与“年份+1 自连接”所得相邻上年收入逐值完全一致
join_prev = firm_year.join(
    firm_year.select("firm_id", (col("report_year") + 1).alias("report_year"),
                     col("revenue").alias("rev_join")),
    on=["firm_id", "report_year"], how="left", validate="1:1"
).sort("firm_id", "report_year")
assert sorted_panel["revenue_prev_year"].equals(join_prev["rev_join"])

metrics = sorted_panel.drop("previous_obs_revenue").with_columns(
    pl.when(col("revenue") > 0)
    .then(col("net_profit") / col("revenue")).alias("profit_margin"),
    pl.when(col("assets") > 0)
    .then(col("liabilities") / col("assets")).alias("debt_ratio"),
    pl.when(col("employees") > 0)
    .then(col("revenue") / col("employees")).alias("revenue_per_employee"),
    pl.when(col("revenue_prev_year") > 0)
    .then(col("revenue") / col("revenue_prev_year") - 1)
    .alias("revenue_growth"),
)
assert metrics.height == firm_year.height
assert metrics.select(firm_year.columns).equals(firm_year)

METRICS = ["profit_margin", "debt_ratio", "revenue_per_employee",
           "revenue_growth"]
SHOW = ["firm_id", "report_year", "report_id", *AMOUNTS, "employees",
        "previous_year", "revenue_prev_year", *METRICS]
display(metrics.select(SHOW).head(10))

print("各指标有效记录数（总记录数 %d）：" % metrics.height)
valid_counts = metrics.select(
    [col(m).is_not_null().sum().alias(m) for m in METRICS])
display(valid_counts)

# 核查 1（04-5 第 9—11 页）：拆分同比缺失原因，确认缺年记录绝不跨年算同比
first_obs_n = metrics["previous_year"].is_null().sum()
skip_year_rows = metrics.filter(
    col("previous_year").is_not_null()
    & ((col("report_year") - col("previous_year")) > 1))
assert skip_year_rows["revenue_growth"].is_not_null().sum() == 0
print(f"同比缺失拆分：企业首条记录无前值 {first_obs_n} 条；"
      f"有前值但中间缺年（gap > 1）{skip_year_rows.height} 条（同比非空 0 条）；"
      f"相邻年但上期收入 <= 0 或上/本期收入缺失 "
      f"{metrics['revenue_growth'].null_count() - first_obs_n - skip_year_rows.height} 条")
display(skip_year_rows.select("firm_id", "report_year", "previous_year",
                              "revenue", "revenue_prev_year",
                              "revenue_growth").head(5))

# 核查 2：任取一条记录手算四项指标
row = metrics.filter(pl.all_horizontal(col(m).is_not_null()
                                       for m in METRICS)).row(0, named=True)
prev = firm_year.filter((col("firm_id") == row["firm_id"])
                        & (col("report_year") == row["report_year"] - 1))
manual = {
    "profit_margin": row["net_profit"] / row["revenue"],
    "debt_ratio": row["liabilities"] / row["assets"],
    "revenue_per_employee": row["revenue"] / row["employees"],
    "revenue_growth": row["revenue"] / prev["revenue"][0] - 1,
}
for k, v in manual.items():
    assert abs(v - row[k]) < 1e-12
print(f"手算核对 {row['report_id']}：",
      {k: round(v, 6) for k, v in manual.items()}, "✓")

metrics_save = metrics.drop("previous_year")
metrics_save.write_csv(OUTPUT / "firm_year_metrics.csv")
save_and_verify_parquet(metrics_save, OUTPUT / "firm_year_metrics.parquet")
metrics = metrics_save
print("已保存并完成读回核验：outputs/firm_year_metrics.csv、outputs/firm_year_metrics.parquet ✓")
