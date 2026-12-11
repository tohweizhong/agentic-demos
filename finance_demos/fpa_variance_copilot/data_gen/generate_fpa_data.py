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

"""Generate reconciled synthetic FP&A datasets, memos, and Excel workbook for Cymbal Bank."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docx import Document
from docx.shared import Pt
from fpdf import FPDF
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "assets" / "data"
DOCS_DIR = ROOT_DIR / "assets" / "docs"
WORKBOOKS_DIR = ROOT_DIR / "assets" / "workbooks"

MONTHS = [
    f"{year}-{month:02d}"
    for year in (2025, 2026)
    for month in range(1, 13)
]

BUSINESS_UNITS = [
    "Retail Banking",
    "Commercial Banking",
    "Wealth Management",
    "Treasury",
]

REVENUE_ACCOUNTS = [
    "Net Interest Income",
    "Fee and Commission Income",
    "FX and Trading Income",
]

OPEX_ACCOUNTS = [
    "Staff and Compensation",
    "Technology and Cloud",
    "Compliance and Risk",
    "Vendor and Operations",
]

# Base monthly profiles (USD) per business unit for FY2025 baseline.
BU_BASELINES: dict[str, dict[str, float]] = {
    "Retail Banking": {
        "avg_earning_assets": 4_200_000_000.0,
        "nim_bps": 245.0,
        "loan_volume": 3_100_000_000.0,
        "deposit_volume": 4_850_000_000.0,
        "savings_plus_accounts": 42_000.0,
        "basic_checking_accounts": 55_000.0,
        "other_fee_income": 1_850_000.0,
        "fx_trading_income": 620_000.0,
        "staff_opex": 3_400_000.0,
        "tech_opex": 1_450_000.0,
        "compliance_opex": 520_000.0,
        "vendor_opex": 890_000.0,
    },
    "Commercial Banking": {
        "avg_earning_assets": 5_600_000_000.0,
        "nim_bps": 215.0,
        "loan_volume": 4_900_000_000.0,
        "deposit_volume": 3_700_000_000.0,
        "savings_plus_accounts": 0.0,
        "basic_checking_accounts": 0.0,
        "other_fee_income": 4_100_000.0,
        "fx_trading_income": 1_450_000.0,
        "staff_opex": 2_900_000.0,
        "tech_opex": 1_350_000.0,
        "compliance_opex": 640_000.0,
        "vendor_opex": 920_000.0,
    },
    "Wealth Management": {
        "avg_earning_assets": 1_800_000_000.0,
        "nim_bps": 175.0,
        "loan_volume": 1_250_000_000.0,
        "deposit_volume": 2_400_000_000.0,
        "savings_plus_accounts": 12_000.0,
        "basic_checking_accounts": 0.0,
        "other_fee_income": 5_900_000.0,
        "fx_trading_income": 1_180_000.0,
        "staff_opex": 2_600_000.0,
        "tech_opex": 880_000.0,
        "compliance_opex": 480_000.0,
        "vendor_opex": 610_000.0,
    },
    "Treasury": {
        "avg_earning_assets": 3_400_000_000.0,
        "nim_bps": 125.0,
        "loan_volume": 650_000_000.0,
        "deposit_volume": 1_900_000_000.0,
        "savings_plus_accounts": 0.0,
        "basic_checking_accounts": 0.0,
        "other_fee_income": 720_000.0,
        "fx_trading_income": 3_650_000.0,
        "staff_opex": 1_250_000.0,
        "tech_opex": 740_000.0,
        "compliance_opex": 310_000.0,
        "vendor_opex": 460_000.0,
    },
}

# Vendor splits for each opex account (proportions sum to 1.0).
VENDOR_SPLITS: dict[str, list[tuple[str, str, float]]] = {
    "Staff and Compensation": [
        ("Internal Payroll", "CC-101", 0.78),
        ("Performance Bonus Pool", "CC-102", 0.22),
    ],
    "Technology and Cloud": [
        ("CloudCore Systems", "CC-201", 0.55),
        ("Vertex Data Platform", "CC-202", 0.25),
        ("Core Banking Infra", "CC-203", 0.20),
    ],
    "Compliance and Risk": [
        ("Meridian Risk Advisory", "CC-301", 0.45),
        ("Regulatory Reporting Ops", "CC-302", 0.55),
    ],
    "Vendor and Operations": [
        ("Apex FinTech Vendor", "CC-401", 0.50),
        ("Global Clearing Network", "CC-402", 0.30),
        ("Facilities and Admin", "CC-403", 0.20),
    ],
}

# Deliberate Q4 2026 Commercial Banking opex overruns (USD per month in Oct, Nov, Dec 2026).
COMMERCIAL_Q4_OVERRUNS: dict[tuple[str, str], dict[str, float]] = {
    ("Technology and Cloud", "CloudCore Systems"): {
        "2026-10": 350_000.0,
        "2026-11": 350_000.0,
        "2026-12": 350_000.0,
    },  # Total Q4 = 1,050,000.00
    ("Vendor and Operations", "Apex FinTech Vendor"): {
        "2026-10": 180_000.0,
        "2026-11": 200_000.0,
        "2026-12": 200_000.0,
    },  # Total Q4 = 580,000.00
    ("Compliance and Risk", "Meridian Risk Advisory"): {
        "2026-10": 140_000.0,
        "2026-11": 140_000.0,
        "2026-12": 140_000.0,
    },  # Total Q4 = 420,000.00
}

# Approved quarterly opex caps (USD) documented in FY2026_Budget_Assumptions_and_Thresholds.docx.
QUARTERLY_OPEX_CAPS_USD: dict[str, dict[str, float]] = {
    "Retail Banking": {"Q4_2026": 21_000_000.0, "Q1_2027": 21_500_000.0},
    "Commercial Banking": {"Q4_2026": 19_500_000.0, "Q1_2027": 19_800_000.0},
    "Wealth Management": {"Q4_2026": 15_500_000.0, "Q1_2027": 15_800_000.0},
    "Treasury": {"Q4_2026": 9_300_000.0, "Q1_2027": 9_500_000.0},
}


@dataclass(frozen=True)
class Q4CommercialSummary:
    """Reconciled Q4 2026 Commercial Banking opex summary for memos and tests."""

    actual_opex: float
    budget_opex: float
    variance_usd: float
    variance_pct: float
    cloudcore_overrun: float
    apex_overrun: float
    meridian_overrun: float


def _quarter_of(month_str: str) -> str:
    year, month = month_str.split("-")
    q = (int(month) - 1) // 3 + 1
    return f"Q{q} {year}"


def _growth_factor(month_idx: int) -> float:
    """Deterministic gentle monthly growth from Jan 2025 (idx 0) to Dec 2026 (idx 23)."""
    return 1.0 + 0.004 * month_idx


def _seasonality(month_num: int) -> float:
    """Small seasonal curve peaking gently in Q4."""
    curve = {
        1: 0.98, 2: 0.99, 3: 1.00,
        4: 1.00, 5: 1.01, 6: 1.01,
        7: 1.00, 8: 1.00, 9: 1.01,
        10: 1.02, 11: 1.03, 12: 1.04,
    }
    return curve[month_num]


def generate_datasets() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Build all four reconciled FP&A tables in memory."""
    gl_rows: list[dict[str, Any]] = []
    rev_driver_rows: list[dict[str, Any]] = []
    opex_vendor_rows: list[dict[str, Any]] = []

    for month_idx, month_str in enumerate(MONTHS):
        year = int(month_str[:4])
        month_num = int(month_str[5:7])
        quarter = _quarter_of(month_str)
        is_q4_2026 = year == 2026 and month_num in (10, 11, 12)
        g = _growth_factor(month_idx)
        s = _seasonality(month_num)

        fx_budget = round(1.34 + 0.001 * (month_num - 6), 4)
        fx_actual = round(fx_budget + (0.015 if is_q4_2026 else 0.002 * ((month_idx % 3) - 1)), 4)

        for bu in BUSINESS_UNITS:
            base = BU_BASELINES[bu]
            avg_assets = round(base["avg_earning_assets"] * g, 2)
            nim_budget = round(base["nim_bps"], 2)

            # Controlled NIM variances: Treasury drops sharply in Q4 2026; Retail rises slightly.
            nim_delta = 0.0
            if is_q4_2026:
                if bu == "Retail Banking":
                    nim_delta = 5.0
                elif bu == "Commercial Banking":
                    nim_delta = -4.0
                elif bu == "Wealth Management":
                    nim_delta = 6.0
                elif bu == "Treasury":
                    nim_delta = -10.0
            else:
                nim_delta = float(((month_idx + len(bu)) % 5) - 2)

            nim_actual = round(nim_budget + nim_delta, 2)
            loan_vol = round(base["loan_volume"] * g, 2)
            deposit_vol = round(base["deposit_volume"] * g, 2)
            sp_accts = int(round(base["savings_plus_accounts"] * g))
            bc_accts = int(round(base["basic_checking_accounts"] * g))

            # Fee revenue ties directly to Cymbal Fee Schedule.docx:
            # Savings Plus = USD 300/yr (USD 200/yr during Nov 2025 Thanksgiving promo).
            # Basic Checking = USD 200/yr.
            sp_rate_annual = 200.0 if month_str == "2025-11" else 300.0
            bc_rate_annual = 200.0

            rev_driver_rows.append(
                {
                    "month": f"{month_str}-01",
                    "quarter": quarter,
                    "fiscal_year": year,
                    "business_unit": bu,
                    "avg_earning_assets_usd": avg_assets,
                    "nim_bps_budget": nim_budget,
                    "nim_bps_actual": nim_actual,
                    "loan_volume_usd": loan_vol,
                    "deposit_volume_usd": deposit_vol,
                    "savings_plus_accounts": sp_accts,
                    "basic_checking_accounts": bc_accts,
                    "savings_plus_annual_fee_usd": sp_rate_annual,
                    "basic_checking_annual_fee_usd": bc_rate_annual,
                    "fx_usd_sgd_budget": fx_budget,
                    "fx_usd_sgd_actual": fx_actual,
                }
            )

            # 1. Net Interest Income (exact formula from revenue_drivers).
            nii_budget = round(avg_assets * (nim_budget / 10_000.0) / 12.0, 2)
            nii_actual = round(avg_assets * (nim_actual / 10_000.0) / 12.0, 2)
            nii_forecast = round(nii_budget * 1.005, 2)

            # 2. Fee and Commission Income (exact schedule fees + business-unit fee base).
            schedule_fee_monthly = round(
                (sp_accts * sp_rate_annual + bc_accts * bc_rate_annual) / 12.0, 2
            )
            fee_budget = round(schedule_fee_monthly + base["other_fee_income"] * g * s, 2)
            fee_mult = 1.0
            if is_q4_2026:
                if bu == "Wealth Management":
                    fee_mult = 1.11  # Strong Q4 advisory inflows (>5% favorable BU variance).
                elif bu == "Retail Banking":
                    fee_mult = 1.025
                elif bu == "Commercial Banking":
                    fee_mult = 0.98
                elif bu == "Treasury":
                    fee_mult = 0.96
            else:
                fee_mult = 1.0 + 0.005 * (((month_idx + len(bu)) % 5) - 2)
            fee_actual = round(fee_budget * fee_mult, 2)
            fee_forecast = round(fee_budget * 1.01, 2)

            # 3. FX and Trading Income.
            fx_budget_inc = round(base["fx_trading_income"] * g * s, 2)
            fx_mult = 1.0
            if is_q4_2026:
                if bu == "Treasury":
                    fx_mult = 0.925  # Hedging cost + tighter spreads (drives Treasury >5% miss).
                elif bu == "Wealth Management":
                    fx_mult = 1.07
                elif bu == "Retail Banking":
                    fx_mult = 1.01
                elif bu == "Commercial Banking":
                    fx_mult = 0.985
            else:
                fx_mult = 1.0 + 0.006 * (((month_idx * 2 + len(bu)) % 5) - 2)
            fx_actual_inc = round(fx_budget_inc * fx_mult, 2)
            fx_forecast_inc = round(fx_budget_inc * 1.005, 2)

            rev_items = [
                ("Net Interest Income", nii_actual, nii_budget, nii_forecast),
                ("Fee and Commission Income", fee_actual, fee_budget, fee_forecast),
                ("FX and Trading Income", fx_actual_inc, fx_budget_inc, fx_forecast_inc),
            ]
            for acct, act, bud, fcst in rev_items:
                gl_rows.append(
                    {
                        "month": f"{month_str}-01",
                        "quarter": quarter,
                        "fiscal_year": year,
                        "business_unit": bu,
                        "account_type": "REVENUE",
                        "account_name": acct,
                        "actual_usd": act,
                        "budget_usd": bud,
                        "forecast_usd": fcst,
                        "variance_usd": round(act - bud, 2),
                        "variance_pct": round(((act - bud) / bud) * 100.0, 2) if bud else 0.0,
                    }
                )

            # 4. Opex Accounts (built bottom-up from opex_vendors so sums match to 0.00).
            opex_bases = {
                "Staff and Compensation": base["staff_opex"],
                "Technology and Cloud": base["tech_opex"],
                "Compliance and Risk": base["compliance_opex"],
                "Vendor and Operations": base["vendor_opex"],
            }
            for acct, base_amt in opex_bases.items():
                acct_budget_target = round(base_amt * g * (1.0 + 0.01 * (s - 1.0)), 2)
                splits = VENDOR_SPLITS[acct]

                acct_budget_sum = 0.0
                acct_actual_sum = 0.0
                acct_forecast_sum = 0.0

                for idx_v, (vendor, cost_center, share) in enumerate(splits):
                    v_budget = round(acct_budget_target * share, 2)

                    # Gentle baseline drift outside Q4 2026 Commercial Banking.
                    if is_q4_2026:
                        if bu == "Retail Banking":
                            v_actual = round(v_budget * 1.014, 2)
                        elif bu == "Wealth Management":
                            v_actual = round(v_budget * 1.024, 2)
                        elif bu == "Treasury":
                            v_actual = round(v_budget * 0.991, 2)
                        elif bu == "Commercial Banking":
                            overrun = COMMERCIAL_Q4_OVERRUNS.get((acct, vendor), {}).get(
                                month_str, 0.0
                            )
                            v_actual = round(v_budget + overrun, 2)
                        else:
                            v_actual = v_budget
                    else:
                        drift = 1.0 + 0.004 * (((month_idx + idx_v + len(bu)) % 5) - 2)
                        v_actual = round(v_budget * drift, 2)

                    v_forecast = round(v_budget * 1.005, 2)
                    note = "Within budget tolerance"
                    if bu == "Commercial Banking" and (acct, vendor) in COMMERCIAL_Q4_OVERRUNS and is_q4_2026:
                        if vendor == "CloudCore Systems":
                            note = "Dual-run mainframe and cloud database migration overlap"
                        elif vendor == "Apex FinTech Vendor":
                            note = "Unplanned 14 percent trade finance renewal uplift and rush SLA"
                        elif vendor == "Meridian Risk Advisory":
                            note = "Q4 CAT and AML regulatory audit contractor surge"

                    opex_vendor_rows.append(
                        {
                            "month": f"{month_str}-01",
                            "quarter": quarter,
                            "fiscal_year": year,
                            "business_unit": bu,
                            "cost_center": cost_center,
                            "account_name": acct,
                            "vendor_name": vendor,
                            "actual_usd": v_actual,
                            "budget_usd": v_budget,
                            "forecast_usd": v_forecast,
                            "variance_usd": round(v_actual - v_budget, 2),
                            "variance_note": note,
                        }
                    )
                    acct_budget_sum = round(acct_budget_sum + v_budget, 2)
                    acct_actual_sum = round(acct_actual_sum + v_actual, 2)
                    acct_forecast_sum = round(acct_forecast_sum + v_forecast, 2)

                gl_rows.append(
                    {
                        "month": f"{month_str}-01",
                        "quarter": quarter,
                        "fiscal_year": year,
                        "business_unit": bu,
                        "account_type": "OPEX",
                        "account_name": acct,
                        "actual_usd": acct_actual_sum,
                        "budget_usd": acct_budget_sum,
                        "forecast_usd": acct_forecast_sum,
                        "variance_usd": round(acct_actual_sum - acct_budget_sum, 2),
                        "variance_pct": round(
                            ((acct_actual_sum - acct_budget_sum) / acct_budget_sum) * 100.0, 2
                        )
                        if acct_budget_sum
                        else 0.0,
                    }
                )

    # Scenario inputs table anchored on Q4 2026 annualized baseline earning assets.
    scenario_rows = [
        {
            "scenario_id": "BASE_2027",
            "scenario_name": "FY2027 Base Case",
            "nim_shock_bps": 0.0,
            "volume_shock_pct": 3.0,
            "opex_shock_pct": 2.0,
            "fx_usd_sgd_shock_pct": 0.0,
            "description": "Approved FY2027 baseline with steady rates and 3 percent earning-asset growth.",
        },
        {
            "scenario_id": "NIM_SHOCK_MINUS_50BPS",
            "scenario_name": "Rate Cut Shock (-50 bps NIM)",
            "nim_shock_bps": -50.0,
            "volume_shock_pct": 0.0,
            "opex_shock_pct": 0.0,
            "fx_usd_sgd_shock_pct": 0.0,
            "description": "Parallel 50 bps compression in net interest margin across all business units.",
        },
        {
            "scenario_id": "VOLUME_UPSIDE_PLUS_8PCT",
            "scenario_name": "Loan Growth Upside (+8 pct Volume)",
            "nim_shock_bps": 0.0,
            "volume_shock_pct": 8.0,
            "opex_shock_pct": 3.0,
            "fx_usd_sgd_shock_pct": 0.0,
            "description": "Higher regional loan demand with modest variable opex expansion.",
        },
        {
            "scenario_id": "FX_SHOCK_SGD_PLUS_5PCT",
            "scenario_name": "SGD Appreciation Shock (+5 pct)",
            "nim_shock_bps": -15.0,
            "volume_shock_pct": -2.0,
            "opex_shock_pct": 1.5,
            "fx_usd_sgd_shock_pct": 5.0,
            "description": "Stronger SGD raises local-currency opex and compresses regional spreads.",
        },
    ]

    return gl_rows, rev_driver_rows, opex_vendor_rows, scenario_rows


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write list of dicts to CSV with deterministic field order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def compute_q4_commercial_summary(
    gl_rows: list[dict[str, Any]], opex_vendor_rows: list[dict[str, Any]]
) -> Q4CommercialSummary:
    """Compute exact Q4 2026 Commercial Banking opex totals for memos."""
    q4_comm_gl = [
        r for r in gl_rows
        if r["quarter"] == "Q4 2026"
        and r["business_unit"] == "Commercial Banking"
        and r["account_type"] == "OPEX"
    ]
    actual = round(sum(r["actual_usd"] for r in q4_comm_gl), 2)
    budget = round(sum(r["budget_usd"] for r in q4_comm_gl), 2)
    var_usd = round(actual - budget, 2)
    var_pct = round((var_usd / budget) * 100.0, 2)

    def _vendor_var(vendor: str) -> float:
        return round(
            sum(
                r["variance_usd"]
                for r in opex_vendor_rows
                if r["quarter"] == "Q4 2026"
                and r["business_unit"] == "Commercial Banking"
                and r["vendor_name"] == vendor
            ),
            2,
        )

    return Q4CommercialSummary(
        actual_opex=actual,
        budget_opex=budget,
        variance_usd=var_usd,
        variance_pct=var_pct,
        cloudcore_overrun=_vendor_var("CloudCore Systems"),
        apex_overrun=_vendor_var("Apex FinTech Vendor"),
        meridian_overrun=_vendor_var("Meridian Risk Advisory"),
    )


