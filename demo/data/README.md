# Data

The tool reports of a `morloc-rnaseq` run on the yeast `test` profile of
nf-core/rnaseq (GSE110004: 7 runs of 5 samples, paired and single-end).

- `yeast/` holds the reports as `dump` wrote them, and the MultiQC config it
  used. The programs of biolib wrote them, in the formats of FastQC, Trim Galore,
  salmon, RSeQC and preseq. `copy-yeast.sh` copies them from a run's output
  directory, leaving out coverage tracks and count matrices.
- `tables.json` is those reports as a list of `QcTable`, written by
  `./demo-multiqc readReports data/yeast`. `make test` checks that it is current.
