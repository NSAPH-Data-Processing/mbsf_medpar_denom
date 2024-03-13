#!/bin/bash
#
#SBATCH -p serial_requeue # partition (queue)
#SBATCH -c 8 # number of cores
#SBATCH --mem 96GB # memory pool for all cores
#SBATCH -t 0-00:30 # time (D-HH:MM)
#SBATCH --array=2000-2018

python src/get_medpar_hospitalizations.py --year $SLURM_ARRAY_TASK_ID