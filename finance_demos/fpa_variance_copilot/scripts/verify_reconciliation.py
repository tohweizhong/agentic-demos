# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Verify exact mathematical reconciliation across CSV files, Excel formulas, memos, and BigQuery."""

from __future__ import annotations

import argparse
import csv
import sys
import zlib
import re
from pathlib import Path

from docx import Document
from openpyxl import load_workbook

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "assets" / "data"
DOCS_DIR = ROOT_DIR / "assets" / "docs"
WORKBOOK_PATH = ROOT_DIR / "assets" / "workbooks" / "Cymbal_Q4_2026_FPA_Pack.xlsx"


def load_csv(name: str) -> list[dict[str, str]]:
    with (DATA_DIR / name).open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def extract_pdf_text(path: Path) -> str:
    """Extract plain text streams from uncompressed or Flate-compressed FPDF streams."""
    raw = path.read_bytes()
    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.DOTALL):
        stream_data = match.group(1)
        try:
            decoded = zlib.decompress(stream_data).decode("latin-1", errors="ignore")
        except zlib.error:
            decoded = stream_data.decode("latin-1", errors="ignore")
        chunks.append(decoded)
    return "\n".join(chunks)


def verify_local() -> dict[str, int]:
    """Run all local reconciliation checks and return expected row counts."""
    gl = load_csv("gl_actuals_budget.csv")
    rev = load_csv("revenue_drivers.csv")
    opex = load_csv("opex_vendors.csv")
    scen = load_csv("scenario_inputs.csv")

    assert len(gl) == 24 * 4 * 7, f"Expected 672 GL rows, found {len(gl)}"
    assert len(rev) == 24 * 4, f"Expected 96 revenue_drivers rows, found {len(rev)}"
    assert len(scen) == 4, f"Expected 4 scenario rows, found {len(scen)}"

    # 1. Verify Net Interest Income in GL matches avg_earning_assets * nim_bps / 10000 / 12.
    rev_index = {(r["month"], r["business_unit"]): r for r in rev}
    for row in gl:
        if row["account_name"] == "Net Interest Income":
            drv = rev_index[(row["month"], row["business_unit"])]
            exp_act = round(
                float(drv["avg_earning_assets_usd"]) * (float(drv["nim_bps_actual"]) / 10_000.0) / 12.0,
                2,
            )
            exp_bud = round(
                float(drv["avg_earning_assets_usd"]) * (float(drv["nim_bps_budget"]) / 10_000.0) / 12.0,
                2,
            )
            assert abs(float(row["actual_usd"]) - exp_act) == 0.0, f"NII actual mismatch: {row}"
            assert abs(float(row["budget_usd"]) - exp_bud) == 0.0, f"NII budget mismatch: {row}"

    # 2. Verify every GL OPEX row equals the exact sum of its vendor rows in opex_vendors.csv.
    vendor_sums: dict[tuple[str, str, str], list[float]] = {}
    for v in opex:
        k = (v["month"], v["business_unit"], v["account_name"])
        if k not in vendor_sums:
            vendor_sums[k] = [0.0, 0.0]
        vendor_sums[k][0] = round(vendor_sums[k][0] + float(v["actual_usd"]), 2)
        vendor_sums[k][1] = round(vendor_sums[k][1] + float(v["budget_usd"]), 2)

    for row in gl:
        if row["account_type"] == "OPEX":
            k = (row["month"], row["business_unit"], row["account_name"])
            v_act, v_bud = vendor_sums[k]
            assert abs(float(row["actual_usd"]) - v_act) == 0.0, f"Opex actual mismatch for {k}"
            assert abs(float(row["budget_usd"]) - v_bud) == 0.0, f"Opex budget mismatch for {k}"

    # 3. Verify Excel workbook contains live formulas and matches GL Q4 2026 totals to 0.00.
    wb = load_workbook(WORKBOOK_PATH, data_only=False)
    assert set(wb.sheetnames) == {"Summary P&L", "BU Variance", "Scenario Inputs"}

    ws_sum = wb["Summary P&L"]
    for row_idx in range(4, 8):
        for col_idx in (2, 3, 6, 7):
            val = str(ws_sum.cell(row=row_idx, column=col_idx).value)
            assert val.startswith("=SUMIFS("), f"Expected live SUMIFS formula at R{row_idx}C{col_idx}: {val}"
    assert str(ws_sum["B8"].value) == "=SUM(B4:B7)"
    assert str(ws_sum["F8"].value) == "=SUM(F4:F7)"

    ws_bu = wb["BU Variance"]
    excel_q4: dict[tuple[str, str, str], tuple[float, float]] = {}
    for row_idx in range(4, ws_bu.max_row + 1):
        bu = ws_bu.cell(row=row_idx, column=1).value
        acct_type = ws_bu.cell(row=row_idx, column=2).value
        acct = ws_bu.cell(row=row_idx, column=3).value
        act = float(ws_bu.cell(row=row_idx, column=4).value)
        bud = float(ws_bu.cell(row=row_idx, column=5).value)
        f_var = str(ws_bu.cell(row=row_idx, column=6).value)
        assert f_var.startswith("=D"), f"Expected live variance formula at BU Variance row {row_idx}"
        excel_q4[(bu, acct_type, acct)] = (act, bud)

    gl_q4: dict[tuple[str, str, str], list[float]] = {}
    for r in gl:
        if r["quarter"] != "Q4 2026":
            continue
        k = (r["business_unit"], r["account_type"], r["account_name"])
        gl_q4.setdefault(k, [0.0, 0.0])
        gl_q4[k][0] = round(gl_q4[k][0] + float(r["actual_usd"]), 2)
        gl_q4[k][1] = round(gl_q4[k][1] + float(r["budget_usd"]), 2)

    assert set(gl_q4.keys()) == set(excel_q4.keys()), "BU Variance keys do not match GL Q4 2026"
    for k, (g_act, g_bud) in gl_q4.items():
        e_act, e_bud = excel_q4[k]
        assert abs(g_act - e_act) == 0.0, f"Excel actual mismatch for {k}: {g_act} vs {e_act}"
        assert abs(g_bud - e_bud) == 0.0, f"Excel budget mismatch for {k}: {g_bud} vs {e_bud}"

    # Verify Scenario Inputs tab uses live sensitivity formulas.
    ws_sc = wb["Scenario Inputs"]
    for row_idx in range(6, 10):
        assert str(ws_sc.cell(row=row_idx, column=4).value) == f"=B{row_idx}*($B$3/10000)"

    # 4. Verify Q4 2026 Commercial Banking Opex Memo PDF contains exact reconciled totals.
    comm_act = round(
        sum(float(r["actual_usd"]) for r in gl if r["quarter"] == "Q4 2026" and r["business_unit"] == "Commercial Banking" and r["account_type"] == "OPEX"),
        2,
    )
    comm_bud = round(
        sum(float(r["budget_usd"]) for r in gl if r["quarter"] == "Q4 2026" and r["business_unit"] == "Commercial Banking" and r["account_type"] == "OPEX"),
        2,
    )
    comm_var = round(comm_act - comm_bud, 2)
    pdf_text = extract_pdf_text(DOCS_DIR / "Q4_2026_Commercial_Banking_Opex_Memo.pdf")
    for token in (f"{comm_act:,.2f}", f"{comm_bud:,.2f}", f"{comm_var:,.2f}", "1,050,000.00", "580,000.00", "420,000.00"):
        assert token in pdf_text, f"Expected figure {token} in Q4_2026_Commercial_Banking_Opex_Memo.pdf"

    # 5. Verify both policy conflicts exist in Q1_2027_Forecast_Draft_Memo.docx and match policy/schedule docs.
    draft_text = "\n".join(p.text for p in Document(DOCS_DIR / "Q1_2027_Forecast_Draft_Memo.docx").paragraphs)
    assert "21,700,000.00" in draft_text, "Missing Commercial Banking cap breach in Q1 draft memo"
    assert "USD 350" in draft_text, "Missing Savings Plus USD 350 mismatch in Q1 draft memo"
    assert "Thanksgiving" in draft_text, "Missing expired Thanksgiving promo conflict in Q1 draft memo"
    assert (DOCS_DIR / "Cymbal Fee Schedule.docx").exists(), "Missing Cymbal Fee Schedule.docx in assets/docs/"

    print("LOCAL RECONCILIATION PASSED (0.00 delta):")
    print(f"  GL rows: {len(gl)} | Revenue drivers: {len(rev)} | Opex vendors: {len(opex)} | Scenarios: {len(scen)}")
    print(f"  Q4 2026 Commercial Opex: Actual USD {comm_act:,.2f} | Budget USD {comm_bud:,.2f} | Var USD {comm_var:,.2f}")
    return {
        "gl_actuals_budget": len(gl),
        "revenue_drivers": len(rev),
        "opex_vendors": len(opex),
        "scenario_inputs": len(scen),
    }


