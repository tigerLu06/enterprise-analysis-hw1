fin2_clean, fin2_issues = clean_financial(DATA / "financial_batch_2.xlsx")
print("第二批清洗后记录数：", fin2_clean.height)
display(fin2_clean.head(10))
print("第二批被记为缺失的单元格（按原因）：")
display(fin2_issues.group_by("reason", "field").len().sort("reason", "field"))
fin2_clean.write_csv(OUTPUT / "financial_batch_2_clean.csv")
save_and_verify_parquet(fin2_clean, OUTPUT / "financial_batch_2_clean.parquet")

# 两批问题日志合并另存，供第 5、7 小题回查
financial_issues = pl.concat([fin1_issues, fin2_issues])
financial_issues.write_csv(OUTPUT / "financial_issue_log.csv")

# 抽查单位换算：每种单位及带货币符号的值各取一条，手算核对
fin2_text = tidy_text(read_text_table(DATA / "financial_batch_2.xlsx"))
samples = pl.concat([
    fin2_text.filter(col("amount_unit") == "元").head(1),
    fin2_text.filter(col("amount_unit") == "百万元").head(1),
    fin2_text.filter(col("revenue").str.contains("¥")).head(1),
])
check = samples.select("report_id", "amount_unit",
                       col("revenue").alias("revenue_raw")).join(
    fin2_clean.select("report_id", col("revenue").alias("revenue_wan")),
    on="report_id", how="left").unique(maintain_order=True)
display(check)
factor = {"元": 1 / 10_000, "万元": 1, "百万元": 100}
for rid, unit, raw_value, wan_value in check.iter_rows():
    manual = float(raw_value.replace("¥", "").replace(",", "")) * factor[unit]
    assert abs(manual - wan_value) < 1e-9, rid
    print(f"{rid}: {raw_value} {unit} → 手算 {manual:.4f} 万元，"
          f"清洗结果 {wan_value:.4f} 万元 ✓")
