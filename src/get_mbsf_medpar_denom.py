import argparse
import duckdb

def get_mbsf_medpar_denom_query(mbsf_prefix, year):

    print("## Preparing query----")
    query = f"""
        SELECT 
            bene_id,
            year,
            state,
            zip,
            zcta,
            county,
            dob,
            dod,
            age_dob,
            yob,
            yod,
            sex,
            race,
            race_rti,
            dual,
            orec
        FROM 
            '{mbsf_prefix}_{year}.parquet' 
        -- ffs criteria
        WHERE
            hmo = 0
        -- LIMIT 1e6
    """
    #print query
    print(query)

    return query

def main(args):
    
    conn = duckdb.connect()
    
    print("## Preparing mbsf denom ----")
    query = get_mbsf_medpar_denom_query(args.input_prefix, args.year)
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
    parser.add_argument("--input_prefix", 
                        default = "./data/input/mbsf_mortality_denom/mbsf_mortality_denom"
                       )
    parser.add_argument("--output_format", 
                        default = "parquet", 
                        choices=["parquet", "feather", "csv"]
                       )           
    parser.add_argument("--output_prefix", 
                    default = "./data/output/mbsf_medpar_denom/mbsf_medpar_denom"
                   )
    args = parser.parse_args()
    
    main(args)
