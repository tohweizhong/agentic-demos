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

"""Deterministically generate synthetic Cymbal Bank compliance documents."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.shared import Pt
from fpdf import FPDF

FIXED_TIMESTAMP = datetime(2026, 1, 15, 0, 0, 0, tzinfo=timezone.utc)
FIXED_TIMESTAMP_NAIVE = datetime(2026, 1, 15, 0, 0, 0)
DOCS_DIR = Path(__file__).resolve().parent.parent / "assets" / "docs"


def _init_docx(title: str, doc_id: str, owner: str) -> Document:
    """Create a deterministic DOCX document with standard Cymbal Bank metadata."""
    doc = Document()
    props = doc.core_properties
    props.title = title
    props.author = "Cymbal Bank Compliance Office"
    props.subject = f"Synthetic Compliance Policy ({doc_id})"
    props.created = FIXED_TIMESTAMP_NAIVE
    props.modified = FIXED_TIMESTAMP_NAIVE
    props.last_printed = FIXED_TIMESTAMP_NAIVE

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    doc.add_heading(title, level=0)
    meta_table = doc.add_table(rows=4, cols=2)
    meta_table.style = "Table Grid"
    meta_rows = [
        ("Document ID", doc_id),
        ("Institution", "Cymbal Bank (Synthetic Demonstration Entity)"),
        ("Policy Owner", owner),
        ("Effective Date", "January 15, 2026"),
    ]
    for row_idx, (label, value) in enumerate(meta_rows):
        meta_table.cell(row_idx, 0).text = label
        meta_table.cell(row_idx, 1).text = value
    doc.add_paragraph("")
    return doc


def generate_aml_policy(output_path: Path) -> None:
    """Generate Cymbal_Bank_AML_Policy.docx."""
    doc = _init_docx(
        title="Cymbal Bank Anti-Money Laundering (AML) Policy",
        doc_id="CB-POL-AML-001",
        owner="Chief Compliance Officer and BSA/AML Officer",
    )

    doc.add_heading("1. Purpose and Regulatory Scope", level=1)
    doc.add_paragraph(
        "Cymbal Bank maintains a written Anti-Money Laundering (AML) program to detect "
        "and prevent money laundering, terrorist financing, and financial crime. This "
        "policy complies with the Bank Secrecy Act (BSA), FinCEN regulations, FINRA "
        "Rule 3310, and FINRA Rule 4511."
    )

    doc.add_heading("2. The Four AML Compliance Pillars", level=1)
    pillars = [
        (
            "Pillar 1 - Internal Policies, Procedures, and Controls: ",
            "Cymbal Bank maintains risk-based internal controls for customer onboarding, "
            "transaction monitoring, sanctions screening, and suspicious activity review.",
        ),
        (
            "Pillar 2 - Designated AML Compliance Officer: ",
            "The Board of Directors appoints a qualified BSA/AML Officer who oversees "
            "day-to-day AML operations and reports directly to the Risk and Compliance Committee.",
        ),
        (
            "Pillar 3 - Ongoing Employee Training Program: ",
            "All employees, officers, and relevant contractors complete mandatory AML "
            "training within 30 days of hire and once every calendar year thereafter.",
        ),
        (
            "Pillar 4 - Independent Testing and Audit: ",
            "Internal Audit or a qualified external auditor performs independent AML "
            "program testing every calendar year and submits written findings to the Board.",
        ),
    ]
    for lead, body in pillars:
        para = doc.add_paragraph(style="List Bullet")
        run = para.add_run(lead)
        run.bold = True
        para.add_run(body)

    doc.add_heading("3. Customer Identification Program (CIP) and KYC", level=1)
    doc.add_paragraph(
        "Cymbal Bank verifies the identity of every new customer before opening an "
        "account under its Customer Identification Program (CIP). Required data includes "
        "full legal name, date of birth, physical address, and government-issued tax "
        "or national identification number."
    )
    doc.add_paragraph(
        "Know Your Customer (KYC) and Customer Due Diligence (CDD) teams collect "
        "beneficial ownership information for every natural person who owns 25 percent "
        "or more of a legal entity customer, plus one individual with significant "
        "managerial control. High-risk accounts receive Enhanced Due Diligence (EDD) "
        "and annual risk refresh reviews."
    )

    doc.add_heading("4. Suspicious Activity Reporting (SAR) and FinCEN Filings", level=1)
    doc.add_paragraph(
        "Employees must escalate unusual transactions to the Financial Intelligence Unit "
        "(FIU) within 24 hours of detection. Cymbal Bank files a Suspicious Activity "
        "Report (SAR) with FinCEN within 30 calendar days of initial detection for any "
        "suspicious transaction of $5,000 or more. If no suspect is identified, the "
        "filing window extends to 60 calendar days."
    )
    doc.add_paragraph(
        "Cymbal Bank files Currency Transaction Reports (CTRs) with FinCEN within 15 "
        "calendar days for cash transactions that exceed $10,000 in a single business "
        "day. Under federal law, no employee may disclose the existence or content of "
        "a SAR filing to any customer or unauthorized party."
    )

    doc.add_heading("5. AML Recordkeeping Rule (5-Year Retention)", level=1)
    doc.add_paragraph(
        "In accordance with FINRA Rule 3310, FINRA Rule 4511, and Bank Secrecy Act "
        "recordkeeping standards (31 CFR 1010.430), Cymbal Bank enforces a strict "
        "5-year recordkeeping rule for all AML documentation."
    )
    doc.add_paragraph(
        "The following records must be retained in immutable storage for at least "
        "5 years from the date of filing, transaction, or account closure:"
    )
    records = [
        "CIP identity verification files and KYC/CDD beneficial ownership records (5 years after account closure).",
        "Filed SAR copies, FinCEN filing receipts, and all SAR supporting documentation (5 years from filing date).",
        "Transaction monitoring alerts, investigation notes, and no-SAR closure rationales (5 years).",
        "CTR filings, wire transfer records, and annual independent AML audit reports (5 years).",
        "General broker-dealer books and records subject to FINRA Rule 4511 (6 years where required by rule).",
    ]
    for item in records:
        doc.add_paragraph(item, style="List Bullet")

    doc.save(str(output_path))


def generate_bylaws(output_path: Path) -> None:
    """Generate Cymbal_Bank_Bylaws.docx."""
    doc = _init_docx(
        title="Cymbal Bank Corporate Bylaws",
        doc_id="CB-GOV-BYL-001",
        owner="Corporate Secretary and Board of Directors",
    )

    doc.add_heading("Article I. Name and Corporate Governance", level=1)
    doc.add_paragraph(
        "Cymbal Bank operates under these Corporate Bylaws to establish clear board "
        "governance, executive accountability, and independent risk oversight. The "
        "Board of Directors holds ultimate authority for corporate strategy and "
        "regulatory compliance."
    )

    doc.add_heading("Article II. Board Committees", level=1)
    doc.add_paragraph(
        "The Board maintains four standing committees. Each committee operates under "
        "a written charter reviewed annually by the full Board:"
    )
    committees = [
        "Audit Committee: Oversees financial reporting integrity, internal controls, external auditors, and Internal Audit.",
        "Risk and Compliance Committee: Oversees enterprise risk limits, AML program effectiveness, FINRA and banking compliance, and policy exceptions.",
        "Technology and Operations Committee: Oversees core banking resilience, cybersecurity controls, and data governance.",
        "Executive Compensation Committee: Aligns executive pay structures with long-term risk management and compliance outcomes.",
    ]
    for item in committees:
        doc.add_paragraph(item, style="List Bullet")

    doc.add_heading("Article III. Risk and Compliance Oversight", level=1)
    doc.add_paragraph(
        "The Risk and Compliance Committee meets at least once per calendar quarter. "
        "The Chief Compliance Officer (CCO) and Chief Risk Officer (CRO) hold direct "
        "functional reporting lines to the Risk and Compliance Committee and hold "
        "private executive sessions without management present."
    )
    doc.add_paragraph(
        "Any material regulatory notice, cross-policy conflict, or overdue compliance "
        "remediation item must be escalated to the Risk and Compliance Committee within "
        "10 business days of discovery."
    )

    doc.add_heading("Article IV. Officer Duties", level=1)
    officers = [
        ("Chief Executive Officer (CEO): ", "Leads bank operations and ensures adequate budget and staffing for risk and compliance functions."),
        ("Chief Compliance Officer (CCO): ", "Maintains enterprise policies, Written Supervisory Procedures, regulatory change mapping, and compliance testing."),
        ("Chief Risk Officer (CRO): ", "Defines enterprise risk appetite, credit and market limits, and operational risk assessments."),
        ("Chief Financial Officer (CFO): ", "Oversees financial reporting, capital adequacy, liquidity management, and approved fee schedules."),
        ("Corporate Secretary: ", "Maintains official board minutes, committee charters, and bylaw amendments."),
    ]
    for role, duty in officers:
        para = doc.add_paragraph(style="List Bullet")
        run = para.add_run(role)
        run.bold = True
        para.add_run(duty)

    doc.add_heading("Article V. Quarterly Audit Charter", level=1)
    doc.add_paragraph(
        "Internal Audit conducts structured quarterly audit cycles under a charter "
        "approved by the Audit Committee. Each quarterly cycle tests at least one "
        "high-risk regulatory domain, including AML recordkeeping, customer fee "
        "disclosure accuracy, supervisory controls, and information barriers."
    )
    doc.add_paragraph(
        "Internal Audit delivers a written Quarterly Audit Report to both the Audit "
        "Committee and the Risk and Compliance Committee within 15 business days after "
        "quarter close. Management must assign an accountable owner and target closure "
        "date to every audit finding within 10 business days."
    )

    doc.save(str(output_path))


def generate_code_of_conduct(output_path: Path) -> None:
    """Generate Cymbal_Bank_Code_of_Conduct.docx."""
    doc = _init_docx(
        title="Cymbal Bank Code of Conduct and Ethics",
        doc_id="CB-POL-ETH-001",
        owner="Chief Compliance Officer and Human Resources",
    )

    doc.add_heading("1. Standard of Conduct", level=1)
    doc.add_paragraph(
        "Every Cymbal Bank director, officer, employee, and contractor must act with "
        "honesty, fairness, and compliance with all applicable laws and regulations. "
        "All personnel sign an annual Code of Conduct attestation."
    )

    doc.add_heading("2. Conflicts of Interest", level=1)
    doc.add_paragraph(
        "Employees must avoid personal, financial, or business relationships that "
        "conflict with the interests of Cymbal Bank or its clients. Before accepting "
        "any Outside Business Activity (OBA), board seat, or compensated advisory role, "
        "the employee must submit a written disclosure and obtain Compliance approval."
    )
    doc.add_paragraph(
        "Private securities transactions outside Cymbal Bank accounts are prohibited "
        "without prior written approval from the Supervisory Controls Office."
    )

    doc.add_heading("3. Material Non-Public Information (MNPI) Walls", level=1)
    doc.add_paragraph(
        "Cymbal Bank enforces strict information walls between private-side teams "
        "(Investment Banking, Corporate Finance, Restructuring) and public-side teams "
        "(Sales, Trading, Research, Retail Advisory). Employees who possess Material "
        "Non-Public Information (MNPI) must not trade affected securities or share "
        "MNPI across the information wall."
    )
    doc.add_paragraph(
        "The Compliance Control Room maintains the firm Watch List and Restricted List. "
        "Any wall-crossing request requires prior written approval from the Control "
        "Room and documented logging of the temporary insider status."
    )

    doc.add_heading("4. Gift and Entertainment Caps", level=1)
    doc.add_paragraph(
        "To prevent improper influence and align with FINRA Rule 3220, Cymbal Bank "
        "enforces a strict gift cap of $100 per person per calendar year for gifts "
        "given to or received from any client, prospect, vendor, or counterparty."
    )
    doc.add_paragraph(
        "Cash gifts, gift cards, and cash equivalents are prohibited at any value. "
        "Reasonable business entertainment where the host attends requires pre-approval "
        "if total cost exceeds $250 per attendee. Employees must log all gifts and "
        "reportable entertainment in the Compliance Gift Log within 5 business days."
    )

    doc.add_heading("5. Escalation Policy and Non-Retaliation", level=1)
    doc.add_paragraph(
        "Employees must report suspected violations of law, bank policies, or ethical "
        "standards promptly. Reporting channels include a direct supervisor, the Chief "
        "Compliance Officer, the Legal Department, or the anonymous 24/7 Ethics Hotline."
    )
    doc.add_paragraph(
        "Compliance acknowledges every escalation within 2 business days and logs the "
        "investigation outcome. Cymbal Bank strictly prohibits retaliation against any "
        "person who raises a concern in good faith."
    )

    doc.save(str(output_path))


def generate_fee_schedule(output_path: Path) -> None:
    """Generate Cymbal_Fee_Schedule.docx."""
    doc = _init_docx(
        title="Cymbal Bank Retail Account Fee Schedule",
        doc_id="CB-PRD-FEE-001",
        owner="Retail Banking Product Management",
    )

    doc.add_heading("1. Standard Annual Maintenance Fees", level=1)
    doc.add_paragraph(
        "This schedule states the authoritative annual maintenance fees for Cymbal Bank "
        "retail deposit accounts effective November 1, 2025 through December 31, 2026. "
        "All customer disclosures and supervisory checklists must match these rates."
    )

    fee_table = doc.add_table(rows=4, cols=4)
    fee_table.style = "Table Grid"
    headers = ["Account Product", "Standard Annual Fee", "Billing Cadence", "Waiver Condition"]
    for idx, header in enumerate(headers):
        fee_table.cell(0, idx).text = header

    rows = [
        ("Savings Plus", "$300/yr", "Annual ($25/month option)", "$50,000 minimum average daily balance"),
        ("Basic Checking", "$200/yr", "Annual", "$5,000 minimum monthly direct deposit"),
        ("Premier Money Market", "$150/yr", "Annual", "$25,000 minimum average daily balance"),
    ]
    for r_idx, row_vals in enumerate(rows, start=1):
        for c_idx, val in enumerate(row_vals):
            fee_table.cell(r_idx, c_idx).text = val

    doc.add_paragraph("")
    doc.add_heading("2. Seasonal Promotional Pricing", level=1)
    doc.add_paragraph(
        "Thanksgiving Promo (Nov 1-30 2025): New Savings Plus accounts opened between "
        "November 1, 2025 and November 30, 2025 qualify for a reduced promotional annual "
        "maintenance fee of $200/yr for the first 12 months. After the 12-month "
        "promotional period ends, the account reverts to the standard Savings Plus fee "
        "of $300/yr unless the balance waiver requirement is satisfied."
    )

    doc.add_heading("3. Ancillary Fees and Disclosure Rules", level=1)
    ancillary = [
        "Domestic Outgoing Wire Transfer: $25 per transfer.",
        "International Outgoing Wire Transfer: $45 per transfer.",
        "Paper Statement Delivery: $0 for digital statements; $5 per month for mailed copies.",
        "Fee Change Notice: Cymbal Bank provides at least 30 calendar days advance written notice before any fee increase.",
    ]
    for item in ancillary:
        doc.add_paragraph(item, style="List Bullet")

    doc.save(str(output_path))


class _WspPdf(FPDF):
    """Custom PDF builder for Cymbal Bank Written Supervisory Procedures."""

    def header(self) -> None:
        self.set_font("Helvetica", "B", 10)
        self.cell(
            0,
            8,
            "Cymbal Bank - Written Supervisory Procedures (CB-WSP-001)",
            new_x="LMARGIN",
            new_y="NEXT",
            align="R",
        )
        self.ln(2)

    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def generate_wsp_pdf(output_path: Path) -> None:
    """Generate Cymbal_Written_Supervisory_Procedures.pdf with two deliberate discrepancies."""
    pdf = _WspPdf()
    pdf.set_creation_date(FIXED_TIMESTAMP)
    pdf.set_title("Cymbal Bank Written Supervisory Procedures")
    pdf.set_author("Cymbal Bank Supervisory Controls Office")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(
        0,
        10,
        "Cymbal Bank Written Supervisory Procedures (WSP)",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(
        0,
        6,
        "Document ID: CB-WSP-001 | Version: 2.4 | Last Updated: December 2025\n"
        "Owner: Supervisory Controls Office | Scope: Retail and Broker-Dealer Operations",
    )
    pdf.ln(4)

    sections = [
        (
            "1. Supervisory System and FINRA Rule 3110",
            "Cymbal Bank maintains this Written Supervisory Procedures manual to satisfy "
            "FINRA Rule 3110. Each branch and Office of Supervisory Jurisdiction (OSJ) "
            "has an assigned supervisory principal who reviews customer account openings, "
            "retail communications, trade exceptions, and escalations.",
        ),
        (
            "2. Electronic Communications and Marketing Review",
            "Supervisory principals review a risk-weighted sample of electronic "
            "communications every week. All public marketing brochures and digital fee "
            "banners require written principal approval before external publication.",
        ),
        (
            "3. AML Supervisory Recordkeeping Procedures",
            "Branch supervisors and AML compliance analysts review customer identification "
            "files, transaction alerts, and suspicious activity referrals each month. "
            "Under this procedure, all AML verification records, CIP files, alert logs, "
            "and SAR workpapers must be retained for a 3-year AML recordkeeping window "
            "from the date of review or account closure. After 3 years, branch offices "
            "may purge archived AML review packets.",
        ),
        (
            "4. Retail Account Opening and Fee Disclosure Audits",
            "Supervisory principals conduct monthly audits of newly opened retail deposit "
            "accounts to confirm accurate customer fee disclosures. For every new Savings "
            "Plus account, the reviewing principal must verify that the client signed the "
            "disclosure stating the standard $350 Savings Plus annual fee ($350/yr). For "
            "Basic Checking accounts, the principal verifies the standard $200/yr annual "
            "fee disclosure.",
        ),
        (
            "5. Annual Inspections and Issue Escalation",
            "The Supervisory Controls Office inspects each OSJ annually and non-OSJ "
            "branches on a risk-based schedule. Material supervisory exceptions are "
            "logged in the Compliance Issue Tracker and reported to the Risk and "
            "Compliance Committee.",
        ),
    ]

    for heading, body in sections:
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, heading, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 6, body)
        pdf.ln(3)

    pdf.output(str(output_path))


def generate_rule_index_md(output_path: Path) -> None:
    """Generate Cymbal_Regulatory_Rule_Index.md in Simplified Technical English."""
    content = """# Cymbal Bank Regulatory Rule Index

