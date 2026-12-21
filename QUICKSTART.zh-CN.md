# DRAWNA 快速上手

需要 Python 3.10 或更新版本。以下命令在仓库根目录执行。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
work=$(mktemp -d)
curl -fLsS https://files.rcsb.org/download/1EHZ.pdb -o "$work/1EHZ.pdb"
rna3d-drawna render "$work/1EHZ.pdb" examples/1ehz-camera.json --output "$work/1EHZ.svg"
```

用浏览器打开 `1EHZ.svg`。此示例选取 A 链的 P 原子，显示三段着色及末端方向。修改相机配置中的 `toward`、`up` 和 `segments` 可调整视角与颜色。需要追溯原始原子时，把 `render` 换成 `scene`，并将输出设为新的 `scene.json`。场景包含原始坐标、输入行号和检测到的断点。输出路径必须尚未存在。

运行 `python -B -m unittest discover -s tests -v` 可检查安装后的示例逻辑。支持范围见 [README](README.md)。
