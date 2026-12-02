"""Read the tool reports of one RNA-seq run as typed QC tables."""
import csv
import json
import os
import re

from mlc_types._lib.bio.multiqc import QcColumn, QcPlot, QcStatus, QcTable, QcValues

PLOT_TABLE = QcPlot.PlotTable
PLOT_BARS = QcPlot.PlotBars
STATUS = {"pass": QcStatus.Pass, "warn": QcStatus.Warn, "fail": QcStatus.Fail}


def _column(kind, name, values, unit="", description="", general=False):
    return QcColumn(name=name, description=description, unit=unit, general=general, values=kind(values))


def _numbers(name, values, unit="", description="", general=False):
    return _column(QcValues.Numbers, name, [float(v) for v in values], unit, description, general)


def _labels(name, values):
    return _column(QcValues.Labels, name, values)


def _table(section, title, description, tool, samples, columns, plot):
    return QcTable(
        section=section,
        title=title,
        description=description,
        tool=tool,
        samples=samples,
        columns=columns,
        plot=plot,
    )


def _lines(section, title, description, tool, rows, x, y, x_unit="", y_unit=""):
    """A curve table from (sample, read, x, y) rows; `read` is None if a curve has one per sample."""
    columns = [_numbers(x, [r[2] for r in rows], x_unit), _numbers(y, [r[3] for r in rows], y_unit)]
    if rows and rows[0][1] is not None:
        columns.insert(0, _labels("Read", [r[1] for r in rows]))
    return _table(section, title, description, tool, [r[0] for r in rows], columns, QcPlot.PlotLines(x, y))


def _bars(section, title, description, tool, samples, parts, unit):
    """A stacked bar table from (name, values) parts, leaving out parts that are zero everywhere."""
    columns = [_numbers(name, values, unit) for name, values in parts if any(values)]
    return _table(section, title, description, tool, samples, columns, PLOT_BARS)


def _text(path):
    with open(path) as f:
        return f.read()


def _json(path):
    with open(path) as f:
        return json.load(f)


def _tsv(path):
    """The rows of a tab-separated file, without its `#` comment lines."""
    with open(path, newline="") as f:
        return [r for r in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if r and not r[0].startswith("#")]


def _pairs(path):
    """The (x, y) rows below a one-line header."""
    return [(float(x), float(y)) for x, y in _tsv(path)[1:]]


def _fastqc_modules(path):
    """Each module of a FastQC report: name -> (status, data rows, comment rows)."""
    modules = {}
    name = None
    for line in _text(path).splitlines():
        if line.startswith(">>END_MODULE"):
            name = None
        elif line.startswith(">>"):
            name, status = line[2:].split("\t")
            modules[name] = (status, [], [])
        elif name is not None:
            cells = line.split("\t")
            modules[name][2 if line.startswith("#") else 1].append(cells)
    return modules


def _read_files(root, sample, infix):
    """The FastQC report of each read file of a sample, as (read, path)."""
    base = os.path.join(root, "%s_%s" % (sample, infix))
    if os.path.isdir(base + "_1_fastqc"):
        reads = [("R1", base + "_1_fastqc"), ("R2", base + "_2_fastqc")]
    else:
        reads = [("R1", base + "_fastqc")]
    return [(read, os.path.join(path, "fastqc_data.txt")) for read, path in reads]


