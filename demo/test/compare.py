"""Check the typed summary against the data files MultiQC wrote for the same reports."""
import ast
import csv
import json
import math
import os
import sys

data_dir, summary_path = sys.argv[1:3]
with open(summary_path) as f:
    summary = json.load(f)
failures = 0


def report(name, disagreements, count):
    global failures
    if count == 0:
        disagreements = ["nothing compared"]
    for line in disagreements[:5]:
        print("DISAGREE %s: %s" % (name, line))
    failures += len(disagreements)
    if not disagreements:
        print("%s: %d values agree" % (name, count))


def rows(file):
    with open(os.path.join(data_dir, file), newline="") as f:
        return list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def by_sample(file):
    table = rows(file)
    return {row[0]: dict(zip(table[0][1:], row[1:])) for row in table[1:]}


def table_of(section, title):
    for s in summary["sections"]:
        for t in s["tables"]:
            if s["name"] == section and t["table"]["title"] == title:
                return t["table"]
    raise KeyError((section, title))


def values(table, name):
    for column in table["columns"]:
        if column["name"] == name:
            return list(column["values"].values())[0][0]
    raise KeyError(name)


def same(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return str(a) == str(b)
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-9)


def row_names(table):
    """MultiQC's name for each row: the read file, where a sample has several."""
    reads = next((values(table, c["name"]) for c in table["columns"] if c["name"] == "Read"), None)
    if reads is None:
        return table["samples"]
    paired = {s for s, r in zip(table["samples"], reads) if r == "R2"}
    return [s + "_" + r[1] if s in paired else s for s, r in zip(table["samples"], reads)]


def check_column(section, title, name, expected):
    """`expected` maps a row name to MultiQC's value, or to None where it holds none."""
    table = table_of(section, title)
    bad, count = [], 0
    for row, value in zip(row_names(table), values(table, name)):
        want = expected(row)
        if want is None:
            bad.append("%s: MultiQC has no value" % row)
        elif not same(value, want):
            bad.append("%s: %r, MultiQC %r" % (row, value, want))
        count += 1
    report("%s / %s / %s" % (section, title, name), bad, count)


def field(file, key, convert=float):
    data = by_sample(file)
    return lambda row: convert(data[row][key]) if data.get(row, {}).get(key) else None


def check_curve(section, title, x, y, file, rename=lambda s: s):
    """Compare every point MultiQC holds; a point the table leaves out must be zero there."""
    table = table_of(section, title)
    points = dict(zip(zip(row_names(table), values(table, x)), values(table, y)))
    bad, count = [], 0
    for row, cells in by_sample(file).items():
        for cell in cells.values():
            if not cell:
                continue
            at, want = ast.literal_eval(cell)
            got = points.get((rename(row), float(at)), 0.0)
            if not same(got, float(want)):
                bad.append("%s at %s: %r, MultiQC %r" % (row, at, got, want))
            count += 1
    report("%s / %s / %s" % (section, title, y), bad, count)


for section, stage in (("FastQC (raw)", "raw"), ("FastQC (trimmed)", "trimmed")):
    file = "multiqc_fastqc_fastqc_%s.txt" % stage
    check_column(section, "Read files", "Sequences", field(file, "Total Sequences"))
    check_column(section, "Read files", "GC", field(file, "%GC"))
    check_column(section, "Read files", "Mean length", field(file, "avg_sequence_length"))
    check_column(section, "Read files", "Duplicates", field(file, "total_deduplicated_percentage", lambda v: 100 - float(v)))
    check_curve(section, "Per-base quality", "Position", "Mean phred", "fastqc_%s_per_base_sequence_quality_plot.txt" % stage)
    check_curve(section, "Per-sequence quality", "Mean phred", "Reads", "fastqc_%s_per_sequence_quality_scores_plot.txt" % stage)
    check_curve(section, "Per-sequence GC", "GC", "Reads", "fastqc_%s_per_sequence_gc_content_plot_Counts.txt" % stage)

    checks = table_of(section, "Checks")
    verdicts = by_sample(file)
    bad, count = [], 0
    reads = [c.split(" ", 1) for c in values(checks, "Check")]
    for sample, (read, check), verdict in zip(checks["samples"], reads, values(checks, "Verdict")):
        row = sample + "_" + read[1] if sample + "_1" in verdicts else sample
        want = verdicts[row][check.lower().replace(" ", "_")]
        if verdict.lower() != want:
            bad.append("%s %s: %r, MultiQC %r" % (row, check, verdict, want))
        count += 1
    report("%s / Checks / Verdict" % section, bad, count)

