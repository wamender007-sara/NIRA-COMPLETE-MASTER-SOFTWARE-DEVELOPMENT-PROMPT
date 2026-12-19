"""Module C — Excel Studio Engine (openpyxl + pandas + formula evaluator + charts)."""

from __future__ import annotations

import csv
import math
import re
from io import BytesIO, StringIO
from typing import Any

import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference, ScatterChart, Series
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import column_index_from_string, get_column_letter


def _col_row_from_ref(ref: str) -> tuple[int, int]:
    m = re.match(r"^\$?([A-Za-z]+)\$?(\d+)$", ref.strip())
    if not m:
        raise ValueError(f"Invalid cell reference: {ref}")
    return int(m.group(2)), column_index_from_string(m.group(1).upper())


def _extract_range_values(grid: list[list[Any]], start_ref: str, end_ref: str) -> list[float]:
    r1, c1 = _col_row_from_ref(start_ref)
    r2, c2 = _col_row_from_ref(end_ref)
    vals: list[float] = []
    for r in range(min(r1, r2) - 1, max(r1, r2)):
        for c in range(min(c1, c2) - 1, max(c1, c2)):
            if 0 <= r < len(grid) and 0 <= c < len(grid[r]):
                v = grid[r][c]
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals.append(float(v))
                elif isinstance(v, str):
                    try:
                        vals.append(float(v))
                    except ValueError:
                        pass
    return vals


def evaluate_grid_formulas(grid: list[list[Any]]) -> list[list[Any]]:
    """
    Evaluate common spreadsheet formulas (=SUM, =AVERAGE, =MIN, =MAX, =COUNT, =STDEV, =MEDIAN)
    for live UI preview while preserving exact formula strings in the XLSX file.
    """
    evaluated = [list(row) for row in grid]
    func_re = re.compile(
        r"^=\s*(SUM|AVERAGE|AVG|MIN|MAX|COUNT|STDEV|STDEV\.S|MEDIAN)\s*\(\s*([A-Za-z]+\d+)\s*:\s*([A-Za-z]+\d+)\s*\)\s*$",
        re.IGNORECASE,
    )
    for r_i, row in enumerate(evaluated):
        for c_i, val in enumerate(row):
            if not isinstance(val, str) or not val.startswith("="):
                continue
            m = func_re.match(val)
            if not m:
                continue
            fn = m.group(1).upper()
            nums = _extract_range_values(grid, m.group(2), m.group(3))
            if not nums:
                evaluated[r_i][c_i] = 0
                continue
            if fn == "SUM":
                evaluated[r_i][c_i] = round(sum(nums), 6)
            elif fn in {"AVERAGE", "AVG"}:
                evaluated[r_i][c_i] = round(sum(nums) / len(nums), 6)
            elif fn == "MIN":
                evaluated[r_i][c_i] = min(nums)
            elif fn == "MAX":
                evaluated[r_i][c_i] = max(nums)
            elif fn == "COUNT":
                evaluated[r_i][c_i] = len(nums)
            elif fn == "MEDIAN":
                s = sorted(nums)
                mid = len(s) // 2
                evaluated[r_i][c_i] = s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
            elif fn in {"STDEV", "STDEV.S"}:
                if len(nums) < 2:
                    evaluated[r_i][c_i] = 0.0
                else:
                    mean = sum(nums) / len(nums)
                    var = sum((x - mean) ** 2 for x in nums) / (len(nums) - 1)
                    evaluated[r_i][c_i] = round(math.sqrt(var), 6)
    return evaluated


