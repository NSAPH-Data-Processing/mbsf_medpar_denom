import duckdb
import argparse
import logging 


LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_county_counts(denom_prefix, year, hosp_prefix, zcta_prefix, zcta2county_prefix):
    """
    SQL query to generate county-level enrollment counts, 
    mortality counts and hospitalization counts
    for a given year by bringing together ffs-denominator and hospitalization data.

    query : str
        A SQL query that aggregates the following:
        - Counts of unique beneficiaries (`n_bene`) stratified by `year` and `county`.
        - Sum of deceased beneficiaries (`n_dead`) for the specified year.
        - Sum of hospitalizations (`n_hosp`) using the hospitalization data for the specified year.
        
        The query groups the data by `year` and `county` to provide the total enrollment, mortality and hospitalization counts.
    """

    ## Preparing query----
    conn = duckdb.connect()
    schema_info = conn.execute(f"DESCRIBE SELECT * FROM '{zcta_prefix}_{year}.parquet'").fetchall()
    cols = [row[0] for row in schema_info]

    aggregations = [
        f"SUM(z.{col} * (zc.pop_pct / 100)) AS {col}"
        for col in cols if col not in ["zcta", "year"]
        ]

    aggregations_str = ",\n        ".join(aggregations)

    query = f"""
        WITH zcta_counts AS ( 
            SELECT *
            FROM '{zcta_prefix}_{year}.parquet'
        ),
        county_counts AS (
            SELECT
                zc.year,
                zc.county,
                {aggregations_str}
            FROM zcta_counts z
            FULL OUTER JOIN '{zcta2county_prefix}_{year}.parquet' zc
            ON z.zcta = zc.zcta
            GROUP BY zc.year, zc.county
        )
        SELECT 
            c.year,
            c.county,
            COALESCE(ROUND(c.n_bene, 0),0) AS n_bene,
            COALESCE(ROUND(c.n_dead, 0),0) AS n_dead,
            c.female_pct,
            c.dual_pct,
            c.mean_age,
            c.age_65_75_pct,
            c.age_76_85_pct,
            c.age_86_95_pct,
            c.age_96_100_pct,
            c.race_white_pct,
            c.race_black_pct,
            c.race_hispanic_pct,
            c.race_asian_pct,
            COALESCE(ROUND(c.n_hosp, 0),0) AS n_hosp,
            c.hosp_rate,
            c.death_rate
        FROM county_counts c
        ORDER BY c.year, c.county
        ;
    """
    return query

def main(args) :

    conn = duckdb.connect()

    LOGGER.info("## Preparing counts ----")
    query = get_county_counts(args.denom_prefix, args.year, args.hosp_prefix, args.zcta_prefix, args.zcta2county_prefix)

    conn.execute(f"""
        CREATE TABLE county_yearly_counts AS
        {query}
    """)

    county_yearly_counts = conn.table("county_yearly_counts")

    LOGGER.info(f"""
        county_yearly_counts rows: 
        {county_yearly_counts.count("*").fetchone()}
    """)
    LOGGER.info(f"""
        county_yearly_counts head: {county_yearly_counts.limit(5).fetchdf()}
    """)

    LOGGER.info('## Writing output ----')
    output_file = f"{args.output_prefix}_{args.year}.parquet"
    county_yearly_counts.write_parquet(output_file)

    LOGGER.info(f"## Output file written to {output_file}")

    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year",
                        default = 2006,
                        type = int
                        )
    parser.add_argument("--denom_prefix",
                        default = "data/output/mbsf_medpar_denom/denom"
                        )
    parser.add_argument("--hosp_prefix",
                        default = "data/output/mbsf_medpar_denom/inpatient"
                        )
    parser.add_argument("--zcta_prefix",
                        default = "data/output/mbsf_medpar_denom/zcta_yearly/counts"
                        )
    parser.add_argument("--output_prefix",
                        default = "data/output/mbsf_medpar_denom/county_yearly/counts"
                        )
    parser.add_argument("--zcta2county_prefix",
                        default = "data/input/zcta2county/zcta2county__census__yearly_"
                        )
    args = parser.parse_args()

    main(args)



