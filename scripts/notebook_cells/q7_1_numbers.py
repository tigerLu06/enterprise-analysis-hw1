# 整理第 7 小题与 HTML 报告需要引用的结果，统一从本次运行的变量中取数
rev_all = revenue_stats.filter(col("report_year") == "2019—2024").row(0, named=True)
mgn_all = margin_stats.filter(col("report_year") == "2019—2024").row(0, named=True)
scope_pick = scope.filter(col("year") == 2021).row(0, named=True)
cov_total = coverage.filter(col("year") == "合计").row(0, named=True)
group_top = group.row(0, named=True)
rest1 = group.slice(1)

findings = {
    "sample": {
        "reports": metrics.height, "firms": metrics["firm_id"].n_unique(),
        "stacked_rows": financial_stacked.height,
        "duplicate_rows_removed": financial_stacked.height - financial_all.height,
        "registry_unmatched": registry_unmatched.height,
        "profile_unmatched": profile_unmatched.height,
        "profile_outside_fin": profile_outside_fin.height,
        "missing_period": missing_period.height,
        "period_grid": period_grid.height,
        "valid_counts": valid_counts.row(0, named=True),
    },
    "distribution": {
        "revenue": rev_all, "margin": mgn_all,
        "revenue_mean_over_median": rev_all["mean"] / rev_all["median"],
        "margin_negative_n": int((mgn < 0).sum()),
        "margin_negative_share": float((mgn < 0).mean()),
        "revenue_zero_n": int((rev == 0).sum()),
        "margin_eq_2_5": metrics.filter(col("profit_margin") == 2.5)
        ["report_id"].to_list(),
    },
    "industry_example": {
        "year": PICK_YEAR, "industry": PICK_INDUSTRY,
        "firms": pick["firms"], "mean_margin": pick["mean_margin"],
        "aggregate_margin": pick["aggregate_margin"],
        "net_profit_sum": pick["net_profit_sum"],
        "revenue_sum": pick["revenue_sum"],
        "top_firm": group_top["firm_id"], "top_revenue": group_top["revenue"],
        "top_net_profit": group_top["net_profit"],
        "top_margin": group_top["profit_margin"],
        "top_share": group_top["revenue_share"],
        "aggregate_without_top": rest1["net_profit"].sum() / rest1["revenue"].sum(),
        "mean_without_top": rest1["profit_margin"].mean(),
        "largest_gap_group": {k: largest[k] for k in
                              ["report_year", "industry", "mean_margin",
                               "aggregate_margin", "aggregate_minus_mean"]},
    },
    "scope_example": scope_pick,
    "coverage_total": cov_total,
    "spot_check": {"loss": loss_report["report_id"],
                   "top": top_report["report_id"]},
}
(OUTPUT / "report_numbers.json").write_text(
    json.dumps(findings, ensure_ascii=False, indent=2, default=str),
    encoding="utf-8")

# 报告中的两张简表也另存，HTML 直接读取，避免手抄出错
industry_margin.filter((col("report_year") == PICK_YEAR)
                       & (col("industry") == PICK_INDUSTRY)).write_csv(
    OUTPUT / "report_table_industry.csv")
scope.filter(col("year") == 2021).select(MAIN).write_csv(
    OUTPUT / "report_table_scope.csv")

print("1. 经营表现：营业收入均值 {:.2f} 万元，中位数 {:.2f} 万元（均值/中位数 {:.2f}）；"
      "利润率中位数 {:.4f}，负利润率 {} 条（{:.1%}）".format(
          rev_all["mean"], rev_all["median"],
          findings["distribution"]["revenue_mean_over_median"],
          mgn_all["median"], findings["distribution"]["margin_negative_n"],
          findings["distribution"]["margin_negative_share"]))
ie = findings["industry_example"]
print("2. 指标算法：{} 年{}，{} 家企业，算术平均 {:.4f}，汇总比率 {:.4f}；"
      "{} 收入占 {:.1%}、利润率 {:.4f}，剔除后汇总比率 {:.4f}".format(
          ie["year"], ie["industry"], ie["firms"], ie["mean_margin"],
          ie["aggregate_margin"], ie["top_firm"], ie["top_share"],
          ie["top_margin"], ie["aggregate_without_top"]))
s = scope_pick
print("3. 样本范围：{}，全样本差额 {:.2f} 万元（{} → {} 家），"
      "平衡样本差额 {:.2f} 万元（{} 家）".format(
          s["year_pair"], s["full_diff"], s["full_n_prev"], s["full_n_cur"],
          s["balanced_diff"], s["balanced_n"]))
print("4. 数据局限：营业收入缺失 {} 条、净利润缺失 {} 条、行业缺失 {} 条"
      "（未匹配属性 {} + 已匹配但为空 {}）、未匹配登记 {} 条".format(
          cov_total["revenue_missing"], cov_total["net_profit_missing"],
          cov_total["industry_missing"], cov_total["profile_unmatched"],
          cov_total["industry_null_matched"], cov_total["registry_unmatched"]))
print("已保存：outputs/report_numbers.json、report_table_industry.csv、"
      "report_table_scope.csv")
