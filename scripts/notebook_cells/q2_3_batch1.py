UNITS = ["元", "万元", "百万元"]   # 文本整理后唯一可识别的三种金额单位
IDENTITY_TOL = 0.03                # 会计恒等式容差（万元）
NONNEGATIVE = ["revenue", "assets", "liabilities"]
BALANCE = ["assets", "liabilities", "equity"]
FIN_KEEP = ["firm_id", "report_id", "report_year", *AMOUNTS, "employees"]


def normalize_number_str(name):
    """按题目规则去除已知货币符号 ¥/￥ 与千分位逗号，括号负数 (123) 转为 -123。"""
    s = col(name).str.replace_all(r"[¥￥,]", "")
    return s.str.replace(r"^\((.+)\)$", "-${1}").alias(name)


def to_wan(name):
    """按 amount_unit 精确换算为万元（不人为四舍五入）；单位缺失或无法确认 → 缺失。"""
    unit, x = col("amount_unit"), col(name)
    return (pl.when(unit == "元").then(x / 10_000)
            .when(unit == "万元").then(x)
            .when(unit == "百万元").then(x * 100)
            .otherwise(None).alias(name))


def verify_unit_roundtrip(typed_df, wan_df, unit_unknown_expr):
    """按 04-3 场景 02：对单位可确认记录做往返换算核对（相对误差 < 1e-12）与缺失位置核对。"""
    known = ~unit_unknown_expr
    typed_sub = typed_df.filter(known)
    wan_sub = wan_df.filter(known)
    for c in AMOUNTS:
        assert wan_sub[c].is_null().equals(typed_sub[c].is_null()), c
        back = wan_sub.select(
            pl.when(col("amount_unit") == "元").then(col(c) * 10_000)
            .when(col("amount_unit") == "万元").then(col(c))
            .otherwise(col(c) / 100)
        ).to_series()
        rel_diff = ((back - typed_sub[c]).abs()
                    / typed_sub[c].abs().clip(lower_bound=1.0)).max() or 0.0
        assert rel_diff < 1e-12, f"{c} 单位往返最大相对偏差过大：{rel_diff}"
    assert wan_df.filter(unit_unknown_expr).select(AMOUNTS).null_count().row(0) == (
        wan_df.filter(unit_unknown_expr).height,) * len(AMOUNTS)


def issue_rows(text_df, mask, fields, reason, source):
    """把被记为缺失的单元格整理成问题日志（保留原始文本值）。"""
    hit = text_df.filter(mask)
    return pl.concat([
        hit.select(pl.lit(source).alias("source_file"), "report_id",
                   pl.lit(f).alias("field"), col(f).alias("raw_value"),
                   pl.lit(reason).alias("reason"))
        for f in fields])


