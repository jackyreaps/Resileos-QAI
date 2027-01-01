/** Public session API allowlist mirrored from landing/functions/_admin.js. */

const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;

type Pattern = readonly string[];

const PUBLIC_API: ReadonlyArray<readonly [string, Pattern]> = [
  ["GET", ["ready"]],
  ["GET", ["usage"]],
  ["POST", ["chat"]],
  ["POST", ["assist"]],
  ["POST", ["chat", "stream"]],
  ["GET", ["chat", "stream", "*"]],
  ["POST", ["chat", "stream", "*", "cancel"]],
  ["POST", ["verify", "lean"]],
  ["GET", ["files"]],
  ["POST", ["files"]],
  ["GET", ["files", "*"]],
  ["DELETE", ["files", "*"]],
  ["GET", ["conversations"]],
  ["POST", ["conversations"]],
  ["GET", ["conversations", "*"]],
  ["PUT", ["conversations", "*"]],
  ["POST", ["studio", "forge", "video"]],
  ["POST", ["studio", "video"]],
  ["GET", ["studio", "cinema"]],
  ["POST", ["studio", "cinema"]],
  ["GET", ["studio", "cinema", "queue"]],
  ["GET", ["studio", "cinema", "frame", "*", "*"]],
  ["GET", ["studio", "cinema", "mix", "*"]],
  ["GET", ["studio", "cinema", "preview", "*"]],
  ["POST", ["studio", "variations"]],
  ["POST", ["studio", "clip-from-picture"]],
  ["POST", ["generate", "video"]],
  ["GET", ["studio-projects"]],
  ["POST", ["studio-projects"]],
  ["GET", ["studio-projects", "*"]],
  ["PUT", ["studio-projects", "*"]],
  ["DELETE", ["studio-projects", "*"]],
  ["POST", ["studio-projects", "*", "op", "*"]],
  ["POST", ["studio-projects", "*", "stream", "*"]],
  ["GET", ["aphrodite", "*", "state"]],
  ["POST", ["aphrodite", "*", "state"]],
  ["GET", ["state", "export"]],
  ["POST", ["state", "import"]],
  ["GET", ["state", "telemetry"]],
  ["POST", ["state", "logout"]],
  ["GET", ["demo"]],
  ["POST", ["demo", "ask"]],
  ["GET", ["demo", "export"]],
  ["GET", ["demo", "crawl"]],
  ["POST", ["demo", "crawl"]],
  ["GET", ["demo", "world-status"]],
  ["GET", ["demo", "timeline"]],
  ["GET", ["demo", "prefix"]],
  ["GET", ["demo", "templates"]],
  ["GET", ["demo", "templates", "*"]],
  ["GET", ["demo", "templates", "*", "export"]],
  ["GET", ["demo", "templates", "*", "consolidation"]],
  ["POST", ["demo", "templates", "*", "ask"]],
  ["POST", ["demo", "templates", "*", "fork"]],
  ["GET", ["memory"]],
  ["POST", ["memory", "confirm"]],
  ["POST", ["memory", "resolve"]],
  ["PUT", ["memory"]],
  ["DELETE", ["memory"]],
  ["GET", ["state", "timeline"]],
  ["POST", ["state", "fork"]],
  ["POST", ["proof", "share"]],
  ["POST", ["proof", "verify"]],
];

export function publicApiAllowed(method: string, parts: string[]): boolean {
  const verb = String(method || "").toUpperCase();
  const want = verb === "HEAD" ? "GET" : verb;
  const path = Array.isArray(parts) ? parts.map(String) : [];
  return PUBLIC_API.some(([m, pattern]) => {
    if (m !== want || pattern.length !== path.length) return false;
    return pattern.every((piece, i) => (piece === "*" ? SEGMENT.test(path[i]) : piece === path[i]));
  });
}
