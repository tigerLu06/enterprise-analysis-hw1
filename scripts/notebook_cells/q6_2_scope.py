revenue_panel = metrics.filter(col("revenue").is_not_null()).select(
    "firm_id", "report_year", "revenue")

rows = []
for year in range(2020, 2025):
    prev = revenue_panel.filter(col("report_year") == year - 1)
    cur = revenue_panel.filter(col("report_year") == year)
    both = prev.join(cur, on="firm_id", how="inner", suffix="_cur",
                     validate="1:1")
    exited = prev.join(cur, on="firm_id", how="anti")     # 只在上年有值
    entered = cur.join(prev, on="firm_id", how="anti")    # 只在本年有值
    rows.append({
        "year_pair": f"{year - 1}→{year}", "year": year,
        "full_n_prev": prev.height, "full_n_cur": cur.height,
        "full_mean_prev": prev["revenue"].mean(),
        "full_mean_cur": cur["revenue"].mean(),
        "balanced_n": both.height,
        "balanced_mean_prev": both["revenue"].mean(),
        "balanced_mean_cur": both["revenue_cur"].mean(),
        "only_prev_n": exited.height, "only_prev_mean": exited["revenue"].mean(),
        "only_cur_n": entered.height, "only_cur_mean": entered["revenue"].mean(),
    })
scope = pl.DataFrame(rows).with_columns(
    (col("full_mean_cur") - col("full_mean_prev")).alias("full_diff"),
    (col("balanced_mean_cur") - col("balanced_mean_prev")).alias("balanced_diff"),
).with_columns((col("full_diff") - col("balanced_diff")).alias("scope_gap"))

# 核对：全样本 = 共同企业 + 仅一年有值的企业
assert (scope["full_n_prev"] == scope["balanced_n"] + scope["only_prev_n"]).all()
assert (scope["full_n_cur"] == scope["balanced_n"] + scope["only_cur_n"]).all()

MAIN = ["year_pair", "full_n_prev", "full_n_cur", "full_mean_prev",
        "full_mean_cur", "full_diff", "balanced_n", "balanced_mean_prev",
        "balanced_mean_cur", "balanced_diff", "scope_gap"]
with pl.Config(tbl_rows=-1, tbl_cols=-1, float_precision=2):
    print("两种样本范围的平均营业收入（万元）与差额：")
    display(scope.select(MAIN))
    print("样本进出：仅上年有值 / 仅本年有值的企业数与平均收入（万元）：")
    display(scope.select("year_pair", "only_prev_n", "only_prev_mean",
                         "only_cur_n", "only_cur_mean"))
scope.write_csv(OUTPUT / "q6_sample_scope.csv")

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(scope["year"], scope["full_diff"], marker="o", label="全样本")
ax.plot(scope["year"], scope["balanced_diff"], marker="s", label="平衡样本")
ax.axhline(0, color="grey", linewidth=0.8)
for x, y1, y2 in zip(scope["year"], scope["full_diff"], scope["balanced_diff"]):
    # 较大的值标在点上方、较小的标在下方，避免两组标签重叠
    for y, other, color in [(y1, y2, "C0"), (y2, y1, "C1")]:
        ax.annotate(f"{y:,.0f}", (x, y), textcoords="offset points",
                    xytext=(0, 8 if y >= other else -15), ha="center",
                    fontsize=8, color=color)
ax.set_xticks(scope["year"].to_list(), scope["year_pair"].to_list())
ax.margins(x=0.08, y=0.18)
ax.set(title="相邻年份平均营业收入差额：全样本 vs 平衡样本",
       xlabel="相邻年份", ylabel="本年均值 − 上年均值（万元）")
ax.legend()
fig.tight_layout()
fig.savefig(FIGURES / "q6_scope_diff.png", dpi=150)
plt.show()
