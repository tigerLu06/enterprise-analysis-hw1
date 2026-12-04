def read_text_table(path):
    """按文本读入：CSV 为 UTF-8 逗号分隔，Excel 读 data 工作表首行列名。"""
    if path.suffix == ".csv":
        return pl.read_csv(path, encoding="utf8", separator=",",
                           infer_schema_length=0)
    return pl.read_excel(path, sheet_name="data", engine="openpyxl",
                         infer_schema_length=0)


def diagnose(df, name):
    """读入诊断：行列数、字段类型、前 10 行和空值情况。"""
    print(f"【{name}】{df.height} 行 × {df.width} 列")
    print("字段类型：", {k: str(v) for k, v in df.schema.items()})
    display(df.head(10))
    print("各列空值数：")
    display(df.null_count())


def tidy_text(df):
    """整理文本：NFKC 全角转半角、去首尾空白，缺失标记统一为 null。"""
    text_cols = [c for c, t in df.schema.items() if t == pl.String]
    out = df.with_columns(
        col(c).str.normalize("NFKC").str.strip_chars() for c in text_cols)
    return out.with_columns(
        pl.when(col(c).str.to_lowercase().is_in(BLANK_TEXT))
        .then(None).otherwise(col(c)).alias(c)
        for c in text_cols)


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


def failed_casts(text_df, typed_df, columns, keys):
    """列出非空原值在类型转换后变为空值的记录。"""
    frames = [
        text_df.filter(text_df[c].is_not_null() & typed_df[c].is_null())
        .select(*keys, pl.lit(c).alias("column"), col(c).alias("raw_value"))
        for c in columns]
    return pl.concat(frames)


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
