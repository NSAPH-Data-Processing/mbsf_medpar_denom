import duckdb
import logging
from omegaconf import DictConfig
import hydra

LOGGER = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

@hydra.main(version_base=None, config_path="../conf", config_name="config")
def main(cfg: DictConfig):
    inpatient_prefix = f"{cfg.datapaths.dirs.intermediate.inpatient}/inpatient"
    output_prefix = f"{cfg.datapaths.dirs.output.inpatient}/inpatient"

    conn = duckdb.connect("duckpond_adm_index.db")

    LOGGER.info("# enumerate admissions for each beneficiary ----")
    conn.execute(
        f"""
        CREATE OR REPLACE TABLE admission_index AS
        SELECT
            bene_id,
            adm_id,
            admission_date,
            ROW_NUMBER() OVER (PARTITION BY bene_id ORDER BY admission_date) AS admission_index
        FROM read_parquet('{inpatient_prefix}_*.parquet')
        """
    )

    LOGGER.info("# identify the unique years ----")
    years = conn.execute(
        f"""
        SELECT DISTINCT year
        FROM read_parquet('{inpatient_prefix}_*.parquet')
        ORDER BY year
        """
    ).fetchnumpy()

    LOGGER.info("# save the inpatient data ----")
    for year in years["year"]:
        LOGGER.info(f"# ---- {year} ----")
        output_file = f"{output_prefix}_{int(year)}.parquet"
        conn.execute(
            f""" 
            COPY (
                SELECT
                    inpatient.*,
                    ai.admission_index
                FROM read_parquet('{inpatient_prefix}_*.parquet') AS inpatient
                JOIN admission_index AS ai
                ON inpatient.adm_id = ai.adm_id
                WHERE inpatient.year = {int(year)}
                ORDER BY inpatient.bene_id, ai.admission_index
            ) TO '{output_file}'
            """
        )

        LOGGER.info(f"# saved inpatient file at {output_file} ----")
        row_count = conn.execute(f"SELECT count(*) FROM read_parquet('{output_file}')").fetchone()[0]
        LOGGER.info(f"Total rows in {output_file}: {row_count}")

    conn.close()


if __name__ == "__main__":
    main()