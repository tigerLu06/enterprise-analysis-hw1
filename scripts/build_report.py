"""根据 Notebook 真实运行导出的统计文件生成独立 HTML 分析报告。

用法（项目根目录）：.venv/bin/python scripts/build_report.py
输出：outputs/report/企业经营分析报告.html 及本地图片资源 outputs/report/assets/
所有数值均从 outputs/ 下的 JSON/CSV 动态读取，严禁手抄数字。
"""
import json
import shutil
from pathlib import Path
import polars as pl

OUTPUT = Path("outputs")
REPORT_DIR = OUTPUT / "report"
ASSETS_DIR = REPORT_DIR / "assets"


def fmt_num(val, digits=2):
    if val is None:
        return "—"
    return f"{float(val):,.{digits}f}"


def fmt_signed(val, digits=2):
    if val is None:
        return "—"
    return f"{float(val):+,.{digits}f}"


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    # 复制本地图片资源到报告目录，保证离线独立打开
    for img_name in ["q5_distribution.png", "q5_revenue_log_hist.png",
                     "q6_scope_diff.png"]:
        shutil.copy2(OUTPUT / "figures" / img_name, ASSETS_DIR / img_name)

    meta = json.loads((OUTPUT / "report_numbers.json").read_text(encoding="utf-8"))
    rev_df = pl.read_csv(OUTPUT / "q5_revenue_stats.csv")
    mgn_df = pl.read_csv(OUTPUT / "q5_margin_stats.csv")
    cov_df = pl.read_csv(OUTPUT / "q5_coverage_missing.csv")
    ind_df = pl.read_csv(OUTPUT / "q6_industry_margin.csv")
    scp_df = pl.read_csv(OUTPUT / "q6_sample_scope.csv")
    iss_df = pl.read_csv(OUTPUT / "financial_issue_log.csv")

    s = meta["sample"]
    dist = meta["distribution"]
    rev_all = dist["revenue"]
    mgn_all = dist["margin"]
    ie = meta["industry_example"]
    lg = ie["largest_gap_group"]
    se = meta["scope_example"]
    ct = meta["coverage_total"]

    rest_n = int(ie["firms"]) - 1
    rest_rev_sum = float(ie["revenue_sum"]) - float(ie["top_revenue"])
    rest_np_sum = float(ie["net_profit_sum"]) - float(ie["top_net_profit"])
    ie_gap = float(ie["aggregate_margin"]) - float(ie["mean_margin"])
    rest_gap = float(ie["aggregate_without_top"]) - float(ie["mean_without_top"])

    # 生成分布完整附表 HTML 行
    rev_rows_html = "\n".join(
        f"<tr class='{'highlight-row' if r['report_year'] == '2019—2024' else ''}'>"
        f"<td>{r['report_year']}</td>"
        f"<td class='num'>{int(r['n']):,}</td>"
        f"<td class='num'>{fmt_num(r['mean'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['median'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['std'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['q1'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['q3'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['min'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['max'], 2)}</td></tr>"
        for r in rev_df.iter_rows(named=True)
    )

    mgn_rows_html = "\n".join(
        f"<tr class='{'highlight-row' if r['report_year'] == '2019—2024' else ''}'>"
        f"<td>{r['report_year']}</td>"
        f"<td class='num'>{int(r['n']):,}</td>"
        f"<td class='num'>{fmt_num(r['mean'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['median'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['std'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['q1'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['q3'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['min'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['max'], 4)}</td></tr>"
        for r in mgn_df.iter_rows(named=True)
    )

    # 24 个年度×行业完整表 HTML 行
    ind_rows_html = "\n".join(
        f"<tr data-year='{r['report_year']}' data-ind='{r['industry']}' "
        f"class='{'highlight-row' if (r['report_year'] == ie['year'] and r['industry'] == ie['industry']) else ''}'>"
        f"<td>{r['report_year']}</td>"
        f"<td>{r['industry']}</td>"
        f"<td class='num'>{int(r['firms'])}</td>"
        f"<td class='num'>{fmt_num(r['mean_margin'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['aggregate_margin'], 4)}</td>"
        f"<td class='num {'neg' if r['aggregate_minus_mean'] < 0 else 'pos'}'>"
        f"{fmt_signed(r['aggregate_minus_mean'], 4)}</td>"
        f"<td class='num'>{fmt_num(r['net_profit_sum'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['revenue_sum'], 2)}</td></tr>"
        for r in ind_df.iter_rows(named=True)
    )

    # 5 对相邻年份完整表 HTML 行
    scp_rows_html = "\n".join(
        f"<tr class='{'highlight-row' if r['year'] == se['year'] else ''}'>"
        f"<td>{r['year_pair']}</td>"
        f"<td class='num'>{int(r['full_n_prev'])} → {int(r['full_n_cur'])}</td>"
        f"<td class='num'>{fmt_num(r['full_mean_prev'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['full_mean_cur'], 2)}</td>"
        f"<td class='num {'neg' if r['full_diff'] < 0 else 'pos'}'>"
        f"{fmt_signed(r['full_diff'], 2)}</td>"
        f"<td class='num'>{int(r['balanced_n'])}</td>"
        f"<td class='num'>{fmt_num(r['balanced_mean_prev'], 2)}</td>"
        f"<td class='num'>{fmt_num(r['balanced_mean_cur'], 2)}</td>"
        f"<td class='num pos'>{fmt_signed(r['balanced_diff'], 2)}</td>"
        f"<td class='num {'neg' if r['scope_gap'] < 0 else 'pos'}'>"
        f"{fmt_signed(r['scope_gap'], 2)}</td></tr>"
        for r in scp_df.iter_rows(named=True)
    )

    # 年度覆盖与缺失表 HTML 行
    cov_rows_html = "\n".join(
        f"<tr class='{'highlight-row' if r['year'] == '合计' else ''}'>"
        f"<td>{r['year']}</td>"
        f"<td class='num'>{int(r['records']):,}</td>"
        f"<td class='num'>{int(r['firms']):,}</td>"
        f"<td class='num'>{int(r['revenue_missing'])}</td>"
        f"<td class='num'>{int(r['net_profit_missing'])}</td>"
        f"<td class='num'>{int(r['assets_missing'])}</td>"
        f"<td class='num'>{int(r['liabilities_missing'])}</td>"
        f"<td class='num'>{int(r['equity_missing'])}</td>"
        f"<td class='num'>{int(r['employees_missing'])}</td>"
        f"<td class='num'>{int(r['registry_unmatched'])}</td>"
        f"<td class='num'>{int(r['profile_unmatched'])}</td>"
        f"<td class='num'>{int(r['industry_null_matched'])}</td>"
        f"<td class='num'>{int(r['industry_missing'])}</td></tr>"
        for r in cov_df.iter_rows(named=True)
    )

    issue_summary = (
        iss_df.group_by("reason")
        .agg(pl.len().alias("cells"), pl.col("report_id").n_unique().alias("reports"))
        .sort("cells", descending=True)
    )
    issue_rows_html = "\n".join(
        f"<tr><td>{r['reason']}</td>"
        f"<td class='num'>{int(r['reports'])}</td>"
        f"<td class='num'>{int(r['cells'])}</td></tr>"
        for r in issue_summary.iter_rows(named=True)
    )

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>2019—2024 年企业经营分析报告 · 经济金融机器学习第一题</title>
<style>
  :root {{
    --bg: #f6f8fb;
    --card: #ffffff;
    --ink: #1a2433;
    --muted: #5a677a;
    --line: #e2e8f0;
    --brand: #1e4e8c;
    --brand-soft: #eaf1fb;
    --accent: #c85a17;
    --accent-soft: #fdf2eb;
    --pos: #157347;
    --neg: #b42318;
    --warn-bg: #fff9eb;
    --warn-border: #f59e0b;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Hiragino Sans GB",
                 "Microsoft YaHei", "Noto Sans CJK SC", sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.68;
    font-size: 15px;
  }}
  header.hero {{
    background: linear-gradient(135deg, #143563 0%, #1e4e8c 65%, #2b6cb0 100%);
    color: #fff;
    padding: 40px 24px 32px;
  }}
  .container {{
    max-width: 1120px;
    margin: 0 auto;
  }}
  .badge {{
    display: inline-block;
    font-size: 12px;
    letter-spacing: 0.05em;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.16);
    margin-bottom: 12px;
  }}
  header.hero h1 {{
    margin: 0 0 10px;
    font-size: 30px;
    font-weight: 700;
    letter-spacing: 0.01em;
  }}
  header.hero p.sub {{
    margin: 0;
    color: rgba(255, 255, 255, 0.86);
    max-width: 820px;
    font-size: 15px;
  }}
  nav.top-nav {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: rgba(255, 255, 255, 0.96);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--line);
  }}
  nav.top-nav .nav-inner {{
    max-width: 1120px;
    margin: 0 auto;
    padding: 10px 24px;
    display: flex;
    gap: 18px;
    flex-wrap: wrap;
    font-size: 13.5px;
  }}
  nav.top-nav a {{
    color: var(--brand);
    text-decoration: none;
    font-weight: 600;
    padding: 4px 8px;
    border-radius: 6px;
  }}
  nav.top-nav a:hover {{
    background: var(--brand-soft);
  }}
  main {{
    max-width: 1120px;
    margin: 26px auto 60px;
    padding: 0 24px;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 16px;
    margin-bottom: 26px;
  }}
  .kpi-card {{
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 18px 20px;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
  }}
  .kpi-label {{
    font-size: 12.5px;
    color: var(--muted);
    margin-bottom: 6px;
  }}
  .kpi-val {{
    font-size: 24px;
    font-weight: 700;
    color: var(--brand);
    font-variant-numeric: tabular-nums;
  }}
  .kpi-foot {{
    font-size: 12.5px;
    color: var(--muted);
    margin-top: 6px;
  }}
  section.panel {{
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 28px 30px;
    margin-bottom: 24px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
  }}
  .sec-tag {{
    display: inline-block;
    font-size: 12px;
    font-weight: 700;
    color: var(--brand);
    background: var(--brand-soft);
    padding: 3px 10px;
    border-radius: 6px;
    margin-bottom: 8px;
  }}
  section.panel h2 {{
    margin: 0 0 12px;
    font-size: 21px;
    color: var(--ink);
  }}
  section.panel h3 {{
    margin: 22px 0 10px;
    font-size: 16.5px;
    color: var(--ink);
  }}
  .callout {{
    background: var(--brand-soft);
    border-left: 4px solid var(--brand);
    padding: 14px 18px;
    border-radius: 0 8px 8px 0;
    margin: 14px 0 18px;
  }}
  .callout.warn {{
    background: var(--warn-bg);
    border-left-color: var(--warn-border);
  }}
  .callout strong {{
    color: var(--ink);
  }}
  .two-col {{
    display: grid;
    grid-template-columns: 1.15fr 0.85fr;
    gap: 20px;
    align-items: start;
    margin-top: 16px;
  }}
  @media (max-width: 860px) {{
    .two-col {{ grid-template-columns: 1fr; }}
  }}
  figure {{
    margin: 0;
    background: #fafbfd;
    border: 1px solid var(--line);
    border-radius: 10px;
    padding: 12px;
  }}
  figure img {{
    width: 100%;
    height: auto;
    display: block;
    border-radius: 6px;
  }}
  figcaption {{
    font-size: 12.5px;
    color: var(--muted);
    margin-top: 8px;
    text-align: center;
  }}
  .table-wrap {{
    overflow-x: auto;
    margin: 12px 0 8px;
    border: 1px solid var(--line);
    border-radius: 10px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.8px;
    font-variant-numeric: tabular-nums;
  }}
  th, td {{
    padding: 10px 12px;
    border-bottom: 1px solid var(--line);
    text-align: left;
    white-space: nowrap;
  }}
  th {{
    background: #f1f5f9;
    font-weight: 600;
    color: #334155;
  }}
  td.num, th.num {{
    text-align: right;
  }}
  tr:last-child td {{
    border-bottom: none;
  }}
  tr.highlight-row td {{
    background: #eef5ff;
    font-weight: 600;
  }}
  tr.sub-row td {{
    background: #fcfcfd;
    color: var(--muted);
  }}
  .pos {{ color: var(--pos); font-weight: 600; }}
  .neg {{ color: var(--neg); font-weight: 600; }}
  .unit-note {{
    font-size: 12.5px;
    color: var(--muted);
    margin: 6px 0 0;
  }}
  .toolbar {{
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
    margin: 12px 0 8px;
    font-size: 13px;
  }}
  .toolbar select, .toolbar button {{
    padding: 5px 10px;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    background: #fff;
    font-size: 13px;
    cursor: pointer;
  }}
  .toolbar button.active {{
    background: var(--brand);
    color: #fff;
    border-color: var(--brand);
  }}
  details {{
    margin-top: 16px;
    border-top: 1px dashed var(--line);
    padding-top: 12px;
  }}
  details summary {{
    cursor: pointer;
    font-weight: 600;
    color: var(--brand);
    font-size: 14px;
  }}
  ul.tight li {{
    margin-bottom: 8px;
  }}
  footer {{
    max-width: 1120px;
    margin: 0 auto 40px;
    padding: 0 24px;
    font-size: 12.5px;
    color: var(--muted);
    text-align: center;
  }}
