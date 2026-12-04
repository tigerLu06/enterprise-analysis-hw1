# ① 读入诊断：全部按文本读入
registry_raw = read_text_table(DATA / "enterprise_registry.csv")
diagnose(registry_raw, "enterprise_registry.csv")

# ② 整理文本：全角转半角、去首尾空白、缺失标记 → null
registry_text = tidy_text(registry_raw)
verify_text_tidy(registry_raw, registry_text, "企业登记表")
print("文本整理前后各列变化：")
display(text_change_report(registry_raw, registry_text))
display(show_text_changes(registry_raw, registry_text, ["firm_id"]))

# ③ 转换类型：先探测无法转换的非空原值（非空即停止），再严格转 Date 并核对缺失位置
DATE_COLUMNS = ["established_date", "exit_date", "published_date"]
registry_probe = registry_text.with_columns(
    col(c).str.to_date("%Y-%m-%d", strict=False) for c in DATE_COLUMNS)
verify_strict_cast(registry_text, registry_probe, DATE_COLUMNS,
                   ["firm_id"], "企业登记表日期")
registry_typed = registry_text.with_columns(
    col(c).str.to_date("%Y-%m-%d", strict=True) for c in DATE_COLUMNS)

# 公布日期早于成立日期（两者均可确认时）→ 公布日期记为缺失
published_too_early = col("published_date") < col("established_date")
registry_early = registry_typed.filter(published_too_early)
print(f"公布日期早于成立日期：{registry_early.height} 条")
display(registry_early)
registry_typed = registry_typed.with_columns(
    pl.when(published_too_early).then(None)
    .otherwise(col("published_date")).alias("published_date"))

# 核查日期范围、退出日期为空（暂未退出，不填补）、退出早于成立及 2026-01-01 截止时点
print("退出日期为空（暂未记录退出）：", registry_typed["exit_date"].null_count())
print("退出日期早于成立日期：",
      registry_typed.filter(col("exit_date") < col("established_date")).height)
print("公布日期晚于 2026-01-01 资料截止日：",
      registry_typed.filter(col("published_date") >= pl.date(2026, 1, 1)).height)
# 公布日期晚于退出日期：登记记录在退出后才公布，属合理情形，保留并标注
print("公布日期晚于退出日期（保留并标注）：",
      registry_typed.filter(col("published_date") > col("exit_date")).height)
print("转换后字段类型：", {k: str(v) for k, v in registry_typed.schema.items()})
display(registry_typed.select(DATE_COLUMNS).describe())

# ④ 检查重复、业务键、编码形式与企业名称非空（04-3 第 10—11 页）
registry_dups = registry_typed.filter(registry_typed.is_duplicated())
print(f"完整重复记录：{registry_dups.height} 行")
display(registry_dups)
registry_clean = registry_typed.unique(maintain_order=True)
if not check_key(registry_clean, ["firm_id"], "企业登记表"):
    raise ValueError("企业登记表 firm_id 为空或不唯一：停止关联并核查来源")
if not check_code_format(registry_clean, "firm_id", r"^E\d{6}$", "企业登记表"):
    raise ValueError("企业登记表 firm_id 编码形式异常：停止核查")
registry_empty_name = registry_clean.filter(
    col("firm_name").is_null() | col("established_date").is_null())
print(f"企业名称或成立日期为空：{registry_empty_name.height} 行")
if not registry_empty_name.is_empty():
    display(registry_empty_name)
    raise ValueError("企业登记表缺少名称或成立日期：停止核查")

print(f"清洗后记录数：{registry_clean.height}（原始 {registry_raw.height}）")
display(registry_clean.head(10))
registry_clean.write_csv(OUTPUT / "registry_clean.csv")
save_and_verify_parquet(registry_clean, OUTPUT / "registry_clean.parquet")
