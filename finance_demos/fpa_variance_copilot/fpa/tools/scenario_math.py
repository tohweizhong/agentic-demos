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

"""Deterministic Python sensitivity math backed by BigQuery baseline earning assets and opex."""

from __future__ import annotations

from google.cloud import bigquery

from fpa.config import get_bigquery_dataset, get_bigquery_project


def simulate_pnl_shock(
    quarter: str = "Q4 2026",
    nim_delta_bps: float = -50.0,
    volume_delta_pct: float = 0.0,
    opex_delta_pct: float = 0.0,
) -> list[dict[str, str]]:
    """Simulate annualized and quarterly P&L impact of NIM, volume, and opex shocks.

    Args:
        quarter: Baseline quarter used to read earning assets and opex (default 'Q4 2026').
        nim_delta_bps: Parallel shift in net interest margin in basis points (for example -50.0).
        volume_delta_pct: Percentage shift in average earning assets (for example 8.0 for +8%).
        opex_delta_pct: Percentage shift in operating expenses (for example 2.0 for +2%).

    Returns:
        List of per-business-unit rows plus a Total Cymbal Bank summary row.
    """
    project_id = get_bigquery_project()
    dataset_id = get_bigquery_dataset()
    client = bigquery.Client(project=project_id or None)
    resolved_project = project_id or client.project

    query = f"""
        WITH rev AS (
          SELECT
            business_unit,
            AVG(avg_earning_assets_usd) AS avg_earning_assets_usd,
            AVG(nim_bps_actual) AS nim_bps_actual
          FROM `{resolved_project}.{dataset_id}.revenue_drivers`
          WHERE quarter = @quarter
          GROUP BY business_unit
        ),
        opx AS (
          SELECT
            business_unit,
            SUM(actual_usd) * 4.0 AS annualized_opex_usd
          FROM `{resolved_project}.{dataset_id}.gl_actuals_budget`
          WHERE quarter = @quarter AND account_type = 'OPEX'
          GROUP BY business_unit
        )
        SELECT
          rev.business_unit,
          rev.avg_earning_assets_usd,
          rev.nim_bps_actual,
          opx.annualized_opex_usd
        FROM rev
        JOIN opx USING (business_unit)
        ORDER BY rev.business_unit
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("quarter", "STRING", quarter)]
    )

    rows: list[dict[str, str]] = []
    tot_ea = 0.0
    tot_base_nii = 0.0
    tot_nii_impact = 0.0
    tot_opex_impact = 0.0
    tot_net_impact = 0.0

    for row in client.query(query, job_config=job_config).result():
        bu = str(row["business_unit"])
        ea = float(row["avg_earning_assets_usd"])
        nim_base = float(row["nim_bps_actual"])
        ann_opex = float(row["annualized_opex_usd"])

        base_nii = ea * (nim_base / 10_000.0)
        shocked_ea = ea * (1.0 + volume_delta_pct / 100.0)
        shocked_nim = nim_base + nim_delta_bps
        shocked_nii = shocked_ea * (shocked_nim / 10_000.0)

        nii_impact_ann = round(shocked_nii - base_nii, 2)
        nii_impact_qtr = round(nii_impact_ann / 4.0, 2)
        opex_impact_ann = round(ann_opex * (opex_delta_pct / 100.0), 2)
        net_impact_ann = round(nii_impact_ann - opex_impact_ann, 2)
        net_impact_qtr = round(net_impact_ann / 4.0, 2)

        tot_ea += ea
        tot_base_nii += base_nii
        tot_nii_impact += nii_impact_ann
        tot_opex_impact += opex_impact_ann
        tot_net_impact += net_impact_ann

        rows.append(
            {
                "business_unit": bu,
                "baseline_quarter": quarter,
                "avg_earning_assets_usd": f"{ea:,.2f}",
                "baseline_nim_bps": f"{nim_base:.2f}",
                "shocked_nim_bps": f"{shocked_nim:.2f}",
                "baseline_annual_nii_usd": f"{base_nii:,.2f}",
                "annualized_nii_impact_usd": f"{nii_impact_ann:+,.2f}",
                "quarterly_nii_impact_usd": f"{nii_impact_qtr:+,.2f}",
                "annualized_opex_impact_usd": f"{opex_impact_ann:+,.2f}",
                "annualized_net_operating_impact_usd": f"{net_impact_ann:+,.2f}",
                "quarterly_net_operating_impact_usd": f"{net_impact_qtr:+,.2f}",
            }
        )

    rows.append(
        {
            "business_unit": "Total Cymbal Bank",
            "baseline_quarter": quarter,
            "avg_earning_assets_usd": f"{tot_ea:,.2f}",
            "baseline_nim_bps": f"{(tot_base_nii / tot_ea) * 10_000.0:.2f}" if tot_ea else "0.00",
            "shocked_nim_bps": f"{((tot_base_nii / tot_ea) * 10_000.0 + nim_delta_bps):.2f}" if tot_ea else "0.00",
            "baseline_annual_nii_usd": f"{tot_base_nii:,.2f}",
            "annualized_nii_impact_usd": f"{tot_nii_impact:+,.2f}",
            "quarterly_nii_impact_usd": f"{(tot_nii_impact / 4.0):+,.2f}",
            "annualized_opex_impact_usd": f"{tot_opex_impact:+,.2f}",
            "annualized_net_operating_impact_usd": f"{tot_net_impact:+,.2f}",
            "quarterly_net_operating_impact_usd": f"{(tot_net_impact / 4.0):+,.2f}",
        }
    )
    return rows
