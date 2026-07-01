import duckdb
import logging
from omegaconf import DictConfig
import hydra

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

def get_adm(year, adm_prefix, bene_xwalk):
    LOGGER.info("## Fetch admissions ----")
    query = f"""
        SELECT 
            COALESCE(b.bene_id, adm.bene_id) AS bene_id,
            md5(adm.file || '_' || adm.record::VARCHAR) AS adm_id,
            admission_date,
            discharge_date,
            adm_day_of_week,
            dschrgcd,
            dschrg_dstntn_cd,
            admsn_type_cd,
            src_admsn_cd,
            primary_diagnosis,
            diagnoses,
            los_day_cnt,
            drg_price_amt,
            drg_outlier_pmt_amt,
            pass_thru_amt,
            mdcr_pmt_amt,
            bene_blood_ddctbl_amt,
            bene_prmry_pyr_amt,
            bene_ip_ddctbl_amt,
            bene_pta_coinsrnc_amt,
            admission_year,
            adm.year
        FROM read_parquet('{adm_prefix}/year={year}/*.parquet', hive_partitioning=true) AS adm
        LEFT JOIN read_parquet('{bene_xwalk}') AS b
            ON adm.bene_id = b.bid
        WHERE 
            adm.year = {year} AND 
            EXTRACT(YEAR FROM discharge_date) != -1
    """
    return query

@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    year = int(cfg.run.year)

    adm_prefix = cfg.datapaths.dirs.input.medicare/admissions
    bene_xwalk = f"{cfg.datapaths.dirs.input.bene_xwalk}/bene_xwalk.parquet"
    output_file = f"{cfg.datapaths.dirs.input.normalization}/admissions_{year}.parquet"

    conn = duckdb.connect()

    LOGGER.info("## Preparing admissions ----")
    query = get_adm(year, adm_prefix, bene_xwalk)
    conn.execute(f"CREATE OR REPLACE TABLE admissions AS {query}")
    admissions = conn.table("admissions")

    LOGGER.info(f"admissions rows: {admissions.count('*').fetchone()[0]}")
    LOGGER.info(f"admissions head: \n{admissions.limit(5).fetchdf()}")

    LOGGER.info("## Writing output ----")
    admissions.write_parquet(output_file)
    LOGGER.info(f"##output file written to {output_file}")

    conn.close()


if __name__ == "__main__":
    main()