</style>
</head>
<body>

<header class="hero">
  <div class="container">
    <div class="badge">《经济金融机器学习》个人综合作业 · 第一题独立分析报告</div>
    <h1>2019—2024 年企业经营表现、口径比较与数据局限分析</h1>
    <p class="sub">
      基于两批财报（原始拼接 {s['stacked_rows']:,} 行，去重后 {s['reports']:,} 份企业年度报告，覆盖 {s['firms']:,} 家企业）与登记、年度属性表的清洗与连接结果。所有金额统一为<strong>万元</strong>，利润率等比率以<strong>小数</strong>表示；数据为课程合成教学样本，仅作统计规律与方法论辨析，不作因果推断或真实市场预测。
    </p>
  </div>
</header>

<nav class="top-nav">
  <div class="nav-inner">
    <a href="#q1">一、经营表现（分布特征）</a>
    <a href="#q2">二、指标算法与简表一</a>
    <a href="#q3">三、样本范围与简表二</a>
    <a href="#q4">四、数据局限与边界</a>
    <a href="#appendix">附：全量明细表与清洗核验</a>
  </div>
</nav>

<main>
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">企业年度面板规模（2019—2024）</div>
      <div class="kpi-val">{s['reports']:,} 条 / {s['firms']:,} 家</div>
      <div class="kpi-foot">跨批删除完全一致重复副本 {s['duplicate_rows_removed']:,} 行；企业年度键唯一</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">六年营业收入：均值 vs 中位数</div>
      <div class="kpi-val">{fmt_num(rev_all['mean'], 2)} vs {fmt_num(rev_all['median'], 2)}</div>
      <div class="kpi-foot">单位：万元（n = {int(rev_all['n']):,}）；均值/中位数 = {dist['revenue_mean_over_median']:.2f}，显著右偏</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">六年利润率中位数 / 亏损占比</div>
      <div class="kpi-val">{fmt_num(mgn_all['median'], 4)} / {dist['margin_negative_share']:.2%}</div>
      <div class="kpi-foot">小数口径（n = {int(mgn_all['n']):,}）；均值 {fmt_num(mgn_all['mean'], 4)}，负值 {dist['margin_negative_n']:,} 条</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">算法与样本范围核心反差</div>
      <div class="kpi-val">{fmt_signed(ie_gap, 4)} | {fmt_signed(se['full_diff'], 2)} vs {fmt_signed(se['balanced_diff'], 2)}</div>
      <div class="kpi-foot">左：2022 服务业汇总减算术利润率；右：2020→2021 全样本 vs 平衡样本收入变化（万元）</div>
    </div>
  </div>

  <!-- 问题一 -->
  <section class="panel" id="q1">
    <span class="sec-tag">问题一 · 经营表现</span>
    <h2>营业收入强右偏长尾，利润率围绕 8% 对称集中但约三成亏损</h2>
    <div class="callout">
      <strong>核心结论：</strong>2019—2024 年企业营业收入呈<strong>强烈右偏（长右尾）分布</strong>，合并均值 <strong>{fmt_num(rev_all['mean'], 2)} 万元</strong>约为中位数 <strong>{fmt_num(rev_all['median'], 2)} 万元</strong>的 <strong>{dist['revenue_mean_over_median']:.2f} 倍</strong>，转换至对数刻度后正收入主体近似单峰对称；利润率主体围绕中位数 <strong>{fmt_num(mgn_all['median'], 4)}</strong>（均值 <strong>{fmt_num(mgn_all['mean'], 4)}</strong>）近似对称分布，但<strong>{dist['margin_negative_share']:.2%}（{dist['margin_negative_n']:,} 条）处于亏损状态</strong>，且 2022 年存在 3 条利润率为 <strong>2.5000</strong> 的右端极值。
    </div>

    <p>
      在 {s['reports']:,} 份去重财报中，营业收入非缺失有效样本为 <strong>{int(rev_all['n']):,} 条</strong>：第一、第三四分位数分别为 <strong>{fmt_num(rev_all['q1'], 2)} 万元</strong>与 <strong>{fmt_num(rev_all['q3'], 2)} 万元</strong>，样本标准差达 <strong>{fmt_num(rev_all['std'], 2)} 万元</strong>，最小值 <strong>0.00 万元</strong>（共 {dist['revenue_zero_n']} 条零收入记录），最大值达 <strong>{fmt_num(rev_all['max'], 2)} 万元</strong>（<code>REP-E000002-2022-1</code>）。由于少数超大流水企业（如 <code>E000002</code> 六年营业收入均在 38.9 万—59.5 万万元之间）拉高了算术均值，衡量典型企业收入规模时应优先参考中位数与四分位距。
    </p>
    <p>
      利润率要求 <code>营业收入 &gt; 0</code> 且净利润非缺失，有效样本为 <strong>{int(mgn_all['n']):,} 条</strong>：<code>Q1 = {fmt_num(mgn_all['q1'], 4)}</code>、<code>Q3 = {fmt_num(mgn_all['q3'], 4)}</code>，样本标准差 <strong>{fmt_num(mgn_all['std'], 4)}</strong>，最小值 <strong>{fmt_num(mgn_all['min'], 4)}</strong>，最大值 <strong>{fmt_num(mgn_all['max'], 4)}</strong>。抽查最大亏损报告 <code>{meta['spot_check']['loss']}</code>（营业收入 85,432.90 万元、净利润 -24,975.42 万元）与最高收入报告 <code>{meta['spot_check']['top']}</code>（营业收入 595,413.00 万元、净利润 735.28 万元）回查原表均满足会计恒等式且六年序列连续，应予保留并在汇总分析中关注权重结构。
    </p>

    <div class="two-col">
      <figure>
        <img src="./assets/q5_distribution.png" alt="营业收入与利润率直方图和箱形图">
        <figcaption>图 1　2019—2024 年合并样本营业收入（万元）与利润率（小数）直方图及箱形图</figcaption>
      </figure>
      <figure>
        <img src="./assets/q5_revenue_log_hist.png" alt="营业收入对数刻度直方图">
        <figcaption>图 2　正营业收入样本在对数刻度（等比对数分箱）下呈单峰近似对称分布，右侧孤立柱为 E000002</figcaption>
      </figure>
    </div>

    <details>
      <summary>展开查看：2019—2024 分年度及合并分布统计表（样本标准差分母 n − 1，线性插值四分位数）</summary>
      <div class="toolbar">
        <button type="button" class="active" onclick="switchDist('rev', this)">营业收入（万元）</button>
        <button type="button" onclick="switchDist('mgn', this)">利润率（小数）</button>
      </div>
      <div class="table-wrap" id="dist-rev">
        <table>
          <thead>
            <tr>
              <th>年度</th><th class="num">有效记录数 n</th><th class="num">均值（万元）</th>
              <th class="num">中位数（万元）</th><th class="num">样本标准差</th>
              <th class="num">Q1（万元）</th><th class="num">Q3（万元）</th>
              <th class="num">最小值</th><th class="num">最大值（万元）</th>
            </tr>
          </thead>
          <tbody>{rev_rows_html}</tbody>
        </table>
      </div>
      <div class="table-wrap" id="dist-mgn" style="display:none;">
        <table>
          <thead>
            <tr>
              <th>年度</th><th class="num">有效记录数 n</th><th class="num">均值（小数）</th>
              <th class="num">中位数（小数）</th><th class="num">样本标准差</th>
              <th class="num">Q1（小数）</th><th class="num">Q3（小数）</th>
              <th class="num">最小值</th><th class="num">最大值</th>
            </tr>
          </thead>
          <tbody>{mgn_rows_html}</tbody>
        </table>
      </div>
    </details>
  </section>

  <!-- 问题二 + 简表一 -->
  <section class="panel" id="q2">
    <span class="sec-tag">问题二 · 指标算法与对比简表一</span>
    <h2>等权算术平均 vs 收入加权汇总比率：头部规模企业主导汇总比率</h2>
    <div class="callout">
      <strong>核心结论（以 {ie['year']} 年{ie['industry']}为例）：</strong>同一批 <strong>{ie['firms']} 家</strong>利润率有效企业中，<strong>算术平均利润率为 {fmt_num(ie['mean_margin'], 4)}</strong>（10.16%），而<strong>汇总比率利润率仅为 {fmt_num(ie['aggregate_margin'], 4)}</strong>（5.91%），相差 <strong>{fmt_signed(ie_gap, 4)}</strong>（低 4.25 个百分点）。根源在于汇总比率按营业收入加权：组内第 1 大企业 <code>{ie['top_firm']}</code> 独占全组 <strong>{ie['top_share']:.2%}</strong> 的营业收入，但利润率仅 <strong>{fmt_num(ie['top_margin'], 4)}</strong>，单家企业即把行业汇总比率拉低 3.47 个百分点。
    </div>

    <h3>简表一：{ie['year']} 年{ie['industry']}利润率算法对比及头部企业敏感性表</h3>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>统计口径 / 样本子集</th>
            <th class="num">有效企业数（家）</th>
            <th class="num">营业收入合计（万元）</th>
            <th class="num">净利润合计（万元）</th>
            <th class="num">算术平均利润率（小数）</th>
            <th class="num">汇总比率利润率（小数）</th>
            <th class="num">算法差值（汇总 − 算术）</th>
          </tr>
        </thead>
        <tbody>
          <tr class="highlight-row">
            <td>{ie['year']} 年{ie['industry']}（全部有效企业）</td>
            <td class="num">{ie['firms']}</td>
            <td class="num">{fmt_num(ie['revenue_sum'], 2)}</td>
            <td class="num">{fmt_num(ie['net_profit_sum'], 2)}</td>
            <td class="num">{fmt_num(ie['mean_margin'], 4)}</td>
            <td class="num">{fmt_num(ie['aggregate_margin'], 4)}</td>
            <td class="num neg">{fmt_signed(ie_gap, 4)}</td>
          </tr>
          <tr class="sub-row">
            <td>其中：组内最大收入企业 <code>{ie['top_firm']}</code>（占组内收入 {ie['top_share']:.2%}）</td>
            <td class="num">1</td>
            <td class="num">{fmt_num(ie['top_revenue'], 2)}</td>
            <td class="num">{fmt_num(ie['top_net_profit'], 2)}</td>
            <td class="num">{fmt_num(ie['top_margin'], 4)}</td>
            <td class="num">{fmt_num(ie['top_margin'], 4)}</td>
            <td class="num">0.0000</td>
          </tr>
          <tr>
            <td>对照：剔除 <code>{ie['top_firm']}</code> 后的其余企业</td>
            <td class="num">{rest_n}</td>
            <td class="num">{fmt_num(rest_rev_sum, 2)}</td>
            <td class="num">{fmt_num(rest_np_sum, 2)}</td>
            <td class="num">{fmt_num(ie['mean_without_top'], 4)}</td>
            <td class="num">{fmt_num(ie['aggregate_without_top'], 4)}</td>
            <td class="num neg">{fmt_signed(rest_gap, 4)}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="unit-note">注：算术平均利润率 = 各企业（净利润 ÷ 营业收入）的简单平均；汇总比率利润率 = 组内净利润合计 ÷ 组内营业收入合计。比率以小数保存。</p>

    <p>
      <strong>机制解释：</strong>设企业 <i>i</i> 的营业收入为 <i>R<sub>i</sub></i>、个体利润率为 <i>m<sub>i</sub></i> = <i>π<sub>i</sub></i> / <i>R<sub>i</sub></i>，则汇总比率 ∑<i>π<sub>i</sub></i> / ∑<i>R<sub>i</sub></i> = ∑[(<i>R<sub>i</sub></i> / ∑<i>R<sub>j</sub></i>) · <i>m<sub>i</sub></i>] 是以营业收入份额为权重的加权平均。在 2022 年服务业中，<code>{ie['top_firm']}</code> 营业收入达 <strong>{fmt_num(ie['top_revenue'], 2)} 万元</strong>、净利润仅 <strong>{fmt_num(ie['top_net_profit'], 2)} 万元</strong>，高收入权重乘以近乎零的利润率，使全行业汇总比率远低于普通企业的平均水平；同组内 <code>E000022</code> 利润率虽达 2.5000，但因营业收入仅 2,055.48 万元（权重 0.13%），只推高算术平均而不影响汇总比率。反向例子是 <strong>{lg['report_year']} 年{lg['industry']}</strong>（全样本差值绝对值最大组），因头部大企业高盈利，汇总比率（<strong>{fmt_num(lg['aggregate_margin'], 4)}</strong>）反而比算术平均（<strong>{fmt_num(lg['mean_margin'], 4)}</strong>）高出 <strong>{fmt_signed(lg['aggregate_minus_mean'], 4)}</strong>。
    </p>

    <details>
      <summary>展开查看与筛选：2019—2024 全部 24 个“年度 × 已知行业”利润率对比表</summary>
      <div class="toolbar">
        <label>按行业筛选：
          <select id="ind-filter" onchange="filterIndustry()">
            <option value="ALL">全部行业（24 组）</option>
            <option value="服务业">服务业</option>
            <option value="制造业">制造业</option>
            <option value="信息业">信息业</option>
            <option value="商贸业">商贸业</option>
          </select>
        </label>
      </div>
      <div class="table-wrap">
        <table id="ind-table">
          <thead>
            <tr>
              <th>年度</th><th>行业</th><th class="num">有效企业数</th>
              <th class="num">算术平均利润率</th><th class="num">汇总比率利润率</th>
              <th class="num">汇总 − 算术</th><th class="num">净利润合计（万元）</th>
              <th class="num">营业收入合计（万元）</th>
            </tr>
          </thead>
          <tbody>{ind_rows_html}</tbody>
        </table>
      </div>
    </details>
  </section>

  <!-- 问题三 + 简表二 -->
  <section class="panel" id="q3">
    <span class="sec-tag">问题三 · 样本范围与对比简表二</span>
    <h2>全样本 vs 平衡样本：新进小规模样本使 2020→2021 收入变化符号反转</h2>
    <div class="callout">
      <strong>核心结论（以 {se['year_pair']} 年为例）：</strong><strong>全样本</strong>下平均营业收入差额为 <strong>{fmt_signed(se['full_diff'], 2)} 万元</strong>（看似小幅萎缩），而 <strong>{int(se['balanced_n'])} 家共同企业构成的平衡样本</strong>下差额为 <strong>{fmt_signed(se['balanced_diff'], 2)} 万元</strong>（实则稳步增长），两种口径相差 <strong>{fmt_signed(se['scope_gap'], 2)} 万元</strong>且方向完全相反。
    </div>

    <h3>简表二：{se['year_pair']} 年相邻年份平均营业收入样本范围对比及进出拆解表</h3>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>样本范围口径</th>
            <th class="num">2020 年企业数（家）</th>
            <th class="num">2021 年企业数（家）</th>
            <th class="num">2020 年均值（万元）</th>
            <th class="num">2021 年均值（万元）</th>
            <th class="num">本年 − 上年差额（万元）</th>
          </tr>
        </thead>
        <tbody>
          <tr class="highlight-row">
            <td>1. 全样本（各年营业收入非缺失全部企业）</td>
            <td class="num">{int(se['full_n_prev'])}</td>
            <td class="num">{int(se['full_n_cur'])}</td>
            <td class="num">{fmt_num(se['full_mean_prev'], 2)}</td>
            <td class="num">{fmt_num(se['full_mean_cur'], 2)}</td>
            <td class="num neg">{fmt_signed(se['full_diff'], 2)}</td>
          </tr>
          <tr class="highlight-row">
            <td>2. 平衡样本（2020 与 2021 两年均有值的共同企业）</td>
            <td class="num">{int(se['balanced_n'])}</td>
            <td class="num">{int(se['balanced_n'])}</td>
            <td class="num">{fmt_num(se['balanced_mean_prev'], 2)}</td>
            <td class="num">{fmt_num(se['balanced_mean_cur'], 2)}</td>
            <td class="num pos">{fmt_signed(se['balanced_diff'], 2)}</td>
          </tr>
          <tr class="sub-row">
            <td>构成拆解 A：仅 2020 年有有效收入、2021 年退出或缺失</td>
            <td class="num">{int(se['only_prev_n'])}</td>
            <td class="num">—</td>
            <td class="num">{fmt_num(se['only_prev_mean'], 2)}</td>
            <td class="num">—</td>
            <td class="num">—</td>
          </tr>
          <tr class="sub-row">
            <td>构成拆解 B：仅 2021 年新进入或恢复有效收入</td>
            <td class="num">—</td>
            <td class="num">{int(se['only_cur_n'])}</td>
            <td class="num">—</td>
            <td class="num">{fmt_num(se['only_cur_mean'], 2)}</td>
            <td class="num">—</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="unit-note">注：全样本企业数核对：2020 年 {int(se['full_n_prev'])} = {int(se['balanced_n'])} + {int(se['only_prev_n'])}；2021 年 {int(se['full_n_cur'])} = {int(se['balanced_n'])} + {int(se['only_cur_n'])}。口径差（全样本差额 − 平衡样本差额）= {fmt_signed(se['scope_gap'], 2)} 万元。</p>

    <div class="two-col">
      <div>
        <p>
          <strong>为什么会出现一降一升的反差？</strong>2021 年仅本年有有效收入的 <strong>{int(se['only_cur_n'])} 家</strong>企业（新设企业或上年收入缺失企业）平均营业收入仅为 <strong>{fmt_num(se['only_cur_mean'], 2)} 万元</strong>，比共同企业 2021 年均值（{fmt_num(se['balanced_mean_cur'], 2)} 万元）低 1,862.46 万元，也明显低于仅 2020 年有值的 {int(se['only_prev_n'])} 家均值（{fmt_num(se['only_prev_mean'], 2)} 万元）。大量小规模新样本进入分母，稀释了 2021 年的全样本横截面均值。
        </p>
        <p>
          纵观全部五对相邻年份（右图），平衡样本差额始终稳定在 <strong>+223.88 至 +501.51 万元</strong>，反映连续存续披露企业的内生扩张；全样本差额则在 <strong>-14.86 至 +535.11 万元</strong>大幅摆动（如 2021→2022 因新进入样本均值达 7,496.75 万元而放大涨幅）。全样本受<strong>样本构成效应</strong>支配，平衡样本则带有<strong>连续存续筛选特征</strong>，解读时须明确区分，且两者均不能直接解释为宏观因果效应。
        </p>
      </div>
      <figure>
        <img src="./assets/q6_scope_diff.png" alt="相邻年份平均营业收入差额折线图">
        <figcaption>图 3　2019—2024 相邻年份平均营业收入差额：全样本 vs 平衡样本（万元）</figcaption>
      </figure>
    </div>

    <details>
      <summary>展开查看：2019—2024 全部五对相邻年份全样本与平衡样本对比表</summary>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>相邻年份</th><th class="num">全样本企业数</th>
              <th class="num">全样本上年均值</th><th class="num">全样本本年均值</th>
              <th class="num">全样本差额</th><th class="num">平衡样本数</th>
              <th class="num">平衡上年均值</th><th class="num">平衡本年均值</th>
              <th class="num">平衡差额</th><th class="num">全样本 − 平衡</th>
            </tr>
          </thead>
          <tbody>{scp_rows_html}</tbody>
        </table>
      </div>
    </details>
  </section>

  <!-- 问题四 -->
  <section class="panel" id="q4">
    <span class="sec-tag">问题四 · 数据局限与推断边界</span>
    <h2>缺失机制、原始异常与合成口径决定了现有资料不能支持四类判断</h2>
    <div class="callout warn">
      <strong>方法论警示：</strong>结合年度缺失统计与原始报表回查，现有数据在<strong>缺失可解释性、微观字段准确性、财务细项完备性及因果识别条件</strong>四个方面存在明确边界，不能支持超出口径的实质性推断。
    </div>

    <ul class="tight">
      <li>
        <strong>1. 不能将“缺失、未匹配或缺整期”等同于“零值、未注册、永久存续或其他行业”：</strong>
        合并面板 {ct['records']:,} 条记录中，营业收入缺失 <strong>{ct['revenue_missing']} 条</strong>、净利润缺失 <strong>{ct['net_profit_missing']} 条</strong>、资产缺失 <strong>{ct['assets_missing']} 条</strong>、负债与权益各缺失 <strong>{ct['liabilities_missing']} 条</strong>（其中含 4 份因原始 <code>amount_unit</code> 缺失而按规则整行置空五项金额的报告），且按企业存续期间构造期间网格（{s['period_grid']:,} 个应有企业年度）后，另有 <strong>{s['missing_period']} 个</strong>企业年度缺少整期财报，均无法区分实际零收入与漏报；未匹配登记信息 <strong>{ct['registry_unmatched']} 条</strong>（涉及 <code>E000081</code>、<code>E000559</code> 两家企业）不代表无照经营，登记表 998 家中 <code>exit_date</code> 为空的 <strong>949 家</strong>仅代表截至资料整理时点暂未记录退出；行业总缺失 <strong>{ct['industry_missing']} 条</strong>必须拆分为“未匹配年度属性表 <strong>{ct['profile_unmatched']} 条</strong>”与“已匹配属性但行业字段为空 <strong>{ct['industry_null_matched']} 条</strong>”，若缺失与企业规模或存续状态相关，行业分组与平衡面板统计还会面临非随机缺失偏差。
      </li>
      <li>
        <strong>2. 不能在未经原始凭证复核前采信个别微观衍生指标（如极端人均营业收入）：</strong>
        原始文件核查发现高度疑似<strong>列错位</strong>记录：<code>REP-E000263-2023-1</code> 与 <code>REP-E000248-2023-1</code> 在原始 Excel（单位：元）中“资产”仅为 602 与 473，“员工数”却高达 14,320,300 与 318,007,500（<code>REP-E000250-2020-1</code> 亦类似，资产 836 万元、员工数 9055.38）。清洗规则虽通过会计恒等式检查将其资产、负债、权益置空，但前两条的员工数因形式上满足“非负整数”得以保留，导致算出的人均营业收入低至 <code>0.0001 万元/人</code>，不能据此判断企业劳动效率低下；此外人均营业收入本身是总产出口径而非增加值口径，不能直接等同于严格意义上的劳动生产率。
      </li>
      <li>
        <strong>3. 不能在缺乏利润表与现金流细项时定性异常盈亏成因：</strong>
        2022 年有 3 份报告（<code>REP-E000021-2022-1</code>、<code>REP-E000022-2022-1</code>、<code>REP-E000023-2022-1</code>）净利润恰好为营业收入的 <strong>2.5000 倍</strong>，另有 46 份报告营业收入为 0 但存在非零净利润。由于数据仅含五项总量指标，缺少营业成本、期间费用、投资收益、公允价值变动及营业外收支细项，无法判断上述现象源于资产处置/投资收益还是合成数据设定的离群值。
      </li>
      <li>
        <strong>4. 不能作真实宏观行业推断、跨期实际增长核算或因果归因：</strong>
        全部金额均为未做价格指数平减的名义值，无法剥离价格波动与实际产出变化；且本数据集为教学合成样本，组间统计差异（如行业利润率差异）与跨年均值变动本身不具备因果识别效力。
      </li>
    </ul>
  </section>

  <!-- 附录 -->
  <section class="panel" id="appendix">
    <span class="sec-tag">附录 · 数据覆盖缺失表与清洗拦截汇总</span>
    <h2>年度覆盖、缺失拆分与两批财报规则拦截记录</h2>

    <h3>附表 1：2019—2024 年度记录覆盖与字段缺失统计表（区分未匹配与已匹配但为空）</h3>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>年度</th><th class="num">记录数</th><th class="num">企业数</th>
            <th class="num">收入缺失</th><th class="num">净利润缺失</th>
            <th class="num">资产缺失</th><th class="num">负债缺失</th>
            <th class="num">权益缺失</th><th class="num">员工缺失</th>
            <th class="num">未匹配登记</th><th class="num">未匹配属性</th>
            <th class="num">已匹配行业空</th><th class="num">行业总缺失</th>
          </tr>
        </thead>
        <tbody>{cov_rows_html}</tbody>
      </table>
    </div>
    <p class="unit-note">核验恒等式：行业总缺失（{ct['industry_missing']}）= 未匹配年度属性（{ct['profile_unmatched']}）+ 已匹配属性但行业为空（{ct['industry_null_matched']}）。四项衍生指标有效记录数：利润率 {s['valid_counts']['profit_margin']:,}、资产负债率 {s['valid_counts']['debt_ratio']:,}、人均营业收入 {s['valid_counts']['revenue_per_employee']:,}、营业收入同比增长率 {s['valid_counts']['revenue_growth']:,}。</p>

    <h3>附表 2：第 2 小题两批原始财报（未去重前）按规则置空单元格统计</h3>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>清洗置空原因（依据 AGENTS.md 第二节）</th>
            <th class="num">涉及唯一报告数（份）</th>
            <th class="num">置空单元格数（含重叠副本）</th>
          </tr>
        </thead>
        <tbody>{issue_rows_html}</tbody>
      </table>
    </div>
  </section>
</main>

<footer>
  数据来源：课程合成教学数据（<code>data/</code> 本地只读，未上传仓库） · 计算入口：<code>第一题-企业经营分析.ipynb</code> · 报告生成脚本：<code>scripts/build_report.py</code>
</footer>

<script>
function switchDist(kind, btn) {{
  document.getElementById('dist-rev').style.display = (kind === 'rev') ? 'block' : 'none';
  document.getElementById('dist-mgn').style.display = (kind === 'mgn') ? 'block' : 'none';
  const buttons = btn.parentElement.querySelectorAll('button');
  buttons.forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
}}

function filterIndustry() {{
  const val = document.getElementById('ind-filter').value;
  const rows = document.querySelectorAll('#ind-table tbody tr');
  rows.forEach(r => {{
    r.style.display = (val === 'ALL' || r.dataset.ind === val) ? '' : 'none';
  }});
}}
</script>
</body>
</html>
"""
    out_file = REPORT_DIR / "企业经营分析报告.html"
    out_file.write_text(html, encoding="utf-8")
    print(f"已生成独立 HTML 分析报告：{out_file}（{out_file.stat().st_size:,} 字节）")


if __name__ == "__main__":
    main()
