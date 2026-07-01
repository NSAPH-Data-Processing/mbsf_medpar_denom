#!/bin/bash
#SBATCH -p large # partition (queue)
#SBATCH -c 8 # number of cores per job in the array
#SBATCH --mem 96GB # total memory in the array
#SBATCH -t 0-02:00 # time (D-HH:MM)
#SBATCH --array=0-21
#SBATCH -o logs/slurm/02_prep_adm_%A_%a.out
#SBATCH -e logs/slurm/02_prep_adm_%A_%a.err

mkdir -p logs/slurm logs/hydra/02_prep_adm

# Activate environment

YEARS=($(seq 2000 2021))
YEAR=${YEARS[$SLURM_ARRAY_TASK_ID]}

python src/02_prep_adm.py \
  run.year=${YEAR} \
  hydra.run.dir=logs/hydra/02_prep_adm/${YEAR}