def generate_budget_policy_docx(path: Path) -> None:
    """Create FY2026_Budget_Assumptions_and_Thresholds.docx."""
    doc = Document()
    doc.add_heading("Cymbal Bank FY2026 Budget Assumptions and Thresholds", level=0)
    doc.add_paragraph("Document ID: FPA-POL-2026-01 | Owner: Group FP&A | Status: Approved by CFO")

    doc.add_heading("1. Variance Materiality Thresholds", level=1)
    doc.add_paragraph(
        "Every business unit must submit written CFO variance commentary when any quarterly "
        "revenue or operating expense (opex) variance exceeds 5.0 percent OR exceeds USD 500,000 "
        "against approved budget."
    )
    doc.add_paragraph(
        "Unfavorable opex variances above USD 1,000,000 require a formal remediation plan with "
        "named cost-center owners and target closure dates."
    )

    doc.add_heading("2. Approved Quarterly Opex Caps", level=1)
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    hdr[0].text = "Business Unit"
    hdr[1].text = "Q4 2026 Opex Cap (USD)"
    hdr[2].text = "Q1 2027 Opex Cap (USD)"
    for bu, caps in QUARTERLY_OPEX_CAPS_USD.items():
        row = table.add_row().cells
        row[0].text = bu
        row[1].text = f"USD {caps['Q4_2026']:,.2f}"
        row[2].text = f"USD {caps['Q1_2027']:,.2f}"

    doc.add_paragraph(
        "Any quarterly forecast that exceeds the approved opex cap requires written CFO exception "
        "approval before submission to the Board Finance Committee."
    )

    doc.add_heading("3. Pricing and Fee Governance", level=1)
    doc.add_paragraph(
        "All Retail Banking fee forecasts must match the published rates in Cymbal Fee Schedule.docx "
        "(Savings Plus standard annual fee USD 300; Basic Checking standard annual fee USD 200). "
        "Promotional rates apply only within the exact approved dates in Cymbal Fee Schedule.docx "
        "(Savings Plus Thanksgiving promotion USD 200 ended on 11/30/2025)."
    )

    doc.add_heading("4. Macro and Rate Baseline Assumptions", level=1)
    doc.add_paragraph(
        "Baseline USD/SGD exchange rate for FY2026 is 1.34. Rate sensitivity models must evaluate "
        "a standard minus 50 bps parallel net interest margin (NIM) stress test every quarter."
    )
    doc.save(path)


