# 上下拼接两批清洗后的财报（列名、类型一致）
assert fin1_clean.schema == fin2_clean.schema
financial_stacked = pl.concat([fin1_clean, fin2_clean], how="vertical")
print(f"拼接后行数：{financial_stacked.height} = 第一批 {fin1_clean.height}"
      f" + 第二批 {fin2_clean.height}")

# 完整重复：按全部业务字段识别批内副本与跨批（2021—2022 重叠期）同一报告副本
dup_mask = financial_stacked.is_duplicated()
full_dups = financial_stacked.filter(dup_mask).sort("report_id", maintain_order=True)
full_dups.write_csv(OUTPUT / "financial_full_duplicates.csv")

b1_inner_extra = fin1_clean.height - fin1_clean.unique().height
b2_inner_extra = fin2_clean.height - fin2_clean.unique().height
cross_overlap = (fin1_clean.unique().height + fin2_clean.unique().height
                 - financial_stacked.unique().height)
print(f"完整重复记录涉及行数：{dup_mask.sum()}"
      f"（对应 {full_dups['report_id'].n_unique()} 份报告）")
display(full_dups.head(10))

financial_all = financial_stacked.unique(maintain_order=True)
removed = financial_stacked.height - financial_all.height
assert removed == b1_inner_extra + b2_inner_extra + cross_overlap
# 只删确认的完整副本：去重前后报告编号集合不变，不丢失任何一份报告（04-3 第 17 页）
assert financial_all["report_id"].n_unique() == financial_stacked["report_id"].n_unique()
assert set(financial_all["report_id"]) == set(financial_stacked["report_id"])
print(f"删除完全一致的副本：{removed} 行（第一批内 {b1_inner_extra} 行"
      f" + 第二批内 {b2_inner_extra} 行 + 跨批重叠 {cross_overlap} 行）")

# 去掉完整重复后检查两个业务键；若仍有同键多行则停止，绝不按键任取一行（04-3 场景 03）
rid_ok = check_key(financial_all, ["report_id"], "合并财报")
fy_ok = check_key(financial_all, ["firm_id", "report_year"], "合并财报")
if not (rid_ok and fy_ok):
    raise ValueError("去重后仍有同键多行：停止计算，回查清洗过程")

print(f"去重后报告数：{financial_all.height} | 各列空值数：")
display(financial_all.null_count())
display(financial_all.group_by("report_year").len().sort("report_year"))
