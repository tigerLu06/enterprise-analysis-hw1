# 上一年度收入：把每条记录的年份 +1 后按企业年度键连接，
# 保证只使用“相邻上一年度”，缺年时同比自然为缺失
previous_revenue = firm_year.select(
    "firm_id", (col("report_year") + 1).alias("report_year"),
    col("revenue").alias("revenue_prev_year"))

metrics = firm_year.join(
    previous_revenue, on=["firm_id", "report_year"], how="left",
    validate="1:1"
).with_columns(
    pl.when(col("revenue") > 0)
    .then(col("net_profit") / col("revenue")).alias("profit_margin"),
    pl.when(col("assets") > 0)
    .then(col("liabilities") / col("assets")).alias("debt_ratio"),
    pl.when(col("employees") > 0)
    .then(col("revenue") / col("employees")).alias("revenue_per_employee"),
    pl.when(col("revenue_prev_year") > 0)
    .then(col("revenue") / col("revenue_prev_year") - 1)
    .alias("revenue_growth"),
).sort("firm_id", "report_year")
assert metrics.height == firm_year.height

METRICS = ["profit_margin", "debt_ratio", "revenue_per_employee",
           "revenue_growth"]
SHOW = ["firm_id", "report_year", "report_id", *AMOUNTS, "employees",
        "revenue_prev_year", *METRICS]
display(metrics.select(SHOW).head(10))

print("各指标有效记录数（总记录数 %d）：" % metrics.height)
valid_counts = metrics.select(
    [col(m).is_not_null().sum().alias(m) for m in METRICS])
display(valid_counts)

# 核查 1：上一年度缺报告（但更早年份有报告）时，同比必须为缺失
has_report = firm_year.select("firm_id", "report_year")
gap_years = metrics.filter(col("report_year") > 2019).join(
    has_report.with_columns(col("report_year") + 1), on=["firm_id", "report_year"],
    how="anti")
print(f"上一年度没有报告的记录：{gap_years.height} 条，"
      f"其中同比非缺失 {gap_years['revenue_growth'].is_not_null().sum()} 条")
display(gap_years.select("firm_id", "report_year", "revenue",
                         "revenue_prev_year", "revenue_growth").head(5))
assert gap_years["revenue_growth"].is_not_null().sum() == 0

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

metrics.write_csv(OUTPUT / "firm_year_metrics.csv")
metrics.write_parquet(OUTPUT / "firm_year_metrics.parquet")
print("已保存：outputs/firm_year_metrics.csv、outputs/firm_year_metrics.parquet")
