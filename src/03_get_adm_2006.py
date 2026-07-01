import duckdb
import logging
from omegaconf import DictConfig
import hydra

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

def get_adm(year, adm_prefix, bene_xwalk):
    LOGGER.info("## Fetch admissions with bene_id crosswalk ----")
    
    query = f"""
        SELECT 
            COALESCE(b.bene_id, adm.bene_id) AS bene_id,
            md5(file || '_' || record::VARCHAR) AS adm_id,
            admission_date,
            discharge_date,
            EXTRACT(DAYOFWEEK FROM admission_date) AS adm_day_of_week,
            dschrgcd,
            dschrg_dstntn_cd,
            admsn_type_cd,
            src_admsn_cd,
            diag1 AS primary_diagnosis,
            ARRAY[
                diag1, diag2, diag3, diag4, diag5, diag6, diag7, diag8, diag9, CAST(diag10 AS VARCHAR),
                CAST(diag11 AS VARCHAR), CAST(diag12 AS VARCHAR), CAST(diag13 AS VARCHAR),
                CAST(diag14 AS VARCHAR), CAST(diag15 AS VARCHAR), CAST(diag16 AS VARCHAR),
                CAST(diag17 AS VARCHAR), CAST(diag18 AS VARCHAR), CAST(diag19 AS VARCHAR),
                CAST(diag20 AS VARCHAR), CAST(diag21 AS VARCHAR), CAST(diag22 AS VARCHAR),
                CAST(diag23 AS VARCHAR), CAST(diag24 AS VARCHAR), CAST(diag25 AS VARCHAR)
            ] AS diagnoses,
            los_day_cnt,
            drg_price_amt,
            drg_outlier_pmt_amt,
            pass_thru_amt,
            mdcr_pmt_amt,
            bene_blood_ddctbl_amt,
            bene_prmry_pyr_amt,
            bene_ip_ddctbl_amt,
            bene_pta_coinsrnc_amt,
            EXTRACT(YEAR FROM admission_date) AS admission_year,
            year
        FROM read_parquet('{adm_prefix}') adm
        LEFT JOIN read_parquet('{bene_xwalk}') b
        ON adm.bene_id = b.bid
        WHERE EXTRACT(YEAR FROM discharge_date) != -1
    """
    
    return query

@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    year = int(cfg.run.year)

    adm_path = os.path.join(cfg.datapaths.dirs.input.medicare.admission_2006, "ip_2006_hll.parquet")
    bene_xwalk = os.path.join(cfg.datapaths.dirs.input.normalization,"bene_xwalk_2007","bene_xwalk.parquet")
    output_file = os.path.join(cfg.datapaths.dirs.input.normalization,f"admissions_{year}.parquet")

    conn = duckdb.connect()

    LOGGER.info("## Preparing admissions ----")
    query = get_adm(year, adm_path, bene_xwalk)
    conn.execute("CREATE OR REPLACE TABLE admissions AS " + query)
    admissions = conn.table("admissions")

    LOGGER.info(f"admissions rows: {admissions.count('*').fetchone()[0]}")
    LOGGER.info(f"admissions head: \n{admissions.limit(5).fetchdf()}")

    LOGGER.info("## Writing output ----")
    admissions.write_parquet(output_file)
    LOGGER.info(f"##output file written to {output_file}")

    conn.close()


if __name__ == "__main__":
    main()