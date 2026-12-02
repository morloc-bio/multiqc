"""A QC summary as one self-contained HTML page."""
import html
import json
import math

from mlc_types._lib.bio.multiqc import QcPlot, QcValues

SERIES_SLOTS = 8
STATUS_WORD = ("pass", "warn", "fail")
STATUS_LETTER = ("P", "W", "F")
RAMP_STEPS = 7
CHAR_WIDTH = 8.2
WIDTH = 860

STYLE = """
.viz-root {
  color-scheme: light;
  --plane: #f9f9f7; --surface: #fcfcfb; --ink: #0b0b0b; --ink2: #52514e; --muted: #6f6d68;
  --grid: #e1e0d9; --axis: #c3c2b7; --databar: #cde2fb; --curve: #2a78d6;
  --s1: #2a78d6; --s2: #eb6834; --s3: #1baf7a; --s4: #eda100;
  --s5: #e87ba4; --s6: #008300; --s7: #6250d6; --s8: #e34948;
  --q0: #cde2fb; --q1: #9ec5f4; --q2: #6da7ec; --q3: #3987e5; --q4: #256abf; --q5: #184f95; --q6: #0d366b;
  --q-ink0: #0b0b0b; --q-ink1: #0b0b0b; --q-ink2: #0b0b0b; --q-ink3: #ffffff;
  --q-ink4: #ffffff; --q-ink5: #ffffff; --q-ink6: #ffffff;
}
@media (prefers-color-scheme: dark) {
  .viz-root {
    color-scheme: dark;
    --plane: #0d0d0d; --surface: #1a1a19; --ink: #f0efec; --ink2: #c3c2b7; --muted: #898781;
    --grid: #2c2c2a; --axis: #383835; --databar: #184f95; --curve: #3987e5;
    --s1: #3987e5; --s2: #d95926; --s3: #199e70; --s4: #c98500;
    --s5: #d55181; --s6: #008300; --s7: #9085e9; --s8: #e66767;
    --q0: #0d366b; --q1: #184f95; --q2: #256abf; --q3: #3987e5; --q4: #6da7ec; --q5: #9ec5f4; --q6: #cde2fb;
    --q-ink0: #ffffff; --q-ink1: #ffffff; --q-ink2: #ffffff; --q-ink3: #0b0b0b;
    --q-ink4: #0b0b0b; --q-ink5: #0b0b0b; --q-ink6: #0b0b0b;
  }
}
* { box-sizing: border-box; }
body { margin: 0; }
.viz-root {
  background: var(--plane); color: var(--ink); min-height: 100vh; padding: 2rem 1rem;
  font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
}
main { max-width: 60rem; margin: 0 auto; }
h1 { font-size: 1.6rem; margin: 0 0 0.25rem; }
h2 { font-size: 1.2rem; margin: 2.5rem 0 0.75rem; }
h3 { font-size: 1rem; margin: 0 0 0.25rem; }
p { margin: 0.25rem 0; color: var(--ink2); }
a { color: inherit; }
nav { margin: 0.75rem 0 0; color: var(--ink2); }
nav a { margin-right: 0.9rem; }
.card { background: var(--surface); border: 1px solid var(--grid); border-radius: 8px; padding: 1rem; margin: 0 0 1rem; }
.tool, .absent { font-size: 0.85rem; color: var(--muted); }
.plot { margin-top: 0.75rem; overflow-x: auto; }
.legend { display: flex; flex-wrap: wrap; gap: 0.25rem 0.9rem; margin-top: 0.5rem; font-size: 0.85rem; color: var(--ink2); }
.key { display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 0.35rem; vertical-align: -1px; }
.key.line { height: 2px; border-radius: 1px; vertical-align: 3px; }
details { margin-top: 0.75rem; }
summary { cursor: pointer; color: var(--ink2); font-size: 0.85rem; }
.scroll { overflow-x: auto; max-height: 28rem; overflow-y: auto; margin-top: 0.5rem; }
table { border-collapse: collapse; font-size: 0.85rem; font-variant-numeric: tabular-nums; }
th, td { padding: 0.2rem 0.6rem; border-bottom: 1px solid var(--grid); text-align: right; white-space: nowrap; }
thead { position: sticky; top: 0; }
th { font-weight: 600; color: var(--ink2); background: var(--surface); }
th.text, td.text { text-align: left; }
th.group { text-align: center; border-left: 1px solid var(--grid); }
.general th { white-space: normal; }
.general th.text { white-space: nowrap; }
td.bar { background: linear-gradient(90deg, var(--databar) calc(var(--f) * 100%), transparent 0); }
.none { color: var(--muted); }
.status::before { content: ""; display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 0.35rem; }
.status.pass::before { background: #0ca30c; }
.status.warn::before { background: #fab219; }
.status.fail::before { background: #d03b3b; }
svg { display: block; max-width: 100%; height: auto; font-size: 12px; }
svg text { fill: var(--ink2); }
svg .tick { fill: var(--muted); }
svg .gridline { stroke: var(--grid); stroke-width: 1; }
svg .baseline { stroke: var(--axis); stroke-width: 1; }
svg .curve { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
svg .curve.many { stroke: var(--curve); stroke-opacity: 0.35; }
svg .curve.on { stroke-opacity: 1; stroke-width: 2.5; }
svg .cross { stroke: var(--axis); stroke-width: 1; visibility: hidden; }
svg .dot { fill: var(--s1); stroke: var(--surface); stroke-width: 2; }
svg .hit { fill: transparent; }
svg [data-tip]:hover { opacity: 0.8; }
svg rect.heat { stroke: var(--surface); stroke-width: 2; }
svg text.cell { font-size: 11px; font-weight: 600; text-anchor: middle; }
svg rect.st-pass { fill: #0ca30c; } svg text.st-pass { fill: #ffffff; }
svg rect.st-warn { fill: #fab219; } svg text.st-warn { fill: #0b0b0b; }
svg rect.st-fail { fill: #d03b3b; } svg text.st-fail { fill: #ffffff; }
#tip {
  position: fixed; display: none; pointer-events: none; z-index: 10; max-width: 26rem;
  background: var(--surface); color: var(--ink); border: 1px solid var(--axis); border-radius: 6px;
  padding: 0.35rem 0.55rem; font-size: 0.8rem; white-space: pre-line; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}
"""