general = "multiqc_general_stats.txt"
check_column("Trim Galore", "Trimming", "Reads", field(general, "trim_galore-tg_total_reads", lambda v: float(v) * 1e6))
check_column("Trim Galore", "Trimming", "With adapter", field(general, "trim_galore-tg_pct_with_adapter"))
check_column("Trim Galore", "Trimming", "Passing", field(general, "trim_galore-tg_pct_passing"))


def pooled_quality_trimmed(sample):
    """From MultiQC's counts: its own percentage for a pair averages the files, weighted by bases written."""
    files = [v for k, v in by_sample("multiqc_trim_galore.txt").items() if k in (sample, sample + "_1", sample + "_2")]
    return 100.0 * sum(float(f["quality_trimmed_bp"]) for f in files) / sum(float(f["total_bp_processed"]) for f in files)


check_column("Trim Galore", "Trimming", "Quality trimmed", pooled_quality_trimmed)
check_curve("Trim Galore", "Adapter lengths", "Length", "Reads", "trim_galore_adapter_length_plot.txt")

salmon = "multiqc_salmon.txt"
check_column("Salmon", "Mapping", "Mapped", field(salmon, "percent_mapped"))
check_column("Salmon", "Mapping", "Fragments", field(salmon, "num_processed"))
check_column("Salmon", "Mapping", "Library", field(salmon, "detected_library_type", str))
check_column("Salmon", "Fragment fates", "Mapped", field(salmon, "num_mapped"))
check_column("Salmon", "Fragment fates", "Decoy", field(salmon, "num_decoy_fragments"))

for name in ("protein_coding", "ncRNA", "tRNA", "snoRNA", "pseudogene"):
    check_column("Biotypes", "Biotype counts", name, field("multiqc_featurecounts_biotype_plot.txt", name))
for name in ("One transcript", "Several genes", "Decoy (genomic)", "Unmapped"):
    check_column("Read origin", "Fragment placement", name, field("multiqc_read_origin_plot.txt", name))

strand = by_sample("multiqc_rseqc_infer_experiment.txt")
for name, keys in (("Sense", ("pe_sense", "se_sense")), ("Antisense", ("pe_antisense", "se_antisense")), ("Undetermined", ("failed",))):
    check_column("RSeQC", "Strand", name, lambda row: next(float(strand[row][k]) for k in keys if strand[row][k]))
check_column("RSeQC", "Transcript integrity", "Median TIN", field("multiqc_rseqc_tin.txt", "TIN(median)"))
check_column("RSeQC", "Transcript integrity", "Mean TIN", field("multiqc_rseqc_tin.txt", "TIN(mean)"))
check_curve("RSeQC", "Gene body coverage", "Percentile", "Reads", "rseqc_gene_body_coverage_plot_Counts.txt")
check_curve("RSeQC", "Read duplication", "Reads at position", "Positions", "rseqc_read_dups_plot.txt")

preseq = rows("preseq.txt")
complexity = table_of("Preseq", "Library complexity")
points = dict(zip(zip(complexity["samples"], values(complexity, "Total reads")), values(complexity, "Distinct reads")))
bad, count = [], 0
for row in preseq[1:]:
    sample = row[0].replace(".c_curve", "")
    for at, want in zip(preseq[0][1:], row[1:]):
        if want:
            if not same(points.get((sample, float(at))), float(want)):
                bad.append("%s at %s" % (sample, at))
            count += 1
report("Preseq / Library complexity / Distinct reads", bad, count)

pca = table_of("DESeq2", "PCA")
xy = by_sample("multiqc_deseq2_pca.txt")
bad, count = [], 0
for sample, x, y in zip(pca["samples"], *[values(pca, c["name"]) for c in pca["columns"]]):
    if not (same(x, float(xy[sample]["x"])) and same(y, float(xy[sample]["y"]))):
        bad.append(sample)
    count += 2
report("DESeq2 / PCA", bad, count)

distances = table_of("DESeq2", "Sample distances")
want = [float(v) for row in rows("multiqc_deseq2_clustering.txt") for v in row]
got = values(distances, "Distance")
report("DESeq2 / Sample distances", [] if len(got) == len(want) and all(map(same, got, want)) else ["matrix differs"], len(want))

sys.exit(1 if failures else 0)
