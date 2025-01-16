import pandas as pd 
import pyarrow 
import duckdb
import argparse 
import logging

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_cause_type_query( inpatient_prefix, year):

    file = f"{inpatient_prefix}_{year}.parquet"

    query_all_diag = f"""
    SELECT bene_id, adm_id, diagnoses, year, discharge_date,
    ARRAY_APPLY(diagnoses, diag -> 
        CASE 
            WHEN {year} = 2015 THEN -- Year 2015 includes both ICD-9 and ICD-10 codes
                CASE 
                    WHEN discharge_date < '2015-10-01' AND diag BETWEEN '001' AND '799' THEN 1 -- Non-External Cause for ICD-9
                    WHEN discharge_date >= '2015-10-01' AND diag BETWEEN 'A00' AND 'R99' THEN 1 -- Non-External Cause for ICD-10
                    ELSE 0 -- External Cause 
                END
            WHEN {year} < 2015 AND diag BETWEEN '001' AND '799' THEN 1 -- Non-External Cause
            WHEN {year} > 2015 AND diag BETWEEN 'A00' AND 'R99' THEN 1 -- Non-External Cause 
            ELSE 0 -- External Cause
        END
    ) AS non_external_all
    FROM '{file}'
    """
    query_primary_diag = f"""
    SELECT 
        bene_id, 
        adm_id, 
        diagnoses, 
        year, 
        discharge_date,
        diagnoses[1] AS primary_diag,
        
        CASE 
            WHEN {year} = 2015 THEN
                CASE 
                    WHEN discharge_date < '2015-10-01' AND primary_diag BETWEEN '001' AND '799' THEN 1 -- Non-External Cause for ICD-9
                    WHEN discharge_date >= '2015-10-01' AND primary_diag BETWEEN 'A00' AND 'R99' THEN 1 -- Non-External Cause for ICD-10
                    ELSE 0 -- External Cause 
                END
            WHEN {year} < 2015 AND primary_diag BETWEEN '001' AND '799' THEN 1 -- Non-External Cause
            WHEN {year} > 2015 AND primary_diag BETWEEN 'A00' AND 'R99' THEN 1 -- Non-External Cause
            ELSE 0 --  External Cause
        END AS non_external_primary
    FROM '{file}'
    """

    return query_all_diag, query_primary_diag


def main(args):
    conn = duckdb.connect()

    LOGGER.info("Running queries for year {args.year}...")

    #Generate and run the outcome query
    query_all, query_primary = get_cause_type_query(args.inpatient_prefix, args.year)

    LOGGER.info(f"Generated query for cause_type_all:\n{query_all}")
    conn.execute(f"""
            CREATE OR REPLACE TABLE outcome_df_all AS
            {query_all}
    """)

    LOGGER.info(f"Generated query for cause_type_primary:\n{query_primary}")
    conn.execute(f"""
            CREATE OR REPLACE TABLE outcome_df_primary AS
            {query_primary}
    """)

    # Merging both cause_type_primary and cause_type_all
    conn.execute(f"""
            CREATE OR REPLACE TABLE outcome_df AS (
                SELECT 
                    a.*,
                    p.primary_diag,
                    p.non_external_primary
                FROM outcome_df_all as a 
                LEFT JOIN outcome_df_primary as p
                ON a.bene_id = p.bene_id AND a.adm_id = p.adm_id
    )""")

    LOGGER.info(f"outcome_df nrows: {conn.execute('SELECT COUNT(*) FROM outcome_df').fetchdf()}")
    LOGGER.info(f"outcome_df head: {conn.execute('SELECT * FROM outcome_df_all LIMIT 10').fetchdf()}")

    LOGGER.info('##writing outcomes----')

    # Write the final output file
    output_file = f"{args.output_prefix}_{args.year}.parquet"
    conn.execute(f"""
        COPY (
            SELECT
                *
            FROM outcome_df
        ) TO '{output_file}'
    """)
    LOGGER.info(f"Output file written to {output_file}")

    # Close connection
    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", 
                        default=2010, 
                        type=int
                       )
    parser.add_argument("--inpatient_prefix", 
                        default = "data/intermediate/.mbsf_medpar_denom_intermediate/inpatient"
                       )           
    parser.add_argument("--output_prefix", 
                         default = "data/intermediate/.mbsf_medpar_denom_intermediate/cause_type"
                       )
    args = parser.parse_args()

    main(args)