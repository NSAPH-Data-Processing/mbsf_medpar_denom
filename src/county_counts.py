import duckdb 
import pandas as pd
import argparse
import logging 


LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_county_counts(conn, denom_prefix, year, hosp_prefix, zip2county_xwalk_csv):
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
    ## Read zip2county_xwalk
    zip2county_xwalk = pd.read_csv(
        zip2county_xwalk_csv, 
        dtype = {'zip': str, 'county': str}
    )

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
                d.zip,
                CASE 
                    WHEN yod == {year} THEN 1 
                    ELSE 0 
                END AS dead,
                h.n_hosp
            FROM '{denom_prefix}_{year}.parquet' d
            LEFT JOIN per_bene_hosp h
            ON d.bene_id = h.bene_id AND d.year = h.year
        ),
        zip_counts AS (
            SELECT
                d.year,
                d.zip,
                COUNT(d.bene_id) AS n_bene,
                SUM(d.dead) AS n_dead,
                SUM(d.n_hosp) AS n_hosp
            FROM denom d
            GROUP BY 
                d.year,
                d.zip
        )
    """

    if year >= 2010:

        query = f"""
            {with_clause_query}
            ,
            county_counts AS (
                SELECT
                    z.year,
                    z.zip,
                    zc.county,
                    z.n_bene * zc.tot_ratio AS n_bene,
                    z.n_dead * zc.tot_ratio AS n_dead,
                    z.n_hosp * zc.tot_ratio AS n_hosp
                FROM zip_counts z
                INNER JOIN zip2county_xwalk zc
                ON 
                    z.zip = zc.zip AND
                    z.year = zc.year
                ORDER BY
                    z.year,
                    z.zip
            )
            SELECT 
                year,
                county,
                ROUND(SUM(n_bene), 0) AS n_bene,
                ROUND(SUM(n_dead), 0) AS n_dead,
                ROUND(SUM(n_hosp), 0) AS n_hosp
            FROM county_counts
            GROUP BY year, county
        """

    elif year < 2010:
        zip2county_xwalk_2010 = zip2county_xwalk[zip2county_xwalk['year'] == 2010]

        query = f"""
            {with_clause_query}
            ,
            county_counts AS (
                SELECT
                    z.year,
                    z.zip,
                    zc.county,
                    z.n_bene * zc.tot_ratio AS n_bene,
                    z.n_dead * zc.tot_ratio AS n_dead,
                    z.n_hosp * zc.tot_ratio AS n_hosp
                FROM zip_counts z
                INNER JOIN zip2county_xwalk_2010 zc
                ON 
                    z.zip = zc.zip
                ORDER BY
                    z.year,
                    z.zip
            )
            SELECT 
                year,
                county,
                ROUND(SUM(n_bene), 0) AS n_bene,
                ROUND(SUM(n_dead), 0) AS n_dead,
                ROUND(SUM(n_hosp), 0) AS n_hosp
            FROM county_counts
            GROUP BY year, county
        """
        
    LOGGER.info("query : \n" + query)
    df = conn.execute(query).fetchdf()

    return df 

def main(args) :

    conn = duckdb.connect()

    LOGGER.info("## Preparing counts ----")
    df = get_county_counts(conn, args.denom_prefix, args.year, args.hosp_prefix, args.zip2county_xwalk_csv)
    LOGGER.info(f"counts shape : {df.shape}")
    LOGGER.info(f"counts head : {df.head()}")

    LOGGER.info('## Writing counts denom ----')
    df = df.set_index(['year', 'county'])
    df.reset_index(inplace=True)
    output_file = f"{args.output_prefix}_{args.year}.parquet"
    df.to_parquet(output_file, engine='pyarrow', index=False)

    LOGGER.info(f"## Output file written to {output_file}")

    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year",
                        default = 2006,
                        type = int
                        )
    parser.add_argument("--denom_prefix",
                        default = "./data/output/mbsf_medpar_denom/mbsf_medpar_denom"
                        )
    parser.add_argument("--hosp_prefix",
                        default = "./data/output/mbsf_medpar_denom/medpar_hospitalizations"
                        )
    parser.add_argument("--output_prefix",
                        default = "./data/output/mbsf_medpar_denom/county_yearly/counts"
                        )
    parser.add_argument("--zip2county_xwalk_csv",
                        default = "./data/input/zip2county_master_xwalk/zip2county_master_xwalk_2010_2023_tot_ratio_one2few.csv"
                        )
    args = parser.parse_args()

    main(args)