def _fastqc_tables(section, stage, infix, root, samples):
    reports = []
    for sample in samples:
        for read, path in _read_files(os.path.join(root, stage), sample, infix):
            reports.append((sample, read, _fastqc_modules(path)))
    keys = [r[0] for r in reports]
    reads = [r[1] for r in reports]

    def basic(modules, measure):
        return dict(modules["Basic Statistics"][1])[measure]

    def mean_length(modules):
        rows = [(float(n), float(c)) for n, c in modules["Sequence Length Distribution"][1]]
        return sum(n * c for n, c in rows) / sum(c for _, c in rows)

    def duplicates(modules):
        comments = modules["Sequence Duplication Levels"][2]
        return 100 - float(dict(c for c in comments if len(c) == 2)["#Total Deduplicated Percentage"])

    def curve(module, value):
        return [
            (sample, read, float(cells[0]), value(cells))
            for sample, read, modules in reports
            for cells in modules[module][1]
        ]

    checks = [name for name in reports[0][2]]
    cells = [(sample, read, name, modules[name][0]) for sample, read, modules in reports for name in checks]
    tool = "seqqc"
    return [
        _table(
            section,
            "Read files",
            "One row per read file.",
            tool,
            keys,
            [
                _labels("Read", reads),
                _numbers("Sequences", [basic(r[2], "Total Sequences") for r in reports], "reads"),
                _numbers("GC", [basic(r[2], "%GC") for r in reports], "%"),
                _numbers("Mean length", [mean_length(r[2]) for r in reports], "bp"),
                _numbers("Duplicates", [duplicates(r[2]) for r in reports], "%"),
            ],
            PLOT_TABLE,
        ),
        _lines(
            section, "Per-base quality", "Mean phred at each position of the read.", tool,
            curve("Per base sequence quality", lambda c: float(c[1])), "Position", "Mean phred", "bp",
        ),
        _lines(
            section, "Per-sequence quality", "Reads at each mean phred.", tool,
            curve("Per sequence quality scores", lambda c: float(c[1])), "Mean phred", "Reads",
        ),
        _lines(
            section, "Per-sequence GC", "Reads at each GC content.", tool,
            curve("Per sequence GC content", lambda c: float(c[1])), "GC", "Reads", "%",
        ),
        _lines(
            section, "Adapter content", "Reads holding any known adapter by this position.", tool,
            curve("Adapter Content", lambda c: sum(float(v) for v in c[1:])), "Position", "With adapter", "bp", "%",
        ),
        _table(
            section,
            "Checks",
            "The verdict of each module on each read file.",
            tool,
            [c[0] for c in cells],
            [
                _labels("Check", ["%s %s" % (c[1], c[2]) for c in cells]),
                _column(QcValues.Statuses, "Verdict", [STATUS[c[3]] for c in cells]),
            ],
            QcPlot.PlotHeatmap("Check", "Verdict"),
        ),
    ]


def _trim_tables(root, samples):
    section = "Trim Galore"
    tool = "trim"
    per_sample = []
    for sample in samples:
        paired = os.path.join(root, "trimgalore", sample + "_1.fastq.gz_trimming_report.json")
        if os.path.exists(paired):
            names = [("R1", paired), ("R2", paired.replace("_1.fastq", "_2.fastq"))]
        else:
            names = [("R1", os.path.join(root, "trimgalore", sample + ".fastq.gz_trimming_report.json"))]
        per_sample.append([(read, _json(path)) for read, path in names])

    def total(reports, group, field):
        return sum(r[group][field] for _, r in reports)

    def percent(reports, group, field, whole):
        return 100.0 * total(reports, group, field) / total(reports, group, whole)

    def first(field):
        return [reports[0][1]["read_processing"][field] for reports in per_sample]

    rows = [
        (sample, read, float(n), float(c))
        for sample, reports in zip(samples, per_sample)
        for read, report in reports
        for adapter in report["adapter_trimming"]
        for n, c in sorted(adapter["length_distribution"].items(), key=lambda kv: int(kv[0]))
    ]
    return [
        _table(
            section,
            "Trimming",
            "Totals over the read files of each sample.",
            tool,
            samples,
            [
                _numbers("Reads", [total(r, "read_processing", "total_reads") for r in per_sample], general=True),
                _numbers(
                    "With adapter",
                    [percent(r, "read_processing", "reads_with_adapter", "total_reads") for r in per_sample],
                    "%",
                    general=True,
                ),
                _numbers(
                    "Passing",
                    [percent(r, "read_processing", "reads_written", "total_reads") for r in per_sample],
                    "%",
                    general=True,
                ),
                _numbers(
                    "Quality trimmed",
                    [percent(r, "basepair_processing", "quality_trimmed_bp", "total_bp_processed") for r in per_sample],
                    "%",
                ),
            ],
            PLOT_TABLE,
        ),
        _bars(
            section,
            "Read fates",
            "What became of the reads of the first read file.",
            tool,
            samples,
            [
                ("Kept", first("reads_written")),
                ("Too short", first("reads_too_short")),
                ("Too long", first("reads_too_long")),
                ("Too many Ns", first("reads_too_many_n")),
            ],
            "reads",
        ),
        _lines(section, "Adapter lengths", "Adapter bases removed from a read.", tool, rows, "Length", "Reads", "bp"),
    ]


