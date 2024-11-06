import duckdb
import argparse
import logging

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_zcta_yearly_counts(denom_prefix, hosp_prefix, year):
    query = f"""
        WITH denom AS (
            SELECT
                bene_id,
                zcta,
                year,
                sex,
                dual,
                race,
                age_dob AS age,
                CASE
                    WHEN EXTRACT(YEAR FROM dod) == year THEN 1 
                    ELSE 0
                END AS dead
            FROM
                '{denom_prefix}_{year}.parquet'
        ), 
        hosp AS (
            SELECT 
                bene_id,
                year,
                COUNT(bene_id) AS n_hosp
            FROM '{hosp_prefix}_{year}.parquet'
            GROUP BY 
                bene_id, 
                year
        ),
        summary_table AS ( 
            SELECT
                d.zcta,
                d.year,
                AVG(CASE WHEN d.sex = 2 THEN 1.0 ELSE 0 END) AS female_pct,
                AVG(CASE WHEN d.dual = 1 THEN 1.0 ELSE 0 END) AS dual_pct,
                AVG(d.age) AS mean_age,
                AVG(CASE WHEN d.age >= 65 AND d.age <= 75 THEN 1.0 ELSE 0 END) AS age_65_75_pct,
                AVG(CASE WHEN d.age >= 76 AND d.age <= 85 THEN 1.0 ELSE 0 END) AS age_76_85_pct,
                AVG(CASE WHEN d.age >= 86 AND d.age <= 95 THEN 1.0 ELSE 0 END) AS age_86_95_pct,
                AVG(CASE WHEN d.age >= 96 AND d.age <= 100 THEN 1.0 ELSE 0 END) AS age_96_100_pct,
                AVG(CASE WHEN d.race = 1 THEN 1.0 ELSE 0 END) AS race_white_pct,
                AVG(CASE WHEN d.race = 2 THEN 1.0 ELSE 0 END) AS race_black_pct,
                AVG(CASE WHEN d.race = 5 THEN 1.0 ELSE 0 END) AS race_hispanic_pct, 
                AVG(CASE WHEN d.race = 4 THEN 1.0 ELSE 0 END) AS race_asian_pct,
                COUNT(d.bene_id) AS n_bene,
                SUM(d.dead) AS n_dead,
                SUM(d.dead) / COUNT(d.bene_id) AS death_rate,
                COALESCE(SUM(h.n_hosp), 0) AS n_hosp,
                COALESCE(SUM(h.n_hosp), 0) / COUNT(d.bene_id) AS hosp_rate
            FROM denom d
            LEFT JOIN hosp h
            ON 
                d.bene_id = h.bene_id AND 
                d.year = h.year
            GROUP BY 
                d.zcta, 
                d.year
        )
        SELECT 
            z.zcta,
            z.year,
            COALESCE(s.n_bene, 0) AS n_bene,        
            COALESCE(s.n_dead, 0) AS n_dead,        
            s.female_pct,
            s.dual_pct,
            s.mean_age,
            s.age_65_75_pct,
            s.age_76_85_pct,
            s.age_86_95_pct,
            s.age_96_100_pct,
            s.race_white_pct,
            s.race_black_pct,
            s.race_hispanic_pct,
            s.race_asian_pct,
            COALESCE(s.n_hosp, 0) AS n_hosp,
            s.hosp_rate
        FROM
            '{args.unique_zcta_file}' z
        FULL OUTER JOIN summary_table s ON 
            z.zcta = s.zcta AND 
            z.year = s.year
        WHERE
            z.year = {year}
    """     
    return query

def main(args):
    conn = duckdb.connect()
    
    LOGGER.info("## Preparing counts ----")
    query = get_zcta_yearly_counts(args.denom_prefix, args.hosp_prefix, args.year)

    conn.execute(f"""
        CREATE TABLE zcta_yearly_counts AS
        {query}
    """)
    zcta_yearly_counts = conn.table("zcta_yearly_counts")

    LOGGER.info(f"""
        zcta_yearly_counts rows: 
        {zcta_yearly_counts.count("*").fetchone()}
    """)
    LOGGER.info(f"""
        zcta_yearly_counts head: {zcta_yearly_counts.limit(5).fetchdf()}
    """)

    LOGGER.info("## Writing output ----")
    output_file = f"{args.output_prefix}_{args.year}.parquet"
    zcta_yearly_counts.write_parquet(output_file)

    LOGGER.info(f"## Output file written to {output_file}")

    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", 
                        default = 2010
                       )
    parser.add_argument("--denom_prefix", 
                        default = "data/output/mbsf_medpar_denom/mbsf_medpar_denom"
                       )
    parser.add_argument("--hosp_prefix",
                        default = "data/output/mbsf_medpar_denom/medpar_hospitalizations"
                       )  
    parser.add_argument("--output_prefix", 
                        default = "data/output/mbsf_medpar_denom/zcta_yearly/counts"
                       )
    parser.add_argument("--unique_zcta_file", 
                        default = "data/input/zip2zcta__uds/xwalk/unique_zcta.parquet"
                       ) 
    args = parser.parse_args()
    
    main(args)
