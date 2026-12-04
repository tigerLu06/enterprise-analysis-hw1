def read_text_table(path):
    """按文本读入：CSV 为 UTF-8 逗号分隔，Excel 读 data 工作表首行列名。"""
    if path.suffix == ".csv":
        return pl.read_csv(path, encoding="utf8", separator=",",
                           infer_schema_length=0)
    return pl.read_excel(path, sheet_name="data", engine="openpyxl",
                         infer_schema_length=0)


def diagnose(df, name):
    """读入诊断（04-3）：列名检查、行列数、类型、头尾预览、空值与原始占位符预检。"""
    bad_cols = [c for c in df.columns if c == "" or c != c.strip()]
    print(f"【{name}】{df.height} 行 × {df.width} 列 | 无名或带空白列名：{bad_cols}")
    assert not bad_cols, f"{name} 存在无名列或首尾空白列名：{bad_cols}"
    print("字段类型：", {k: str(v) for k, v in df.schema.items()})
    display(df.head(10))
    display(df.tail(5))
    print("原始空值数（null_count）：")
    display(df.null_count())
    # 整理前预检：首尾空白、全角字符、文本缺失占位符分布
    precheck = pl.DataFrame([
        {"column": c,
         "edge_spaces": int((col_s != col_s.str.strip_chars()).sum()),
         "fullwidth_chars": int((col_s != col_s.str.normalize("NFKC")).sum()),
         "placeholder_tokens": int(
             col_s.str.strip_chars().str.to_lowercase().is_in(BLANK_TEXT).sum()
         )}
        for c in df.columns for col_s in [df[c]]
    ])
    print("原始文本预检（首尾空白 / 全角字符 / 缺失占位符）：")
    display(precheck.filter(
        (col("edge_spaces") > 0)
        | (col("fullwidth_chars") > 0)
        | (col("placeholder_tokens") > 0)
    ))


def tidy_text(df):
    """整理文本：NFKC 全角转半角、去首尾空白，缺失标记统一为 null。"""
    text_cols = [c for c, t in df.schema.items() if t == pl.String]
    out = df.with_columns(
        col(c).str.normalize("NFKC").str.strip_chars() for c in text_cols)
    return out.with_columns(
        pl.when(col(c).str.to_lowercase().is_in(BLANK_TEXT))
        .then(None).otherwise(col(c)).alias(c)
        for c in text_cols)


def verify_text_tidy(before, after, label):
    """04-3 第 8、16 页教师备注：原占位符/空白数量与新增 null 逐条对应；
    其余非空单元格只允许发生“全角转半角 + 去首尾空白”的变化，不损失信息。"""
    assert after.height == before.height, f"{label}文本整理改变了行数"
    assert after.columns == before.columns
    for c in before.columns:
        norm = before[c].str.normalize("NFKC").str.strip_chars()
        is_token = norm.str.to_lowercase().is_in(BLANK_TEXT).fill_null(False)
        expected_null = before[c].is_null() | is_token
        assert after[c].is_null().equals(expected_null), \
            f"{label}.{c}：占位符与新 null 未逐条对应"
        kept = ~expected_null
        assert after[c].filter(kept).equals(norm.filter(kept)), \
            f"{label}.{c}：非空值发生了规范化以外的改变"
    print(f"{label}：占位符→null 逐条对应、其余单元格仅做全角/空白规范化 ✓")


def text_change_report(before, after):
    """逐列统计文本整理改变的单元格数和空值数变化。"""
    return pl.DataFrame([
        {"column": c,
         "changed_cells": int(before[c].ne_missing(after[c]).sum()),
         "null_before": before[c].null_count(),
         "null_after": after[c].null_count()}
        for c in before.columns])


def show_text_changes(before, after, keys):
    """列出整理前后发生变化的单元格：原值 → 新值。"""
    frames = []
    for c in before.columns:
        mask = before[c].ne_missing(after[c])
        if mask.any():
            frames.append(before.filter(mask).select(
                *keys, pl.lit(c).alias("column"),
                col(c).alias("before"))
                .with_columns(after.filter(mask)[c].alias("after")))
    if not frames:
        print("没有单元格发生变化")
        return None
    return pl.concat(frames)


def verify_strict_cast(text_df, probe_df, columns, keys, label):
    """按 04-3 第 16 页核验类型转换：先列出无法转换的非空原值，非空即停止，
    并逐格核对转换后缺失位置与整理后文本完全一致（不静默吞错）。"""
    bad = pl.concat([
        text_df.filter(text_df[c].is_not_null() & probe_df[c].is_null())
        .select(*keys, pl.lit(c).alias("column"), col(c).alias("raw_value"))
        for c in columns])
    print(f"{label}——非空原值无法转换：{bad.height} 个")
    display(bad)
    if not bad.is_empty():
        raise ValueError(f"{label}存在无法解析的非空原值：停止计算并核查来源")
    expected_null = text_df.select(pl.col(columns).is_null())
    actual_null = probe_df.select(pl.col(columns).is_null())
    assert actual_null.equals(expected_null), f"{label}转换前后缺失位置不一致"
    assert probe_df.height == text_df.height
    return bad


def check_code_format(df, column, pattern, name):
    """检查编号格式（04-3 第 11、18、28 页编码形式核查）。"""
    bad = df.filter(col(column).is_null() | ~col(column).str.contains(pattern))
    print(f"{name}：{column} 格式不符（期望 {pattern}）{bad.height} 行")
    if bad.height:
        display(bad)
    return bad.is_empty()


def check_key(df, keys, name):
    """检查业务键非空且唯一，展示问题记录；返回是否通过。"""
    empty = df.filter(pl.any_horizontal(col(k).is_null() for k in keys))
    dup = df.filter(df.select(keys).is_duplicated())
    print(f"{name}：键 {keys}，空键 {empty.height} 行，"
          f"同键多行 {dup.height} 行")
    if empty.height:
        display(empty)
    if dup.height:
        display(dup.sort(keys))
    return empty.is_empty() and dup.is_empty()


def save_and_verify_parquet(df, path):
    """按 04-2 P12 与 04-3 第 35 页：保存 Parquet 后立即读回核对 schema 与全部值。"""
    df.write_parquet(path)
    reloaded = pl.read_parquet(path)
    assert reloaded.schema == df.schema, f"{path} 读回 schema 不一致"
    assert reloaded.equals(df), f"{path} 读回内容不一致"
