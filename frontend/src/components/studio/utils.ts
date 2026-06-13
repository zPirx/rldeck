//frontend/src/components/studio/utils.ts/

export function extractValue(yaml: string, path: string, fallback: string): string {
  const parts = path.split(".");
  const clean = (s: string) => s.split("#")[0].trim().replace(/^["']|["']$/g, "");

  if (parts.length === 1) {
    const m = yaml.match(new RegExp(`^[ \t]*${parts[0]}[ \t]*:[ \t]*(.+)`, "m"));
    return m ? clean(m[1]) : fallback;
  }

  const lines = yaml.split("\n");
  if (parts.length === 2) {
    let inParent = false;
    const parentRe = new RegExp(`^${parts[0]}[ \t]*:`);
    const leafRe   = new RegExp(`^[ \t]+${parts[1]}[ \t]*:[ \t]*(.+)`);
    for (const line of lines) {
      if (parentRe.test(line)) { inParent = true; continue; }
      if (inParent && /^\S/.test(line)) inParent = false;
      if (inParent) {
        const m = line.match(leafRe);
        if (m) return clean(m[1]);
      }
    }
    return fallback;
  }

  if (parts.length === 3) {
    let depth = 0;
    const p0Re = new RegExp(`^${parts[0]}[ \t]*:`);
    const p1Re = new RegExp(`^[ \t]+${parts[1]}[ \t]*:`);
    const p2Re = new RegExp(`^[ \t]+${parts[2]}[ \t]*:[ \t]*(.+)`);
    for (const line of lines) {
      if (depth === 0 && p0Re.test(line))  { depth = 1; continue; }
      if (depth === 1 && /^\S/.test(line)) { depth = 0; continue; }
      if (depth === 1 && p1Re.test(line))  { depth = 2; continue; }
      if (depth === 2 && /^\S/.test(line)) { depth = 0; continue; }
      if (depth === 2) {
        const m = line.match(p2Re);
        if (m) return clean(m[1]);
      }
    }
    return fallback;
  }
  return fallback;
}

