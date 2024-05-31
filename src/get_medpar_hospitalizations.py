import argparse
import duckdb

def get_medpar_outcomes_denom_query(adm_prefix, mbsf_denom_prefix, year):

    print("## Preparing query----")
    query = f"""
        SELECT 
            bene.bene_id,
            bene.year,
            adm.adm_id,
            adm.admission_date,
            adm.discharge_date,
            adm.dschrgcd,
            adm.diagnoses,
            adm.los_day_cnt,
            adm.dschrg_dstntn_cd,
            adm.src_admsn_cd,
            adm.admsn_type_cd,
            adm.drg_price_amt,
            adm.drg_outlier_pmt_amt,
            adm.pass_thru_amt,
            adm.mdcr_pmt_amt,
            adm.bene_blood_ddctbl_amt,
            adm.bene_prmry_pyr_amt,
            adm.bene_ip_ddctbl_amt,
            adm.bene_pta_coinsrnc_amt            
        FROM 
            '{adm_prefix}_{year}.parquet' as adm
        INNER JOIN 
            '{mbsf_denom_prefix}_{year}.parquet' as bene
        ON adm.bene_id = bene.bene_id
    """
    #print query
    print(query)
 
    return query

def main(args):
    
    conn = duckdb.connect()
    
    print("## Preparing medpar outcomes denom ----")
    query = get_medpar_outcomes_denom_query(args.adm_prefix, args.mbsf_denom_prefix, args.year)
    df = conn.execute(query).fetchdf()
    #print df shape and head
    print(df.shape)
    print(df.head())
   
    print("## Writing denom ----")
    df = df.set_index(['bene_id'])

    output_file = f"{args.output_prefix}_{args.year}.{args.output_format}"
    if args.output_format == "parquet":
        df.to_parquet(output_file)
    elif args.output_format == "feather":
        df.to_feather(output_file)
    elif args.output_format == "csv":
        df.to_csv(output_file)

    print(f"## Output file written to {output_file}")
    
    #close connection
    conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", 
                        default = 2000, 
                        type=int
                       )
    parser.add_argument("--mbsf_denom_prefix", 
                        default = "./data/output/mbsf_medpar_denom/mbsf_medpar_denom"
                       )
    parser.add_argument("--adm_prefix", 
                        default = "./data/input/dw_dorieh_medicare/adm"
                       )
    parser.add_argument("--output_format", 
                        default = "parquet", 
                        choices=["parquet", "feather", "csv"]
                       )           
    parser.add_argument("--output_prefix", 
                    default = "./data/output/mbsf_medpar_denom/medpar_hospitalizations"
                   )
    args = parser.parse_args()
    
    main(args)
