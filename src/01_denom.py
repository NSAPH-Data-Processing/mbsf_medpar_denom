import duckdb
import logging
from omegaconf import DictConfig
import hydra

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

def get_mbsf_medpar_denom_query(mbsf_prefix, year):

    LOGGER.info("## Preparing query----")
    query = f"""
        SELECT 
            bene_id,
            year,
            zcta,
            county,
            state,
            dob,
            dod,
            age_dob,
            yob,
            yod,
            sex,
            race,
            race_rti,
            dual,
            dual_cvg_count,
            dual_indicators,
            buyin,
            buyin_indicators,
            buyin_cvg_count,
            orec,
            curec
        FROM read_parquet('{mbsf_prefix}_{year}.parquet')
        -- ffs criteria
        WHERE
            hmo = 0
    """
    return query

@hydra.main(config_path="../conf", config_name="config", version_base=None)
def main(cfg: DictConfig):
    year = int(cfg.run.year)
    input_prefix = f"{cfg.datapaths.dirs.input.mbsf_mortality_denom}/denom"
    output_dir = cfg.datapaths.dirs.output.denom
    output_file = f"{output_dir}/denom_{year}.parquet"

    conn = duckdb.connect()

    LOGGER.info("## Preparing mbsf medpar denom ----")
    query = get_mbsf_medpar_denom_query(input_prefix, year)
    conn.execute(f"CREATE OR REPLACE TABLE mbsf_medpar_denom AS {query}")
    mbsf_medpar_denom = conn.table("mbsf_medpar_denom")

    LOGGER.info(f"medpar_denom rows: {mbsf_medpar_denom.count('*').fetchone()[0]}")
    LOGGER.info(f"medpar_denom head:\n{mbsf_medpar_denom.limit(5).fetchdf()}")

    LOGGER.info("## Writing output ----")
    mbsf_medpar_denom.write_parquet(output_file)
    LOGGER.info(f"## output file written to {output_file}")

    conn.close()


if __name__ == "__main__":
    main()