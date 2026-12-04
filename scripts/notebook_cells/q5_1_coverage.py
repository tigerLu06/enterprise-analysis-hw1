MISSING_FIELDS = [*AMOUNTS, "employees", "industry"]


def coverage_stats(df):
    """记录数、企业数、各字段缺失数，并按 04-3 第 31 页区分未匹配（null）与已匹配但字段为空。"""
    return df.select(
        pl.len().alias("records"),
        col("firm_id").n_unique().alias("firms"),
        *[col(c).null_count().alias(f"{c}_missing") for c in MISSING_FIELDS],
        col("registry_matched").is_null().sum().alias("registry_unmatched"),
        col("profile_matched").is_null().sum().alias("profile_unmatched"),
        (col("profile_matched").fill_null(False) & col("industry").is_null()).sum()
        .alias("industry_null_matched"),
    )


coverage = pl.concat([
    *[coverage_stats(metrics.filter(col("report_year") == y))
      .with_columns(pl.lit(str(y)).alias("year"))
      for y in range(2019, 2025)],
    coverage_stats(metrics).with_columns(pl.lit("合计").alias("year")),
]).select("year", pl.exclude("year"))

# 行业缺失 = 未匹配到属性记录 + 已匹配但行业字段为空，两者必须相加一致
assert (coverage["industry_missing"]
        == coverage["profile_unmatched"]
        + coverage["industry_null_matched"]).all()
print("说明：industry_missing = profile_unmatched（没有匹配到属性记录）"
      " + industry_null_matched（已匹配但行业为空）")
with pl.Config(tbl_rows=-1, tbl_cols=-1):
    display(coverage)
coverage.write_csv(OUTPUT / "q5_coverage_missing.csv")
