# multiqc

Join typed QC tables into a summary and draw it as one HTML page.

## Installation

Install Morloc, build an environment if you do not have one, then enter a
shell in it and install this module:

```sh
curl -fsSL https://morloc.io/install.sh | sh
mim new      # build the environment
mim shell    # enter the environment
morloc install morloc-bio/multiqc
```

Details on Morloc and its installation are in the
[documentation](https://morloc-project.github.io/docs/).

## Examples

Import multiqc, build a tool from it, and write two tables, each a list of samples with typed columns and a plot:

```sh
cat > tools.loc << 'EOF'
module tools (multiqc)

import root
import bio/multiqc
EOF
morloc make -o tools tools.loc

cat > tables.json << 'EOF'
[
  { "section": "Salmon", "title": "Mapping", "description": "", "tool": "salmon 2.7.0",
    "samples": ["S1", "S2"],
    "columns": [
      { "name": "Mapped", "description": "", "unit": "%", "general": true,
        "values": { "Numbers": [[80.0, 75.0]] } } ],
    "plot": "PlotTable" },
  { "section": "FastQC", "title": "Base quality", "description": "", "tool": "",
    "samples": ["S1", "S1", "S2"],
    "columns": [
      { "name": "Position", "description": "", "unit": "bp", "general": false,
        "values": { "Numbers": [[1.0, 2.0, 1.0]] } },
      { "name": "Phred", "description": "", "unit": "", "general": false,
        "values": { "Numbers": [[30.0, 28.0, 31.0]] } } ],
    "plot": { "PlotLines": ["Position", "Phred"] } }
]
EOF
```

Summarize the tables and read the general statistics:

```sh
./tools multiqc tables.json | jq -c '.samples, .general[0].column.values'
["S1","S2"]
{"Numbers":[[80,75]]}
```

Read the statistics of a column:

```sh
./tools multiqc tables.json | jq -c '.sections[0].tables[0].columns[0] | [.minimum, .maximum, .mean]'
[75,80,77.5]
```

Draw the report as a page:

```sh
./tools multiqc --title 'Run 12' tables.json --html=report.html --no-stdout && grep -o '<title>[^<]*' report.html
<title>Run 12
```

Reject a table that breaks its schema:

```sh
sed 's/\[80.0, 75.0\]/[80.0]/' tables.json > bad.json; ./tools multiqc bad.json 2>&1 | grep -o 'Salmon / Mapping.*'
Salmon / Mapping: column 'Mapped' has 1 values for 2 rows
```
