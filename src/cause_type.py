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

    LOGGER.info(f"Running queries for year {args.year}...")

    # Generate and run the outcome query
    query_all, query_primary = get_cause_type_query(args.inpatient_prefix, args.year)

    LOGGER.info(f"Generated Query for cause_type_all:\n{query_all}")
    outcome_df_all = conn.execute(query_all).fetchdf()

    LOGGER.info(f"Generated Query for cause_type_primary:\n{query_primary}")
    outcome_df_primary = conn.execute(query_primary).fetchdf()

    # Merging both cause_type_primary and cause_type_all
    outcome_df = outcome_df_all.merge(outcome_df_primary[['bene_id', 'adm_id', 'primary_diag', 'non_external_primary']], on=['bene_id', 'adm_id'], how='left')


    print(outcome_df.shape)
    print(outcome_df.head())

    print('##writing outcomes----')

    # Write the final output file
    output_file = f"{args.output_prefix}_{args.year}.{args.output_format}"
    if args.output_format == "parquet":
        outcome_df.to_parquet(output_file, index=False)
    elif args.output_format == "feather":
        outcome_df.to_feather(output_file, index=False)
    elif args.output_format == "csv":
        outcome_df.to_csv(output_file, index=False)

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
    parser.add_argument("--output_format", 
                        default="parquet", 
                        choices=["parquet", "feather", "csv"]
                       )           
    parser.add_argument("--output_prefix", 
                         default = "data/intermediate/.mbsf_medpar_denom_intermediate/cause_type"
                       )
    args = parser.parse_args()

    main(args)