def clean_financial(path):
    """按“读入诊断 → 整理文本 → 转换类型 → 检查重复与键”清洗一批财报。"""
    source = path.name
    print("=" * 30, "① 读入诊断", "=" * 30)
    raw = read_text_table(path)
    diagnose(raw, source)

    print("=" * 30, "② 整理文本", "=" * 30)
    text = tidy_text(raw)
    verify_text_tidy(raw, text, source)
    display(text_change_report(raw, text))
    display(show_text_changes(raw, text, ["report_id"]))

    print("=" * 30, "③ 转换类型与取值规则", "=" * 30)
    num_cols = [*AMOUNTS, "employees"]
    cast_cols = ["report_year", *num_cols]
    norm_text = text.with_columns(normalize_number_str(c) for c in num_cols)
    probe = norm_text.with_columns(
        col("report_year").cast(pl.Int64, strict=False),
        *[col(c).cast(pl.Float64, strict=False) for c in num_cols])
    bad = verify_strict_cast(text, probe, cast_cols, ["report_id"], source)
    typed = norm_text.with_columns(
        col("report_year").cast(pl.Int64, strict=True),
        *[col(c).cast(pl.Float64, strict=True) for c in num_cols])
    print("金额单位分布：")
    display(typed["amount_unit"].value_counts(sort=True))

    # 规则 1：统一为万元；单位缺失或无法确认时五项金额均记为缺失，并做往返换算核验
    unit_unknown = col("amount_unit").is_null() | ~col("amount_unit").is_in(UNITS)
    print(f"金额单位缺失或无法确认：{typed.filter(unit_unknown).height} 条")
    display(text.filter(typed.select(unit_unknown).to_series()))
    wan = typed.with_columns(to_wan(c) for c in AMOUNTS)
    verify_unit_roundtrip(typed, wan, unit_unknown)
    print("全表单位往返换算核对通过（已知单位最大相对浮点误差 < 1e-12，未知单位五项全空）✓")

    # 规则 2：营业收入、资产、负债不得为负；员工数须为非负整数
    negative = {c: col(c) < 0 for c in NONNEGATIVE}
    bad_staff = (col("employees") < 0) | (col("employees") % 1 != 0)
    invalid = wan.filter(pl.any_horizontal(*negative.values(), bad_staff))
    print(f"不符合取值要求：{invalid.height} 条（下表为换算后数值）")
    display(invalid)
    valid = wan.with_columns(
        *[pl.when(cond).then(None).otherwise(col(c)).alias(c)
          for c, cond in negative.items()],
        pl.when(bad_staff).then(None).otherwise(col("employees"))
        .cast(pl.Int64).alias("employees"))

    # 规则 3：资产 = 负债 + 权益，三项均有值且差额 > 0.03 万元 → 三项缺失
    gap = (col("assets") - col("liabilities") - col("equity")).abs()
    broken = gap > IDENTITY_TOL
    identity_bad = valid.filter(broken).with_columns(gap.alias("gap_wan"))
    print(f"会计恒等式异常（三项均有值且差额 > {IDENTITY_TOL} 万元）："
          f"{identity_bad.height} 条")
    display(identity_bad)
    clean = valid.with_columns(
        pl.when(broken).then(None).otherwise(col(c)).alias(c)
        for c in BALANCE).select(FIN_KEEP)
    assert clean.height == raw.height
    print("清洗后数值概览（万元 / 人）：")
    display(clean.select([*AMOUNTS, "employees"]).describe())

    # 问题日志：每个被记为缺失的单元格一行，便于回查
    m = lambda expr: wan.select(expr.fill_null(False)).to_series()
    issues = pl.concat([
        bad.select(pl.lit(source).alias("source_file"), "report_id",
                   col("column").alias("field"), "raw_value",
                   pl.lit("非空原值无法转换").alias("reason")),
        issue_rows(text, m(unit_unknown), AMOUNTS, "金额单位缺失或无法确认",
                   source),
        *[issue_rows(text, m(cond), [c], "取值为负", source)
          for c, cond in negative.items()],
        issue_rows(text, m(bad_staff), ["employees"], "员工数为负或非整数",
                   source),
        issue_rows(text, valid.select(broken.fill_null(False)).to_series(),
                   BALANCE, "会计恒等式差额超过 0.03 万元", source),
    ], how="diagonal")

    print("=" * 30, "④ 检查重复、编码形式与键（本步保留所有业务行）", "=" * 30)
    dups = clean.filter(clean.is_duplicated())
    print(f"完整重复记录：{dups.height} 行，涉及 "
          f"{dups['report_id'].n_unique()} 份报告")
    display(dups.sort("report_id"))
    distinct = clean.unique(maintain_order=True)
    if not check_key(distinct, ["report_id"], f"{source}（去完整重复后查看）"):
        raise ValueError(f"{source} 存在 report_id 空键或同号异值冲突：停止核查")
    if not check_key(distinct, ["firm_id", "report_year"],
                     f"{source}（去完整重复后查看）"):
        raise ValueError(f"{source} 存在企业年度键冲突：停止核查")
    if not check_code_format(clean, "firm_id", r"^E\d{6}$", source):
        raise ValueError(f"{source} firm_id 编码形式异常")
    if not check_code_format(clean, "report_id", r"^REP-E\d{6}-\d{4}-\d+$", source):
        raise ValueError(f"{source} report_id 编码形式异常")
    parts = col("report_id").str.split("-")
    id_mismatch = clean.filter(
        (parts.list.get(1) != col("firm_id"))
        | (parts.list.get(2) != col("report_year").cast(pl.String)))
    print(f"report_id 与 firm_id/report_year 不一致：{id_mismatch.height} 条")
    assert id_mismatch.is_empty()
    return clean, issues


fin1_clean, fin1_issues = clean_financial(DATA / "financial_batch_1.csv")
print("第一批清洗后记录数：", fin1_clean.height)
display(fin1_clean.head(10))
print("第一批被记为缺失的单元格（按原因）：")
display(fin1_issues.group_by("reason", "field").len().sort("reason", "field"))
fin1_clean.write_csv(OUTPUT / "financial_batch_1_clean.csv")
save_and_verify_parquet(fin1_clean, OUTPUT / "financial_batch_1_clean.parquet")