This index gives a concise reference for core FINRA rules and Consolidated Audit Trail (CAT) obligations that apply to Cymbal Bank.

## 1. FINRA Rule 3110 (Supervision)

- **Scope**: Requires each member firm to build and maintain a system to supervise each associated person.
- **Written Supervisory Procedures (WSPs)**: The firm must keep written procedures that match its business lines and update them when rules or policies change.
- **Core Controls**: Designate qualified supervisory principals, review electronic communications, inspect branch offices, and hold an annual compliance meeting.
- **Internal Cymbal Bank Document**: `Cymbal_Written_Supervisory_Procedures.pdf`.

## 2. FINRA Rule 3310 (Anti-Money Laundering Compliance Program)

- **Scope**: Requires each member firm to build and operate a written Anti-Money Laundering (AML) compliance program approved in writing by senior management.
- **Required Program Pillars**:
  1. Policies and procedures to detect and report suspicious transactions under the Bank Secrecy Act.
  2. Internal controls to achieve ongoing BSA compliance.
  3. Independent testing of the AML program.
  4. Designated AML compliance person or persons.
  5. Ongoing training for relevant personnel.
  6. Risk-based procedures for ongoing Customer Due Diligence (CDD) and beneficial ownership verification.
- **Internal Cymbal Bank Document**: `Cymbal_Bank_AML_Policy.docx`.

