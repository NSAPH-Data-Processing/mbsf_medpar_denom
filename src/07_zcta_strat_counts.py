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


def get_zcta_strat_counts_yearly(
    denom_prefix,
    hosp_prefix,
    year,
    unique_zcta_prefix,
    fips2abbr,
):
    return f"""
        WITH denom AS (
            SELECT
                bene_id,
                year,
                zcta,
                CASE
                    WHEN yod = {year} THEN 1
                    ELSE 0
                END AS dead,
                CASE
                    WHEN age_dob BETWEEN 65 AND 75 THEN '[65,75]'
                    WHEN age_dob BETWEEN 76 AND 85 THEN '[76,85]'
                    WHEN age_dob BETWEEN 86 AND 95 THEN '[86,95]'
                    WHEN age_dob BETWEEN 96 AND 105 THEN '[96,105]'
                    WHEN age_dob BETWEEN 106 AND 115 THEN '[106,115]'
                    ELSE NULL
                END AS age_grp,
                sex,
                race,
                race_rti,
                dual,
                buyin
            FROM read_parquet('{denom_prefix}_{year}.parquet')
        ),
        hospitalizations AS (
            SELECT
                d.zcta,
                {year} AS year,
                CASE
                    WHEN d.age_dob BETWEEN 65 AND 75 THEN '[65,75]'
                    WHEN d.age_dob BETWEEN 76 AND 85 THEN '[76,85]'
                    WHEN d.age_dob BETWEEN 86 AND 95 THEN '[86,95]'
                    WHEN d.age_dob BETWEEN 96 AND 105 THEN '[96,105]'
                    WHEN d.age_dob BETWEEN 106 AND 115 THEN '[106,115]'
                    ELSE NULL
                END AS age_grp,
                d.sex,
                d.race,
                d.race_rti,
                d.dual,
                d.buyin,
                COUNT(*) AS n_hosp
            FROM read_parquet('{hosp_prefix}_*.parquet', union_by_name=True) AS h
            INNER JOIN read_parquet('{denom_prefix}_{year}.parquet') AS d
                ON h.bene_id = d.bene_id
            WHERE EXTRACT(YEAR FROM h.admission_date) = {year}
            GROUP BY d.zcta, age_grp, d.sex, d.race, d.race_rti, d.dual, d.buyin
        ),
        unique_zcta AS (
            SELECT
                uz.zcta,
                uz.year,
                fips.state_abb AS state
            FROM read_parquet('{unique_zcta_prefix}_{year}.parquet') AS uz
            LEFT JOIN read_parquet('{fips2abbr}') AS fips
                ON uz.county_state = fips.state_fips
        ),
        all_strata_zcta AS (
            SELECT
                z.zcta,
                z.state,
                z.year,
                age_grps.age_grp,
                sexes.sex,
                races.race,
                races_rti.race_rti,
                duals.dual,
                buyins.buyin
            FROM unique_zcta AS z
            CROSS JOIN (VALUES ('[65,75]'), ('[76,85]'), ('[86,95]'), ('[96,105]'), ('[106,115]')) AS age_grps(age_grp)
            CROSS JOIN (VALUES ('0'), ('1'), ('2')) AS sexes(sex)
            CROSS JOIN (VALUES ('0'), ('1'), ('2'), ('3'), ('4'), ('5'), ('6')) AS races(race)
            CROSS JOIN (VALUES ('0'), ('1'), ('2'), ('3'), ('4'), ('5'), ('6')) AS races_rti(race_rti)
            CROSS JOIN (VALUES (0), (1)) AS duals(dual)
            CROSS JOIN (VALUES (0), (1)) AS buyins(buyin)
        ),
        combined_data AS (
            SELECT
                a.zcta,
                a.state,
                a.year,
                a.age_grp,
                a.sex,
                a.race,
                a.race_rti,
                a.dual,
                a.buyin,
                COUNT(d.bene_id) AS n_bene,
                COALESCE(SUM(d.dead), 0) AS n_dead
            FROM all_strata_zcta a
            LEFT JOIN denom d
                ON a.zcta = d.zcta
               AND a.year = d.year
               AND a.age_grp = d.age_grp
               AND a.sex = d.sex
               AND a.race = d.race
               AND a.race_rti = d.race_rti
               AND a.dual = d.dual
               AND a.buyin = d.buyin
            GROUP BY
                a.zcta,
                a.state,
                a.year,
                a.age_grp,
                a.sex,
                a.race,
                a.race_rti,
                a.dual,
                a.buyin
        ),
        final_data AS (
            SELECT
                c.*,
                COALESCE(h.n_hosp, 0) AS n_hosp
            FROM combined_data c
            LEFT JOIN hospitalizations h
                ON c.zcta = h.zcta
               AND c.year = h.year
               AND c.age_grp = h.age_grp
               AND c.sex = h.sex
               AND c.race = h.race
               AND c.race_rti = h.race_rti
               AND c.dual = h.dual
               AND c.buyin = h.buyin
        )
        SELECT
            zcta,
            state,
            year,
            age_grp,
            sex,
            race,
            race_rti,
            dual,
            buyin,
            n_bene,
            n_dead,
            n_hosp
        FROM final_data
        ORDER BY zcta, state, year, age_grp, sex, race, race_rti, dual, buyin
    """


