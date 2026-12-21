# Reproduce IDI timings

Use the original-format PDB and matching RNAView output for 1EHZ.
The fixture generator keeps annotated pairs with complete canonical base
frames, including cis and trans pairs. It builds 378 comparisons from 27
pairs. The timed workload repeats that grid 35 times, yielding 13,230
scores. The baseline is this project's first correct implementation at
`c98add70b63747a6fafd9d83de47eaf6a1b9a70f`.

```sh
python -B benchmarks/inputs.py 1EHZ.pdb 1EHZ.pdb.out > requests.json
python -B benchmarks/paired.py /path/to/baseline . compare 1EHZ.pdb requests.json --repeat 35
python -B benchmarks/paired.py /path/to/baseline . lookup examples/stombaugh2009-table3-cww.tsv examples/table3-requests.json --repeat 15000
```

Each timing uses one process and thread, one warm-up per variant, and
alternating order across measured pairs. Output digests must match.
The full run measures Python startup, input loading and result digesting
along with comparison. Peak RSS comes from the platform `time` command.

On Apple M4 Pro macOS arm64 with Python 3.14.10, Fast Anything 3.1.1
measured 0.32768 s to 0.05663 s (5.79x, 11 repeats, interval 5.67x to
5.84x). The independent 12 alternating pairs measured 0.32712 s to
0.05948 s (5.50x). Median peak RSS was 19.73 MiB to 19.66 MiB.
The repeated geometry of each ordered pair is cached for one batch.
Matrix lookup uses the pre-existing indexed path and is timed separately.
Over 12 matched pairs of 60,000 reference lookups, the medians were
0.04759 s and 0.04810 s (0.99x). The lookup code is unchanged and the
observed difference is inconclusive.
