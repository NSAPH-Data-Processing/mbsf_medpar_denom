import duckdb
import argparse
import logging

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def main(args):
    conn = duckdb.connect('duckpond.db')

    LOGGER.info("# enumerate admissions for each beneficiary ----")
    conn.execute(f"""
        CREATE OR REPLACE TABLE admission_index AS
        SELECT
            bene_id,
            adm_id,
            admission_date,
            ROW_NUMBER() OVER (PARTITION BY bene_id ORDER BY admission_date) AS admission_index
        FROM '{args.inpatient_prefix}_*.parquet'
        ORDER BY 
            bene_id, 
            admission_index
    """)

    LOGGER.info("# identify the unique years ----")
    years = conn.execute(f"""
        SELECT
            DISTINCT year
        FROM '{args.inpatient_prefix}_*.parquet'
        ORDER BY year
    """).fetchnumpy()

    LOGGER.info("# save the inpatient data ----")
    for year in years['year']:
        LOGGER.info(f"# ---- {year} ----")
        #join the admission_index to the inpatient data
        conn.execute(f""" 
            COPY (
                SELECT
                    a.*,
                    ai.admission_index,
                    ct.non_external_all,
                    ct.primary_diag,
                    ct.non_external_primary
                FROM '{args.inpatient_prefix}_*.parquet' as a
                JOIN admission_index AS ai
                ON a.adm_id = ai.adm_id
                JOIN '{args.cause_type_prefix}_*.parquet' AS ct
                ON a.adm_id = ct.adm_id
                WHERE 
                    a.year = {year}
                ORDER BY
                    a.bene_id,
                    ai.admission_index
            ) TO '{args.output_prefix}_{year}.parquet'
        """)
        LOGGER.info(f"# saved inpatient file at {args.output_prefix}_{year}.parquet ----")
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inpatient_prefix", 
                        default = "data/intermediate/.mbsf_medpar_denom_intermediate/inpatient"
                        )
    parser.add_argument("--cause_type_prefix", 
                        default = "data/intermediate/.mbsf_medpar_denom_intermediate/cause_type"
                       )   
    parser.add_argument("--output_prefix", 
                    default = "./data/output/mbsf_medpar_denom/inpatient"
                       )
    args = parser.parse_args()
    
    main(args)