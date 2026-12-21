# RNA3D print2D

Render frozen RNA layout coordinates as one-page PostScript or SVG. The
command preserves residue labels, chain distinctions, backbone lines and
paired edges, including pseudoknots. It does not generate a layout.

    python -m pip install .
    rna3d-print2d examples/small.json small.ps
    rna3d-print2d examples/small.json small.svg
    python -m unittest discover -s tests -v

Layout coordinates use points measured from the upper left. SVG retains
that convention. PostScript converts the vertical coordinate relative
to page height. SVG includes IDs on all labels and edges. PostScript
uses the standard resident Helvetica font and ASCII labels.

This is a reconstruction of the saved-layout print/export role described
by Muller et al. (1993). It consumes the documented JSON layout rather
than historical workstation files. [Original article](https://pubmed.ncbi.nlm.nih.gov/7507400/)

[Reproduce the performance comparison](benchmarks/README.md)
