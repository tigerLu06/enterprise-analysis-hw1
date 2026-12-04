# ① 读入诊断：Excel 的 data 工作表，全部按文本读入
profile_raw = read_text_table(DATA / "enterprise_profile.xlsx")
diagnose(profile_raw, "enterprise_profile.xlsx")

# ② 整理文本
profile_text = tidy_text(profile_raw)
verify_text_tidy(profile_raw, profile_text, "企业年度属性表")
print("文本整理前后各列变化：")
display(text_change_report(profile_raw, profile_text))
display(show_text_changes(profile_raw, profile_text, ["firm_id", "report_year"]))

# ③ 转换类型与类别核查（04-3 第 27 页及场景 08：先核查全表类别，缺失保持为空）
profile_probe = profile_text.with_columns(
    col("report_year").cast(pl.Int64, strict=False))
verify_strict_cast(profile_text, profile_probe, ["report_year"],
                   ["firm_id"], "企业年度属性表年份")
profile_typed = profile_text.with_columns(
    col("report_year").cast(pl.Int64, strict=True))
print("转换后字段类型：", {k: str(v) for k, v in profile_typed.schema.items()})
for c in ["industry", "district", "enterprise_type"]:
    display(profile_typed[c].value_counts(sort=True))

# 核查属性类别是否存在类似“待核实”的未定义标记，以及年度是否在 2019—2024 内
EXPECTED_CATS = {
    "industry": ["信息业", "制造业", "商贸业", "服务业"],
    "district": ["东区", "南区", "西区"],
    "enterprise_type": ["国有", "外资", "民营"],
}
for c, allowed in EXPECTED_CATS.items():
    unexpected = profile_typed.filter(
        col(c).is_not_null() & ~col(c).is_in(allowed))
    assert unexpected.is_empty(), f"{c} 出现未定义类别：{unexpected}"
out_of_years = profile_typed.filter(
    ~col("report_year").is_between(2019, 2024))
print(f"不在 2019—2024 范围内的属性记录：{out_of_years.height} 行")
assert out_of_years.is_empty()

# ④ 检查重复、业务键与编码形式
profile_dups = profile_typed.filter(profile_typed.is_duplicated())
print(f"完整重复记录：{profile_dups.height} 行")
display(profile_dups)
profile_clean = profile_typed.unique(maintain_order=True)
if not check_key(profile_clean, ["firm_id", "report_year"], "企业年度属性表"):
    raise ValueError("属性表 firm_id + report_year 为空或不唯一：停止关联")
if not check_code_format(profile_clean, "firm_id", r"^E\d{6}$", "企业年度属性表"):
    raise ValueError("属性表 firm_id 编码形式异常：停止核查")

print(f"清洗后记录数：{profile_clean.height}（原始 {profile_raw.height}）")
print("各年度记录数：",
      dict(profile_clean.group_by("report_year").len().sort("report_year")
           .iter_rows()))
display(profile_clean.head(10))
profile_clean.write_csv(OUTPUT / "profile_clean.csv")
save_and_verify_parquet(profile_clean, OUTPUT / "profile_clean.parquet")
