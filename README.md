# mbsf_medpar_outcomes_denom
Code to extract the denominator population and outcomes for the elder population in the US, limited to beneficiaries with inpatient hospitalizations. Diagnosis records per admission are used to generate dummy variables for 27 outcomes. 

The denominator population is comprised of beneficiary-level data from the CMS/Resdac Master Beneficiary Summary File (MBSF). The denominator population is limited to FFS patients for which hospitalizations are registered in the Medicare Provider Analysis and Review (MEDPAR) file. The outcomes are determined by the ICD codes in the chronic conditions algorithm in https://www2.ccwdata.org/documents/10280/19139421/ccw-chronic-condition-algorithms.pdf.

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

