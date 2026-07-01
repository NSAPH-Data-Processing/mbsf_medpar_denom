#!/bin/bash
#SBATCH -p large # partition (queue)
#SBATCH -c 8 # number of cores per job in the array
#SBATCH --mem 108GB # total memory in the array
#SBATCH -t 0-01:00 # time (D-HH:MM)
#SBATCH -o logs/slurm/05_get_adm_index_%A_%a.out
#SBATCH -e logs/slurm/05_get_adm_index_%A_%a.err

mkdir -p logs/slurm logs/hydra/05_get_adm_index

# Activate environment

# Run your script with the specific year
python src/05_get_adm_index.py \
  hydra.run.dir=logs/hydra/05_get_adm_index