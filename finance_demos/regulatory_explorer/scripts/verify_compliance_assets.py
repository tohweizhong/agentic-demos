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

"""Verify generated Cymbal Bank compliance documents, discrepancies, and public hygiene."""

from __future__ import annotations

import re
import sys
import zlib
from pathlib import Path

from docx import Document

ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "assets" / "docs"

EXPECTED_FILES = [
    "Cymbal_Bank_AML_Policy.docx",
    "Cymbal_Bank_Bylaws.docx",
    "Cymbal_Bank_Code_of_Conduct.docx",
    "Cymbal_Fee_Schedule.docx",
    "Cymbal_Written_Supervisory_Procedures.pdf",
    "Cymbal_Regulatory_Rule_Index.md",
]

# Build forbidden regexes programmatically so this script stays clean under its own scan.
FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("corp domain", re.compile(r"corp\.google\." + "com", re.IGNORECASE)),
    ("google email", re.compile(r"@" + r"google\.com\b", re.IGNORECASE)),
    ("google3 path", re.compile(r"\bgoogle" + r"3/", re.IGNORECASE)),
    ("x20 path", re.compile(r"\bx20" + r"web\b", re.IGNORECASE)),
    ("internal data path", re.compile(r"/google/" + r"data/", re.IGNORECASE)),
    ("internal go link", re.compile(r"https?://go" + r"/", re.IGNORECASE)),
    ("upstream repo ref 1", re.compile(r"cloud-" + r"gtm", re.IGNORECASE)),
    ("upstream repo ref 2", re.compile(r"demo-eng-" + r"fsi", re.IGNORECASE)),
    ("upstream repo ref 3", re.compile(r"finance-" + r"demos", re.IGNORECASE)),
]


def extract_docx_text(path: Path) -> str:
    """Extract all paragraph and table cell text from a DOCX file."""
    doc = Document(str(path))
    parts: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                parts.append(row_text)
    return "\n".join(parts)


def _unescape_pdf_literal(raw: bytes) -> str:
    """Decode PDF literal string escapes into plain text."""
    out = bytearray()
    idx = 0
    length = len(raw)
    escape_map = {
        ord("n"): ord("\n"),
        ord("r"): ord("\r"),
        ord("t"): ord("\t"),
        ord("b"): ord("\b"),
        ord("f"): ord("\f"),
        ord("("): ord("("),
        ord(")"): ord(")"),
        ord("\\"): ord("\\"),
    }
    while idx < length:
        byte = raw[idx]
        if byte == ord("\\") and idx + 1 < length:
            nxt = raw[idx + 1]
            if nxt in escape_map:
                out.append(escape_map[nxt])
                idx += 2
                continue
            if ord("0") <= nxt <= ord("7"):
                oct_digits = raw[idx + 1 : idx + 4]
                m = re.match(rb"[0-7]{1,3}", oct_digits)
                if m:
                    out.append(int(m.group(0), 8) & 0xFF)
                    idx += 1 + len(m.group(0))
                    continue
        out.append(byte)
        idx += 1
    return out.decode("latin-1", errors="replace")


def _extract_pdf_literals(stream_bytes: bytes) -> list[str]:
    """Extract text strings inside PDF literal parentheses from a content stream."""
    tokens: list[str] = []
    idx = 0
    length = len(stream_bytes)
    while idx < length:
        if stream_bytes[idx] == ord("("):
            depth = 1
            start = idx + 1
            idx += 1
            while idx < length and depth > 0:
                if stream_bytes[idx] == ord("\\"):
                    idx += 2
                    continue
                if stream_bytes[idx] == ord("("):
                    depth += 1
                elif stream_bytes[idx] == ord(")"):
                    depth -= 1
                idx += 1
            end = idx - 1
            if end > start:
                tokens.append(_unescape_pdf_literal(stream_bytes[start:end]))
        else:
            idx += 1
    return tokens


def extract_pdf_text(path: Path) -> str:
    """Extract text from fpdf2-generated PDF streams using only standard library zlib."""
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError(f"{path.name} does not start with %PDF- header.")

    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.DOTALL):
        raw_stream = match.group(1)
        try:
            decoded = zlib.decompress(raw_stream)
        except zlib.error:
            decoded = raw_stream
        if b"BT" in decoded or b"Tj" in decoded or b"TJ" in decoded:
            chunks.extend(_extract_pdf_literals(decoded))
    return " ".join(chunks)


def check_forbidden_strings(target_name: str, text: str, errors: list[str]) -> None:
    """Verify no internal URLs, emails, or upstream references appear in text."""
    for label, pattern in FORBIDDEN_PATTERNS:
        if pattern.search(text):
            errors.append(f"Forbidden pattern ({label}) found in {target_name}")