def _flen_rows(sample, path):
    density = [float(v) for v in _text(path).split()]
    last = max((i for i, v in enumerate(density) if v > 0), default=-1)
    return [(sample, None, float(i), v) for i, v in enumerate(density[: last + 1])]


def _salmon_tables(root, samples):
    section = "Salmon"
    tool = "quant"
    meta = [_json(os.path.join(root, "salmon", s, "aux_info", "meta_info.json")) for s in samples]
    flen = [
        row
        for s in samples
        for row in _flen_rows(s, os.path.join(root, "salmon", s, "libParams", "flenDist.txt"))
    ]
    return [
        _table(
            section,
            "Mapping",
            "Fragments processed and mapped.",
            tool,
            samples,
            [
                _numbers("Mapped", [m["percent_mapped"] for m in meta], "%", general=True),
                _numbers("Fragments", [m["num_processed"] for m in meta], general=True),
                _labels("Library", [m["detected_library_type"] for m in meta]),
            ],
            PLOT_TABLE,
        ),
        _bars(
            section,
            "Fragment fates",
            "Where the processed fragments went.",
            tool,
            samples,
            [
                ("Mapped", [m["num_mapped"] for m in meta]),
                ("Decoy", [m["num_decoy_fragments"] for m in meta]),
                ("Unmapped", [m["num_processed"] - m["num_mapped"] - m["num_decoy_fragments"] for m in meta]),
            ],
            "fragments",
        ),
        _lines(
            section,
            "Fragment lengths",
            "Density of fragment lengths; single-end reads measure none.",
            tool,
            flen,
            "Length",
            "Density",
            "bp",
        ),
    ]


def _infer_experiment(path):
    text = _text(path)
    explained = re.findall(r'explained by "[^"]+": ([0-9.]+)', text)
    failed = re.search(r"failed to determine: ([0-9.]+)", text)
    if len(explained) != 2 or failed is None:
        raise ValueError("%s: not an infer_experiment report" % path)
    return float(explained[0]), float(explained[1]), float(failed.group(1))


def _rseqc_tables(root, samples):
    section = "RSeQC"
    tool = "alnqc"
    base = os.path.join(root, "salmon", "rseqc")
    body = []
    for s in samples:
        heading, values = _tsv(os.path.join(base, "genebody_coverage", s + ".geneBodyCoverage.txt"))
        body += [(s, None, float(p), float(v)) for p, v in zip(heading[1:], values[1:])]
    strand = [_infer_experiment(os.path.join(base, "infer_experiment", s + ".infer_experiment.txt")) for s in samples]
    tin = [_tsv(os.path.join(base, "tin", s + ".summary.txt"))[1] for s in samples]
    dups = [
        (s, None, x, y)
        for s in samples
        for x, y in _pairs(os.path.join(base, "read_duplication", s + ".pos.DupRate.xls"))
    ]
    return [
        _lines(section, "Gene body coverage", "Reads along the length of a gene.", tool, body, "Percentile", "Reads", "%"),
        _bars(
            section,
            "Strand",
            "Fractions of reads by strand; a reverse library is mostly antisense.",
            tool,
            samples,
            [
                ("Sense", [x[0] for x in strand]),
                ("Antisense", [x[1] for x in strand]),
                ("Undetermined", [x[2] for x in strand]),
            ],
            "",
        ),
        _table(
            section,
            "Transcript integrity",
            "TIN over expressed transcripts.",
            tool,
            samples,
            [
                _numbers("Median TIN", [row[2] for row in tin], general=True),
                _numbers("Mean TIN", [row[1] for row in tin]),
                _numbers("TIN deviation", [row[3] for row in tin]),
            ],
            PLOT_TABLE,
        ),
        _lines(section, "Read duplication", "Distinct positions by how many reads start there.", "dup", dups, "Reads at position", "Positions"),
    ]


