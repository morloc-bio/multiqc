"""Check QC tables and join them into a summary."""
import math

from mlc_types._lib.bio.multiqc import (
    QcColumnStats,
    QcGeneralColumn,
    QcPlot,
    QcSection,
    QcStatus,
    QcSummary,
    QcTableSummary,
    QcValues,
)


def _unique(items):
    return list(dict.fromkeys(items))



def _check_columns(where, table):
    if not table.columns:
        raise ValueError("%s: no columns" % where)
    rows = len(table.samples)
    names = set()
    for sample in table.samples:
        if not sample:
            raise ValueError("%s: blank sample name" % where)
    for column in table.columns:
        name = column.name
        if not name:
            raise ValueError("%s: a column has no name" % where)
        if name in names:
            raise ValueError("%s: duplicate column %r" % (where, name))
        names.add(name)
        values = column.values.f0
        if len(values) != rows:
            raise ValueError("%s: column %r has %d values for %d rows" % (where, name, len(values), rows))
        if isinstance(column.values, QcValues.Numbers):
            for sample, v in zip(table.samples, values):
                if v is not None and not math.isfinite(v):
                    raise ValueError("%s: column %r has %r for sample %r" % (where, name, v, sample))


def _column(where, table, name):
    for column in table.columns:
        if column.name == name:
            return column
    raise ValueError("%s: plot names no column %r" % (where, name))


def _numeric(where, table, name):
    column = _column(where, table, name)
    if not isinstance(column.values, QcValues.Numbers):
        raise ValueError("%s: column %r is not numeric" % (where, name))
    return column.values.f0


def _complete(where, name, values):
    if any(v is None for v in values):
        raise ValueError("%s: column %r has a missing value" % (where, name))


def _once(where, keys, what):
    seen = set()
    for key in keys:
        if key in seen:
            raise ValueError("%s: %r repeats in %s" % (where, key[0], what))
        seen.add(key)


def _label_columns(table):
    return [c.values.f0 for c in table.columns if isinstance(c.values, QcValues.Labels)]


def _check_plot(where, table):
    plot = table.plot
    samples = table.samples
    if plot is QcPlot.PlotBars:
        numeric = [c for c in table.columns if isinstance(c.values, QcValues.Numbers)]
        if not numeric:
            raise ValueError("%s: bars need a numeric column; there is no numeric column" % where)
        for column in numeric:
            if any(v is not None and v < 0 for v in column.values.f0):
                raise ValueError("%s: column %r has a negative value for a bar" % (where, column.name))
        _once(where, [(s,) for s in samples], "the bars")
    elif isinstance(plot, QcPlot.PlotLines):
        x_name, y_name = plot.f0, plot.f1
        xs = _numeric(where, table, x_name)
        _numeric(where, table, y_name)
        _complete(where, x_name, xs)
        _once(where, list(zip(samples, xs, *_label_columns(table))), "a curve at one x")
    elif isinstance(plot, QcPlot.PlotScatter):
        x_name, y_name = plot.f0, plot.f1
        _numeric(where, table, x_name)
        _numeric(where, table, y_name)
        _once(where, [(s,) for s in samples], "the points")
    elif isinstance(plot, QcPlot.PlotHeatmap):
        heading_name, value_name = plot.f0, plot.f1
        heading_values = _column(where, table, heading_name).values
        if not isinstance(heading_values, QcValues.Labels):
            raise ValueError("%s: heatmap headings in column %r are not labels" % (where, heading_name))
        headings = heading_values.f0
        _complete(where, heading_name, headings)
        if not isinstance(_column(where, table, value_name).values, (QcValues.Numbers, QcValues.Statuses)):
            raise ValueError("%s: heatmap values in column %r are not numbers or statuses" % (where, value_name))
        _once(where, list(zip(samples, headings)), "a heatmap column")


def _stats(column):
    values = column.values.f0
    present = [v for v in values if v is not None]
    numbers = present if isinstance(column.values, QcValues.Numbers) else []
    statuses = present if isinstance(column.values, QcValues.Statuses) else []
    return QcColumnStats(
        name=column.name,
        present=len(present),
        missing=len(values) - len(present),
        minimum=min(numbers) if numbers else None,
        maximum=max(numbers) if numbers else None,
        mean=math.fsum(numbers) / len(numbers) if numbers else None,
        passed=statuses.count(QcStatus.Pass),
        warned=statuses.count(QcStatus.Warn),
        failed=statuses.count(QcStatus.Fail),
    )


def _general(tables, samples):
    columns = []
    seen = set()
    for table in tables:
        where = "%s / %s" % (table.section, table.title)
        for column in table.columns:
            if not column.general:
                continue
            key = (table.section, column.name)
            if key in seen:
                raise ValueError("%s: general column %r is already in the section" % (where, column.name))
            seen.add(key)
            if len(set(table.samples)) != len(table.samples):
                raise ValueError("%s: general column %r needs one row per sample" % (where, column.name))
            by_sample = dict(zip(table.samples, column.values.f0))
            joined = column.model_copy(update={"values": type(column.values)([by_sample.get(s) for s in samples])})
            columns.append(QcGeneralColumn(section=table.section, column=joined))
    return columns


def summarize(title, comment, tables):
    seen = set()
    for table in tables:
        where = "%s / %s" % (table.section, table.title)
        if not table.section:
            raise ValueError("%s: no section" % where)
        if not table.title:
            raise ValueError("%s: no title" % where)
        if where in seen:
            raise ValueError("%s: duplicate table" % where)
        seen.add(where)
        _check_columns(where, table)
        _check_plot(where, table)
    samples = _unique(s for table in tables for s in table.samples)
    sections = []
    for name in _unique(table.section for table in tables):
        summaries = []
        for table in tables:
            if table.section == name:
                rows = set(table.samples)
                summaries.append(
                    QcTableSummary(
                        table=table,
                        columns=[_stats(c) for c in table.columns],
                        absent=[s for s in samples if s not in rows],
                    )
                )
        sections.append(QcSection(name=name, tables=summaries))
    return QcSummary(
        title=title,
        comment=comment,
        samples=samples,
        tools=_unique(table.tool for table in tables if table.tool),
        general=_general(tables, samples),
        sections=sections,
    )