def main() -> int:
    """Run all compliance asset and hygiene checks."""
    errors: list[str] = []
    parsed_texts: dict[str, str] = {}

    print("=== 1. Verifying generated files exist and parse cleanly ===")
    for filename in EXPECTED_FILES:
        file_path = DOCS_DIR / filename
        if not file_path.exists():
            errors.append(f"Missing generated file: {file_path}")
            continue
        if file_path.stat().st_size == 0:
            errors.append(f"Generated file is empty: {file_path}")
            continue

        if filename.endswith(".docx"):
            text = extract_docx_text(file_path)
        elif filename.endswith(".pdf"):
            text = extract_pdf_text(file_path)
        else:
            text = file_path.read_text(encoding="utf-8")

        if len(text.strip()) < 200:
            errors.append(f"Parsed text too short ({len(text.strip())} chars) in {filename}")
        parsed_texts[filename] = text
        check_forbidden_strings(f"assets/docs/{filename}", text, errors)
        print(f"  [OK] {filename} ({file_path.stat().st_size} bytes, {len(text)} chars parsed)")

    if errors:
        for err in errors:
            print(f"  [FAIL] {err}", file=sys.stderr)
        return 1

    print("=== 2. Verifying required domain content across all 6 documents ===")
    aml_text = parsed_texts["Cymbal_Bank_AML_Policy.docx"]
    bylaws_text = parsed_texts["Cymbal_Bank_Bylaws.docx"]
    conduct_text = parsed_texts["Cymbal_Bank_Code_of_Conduct.docx"]
    fee_text = parsed_texts["Cymbal_Fee_Schedule.docx"]
    wsp_text = parsed_texts["Cymbal_Written_Supervisory_Procedures.pdf"]
    index_text = parsed_texts["Cymbal_Regulatory_Rule_Index.md"]

    required_checks: list[tuple[str, str, str]] = [
        ("AML Policy: Pillar 1-4", aml_text, "Pillar 4"),
        ("AML Policy: CIP/KYC", aml_text, "Customer Identification Program"),
        ("AML Policy: SAR/FinCEN", aml_text, "FinCEN"),
        ("AML Policy: FINRA Rule 3310", aml_text, "FINRA Rule 3310"),
        ("AML Policy: FINRA Rule 4511", aml_text, "FINRA Rule 4511"),
        ("AML Policy: 5-year recordkeeping", aml_text, "5-year"),
        ("Bylaws: Risk and Compliance Committee", bylaws_text, "Risk and Compliance Committee"),
        ("Bylaws: Quarterly Audit Charter", bylaws_text, "Quarterly Audit Charter"),
        ("Code of Conduct: MNPI", conduct_text, "Material Non-Public Information"),
        ("Code of Conduct: $100 gift cap", conduct_text, "$100"),
        ("Code of Conduct: Escalation Policy", conduct_text, "Escalation Policy"),
        ("Fee Schedule: Savings Plus $300/yr", fee_text, "$300/yr"),
        ("Fee Schedule: Basic Checking $200/yr", fee_text, "$200/yr"),
        ("Fee Schedule: Thanksgiving promo Nov 1-30 2025", fee_text, "Nov 1-30 2025"),
        ("WSP PDF: FINRA Rule 3110", wsp_text, "FINRA Rule 3110"),
        ("Rule Index: FINRA Rule 3110", index_text, "FINRA Rule 3110"),
        ("Rule Index: FINRA Rule 3310", index_text, "FINRA Rule 3310"),
        ("Rule Index: FINRA Rule 4511", index_text, "FINRA Rule 4511"),
        ("Rule Index: CAT reporting", index_text, "Consolidated Audit Trail"),
    ]
    for label, haystack, needle in required_checks:
        if needle not in haystack:
            errors.append(f"Missing required text [{needle}] for check: {label}")
        else:
            print(f"  [OK] {label}")

    print("=== 3. Verifying deliberate cross-document discrepancies ===")
    has_aml_5yr = "5-year" in aml_text and "FINRA Rule 4511" in aml_text
    has_wsp_3yr = "3-year AML recordkeeping" in wsp_text
    if has_aml_5yr and has_wsp_3yr:
        print("  [OK] Discrepancy A verified: WSP 3-year AML retention vs AML Policy 5-year / FINRA 4511")
    else:
        errors.append("Discrepancy A check failed (3-year WSP vs 5-year AML policy).")

    has_fee_300 = "Savings Plus" in fee_text and "$300/yr" in fee_text
    has_wsp_350 = "$350" in wsp_text and "Savings Plus" in wsp_text
    if has_fee_300 and has_wsp_350:
        print("  [OK] Discrepancy B verified: WSP $350 Savings Plus fee vs Fee Schedule $300/yr")
    else:
        errors.append("Discrepancy B check failed ($350 WSP vs $300/yr Fee Schedule).")

    print("=== 4. Scanning source files in regulatory_explorer/ for forbidden strings ===")
    text_suffixes = {".py", ".md", ".sh", ".toml", ".txt", ".example"}
    for candidate in sorted(ROOT_DIR.rglob("*")):
        if ".venv" in candidate.parts or "__pycache__" in candidate.parts:
            continue
        if candidate.is_file() and (
            candidate.suffix in text_suffixes or candidate.name == ".env.example"
        ):
            rel = candidate.relative_to(ROOT_DIR)
            content = candidate.read_text(encoding="utf-8", errors="replace")
            check_forbidden_strings(str(rel), content, errors)

    if errors:
        print("\nVERIFICATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("\nPASS: All 6 compliance assets, both deliberate discrepancies, and hygiene checks succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
