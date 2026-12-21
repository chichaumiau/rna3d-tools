import {buildDataset} from "../lib/dataset.mjs";

function atom({serial, name, alt = " ", component, chain, number, insertion = " ", x, y = 0, z = 0, element = "C"}) {
  return "ATOM  " + String(serial).padStart(5) + " " + name.padStart(3).padEnd(4) +
    alt + component.padStart(3) + " " + chain + String(number).padStart(4) + insertion + "   " +
    [x, y, z].map(n => n.toFixed(3).padStart(8)).join("") + "  1.00 20.00          " + element.padStart(2);
}

export const pdb = Buffer.from([
  "MODEL        4",
  atom({serial: 1, name: "P", component: "G", chain: "A", number: 7, insertion: "A", x: -4, element: "P"}),
  atom({serial: 2, name: "C1'", alt: "A", component: "G", chain: "A", number: 7, insertion: "A", x: -2, y: 1}),
  atom({serial: 3, name: "C1'", alt: "B", component: "G", chain: "A", number: 7, insertion: "A", x: -2, y: -1}),
  atom({serial: 4, name: "C1'", component: "C", chain: "B", number: 7, insertion: "A", x: 5}),
  "ENDMDL",
  "MODEL        8",
  atom({serial: 1, name: "P", component: "G", chain: "A", number: 7, insertion: "A", x: 7, element: "P"}),
  "ENDMDL",
  "END",
].join("\n") + "\n");

export const rnaview = [
  "BEGIN_base-pair",
  "    1_2, A:   7A G-C  7A B: W/H tran XXIV !example",
  "    1_3, A:   7A G-U  7A C: S/W cis n/a",
  "END_base-pair",
].join("\n");

export const mcannotate = [
  "Residue conformations --------------------------------------",
  "Base-pairs -------------------------------------------------",
  "B7.A-A7.A : C-G Ss/Ss pairing parallel cis XX",
].join("\n");

export function fixture() {
  return buildDataset({pdb, rnaview, mcannotate, title: "Two chains / coincident residue labels"});
}
