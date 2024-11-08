#!/bin/bash
#
#SBATCH -p fasse # partition (queue)
#SBATCH -c 3 # number of cores
#SBATCH --mem 16GB # memory pool for all cores
#SBATCH -t 0-00:30 # time (D-HH:MM)
#SBATCH --array=2000-2016

python src/cause_type.py --year $SLURM_ARRAY_TASK_ID
