
# mbsf_medpar_denom

Codebase to filter the Medicare denominator population and hospitalizations for the elderly population in the United States, limited to beneficiaries with inpatient hospitalizations.

The denominator population is constructed from beneficiary-level data from the CMS/ResDAC Master Beneficiary Summary File (MBSF). The denominator is restricted to standard Medicare fee-for-service (FFS) beneficiaries because inpatient hospitalization claims are recorded in the Medicare Provider Analysis and Review (MEDPAR) file for FFS beneficiaries. CMS does not have complete inpatient claim records for beneficiaries enrolled in Health Maintenance Organization (HMO) or Medicare Advantage plans.

Raw MBSF and MedPAR data are previously cleaned and harmonized using the data pipelines in [Dorieh](https://github.com/NSAPH-Data-Platform) (Data for Observational Research in Environmental Health), specifically the [Medicare data ingestion and processing pipeline](https://nsaph-data-platform.github.io/nsaph-platform-docs/common/cms/doc/pipeline/medicare.html).

This repository uses Snakemake for workflow execution and Hydra for configuration management. Snakemake controls the dependency graph across pipeline steps, while Hydra controls paths, years, geographies, temporal frequencies, and runtime options through YAML configuration files.

## Data scope

- **Time coverage:** 2000-2021 (default configured range)
- **Unit:** beneficiary-year (denominator and inpatient outputs)
- **State coverage:** all U.S. states, excluding territories `GU`, `MH`, `MP`, and `VI`
- **Population focus:** Medicare beneficiaries meeting denominator inclusion criteria (elder-focused cohort) and FFS population 


## Repository structure

```text
├── conf/
│   ├── config.yaml
│   ├── snakemake.yaml
│   └── datapaths/
│       ├── datapaths.yaml
│       └── medpar_denom.yaml
├── src/
│   ├── 01_denom.py
│   ├── 02_prep_adm.py
│   ├── 03_get_adm_2006.py
│   ├── 04_inpatient.py
│   ├── 05_get_adm_index.py
│   ├── 06_zcta_counts.py
│   ├── 07_zcta_strat_counts.py
│   ├── 08_county_counts.py
│   ├── 09_county_strat_counts.py
│   ├── 10_qc_report.py
│   └── create_dir_paths.py
├── jobs/
│   ├── 01_denom.sbatch
│   ├── 02_prep_adm.sbatch
│   ├── 03_get_adm_2006.sbatch
│   ├── 04_inpatient.sbatch
│   ├── 05_get_adm_index.sbatch
│   ├── 06_zcta_counts.sbatch
│   ├── 07_zcta_strat_counts.sbatch
│   ├── 08_county_counts.sbatch
│   └── 09_county_strat_counts.sbatch
├── notes/
├── requirements.yml
├── snakemake.sbatch
├── Snakefile
└── README.md
````

## Pipeline steps

The workflow starts from cleaned MBSF denominator files and MedPAR admission inputs. It produces processed denominator files, normalized admission files, inpatient hospitalization files, geographic count files, stratified count files, and a final QC report The workflow defined in [Snakefile](Snakefile) runs the following scripts:


1. [src/01_denom.py](src/01_denom.py) - Build processed denominator files from cleaned MBSF denominator inputs.
2. [src/02_prep_adm.py](src/02_prep_adm.py) - Prepare normalized MEDPAR admission files.
3. [src/03_get_adm_2006.py](src/03_get_adm_2006.py) - Handle special 2006 admission processing.
4. [src/04_inpatient.py](src/04_inpatient.py) - Link denominator and admission data to create intermediate inpatient files.
5. [src/05_get_adm_index.py](src/05_get_adm_index.py) Generate final inpatient files with admission index logic.
6. [src/06_zcta_counts.py](src/06_zcta_counts.py) - Generate ZCTA-level yearly and daily counts.
7. [src/07_zcta_strat_counts.py](src/07_zcta_strat_counts.py) - Generate ZCTA-level yearly and daily stratified counts.
8. [src/08_county_counts.py](src/08_county_counts.py) - Generate county-level yearly and daily counts.
9. [src/09_county_strat_counts.py](src/09_county_start_counts.py) - Generate county-level yearly and daily stratified counts.

SLURM templates for each step are provided as matching `.sbatch` files in [jobs](jobs).

## Environment and datapaths setup

### 1) Activate environment

```bash
micromamba activate environment
```

### 2) Create local data links / folder structure

This repo expects a local `data/` directory in the repo root that contains a per-dataset folder
(based on your Hydra `datapaths.name`):

```
data/<datapaths.name>/
  input  -> symlink to data location
  output -> symlink or directory for parquet outputs
```

Create directories and symlinks from config:

```bash
python src/create_dir_paths datapaths=<dataset_datapaths_config>
```

Example datapaths config (`conf/datapaths/medpar_denom.yaml`):

```yaml
name: medpar_denom
dirs:
  input: "/path/to/cleaned/data"
  output: "/path/to/medicare/medpar_denom/denom"
```

## Pipeline Configuration & Execution

### Configure Paths & Settings

Pipeline configuration is managed using **Hydra** under the [`conf/`](conf) directory.

### Key configuration files

- [`conf/config.yaml`](conf/config.yaml) — main pipeline configuration  
- [`conf/datapaths/datapaths.yaml`](conf/datapaths/datapaths.yaml) — base directory structure  
- [`conf/datapaths/medpar_denom.yaml`](conf/datapaths/medpar_denom.yaml) — dataset-specific paths  
- [`conf/snakemake.yaml`](conf/snakemake.yaml) — *(optional)* execution subset for Snakemake  

Before running, make sure input/output directories resolve correctly for your environment (local symlinks or direct absolute paths).

### Configuration design

This pipeline separates **pipeline definition** from **execution control**.

#### `config.yaml` — Full pipeline definition

Defines the complete parameter space:

- year range (`year_start`, `year_end`)
- geoboundaries (`county`, `zcta`)
- temporal frequencies (`yearly`, `daily`)

This file is the **single source of truth** and is used by all scripts.

#### `snakemake.yaml` — Execution subset (optional)

Defines a subset of the pipeline to run when using Snakemake:

- selected years  
- selected geographies  
- selected temporal frequencies  

This allows:
- running smaller subsets
- debugging specific components
- avoiding full pipeline runs

### How they work together

- By default, the pipeline uses **only `config.yaml`**
- If you want to use Snakemake-specific overrides, enable it in `config.yaml`:

```yaml
defaults:
  - _self_
  - datapaths: medpar_denom
  - snakemake   # enable this
```

- To disable Snakemake overrides, simply comment it out:

```yaml
# - snakemake
```

When enabled:
- values from `snakemake.yaml` **override** the corresponding fields in `config.yaml`

### Key idea

- **`config.yaml` → what is possible**
- **`snakemake.yaml` → what to run**

## Running the Pipeline

### 1. Run with SLURM 

Each pipeline step has an sbatch script under [`jobs/`](jobs):

```bash
sbatch jobs/06_zcta_counts.sbatch
```

### 2. Run individual scripts (Hydra)

Each script can also be run directly for debugging or step-level testing.

Example ZCTA daily counts:

```bash
python src/06_zcta_counts.py \
  datapaths=medpar_denom \
  run.year=2020 \
  run.temporal_frequency=daily
```

### 3. Run full workflow with Snakemake

Always start with a dry run:

```bash
snakemake -n -p --cores 1
```

This prints the planned jobs without executing them.

### Run the full workflow

Run the full workflow with:

```bash
snakemake -p --cores 8
```

#### Run a specific target

A specific output file can be used as a Snakemake target.

Example:

```bash
snakemake -p --cores 4 /path/to/output/denom/denom_2020.parquet
```

Example QC report target:

```bash
snakemake -p --cores 1 /path/to/output/denom/qc_report/qc_report.json
```

To submit the full workflow on a SLURM cluster:

```bash
sbatch snakemake.sbatch
```

## Outputs

The exact output directories are defined in:

```text
conf/datapaths/medpar_denom.yaml
```

The workflow produces outputs with the following general structure:

```text
{output.denom}/
├── denom_{year}.parquet
└── qc_report/
    └── qc_report.json

{output.inpatient}/
└── inpatient_{year}.parquet

{output.zcta.yearly}/
├── counts_{year}.parquet
└── strat_counts_{year}.parquet

{output.zcta.daily}/
├── counts_{year}.parquet
└── strat_sparse_counts_{year}.parquet

{output.county.yearly}/
├── counts_{year}.parquet
└── strat_counts_{year}.parquet

{output.county.daily}/
├── counts_{year}.parquet
└── strat_sparse_counts_{year}.parquet
```

## QC report

The QC report is written to:

```text
{output.denom}/qc_report/qc_report.json
```

The QC report summarizes expected parquet outputs generated by the workflow. It is useful for checking that all expected denominator, inpatient, geographic count, and stratified count files were created.

To run QC through Snakemake:

```bash
snakemake -p --cores 1 /path/to/output/denom/qc_report/qc_report.json
```

To run QC directly:

```bash
python src/10_qc_report.py \
  datapaths=medpar_denom \
  run.output_file=/path/to/output/denom/qc_report/qc_report.json
```

