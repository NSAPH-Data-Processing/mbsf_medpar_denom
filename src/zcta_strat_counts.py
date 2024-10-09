import duckdb 
import argparse
import logging 


LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_strat_counts_query(denom_prefix, year, hosp_prefix, unique_zcta_prefix):
    """
    SQL query to generate stratified zcta-level enrollment counts, 
    mortality counts and hospitalization counts
    for a given year by bringing together ffs-denominator and hospitalization data.

    query : str
        A SQL query that aggregates the following:
        - Counts of unique beneficiaries (`n_bene`) stratified by `year`, `zcta`, `state`, `age_grp`, `sex`, `race`, and `dual`.
        - Sum of deceased beneficiaries (`n_dead`) for the specified year.
        - Sum of hospitalizations (`n_hosp`) using the hospitalization data for the specified year.
        
        The query groups the data by `year`, `zcta`, `state`, `age_grp`, `sex`, `race`, 
        and `dual` to provide the total enrollment counts and hospitalizations.
    """
    ## Preparing query----
    query = f"""
        WITH denom AS (
            SELECT 
                bene_id,
                year,
                zcta,
                state,
                CASE 
                    WHEN yod == {year} THEN 1 
                    ELSE 0 
                END AS dead,
                CASE 
                    WHEN age_dob >= 65 AND age_dob <= 75 THEN '[65,75]'
                    WHEN age_dob >= 76 AND age_dob <= 85 THEN '[76,85]'
                    WHEN age_dob >= 86 AND age_dob <= 95 THEN '[86,95]'
                    WHEN age_dob >= 96 AND age_dob <= 100 THEN '[96,100]'
                ELSE NULL
                END AS age_grp,
                sex,
                race,
                --race_rti,
                dual
            FROM '{denom_prefix}_{year}.parquet'
            ),
            hospitalization AS (
                SELECT 
                    bene_id,
                    year,
                    count(bene_id) AS n_hosp
                FROM '{hosp_prefix}_{year}.parquet'
                GROUP BY 
                    bene_id, 
                    year
            ),
            unique_zcta AS (
                SELECT
                    zcta,
                    census_edition
                FROM '{unique_zcta_prefix}.parquet'
                WHERE census_edition = 'ZCTA5CE20'
                )
            SELECT
                u.zcta,
                COALESCE(CAST(d.year AS int),{year}) AS year,
                d.state,
                d.age_grp,
                COALESCE(CAST(d.sex AS int),0) AS sex,
                COALESCE(CAST(d.race AS int),0) AS race,
                COALESCE(d.dual,0) AS dual,
                COUNT(d.bene_id) AS n_bene,
                COALESCE(SUM(d.dead),0) AS n_dead,
                COALESCE(SUM(h.n_hosp),0) AS n_hosp
            FROM unique_zcta u
            LEFT JOIN denom d
            ON u.zcta = d.zcta
            LEFT JOIN hospitalization h 
            ON d.bene_id = h.bene_id AND d.year = h.year
            GROUP BY 
                d.year,
                u.zcta,
                d.state,
                d.age_grp,
                d.sex,
                d.race,
                d.dual
    """
    return query 

def main(args) :

    conn = duckdb.connect()

    LOGGER.info("## Preparing counts ----")
    query = get_strat_counts_query(args.denom_prefix, args.year, args.hosp_prefix, args.unique_zcta_prefix)

    conn.execute(f"""
        CREATE TABLE zcta_strat_counts AS
        {query}
    """)
    zcta_strat_counts = conn.table("zcta_strat_counts")

    LOGGER.info(f"""
        zcta_strat_counts rows: 
        {zcta_strat_counts.count("*").fetchone()}
    """)
    LOGGER.info(f"""
        zcta_strat_counts head: {zcta_strat_counts.limit(5).fetchdf()}
    """)

    LOGGER.info("## Writing output ----")
    output_file = f"{args.output_prefix}_{args.year}.parquet"
    zcta_strat_counts.write_parquet(output_file)

    LOGGER.info(f"## Output file written to {output_file}")

    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year",
                        default = 2015,
                        type = int
                        )
    parser.add_argument("--denom_prefix",
                        default = "./data/output/mbsf_medpar_denom/mbsf_medpar_denom"
                        )
    parser.add_argument("--hosp_prefix",
                        default = "./data/output/mbsf_medpar_denom/medpar_hospitalizations")
    parser.add_argument("--unique_zcta_prefix",
                        default="./data/input/xwalk/unique_zcta"
                        )
    parser.add_argument("--output_prefix",
                        default = "./data/output/mbsf_medpar_denom/zcta_yearly/strat_counts"
                        )
    args = parser.parse_args()

    main(args)