def get_zcta_strat_counts_daily(
    denom_prefix,
    hosp_prefix,
    year,
    unique_zcta_prefix,
):
    return f"""
        WITH death_summary AS (
            SELECT
                zcta,
                state,
                dod AS date,
                CASE
                    WHEN age_dob BETWEEN 65 AND 75 THEN '[65,75]'
                    WHEN age_dob BETWEEN 76 AND 85 THEN '[76,85]'
                    WHEN age_dob BETWEEN 86 AND 95 THEN '[86,95]'
                    WHEN age_dob BETWEEN 96 AND 105 THEN '[96,105]'
                    WHEN age_dob BETWEEN 106 AND 115 THEN '[106,115]'
                    ELSE NULL
                END AS age_grp,
                sex,
                race,
                race_rti,
                dual,
                buyin,
                COUNT(*) AS n_dead
            FROM read_parquet('{denom_prefix}_{year}.parquet')
            WHERE dod IS NOT NULL
              AND EXTRACT(YEAR FROM dod) = {year}
            GROUP BY zcta, state, date, age_grp, sex, race, race_rti, dual, buyin
        ),
        hosp_summary AS (
            SELECT
                d.zcta,
                d.state,
                h.admission_date AS date,
                CASE
                    WHEN d.age_dob BETWEEN 65 AND 75 THEN '[65,75]'
                    WHEN d.age_dob BETWEEN 76 AND 85 THEN '[76,85]'
                    WHEN d.age_dob BETWEEN 86 AND 95 THEN '[86,95]'
                    WHEN d.age_dob BETWEEN 96 AND 105 THEN '[96,105]'
                    WHEN d.age_dob BETWEEN 106 AND 115 THEN '[106,115]'
                    ELSE NULL
                END AS age_grp,
                d.sex,
                d.race,
                d.race_rti,
                d.dual,
                d.buyin,
                COUNT(*) AS n_hosp
            FROM read_parquet('{hosp_prefix}_*.parquet', union_by_name=True) AS h
            INNER JOIN read_parquet('{denom_prefix}_{year}.parquet') AS d
                ON h.bene_id = d.bene_id
            WHERE EXTRACT(YEAR FROM h.admission_date) = {year}
            GROUP BY d.zcta, d.state, date, age_grp, d.sex, d.race, d.race_rti, d.dual, d.buyin
        ),
        summary_table AS (
            SELECT
                COALESCE(d.zcta, h.zcta) AS zcta,
                COALESCE(d.state, h.state) AS state,
                COALESCE(d.date, h.date) AS date,
                COALESCE(d.age_grp, h.age_grp) AS age_grp,
                COALESCE(d.sex, h.sex) AS sex,
                COALESCE(d.race, h.race) AS race,
                COALESCE(d.race_rti, h.race_rti) AS race_rti,
                COALESCE(d.dual, h.dual) AS dual,
                COALESCE(d.buyin, h.buyin) AS buyin,
                COALESCE(d.n_dead, 0) AS n_dead,
                COALESCE(h.n_hosp, 0) AS n_hosp
            FROM death_summary d
            FULL OUTER JOIN hosp_summary h
                ON d.zcta = h.zcta
               AND d.state = h.state
               AND d.date = h.date
               AND d.age_grp = h.age_grp
               AND d.sex = h.sex
               AND d.race = h.race
               AND d.race_rti = h.race_rti
               AND d.dual = h.dual
               AND d.buyin = h.buyin
        ),
        unique_zcta AS (
            SELECT DISTINCT zcta
            FROM read_parquet('{unique_zcta_prefix}_{year}.parquet')
        )
        SELECT
            uz.zcta,
            cs.state,
            cs.date,
            cs.age_grp,
            cs.sex,
            cs.race,
            cs.race_rti,
            cs.dual,
            cs.buyin,
            cs.n_dead,
            cs.n_hosp
        FROM summary_table cs
        INNER JOIN unique_zcta AS uz
            ON cs.zcta = uz.zcta
        ORDER BY uz.zcta, cs.date
    """


