"""
MedPAR Denominator Pipeline - Snakemake workflow
"""

import os
from pathlib import Path
from hydra import compose, initialize_config_dir
from omegaconf import OmegaConf

config_dir = os.path.join(os.getcwd(), "conf")
with initialize_config_dir(version_base=None, config_dir=config_dir):
    cfg = compose(config_name="config")

run_cfg = OmegaConf.to_container(cfg.run, resolve=True)


def ensure_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


if run_cfg.get("year") is not None:
    years = [int(y) for y in ensure_list(run_cfg["year"])]
else:
    years = list(range(int(run_cfg["year_start"]), int(run_cfg["year_end"]) + 1))

temporal_frequencies = ensure_list(run_cfg.get("temporal_frequency"))
geoboundaries = ensure_list(run_cfg.get("geoboundaries"))

log_dir = os.path.join(os.getcwd(), "logs", "rules")
Path(log_dir).mkdir(parents=True, exist_ok=True)

datapaths_name = OmegaConf.to_container(cfg.datapaths, resolve=True).get("name", "medpar_denom")

# Paths from config
normalization_dir = cfg.datapaths.dirs.input.normalization
denom_input_dir = cfg.datapaths.dirs.input.mbsf_mortality_denom
inpatient_intermediate_dir = cfg.datapaths.dirs.intermediate.inpatient
output_dirs = cfg.datapaths.dirs.output
denom_dir = output_dirs.denom
inpatient_output_dir = output_dirs.inpatient

qc_report_file = os.path.join(denom_dir, "qc_report", "qc_report.json")

# File patterns
mbsf_mortality_denom_in = os.path.join(denom_input_dir, "denom_{year}.parquet")
denom_out = os.path.join(denom_dir, "denom_{year}.parquet")
admissions_out = os.path.join(normalization_dir, "admissions_{year}.parquet")
inpatient_intermediate_out = os.path.join(inpatient_intermediate_dir, "inpatient_{year}.parquet")
inpatient_final_out = os.path.join(inpatient_output_dir, "inpatient_{year}.parquet")

all_targets = []
all_targets += expand(denom_out, year=years)
all_targets += expand(inpatient_final_out, year=years)

for geo in geoboundaries:
    for freq in temporal_frequencies:
        out_dir = output_dirs[geo][freq]
        strat_pattern = (
            "strat_sparse_counts_{year}.parquet"
            if freq == "daily"
            else "strat_counts_{year}.parquet"
        )

        all_targets += expand(os.path.join(out_dir, "counts_{year}.parquet"), year=years)
        all_targets += expand(os.path.join(out_dir, strat_pattern), year=years)

all_targets += [qc_report_file]


rule all:
    input:
        all_targets


rule denom:
    input:
        mbsf=mbsf_mortality_denom_in
    output:
        out=denom_out
    log:
        out=os.path.join(log_dir, "01_denom_{year}.out"),
        err=os.path.join(log_dir, "01_denom_{year}.err")
    shell:
        """
        python src/01_denom.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            1> {log.out} 2> {log.err}
        """


rule prep_admissions:
    output:
        out=admissions_out
    wildcard_constraints:
        year="(?!2006)\\d+"
    log:
        out=os.path.join(log_dir, "02_prep_adm_{year}.out"),
        err=os.path.join(log_dir, "02_prep_adm_{year}.err")
    shell:
        """
        python src/02_prep_adm.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            1> {log.out} 2> {log.err}
        """


rule get_admissions_2006:
    output:
        out=os.path.join(normalization_dir, "admissions_2006.parquet")
    log:
        out=os.path.join(log_dir, "03_get_adm_2006.out"),
        err=os.path.join(log_dir, "03_get_adm_2006.err")
    shell:
        """
        python src/03_get_adm_2006.py \
            datapaths={datapaths_name} \
            run.year=2006 \
            1> {log.out} 2> {log.err}
        """


rule inpatient_intermediate:
    input:
        denom=denom_out,
        admissions=admissions_out
    output:
        out=inpatient_intermediate_out
    log:
        out=os.path.join(log_dir, "04_inpatient_{year}.out"),
        err=os.path.join(log_dir, "04_inpatient_{year}.err")
    shell:
        """
        python src/04_inpatient.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            1> {log.out} 2> {log.err}
        """


