import duckdb
import logging
import os
from omegaconf import DictConfig
import hydra

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

def get_county_counts_yearly(denom_prefix, hosp_prefix, unique_county_prefix, year, fips2abbr):
    return f"""
        WITH denom AS (
            SELECT
                bene_id,
                county,
                year,
                sex,
                dual,
                race,
                race_rti,
                age_dob AS age,
                CASE
                    WHEN EXTRACT(YEAR FROM dod) = {year} THEN 1
                    ELSE 0
                END AS dead
            FROM read_parquet('{denom_prefix}_{year}.parquet')
        ),
        hosp AS (
            SELECT
                h.bene_id,
                d.year,
                COUNT(*) AS n_hosp
            FROM read_parquet('{hosp_prefix}_{year}.parquet') AS h
            INNER JOIN read_parquet('{denom_prefix}_{year}.parquet') AS d
                ON h.bene_id = d.bene_id
            WHERE h.admission_year = {year}
            GROUP BY h.bene_id, d.year
        ),
        summary_table AS (
            SELECT
                d.county,
                d.year,
                AVG(CASE WHEN d.sex = 2 THEN 1.0 ELSE 0 END) AS female_pct,
                AVG(CASE WHEN d.dual = 1 THEN 1.0 ELSE 0 END) AS dual_pct,
                AVG(d.age) AS mean_age,
                AVG(CASE WHEN d.age BETWEEN 65 AND 75 THEN 1.0 ELSE 0 END) AS age_65_75_pct,
                AVG(CASE WHEN d.age BETWEEN 76 AND 85 THEN 1.0 ELSE 0 END) AS age_76_85_pct,
                AVG(CASE WHEN d.age BETWEEN 86 AND 95 THEN 1.0 ELSE 0 END) AS age_86_95_pct,
                AVG(CASE WHEN d.age BETWEEN 96 AND 105 THEN 1.0 ELSE 0 END) AS age_96_105_pct,
                AVG(CASE WHEN d.age BETWEEN 106 AND 115 THEN 1.0 ELSE 0 END) AS age_106_115_pct,
                AVG(CASE WHEN d.race = 1 THEN 1.0 ELSE 0 END) AS race_white_pct,
                AVG(CASE WHEN d.race = 2 THEN 1.0 ELSE 0 END) AS race_black_pct,
                AVG(CASE WHEN d.race = 5 THEN 1.0 ELSE 0 END) AS race_hispanic_pct,
                AVG(CASE WHEN d.race = 4 THEN 1.0 ELSE 0 END) AS race_asian_pct,
                AVG(CASE WHEN d.race_rti = '0' THEN 1.0 ELSE 0 END) AS race_rti_unknown_pct,
                AVG(CASE WHEN d.race_rti = '1' THEN 1.0 ELSE 0 END) AS race_rti_white_pct,
                AVG(CASE WHEN d.race_rti = '2' THEN 1.0 ELSE 0 END) AS race_rti_black_pct,
                AVG(CASE WHEN d.race_rti = '3' THEN 1.0 ELSE 0 END) AS race_rti_other_pct,
                AVG(CASE WHEN d.race_rti = '4' THEN 1.0 ELSE 0 END) AS race_rti_asian_pct,
                AVG(CASE WHEN d.race_rti = '5' THEN 1.0 ELSE 0 END) AS race_rti_hispanic_pct,
                AVG(CASE WHEN d.race_rti = '6' THEN 1.0 ELSE 0 END) AS race_rti_ai_an_pct,
                COUNT(d.bene_id) AS n_bene,
                SUM(d.dead) AS n_dead,
                SUM(d.dead)::FLOAT / COUNT(d.bene_id) AS death_rate,
                COALESCE(SUM(h.n_hosp), 0) AS n_hosp,
                COALESCE(SUM(h.n_hosp), 0)::FLOAT / COUNT(d.bene_id) AS hosp_rate
            FROM denom d
            LEFT JOIN hosp h
                ON d.bene_id = h.bene_id
               AND d.year = h.year
            GROUP BY d.county, d.year
        ),
        county_mapped AS (
            SELECT
                c.county,
                c.year,
                fips.state_abb AS state
            FROM read_parquet('{unique_county_prefix}_{year}.parquet') AS c
            LEFT JOIN read_parquet('{fips2abbr}') AS fips
                ON c.state = fips.state_fips
        )
        SELECT
            c.county,
            c.state,
            c.year,
            COALESCE(s.n_bene, 0) AS n_bene,
            COALESCE(s.n_dead, 0) AS n_dead,
            s.female_pct,
            s.dual_pct,
            s.mean_age,
            s.age_65_75_pct,
            s.age_76_85_pct,
            s.age_86_95_pct,
            s.age_96_105_pct,
            s.age_106_115_pct,
            s.race_white_pct,
            s.race_black_pct,
            s.race_hispanic_pct,
            s.race_asian_pct,
            s.race_rti_unknown_pct,
            s.race_rti_white_pct,
            s.race_rti_black_pct,
            s.race_rti_other_pct,
            s.race_rti_asian_pct,
            s.race_rti_hispanic_pct,
            s.race_rti_ai_an_pct,
            COALESCE(s.n_hosp, 0) AS n_hosp,
            s.hosp_rate,
            s.death_rate
        FROM county_mapped AS c
        FULL OUTER JOIN summary_table s
            ON c.county = s.county
           AND c.year = s.year
        WHERE c.county IS NOT NULL
    """


