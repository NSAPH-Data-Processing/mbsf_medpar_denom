import duckdb
import logging
from omegaconf import DictConfig
import hydra

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def get_medpar_outcomes_denom_query(adm_prefix, mbsf_medpar_denom_prefix, year):
    LOGGER.info("## Preparing query----")
    query = f"""
        SELECT 
            bene.bene_id,
            bene.year,
            adm.adm_id,
            adm.admission_date,
            adm.discharge_date,
            adm.adm_day_of_week,
            adm.dschrgcd,
            adm.dschrg_dstntn_cd,
            adm.admsn_type_cd,
            adm.src_admsn_cd,
            adm.primary_diagnosis,
            adm.diagnoses,
            -- Non-external flag for primary diagnosis
            CASE 
                WHEN {year} = 2015 AND adm.discharge_date < DATE '2015-10-01' 
                     AND adm.primary_diagnosis BETWEEN '001' AND '799' THEN 1
                WHEN {year} = 2015 AND adm.discharge_date >= DATE '2015-10-01' 
                     AND adm.primary_diagnosis BETWEEN 'A00' AND 'R99' THEN 1
                WHEN {year} < 2015 AND adm.primary_diagnosis BETWEEN '001' AND '799' THEN 1
                WHEN {year} > 2015 AND adm.primary_diagnosis BETWEEN 'A00' AND 'R99' THEN 1
                ELSE 0
            END AS non_external_primary,
            -- Non-external flag list for all diagnoses
            ARRAY_APPLY(adm.diagnoses, diag -> 
                CASE
                    WHEN {year} = 2015 AND adm.discharge_date < DATE '2015-10-01' 
                         AND diag BETWEEN '001' AND '799' THEN 1
                    WHEN {year} = 2015 AND adm.discharge_date >= DATE '2015-10-01' 
                         AND diag BETWEEN 'A00' AND 'R99' THEN 1
                    WHEN {year} < 2015 AND diag BETWEEN '001' AND '799' THEN 1
                    WHEN {year} > 2015 AND diag BETWEEN 'A00' AND 'R99' THEN 1
                    ELSE 0
                END) AS non_external_all,
            adm.los_day_cnt,
            adm.drg_price_amt,
            adm.drg_outlier_pmt_amt,
            adm.pass_thru_amt,
            adm.mdcr_pmt_amt,
            adm.bene_blood_ddctbl_amt,
            adm.bene_prmry_pyr_amt,
            adm.bene_ip_ddctbl_amt,
            adm.bene_pta_coinsrnc_amt,
            adm.admission_year           
        FROM '{adm_prefix}_{year}.parquet' as adm
        INNER JOIN '{mbsf_medpar_denom_prefix}_{year}.parquet' as bene
        ON adm.bene_id = bene.bene_id
        WHERE adm.admission_year >= 1999
    """
    return query


@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    year = int(cfg.run.year)

    mbsf_medpar_denom_prefix = f"{cfg.datapaths.dirs.output.denom}/denom"
    adm_prefix = f"{cfg.datapaths.dirs.input.normalization}/admissions"
    output_prefix = f"{cfg.datapaths.dirs.output.inpatient}/.intermediate/inpatient"

    conn = duckdb.connect()

    LOGGER.info("## Preparing medpar outcomes denom ----")
    query = get_medpar_outcomes_denom_query(adm_prefix, mbsf_medpar_denom_prefix, year)
    conn.execute(f"CREATE OR REPLACE TABLE medpar_outcomes_denom AS {query}")

    LOGGER.info("## Dropping duplicates based on bene_id, admission_date, discharge_date")
    conn.execute(
        """
        CREATE OR REPLACE TABLE medpar_outcomes_denom AS
        SELECT * EXCLUDE(rn)
        FROM (
            SELECT *,
                   ROW_NUMBER() OVER (
                       PARTITION BY bene_id, admission_date, discharge_date
                       ORDER BY adm_id
                   ) AS rn
            FROM medpar_outcomes_denom
        )
        WHERE rn = 1
        """
    )

    medpar_outcomes_denom = conn.table("medpar_outcomes_denom")
    LOGGER.info(f"medpar_outcomes_denom rows: {medpar_outcomes_denom.count('*').fetchone()[0]}")
    LOGGER.info(f"medpar_outcomes_denom head: \n{medpar_outcomes_denom.limit(5).fetchdf()}")

    LOGGER.info("## Writing output ----")
    output_file = f"{output_prefix}_{year}.parquet"
    medpar_outcomes_denom.write_parquet(output_file)
    LOGGER.info(f"##output file written to {output_file}")

    conn.close()


if __name__ == "__main__":
    main()