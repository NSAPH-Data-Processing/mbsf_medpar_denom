#!/bin/bash
#SBATCH --job-name=mbsf_medpar_denom
#SBATCH --cpus-per-task=8
#SBATCH --mem=108G    
#SBATCH --time=01:00:00
#SBATCH --partition=large
#SBATCH --output=logs/slurm-%j.out
#SBATCH --error=logs/slurm-%j.err

# Activate environment

# Run Snakemake
snakemake --unlock
snakemake --cores 4 --rerun-incomplete