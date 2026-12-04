UNITS = ["元", "万元", "百万元"]   # 文本整理后唯一可识别的三种金额单位
IDENTITY_TOL = 0.03                # 会计恒等式容差（万元）
NONNEGATIVE = ["revenue", "assets", "liabilities"]
BALANCE = ["assets", "liabilities", "equity"]
FIN_KEEP = ["firm_id", "report_id", "report_year", *AMOUNTS, "employees"]


def parse_number(name):
    """去掉 ¥/￥ 与千分位逗号，(123) 视为 -123，再转为浮点数。"""
    s = col(name).str.replace_all(r"[¥￥,]", "")
    s = s.str.replace(r"^\((.+)\)$", "-${1}")
    return s.cast(pl.Float64, strict=False).alias(name)


def to_wan(name):
    """按 amount_unit 统一为万元；单位缺失或无法确认 → 缺失。"""
    unit, x = col("amount_unit"), col(name)
    return (pl.when(unit == "元").then(x / 10_000)
            .when(unit == "万元").then(x)
            .when(unit == "百万元").then(x * 100)
            .otherwise(None)
            .round(6, mode="half_away_from_zero").alias(name))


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
    assert text.height == raw.height
    display(text_change_report(raw, text))
    display(show_text_changes(raw, text, ["report_id"]))

    print("=" * 30, "③ 转换类型与取值规则", "=" * 30)
    typed = text.with_columns(
        col("report_year").cast(pl.Int64, strict=False),
        *[parse_number(c) for c in [*AMOUNTS, "employees"]])
    bad = failed_casts(text, typed, ["report_year", *AMOUNTS, "employees"],
                       ["report_id"])
    print(f"非空原值无法转换：{bad.height} 个")
    display(bad)
    print("金额单位分布：")
    display(typed["amount_unit"].value_counts(sort=True))

    # 规则 1：统一为万元；单位缺失或无法确认时五项金额均记为缺失
    unit_unknown = col("amount_unit").is_null() | ~col("amount_unit").is_in(UNITS)
    print(f"金额单位缺失或无法确认：{typed.filter(unit_unknown).height} 条")
    display(text.filter(typed.select(unit_unknown).to_series()))
    wan = typed.with_columns(to_wan(c) for c in AMOUNTS)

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
    gap = (col("assets") - col("liabilities") - col("equity")).abs().round(6)
    broken = gap > IDENTITY_TOL
    identity_bad = valid.filter(broken).with_columns(gap.alias("gap_wan"))
    print(f"会计恒等式异常（差额 > {IDENTITY_TOL} 万元）：{identity_bad.height} 条")
    display(identity_bad)
    clean = valid.with_columns(
        pl.when(broken).then(None).otherwise(col(c)).alias(c)
        for c in BALANCE).select(FIN_KEEP)
    assert clean.height == raw.height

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

    print("=" * 30, "④ 检查重复与键（本步保留所有业务行）", "=" * 30)
    dups = clean.filter(clean.is_duplicated())
    print(f"完整重复记录：{dups.height} 行，涉及 "
          f"{dups['report_id'].n_unique()} 份报告")
    display(dups.sort("report_id"))
    distinct = clean.unique()
    check_key(distinct, ["report_id"], f"{source}（去完整重复后查看）")
    check_key(distinct, ["firm_id", "report_year"],
              f"{source}（去完整重复后查看）")
    parts = col("report_id").str.split("-")
    id_mismatch = clean.filter(
        (parts.list.get(1) != col("firm_id"))
        | (parts.list.get(2) != col("report_year").cast(pl.String)))
    print(f"report_id 与 firm_id/report_year 不一致：{id_mismatch.height} 条")
    return clean, issues


fin1_clean, fin1_issues = clean_financial(DATA / "financial_batch_1.csv")
print("第一批清洗后记录数：", fin1_clean.height)
display(fin1_clean.head(10))
print("第一批被记为缺失的单元格（按原因）：")
display(fin1_issues.group_by("reason", "field").len().sort("reason", "field"))
fin1_clean.write_csv(OUTPUT / "financial_batch_1_clean.csv")