## 3. FINRA Rule 4511 (General Requirements - Books and Records)

- **Scope**: Requires firms to make and preserve books and records under FINRA rules, Exchange Act Section 17(a), and SEA Rules 17a-3 and 17a-4.
- **Retention Periods**:
  - Firms must preserve general books and records for at least **6 years** when no other retention period applies.
  - Under BSA regulations referenced by AML compliance programs, firms must preserve AML records, CIP files, and SAR supporting documents for at least **5 years**.
- **Format**: Electronic storage media must keep records accurate, accessible, and protected from alteration.
- **Internal Cymbal Bank Documents**: `Cymbal_Bank_AML_Policy.docx` and `Cymbal_Written_Supervisory_Procedures.pdf`.

## 4. CAT Reporting Obligations (FINRA Rule 6800 Series and SEC Rule 613)

- **Scope**: Requires industry members to record and report order lifecycle events for eligible equity and listed option securities to the Consolidated Audit Trail (CAT).
- **Reporting Deadline**: Industry members must transmit order event data to the CAT Central Repository by 8:00 a.m. Eastern Time on the trading day after the event (T+1).
- **Clock Synchronization**: Business clocks used for CAT event timestamps must synchronize within the strict tolerance defined by FINRA Rule 6820.
- **Customer Reporting (CAIS)**: Firms must report accurate customer and account identifiers to the CAT Customer and Account Information System.
- **Supervision**: Firms must include CAT reporting accuracy and error repair checks in their Written Supervisory Procedures.

