import io.github.fjossinet.rnartist.core.*
import java.io.File

val bundle = File(requireNotNull(System.getenv("RNARTIST_RENDER_BUNDLE"))).absoluteFile
val input = File(bundle, "input")
val plotPaths = input.listFiles { f -> f.name.endsWith(".vienna") }.orEmpty().sortedBy { it.name }
require(plotPaths.isNotEmpty()) { "No Vienna files in the render bundle" }
val coordinates = File(bundle, "layout.tsv")
coordinates.bufferedWriter().use { log ->
    log.appendLine("drawing\tposition\tlabel\tx\ty")
    for (plot in plotPaths) {
        val (drawings, _) = rnartist {
            ss { vienna { file = plot.absolutePath } }
            svg { path = File(bundle, "svg").absolutePath }
            theme { details { value = 5 } }
        }
        require(drawings.size == 1) { "Could not draw ${plot.name}" }
        for (node in drawings.single().residues) {
            val center = node.center
            log.appendLine("${plot.nameWithoutExtension}\t${node.location.start}\t${node.name}\t${center.x}\t${center.y}")
        }
    }
}
