# print2D 快速上手

输入是已经排好的 RNA 布局 JSON。输出保留已有的链、残基、骨架、配对和假结。

    python -m pip install .
    rna3d-print2d examples/small.json small.svg
    rna3d-print2d examples/small.json small.ps

SVG 可用浏览器查看。PostScript 使用印刷点和标准 Helvetica 字体，支持 ASCII 标签。
