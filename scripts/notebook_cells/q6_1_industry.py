# 每组只用利润率有效（营业收入 > 0 且净利润非缺失）且行业已知的同一批企业
industry_base = metrics.filter(col("industry").is_not_null()
                               & col("profit_margin").is_not_null())
industry_margin = (
    industry_base.group_by("report_year", "industry")
    .agg(pl.len().alias("firms"),
         col("firm_id").n_unique().alias("firms_unique"),
         col("profit_margin").mean().alias("mean_margin"),
         col("net_profit").sum().alias("net_profit_sum"),
         col("revenue").sum().alias("revenue_sum"))
    .with_columns((col("net_profit_sum") / col("revenue_sum"))
                  .alias("aggregate_margin"))
    .with_columns((col("aggregate_margin") - col("mean_margin"))
                  .alias("aggregate_minus_mean"))
    .sort("report_year", "industry"))
assert (industry_margin["firms"] == industry_margin["firms_unique"]).all()
industry_margin = industry_margin.drop("firms_unique")
with pl.Config(tbl_rows=-1, tbl_cols=-1, float_precision=4):
    display(industry_margin)
industry_margin.write_csv(OUTPUT / "q6_industry_margin.csv")

# 选取营业收入最高报告（第 5 小题第三步抽查的 E000002）所在的年度—行业组，
# 观察单个大企业如何左右汇总比率；同时列出两种算法差异最大的组作对照
largest = industry_margin.sort(col("aggregate_minus_mean").abs(),
                               descending=True).row(0, named=True)
print(f"两种算法差异绝对值最大的组：{largest['report_year']} 年 "
      f"{largest['industry']}，差异 {largest['aggregate_minus_mean']:+.4f}")
PICK_YEAR, PICK_INDUSTRY = top_report["report_year"], top_report["industry"]
pick = industry_margin.filter((col("report_year") == PICK_YEAR)
                              & (col("industry") == PICK_INDUSTRY)
                              ).row(0, named=True)
group = (industry_base
         .filter((col("report_year") == PICK_YEAR)
                 & (col("industry") == PICK_INDUSTRY))
         .with_columns((col("revenue") / col("revenue").sum())
                       .alias("revenue_share"),
                       (col("net_profit") / col("revenue").sum())
                       .alias("contribution_to_aggregate"))
         .sort("revenue", descending=True))
print(f"\n选定的组：{PICK_YEAR} 年 {PICK_INDUSTRY}，{pick['firms']} 家企业；"
      f"算术平均 {pick['mean_margin']:.4f}，汇总比率 {pick['aggregate_margin']:.4f}")
print("组内营业收入最高的 5 家企业（收入权重决定汇总比率）：")
with pl.Config(tbl_cols=-1, float_precision=4):
    display(group.select("firm_id", "revenue", "net_profit",
                         "profit_margin", "revenue_share",
                         "contribution_to_aggregate").head(5))
for k in [1, 5]:
    top_k, rest = group.head(k), group.slice(k)
    print(f"收入前 {k} 家占组内收入 {top_k['revenue_share'].sum():.2%}；剔除后"
          f"汇总比率 {rest['net_profit'].sum() / rest['revenue'].sum():.4f}，"
          f"算术平均 {rest['profit_margin'].mean():.4f}（剩余 {rest.height} 家）")
print("组内利润率最极端的企业（影响算术平均、对汇总比率影响小）：")
with pl.Config(tbl_cols=-1, float_precision=4):
    display(pl.concat([group.sort("profit_margin").head(3),
                       group.sort("profit_margin").tail(3)])
            .select("firm_id", "revenue", "net_profit", "profit_margin",
                    "revenue_share"))
