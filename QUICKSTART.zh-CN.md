# 形变谱快速上手

使用 Python 3.10 或更新版本。在源代码目录执行以下命令。

    python -m pip install .
    rna-deformation-profile examples/anchors.pdb examples/anchors.pdb --summary

第一个结构是参考，第二个是模型。对每个锚点分别叠合，再计算该变换下所有对应残基的原子平均距离，单位为埃。示例比较相同坐标。
缺少对应原子或无法拟合的值为 null。加上 `--output result.json` 将结果写入文件。