def generate_fee_schedule_docx(path: Path) -> None:
    """Create Cymbal Fee Schedule.docx with standard and promotional account rates."""
    doc = Document()
    doc.add_heading("Cymbal Bank Fee Schedule", level=0)
    doc.add_paragraph(
        "Document ID: FPA-FEE-2026-01 | Owner: Retail Banking Product Governance | "
        "Currency: USD (Annual Account Fee)"
    )

    doc.add_heading("Standard Rates", level=1)
    std_table = doc.add_table(rows=1, cols=2)
    std_table.style = "Table Grid"
    std_hdr = std_table.rows[0].cells
    std_hdr[0].text = "Product"
    std_hdr[1].text = "Price"
    for product, price in (
        ("Savings Plus", "$300"),
        ("Basic Checking", "$200"),
    ):
        row = std_table.add_row().cells
        row[0].text = product
        row[1].text = price

    doc.add_heading("Promotional Rates", level=1)
    promo_table = doc.add_table(rows=1, cols=5)
    promo_table.style = "Table Grid"
    promo_hdr = promo_table.rows[0].cells
    promo_hdr[0].text = "Product"
    promo_hdr[1].text = "Promotion"
    promo_hdr[2].text = "Price"
    promo_hdr[3].text = "Start Date"
    promo_hdr[4].text = "End Date"
    promo_row = promo_table.add_row().cells
    promo_row[0].text = "Savings Plus"
    promo_row[1].text = "Thanksgiving"
    promo_row[2].text = "$200"
    promo_row[3].text = "11/1/2025"
    promo_row[4].text = "11/30/2025"

    doc.add_paragraph(
        "Promotional rates apply only between the listed Start Date and End Date. "
        "Standard annual rates apply outside approved promotional windows."
    )
    doc.save(path)


