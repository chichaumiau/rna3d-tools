export const schema = "rna3d.selection/v1";
export const residueFields = [
  "model", "authChain", "authSequence", "insertion", "component", "assemblyOperator",
];

export function residueKey(residue) {
  return JSON.stringify(residueFields.map(field => residue[field] ?? null));
}

export function endpointKey(endpoint) {
  return JSON.stringify([endpoint.model, endpoint.authChain, endpoint.authSequence, endpoint.insertion]);
}

export function address(residue) {
  return (residue.authChain || "_") + ":" + residue.authSequence + residue.insertion;
}

export function resolveSelection(dataset, message) {
  return createSelectionResolver(dataset)(message);
}

export function createSelectionResolver(dataset) {
  const residuesByKey = new Map();
  const atomsByKey = new Map();
  for (const residue of dataset.residues) {
    const key = residueKey(residue);
    if (!residuesByKey.has(key)) residuesByKey.set(key, residue);
  }
  for (const atom of dataset.atoms) {
    if (!atomsByKey.has(atom.residueKey)) atomsByKey.set(atom.residueKey, []);
    atomsByKey.get(atom.residueKey).push(atom.id);
  }
  return message => {
    if (message?.schema !== schema || message.structure !== dataset.structure ||
        !["2d", "3d"].includes(message.origin) || !Array.isArray(message.residues))
      throw new Error("Selection schema, source or origin does not match the displayed structure.");
    const residues = [];
    const atoms = [];
    const unresolved = [];
    const seen = new Set();
    for (const request of message.residues) {
      if (!request || typeof request !== "object") throw new Error("Invalid residue selection.");
      const key = residueKey(request);
      if (seen.has(key)) continue;
      seen.add(key);
      const residue = residuesByKey.get(key);
      if (!residue) {
        unresolved.push({residue: request, reason: "residue_not_present"});
        continue;
      }
      const {atomIds, ...identity} = residue;
      residues.push(identity);
      for (const id of atomsByKey.get(key) ?? []) atoms.push(id);
    }
    return {schema, structure: dataset.structure, origin: message.origin, residues, atoms, unresolved};
  };
}

export function queryPairs(dataset, query = "", state = "all") {
  const terms = query.toLowerCase().trim().split(/\s+/).filter(Boolean);
  return dataset.pairs.filter(pair => {
    if (state !== "all" && pair.state !== state) return false;
    if (!terms.length) return true;
    const addresses = pair.endpoints.map(address).join(" ");
    const labels = pair.sources.map(source => source.backend + " " + (source.family ?? "") + " " + source.raw);
    const haystack = [addresses, ...labels].join(" ").toLowerCase();
    return terms.every(term => haystack.includes(term));
  });
}
