import json
import os
from pathlib import Path

import duckdb
import hydra
import matplotlib.pyplot as plt
import pandas as pd
from omegaconf import DictConfig


METRICS = [
    "hospitalizations",
    "unique_beneficiaries",
    "zcta_count",
    "county_count",
    "mortality_rows",
]

METRIC_LABELS = {
    "hospitalizations": "Number of hospitalizations",
    "unique_beneficiaries": "Unique number of beneficiaries",
    "zcta_count": "ZCTA counts",
    "county_count": "Number of counties",
    "mortality_rows": "Mortality rows",
}


def ensure_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def safe_exists(path):
    return bool(path) and os.path.exists(path)


def parquet_exists(path):
    return safe_exists(path) and str(path).endswith(".parquet")


def query_scalar(con, query):
    try:
        val = con.execute(query).fetchone()[0]
        if val is None:
            return None
        return int(val)
    except Exception:
        return None


def describe_columns(con, path):
    try:
        return con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{path}')"
        ).df()["column_name"].tolist()
    except Exception:
        return []


def find_col(cols, candidates):
    lower_map = {c.lower(): c for c in cols}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return None


from omegaconf import DictConfig, ListConfig


def get_years(cfg: DictConfig):
    year_value = cfg.run.year

    if year_value is None:
        return list(range(int(cfg.run.year_start), int(cfg.run.year_end) + 1))

    if isinstance(year_value, ListConfig):
        return [int(y) for y in year_value]

    if isinstance(year_value, (list, tuple)):
        return [int(y) for y in year_value]

    return [int(year_value)]

def build_paths(cfg: DictConfig):
    dirs = cfg.datapaths.dirs
    return {
        "denom_dir": str(dirs.output.denom),
        "inpatient_dir": str(dirs.output.inpatient),
        "zcta_yearly_dir": str(dirs.output.zcta.yearly),
        "county_yearly_dir": str(dirs.output.county.yearly),
        "mortality_dir": str(dirs.input.mbsf_mortality_denom),
    }


def get_mortality_count(con, mortality_path, year):
    if not parquet_exists(mortality_path):
        return None

    cols = describe_columns(con, mortality_path)
    bene_col = find_col(cols, ["bene_id", "BENE_ID"])
    dod_col = find_col(
        cols,
        [
            "dod"
        ],
    )

    if dod_col is None:
        return None

    parsed_dod = (
        f"COALESCE("
        f"TRY_CAST({dod_col} AS DATE), "
        f"TRY_STRPTIME(CAST({dod_col} AS VARCHAR), '%Y-%m-%d'), "
        f"TRY_STRPTIME(CAST({dod_col} AS VARCHAR), '%Y%m%d'), "
        f"TRY_STRPTIME(CAST({dod_col} AS VARCHAR), '%m/%d/%Y')"
        f")"
    )

    if bene_col is not None:
        query = f"""
        SELECT COUNT(DISTINCT {bene_col})
        FROM read_parquet('{mortality_path}')
        WHERE EXTRACT(YEAR FROM {parsed_dod}) = {year}
        """
    else:
        query = f"""
        SELECT COUNT(*)
        FROM read_parquet('{mortality_path}')
        WHERE EXTRACT(YEAR FROM {parsed_dod}) = {year}
        """

    return query_scalar(con, query)