rule inpatient_final:
    input:
        expand(inpatient_intermediate_out, year=years)
    output:
        expand(inpatient_final_out, year=years)
    log:
        out=os.path.join(log_dir, "05_get_adm_index.out"),
        err=os.path.join(log_dir, "05_get_adm_index.err")
    shell:
        """
        python src/05_get_adm_index.py \
            datapaths={datapaths_name} \
            1> {log.out} 2> {log.err}
        
        rm -f duckpond_adm_index.db
        """


rule zcta_counts_yearly:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["zcta"]["yearly"], "counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "06_zcta_counts_yearly_{year}.out"),
        err=os.path.join(log_dir, "06_zcta_counts_yearly_{year}.err")
    shell:
        """
        python src/06_zcta_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=yearly \
            1> {log.out} 2> {log.err}
        """


rule zcta_counts_daily:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["zcta"]["daily"], "counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "06_zcta_counts_daily_{year}.out"),
        err=os.path.join(log_dir, "06_zcta_counts_daily_{year}.err")
    shell:
        """
        python src/06_zcta_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=daily \
            1> {log.out} 2> {log.err}
        """


rule zcta_strat_counts_yearly:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["zcta"]["yearly"], "strat_counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "07_zcta_strat_counts_yearly_{year}.out"),
        err=os.path.join(log_dir, "07_zcta_strat_counts_yearly_{year}.err")
    shell:
        """
        python src/07_zcta_strat_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=yearly \
            1> {log.out} 2> {log.err}

        rm -f duckpond_zcta_{wildcards.year}_yearly.db
        """


rule zcta_strat_counts_daily:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["zcta"]["daily"], "strat_sparse_counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "07_zcta_strat_counts_daily_{year}.out"),
        err=os.path.join(log_dir, "07_zcta_strat_counts_daily_{year}.err")
    shell:
        """
        python src/07_zcta_strat_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=daily \
            1> {log.out} 2> {log.err}

        rm -f duckpond_zcta_{wildcards.year}_daily.db
        """


rule county_counts_yearly:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["county"]["yearly"], "counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "08_county_counts_yearly_{year}.out"),
        err=os.path.join(log_dir, "08_county_counts_yearly_{year}.err")
    shell:
        """
        python src/08_county_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=yearly \
            1> {log.out} 2> {log.err}
        """


rule county_counts_daily:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["county"]["daily"], "counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "08_county_counts_daily_{year}.out"),
        err=os.path.join(log_dir, "08_county_counts_daily_{year}.err")
    shell:
        """
        python src/08_county_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=daily \
            1> {log.out} 2> {log.err}
        """


rule county_strat_counts_yearly:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["county"]["yearly"], "strat_counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "09_county_strat_counts_yearly_{year}.out"),
        err=os.path.join(log_dir, "09_county_strat_counts_yearly_{year}.err")
    shell:
        """
        python src/09_county_strat_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=yearly \
            1> {log.out} 2> {log.err}

        rm -f duckpond_county_{wildcards.year}_yearly.db
        """


rule county_strat_counts_daily:
    input:
        denom=denom_out,
        hosp=inpatient_final_out
    output:
        out=os.path.join(output_dirs["county"]["daily"], "strat_sparse_counts_{year}.parquet")
    log:
        out=os.path.join(log_dir, "09_county_strat_counts_daily_{year}.out"),
        err=os.path.join(log_dir, "09_county_strat_counts_daily_{year}.err")
    shell:
        """
        python src/09_county_strat_counts.py \
            datapaths={datapaths_name} \
            run.year={wildcards.year} \
            run.temporal_frequency=daily \
            1> {log.out} 2> {log.err}

        rm -f duckpond_county_{wildcards.year}_daily.db
        """


rule qc:
    input:
        parquet_files=[p for p in all_targets if p.endswith(".parquet")]
    output:
        report=qc_report_file
    log:
        out=os.path.join(log_dir, "10_qc.out"),
        err=os.path.join(log_dir, "10_qc.err")
    shell:
        """
        python src/10_qc_report.py \
            datapaths={datapaths_name} \
            run.output_file={output.report} \
            1> {log.out} 2> {log.err}
        """