"""Module L — Scientific Data Laboratory (EDA, Cleaning, Stats, Matplotlib Charts, PDF Report)."""

from __future__ import annotations

import base64
from io import BytesIO
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer
from scipy import stats

from app.services.ai_provider import generate_completion


def load_dataframe(file_bytes: bytes, filename: str) -> pd.DataFrame:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "csv"
    if ext == "xlsx":
        return pd.read_excel(BytesIO(file_bytes))
    if ext == "tsv":
        return pd.read_csv(BytesIO(file_bytes), sep="\t")
    return pd.read_csv(BytesIO(file_bytes))


def run_eda(df: pd.DataFrame) -> dict[str, Any]:
    """Compute comprehensive exploratory data analysis and statistical tests."""
    missing_counts = {str(col): int(df[col].isna().sum()) for col in df.columns}
    dtypes = {str(col): str(df[col].dtype) for col in df.columns}

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    numeric_summary: dict[str, dict[str, Any]] = {}
    for col in numeric_cols:
        series = df[col].dropna()
        if len(series) == 0:
            continue
        shapiro_p = None
        if 3 <= len(series) <= 5000 and float(series.std(ddof=1) or 0) > 0:
            try:
                _, p_val = stats.shapiro(series)
                shapiro_p = round(float(p_val), 5)
            except Exception:
                shapiro_p = None
        numeric_summary[str(col)] = {
            "count": int(len(series)),
            "mean": round(float(series.mean()), 4),
            "median": round(float(series.median()), 4),
            "std": round(float(series.std(ddof=1)), 4) if len(series) > 1 else 0.0,
            "min": round(float(series.min()), 4),
            "q25": round(float(series.quantile(0.25)), 4),
            "q75": round(float(series.quantile(0.75)), 4),
            "max": round(float(series.max()), 4),
            "skew": round(float(series.skew()), 4) if len(series) > 2 else 0.0,
            "shapiro_normality_p": shapiro_p,
        }

    categorical_summary: dict[str, list[dict[str, Any]]] = {}
    for col in df.select_dtypes(exclude=[np.number]).columns:
        vc = df[col].astype(str).value_counts().head(5)
        categorical_summary[str(col)] = [{"value": str(k), "count": int(v)} for k, v in vc.items()]

    correlations: list[dict[str, Any]] = []
    if len(numeric_cols) >= 2:
        for i in range(len(numeric_cols)):
            for j in range(i + 1, len(numeric_cols)):
                c1, c2 = numeric_cols[i], numeric_cols[j]
                sub = df[[c1, c2]].dropna()
                if len(sub) >= 3 and sub[c1].std() > 0 and sub[c2].std() > 0:
                    r, p = stats.pearsonr(sub[c1], sub[c2])
                    correlations.append(
                        {
                            "var_a": str(c1),
                            "var_b": str(c2),
                            "pearson_r": round(float(r), 4),
                            "p_value": round(float(p), 6),
                        }
                    )
        correlations.sort(key=lambda x: abs(x["pearson_r"]), reverse=True)

    preview_rows = df.head(50).fillna("").astype(str).to_dict(orient="records")
    return {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "column_names": [str(c) for c in df.columns],
        "dtypes": dtypes,
        "missing_counts": missing_counts,
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": [str(c) for c in numeric_cols],
        "numeric_summary": numeric_summary,
        "categorical_summary": categorical_summary,
        "correlations": correlations[:20],
        "preview": preview_rows,
    }


def clean_dataframe(df: pd.DataFrame, operations: list[str]) -> tuple[pd.DataFrame, list[str]]:
    """Apply reproducible cleaning steps to a pandas DataFrame."""
    out = df.copy()
    log: list[str] = []

    if "drop_duplicates" in operations:
        before = len(out)
        out = out.drop_duplicates()
        log.append(f"Removed {before - len(out)} duplicate rows.")

    if "drop_na" in operations:
        before = len(out)
        out = out.dropna()
        log.append(f"Dropped {before - len(out)} rows containing missing values.")
    elif "impute_mean" in operations:
        for col in out.select_dtypes(include=[np.number]).columns:
            na_cnt = int(out[col].isna().sum())
            if na_cnt > 0:
                out[col] = out[col].fillna(out[col].mean())
                log.append(f"Imputed {na_cnt} missing values in '{col}' with mean.")
    elif "impute_median" in operations:
        for col in out.select_dtypes(include=[np.number]).columns:
            na_cnt = int(out[col].isna().sum())
            if na_cnt > 0:
                out[col] = out[col].fillna(out[col].median())
                log.append(f"Imputed {na_cnt} missing values in '{col}' with median.")

    if "zscore_outlier_filter" in operations:
        num_cols = out.select_dtypes(include=[np.number]).columns
        if len(num_cols) > 0 and len(out) > 3:
            z = np.abs(stats.zscore(out[num_cols].fillna(out[num_cols].mean()), nan_policy="omit"))
            mask = (z < 3.0).all(axis=1)
            removed = int((~mask).sum())
            out = out[mask]
            log.append(f"Filtered {removed} outlier rows (|z| >= 3.0).")

    return out, log


