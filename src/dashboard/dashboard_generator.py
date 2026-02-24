# -*- coding: utf-8 -*-
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from string import Template
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from src.config import get_repo_root, load_config, resolve_path
from src.utils import ensure_dir, setup_logging, sha256_file, utc_now_iso, write_json

logger = logging.getLogger(__name__)


def _load_score(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing score file: {path}")
    return pd.read_parquet(path)


def _load_dq(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _load_panel_wide(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing panel_wide file: {path}")
    return pd.read_parquet(path)


def _build_dq_html(dq_summary: dict) -> str:
    if not dq_summary.get("series"):
        return ""
    rows = []
    for series_id, s in dq_summary["series"].items():
        missing = s["missing_ratio"]
        missing_str = "NA" if missing is None else f"{missing:.4f}"
        ret_outliers = 0 if s["outliers"]["return"] is None else s["outliers"]["return"]["count"]
        rows.append(
            f"<tr><td>{series_id}</td><td>{missing_str}</td><td>{s['outliers']['value']['count']}</td><td>{ret_outliers}</td></tr>"
        )
    return (
        "<h2>Data Quality Summary</h2>"
        "<table border='1' cellpadding='6' cellspacing='0'>"
        "<tr><th>Series</th><th>Missing Ratio</th><th>Value Outliers</th><th>Return Outliers</th></tr>"
        + "".join(rows)
        + "</table>"
    )


def _build_explanations_html() -> str:
    return (
        "<h2>Giải thích biểu đồ (tiếng Việt)</h2>"
        "<ul>"
        "<li><b>Liquidity Score</b>: Điểm thanh khoản tổng hợp (0–100).</li>"
        "<li><b>FX USD/VND raw</b>: Dữ liệu FX gốc theo mức (VND/USD).</li>"
        "<li><b>VNIndex raw</b>: Dữ liệu VNIndex gốc theo mức (điểm chỉ số).</li>"
        "<li><b>VNIBOR raw</b>: Dữ liệu lãi suất VNIBOR (ON và 1W).</li>"
        "<li><b>M2 raw</b>: Dữ liệu M2 theo mức (tỷ VND), biểu đồ cột.</li>"
        "<li><b>Credit raw</b>: Dữ liệu tín dụng theo mức (tỷ VND), biểu đồ cột.</li>"
        "<li><b>Component Z-Scores</b>: Z-score của từng thành phần.</li>"
        "<li><b>Component Contributions</b>: Đóng góp của từng thành phần.</li>"
        "<li><b>Component Correlation</b>: Tương quan giữa các z-score.</li>"
        "<li><b>Chọn khoảng thời gian</b>: Dùng Date From/To để lọc toàn bộ biểu đồ.</li>"
        "</ul>"
    )


def _build_episode_table(score_df: pd.DataFrame, low_thr: float, high_thr: float, min_len: int) -> str:
    score_df = score_df.copy()
    score_df["date"] = pd.to_datetime(score_df["date"])
    score_df = score_df.sort_values("date")

    def extract(mask: pd.Series, label: str) -> list[dict]:
        episodes = []
        start = None
        for date, flag in mask.items():
            if flag and start is None:
                start = date
            if not flag and start is not None:
                end = date - pd.Timedelta(days=1)
                segment = score_df[(score_df["date"] >= start) & (score_df["date"] <= end)]
                length = len(segment)
                if length >= min_len:
                    episodes.append(
                        {
                            "type": label,
                            "start": start.date().isoformat(),
                            "end": end.date().isoformat(),
                            "length": length,
                            "mean_score": float(segment["score"].mean()),
                        }
                    )
                start = None
        if start is not None:
            end = score_df["date"].iloc[-1]
            segment = score_df[(score_df["date"] >= start) & (score_df["date"] <= end)]
            length = len(segment)
            if length >= min_len:
                episodes.append(
                    {
                        "type": label,
                        "start": start.date().isoformat(),
                        "end": end.date().isoformat(),
                        "length": length,
                        "mean_score": float(segment["score"].mean()),
                    }
                )
        return episodes

    low_mask = score_df.set_index("date")["score"] <= low_thr
    high_mask = score_df.set_index("date")["score"] >= high_thr
    episodes = extract(low_mask, "LOW") + extract(high_mask, "HIGH")
    if not episodes:
        return "<p>No regime episodes detected.</p>"

    rows = ""
    for row in episodes:
        rows += (
            f"<tr><td>{row['type']}</td><td>{row['start']}</td><td>{row['end']}</td>"
            f"<td>{row['length']}</td><td>{row['mean_score']:.2f}</td></tr>"
        )
    return (
        "<h2>Regime Episodes (Percentile Thresholds)</h2>"
        "<table border='1' cellpadding='6' cellspacing='0'>"
        "<tr><th>Type</th><th>Start</th><th>End</th><th>Length</th><th>Mean Score</th></tr>"
        f"{rows}</table>"
    )


def _build_main_fig(score_df: pd.DataFrame) -> go.Figure:
    score_df = score_df.copy()
    score_df["date"] = pd.to_datetime(score_df["date"])

    z_cols = [c for c in score_df.columns if c.endswith("_z")]
    contrib_cols = [c for c in score_df.columns if c.endswith("_contribution")]

    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        specs=[[{}], [{}], [{}], [{"type": "heatmap"}]],
        subplot_titles=(
            "Liquidity Score",
            "Component Z-Scores",
            "Component Contributions",
            "Component Correlation",
        ),
    )

    fig.add_trace(
        go.Scatter(x=score_df["date"], y=score_df["score"], name="Score"),
        row=1,
        col=1,
    )

    for col in z_cols:
        fig.add_trace(
            go.Scatter(x=score_df["date"], y=score_df[col], name=col.replace("_z", "")),
            row=2,
            col=1,
        )

    for col in contrib_cols:
        fig.add_trace(
            go.Scatter(
                x=score_df["date"],
                y=score_df[col],
                name=col.replace("_contribution", ""),
                stackgroup="one",
            ),
            row=3,
            col=1,
        )

    if z_cols:
        corr = score_df[z_cols].corr().values
        fig.add_trace(
            go.Heatmap(
                z=corr,
                x=[c.replace("_z", "") for c in z_cols],
                y=[c.replace("_z", "") for c in z_cols],
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
            ),
            row=4,
            col=1,
        )

    fig.update_layout(
        height=1400,
        showlegend=True,
        title="Vietnam Liquidity Score",
        hovermode="x unified",
        legend=dict(
            title="Toggle lines",
            itemclick="toggle",
            itemdoubleclick="toggleothers",
            orientation="h",
            yanchor="bottom",
            y=1.08,
            xanchor="left",
            x=0.0,
        ),
        margin=dict(t=140, r=40, b=40, l=60),
    )
    fig.update_xaxes(showticklabels=True, row=1, col=1)
    fig.update_xaxes(showticklabels=True, row=2, col=1)
    fig.update_xaxes(showticklabels=True, row=3, col=1)
    return fig


def _bar_width_ms(dates: pd.Series) -> Optional[float]:
    values = pd.to_datetime(dates.dropna()).sort_values().unique()
    if len(values) < 2:
        return None
    diffs = pd.Series(values).diff().dropna()
    median = diffs.median()
    if pd.isna(median):
        return None
    width = median * 0.5
    return float(width / pd.Timedelta(milliseconds=1))


def run(config_path: Optional[str] = None) -> Path:
    cfg = load_config(config_path)
    root = get_repo_root()
    outputs_dir = resolve_path(root, cfg["paths"]["outputs_dir"])
    logs_dir = resolve_path(root, cfg["paths"]["logs_dir"])

    ensure_dir(outputs_dir)
    setup_logging(logs_dir / "dashboard.log")

    score_path = outputs_dir / "score" / "liquidity_score_daily.parquet"
    dq_path = outputs_dir / "dq" / "dq_summary.json"
    panel_wide_path = resolve_path(root, cfg["paths"]["processed_dir"]) / "panel_wide.parquet"

    score_df = _load_score(score_path)
    dq_summary = _load_dq(dq_path)
    panel_wide = _load_panel_wide(panel_wide_path)

    dash_cfg = cfg.get("dashboard", {})
    low_pct = float(dash_cfg.get("regime_low_pct", 0.05))
    high_pct = float(dash_cfg.get("regime_high_pct", 0.95))
    min_len = int(dash_cfg.get("episode_min_len", 5))

    score_values = score_df["score"].dropna()
    low_thr = float(score_values.quantile(low_pct)) if not score_values.empty else None
    high_thr = float(score_values.quantile(high_pct)) if not score_values.empty else None

    main_fig = _build_main_fig(score_df)
    main_json = pio.to_json(main_fig, pretty=False)

    panel_wide = panel_wide.copy()
    panel_wide["date"] = pd.to_datetime(panel_wide["date"])

    raw_series = [
        ("FX USD/VND raw", ["FX_USD_VND"], "line"),
        ("VNIndex raw", ["VNINDEX"], "line"),
        ("VNIBOR raw", ["VNIBOR_ON", "VNIBOR_1W"], "line"),
        ("M2 raw", ["M2"], "bar"),
        ("Credit raw", ["CREDIT"], "bar"),
    ]

    raw_figs = []
    for title, cols, chart_type in raw_series:
        fig = go.Figure()
        width_ms = None
        if chart_type == "bar" and cols:
            col = cols[0]
            if col in panel_wide.columns:
                width_ms = _bar_width_ms(panel_wide.loc[panel_wide[col].notna(), "date"])
        for col in cols:
            if col in panel_wide.columns:
                if chart_type == "bar":
                    fig.add_trace(
                        go.Bar(
                            x=panel_wide["date"],
                            y=panel_wide[col],
                            name=col,
                            width=width_ms,
                        )
                    )
                else:
                    fig.add_trace(go.Scatter(x=panel_wide["date"], y=panel_wide[col], name=col))
        fig.update_layout(
            title=title,
            height=320,
            showlegend=True,
            xaxis_title="Date",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0),
            margin=dict(t=80, r=40, b=40, l=60),
            bargap=0.0,
        )
        fig.update_xaxes(showline=False, mirror=False)
        fig.update_yaxes(showline=False, mirror=False)
        raw_figs.append(fig)

    min_date = panel_wide["date"].min().date()
    max_date = panel_wide["date"].max().date()
    default_to = pd.to_datetime("2025-07-31").date()
    if default_to > max_date:
        default_to = max_date
    if default_to < min_date:
        default_to = min_date
    default_from = (pd.Timestamp(default_to) - pd.DateOffset(years=1)).date()
    if default_from < min_date:
        default_from = min_date

    dq_html = _build_dq_html(dq_summary)
    episode_html = ""
    if low_thr is not None and high_thr is not None:
        episode_html = _build_episode_table(score_df, low_thr, high_thr, min_len)
    expl_html = _build_explanations_html()
    controls_html = (
        "<h2>Bộ lọc thời gian</h2>"
        "<label for='dateFrom'>From:</label> "
        f"<input type='date' id='dateFrom' min='{min_date.isoformat()}' max='{max_date.isoformat()}' value='{default_from.isoformat()}'> "
        "<label for='dateTo'>To:</label> "
        f"<input type='date' id='dateTo' min='{min_date.isoformat()}' max='{max_date.isoformat()}' value='{default_to.isoformat()}'> "
        "<button id='applyRange'>Apply</button>"
    )

    raw_plot_divs = []
    raw_fig_scripts = []
    raw_ids = []
    for idx, fig in enumerate(raw_figs):
        plot_id = f"raw-{idx}"
        raw_ids.append(plot_id)
        raw_plot_divs.append(f"<div id='{plot_id}'></div>")
        raw_fig_scripts.append(f"<script type='application/json' id='raw-fig-{idx}'>{pio.to_json(fig, pretty=False)}</script>")

    template = Template(
        """
<html>
<head>
  <meta charset='utf-8'>
  <script src='https://cdn.plot.ly/plotly-2.30.0.min.js'></script>
  <style>
    body { font-family: Arial, sans-serif; margin: 20px; }
  </style>
</head>
<body>
  <h1>Vietnam Liquidity Score Dashboard</h1>
  $controls_html
  <div id='main-plot' tabindex='0'></div>

  $raw_plot_divs

  $expl_html
  $episode_html
  $dq_html

  <script type='application/json' id='main-fig'>$main_fig_json</script>
  $raw_fig_scripts

  <script>
    const mainFig = JSON.parse(document.getElementById('main-fig').textContent);
    const plotConfig = {responsive: true, displayModeBar: true};
    Plotly.newPlot('main-plot', mainFig.data, mainFig.layout, plotConfig);

    const rawIds = $raw_ids_json;
    rawIds.forEach((rid, idx) => {
      const fig = JSON.parse(document.getElementById('raw-fig-' + idx).textContent);
      Plotly.newPlot(rid, fig.data, fig.layout, plotConfig);
    });

    const mainAxes = ['xaxis', 'xaxis2', 'xaxis3'];

    function applyRange() {
      const from = document.getElementById('dateFrom').value;
      const to = document.getElementById('dateTo').value;
      if (!from || !to) return;
      const mainUpdate = {};
      mainAxes.forEach(ax => {
        mainUpdate[ax + '.range'] = [from, to];
        mainUpdate[ax + '.autorange'] = false;
      });
      Plotly.relayout('main-plot', mainUpdate);
      rawIds.forEach((rid) => Plotly.relayout(rid, {'xaxis.range': [from, to], 'xaxis.autorange': false}));
    }

    document.getElementById('applyRange').addEventListener('click', applyRange);
    document.getElementById('dateFrom').addEventListener('change', applyRange);
    document.getElementById('dateTo').addEventListener('change', applyRange);
    applyRange();
    document.getElementById('main-plot').focus();
  </script>
</body>
</html>
"""
    )

    html = template.safe_substitute(
        controls_html=controls_html,
        raw_plot_divs="\n".join(raw_plot_divs),
        expl_html=expl_html,
        episode_html=episode_html,
        dq_html=dq_html,
        main_fig_json=main_json,
        raw_fig_scripts="\n".join(raw_fig_scripts),
        raw_ids_json=json.dumps(raw_ids),
    )

    output_path = outputs_dir / "report" / "dashboard.html"
    ensure_dir(output_path.parent)
    output_path.write_text(html, encoding="utf-8")

    manifest = {
        "run_at": utc_now_iso(),
        "inputs": {
            "score": str(score_path),
            "score_sha256": sha256_file(score_path),
            "dq": str(dq_path),
            "dq_sha256": sha256_file(dq_path) if dq_path.exists() else None,
        },
        "output": {"dashboard": str(output_path)},
        "rows": int(len(score_df)),
        "date_min": score_df["date"].min().date().isoformat() if len(score_df) else None,
        "date_max": score_df["date"].max().date().isoformat() if len(score_df) else None,
        "missing_ratio": float(score_df["score"].isna().mean()) if len(score_df) else None,
    }
    write_json(outputs_dir / "manifests" / "dashboard_manifest.json", manifest)

    logger.info("Dashboard HTML generated")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate static HTML dashboard.")
    parser.add_argument("--config", dest="config", default=None)
    args = parser.parse_args()
    run(args.config)


if __name__ == "__main__":
    main()