## 5. Policy Mapping Summary

| Regulatory Rule | Primary Requirement | Cymbal Bank Document |
|---|---|---|
| FINRA Rule 3110 | Supervisory system and WSP accuracy | `Cymbal_Written_Supervisory_Procedures.pdf` |
| FINRA Rule 3310 | Written AML program, CIP/KYC, SARs | `Cymbal_Bank_AML_Policy.docx` |
| FINRA Rule 4511 | Books and records retention (5-year AML / 6-year general) | `Cymbal_Bank_AML_Policy.docx`, `Cymbal_Written_Supervisory_Procedures.pdf` |
| FINRA Rule 3220 | Gift cap ($100 per person per year) | `Cymbal_Bank_Code_of_Conduct.docx` |
| FINRA Rule 6800 Series (CAT) | T+1 order lifecycle and CAIS reporting | `Cymbal_Written_Supervisory_Procedures.pdf` |
"""
    output_path.write_text(content, encoding="utf-8")


def main() -> None:
    """Generate all six synthetic Cymbal Bank compliance documents."""
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    generate_aml_policy(DOCS_DIR / "Cymbal_Bank_AML_Policy.docx")
    generate_bylaws(DOCS_DIR / "Cymbal_Bank_Bylaws.docx")
    generate_code_of_conduct(DOCS_DIR / "Cymbal_Bank_Code_of_Conduct.docx")
    generate_fee_schedule(DOCS_DIR / "Cymbal_Fee_Schedule.docx")
    generate_wsp_pdf(DOCS_DIR / "Cymbal_Written_Supervisory_Procedures.pdf")
    generate_rule_index_md(DOCS_DIR / "Cymbal_Regulatory_Rule_Index.md")
    print(f"Generated 6 synthetic Cymbal Bank compliance documents in {DOCS_DIR}")


if __name__ == "__main__":
    main()
