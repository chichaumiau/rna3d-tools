# 快速上手

在项目目录安装。需要 Python 3.10 或更新版。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
rna3d-s2s map input.sto structure.cif --format stockholm --target ID/1-73 --chain A > map.json
rna3d-s2s column map.json 15
rna3d-s2s residue map.json --chain A --number 10
```

输入是已有比对和实验结构的 mmCIF。请提供准确的比对行 ID 和作者链名。
输出保留比对列、目标位点、沉积残基编号及插入码，标出 gap 和未解析位点。
出现多种等价对应时，程序报告歧义。用独立复核的配对文件和 `--pairs`
指定对应。公开的 RF00005 与 1EHZ 样例见 [README](README.md)。
