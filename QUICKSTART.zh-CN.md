# 快速上手

在源代码目录执行以下命令。安装后可以处理固定列 PDB 和 mmCIF 文件。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install '.[cif]'
curl --fail --location https://files.rcsb.org/download/1EHZ.pdb -o 1EHZ.pdb
rna3d-pdb-batch 1EHZ.pdb examples/trna.json 1ehz-chain-a
```

示例从公开的 1EHZ 坐标选取 A 链。输出目录包含坐标文件、逐原子对应表和
manifest.json。后者记录输入输出的 SHA-256 模型号和原子数。
默认保留坐标、编号、插入码和替代构象。若源文件含多个模型，请在 JSON
计划里指定从 1 起算的 model 位置。mmCIF 的 chains 使用作者链名，输出仍为
mmCIF。多次运行请各用一个新的输出目录。

安装、失败处理和 RNA-Puzzles 标准化配置见 [README](README.md)。