@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    year = int(cfg.run.year)
    temporal_frequency = cfg.run.temporal_frequency
    output_file = cfg.run.get("output_file")

    if not output_file:
        if temporal_frequency == "yearly":
            output_file = os.path.join(
                cfg.datapaths.dirs.output.zcta.yearly,
                f"strat_counts_{year}.parquet",
            )
        elif temporal_frequency == "daily":
            output_file = os.path.join(
                cfg.datapaths.dirs.output.zcta.daily,
                f"strat_sparse_counts_{year}.parquet",
            )
        else:
            raise ValueError(f"Unsupported temporal_frequency: {temporal_frequency}")

    denom_prefix = f"{cfg.datapaths.dirs.output.denom}/denom"
    hosp_prefix = f"{cfg.datapaths.dirs.output.inpatient}/inpatient"

    unique_zcta_prefix = (
        f"{cfg.datapaths.dirs.input.geoboundaries}/us_uniqueid__census/zcta_yearly/"
        f"us_uniqueid__census__zcta_yearly_"
    )
    fips2abbr = f"{cfg.datapaths.dirs.input.geoboundaries}/fips2abbr/fips_xwalk.parquet"

    conn = duckdb.connect(f"duckpond_zcta_{year}_{temporal_frequency}.db")

    LOGGER.info(f"## Preparing {temporal_frequency} strat counts ----")

    if temporal_frequency == "yearly":
        query = get_zcta_strat_counts_yearly(
            denom_prefix,
            hosp_prefix,
            year,
            unique_zcta_prefix,
            fips2abbr,
        )
    elif temporal_frequency == "daily":
        query = get_zcta_strat_counts_daily(
            denom_prefix,
            hosp_prefix,
            year,
            unique_zcta_prefix,
        )
    else:
        raise ValueError(f"Unsupported temporal_frequency: {temporal_frequency}")

    conn.execute(f"CREATE TABLE zcta_strat_counts AS {query}")
    zcta_strat_counts = conn.table("zcta_strat_counts")

    LOGGER.info(f"zcta_strat_counts rows: {zcta_strat_counts.count('*').fetchone()}")
    LOGGER.info(f"zcta_strat_counts head: {zcta_strat_counts.limit(5).fetchdf()}")

    zcta_strat_counts.write_parquet(output_file)
    LOGGER.info(f"Output file written to {output_file}")

    conn.close()


if __name__ == "__main__":
    main()