def generate_q4_opex_memo_pdf(path: Path, summary: Q4CommercialSummary) -> None:
    """Create Q4_2026_Commercial_Banking_Opex_Memo.pdf with exact reconciled figures."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, "Cymbal Bank - Internal FP&A Variance Memo", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        6,
        "Document ID: FPA-MEMO-2026-Q4-CB | Date: 15 Jan 2027 | From: Commercial Banking Finance",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Executive Summary: Q4 2026 Commercial Banking Opex Overrun", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        6,
        f"Commercial Banking recorded Q4 2026 actual operating expenses of USD {summary.actual_opex:,.2f} "
        f"against an approved budget of USD {summary.budget_opex:,.2f}. "
        f"The unfavorable variance is USD {summary.variance_usd:,.2f} (+{summary.variance_pct:.2f}%). "
        f"This variance breaches both the 5.0% materiality threshold and the USD 19,500,000.00 Q4 2026 "
        f"quarterly opex cap in FY2026_Budget_Assumptions_and_Thresholds.docx.",
    )
    pdf.ln(3)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Reconciled Root-Cause Breakdown", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    drivers = [
        (
            f"1) CloudCore Systems (Cost Center CC-201, Technology and Cloud): "
            f"+USD {summary.cloudcore_overrun:,.2f} overrun across Oct-Dec 2026 (USD 350,000.00 per month). "
            "Cause: A three-month delay in decommissioning the legacy commercial loan mainframe forced "
            "dual-run cloud database licensing."
        ),
        (
            f"2) Apex FinTech Vendor (Cost Center CC-401, Vendor and Operations): "
            f"+USD {summary.apex_overrun:,.2f} overrun across Oct-Dec 2026 (USD 180,000.00 in Oct; "
            "USD 200,000.00 in Nov and Dec). Cause: Unplanned 14% annual renewal uplift on the trade "
            "finance settlement platform plus emergency SLA expansion."
        ),
        (
            f"3) Meridian Risk Advisory (Cost Center CC-301, Compliance and Risk): "
            f"+USD {summary.meridian_overrun:,.2f} overrun across Oct-Dec 2026 (USD 140,000.00 per month). "
            "Cause: External contractor surge to complete Q4 CAT reporting and AML remediation milestones."
        ),
    ]
    for item in drivers:
        pdf.multi_cell(0, 6, item)
        pdf.ln(2)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "3. Remediation Actions and Owners", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        6,
        "- CTO Office (CC-201): Complete legacy mainframe cutover by 28 Feb 2027 to retire USD 350,000/month dual-run cost.\n"
        "- Procurement Lead (CC-401): Renegotiate Apex FinTech multi-year tier pricing before 31 Mar 2027.\n"
        "- Chief Compliance Officer (CC-301): Roll off Meridian external contractors after Q1 audit sign-off.",
    )
    pdf.output(str(path))


def generate_q1_forecast_draft_docx(path: Path) -> None:
    """Create Q1_2027_Forecast_Draft_Memo.docx containing two deliberate policy conflicts."""
    doc = Document()
    doc.add_heading("Cymbal Bank Q1 2027 Forecast Draft Memo", level=0)
    doc.add_paragraph("Document ID: FPA-FCST-2027-Q1-DRAFT | Owner: Regional FP&A | Status: Pending Audit")

    doc.add_heading("1. Commercial Banking Q1 2027 Opex Proposal", level=1)
    doc.add_paragraph(
        "Commercial Banking proposes a Q1 2027 operating expense forecast of USD 21,700,000.00 "
        "to extend dual-run CloudCore migration licensing and retain Meridian Risk Advisory through March 2027. "
        "No CFO exception waiver has been requested or signed for this submission."
    )

    doc.add_heading("2. Retail Banking Q1 2027 Fee Revenue Assumptions", level=1)
    doc.add_paragraph(
        "Retail Banking projects Q1 2027 fee income growth using an assumed Savings Plus standard annual "
        "fee of USD 350 per account across 46,000 accounts. "
        "The draft also assumes the USD 200 Savings Plus Thanksgiving promotional rate remains active "
        "for new acquisitions throughout Q1 2027 (January to March 2027)."
    )

    doc.add_heading("3. Treasury and Wealth Management Outlook", level=1)
    doc.add_paragraph(
        "Wealth Management maintains its Q1 2027 opex plan at USD 15,300,000.00 (within the USD 15,800,000.00 cap). "
        "Treasury projects Q1 2027 opex at USD 9,100,000.00 (within the USD 9,500,000.00 cap) and requests a "
        "minus 50 bps NIM stress simulation before Board sign-off."
    )
    doc.save(path)


def generate_style_guide_md(path: Path) -> None:
    """Create CFO_Board_Pack_Style_Guide.md."""
    content = """# Cymbal Bank CFO Board Pack Style Guide

