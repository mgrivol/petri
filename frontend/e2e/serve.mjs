// Run the service with the compiled interface and a throwaway workspace.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const dataDir = mkdtempSync(join(tmpdir(), "petri-e2e-"));
const service = spawn(
  "uv",
  ["run", "--locked", "uvicorn", "petri.api:app", "--host", "127.0.0.1", "--port", process.argv[2]],
  {
    cwd: fileURLToPath(new URL("../..", import.meta.url)),
    env: { ...process.env, PETRI_DATA_DIR: dataDir },
    stdio: "inherit",
  },
);
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => service.kill("SIGTERM"));
service.on("exit", (code) => {
  rmSync(dataDir, { recursive: true, force: true });
  process.exit(code ?? 0);
});
