# Two QC reports from one yeast RNA-seq run.
#
#   make build   build ./demo-multiqc
#   make run     write out/cli/multiqc_report.html (MultiQC) and
#                out/report.html (typed tables)
#   make test    run, check every command of README.md, and check that the two
#                routes hold the same numbers
#   make clean   remove build products
#
# `import multiqc` reads the installed module: after editing it, run
# `morloc install -f ./` in the parent directory before building here.

EXE := demo-multiqc
REPORTS := '["data/yeast/fastqc","data/yeast/trimgalore","data/yeast/salmon"]'
TITLE := 'Yeast RNA-seq'

.PHONY: build run test clean

build:
	morloc make -o $(EXE) main.loc

run: build
	rm -rf out
	mkdir -p out
	./$(EXE) multiqcCLI data/yeast/multiqc_config.yml $(TITLE) $(REPORTS) out/cli
	./$(EXE) multiqc --title $(TITLE) data/tables.json --html=out/report.html > out/summary.json

test: run
	./$(EXE) readReports data/yeast > out/tables.json
	cmp out/tables.json data/tables.json
	: > test/obs.txt
	ls out/cli >> test/obs.txt
	jq -c '.[16] | {section, title, samples, plot}' out/tables.json >> test/obs.txt
	jq -c '.[16].columns[0] | {name, unit, general, values}' out/tables.json >> test/obs.txt
	./$(EXE) summarizeRun data/yeast --html=out/run.html --no-stdout
	cmp out/report.html out/run.html
	jq -r '.general[] | [.section, .column.name] | join(" / ")' out/summary.json >> test/obs.txt
	python3 test/compare.py out/cli/multiqc_report_data out/summary.json > test/agree.txt
	tail -n 2 test/agree.txt >> test/obs.txt
	jq '.[16].columns[0].values.Numbers[0] |= .[1:]' data/tables.json > out/bad.json
	! ./$(EXE) multiqc out/bad.json > out/bad.out 2> out/bad.err
	grep -o 'Salmon / Mapping.*' out/bad.err >> test/obs.txt
	cat test/agree.txt >> test/obs.txt
	diff -u test/exp.txt test/obs.txt

clean:
	rm -rf $(EXE) $(EXE)-build out test/obs.txt test/agree.txt