## Required Sections for Every CFO Variance Brief

1. **Executive Summary:** State total actuals, budget, dollar variance, and percentage variance first.
2. **Material Variances Table:** List every business unit variance above 5.0 percent or USD 500,000.
3. **Root-Cause Commentary:** Cite exact vendor names, cost centers, and internal memo document IDs.
4. **Policy and Cap Compliance:** State any breach of quarterly opex caps or `Cymbal Fee Schedule.docx` rates.
5. **Scenario Sensitivity:** Present exact dollar impact of a minus 50 bps NIM shock by business unit.
6. **Action Plan:** Include owner, cost center, target date, and expected monthly savings for every action.

## Formatting Rules

- Write all currency figures in USD with comma separators (for example `USD 2,050,000.00`).
- Write all percentages with two decimal places (for example `+11.05%`).
- Mark unfavorable variances clearly as `(Unfavorable)` and favorable variances as `(Favorable)`.
"""
    path.write_text(content, encoding="utf-8")


def generate_excel_workbook(
    path: Path,
    gl_rows: list[dict[str, Any]],
    rev_driver_rows: list[dict[str, Any]],
) -> None:
    """Generate Cymbal_Q4_2026_FPA_Pack.xlsx with live Excel formulas reconciling to CSVs."""
    wb = Workbook()

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    bold_font = Font(bold=True)
    currency_fmt = "#,##0.00"
    pct_fmt = "0.00%"

    # Tab 1: Summary P&L (computed by live Excel formulas from BU Variance tab!)
    ws_sum = wb.active
    ws_sum.title = "Summary P&L"
    ws_sum["A1"] = "Cymbal Bank - Q4 2026 FP&A Summary P&L (USD)"
    ws_sum["A1"].font = Font(size=13, bold=True)

    sum_headers = [
        "Business Unit",
        "Revenue Actual",
        "Revenue Budget",
        "Revenue Var ($)",
        "Revenue Var (%)",
        "Opex Actual",
        "Opex Budget",
        "Opex Var ($)",
        "Opex Var (%)",
        "Net Operating Income Actual",
        "Net Operating Income Budget",
    ]
    for col_idx, title in enumerate(sum_headers, start=1):
        cell = ws_sum.cell(row=3, column=col_idx, value=title)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    # Tab 2: BU Variance (exact Q4 2026 BU x Account sums from gl_rows)
    ws_bu = wb.create_sheet("BU Variance")
    ws_bu["A1"] = "Cymbal Bank - Q4 2026 Business Unit x Account Variance (USD)"
    ws_bu["A1"].font = Font(size=13, bold=True)
    bu_headers = [
        "Business Unit",
        "Account Type",
        "Account Name",
        "Q4 2026 Actual",
        "Q4 2026 Budget",
        "Variance ($)",
        "Variance (%)",
    ]
    for col_idx, title in enumerate(bu_headers, start=1):
        cell = ws_bu.cell(row=3, column=col_idx, value=title)
        cell.fill = header_fill
        cell.font = header_font

    q4_agg: dict[tuple[str, str, str], list[float]] = {}
    for r in gl_rows:
        if r["quarter"] != "Q4 2026":
            continue
        key = (r["business_unit"], r["account_type"], r["account_name"])
        if key not in q4_agg:
            q4_agg[key] = [0.0, 0.0]
        q4_agg[key][0] = round(q4_agg[key][0] + r["actual_usd"], 2)
        q4_agg[key][1] = round(q4_agg[key][1] + r["budget_usd"], 2)

    bu_row = 4
    for bu in BUSINESS_UNITS:
        for acct_type, accts in (("REVENUE", REVENUE_ACCOUNTS), ("OPEX", OPEX_ACCOUNTS)):
            for acct in accts:
                act, bud = q4_agg[(bu, acct_type, acct)]
                ws_bu.cell(row=bu_row, column=1, value=bu)
                ws_bu.cell(row=bu_row, column=2, value=acct_type)
                ws_bu.cell(row=bu_row, column=3, value=acct)
                c_act = ws_bu.cell(row=bu_row, column=4, value=act)
                c_bud = ws_bu.cell(row=bu_row, column=5, value=bud)
                c_var = ws_bu.cell(row=bu_row, column=6, value=f"=D{bu_row}-E{bu_row}")
                c_pct = ws_bu.cell(row=bu_row, column=7, value=f"=IF(E{bu_row}=0,0,F{bu_row}/E{bu_row})")
                c_act.number_format = currency_fmt
                c_bud.number_format = currency_fmt
                c_var.number_format = currency_fmt
                c_pct.number_format = pct_fmt
                bu_row += 1

    last_bu_row = bu_row - 1

    # Populate Summary P&L with live SUMIFS formulas referencing BU Variance!
    for idx, bu in enumerate(BUSINESS_UNITS, start=4):
        ws_sum.cell(row=idx, column=1, value=bu)
        ws_sum.cell(
            row=idx,
            column=2,
            value=f"=SUMIFS('BU Variance'!$D$4:$D${last_bu_row},'BU Variance'!$A$4:$A${last_bu_row},A{idx},'BU Variance'!$B$4:$B${last_bu_row},\"REVENUE\")",
        ).number_format = currency_fmt
        ws_sum.cell(
            row=idx,
            column=3,
            value=f"=SUMIFS('BU Variance'!$E$4:$E${last_bu_row},'BU Variance'!$A$4:$A${last_bu_row},A{idx},'BU Variance'!$B$4:$B${last_bu_row},\"REVENUE\")",
        ).number_format = currency_fmt
        ws_sum.cell(row=idx, column=4, value=f"=B{idx}-C{idx}").number_format = currency_fmt
        ws_sum.cell(row=idx, column=5, value=f"=IF(C{idx}=0,0,D{idx}/C{idx})").number_format = pct_fmt
        ws_sum.cell(
            row=idx,
            column=6,
            value=f"=SUMIFS('BU Variance'!$D$4:$D${last_bu_row},'BU Variance'!$A$4:$A${last_bu_row},A{idx},'BU Variance'!$B$4:$B${last_bu_row},\"OPEX\")",
        ).number_format = currency_fmt
        ws_sum.cell(
            row=idx,
            column=7,
            value=f"=SUMIFS('BU Variance'!$E$4:$E${last_bu_row},'BU Variance'!$A$4:$A${last_bu_row},A{idx},'BU Variance'!$B$4:$B${last_bu_row},\"OPEX\")",
        ).number_format = currency_fmt
        ws_sum.cell(row=idx, column=8, value=f"=F{idx}-G{idx}").number_format = currency_fmt
        ws_sum.cell(row=idx, column=9, value=f"=IF(G{idx}=0,0,H{idx}/G{idx})").number_format = pct_fmt
        ws_sum.cell(row=idx, column=10, value=f"=B{idx}-F{idx}").number_format = currency_fmt
        ws_sum.cell(row=idx, column=11, value=f"=C{idx}-G{idx}").number_format = currency_fmt

    total_row = 4 + len(BUSINESS_UNITS)
    ws_sum.cell(row=total_row, column=1, value="Total Cymbal Bank").font = bold_font
    for col_letter, col_idx in [("B", 2), ("C", 3), ("D", 4), ("F", 6), ("G", 7), ("H", 8), ("J", 10), ("K", 11)]:
        c = ws_sum.cell(row=total_row, column=col_idx, value=f"=SUM({col_letter}4:{col_letter}{total_row-1})")
        c.font = bold_font
        c.number_format = currency_fmt
    c_rpct = ws_sum.cell(row=total_row, column=5, value=f"=D{total_row}/C{total_row}")
    c_rpct.font = bold_font
    c_rpct.number_format = pct_fmt
    c_opct = ws_sum.cell(row=total_row, column=9, value=f"=H{total_row}/G{total_row}")
    c_opct.font = bold_font
    c_opct.number_format = pct_fmt

    # Tab 3: Scenario Inputs (live NIM -50 bps stress formulas anchored on Q4 2026 avg earning assets)
    ws_sc = wb.create_sheet("Scenario Inputs")
    ws_sc["A1"] = "Cymbal Bank - NIM Shock Sensitivity Model (-50 bps Default)"
    ws_sc["A1"].font = Font(size=13, bold=True)
    ws_sc["A3"] = "NIM Shock (bps)"
    ws_sc["B3"] = -50.0
    ws_sc["A3"].font = bold_font

    sc_headers = [
        "Business Unit",
        "Q4 2026 Avg Earning Assets (USD)",
        "Q4 2026 Actual NIM (bps)",
        "Annualized NII Impact (USD)",
        "Quarterly NII Impact (USD)",
    ]
    for col_idx, title in enumerate(sc_headers, start=1):
        cell = ws_sc.cell(row=5, column=col_idx, value=title)
        cell.fill = header_fill
        cell.font = header_font

    for idx, bu in enumerate(BUSINESS_UNITS, start=6):
        bu_q4_drivers = [
            r for r in rev_driver_rows if r["quarter"] == "Q4 2026" and r["business_unit"] == bu
        ]
        avg_ea = round(sum(r["avg_earning_assets_usd"] for r in bu_q4_drivers) / len(bu_q4_drivers), 2)
        avg_nim = round(sum(r["nim_bps_actual"] for r in bu_q4_drivers) / len(bu_q4_drivers), 2)
        ws_sc.cell(row=idx, column=1, value=bu)
        ws_sc.cell(row=idx, column=2, value=avg_ea).number_format = currency_fmt
        ws_sc.cell(row=idx, column=3, value=avg_nim).number_format = "0.00"
        ws_sc.cell(row=idx, column=4, value=f"=B{idx}*($B$3/10000)").number_format = currency_fmt
        ws_sc.cell(row=idx, column=5, value=f"=D{idx}/4").number_format = currency_fmt

    sc_tot = 6 + len(BUSINESS_UNITS)
    ws_sc.cell(row=sc_tot, column=1, value="Total Cymbal Bank").font = bold_font
    for col_letter, col_idx in [("B", 2), ("D", 4), ("E", 5)]:
        c = ws_sc.cell(row=sc_tot, column=col_idx, value=f"=SUM({col_letter}6:{col_letter}{sc_tot-1})")
        c.font = bold_font
        c.number_format = currency_fmt

    for ws in (ws_sum, ws_bu, ws_sc):
        for col in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=12)
            ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 14), 34)

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def main() -> None:
    """Generate all synthetic FP&A assets."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    WORKBOOKS_DIR.mkdir(parents=True, exist_ok=True)

    gl_rows, rev_driver_rows, opex_vendor_rows, scenario_rows = generate_datasets()
    write_csv(DATA_DIR / "gl_actuals_budget.csv", gl_rows)
    write_csv(DATA_DIR / "revenue_drivers.csv", rev_driver_rows)
    write_csv(DATA_DIR / "opex_vendors.csv", opex_vendor_rows)
    write_csv(DATA_DIR / "scenario_inputs.csv", scenario_rows)

    q4_comm = compute_q4_commercial_summary(gl_rows, opex_vendor_rows)
    generate_budget_policy_docx(DOCS_DIR / "FY2026_Budget_Assumptions_and_Thresholds.docx")
    generate_fee_schedule_docx(DOCS_DIR / "Cymbal Fee Schedule.docx")
    generate_q4_opex_memo_pdf(DOCS_DIR / "Q4_2026_Commercial_Banking_Opex_Memo.pdf", q4_comm)
    generate_q1_forecast_draft_docx(DOCS_DIR / "Q1_2027_Forecast_Draft_Memo.docx")
    generate_style_guide_md(DOCS_DIR / "CFO_Board_Pack_Style_Guide.md")
    generate_excel_workbook(WORKBOOKS_DIR / "Cymbal_Q4_2026_FPA_Pack.xlsx", gl_rows, rev_driver_rows)

    print("Generated synthetic FP&A assets:")
    print(f"  gl_actuals_budget.csv: {len(gl_rows)} rows")
    print(f"  revenue_drivers.csv:   {len(rev_driver_rows)} rows")
    print(f"  opex_vendors.csv:      {len(opex_vendor_rows)} rows")
    print(f"  scenario_inputs.csv:   {len(scenario_rows)} rows")
    print(
        f"  Q4 2026 Commercial Banking Opex: Actual USD {q4_comm.actual_opex:,.2f} vs "
        f"Budget USD {q4_comm.budget_opex:,.2f} (Var USD {q4_comm.variance_usd:,.2f}, +{q4_comm.variance_pct:.2f}%)"
    )


if __name__ == "__main__":
    main()