SCRIPT = """
(function () {
  var tip = document.getElementById("tip");
  function show(text, x, y) {
    tip.textContent = text;
    tip.style.display = "block";
    var w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(4, Math.min(x + 14, window.innerWidth - w - 4)) + "px";
    tip.style.top = Math.max(4, Math.min(y + 14, window.innerHeight - h - 4)) + "px";
  }
  function hide() { tip.style.display = "none"; }
  document.addEventListener("pointermove", function (e) {
    var mark = e.target.closest ? e.target.closest("[data-tip]") : null;
    if (mark) { show(mark.getAttribute("data-tip"), e.clientX, e.clientY); }
    else if (!(e.target.closest && e.target.closest("svg.lines"))) { hide(); }
  });
  document.querySelectorAll("svg.lines").forEach(function (svg) {
    var data = JSON.parse(svg.querySelector("script").textContent);
    var cross = svg.querySelector(".cross");
    var paths = svg.querySelectorAll("path.curve");
    var index = 0;
    function draw(i, wanted, x, y) {
      index = Math.max(0, Math.min(i, data.xs.length - 1));
      var at = data.xs[index];
      var px = data.left + (at - data.xmin) * data.xscale;
      cross.setAttribute("x1", px);
      cross.setAttribute("x2", px);
      cross.style.visibility = "visible";
      var best = -1, gap = Infinity, lines = [];
      data.curves.forEach(function (c, k) {
        var v = c.ys[index];
        if (v === undefined || v === null) { return; }
        var py = data.bottom - (v - data.ymin) * data.yscale;
        var d = Math.abs(py - wanted);
        if (d < gap) { gap = d; best = k; }
        lines.push(c.shown[index] + "  " + c.name);
      });
      paths.forEach(function (p, k) { p.classList.toggle("on", k === best); });
      var head = data.xname + " " + at;
      var text = data.curves.length <= data.listed
        ? [head].concat(lines).join("\\n")
        : best < 0 ? head
        : [head, data.curves[best].shown[index] + "  " + data.curves[best].name].join("\\n");
      show(text, x, y);
    }
    function point(e) {
      var box = svg.getBoundingClientRect();
      var k = box.width / data.width;
      return [(e.clientX - box.left) / k, (e.clientY - box.top) / k];
    }
    svg.addEventListener("pointermove", function (e) {
      var p = point(e);
      var at = data.xmin + (p[0] - data.left) / data.xscale;
      var i = 0, gap = Infinity;
      data.xs.forEach(function (x, j) { var d = Math.abs(x - at); if (d < gap) { gap = d; i = j; } });
      draw(i, p[1], e.clientX, e.clientY);
    });
    function leave() {
      cross.style.visibility = "hidden";
      paths.forEach(function (p) { p.classList.remove("on"); });
      hide();
    }
    svg.addEventListener("pointerleave", leave);
    svg.addEventListener("blur", leave);
    function keyed(i) {
      var box = svg.getBoundingClientRect();
      draw(i, data.bottom / 2, box.left + box.width / 2, box.top + 8);
    }
    svg.addEventListener("focus", function () { keyed(index); });
    svg.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") { keyed(index + 1); e.preventDefault(); }
      if (e.key === "ArrowLeft") { keyed(index - 1); e.preventDefault(); }
    });
  });
})();
"""


