#!/bin/bash
#
#SBATCH -p fasse # partition (queue)
#SBATCH -c 4 # number of cores
#SBATCH --mem 72GB # memory pool for all cores
#SBATCH -t 0-00:30 # time (D-HH:MM)
#SBATCH --array=2000-2018

python src/get_mbsf_medpar_denom.py --year $SLURM_ARRAY_TASK_ID
