# Assemble2 interchange benchmark

The workload generates 2,400 independent synthetic local stem pairs and
4,800 artificial phosphate records. A second workload places the same
number of pairs in a crossing arrangement. All coordinates are engineering
fixtures. The baseline is the unoptimized converter at `0712477`.

```sh
python -B benchmarks/paired.py /path/to/baseline . --pattern local
python -B benchmarks/paired.py /path/to/baseline . --pattern crossing
```

The test includes input generation, parsing, conversion, writing, output
hashes and process startup. It uses the same Python and pinned coordinate
reader on both sides. It verifies exact byte hashes for five output files.

On Apple M4 Pro macOS arm64 with Python 3.14.10, Fast Anything 3.1.1 measured
0.18168 s to 0.07774 s over 11 runs for local stems (2.34x, interval 2.27x to
2.36x). Twelve independent alternating pairs measured 0.18751 s to 0.08344 s
(2.25x), with median peak RSS 30.50 MiB to 30.93 MiB. The crossing control
measured 0.08286 s to 0.08252 s across twelve pairs, within noise.

The original implementation scans all prior helix intervals. The optimized
one keeps the active right endpoints in a minimum heap. It discards expired
endpoints as left endpoints advance and uses the first active end to test
for a crossing. This benchmark measures migration processing only.
