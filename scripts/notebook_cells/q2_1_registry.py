# ① 读入诊断：全部按文本读入
registry_raw = read_text_table(DATA / "enterprise_registry.csv")
diagnose(registry_raw, "enterprise_registry.csv")

# ② 整理文本：全角转半角、去首尾空白、缺失标记 → null
registry_text = tidy_text(registry_raw)
assert registry_text.height == registry_raw.height
print("文本整理前后各列变化：")
display(text_change_report(registry_raw, registry_text))
show_text_changes(registry_raw, registry_text, ["firm_id"])

# ③ 转换类型：firm_id 保持文本，三列日期转为日期
DATE_COLUMNS = ["established_date", "exit_date", "published_date"]
registry_typed = registry_text.with_columns(
    col(c).str.to_date("%Y-%m-%d", strict=False) for c in DATE_COLUMNS)
registry_bad = failed_casts(registry_text, registry_typed, DATE_COLUMNS,
                            ["firm_id"])
print(f"日期非空但无法转换：{registry_bad.height} 个")
display(registry_bad)

# 公布日期早于成立日期（两者均可确认时）→ 公布日期记为缺失
published_too_early = col("published_date") < col("established_date")
registry_early = registry_typed.filter(published_too_early)
print(f"公布日期早于成立日期：{registry_early.height} 条")
display(registry_early)
registry_typed = registry_typed.with_columns(
    pl.when(published_too_early).then(None)
    .otherwise(col("published_date")).alias("published_date"))
# 退出日期为空 = 暂未记录退出，不填补；另查退出早于成立的逻辑矛盾
print("退出日期为空（暂未记录退出）：", registry_typed["exit_date"].null_count())
print("退出日期早于成立日期：",
      registry_typed.filter(col("exit_date") < col("established_date")).height)
print("转换后字段类型：", {k: str(v) for k, v in registry_typed.schema.items()})

# ④ 检查重复与键：先展示完整重复，再去重，再检查 firm_id
registry_dups = registry_typed.filter(registry_typed.is_duplicated())
print(f"完整重复记录：{registry_dups.height} 行")
display(registry_dups)
registry_clean = registry_typed.unique(maintain_order=True)
if not check_key(registry_clean, ["firm_id"], "企业登记表"):
    raise ValueError("企业登记表 firm_id 为空或不唯一：停止关联并核查来源")

print(f"清洗后记录数：{registry_clean.height}（原始 {registry_raw.height}）")
display(registry_clean.head(10))
registry_clean.write_csv(OUTPUT / "registry_clean.csv")
