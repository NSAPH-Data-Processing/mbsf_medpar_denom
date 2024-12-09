import duckdb
import argparse
import logging 


LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_county_counts(denom_prefix, year, hosp_prefix, zcta2county_prefix):
    """
    SQL query to generate county-level enrollment counts, 
    mortality counts and hospitalization counts
    for a given year by bringing together ffs-denominator and hospitalization data.

    query : str
        A SQL query that aggregates the following:
        - Counts of unique beneficiaries (`n_bene`) stratified by `year`, `county`, and
          `state`.
        - Sum of deceased beneficiaries (`n_dead`) for the specified year.
        - Sum of hospitalizations (`n_hosp`) using the hospitalization data for the specified year.
        
        The query groups the data by `year` and `county` to provide the total enrollment, mortality and hospitalization counts.
    """

    ## Preparing query----
    with_clause_query = f"""
        WITH per_bene_hosp AS (
            SELECT 
                bene_id,
                year,
                COUNT(bene_id) AS n_hosp
            FROM '{hosp_prefix}_{year}.parquet'
            GROUP BY 
                bene_id, 
                year
        ),
        denom AS (
            SELECT 
                d.bene_id,
                d.year,
                d.zcta,
                CASE 
                    WHEN yod == {year} THEN 1 
                    ELSE 0 
                END AS dead,
                COALESCE(h.n_hosp, 0) AS n_hosp
            FROM '{denom_prefix}_{year}.parquet' d
            LEFT JOIN per_bene_hosp h
            ON d.bene_id = h.bene_id AND d.year = h.year
        ),
        zcta_counts AS (
            SELECT
                d.year,
                d.zcta,
                COUNT(d.bene_id) AS n_bene,
                SUM(d.dead) AS n_dead,
                SUM(d.n_hosp) AS n_hosp
            FROM denom d
            GROUP BY 
                d.year,
                d.zcta
        )
    """

    if year >= 2010:

        query = f"""
            {with_clause_query}
            ,
            county_counts AS (
                SELECT
                    z.year,
                    z.zcta,
                    zc.county,
                    z.n_bene * (zc.pop_pct/100) AS n_bene,
                    z.n_dead * (zc.pop_pct/100) AS n_dead,
                    z.n_hosp * (zc.pop_pct/100) AS n_hosp
                FROM zcta_counts z
                INNER JOIN '{zcta2county_prefix}_{year}.parquet' zc
                ON 
                    z.zcta = zc.zcta AND
                    z.year = zc.year
                ORDER BY
                    z.year,
                    z.zcta
            )
            SELECT 
                year,
                county,
                ROUND(SUM(n_bene), 0) AS n_bene,
                ROUND(SUM(n_dead), 0) AS n_dead,
                ROUND(SUM(n_hosp), 0) AS n_hosp
            FROM county_counts
            GROUP BY year, county
            ORDER BY year, county
        """

    elif year < 2010:
        year = 2010

        query = f"""
            {with_clause_query}
            ,
            county_counts AS (
                SELECT
                    z.year,
                    z.zcta,
                    zc.county,
                    z.n_bene * (zc.pop_pct/100) AS n_bene,
                    z.n_dead * (zc.pop_pct/100) AS n_dead,
                    z.n_hosp * (zc.pop_pct/100) AS n_hosp
                FROM zcta_counts z
                INNER JOIN '{zcta2county_prefix}_{year}.parquet' zc
                ON 
                    z.zcta = zc.zcta
                ORDER BY
                    z.year,
                    z.zcta
            )
            SELECT 
                year,
                county,
                ROUND(SUM(n_bene), 0) AS n_bene,
                ROUND(SUM(n_dead), 0) AS n_dead,
                ROUND(SUM(n_hosp), 0) AS n_hosp
            FROM county_counts
            GROUP BY year, county
            ORDER BY year, county
        """
    return query

def main(args) :

    conn = duckdb.connect()

    LOGGER.info("## Preparing counts ----")
    query = get_county_counts(args.denom_prefix, args.year, args.hosp_prefix, args.zcta2county_prefix)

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
    parser.add_argument("--output_prefix",
                        default = "data/output/mbsf_medpar_denom/county_yearly/counts"
                        )
    parser.add_argument("--zcta2county_prefix",
                        default = "data/input/zcta2county/zcta2county__census__yearly_"
                        )
    args = parser.parse_args()

    main(args)



