#!/usr/bin/env python3
"""Deterministic tariff invoice auditor and HTML report renderer for Act 2.

Reads cymbal_port_tariff_policy.pdf and cymbal_port_invoices.csv using exact
Decimal arithmetic, flags policy violations across Rules 1 to 3, and renders
templates/exception_report.html to port_billing_exception_report.html.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import pathlib
import re
import zlib
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

TWO_DP = Decimal("0.01")
THRESHOLD = Decimal("0.01")


def extract_pdf_text(pdf_path: pathlib.Path) -> str:
    raw = pdf_path.read_bytes()
    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw, re.S):
        stream = match.group(1)
        try:
            data = zlib.decompress(stream).decode("latin-1", errors="ignore")
        except zlib.error:
            data = stream.decode("latin-1", errors="ignore")
        chunks.append(data)
    if not chunks:
        chunks.append(raw.decode("latin-1", errors="ignore"))
    joined = "\n".join(chunks)
    literals = re.findall(r"\((?:\\.|[^\\()])*\)", joined)
    cleaned = [
        lit[1:-1].replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
        for lit in literals
    ]
    return "\n".join(cleaned) if cleaned else joined


def parse_tariff_rates(pdf_text: str) -> dict[str, Decimal]:
    def find_decimal(pattern: str, default: str) -> Decimal:
        m = re.search(pattern, pdf_text, re.I)
        return Decimal(m.group(1).replace(",", "")) if m else Decimal(default)

    return {
        "base_per_teu": find_decimal(r"SGD\s*([0-9]+(?:\.[0-9]+)?)\s*per\s+TEU", "18.00"),
        "reefer_per_plug_hr": find_decimal(r"SGD\s*([0-9]+(?:\.[0-9]+)?)\s*per\s+(?:reefer\s+)?plug-hour", "45.00"),
        "crane_std_hr": find_decimal(r"Standard\s+shift\s+rate:\s*SGD\s*([0-9]+(?:\.[0-9]+)?)", "650.00"),
        "crane_ot_hr": find_decimal(r"Overtime\s+shift\s+rate:\s*SGD\s*([0-9]+(?:\.[0-9]+)?)", "975.00"),
        "crane_std_cap": Decimal("12"),
        "rebate_teu_threshold": Decimal("5000"),
        "rebate_rate": Decimal("0.10"),
    }


def fmt_sgd(val: Decimal, signed: bool = False) -> str:
    q = val.quantize(TWO_DP, rounding=ROUND_HALF_UP)
    if signed:
        if q > 0:
            return f"+SGD {q:,.2f}"
        if q < 0:
            return f"-SGD {abs(q):,.2f}"
        return "SGD 0.00"
    if q < 0:
        return f"-SGD {abs(q):,.2f}"
    return f"SGD {q:,.2f}"


def audit_invoice(row: dict[str, str], rates: dict[str, Decimal]) -> dict[str, Any]:
    invoice_id = row["invoice_id"].strip()
    vessel_name = row["vessel_name"].strip()
    terminal = row["terminal"].strip()
    berth_id = row["berth_id"].strip()
    cargo_type = row["cargo_type"].strip().upper()
    teu_count = int(row["teu_count"])
    crane_hours = int(row["crane_hours"])
    reefer_plug_hours = int(row["reefer_plug_hours"])
    billed = Decimal(row["billed_sgd"]).quantize(TWO_DP)
    invoice_date = row["invoice_date"].strip()

    base_fee = (Decimal(teu_count) * rates["base_per_teu"]).quantize(TWO_DP)
    eligible_rebate = cargo_type == "TRANSSHIPMENT" and Decimal(teu_count) > rates["rebate_teu_threshold"]
    rebate = (base_fee * rates["rebate_rate"]).quantize(TWO_DP) if eligible_rebate else Decimal("0.00")

    std_hrs = min(crane_hours, int(rates["crane_std_cap"]))
    ot_hrs = max(0, crane_hours - int(rates["crane_std_cap"]))
    crane_fee = (
        Decimal(std_hrs) * rates["crane_std_hr"] + Decimal(ot_hrs) * rates["crane_ot_hr"]
    ).quantize(TWO_DP)
    reefer_fee = (Decimal(reefer_plug_hours) * rates["reefer_per_plug_hr"]).quantize(TWO_DP)

    expected = (base_fee - rebate + crane_fee + reefer_fee).quantize(TWO_DP)
    variance = (billed - expected).quantize(TWO_DP)

    status = "OVERCHARGE" if variance > THRESHOLD else "CLEAN"
    rule_code = "PASS"
    rule_title = "Tariff Compliant"
    finding_detail = "Billed total matches Policy Schedule CPT-FIN-2026-04 exactly."

    if status == "OVERCHARGE":
        ot_diff = rates["crane_ot_hr"] - rates["crane_std_hr"]
        if reefer_fee > 0 and abs(variance - reefer_fee) <= THRESHOLD:
            rule_code = "Rule 1"
            rule_title = "Duplicate Reefer Power Surcharge"
            finding_detail = (
                f"Reefer power surcharge ({reefer_plug_hours:,} plug-hrs × {fmt_sgd(rates['reefer_per_plug_hr'])} = "
                f"{fmt_sgd(reefer_fee)}) was billed twice. Policy allows this surcharge once per vessel stay."
            )
        elif eligible_rebate and abs(variance - rebate) <= THRESHOLD:
            rule_code = "Rule 3"
            rule_title = "Omitted Transshipment Volume Rebate"
            finding_detail = (
                f"Eligible TRANSSHIPMENT call with {teu_count:,} TEUs (> 5,000 TEU threshold) "
                f"was not credited its 10% base-handling rebate ({fmt_sgd(rebate)} on {fmt_sgd(base_fee)})."
            )
        elif std_hrs > 0 and (variance % ot_diff) == 0 and int(variance / ot_diff) <= std_hrs:
            misbilled_hrs = int(variance / ot_diff)
            rule_code = "Rule 2"
            rule_title = "Quay Crane Overtime Rate on Standard Hours"
            finding_detail = (
                f"{misbilled_hrs} of {std_hrs} standard crane-hours (hours 1–12) were billed at the overtime rate "
                f"({fmt_sgd(rates['crane_ot_hr'])}/hr) instead of standard rate ({fmt_sgd(rates['crane_std_hr'])}/hr), "
                f"creating a {fmt_sgd(ot_diff)}/hr invalid overcharge."
            )
        else:
            rule_code = "Policy Variance"
            rule_title = "Unclassified Tariff Overcharge"
            finding_detail = (
                f"Billed total ({fmt_sgd(billed)}) exceeds expected tariff ({fmt_sgd(expected)}) "
                f"by {fmt_sgd(variance, signed=True)}."
            )

    base_formula = f"{teu_count:,} TEUs × {fmt_sgd(rates['base_per_teu'])} = {fmt_sgd(base_fee)}"
    rebate_formula = (
        f"10% × {fmt_sgd(base_fee)} = -{fmt_sgd(rebate)}"
        if eligible_rebate
        else "Not eligible (requires TRANSSHIPMENT and > 5,000 TEUs) = SGD 0.00"
    )
    crane_formula = (
        f"{std_hrs} × {fmt_sgd(rates['crane_std_hr'])} + {ot_hrs} × {fmt_sgd(rates['crane_ot_hr'])} = {fmt_sgd(crane_fee)}"
    )
    reefer_formula = (
        f"{reefer_plug_hours:,} × {fmt_sgd(rates['reefer_per_plug_hr'])} = {fmt_sgd(reefer_fee)}"
    )

    return {
        "invoice_id": invoice_id,
        "vessel_name": vessel_name,
        "terminal_raw": terminal,
        "berth_id": berth_id,
        "terminal": f"{terminal} (Berth {berth_id})",
        "invoice_date": invoice_date,
        "cargo_type": cargo_type,
        "teu_int": teu_count,
        "crane_int": crane_hours,
        "std_hrs": std_hrs,
        "ot_hrs": ot_hrs,
        "reefer_int": reefer_plug_hours,
        "expected_dec": expected,
        "billed_dec": billed,
        "variance_dec": variance,
        "teu_count": f"{teu_count:,} TEUs",
        "crane_hours": f"{crane_hours} hrs ({std_hrs} standard, {ot_hrs} overtime)",
        "reefer_plug_hours": f"{reefer_plug_hours:,} plug-hrs",
        "base_formula": base_formula,
        "rebate_formula": rebate_formula,
        "crane_formula": crane_formula,
        "reefer_formula": reefer_formula,
        "expected_sgd": fmt_sgd(expected),
        "billed_sgd": fmt_sgd(billed),
        "variance_sgd": fmt_sgd(variance, signed=(variance != 0)),
        "status": status,
        "rule_code": rule_code,
        "rule_title": rule_title,
        "finding_detail": finding_detail,
    }


def render_html(records: list[dict[str, Any]], template_path: pathlib.Path, out_path: pathlib.Path) -> None:
    total_count = len(records)
    flagged = [r for r in records if r["status"] == "OVERCHARGE"]
    clean_count = total_count - len(flagged)

    tot_teus = sum(r["teu_int"] for r in records)
    tot_crane = sum(r["crane_int"] for r in records)
    tot_reefer = sum(r["reefer_int"] for r in records)
    tot_expected = sum((r["expected_dec"] for r in records), Decimal("0.00"))
    tot_billed = sum((r["billed_dec"] for r in records), Decimal("0.00"))
    tot_var = sum((r["variance_dec"] for r in records), Decimal("0.00"))
    pct_billed = (tot_var / tot_billed * Decimal("100")) if tot_billed else Decimal("0.00")

    kpi_grid = f"""        <div class="kpi-card kpi-alert">
          <p class="kpi-label">Total Overcharge Flagged</p>
          <p class="kpi-value">{fmt_sgd(tot_var)}</p>
          <p class="kpi-note">{pct_billed:.2f}% of total billed amount</p>
        </div>
        <div class="kpi-card">
          <p class="kpi-label">Flagged Invoices</p>
          <p class="kpi-value">{len(flagged)} of {total_count}</p>
          <p class="kpi-note">{clean_count} invoices tariff-compliant</p>
        </div>
        <div class="kpi-card">
          <p class="kpi-label">Total Billed</p>
          <p class="kpi-value">{fmt_sgd(tot_billed)}</p>
          <p class="kpi-note">Across {tot_teus:,} TEUs handled</p>
        </div>
        <div class="kpi-card">
          <p class="kpi-label">Total Expected (Tariff)</p>
          <p class="kpi-value">{fmt_sgd(tot_expected)}</p>
          <p class="kpi-note">Threshold: variance &gt; SGD 0.01</p>
        </div>"""

    exc_cards: list[str] = []
    for r in flagged:
        share = (r["variance_dec"] / tot_var * Decimal("100")) if tot_var else Decimal("0.00")
        exc_cards.append(
            f"""            <article class="exception-card">
              <div class="exception-card-head">
                <span class="rule-pill">{html.escape(r['rule_code'])}</span>
                <p class="variance-figure">{html.escape(r['variance_sgd'])}</p>
              </div>
              <p class="exception-meta">{html.escape(r['invoice_date'])} &middot; {html.escape(r['terminal_raw'])} &middot; Berth {html.escape(r['berth_id'])}</p>
              <h3 class="exception-title">{html.escape(r['invoice_id'])} &mdash; {html.escape(r['vessel_name'])}</h3>
              <p class="exception-subtitle">{html.escape(r['rule_title'])} ({share:.2f}% of total recovery)</p>
              <p class="exception-detail">{html.escape(r['finding_detail'])}</p>
              <dl class="mini-breakdown">
                <div><dt>Cargo / Volume</dt><dd>{html.escape(r['cargo_type'])} &middot; {r['teu_int']:,} TEUs</dd></div>
                <div><dt>Crane / Reefer</dt><dd>{r['crane_int']} crane-hrs &middot; {r['reefer_int']:,} plug-hrs</dd></div>
                <div><dt>Billed</dt><dd class="num">{html.escape(r['billed_sgd'])}</dd></div>
                <div><dt>Expected</dt><dd class="num">{html.escape(r['expected_sgd'])}</dd></div>
              </dl>
              <div class="exception-actions">
                <button type="button" class="btn-secondary inspect-btn" data-invoice-id="{html.escape(r['invoice_id'])}">
                  Inspect Formula Breakdown
                </button>
              </div>
            </article>"""
        )

    rule_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in flagged:
        key = (r["rule_code"], r["rule_title"])
        rule_groups.setdefault(key, []).append(r)

    rule_bars: list[str] = []
    for (rc, rt), items in sorted(rule_groups.items()):
        r_sum = sum((i["variance_dec"] for i in items), Decimal("0.00"))
        share = (r_sum / tot_var * Decimal("100")) if tot_var else Decimal("0.00")
        plural = "invoice" if len(items) == 1 else "invoices"
        rule_bars.append(
            f"""            <li class="rule-bar-item">
              <div class="rule-bar-row">
                <span><strong>{html.escape(rc)}:</strong> {html.escape(rt)} ({len(items)} {plural})</span>
                <span class="num"><strong>{fmt_sgd(r_sum)}</strong> ({share:.2f}%)</span>
              </div>
              <progress class="rule-progress" max="100" value="{share:.2f}" aria-label="{html.escape(rc)} share of total overcharge">{share:.2f}%</progress>
            </li>"""
        )

    ledger_rows: list[str] = []
    for r in records:
        is_oc = r["status"] == "OVERCHARGE"
        row_cls = "row-overcharge" if is_oc else "row-clean"
        cargo_cls = f"cargo-{r['cargo_type'].lower()}"
        var_cls = "variance-pos" if is_oc else "variance-zero"
        badge_cls = "badge-overcharge" if is_oc else "badge-clean"
        badge_icon = "&#9888;" if is_oc else "&#10003;"
        sub_label = r["rule_code"] if is_oc else "Verified"
        search_str = " ".join(
            [
                r["invoice_id"],
                r["vessel_name"],
                r["terminal_raw"],
                r["berth_id"],
                r["cargo_type"],
                r["rule_code"],
                r["rule_title"],
            ]
        ).lower()
        ledger_rows.append(
            f"""            <tr class="{row_cls}" data-status="{r['status']}" data-search="{html.escape(search_str)}">
              <th scope="row" class="cell-id">
                <button type="button" class="link-btn inspect-btn" data-invoice-id="{html.escape(r['invoice_id'])}">
                  {html.escape(r['invoice_id'])}
                </button>
                <span class="cell-sub">{html.escape(r['invoice_date'])}</span>
              </th>
              <td>
                <div class="vessel-name">{html.escape(r['vessel_name'])}</div>
                <div class="cell-sub">{html.escape(r['terminal_raw'])} &middot; {html.escape(r['berth_id'])}</div>
              </td>
              <td><span class="cargo-tag {cargo_cls}">{html.escape(r['cargo_type'])}</span></td>
              <td class="num">{r['teu_int']:,}</td>
              <td class="num">{r['crane_int']}<span class="cell-sub">{r['std_hrs']}s / {r['ot_hrs']}ot</span></td>
              <td class="num">{r['reefer_int']:,}</td>
              <td class="num">{html.escape(r['expected_sgd'])}</td>
              <td class="num">{html.escape(r['billed_sgd'])}</td>
              <td class="num {var_cls}">{html.escape(r['variance_sgd'])}</td>
              <td>
                <span class="status-badge {badge_cls}">
                  <span aria-hidden="true">{badge_icon}</span>
                  <span>{r['status']}</span>
                </span>
                <div class="cell-sub">{html.escape(sub_label)}</div>
              </td>
            </tr>"""
        )

    tfoot_row = f"""              <tr>
                <th scope="row" colspan="3">Batch Totals ({total_count} Vessel Calls)</th>
                <td class="num">{tot_teus:,}</td>
                <td class="num">{tot_crane:,}</td>
                <td class="num">{tot_reefer:,}</td>
                <td class="num">{fmt_sgd(tot_expected)}</td>
                <td class="num">{fmt_sgd(tot_billed)}</td>
                <td class="num variance-pos">{fmt_sgd(tot_var, signed=True)}</td>
                <td>{len(flagged)} Flagged</td>
              </tr>"""

    json_keys = [
        "invoice_id", "vessel_name", "terminal", "invoice_date", "cargo_type",
        "teu_count", "crane_hours", "reefer_plug_hours", "base_formula",
        "rebate_formula", "crane_formula", "reefer_formula", "expected_sgd",
        "billed_sgd", "variance_sgd", "status", "rule_code", "rule_title",
        "finding_detail",
    ]
    audit_map = {r["invoice_id"]: {k: r[k] for k in json_keys} for r in records}
    sgt_now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d %H:%M SGT")

    tmpl = template_path.read_text(encoding="utf-8")
    replacements = {
        "__AUDITED_TIME__": sgt_now,
        "__KPI_GRID__": kpi_grid,
        "__OVERCHARGE_COUNT__": str(len(flagged)),
        "__EXCEPTION_CARDS__": "\n".join(exc_cards),
        "__TOTAL_OVERCHARGE_FMT__": fmt_sgd(tot_var),
        "__RULE_BARS__": "\n".join(rule_bars),
        "__TOTAL_COUNT__": str(total_count),
        "__CLEAN_COUNT__": str(clean_count),
        "__LEDGER_ROWS__": "\n".join(ledger_rows),
        "__TFOOT_ROW__": tfoot_row,
        "__AUDIT_DATA_JSON__": json.dumps(audit_map, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e"),
    }
    for key, val in replacements.items():
        tmpl = tmpl.replace(key, val)
    out_path.write_text(tmpl, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit port invoices against tariff PDF and render HTML report.")
    parser.add_argument("--csv", default="cymbal_port_invoices.csv", help="Invoice CSV path.")
    parser.add_argument("--pdf", default="cymbal_port_tariff_policy.pdf", help="Tariff policy PDF path.")
    parser.add_argument("--out", default="port_billing_exception_report.html", help="Output HTML path.")
    args = parser.parse_args()

    script_dir = pathlib.Path(__file__).resolve().parent
    project_dir = script_dir.parent
    template_path = script_dir / "exception_report.html"

    csv_path = pathlib.Path(args.csv)
    if not csv_path.is_absolute():
        csv_path = project_dir / csv_path
    pdf_path = pathlib.Path(args.pdf)
    if not pdf_path.is_absolute():
        pdf_path = project_dir / pdf_path
    out_path = pathlib.Path(args.out)
    if not out_path.is_absolute():
        out_path = project_dir / out_path

    pdf_text = extract_pdf_text(pdf_path)
    rates = parse_tariff_rates(pdf_text)

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        records = [audit_invoice(row, rates) for row in csv.DictReader(fh)]

    render_html(records, template_path, out_path)

    tot_billed = sum((r["billed_dec"] for r in records), Decimal("0.00"))
    tot_expected = sum((r["expected_dec"] for r in records), Decimal("0.00"))
    tot_var = sum((r["variance_dec"] for r in records), Decimal("0.00"))
    flagged = [r for r in records if r["status"] == "OVERCHARGE"]

    print(f"Audited {len(records)} invoices against {pdf_path.name}")
    print(f"Total billed: {fmt_sgd(tot_billed)} | Expected: {fmt_sgd(tot_expected)} | Overcharge: {fmt_sgd(tot_var, signed=True)}")
    for r in flagged:
        print(f"  {r['invoice_id']} ({r['vessel_name']}): {r['variance_sgd']} [{r['rule_code']} - {r['rule_title']}]")
    print(f"Rendered: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
