#!/bin/bash
#
#SBATCH -p serial_requeue # partition (queue)
#SBATCH -c 6 # number of cores
#SBATCH --mem 72GB # memory pool for all cores
#SBATCH -t 0-00:30 # time (D-HH:MM)
#SBATCH --array=2000-2018

module load python/3.10.9-fasrc01 #internal module configuration
source activate mbsf_medpar_denom
python src/inpatient.py --year $SLURM_ARRAY_TASK_ID