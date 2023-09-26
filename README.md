# mbsf_medpar_denom
Code to filter the Medicare denominator population and Medpar hospitalizations for the elderly population in the US, limited to beneficiaries with inpatient hospitalizations. 

The denominator population comprises beneficiary-level data from the CMS/Resdac Master Beneficiary Summary File (MBSF). The denominator population is limited to FFS patients for which hospitalizations are registered in the Medicare Provider Analysis and Review (MEDPAR) file. The inpatient hospitalizations are filtered for beneficiaries in the mbsf_medpar_denom file, that is US elder under standard Medicare fee-for-service insurance
CMS has inpatient hospitalization data for standard Medicare fee-for-service insurance, but doesn't have claim records for Health Maintenance Organization (HMO) plans.![image](https://github.com/NSAPH-Data-Processing/mbsf_medpar_denom/assets/19597716/017781bc-f601-4892-acc7-3d42d138243d)


Raw MBSF and MEDPAR data is previously cleaned and harmonized using the data pipelines in [Dorieh](https://github.com/NSAPH-Data-Platform) (Data for Observational Research in Environmental Health); specifically, the [Medicare data ingestion and processing pipeline](https://nsaph-data-platform.github.io/nsaph-platform-docs/common/cms/doc/pipeline/medicare.html)

## Run

### Conda Environment

**Clone the repository** Clone the repository and create a conda environment.

```bash
git clone <https://github.com/<user>/repo>
cd <repo>

conda env create -f requirements.yml
conda activate <env_name> #environment name as found in requirements.yml
```

It is also possible to use `mamba`.

```bash
mamba env create -f requirements.yml
mamba activate <env_name>
```

**Create entrypoints** Add symlinks to input, intermediate and output folders inside the corresponding `/data` subfolders.

For example:

```bash
export HOME_DIR=$(pwd)

cd $HOME_DIR/data/input/ .
ln -s <input_path> . #paths as found in data/input/README.md if any

cd $HOME_DIR/data/output/
ln -s <output_path> . #paths as found in data/output/README.md if any
```

The README.md files inside the `/data` subfolders contain path documentation for NSAPH internal purposes.

**Run pipeline** Run the script for all years:

```bash
python ./src/<main_script>.py --year <year>
```

or run the pipeline:

```bash
snakemake --cores
```

In addition, `.sbatch` templates are provided for SLURM users. Be mindful that each HPC clusters has a different configuration and the `.sbatch` files might need to be modified accordingly. 

### Container