def verify_bigquery(project_id: str, dataset_id: str, expected_counts: dict[str, int]) -> None:
    """Verify BigQuery row counts and Q4 2026 totals match local CSV files exactly."""
    from google.cloud import bigquery

    client = bigquery.Client(project=project_id)
    for table, expected_count in expected_counts.items():
        q = f"SELECT COUNT(*) AS cnt FROM `{project_id}.{dataset_id}.{table}`"
        cnt = list(client.query(q).result())[0]["cnt"]
        assert cnt == expected_count, f"BQ table {table}: expected {expected_count} rows, found {cnt}"

    gl = load_csv("gl_actuals_budget.csv")
    local_q4_rev = round(
        sum(float(r["actual_usd"]) for r in gl if r["quarter"] == "Q4 2026" and r["account_type"] == "REVENUE"),
        2,
    )
    local_q4_opex = round(
        sum(float(r["actual_usd"]) for r in gl if r["quarter"] == "Q4 2026" and r["account_type"] == "OPEX"),
        2,
    )
    q_tot = f"""
        SELECT
          account_type,
          ROUND(SUM(actual_usd), 2) AS total_actual
        FROM `{project_id}.{dataset_id}.gl_actuals_budget`
        WHERE quarter = 'Q4 2026'
        GROUP BY account_type
    """
    bq_totals = {row["account_type"]: float(row["total_actual"]) for row in client.query(q_tot).result()}
    assert abs(bq_totals["REVENUE"] - local_q4_rev) == 0.0, f"BQ Q4 revenue mismatch: {bq_totals['REVENUE']} vs {local_q4_rev}"
    assert abs(bq_totals["OPEX"] - local_q4_opex) == 0.0, f"BQ Q4 opex mismatch: {bq_totals['OPEX']} vs {local_q4_opex}"
    print(
        f"BIGQUERY RECONCILIATION PASSED ({project_id}.{dataset_id}): "
        f"Q4 Rev USD {bq_totals['REVENUE']:,.2f} | Q4 Opex USD {bq_totals['OPEX']:,.2f}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify local and BigQuery FP&A reconciliation.")
    parser.add_argument("--project", help="Optional GCP project ID for BigQuery verification.")
    parser.add_argument("--dataset", default="cymbal_fpa_2026", help="BigQuery dataset ID.")
    args = parser.parse_args()

    counts = verify_local()
    if args.project:
        verify_bigquery(args.project, args.dataset, counts)


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"RECONCILIATION FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
