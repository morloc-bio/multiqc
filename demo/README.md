# demo-multiqc

Two QC reports from one yeast RNA-seq run: MultiQC over tool reports, and `multiqc` over typed tables.

## Installation

Install Morloc, build an environment if you do not have one, then enter a
shell in it, install the module and build this demo:

```sh
curl -fsSL https://morloc.io/install.sh | sh
mim new      # build the environment
mim shell    # enter the environment
morloc install morloc-bio/multiqc
git clone https://github.com/morloc-bio/multiqc
cd multiqc/demo && make build && mkdir -p out
```

Details on Morloc and its installation are in the
[documentation](https://morloc-project.github.io/docs/).

## Examples

Run the MultiQC program over the tool reports in `data/yeast`:

```sh
./demo-multiqc multiqcCLI data/yeast/multiqc_config.yml 'Yeast RNA-seq' '["data/yeast/fastqc","data/yeast/trimgalore","data/yeast/salmon"]' out/cli
ls out/cli
multiqc_report.html
multiqc_report_data
```

Read the same reports as typed tables, the input of `multiqc`, and look at one (`data/tables.json` holds them all):

```sh
./demo-multiqc readReports data/yeast > out/tables.json
jq -c '.[16] | {section, title, samples, plot}' out/tables.json
{"section":"Salmon","title":"Mapping","samples":["WT_REP1","WT_REP2","RAP1_UNINDUCED_REP1","RAP1_UNINDUCED_REP2","RAP1_IAA_30M_REP1"],"plot":"PlotTable"}
jq -c '.[16].columns[0] | {name, unit, general, values}' out/tables.json
{"name":"Mapped","unit":"%","general":true,"values":{"Numbers":[[79.77823755097121,79.66840836012862,79.24112950029019,79.6460973682368,80.91020465545982]]}}
```

Summarize the tables, draw the page, and do both steps in one call from the reports:

```sh
./demo-multiqc multiqc --title 'Yeast RNA-seq' data/tables.json --html=out/report.html > out/summary.json
./demo-multiqc summarizeRun data/yeast --html=out/run.html --no-stdout
cmp out/report.html out/run.html
jq -r '.general[] | [.section, .column.name] | join(" / ")' out/summary.json
Trim Galore / Reads
Trim Galore / With adapter
Trim Galore / Passing
Salmon / Mapped
Salmon / Fragments
Biotypes / rRNA
RSeQC / Median TIN
```

Check that the summary holds the numbers MultiQC read from the same reports:

```sh
python3 test/compare.py out/cli/multiqc_report_data out/summary.json | tail -n 2
DESeq2 / PCA: 10 values agree
DESeq2 / Sample distances: 25 values agree
```

Reject a table that breaks its schema:

```sh
jq '.[16].columns[0].values.Numbers[0] |= .[1:]' data/tables.json > out/bad.json
./demo-multiqc multiqc out/bad.json 2>&1 | grep -o 'Salmon / Mapping.*'
Salmon / Mapping: column 'Mapped' has 4 values for 5 rows
```
