#!/bin/bash
#
#SBATCH -p serial_requeue # partition (queue)
#SBATCH -c 4 # number of cores per job in the array
#SBATCH --mem 24GB # memory per job in the array
#SBATCH -t 0-00:30 # time (D-HH:MM)
#SBATCH --array=2015-2018

python src/zcta_covars_strat_counts.py --year $SLURM_ARRAY_TASK_ID
