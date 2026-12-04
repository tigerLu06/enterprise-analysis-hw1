# 上下拼接两批清洗后的财报（列名、类型一致）
assert fin1_clean.schema == fin2_clean.schema
financial_stacked = pl.concat([fin1_clean, fin2_clean], how="vertical")
print(f"拼接后行数：{financial_stacked.height} = 第一批 {fin1_clean.height}"
      f" + 第二批 {fin2_clean.height}")

# 完整重复：批内副本 + 两批重叠年份（2021—2022）的同一报告
dup_mask = financial_stacked.is_duplicated()
print(f"完整重复记录涉及行数：{dup_mask.sum()}"
      f"（对应 {financial_stacked.filter(dup_mask)['report_id'].n_unique()} 份报告）")
display(financial_stacked.filter(dup_mask)
        .sort("report_id", maintain_order=True).head(10))

financial_all = financial_stacked.unique(maintain_order=True)
print(f"删除完全一致的副本：{financial_stacked.height - financial_all.height} 行")

# 去掉完整重复后检查两个业务键；若仍有同键多行则停止，不任取一行
rid_ok = check_key(financial_all, ["report_id"], "合并财报")
fy_ok = check_key(financial_all, ["firm_id", "report_year"], "合并财报")
if not (rid_ok and fy_ok):
    raise ValueError("去重后仍有同键多行：停止计算，回查清洗过程")

print(f"去重后报告数：{financial_all.height}")
display(financial_all.group_by("report_year").len().sort("report_year"))