def build_workbook(
    sheets: list[dict[str, Any]],
    charts: list[dict[str, Any]] | None = None,
    conditional_rules: list[dict[str, Any]] | None = None,
) -> bytes:
    """
    Create an XLSX workbook with multiple sheets, formulas, header styling,
    conditional formatting, and embedded Excel charts.
    """
    wb = openpyxl.Workbook()
    # Remove default sheet after creating provided sheets
    default_ws = wb.active

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")

    if not sheets:
        sheets = [{"name": "Sheet1", "rows": [["Column A", "Column B"], [1, 2]]}]

    for sheet_spec in sheets:
        name = str(sheet_spec.get("name") or "Sheet1")[:31]
        ws = wb.create_sheet(title=name)
        rows = sheet_spec.get("rows") or []
        for r_idx, row in enumerate(rows, start=1):
            for c_idx, val in enumerate(row, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=val)
                if r_idx == 1 and sheet_spec.get("style_header", True):
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")

        # Auto-fit column widths
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                text = str(cell.value or "")
                if text.startswith("="):
                    text = "123456.78"
                max_len = max(max_len, len(text))
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 10), 42)

    if default_ws in wb.worksheets and len(wb.worksheets) > 1:
        wb.remove(default_ws)

    # Apply conditional formatting rules
    for rule in conditional_rules or []:
        sheet_name = rule.get("sheet") or wb.sheetnames[0]
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        cell_range = rule.get("range", "B2:B100")
        rule_type = rule.get("type", "color_scale")
        if rule_type == "greater_than":
            threshold = str(rule.get("threshold", "0"))
            fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
            ws.conditional_formatting.add(
                cell_range,
                CellIsRule(operator="greaterThan", formula=[threshold], fill=fill),
            )
        else:
            ws.conditional_formatting.add(
                cell_range,
                ColorScaleRule(
                    start_type="min",
                    start_color="FCA5A5",
                    mid_type="percentile",
                    mid_value=50,
                    mid_color="FEF08A",
                    end_type="max",
                    end_color="86EFAC",
                ),
            )

    # Add embedded charts
    for idx, ch in enumerate(charts or []):
        sheet_name = ch.get("sheet") or wb.sheetnames[0]
        if sheet_name not in wb.sheetnames:
            continue
        ws = wb[sheet_name]
        kind = ch.get("kind", "bar")
        title = ch.get("title", f"Chart {idx + 1}")
        min_col = int(ch.get("min_col", 2))
        max_col = int(ch.get("max_col", ws.max_column))
        min_row = int(ch.get("min_row", 1))
        max_row = int(ch.get("max_row", ws.max_row))
        cats_col = int(ch.get("cats_col", 1))

        if max_row < 2 or max_col < min_col:
            continue

        if kind == "line":
            chart = LineChart()
        elif kind == "scatter":
            chart = ScatterChart()
        else:
            chart = BarChart()

        chart.title = title
        chart.style = 10
        data_ref = Reference(ws, min_col=min_col, min_row=min_row, max_col=max_col, max_row=max_row)
        cats_ref = Reference(ws, min_col=cats_col, min_row=min_row + 1, max_row=max_row)

        if isinstance(chart, ScatterChart):
            xvalues = Reference(ws, min_col=cats_col, min_row=min_row + 1, max_row=max_row)
            for col_i in range(min_col, max_col + 1):
                yvalues = Reference(ws, min_col=col_i, min_row=min_row, max_row=max_row)
                series = Series(yvalues, xvalues, title_from_data=True)
                chart.series.append(series)
        else:
            chart.add_data(data_ref, titles_from_data=True)
            chart.set_categories(cats_ref)

        anchor = ch.get("anchor", f"G{2 + idx * 16}")
        ws.add_chart(chart, anchor)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def parse_workbook(xlsx_bytes: bytes) -> dict[str, Any]:
    """Parse an XLSX workbook into sheets with raw rows and evaluated formula previews."""
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=False)
    sheets = []
    for name in wb.sheetnames:
        ws = wb[name]
        rows = []
        for row in ws.iter_rows(values_only=True):
            rows.append([v if v is not None else "" for v in row])
        evaluated = evaluate_grid_formulas(rows)
        sheets.append(
            {
                "name": name,
                "rows": rows,
                "evaluated_rows": evaluated,
                "row_count": len(rows),
                "col_count": max((len(r) for r in rows), default=0),
            }
        )
    return {"sheets": sheets}