def generate_scientific_chart(
    df: pd.DataFrame,
    chart_type: str,
    x_col: str | None = None,
    y_col: str | None = None,
    title: str = "",
) -> dict[str, Any]:
    """Render publication-quality matplotlib PNG chart and return base64 + metadata."""
    plt.style.use("seaborn-v0_8-whitegrid") if "seaborn-v0_8-whitegrid" in plt.style.available else None
    fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=180)
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()

    if chart_type == "heatmap":
        if len(num_cols) < 2:
            plt.close(fig)
            raise ValueError("Heatmap requires at least 2 numeric columns.")
        corr = df[num_cols].corr()
        im = ax.imshow(corr.values, cmap="coolwarm", vmin=-1, vmax=1)
        ax.set_xticks(range(len(corr.columns)))
        ax.set_yticks(range(len(corr.columns)))
        ax.set_xticklabels(corr.columns, rotation=35, ha="right", fontsize=8.5)
        ax.set_yticklabels(corr.columns, fontsize=8.5)
        for i in range(len(corr)):
            for j in range(len(corr)):
                ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=8)
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        ax.set_title(title or "Correlation Heatmap", fontweight="bold")

    elif chart_type == "scatter":
        xc = x_col or (num_cols[0] if num_cols else df.columns[0])
        yc = y_col or (num_cols[1] if len(num_cols) > 1 else xc)
        sub = df[[xc, yc]].dropna()
        ax.scatter(sub[xc], sub[yc], alpha=0.75, color="#2563EB", edgecolors="white", linewidth=0.5)
        if len(sub) >= 2 and pd.api.types.is_numeric_dtype(sub[xc]) and pd.api.types.is_numeric_dtype(sub[yc]):
            m, b = np.polyfit(sub[xc].astype(float), sub[yc].astype(float), 1)
            xs = np.linspace(float(sub[xc].min()), float(sub[xc].max()), 50)
            ax.plot(xs, m * xs + b, color="#DC2626", linestyle="--", linewidth=1.5, label="Linear Fit")
            ax.legend()
        ax.set_xlabel(xc)
        ax.set_ylabel(yc)
        ax.set_title(title or f"{yc} vs {xc}", fontweight="bold")

    elif chart_type == "boxplot":
        cols = [c for c in ([x_col, y_col] if (x_col or y_col) else num_cols[:6]) if c and c in num_cols]
        if not cols:
            cols = num_cols[:6]
        data_series = [df[c].dropna().values for c in cols]
        ax.boxplot(data_series, tick_labels=cols, patch_artist=True)
        ax.set_title(title or "Distribution & Outlier Boxplot", fontweight="bold")
        plt.xticks(rotation=25, ha="right")

    elif chart_type == "bar":
        xc = x_col or df.columns[0]
        yc = y_col or (num_cols[0] if num_cols else None)
        if yc:
            grouped = df.groupby(xc)[yc].mean().head(15)
            grouped.plot(kind="bar", ax=ax, color="#0EA5E9")
            ax.set_ylabel(f"Mean {yc}")
        else:
            df[xc].value_counts().head(15).plot(kind="bar", ax=ax, color="#0EA5E9")
            ax.set_ylabel("Count")
        ax.set_title(title or f"Bar Chart ({xc})", fontweight="bold")
        plt.xticks(rotation=30, ha="right")

    elif chart_type == "line":
        yc = y_col or (num_cols[0] if num_cols else df.columns[0])
        xc = x_col if x_col and x_col in df.columns else None
        if xc:
            ax.plot(df[xc], df[yc], marker="o", markersize=3.5, color="#10B981")
            ax.set_xlabel(xc)
        else:
            ax.plot(df[yc].values, marker="o", markersize=3.5, color="#10B981")
        ax.set_ylabel(yc)
        ax.set_title(title or f"{yc} Trend", fontweight="bold")

    else:  # histogram
        col = x_col or (num_cols[0] if num_cols else df.columns[0])
        vals = pd.to_numeric(df[col], errors="coerce").dropna()
        ax.hist(vals, bins=min(25, max(5, len(vals) // 4)), color="#6366F1", edgecolor="white", alpha=0.85)
        ax.set_xlabel(col)
        ax.set_ylabel("Frequency")
        ax.set_title(title or f"Distribution of {col}", fontweight="bold")

    fig.tight_layout()
    buf = BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return {
        "chart_type": chart_type,
        "image_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
    }


def explain_eda_with_ai(eda: dict[str, Any], preferred_provider: str | None = None) -> dict[str, Any]:
    """Generate grounded statistical interpretation strictly from computed EDA metrics."""
    summary_text = (
        f"Dataset shape: {eda['rows']} rows x {eda['columns']} columns. "
        f"Duplicate rows: {eda['duplicate_rows']}. "
        f"Missing counts: {eda['missing_counts']}. "
        f"Numeric summary: {eda['numeric_summary']}. "
        f"Top correlations: {eda['correlations'][:5]}."
    )

    def _local_explain() -> str:
        lines = [
            f"### Statistical Interpretation ({eda['rows']} observations, {eda['columns']} variables)",
            f"- **Data Completeness:** {sum(eda['missing_counts'].values())} total missing cells and {eda['duplicate_rows']} duplicate rows detected.",
        ]
        for col, st in list(eda["numeric_summary"].items())[:5]:
            norm_note = (
                f"Shapiro-Wilk p={st['shapiro_normality_p']}"
                if st["shapiro_normality_p"] is not None
                else "normality test skipped"
            )
            lines.append(
                f"- **{col}:** mean={st['mean']}, median={st['median']}, std={st['std']}, range=[{st['min']}, {st['max']}], {norm_note}."
            )
        if eda["correlations"]:
            top = eda["correlations"][0]
            lines.append(
                f"- **Strongest Linear Association:** `{top['var_a']}` and `{top['var_b']}` show Pearson r={top['pearson_r']} (p={top['p_value']})."
            )
        return "\n".join(lines)

    res = generate_completion(
        system_prompt="You are a biostatistician and data scientist. Interpret ONLY the provided computed statistics without inventing numbers.",
        user_prompt=summary_text,
        preferred_provider=preferred_provider,
        fallback_fn=_local_explain,
    )
    return {"explanation": res["text"], "provider_used": res["provider_used"]}


def build_statistical_report_pdf(title: str, eda: dict[str, Any], chart_png: bytes | None = None) -> bytes:
    """Export a research-ready statistical PDF report."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=0.8 * inch, rightMargin=0.8 * inch)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("StatH1", parent=styles["Title"], fontSize=16, spaceAfter=10)
    h2 = ParagraphStyle("StatH2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=6)
    body = ParagraphStyle("StatBody", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=5)

    story: list[Any] = [
        Paragraph(f"NIRA Scientific Data Report: {title}", h1),
        Paragraph(
            f"<b>Shape:</b> {eda['rows']} rows &times; {eda['columns']} columns &nbsp;|&nbsp; "
            f"<b>Duplicates:</b> {eda['duplicate_rows']}",
            body,
        ),
        Paragraph("Numeric Variable Summary", h2),
    ]
    for col, st in eda["numeric_summary"].items():
        story.append(
            Paragraph(
                f"<b>{col}:</b> n={st['count']}, mean={st['mean']}, median={st['median']}, "
                f"SD={st['std']}, IQR=[{st['q25']}, {st['q75']}], range=[{st['min']}, {st['max']}]",
                body,
            )
        )
    if eda["correlations"]:
        story.append(Paragraph("Pearson Correlations", h2))
        for c in eda["correlations"][:8]:
            story.append(
                Paragraph(
                    f"{c['var_a']} &harr; {c['var_b']}: r = {c['pearson_r']} (p = {c['p_value']})",
                    body,
                )
            )
    if chart_png:
        story.append(Spacer(1, 10))
        story.append(RLImage(BytesIO(chart_png), width=5.6 * inch, height=3.4 * inch))

    doc.build(story)
    return buf.getvalue()
