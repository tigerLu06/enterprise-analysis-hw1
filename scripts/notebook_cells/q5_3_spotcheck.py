# 选取：亏损额最大的 1 份报告、营业收入最高的 1 份报告
loss_report = (metrics.filter(col("net_profit") < 0)
               .sort("net_profit").row(0, named=True))
top_report = (metrics.filter(col("revenue").is_not_null())
              .sort("revenue", descending=True).row(0, named=True))
picked = [loss_report["report_id"], top_report["report_id"]]
print("亏损报告：", loss_report["report_id"], "| 营业收入最高：",
      top_report["report_id"])

# 按 report_id 回查两份原始财报文件（重新按文本读取，不用清洗结果）
RAW_FILES = ["financial_batch_1.csv", "financial_batch_2.xlsx"]
raw_hits = pl.concat([
    read_text_table(DATA / f).filter(col("report_id").is_in(picked))
    .select(pl.lit(f).alias("source_file"), "report_id", "amount_unit",
            col("revenue").alias("revenue_raw"),
            col("net_profit").alias("net_profit_raw"))
    for f in RAW_FILES])
spot = raw_hits.join(
    metrics.select("report_id", col("revenue").alias("revenue_wan"),
                   col("net_profit").alias("net_profit_wan"),
                   "profit_margin", "assets", "employees"),
    on="report_id", how="left")
with pl.Config(tbl_cols=-1):
    display(spot)

# 手算换算核对
factor = {"元": 1 / 10_000, "万元": 1, "百万元": 100}
for r in spot.iter_rows(named=True):
    for f in ["revenue", "net_profit"]:
        raw_num = float(r[f + "_raw"].replace("¥", "").replace(",", ""))
        assert abs(raw_num * factor[r["amount_unit"]] - r[f + "_wan"]) < 1e-6
print("原值 × 单位系数 = 清洗值：两份报告全部核对一致 ✓")

# 背景：两家企业各年度的收入与利润，判断是否为单年异常
for rid in picked:
    firm = rid.split("-")[1]
    print(f"\n{firm} 各年度（万元）：")
    with pl.Config(tbl_cols=-1):
        display(metrics.filter(col("firm_id") == firm).select(
            "report_year", "report_id", "revenue", "net_profit",
            "profit_margin", "assets", "liabilities", "employees",
            "revenue_per_employee", "industry"))

# 与同年同行业比较
for r in [loss_report, top_report]:
    peers = metrics.filter((col("report_year") == r["report_year"])
                           & (col("industry") == r["industry"]))
    print(f"{r['report_id']}：{r['report_year']} 年 {r['industry']} 共 "
          f"{peers.height} 家，收入中位数 {peers['revenue'].median():,.2f} 万元，"
          f"该报告收入排名第 "
          f"{(peers['revenue'] > r['revenue']).sum() + 1}")