def clean_tabular_rows(rows: list[list[Any]], operations: list[str]) -> dict[str, Any]:
    """Clean tabular rows (deduplicate, trim whitespace, fill missing numeric values)."""
    if not rows:
        return {"rows": [], "summary": "Empty dataset."}
    headers = [str(h).strip() for h in rows[0]]
    df = pd.DataFrame(rows[1:], columns=headers)
    actions_taken: list[str] = []

    if "trim" in operations:
        for col in df.select_dtypes(include=["object", "string"]).columns:
            df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)
        actions_taken.append("Trimmed whitespace in text cells")

    if "deduplicate" in operations:
        before = len(df)
        df = df.drop_duplicates()
        actions_taken.append(f"Removed {before - len(df)} duplicate rows")

    if "drop_missing" in operations:
        before = len(df)
        df = df.replace("", pd.NA).dropna()
        actions_taken.append(f"Dropped {before - len(df)} rows with missing values")
    elif "fill_mean" in operations:
        df = df.replace("", pd.NA)
        for col in df.columns:
            numeric = pd.to_numeric(df[col], errors="coerce")
            if numeric.notna().sum() > 0:
                df[col] = numeric.fillna(round(float(numeric.mean()), 4))
        actions_taken.append("Imputed missing numeric cells with column means")

    cleaned_rows = [headers] + df.fillna("").values.tolist()
    return {"rows": cleaned_rows, "actions": actions_taken, "row_count": len(cleaned_rows)}


def csv_to_workbook(csv_bytes: bytes, sheet_name: str = "Data") -> bytes:
    """Convert CSV bytes to an XLSX workbook."""
    text = csv_bytes.decode("utf-8", errors="replace")
    reader = csv.reader(StringIO(text))
    rows: list[list[Any]] = []
    for row in reader:
        parsed_row: list[Any] = []
        for cell in row:
            c = cell.strip()
            try:
                if c != "" and "." not in c:
                    parsed_row.append(int(c))
                elif c != "":
                    parsed_row.append(float(c))
                else:
                    parsed_row.append("")
            except ValueError:
                parsed_row.append(c)
        rows.append(parsed_row)
    return build_workbook([{"name": sheet_name, "rows": rows}])


def workbook_to_csv(xlsx_bytes: bytes, sheet_name: str | None = None) -> bytes:
    """Export a sheet of an XLSX workbook as UTF-8 CSV."""
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=True)
    ws = wb[sheet_name] if sheet_name and sheet_name in wb.sheetnames else wb[wb.sheetnames[0]]
    out = StringIO()
    writer = csv.writer(out)
    for row in ws.iter_rows(values_only=True):
        writer.writerow(["" if v is None else v for v in row])
    return out.getvalue().encode("utf-8")


def explain_formula(formula: str) -> dict[str, str]:
    """Explain an Excel/research formula in plain academic language."""
    f = formula.strip()
    upper = f.upper()
    explanations = {
        "SUM(": "Adds all numeric values in the referenced range or arguments.",
        "AVERAGE(": "Computes the arithmetic mean of the numeric values in the referenced range.",
        "STDEV": "Computes the sample standard deviation measuring dispersion around the mean.",
        "MEDIAN(": "Finds the middle value separating the higher half from the lower half of the data.",
        "CORREL(": "Computes the Pearson correlation coefficient (-1 to +1) between two data arrays.",
        "IF(": "Evaluates a logical condition and returns one value if true and another if false.",
        "VLOOKUP(": "Searches the first column of a range and returns a corresponding value from another column.",
        "XLOOKUP(": "Searches a lookup array and returns the matching item from a return array.",
        "COUNTIF(": "Counts the number of cells within a range that satisfy a single criterion.",
    }
    matched = [desc for key, desc in explanations.items() if key in upper]
    return {
        "formula": f,
        "explanation": " ".join(matched)
        if matched
        else "Evaluates the spreadsheet expression using referenced cells and operators.",
    }
