package fr.unistra.ibmc.assemble2.gui;

import com.google.gson.JsonObject;
import com.mongodb.DB;
import com.mongodb.Mongo;
import fr.unistra.ibmc.assemble2.event.WebSocketClient;
import fr.unistra.ibmc.assemble2.io.drivers.ChimeraDriver;
import fr.unistra.ibmc.assemble2.model.*;
import fr.unistra.ibmc.assemble2.Assemble;
import fr.unistra.ibmc.assemble2.utils.AssembleConfig;
import org.noos.xing.mydoggy.plaf.MyDoggyToolWindowManager;

import javax.swing.*;
import java.io.IOException;
import java.net.UnknownHostException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collection;
import java.util.List;

public class Mediator {

    private Assemble assemble;
    private fr.unistra.ibmc.assemble2.model.TertiaryStructure ts; //to have a reference on the tertiary structure before to wait the construction of the Model3D object (for exemple to display the numbering system)
    private Rna2DViewer rna2DViewer;
    private SecondaryCanvas secondaryCanvas;
    private AlignmentCanvas alignmentCanvas;
    private SecondaryStructureNavigator secondaryStructureNavigator;
    private MyDoggyToolWindowManager myDoggyToolWindowManager;
    private TertiaryFragmentsPanel tertiaryFragmentsPanel;
    private ChimeraDriver chimeraDriver;
    private int horizontalStep = 25;
    private MoleculesList moleculesList;
    private GenomicAnnotationsPanel genomicAnnotationsPanel;
    private Mongo mongo;
    private FoldingLandscape foldingLandscape;
    private WebSocketClient webSocketClient;
    private BpViewerPeer bpViewer;
    private ExistingStructureView visibleCoordinates;
    private Object bpViewerSession;
    private String lastForwardSelection;
    private boolean bpSelectionQueued;
    private boolean applyingBrowserSelection;

    private static final String SELECTION_SPEC_SHA256 =
            "d79cb81b75159e410e28b61ea5cf7b3e7074ce0cf405c8b5a8142503a5992c0b";

    public Mediator(Assemble assemble) {
        this.assemble = assemble;
    }

    public void loadRNASecondaryStructure(SecondaryStructure ss, boolean toWorkingSession, boolean toRna2DViewer) {
        if (ss != null) {
            if (toWorkingSession)
                this.foldingLandscape.addSecondaryStructure(new SecondaryStructure(ss));
            if (toRna2DViewer)
                this.secondaryCanvas.setSecondaryStructure(ss);
        }
    }

    public SecondaryStructure inferNew2DAnd3D(AlignedMolecule targetAlignedMolecule, int start, int end) {
        Molecule targetMolecule = targetAlignedMolecule.getMolecule();
        StructuralAlignment alignment = this.getAlignmentCanvas().getMainAlignment();
        AlignedMolecule referenceAlignedMolecule = alignment.getBiologicalReferenceSequence();
        SecondaryStructure newSecondaryStructure = alignment.deriveReferenceStructure(targetAlignedMolecule);
        /*int pos=0;
        if (newSecondaryStructure != null && this.getTertiaryStructure() != null) {
            Fragment fragment = new Fragment(this);
            TertiaryStructure referenceTertiaryStructure =  this.getTertiaryStructure();
            TertiaryStructure newTertiaryStructure = new TertiaryStructure(targetMolecule);
            Location targetSequence = new Location();
            List<Residue3D> referenceResidues3D = new ArrayList<Residue3D>();
            for (int i=start; i<= end; i++) {
                Symbol targetSymbol = targetAlignedMolecule.getSymbol(i),
                        referenceSymbol = referenceAlignedMolecule.getSymbol(i);
                if (!targetSymbol.isGap())
                    pos++;
                if (!targetSymbol.isGap() && !referenceSymbol.isGap()) {
                    Residue3D referenceResidue3D = referenceTertiaryStructure.getResidue3DAt(referenceSymbol.getPositionInSequence());
                    if (referenceResidue3D != null) {
                        referenceResidues3D.add(referenceResidue3D);
                        targetSequence.add(pos);
                    }
                }
                else if (!referenceResidues3D.isEmpty()) {
                    fragment.infer(targetMolecule, newTertiaryStructure, referenceResidues3D, targetSequence);
                    targetSequence = new Location();
                    referenceResidues3D = new ArrayList<Residue3D>();
                }
            }
            newSecondaryStructure.setLinkedTs(newTertiaryStructure);
        }*/
        return newSecondaryStructure;
    }

    public void setHorizontalStep(int step) {
        this.horizontalStep = step;
    }

    public int getHorizontalStep() {
        return horizontalStep;
    }

