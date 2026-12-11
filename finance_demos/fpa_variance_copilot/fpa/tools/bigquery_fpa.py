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

"""Typed BigQuery SQL tools for Cymbal Bank FP&A variance analysis."""

from __future__ import annotations

from google.cloud import bigquery

from fpa.config import get_bigquery_dataset, get_bigquery_project


def _bq_client() -> tuple[bigquery.Client, str, str]:
    project_id = get_bigquery_project()
    dataset_id = get_bigquery_dataset()
    client = bigquery.Client(project=project_id or None)
    resolved_project = project_id or client.project
    return client, resolved_project, dataset_id


def get_quarter_bu_variance(
    quarter: str = "Q4 2026", threshold_pct: float = 5.0
) -> list[dict[str, str]]:
    """Compare actual revenue and opex against budget by business unit for one quarter.

    Args:
        quarter: Fiscal quarter label such as 'Q4 2026' or 'Q3 2026'.
        threshold_pct: Absolute percentage threshold to flag material variances (default 5.0).

    Returns:
        List of rows with business unit, account type, actuals, budget, variance USD,
        variance percentage, materiality flags, and favorability.
    """
    client, project_id, dataset_id = _bq_client()
    query = f"""
        SELECT
          business_unit,
          account_type,
          ROUND(SUM(actual_usd), 2) AS actual_usd,
          ROUND(SUM(budget_usd), 2) AS budget_usd,
          ROUND(SUM(actual_usd) - SUM(budget_usd), 2) AS variance_usd,
          ROUND(((SUM(actual_usd) - SUM(budget_usd)) / NULLIF(SUM(budget_usd), 0)) * 100, 2) AS variance_pct
        FROM `{project_id}.{dataset_id}.gl_actuals_budget`
        WHERE quarter = @quarter
        GROUP BY business_unit, account_type
        ORDER BY business_unit, account_type DESC
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("quarter", "STRING", quarter)]
    )
    results: list[dict[str, str]] = []
    for row in client.query(query, job_config=job_config).result():
        var_usd = float(row["variance_usd"])
        var_pct = float(row["variance_pct"])
        acct_type = str(row["account_type"])
        if acct_type == "REVENUE":
            favorability = "Favorable" if var_usd >= 0 else "Unfavorable"
        else:
            favorability = "Unfavorable" if var_usd > 0 else "Favorable"

        results.append(
            {
                "quarter": quarter,
                "business_unit": str(row["business_unit"]),
                "account_type": acct_type,
                "actual_usd": f"{float(row['actual_usd']):,.2f}",
                "budget_usd": f"{float(row['budget_usd']):,.2f}",
                "variance_usd": f"{var_usd:+,.2f}",
                "variance_pct": f"{var_pct:+.2f}%",
                "exceeds_pct_threshold": "YES" if abs(var_pct) > threshold_pct else "NO",
                "exceeds_500k_threshold": "YES" if abs(var_usd) > 500_000.0 else "NO",
                "favorability": favorability,
            }
        )
    return results


def get_account_breakdown(
    quarter: str = "Q4 2026", business_unit: str = "Commercial Banking", account_type: str = ""
) -> list[dict[str, str]]:
    """Return P&L account-level actuals, budget, and variance for one business unit and quarter.

    Args:
        quarter: Fiscal quarter label such as 'Q4 2026'.
        business_unit: Business unit name such as 'Commercial Banking', 'Retail Banking',
            'Wealth Management', or 'Treasury'.
        account_type: Optional filter 'REVENUE' or 'OPEX'. Leave empty for both.

    Returns:
        List of account-level P&L rows formatted as strings.
    """
    client, project_id, dataset_id = _bq_client()
    where_extra = "AND account_type = @account_type" if account_type else ""
    query = f"""
        SELECT
          account_type,
          account_name,
          ROUND(SUM(actual_usd), 2) AS actual_usd,
          ROUND(SUM(budget_usd), 2) AS budget_usd,
          ROUND(SUM(actual_usd) - SUM(budget_usd), 2) AS variance_usd,
          ROUND(((SUM(actual_usd) - SUM(budget_usd)) / NULLIF(SUM(budget_usd), 0)) * 100, 2) AS variance_pct
        FROM `{project_id}.{dataset_id}.gl_actuals_budget`
        WHERE quarter = @quarter AND business_unit = @business_unit {where_extra}
        GROUP BY account_type, account_name
        ORDER BY ABS(variance_usd) DESC
    """
    params = [
        bigquery.ScalarQueryParameter("quarter", "STRING", quarter),
        bigquery.ScalarQueryParameter("business_unit", "STRING", business_unit),
    ]
    if account_type:
        params.append(bigquery.ScalarQueryParameter("account_type", "STRING", account_type.upper()))

    job_config = bigquery.QueryJobConfig(query_parameters=params)
    rows: list[dict[str, str]] = []
    for row in client.query(query, job_config=job_config).result():
        rows.append(
            {
                "quarter": quarter,
                "business_unit": business_unit,
                "account_type": str(row["account_type"]),
                "account_name": str(row["account_name"]),
                "actual_usd": f"{float(row['actual_usd']):,.2f}",
                "budget_usd": f"{float(row['budget_usd']):,.2f}",
                "variance_usd": f"{float(row['variance_usd']):+,.2f}",
                "variance_pct": f"{float(row['variance_pct']):+.2f}%",
            }
        )
    return rows


def get_opex_vendor_drivers(
    quarter: str = "Q4 2026", business_unit: str = "Commercial Banking"
) -> list[dict[str, str]]:
    """Return vendor-level and cost-center opex variance drivers for one business unit and quarter.

    Args:
        quarter: Fiscal quarter label such as 'Q4 2026'.
        business_unit: Business unit name such as 'Commercial Banking'.

    Returns:
        List of vendor variance rows sorted by largest absolute variance first.
    """
    client, project_id, dataset_id = _bq_client()
    query = f"""
        SELECT
          cost_center,
          account_name,
          vendor_name,
          ROUND(SUM(actual_usd), 2) AS actual_usd,
          ROUND(SUM(budget_usd), 2) AS budget_usd,
          ROUND(SUM(variance_usd), 2) AS variance_usd,
          ANY_VALUE(variance_note) AS variance_note
        FROM `{project_id}.{dataset_id}.opex_vendors`
        WHERE quarter = @quarter AND business_unit = @business_unit
        GROUP BY cost_center, account_name, vendor_name
        ORDER BY ABS(variance_usd) DESC
    """
    job_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("quarter", "STRING", quarter),
            bigquery.ScalarQueryParameter("business_unit", "STRING", business_unit),
        ]
    )
    rows: list[dict[str, str]] = []
    for row in client.query(query, job_config=job_config).result():
        rows.append(
            {
                "quarter": quarter,
                "business_unit": business_unit,
                "cost_center": str(row["cost_center"]),
                "account_name": str(row["account_name"]),
                "vendor_name": str(row["vendor_name"]),
                "actual_usd": f"{float(row['actual_usd']):,.2f}",
                "budget_usd": f"{float(row['budget_usd']):,.2f}",
                "variance_usd": f"{float(row['variance_usd']):+,.2f}",
                "variance_note": str(row["variance_note"]),
            }
        )
    return rows


def get_revenue_drivers_summary(
    quarter: str = "Q4 2026", business_unit: str = ""
) -> list[dict[str, str]]:
    """Return earning assets, NIM (bps), loan/deposit volume, and fee account counts for one quarter.

    Args:
        quarter: Fiscal quarter label such as 'Q4 2026'.
        business_unit: Optional business unit filter. Leave empty for all business units.

    Returns:
        List of driver summary rows per business unit.
    """
    client, project_id, dataset_id = _bq_client()
    where_extra = "AND business_unit = @business_unit" if business_unit else ""
    query = f"""
        SELECT
          business_unit,
          ROUND(AVG(avg_earning_assets_usd), 2) AS avg_earning_assets_usd,
          ROUND(AVG(nim_bps_budget), 2) AS nim_bps_budget,
          ROUND(AVG(nim_bps_actual), 2) AS nim_bps_actual,
          ROUND(AVG(loan_volume_usd), 2) AS loan_volume_usd,
          ROUND(AVG(deposit_volume_usd), 2) AS deposit_volume_usd,
          CAST(ROUND(AVG(savings_plus_accounts)) AS INT64) AS savings_plus_accounts,
          CAST(ROUND(AVG(basic_checking_accounts)) AS INT64) AS basic_checking_accounts,
          ROUND(AVG(savings_plus_annual_fee_usd), 2) AS savings_plus_annual_fee_usd,
          ROUND(AVG(basic_checking_annual_fee_usd), 2) AS basic_checking_annual_fee_usd,
          ROUND(AVG(fx_usd_sgd_actual), 4) AS fx_usd_sgd_actual
        FROM `{project_id}.{dataset_id}.revenue_drivers`
        WHERE quarter = @quarter {where_extra}
        GROUP BY business_unit
        ORDER BY business_unit
    """
    params = [bigquery.ScalarQueryParameter("quarter", "STRING", quarter)]
    if business_unit:
        params.append(bigquery.ScalarQueryParameter("business_unit", "STRING", business_unit))
    job_config = bigquery.QueryJobConfig(query_parameters=params)
    rows: list[dict[str, str]] = []
    for row in client.query(query, job_config=job_config).result():
        rows.append(
            {
                "quarter": quarter,
                "business_unit": str(row["business_unit"]),
                "avg_earning_assets_usd": f"{float(row['avg_earning_assets_usd']):,.2f}",
                "nim_bps_budget": f"{float(row['nim_bps_budget']):.2f}",
                "nim_bps_actual": f"{float(row['nim_bps_actual']):.2f}",
                "loan_volume_usd": f"{float(row['loan_volume_usd']):,.2f}",
                "deposit_volume_usd": f"{float(row['deposit_volume_usd']):,.2f}",
                "savings_plus_accounts": str(int(row["savings_plus_accounts"])),
                "basic_checking_accounts": str(int(row["basic_checking_accounts"])),
                "savings_plus_annual_fee_usd": f"{float(row['savings_plus_annual_fee_usd']):.2f}",
                "basic_checking_annual_fee_usd": f"{float(row['basic_checking_annual_fee_usd']):.2f}",
                "fx_usd_sgd_actual": f"{float(row['fx_usd_sgd_actual']):.4f}",
            }
        )
    return rows


def list_available_scenarios() -> list[dict[str, str]]:
    """Return predefined stress-test scenarios stored in BigQuery scenario_inputs.

    Returns:
        List of predefined FP&A scenarios with shock parameters and descriptions.
    """
    client, project_id, dataset_id = _bq_client()
    query = f"""
        SELECT
          scenario_id,
          scenario_name,
          nim_shock_bps,
          volume_shock_pct,
          opex_shock_pct,
          fx_usd_sgd_shock_pct,
          description
        FROM `{project_id}.{dataset_id}.scenario_inputs`
        ORDER BY scenario_id
    """
    rows: list[dict[str, str]] = []
    for row in client.query(query).result():
        rows.append(
            {
                "scenario_id": str(row["scenario_id"]),
                "scenario_name": str(row["scenario_name"]),
                "nim_shock_bps": f"{float(row['nim_shock_bps']):+.2f}",
                "volume_shock_pct": f"{float(row['volume_shock_pct']):+.2f}%",
                "opex_shock_pct": f"{float(row['opex_shock_pct']):+.2f}%",
                "fx_usd_sgd_shock_pct": f"{float(row['fx_usd_sgd_shock_pct']):+.2f}%",
                "description": str(row["description"]),
            }
        )
    return rows