def get_county_counts_daily(denom_prefix, hosp_prefix, unique_county_prefix, year, fips2abbr):
    return f"""
        WITH death_summary AS (
            SELECT
                county,
                dod AS date,
                year,
                COUNT(*) AS n_dead
            FROM read_parquet('{denom_prefix}_{year}.parquet')
            WHERE dod IS NOT NULL
              AND EXTRACT(YEAR FROM dod) = {year}
            GROUP BY county, date, year
        ),
        hosp_summary AS (
            SELECT
                d.county,
                h.admission_date AS date,
                d.year,
                COUNT(*) AS n_hosp
            FROM read_parquet('{hosp_prefix}_{year}.parquet') AS h
            INNER JOIN read_parquet('{denom_prefix}_{year}.parquet') AS d
                ON h.bene_id = d.bene_id
            WHERE h.admission_year = {year}
            GROUP BY d.county, h.admission_date, d.year
        ),
        summary_table AS (
            SELECT
                COALESCE(d.county, h.county) AS county,
                COALESCE(d.date, h.date) AS date,
                COALESCE(d.year, h.year) AS year,
                COALESCE(d.n_dead, 0) AS n_dead,
                COALESCE(h.n_hosp, 0) AS n_hosp
            FROM death_summary d
            FULL OUTER JOIN hosp_summary h
                ON d.county = h.county
               AND d.date = h.date
               AND d.year = h.year
        ),
        unique_county AS (
            SELECT DISTINCT
                uc.county,
                uc.year,
                fips.state_abb AS state
            FROM read_parquet('{unique_county_prefix}_{year}.parquet') AS uc
            LEFT JOIN read_parquet('{fips2abbr}') AS fips
                ON uc.state = fips.state_fips
        ),
        all_dates AS (
            SELECT UNNEST(GENERATE_SERIES(
                DATE '{year}-01-01',
                DATE '{year}-12-31',
                INTERVAL '1 day'
            ))::DATE AS date
        ),
        all_county_dates AS (
            SELECT c.county, c.state, d.date, c.year
            FROM unique_county AS c
            CROSS JOIN all_dates d
        )
        SELECT
            a.county,
            a.state,
            a.year,
            a.date,
            COALESCE(s.n_dead, 0) AS n_dead,
            COALESCE(s.n_hosp, 0) AS n_hosp
        FROM all_county_dates a
        LEFT JOIN summary_table s
            ON a.county = s.county
           AND a.date = s.date
           AND a.year = s.year
        WHERE a.county IS NOT NULL
        ORDER BY a.county, a.date
    """


@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    year = int(cfg.run.year)
    temporal_frequency = cfg.run.temporal_frequency
    output_file = cfg.run.get("output_file")

    if not output_file:
        if temporal_frequency == "yearly":
            output_file = os.path.join(
                cfg.datapaths.dirs.output.county.yearly,
                f"counts_{year}.parquet",
            )
        elif temporal_frequency == "daily":
            output_file = os.path.join(
                cfg.datapaths.dirs.output.county.daily,
                f"counts_{year}.parquet",
            )
        else:
            raise ValueError(f"Unsupported temporal_frequency: {temporal_frequency}")

    denom_prefix = f"{cfg.datapaths.dirs.output.denom}/denom"
    hosp_prefix = f"{cfg.datapaths.dirs.output.inpatient}/inpatient"
    unique_county_prefix = (
        f"{cfg.datapaths.dirs.input.geoboundaries}/us_uniqueid__census/county_yearly/"
        f"us_uniqueid__census__county_yearly_"
    )
    fips2abbr = f"{cfg.datapaths.dirs.input.geoboundaries}/fips2abbr/fips_xwalk.parquet"

    conn = duckdb.connect()

    LOGGER.info(f"## Preparing {temporal_frequency} counts ----")

    if temporal_frequency == "yearly":
        query = get_county_counts_yearly(
            denom_prefix, hosp_prefix, unique_county_prefix, year, fips2abbr
        )
    elif temporal_frequency == "daily":
        query = get_county_counts_daily(
            denom_prefix, hosp_prefix, unique_county_prefix, year, fips2abbr
        )
    else:
        raise ValueError(f"Unsupported temporal_frequency: {temporal_frequency}")

    conn.execute(f"CREATE TABLE county_counts AS {query}")
    county_counts = conn.table("county_counts")

    LOGGER.info(f"county_counts rows: {county_counts.count('*').fetchone()}")
    LOGGER.info(f"county_counts head: {county_counts.limit(5).fetchdf()}")

    LOGGER.info("## Writing output ----")
    county_counts.write_parquet(output_file)
    LOGGER.info(f"## output file written to {output_file}")

    conn.close()


if __name__ == "__main__":
    main()