def _e(text):
    return html.escape(str(text), quote=True)


def _number(v):
    if float(v).is_integer() and abs(v) < 1e15:
        return "{:,d}".format(int(v))
    if abs(v) >= 1000:
        return "{:,.1f}".format(v)
    if abs(v) >= 1:
        return "{:.2f}".format(v)
    return "{:.3g}".format(v)


def _with_unit(v, unit):
    if unit == "%":
        return _number(v) + "%"
    return _number(v) + (" " + unit if unit else "")


def _heading(column):
    return column.name + (" (" + column.unit + ")" if column.unit else "")


def _tick(v):
    a = abs(v)
    if a >= 1e9:
        return _trim(v / 1e9) + "G"
    if a >= 1e6:
        return _trim(v / 1e6) + "M"
    if a >= 1e4:
        return _trim(v / 1e3) + "K"
    return "{:,d}".format(int(v)) if float(v).is_integer() else _trim(v)


def _trim(v):
    return "{:.6g}".format(v)


def _nice_ticks(low, high, count=5):
    if low == high:
        low, high = (0.0, 1.0) if low == 0 else (low - abs(low) / 2, high + abs(high) / 2)
    step = (high - low) / max(count, 1)
    power = 10 ** math.floor(math.log10(step))
    for factor in (1, 2, 2.5, 5, 10):
        if factor * power >= step:
            step = factor * power
            break
    first = math.floor(low / step)
    last = math.ceil(high / step)
    return [i * step for i in range(first, last + 1)]


def _label_width(names):
    return int(max([len(n) for n in names] + [4]) * CHAR_WIDTH) + 12


def _slot(i):
    return "var(--s%d)" % (i % SERIES_SLOTS + 1)


def _legend(names, line=False):
    keys = []
    for i, name in enumerate(names):
        cls = "key line" if line else "key"
        keys.append('<span><span class="%s" style="background:%s"></span>%s</span>' % (cls, _slot(i), _e(name)))
    return '<div class="legend">%s</div>' % "".join(keys)


def _cell(values, value):
    if value is None:
        return '<td class="none">-</td>'
    if isinstance(values, QcValues.Numbers):
        return "<td>%s</td>" % _e(_number(value))
    if isinstance(values, QcValues.Statuses):
        word = STATUS_WORD[value.value]
        return '<td class="text"><span class="status %s">%s</span></td>' % (word, word)
    return '<td class="text">%s</td>' % _e(value)


def _table_view(table):
    columns = table.columns
    head = '<th class="text">Sample</th>'
    for c in columns:
        cls = "" if isinstance(c.values, QcValues.Numbers) else ' class="text"'
        title = ' title="%s"' % _e(c.description) if c.description else ""
        head += "<th%s%s>%s</th>" % (cls, title, _e(_heading(c)))
    rows = []
    cells = [c.values.f0 for c in columns]
    for i, sample in enumerate(table.samples):
        row = '<td class="text">%s</td>' % _e(sample)
        for c, values in zip(columns, cells):
            row += _cell(c.values, values[i])
        rows.append("<tr>%s</tr>" % row)
    return '<div class="scroll"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (head, "".join(rows))


def _column(table, name):
    for c in table.columns:
        if c.name == name:
            return c


def _aria(table, what):
    return _e("%s of %s. The values are in the table below." % (what, table.title))


