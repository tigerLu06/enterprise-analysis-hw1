def describe(df, value):
    """有效记录数、均值、中位数、样本标准差(n-1)、线性插值四分位数、极值。"""
    x = col(value)
    stats = [
        pl.len().alias("n"), x.mean().alias("mean"),
        x.median().alias("median"), x.std(ddof=1).alias("std"),
        x.quantile(0.25, interpolation="linear").alias("q1"),
        x.quantile(0.75, interpolation="linear").alias("q3"),
        x.min().alias("min"), x.max().alias("max")]
    valid = df.filter(x.is_not_null())
    by_year = (valid.group_by("report_year").agg(stats).sort("report_year")
               .with_columns(col("report_year").cast(pl.String)))
    pooled = valid.select(stats).with_columns(
        pl.lit("2019—2024").alias("report_year"))
    return pl.concat([by_year, pooled.select(by_year.columns)])


revenue_stats = describe(metrics, "revenue")
margin_stats = describe(metrics, "profit_margin")
with pl.Config(tbl_rows=-1, tbl_cols=-1, float_precision=4):
    print("营业收入（万元）分布：")
    display(revenue_stats)
    print("利润率（小数）分布：")
    display(margin_stats)
revenue_stats.write_csv(OUTPUT / "q5_revenue_stats.csv")
margin_stats.write_csv(OUTPUT / "q5_margin_stats.csv")

# 偏度相关的辅助事实：均值/中位数之比、超过 Q3 + 1.5×IQR 的记录占比
rev = metrics["revenue"].drop_nulls()
mgn = metrics["profit_margin"].drop_nulls()
for name, s in [("营业收入", rev), ("利润率", mgn)]:
    q1, q3 = s.quantile(0.25, "linear"), s.quantile(0.75, "linear")
    upper, lower = q3 + 1.5 * (q3 - q1), q1 - 1.5 * (q3 - q1)
    print(f"{name}：均值/中位数 = {s.mean() / s.median():.2f}，"
          f"高于上须 {(s > upper).sum()} 条，低于下须 {(s < lower).sum()} 条，"
          f"负值 {(s < 0).sum()} 条")

# 六年合并数据：直方图 + 箱形图
fig, axes = plt.subplots(2, 2, figsize=(12, 8))
axes[0, 0].hist(rev, bins=60, color="#4C72B0", edgecolor="white")
axes[0, 0].set(title="营业收入直方图（2019—2024 合并）", xlabel="营业收入（万元）",
               ylabel="记录数")
axes[0, 1].boxplot(rev, orientation="horizontal", widths=0.5)
axes[0, 1].set(title="营业收入箱形图", xlabel="营业收入（万元）", yticks=[])
axes[1, 0].hist(mgn, bins=60, color="#DD8452", edgecolor="white")
axes[1, 0].set(title="利润率直方图（2019—2024 合并）", xlabel="利润率（小数）",
               ylabel="记录数")
axes[1, 1].boxplot(mgn, orientation="horizontal", widths=0.5)
axes[1, 1].set(title="利润率箱形图", xlabel="利润率（小数）", yticks=[])
fig.tight_layout()
fig.savefig(FIGURES / "q5_distribution.png", dpi=150)
plt.show()

# 营业收入右偏严重，补充对数坐标直方图（使用等比对数分箱）便于观察主体分布
pos_rev = rev.filter(rev > 0)
r_min, r_max = pos_rev.min(), pos_rev.max()
log_bins = [r_min * (r_max / r_min) ** (i / 45) for i in range(46)]
fig, ax = plt.subplots(figsize=(6.5, 3.6))
ax.hist(pos_rev, bins=log_bins, color="#4C72B0", edgecolor="white")
ax.set_xscale("log")
ax.set(title="营业收入直方图（对数横轴，仅收入 > 0）", xlabel="营业收入（万元，对数刻度）",
       ylabel="记录数")
fig.tight_layout()
fig.savefig(FIGURES / "q5_revenue_log_hist.png", dpi=150)
plt.show()
