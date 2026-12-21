# Changelog

## 0.1.0

- Add a standalone JDK 17 build and CLI for legacy NUCLIN preprocessing.
- Publish the output directory after all three solver input and report files exist.
- Reject non-finite atom fields and preserve input files on failed conversion.
- Index chiral restraint distances by atom pair, preserving the first distance
  row and signed orientation used by the verified Java baseline.