def collect_year_metrics(con, year, paths):
    inpatient_path = os.path.join(paths["inpatient_dir"], f"inpatient_{year}.parquet")
    denom_path = os.path.join(paths["denom_dir"], f"denom_{year}.parquet")
    zcta_path = os.path.join(paths["zcta_yearly_dir"], f"counts_{year}.parquet")
    county_path = os.path.join(paths["county_yearly_dir"], f"counts_{year}.parquet")
    mortality_path = os.path.join(paths["mortality_dir"], f"denom_{year}.parquet")

    record = {
        "year": year,
        "files": {
            "inpatient": inpatient_path if safe_exists(inpatient_path) else None,
            "denom": denom_path if safe_exists(denom_path) else None,
            "zcta_yearly_counts": zcta_path if safe_exists(zcta_path) else None,
            "county_yearly_counts": county_path if safe_exists(county_path) else None,
            "mortality_denom": mortality_path if safe_exists(mortality_path) else None,
        },
        "metrics": {
            "hospitalizations": None,
            "unique_beneficiaries": None,
            "zcta_count": None,
            "county_count": None,
            "mortality_rows": None,
        },
    }

    if parquet_exists(inpatient_path):
        record["metrics"]["hospitalizations"] = query_scalar(
            con,
            f"SELECT COUNT(*) FROM read_parquet('{inpatient_path}')",
        )

    if parquet_exists(denom_path):
        cols = describe_columns(con, denom_path)
        bene_col = find_col(cols, ["bene_id", "BENE_ID"])
        if bene_col:
            record["metrics"]["unique_beneficiaries"] = query_scalar(
                con,
                f"SELECT COUNT(DISTINCT {bene_col}) FROM read_parquet('{denom_path}')",
            )
        else:
            record["metrics"]["unique_beneficiaries"] = query_scalar(
                con,
                f"SELECT COUNT(*) FROM read_parquet('{denom_path}')",
            )

    if parquet_exists(zcta_path):
        cols = describe_columns(con, zcta_path)
        zcta_col = find_col(cols, ["zcta", "ZCTA", "zcta5ce10", "zip", "zipcode"])
        if zcta_col:
            record["metrics"]["zcta_count"] = query_scalar(
                con,
                f"SELECT COUNT(DISTINCT {zcta_col}) FROM read_parquet('{zcta_path}')",
            )
        else:
            record["metrics"]["zcta_count"] = query_scalar(
                con,
                f"SELECT COUNT(*) FROM read_parquet('{zcta_path}')",
            )

    if parquet_exists(county_path):
        cols = describe_columns(con, county_path)
        county_col = find_col(cols, ["county", "county_fips", "geoid", "GEOID"])
        if county_col:
            record["metrics"]["county_count"] = query_scalar(
                con,
                f"SELECT COUNT(DISTINCT {county_col}) FROM read_parquet('{county_path}')",
            )
        else:
            record["metrics"]["county_count"] = query_scalar(
                con,
                f"SELECT COUNT(*) FROM read_parquet('{county_path}')",
            )

    record["metrics"]["mortality_rows"] = get_mortality_count(con, mortality_path, year)

    return record


def save_line_plot(df, metric, out_path):
    plot_df = df[["year", metric]].dropna().copy()
    if plot_df.empty:
        return None
    plt.figure(figsize=(8, 4.5))
    plt.plot(plot_df["year"], plot_df[metric], marker="o")
    plt.xlabel("Year")
    plt.ylabel(METRIC_LABELS[metric])
    plt.title(METRIC_LABELS[metric])
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()
    return out_path


def write_summary_md(out_path, df, plot_paths):
    lines = [
        "# QC Summary Report",
        "",
        "## Overview",
        "",
        f"- Years covered: {int(df['year'].min()) if not df.empty else 'NA'} to {int(df['year'].max()) if not df.empty else 'NA'}",
        f"- Total years with reports: {len(df)}",
        "",
        "## Metrics by year",
        "",
        "| Year | Hospitalizations | Unique Beneficiaries | ZCTA Counts | County Counts | Mortality Rows |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, row in df.sort_values("year").iterrows():
        lines.append(
            f"| {int(row['year'])} | {row['hospitalizations']} | {row['unique_beneficiaries']} | {row['zcta_count']} | {row['county_count']} | {row['mortality_rows']} |"
        )

    lines += ["", "## Top-level plots", ""]
    for metric in METRICS:
        path = plot_paths.get(metric)
        if path:
            lines.append(f"### {METRIC_LABELS[metric]}")
            lines.append("")
            lines.append(f"![]({Path(path).name})")
            lines.append("")

    Path(out_path).write_text("\n".join(lines))


@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    years = get_years(cfg)
    paths = build_paths(cfg)

    output_file = cfg.run.output_file
    qc_dir = os.path.dirname(output_file)
    os.makedirs(qc_dir, exist_ok=True)

    con = duckdb.connect()
    year_records = [collect_year_metrics(con, year, paths) for year in years]

    df = pd.DataFrame(
        [{"year": record["year"], **record["metrics"]} for record in year_records],
        columns=["year", *METRICS],
    ).sort_values("year")

    plot_paths = {}
    for metric in METRICS:
        plot_paths[metric] = save_line_plot(
            df, metric, os.path.join(qc_dir, f"{metric}.png")
        )

    summary_json = {
        "years": years,
        "qc_dir": qc_dir,
        "metrics": df.to_dict(orient="records"),
        "plots": {
            metric: os.path.basename(path) if path else None
            for metric, path in plot_paths.items()
        },
    }

    Path(output_file).write_text(json.dumps(year_records, indent=2))
    Path(os.path.join(qc_dir, "qc_summary.json")).write_text(
        json.dumps(summary_json, indent=2)
    )
    write_summary_md(os.path.join(qc_dir, "qc_summary.md"), df, plot_paths)

    con.close()
    print(f"QC outputs written to: {qc_dir}")

if __name__ == "__main__":
    main()