def _preseq_tables(root, samples):
    rows = [
        (s, None, x, y)
        for s in samples
        for x, y in _pairs(os.path.join(root, "salmon", "preseq", s + ".c_curve.txt"))
    ]
    return [_lines("Preseq", "Library complexity", "Distinct reads as reads are drawn.", "dup", rows, "Total reads", "Distinct reads")]


def _biotype_tables(root, samples):
    section = "Biotypes"
    base = os.path.join(root, "salmon", "biotype_counts")
    counts = [dict(_tsv(os.path.join(base, s + ".biotype_counts_mqc.tsv"))) for s in samples]
    names = list(dict.fromkeys(name for c in counts for name in c))
    rrna = [_tsv(os.path.join(base, s + ".biotype_counts_rrna_mqc.tsv"))[1][1] for s in samples]
    return [
        _bars(
            section,
            "Biotype counts",
            "Fragments by the biotype of their gene.",
            "alnqc",
            samples,
            [(name, [float(c.get(name, 0)) for c in counts]) for name in names],
            "fragments",
        ),
        _table(
            section,
            "rRNA",
            "Reads overlapping rRNA features.",
            "alnqc",
            samples,
            [_numbers("rRNA", rrna, "%", general=True)],
            PLOT_TABLE,
        ),
    ]


def _origin_tables(root, samples):
    rows = [_tsv(os.path.join(root, "salmon", "read_origin", s + ".read_origin_mqc.tsv")) for s in samples]
    names = rows[0][0][1:]
    return [
        _bars(
            "Read origin",
            "Fragment placement",
            "Fragments by where the mapper placed them.",
            "alnqc",
            samples,
            [(name, [float(r[1][i + 1]) for r in rows]) for i, name in enumerate(names)],
            "%",
        )
    ]


def _deseq2_tables(root):
    section = "DESeq2"
    base = os.path.join(root, "salmon", "deseq2_qc")
    pca = _tsv(os.path.join(base, "deseq2.pca.vals_mqc.tsv"))
    x, y = pca[0][1:3]
    names = [row[0] for row in pca[1:]]
    distances = _tsv(os.path.join(base, "deseq2.sample.dists_mqc.tsv"))
    cells = [
        (row[0], other, float(value))
        for row in distances[1:]
        for other, value in zip(distances[0][1:], row[1:])
    ]
    return [
        _table(
            section,
            "PCA",
            "Samples on the first two components of the variance-stabilized gene counts.",
            "deseq2",
            names,
            [_numbers(x, [row[1] for row in pca[1:]]), _numbers(y, [row[2] for row in pca[1:]])],
            QcPlot.PlotScatter(x, y),
        ),
        _table(
            section,
            "Sample distances",
            "Euclidean distance between samples.",
            "deseq2",
            [c[0] for c in cells],
            [_labels("Sample", [c[1] for c in cells]), _numbers("Distance", [c[2] for c in cells])],
            QcPlot.PlotHeatmap("Sample", "Distance"),
        ),
    ]


def read_reports(root):
    roster = _tsv(os.path.join(root, "strandedness.tsv"))
    if roster[0][:4] != ["sample", "pilot_call", "full_call", "used"]:
        raise ValueError("%s/strandedness.tsv: unexpected columns %r" % (root, roster[0]))
    rows = roster[1:]
    samples = [row[0] for row in rows]
    strandedness = _table(
        "Run",
        "Strandedness",
        "The strand each sample was quantified with, and the adapter found.",
        "rnaseq",
        samples,
        [
            _labels("Pilot call", [row[1] for row in rows]),
            _labels("Full call", [row[2] for row in rows]),
            _labels("Used", [row[3] for row in rows]),
            _labels("Adapter", [row[4] for row in rows]),
        ],
        PLOT_TABLE,
    )
    return (
        [strandedness]
        + _fastqc_tables("FastQC (raw)", "fastqc/raw", "raw", root, samples)
        + _trim_tables(root, samples)
        + _fastqc_tables("FastQC (trimmed)", "fastqc/trim", "trimmed", root, samples)
        + _salmon_tables(root, samples)
        + _biotype_tables(root, samples)
        + _origin_tables(root, samples)
        + _rseqc_tables(root, samples)
        + _preseq_tables(root, samples)
        + _deseq2_tables(root)
    )
