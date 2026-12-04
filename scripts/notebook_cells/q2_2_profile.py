# ① 读入诊断：Excel 的 data 工作表，全部按文本读入
profile_raw = read_text_table(DATA / "enterprise_profile.xlsx")
diagnose(profile_raw, "enterprise_profile.xlsx")

# ② 整理文本
profile_text = tidy_text(profile_raw)
assert profile_text.height == profile_raw.height
print("文本整理前后各列变化：")
display(text_change_report(profile_raw, profile_text))
show_text_changes(profile_raw, profile_text, ["firm_id", "report_year"])

# ③ 转换类型：report_year 转整数；行业、区县、企业类型缺失保持为空
profile_typed = profile_text.with_columns(
    col("report_year").cast(pl.Int64, strict=False))
profile_bad = failed_casts(profile_text, profile_typed, ["report_year"],
                           ["firm_id"])
print(f"年份非空但无法转换：{profile_bad.height} 个")
display(profile_bad)
print("转换后字段类型：", {k: str(v) for k, v in profile_typed.schema.items()})
for c in ["industry", "district", "enterprise_type"]:
    display(profile_typed[c].value_counts(sort=True))

# ④ 检查重复与键
profile_dups = profile_typed.filter(profile_typed.is_duplicated())
print(f"完整重复记录：{profile_dups.height} 行")
display(profile_dups)
profile_clean = profile_typed.unique(maintain_order=True)
if not check_key(profile_clean, ["firm_id", "report_year"], "企业年度属性表"):
    raise ValueError("属性表 firm_id + report_year 为空或不唯一：停止关联")

print(f"清洗后记录数：{profile_clean.height}（原始 {profile_raw.height}）")
print("各年度记录数：",
      dict(profile_clean.group_by("report_year").len().sort("report_year")
           .iter_rows()))
display(profile_clean.head(10))
profile_clean.write_csv(OUTPUT / "profile_clean.csv")
