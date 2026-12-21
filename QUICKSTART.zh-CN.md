# NUCLIN 快速上手

使用 JDK 17 生成 NUCLIN 独立安装包。以下示例使用仓库中公开的 1EHZ 坐标片段。

```sh
sh build.sh build
java -jar build/nuclin.jar build/dictionaries tests/fixtures/1ehz-a1-9 example-output
python3 -B -m unittest discover -s tests -v
```

输入目录包含 `NUCLIN.DAT`、`ATOMS.DAT` 和 `HBND.DAT`。输出目录须为新目录，成功时生成 `LSQ.DAT`、`LSQ.INP` 和 `NUCLIN.OUT`。安装、适用范围与测速复现见 `README.md`。