    public void setAlignmentCanvas(AlignmentCanvas alignmentCanvas) {
        this.alignmentCanvas = alignmentCanvas;
    }

    public AlignmentCanvas getAlignmentCanvas() {
        return alignmentCanvas;
    }

    public void setTertiaryStructure(TertiaryStructure ts) {
        this.ts = ts;
    }

    public SecondaryStructureNavigator getSecondaryStructureNavigator() {
        return secondaryStructureNavigator;
    }

    public void setRna2DViewer(Rna2DViewer rna2DViewer) {
        this.rna2DViewer = rna2DViewer;
    }

    public SecondaryStructure getSecondaryStructure() {
        return this.rna2DViewer.getSecondaryCanvas().getSecondaryStructure();
    }

    public TertiaryStructure getTertiaryStructure() {
        return this.ts;
    }

    public void setToolWindowManager(MyDoggyToolWindowManager myDoggyToolWindowManager) {
        this.myDoggyToolWindowManager = myDoggyToolWindowManager;
    }

    public MyDoggyToolWindowManager getToolWindowManager() {
        return myDoggyToolWindowManager;
    }

    public void setTertiaryFragmentsPanel(TertiaryFragmentsPanel tertiaryFragmentsPanel) {
        this.tertiaryFragmentsPanel = tertiaryFragmentsPanel;
    }

    public TertiaryFragmentsPanel getTertiaryFragmentsPanel() {
        return tertiaryFragmentsPanel;
    }

    public Rna2DViewer getRna2DViewer() {
        return this.rna2DViewer;
    }

    public SecondaryCanvas getSecondaryCanvas() {
        return this.rna2DViewer.getSecondaryCanvas();
    }

    public Assemble getAssemble() {
        return this.assemble;
    }

    SecondaryStructure getModel2D() {
        return this.secondaryCanvas.getSecondaryStructure();
    }

    public void setSecondaryStructureNavigator(SecondaryStructureNavigator secondaryStructureNavigator) {
        this.secondaryStructureNavigator = secondaryStructureNavigator;
    }

    public void setSecondaryCanvas(SecondaryCanvas secondaryCanvas) {
        this.secondaryCanvas = secondaryCanvas;
    }

    public void setChimeraDriver(ChimeraDriver chimeraDriver) {
        this.chimeraDriver = chimeraDriver;
    }

    public ChimeraDriver getChimeraDriver() {
        return this.chimeraDriver;
    }

    public void openBpViewer(String title, Collection<SecondaryStructure> layouts) {
        closeBpViewer();
        String executable = System.getProperty("assemble2.bpviewer");
        String program = System.getProperty("assemble2.bpviewer.peer");
        if (executable == null || program == null) {
            bpViewerStatus("Configure the installed BPViewer and Chromium peer paths before opening the viewer.");
            return;
        }
        try {
            visibleCoordinates = new ExistingStructureView(title, layouts);
        } catch (IllegalArgumentException error) {
            bpViewerStatus(error.getMessage());
            return;
        }
        Object session = new Object();
        bpViewerSession = session;
        ExistingStructureView snapshot = visibleCoordinates;
        bpViewerStatus("Starting local BPViewer");
        new SwingWorker<BpViewerPeer, Void>() {
            @Override protected BpViewerPeer doInBackground() throws Exception {
                Path command = Path.of(executable).toRealPath();
                Path spec = command.getParent().getParent().resolve("docs/selection-v1.md");
                if (!SELECTION_SPEC_SHA256.equals(ExistingStructureView.sha256(Files.readString(spec))))
                    throw new IOException("The installed BPViewer selection protocol does not match.");
                return new BpViewerPeer(Path.of(program), executable, snapshot.dataset, message -> {
                    if (session == bpViewerSession)
                        receiveBpViewer(message);
                });
            }

            @Override protected void done() {
                try {
                    BpViewerPeer connected = get();
                    if (session == bpViewerSession) {
                        bpViewer = connected;
                        bpViewerSelectionChanged();
                    } else {
                        connected.close();
                    }
                } catch (Exception error) {
                    if (session == bpViewerSession) {
                        bpViewerSession = null;
                        visibleCoordinates = null;
                        bpViewerStatus("Cannot open local BPViewer: " + error.getMessage());
                    }
                }
            }
        }.execute();
    }

    public void closeBpViewer() {
        bpViewerSession = null;
        visibleCoordinates = null;
        lastForwardSelection = null;
        if (bpViewer != null)
            bpViewer.close();
        bpViewer = null;
    }

    public void disconnectBpViewer() {
        closeBpViewer();
        bpViewerStatus("Local BPViewer disconnected. Use the File menu to reopen it.");
    }