def _bars(table):
    samples = table.samples
    numeric = [c for c in table.columns if isinstance(c.values, QcValues.Numbers)]
    parts = [(c.name, c.unit, c.values.f0) for c in numeric]
    if len(parts) > SERIES_SLOTS:
        kept = parts[: SERIES_SLOTS - 1]
        rest = parts[SERIES_SLOTS - 1 :]
        other = [math.fsum(p[2][i] or 0.0 for p in rest) for i in range(len(samples))]
        parts = kept + [("Other", rest[0][1] if len({p[1] for p in rest}) == 1 else "", other)]
    totals = [math.fsum(p[2][i] or 0.0 for p in parts) for i in range(len(samples))]
    ticks = _nice_ticks(0.0, max(totals) or 1.0)
    top = ticks[-1]
    left = _label_width(samples)
    row, bar = 26, 18
    head = 22
    plot_w = max(WIDTH - left - 16, 320)
    width = left + plot_w + 16
    height = head + row * len(samples) + 6
    out = ['<svg viewBox="0 0 %d %d" width="%d" role="img" aria-label="%s">' % (width, height, width, _aria(table, "Bars"))]
    for t in ticks:
        x = left + plot_w * t / top
        out.append('<line class="gridline" x1="%.1f" x2="%.1f" y1="%d" y2="%d"/>' % (x, x, head, height - 6))
        out.append('<text class="tick" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x, head - 8, _e(_tick(t))))
    out.append('<line class="baseline" x1="%d" x2="%d" y1="%d" y2="%d"/>' % (left, left, head, height - 6))
    for i, sample in enumerate(samples):
        y = head + row * i + (row - bar) / 2
        out.append('<text x="%d" y="%.1f" text-anchor="end">%s</text>' % (left - 8, y + bar - 5, _e(sample)))
        x = float(left)
        filled = [k for k, p in enumerate(parts) if p[2][i]]
        for k in filled:
            name, unit, values = parts[k]
            w = plot_w * values[i] / top
            share = 100.0 * values[i] / totals[i]
            tip = "%s\n%s: %s (%.1f%% of the bar)" % (sample, name, _with_unit(values[i], unit), share)
            shown = max(w - 2 if k != filled[-1] else w, 0.5)
            if k == filled[-1] and shown >= 4:
                d = "M%.1f %.1fh%.1fq4 0 4 4v%dq0 4 -4 4h-%.1fz" % (x, y, shown - 4, bar - 8, shown - 4)
                out.append('<path d="%s" style="fill:%s" data-tip="%s"/>' % (d, _slot(k), _e(tip)))
            else:
                out.append(
                    '<rect x="%.1f" y="%.1f" width="%.1f" height="%d" style="fill:%s" data-tip="%s"/>'
                    % (x, y, shown, bar, _slot(k), _e(tip))
                )
            x += w
    out.append("</svg>")
    legend = _legend([p[0] for p in parts]) if len(parts) > 1 else ""
    return "".join(out) + legend


def _axes(out, xticks, yticks, sx, sy, left, right, top, bottom, x_title, y_title):
    for t in yticks:
        y = sy(t)
        out.append('<line class="gridline" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/>' % (left, right, y, y))
        out.append('<text class="tick" x="%d" y="%.1f" text-anchor="end">%s</text>' % (left - 6, y + 4, _e(_tick(t))))
    for t in xticks:
        x = sx(t)
        out.append('<line class="baseline" x1="%.1f" x2="%.1f" y1="%d" y2="%d"/>' % (x, x, bottom, bottom + 4))
        out.append('<text class="tick" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x, bottom + 17, _e(_tick(t))))
    out.append('<line class="baseline" x1="%d" x2="%d" y1="%d" y2="%d"/>' % (left, right, bottom, bottom))
    out.append('<text x="%d" y="%d" text-anchor="middle">%s</text>' % ((left + right) / 2, bottom + 34, _e(x_title)))
    out.append('<text x="%d" y="%d" text-anchor="start">%s</text>' % (left - 44, top - 10, _e(y_title)))


def _lines(table, roster):
    x_name, y_name = table.plot.f0, table.plot.f1
    x_col, y_col = _column(table, x_name), _column(table, y_name)
    xs, ys = x_col.values.f0, y_col.values.f0
    labels = [c.values.f0 for c in table.columns if isinstance(c.values, QcValues.Labels)]
    curves = {}
    for i, sample in enumerate(table.samples):
        curves.setdefault((sample, *[column[i] for column in labels]), []).append((xs[i], ys[i]))
    known = [y for y in ys if y is not None]
    xticks = _nice_ticks(min(xs), max(xs))
    yticks = _nice_ticks(min(known), max(known)) if known else [0.0, 1.0]
    width, height = WIDTH, 300
    left, right, top, bottom = 56, width - 16, 28, height - 42
    xmin, xmax, ymin, ymax = xticks[0], xticks[-1], yticks[0], yticks[-1]
    xscale = (right - left) / (xmax - xmin)
    yscale = (bottom - top) / (ymax - ymin)
    sx = lambda v: left + (v - xmin) * xscale
    sy = lambda v: bottom - (v - ymin) * yscale
    names = [" - ".join(str(part) for part in key if part is not None) for key in curves]
    colored = len(names) <= SERIES_SLOTS
    same_people = colored and len(roster) <= SERIES_SLOTS and set(names) <= set(roster)
    order = [roster.index(n) if same_people else i for i, n in enumerate(names)]
    out = [
        '<svg class="lines" viewBox="0 0 %d %d" width="%d" tabindex="0" role="img" aria-label="%s">'
        % (width, height, width, _aria(table, "Curves"))
    ]
    _axes(out, xticks, yticks, sx, sy, left, right, top, bottom, _heading(x_col), _heading(y_col))
    for slot, points in zip(order, curves.values()):
        path = []
        pen = "M"
        for x, y in sorted(points, key=lambda p: p[0]):
            if y is None:
                pen = "M"
                continue
            path.append("%s%.1f %.1f" % (pen, sx(x), sy(y)))
            pen = "L"
        if colored:
            out.append('<path class="curve" d="%s" style="stroke:%s"/>' % ("".join(path), _slot(slot)))
        else:
            out.append('<path class="curve many" d="%s"/>' % "".join(path))
    out.append('<line class="cross" x1="0" x2="0" y1="%d" y2="%d"/>' % (top, bottom))
    grid = sorted(set(xs))
    position = {x: i for i, x in enumerate(grid)}
    payload = []
    for name, points in zip(names, curves.values()):
        values = [None] * len(grid)
        for x, y in points:
            values[position[x]] = y
        shown = [None if y is None else _with_unit(y, y_col.unit) for y in values]
        payload.append({"name": name, "ys": values, "shown": shown})
    data = {
        "width": width,
        "left": left,
        "bottom": bottom,
        "xmin": xmin,
        "ymin": ymin,
        "xscale": xscale,
        "yscale": yscale,
        "xname": x_name,
        "xs": grid,
        "curves": payload,
        "listed": SERIES_SLOTS,
    }
    out.append('<script type="application/json">%s</script>' % _script_json(data))
    out.append("</svg>")
    if colored:
        if len(names) == 1:
            return "".join(out)
        keys = []
        for slot, name in zip(order, names):
            keys.append('<span><span class="key line" style="background:%s"></span>%s</span>' % (_slot(slot), _e(name)))
        return "".join(out) + '<div class="legend">%s</div>' % "".join(keys)
    note = '<div class="legend">%d curves; hover one to name it.</div>' % len(names)
    return "".join(out) + note


def _script_json(data):
    return json.dumps(data, allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _scatter(table):
    x_name, y_name = table.plot.f0, table.plot.f1
    x_col, y_col = _column(table, x_name), _column(table, y_name)
    rows = [
        (s, x, y)
        for s, x, y in zip(table.samples, x_col.values.f0, y_col.values.f0)
        if x is not None and y is not None
    ]
    if not rows:
        return ""
    xticks = _nice_ticks(min(r[1] for r in rows), max(r[1] for r in rows))
    yticks = _nice_ticks(min(r[2] for r in rows), max(r[2] for r in rows))
    width, height = WIDTH, 360
    left, right, top, bottom = 56, width - 16, 28, height - 42
    sx = lambda v: left + (v - xticks[0]) * (right - left) / (xticks[-1] - xticks[0])
    sy = lambda v: bottom - (v - yticks[0]) * (bottom - top) / (yticks[-1] - yticks[0])
    out = ['<svg viewBox="0 0 %d %d" width="%d" role="img" aria-label="%s">' % (width, height, width, _aria(table, "Points"))]
    _axes(out, xticks, yticks, sx, sy, left, right, top, bottom, _heading(x_col), _heading(y_col))
    for sample, x, y in rows:
        tip = "%s\n%s: %s\n%s: %s" % (sample, x_name, _with_unit(x, x_col.unit), y_name, _with_unit(y, y_col.unit))
        out.append('<g data-tip="%s">' % _e(tip))
        out.append('<circle class="hit" cx="%.1f" cy="%.1f" r="12"/>' % (sx(x), sy(y)))
        out.append('<circle class="dot" cx="%.1f" cy="%.1f" r="5"/></g>' % (sx(x), sy(y)))
    if len(rows) <= SERIES_SLOTS:
        for sample, x, y in rows:
            before = sx(x) + len(sample) * CHAR_WIDTH + 10 > right
            anchor, dx = ("end", -9) if before else ("start", 9)
            out.append('<text x="%.1f" y="%.1f" text-anchor="%s">%s</text>' % (sx(x) + dx, sy(y) + 4, anchor, _e(sample)))
    out.append("</svg>")
    return "".join(out)


def _heatmap(table):
    heading_name, value_name = table.plot.f0, table.plot.f1
    headings = _column(table, heading_name).values.f0
    value_col = _column(table, value_name)
    values = value_col.values.f0
    statuses = isinstance(value_col.values, QcValues.Statuses)
    rows = list(dict.fromkeys(table.samples))
    columns = list(dict.fromkeys(headings))
    numbers = [v for v in values if v is not None] if isinstance(value_col.values, QcValues.Numbers) else []
    low, high = (min(numbers), max(numbers)) if numbers else (0.0, 0.0)
    span = high - low
    left = _label_width(rows)
    cell_w = max(24, min(64, (WIDTH - left - 16) // len(columns)))
    cell_h = 24
    head = int(max(len(c) for c in columns) * CHAR_WIDTH * 0.75) + 18
    width = left + cell_w * len(columns) + head
    height = head + cell_h * len(rows) + 4
    out = ['<svg viewBox="0 0 %d %d" width="%d" role="img" aria-label="%s">' % (width, height, width, _aria(table, "Grid"))]
    for j, c in enumerate(columns):
        x = left + cell_w * j + cell_w / 2
        y = head - 6
        out.append('<text x="%.1f" y="%d" transform="rotate(-45 %.1f %d)">%s</text>' % (x, y, x, y, _e(c)))
    for i, s in enumerate(rows):
        y = head + cell_h * i
        out.append('<text x="%d" y="%d" text-anchor="end">%s</text>' % (left - 8, y + cell_h - 8, _e(s)))
    row_of = {s: i for i, s in enumerate(rows)}
    col_of = {c: j for j, c in enumerate(columns)}
    for sample, heading, value in zip(table.samples, headings, values):
        if value is None:
            continue
        x = left + cell_w * col_of[heading]
        y = head + cell_h * row_of[sample]
        if statuses:
            shown = STATUS_WORD[value.value]
            tip = "%s\n%s: %s" % (sample, heading, shown)
            out.append(
                '<g data-tip="%s"><rect class="heat st-%s" x="%d" y="%d" width="%d" height="%d" rx="4"/>'
                '<text class="cell st-%s" x="%.1f" y="%d">%s</text></g>'
                % (_e(tip), shown, x, y, cell_w, cell_h, shown, x + cell_w / 2, y + cell_h - 8, STATUS_LETTER[value.value])
            )
        else:
            step = min(RAMP_STEPS - 1, int((value - low) / span * RAMP_STEPS)) if span else 0
            tip = "%s\n%s: %s" % (sample, heading, _with_unit(value, value_col.unit))
            out.append(
                '<rect class="heat" x="%d" y="%d" width="%d" height="%d" rx="4" style="fill:var(--q%d)" data-tip="%s"/>'
                % (x, y, cell_w, cell_h, step, _e(tip))
            )
    out.append("</svg>")
    if statuses:
        return "".join(out) + '<div class="legend"><span>P pass</span><span>W warn</span><span>F fail</span></div>'
    if not numbers:
        return "".join(out)
    steps = "".join('<span class="key" style="margin:0;background:var(--q%d)"></span>' % i for i in range(RAMP_STEPS))
    scale = '<div class="legend"><span>%s %s %s</span></div>' % (_e(_number(low)), steps, _e(_number(high)))
    return "".join(out) + scale


def _plot(table, roster):
    plot = table.plot
    if not table.samples:
        return ""
    if plot is QcPlot.PlotBars:
        return _bars(table)
    if isinstance(plot, QcPlot.PlotLines):
        return _lines(table, roster)
    if isinstance(plot, QcPlot.PlotScatter):
        return _scatter(table)
    if isinstance(plot, QcPlot.PlotHeatmap):
        return _heatmap(table)
    return ""


def _table_card(item, roster):
    table = item.table
    parts = ["<h3>%s</h3>" % _e(table.title)]
    if table.description:
        parts.append("<p>%s</p>" % _e(table.description))
    if table.tool:
        parts.append('<p class="tool">%s</p>' % _e(table.tool))
    if item.absent:
        parts.append('<p class="absent">No rows for %s</p>' % _e(", ".join(item.absent)))
    plot = _plot(table, roster)
    view = _table_view(table)
    if plot:
        parts.append('<div class="plot">%s</div>' % plot)
        parts.append("<details><summary>Show the table (%d rows)</summary>%s</details>" % (len(table.samples), view))
    else:
        parts.append(view)
    return '<section class="card">%s</section>' % "".join(parts)


def _fraction(value, low, high):
    if low < 0:
        return (value - low) / (high - low) if high > low else 0.0
    return value / high if high > 0 else 0.0


def _general(summary):
    general = summary.general
    if not general:
        return ""
    groups = []
    for item in general:
        if groups and groups[-1][0] == item.section:
            groups[-1][1] += 1
        else:
            groups.append([item.section, 1])
    top = '<th class="text"></th>' + "".join('<th class="group" colspan="%d">%s</th>' % (n, _e(s)) for s, n in groups)
    head = '<th class="text">Sample</th>'
    for item in general:
        c = item.column
        cls = "" if isinstance(c.values, QcValues.Numbers) else ' class="text"'
        title = ' title="%s"' % _e(c.description) if c.description else ""
        head += "<th%s%s>%s</th>" % (cls, title, _e(_heading(c)))
    ranges = []
    for item in general:
        column_values = item.column.values
        numbers = [v for v in column_values.f0 if v is not None] if isinstance(column_values, QcValues.Numbers) else []
        ranges.append((min(numbers), max(numbers)) if numbers else None)
    rows = []
    for i, sample in enumerate(summary.samples):
        row = '<td class="text">%s</td>' % _e(sample)
        for item, span in zip(general, ranges):
            c = item.column
            value = c.values.f0[i]
            if isinstance(c.values, QcValues.Numbers) and value is not None:
                row += '<td class="bar" style="--f:%.3f">%s</td>' % (_fraction(value, *span), _e(_number(value)))
            else:
                row += _cell(c.values, value)
        rows.append("<tr>%s</tr>" % row)
    body = '<div class="scroll"><table class="general"><thead><tr>%s</tr><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
    return '<h2 id="general">General statistics</h2><section class="card">%s</section>' % (body % (top, head, "".join(rows)))


def report_html(summary):
    title = summary.title or "QC report"
    samples = summary.samples
    sections = summary.sections
    tables = sum(len(s.tables) for s in sections)
    facts = "%d samples, %d tables" % (len(samples), tables)
    if summary.tools:
        facts += "; measured by " + ", ".join(summary.tools)
    links = ['<a href="#general">General statistics</a>'] if summary.general else []
    body = []
    for i, section in enumerate(sections):
        links.append('<a href="#section-%d">%s</a>' % (i, _e(section.name)))
        body.append('<h2 id="section-%d">%s</h2>' % (i, _e(section.name)))
        body.extend(_table_card(item, samples) for item in section.tables)
    comment = "<p>%s</p>" % _e(summary.comment) if summary.comment else ""
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>%s</title><style>%s</style></head>"
        '<body><div class="viz-root"><main><h1>%s</h1>%s<p>%s</p><nav>%s</nav>%s%s</main>'
        '<div id="tip" role="status"></div></div><script>%s</script></body></html>\n'
    ) % (_e(title), STYLE, _e(title), comment, _e(facts), "".join(links), _general(summary), "".join(body), SCRIPT)
