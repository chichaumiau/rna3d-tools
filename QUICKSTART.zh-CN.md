# 快速上手

需要 Python 3.10 或更新版本。在源码目录安装和运行：

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
rna3d-rnasearch examples/crowded-pseudoknot.json --output resolved.json
rna3d-rnasearch resolved.json --metrics
```

示例保留两条配对边和假结标记，将一处标签重叠和一处交叉均减为零。
输出记录初始位置、实际移动和前后计数。工具使用固定画布和字号。
真实 1EHZ 注释复现见 [README](README.md)。