    private void bpViewerStatus(String message) {
        SecondaryCanvas canvas = getSecondaryCanvas();
        canvas.putClientProperty("bpviewer.status", message);
        canvas.getMessagingSystem().addSingleStep(message, null, null);
        canvas.repaint();
    }

    void bpViewerSelectionChanged() {
        if (bpViewer == null || visibleCoordinates == null || applyingBrowserSelection || bpSelectionQueued)
            return;
        bpSelectionQueued = true;
        SwingUtilities.invokeLater(() -> {
            bpSelectionQueued = false;
            if (bpViewer == null || visibleCoordinates == null || !bpViewer.isAlive())
                return;
            JsonObject selection = visibleCoordinates.selection(getSecondaryStructure(),
                    getSecondaryCanvas().getSelectedResidues());
            String encoded = selection.toString();
            if (encoded.equals(lastForwardSelection))
                return;
            lastForwardSelection = encoded;
            JsonObject command = new JsonObject();
            command.addProperty("type", "select");
            command.add("selection", selection);
            bpViewer.send(command);
        });
    }

    private void receiveBpViewer(JsonObject message) {
        switch (message.get("type").getAsString()) {
            case "ready" -> bpViewerStatus("Local BPViewer ready");
            case "disconnected" -> {
                closeBpViewer();
                bpViewerStatus("Local BPViewer disconnected. Use the File menu to reopen it.");
            }
            case "error" -> bpViewerStatus(message.get("message").getAsString());
            case "selection" -> {
                if (visibleCoordinates == null)
                    return;
                JsonObject selection = message.getAsJsonObject("selection");
                getSecondaryCanvas().putClientProperty("bpviewer.selection", selection);
                List<ExistingStructureView.Hit> hits = visibleCoordinates.hits(selection);
                if (hits.isEmpty())
                    return;
                applyingBrowserSelection = true;
                try {
                    SecondaryStructure target = hits.get(0).layout();
                    if (target != getSecondaryStructure()) {
                        setTertiaryStructure(target.getLinkedTs());
                        loadRNASecondaryStructure(target, false, true);
                    }
                    SecondaryCanvas canvas = getSecondaryCanvas();
                    canvas.clearSelection();
                    for (ExistingStructureView.Hit hit : hits)
                        if (hit.layout() == target)
                            canvas.select(target.getResidue(hit.position()));
                    canvas.repaint();
                    lastForwardSelection = null;
                } finally {
                    applyingBrowserSelection = false;
                }
            }
        }
    }

    public void clearSession() {
        closeBpViewer();
        this.getSecondaryCanvas().getSecondaryStructureToolBar().setRenderingMode(this.getSecondaryCanvas().getSecondaryStructureToolBar().REFERENCE_STRUCTURE);
        this.secondaryStructureNavigator.clear();
        this.foldingLandscape.clear();
        this.moleculesList.clearList();
        this.alignmentCanvas.clear();
        this.secondaryCanvas.clear();
        this.ts = null;
        if (this.chimeraDriver != null)
            this.chimeraDriver.closeSession();
    }

    public void setMoleculesList(MoleculesList moleculesList) {
        this.moleculesList = moleculesList;
    }

    public MoleculesList getMoleculesList() {
        return moleculesList;
    }

    public void setGenomicAnnotationsPanel(GenomicAnnotationsPanel genomicAnnotationsPanel) {
        this.genomicAnnotationsPanel = genomicAnnotationsPanel;
    }

    public GenomicAnnotationsPanel getGenomicAnnotationsPanel() {
        return genomicAnnotationsPanel;
    }

    public Mongo getMongo() {
        if (this.mongo == null)
            try {
                this.mongo = new Mongo("127.0.0.1", 27017);
            } catch (UnknownHostException e) {
                e.printStackTrace();
            }
        return this.mongo;
    }

    public DB get3DMongo() {

        if (AssembleConfig.getFragmentsLibrary().equals("Redundant"))
            return this.getMongo().getDB("PDB");
        else if (AssembleConfig.getFragmentsLibrary().equals("Non redundant"))
            return this.getMongo().getDB("RNA3DHub");
        return null;
    }

    public void setFoldingLandscape(FoldingLandscape foldingLandscape) {
        this.foldingLandscape = foldingLandscape;
    }

    public FoldingLandscape getFoldingLandscape() {
        return foldingLandscape;
    }

    public void setWebSocketClient(WebSocketClient webSocketClient) {
        this.webSocketClient = webSocketClient;
    }

    public WebSocketClient getWebSocketClient() {
        return webSocketClient;
    }
}
