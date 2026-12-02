#!/bin/sh
# Copy the tool reports of a morloc-rnaseq run into data/yeast.
# Usage: data/copy-yeast.sh RUN_DIR
set -eu
run=$1
dst=$(dirname "$0")/yeast
rm -rf "$dst"
mkdir -p "$dst/salmon"
cp "$run/strandedness.tsv" "$run/multiqc/multiqc_config.yml" "$dst/"
cp -r "$run/fastqc" "$run/trimgalore" "$dst/"
for dir in rseqc preseq biotype_counts read_origin deseq2_qc; do
  cp -r "$run/salmon/$dir" "$dst/salmon/"
done
for sample in $(tail -n +2 "$run/strandedness.tsv" | cut -f1); do
  mkdir -p "$dst/salmon/$sample"
  cp -r "$run/salmon/$sample/aux_info" "$run/salmon/$sample/libParams" \
    "$run/salmon/$sample/lib_format_counts.json" "$dst/salmon/$sample/"
done
