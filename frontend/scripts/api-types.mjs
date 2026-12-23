// Generate TypeScript types from the service's OpenAPI schema.
// With --check, fail when the committed file differs from a fresh one.
import { execFileSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString, COMMENT_HEADER } from "openapi-typescript";

const root = fileURLToPath(new URL("../..", import.meta.url));
const target = fileURLToPath(new URL("../src/api/schema.gen.ts", import.meta.url));

const schema = execFileSync("uv", ["run", "--locked", "python", "-m", "petri.api.dump_openapi"], {
  cwd: root,
  encoding: "utf8",
});
const fresh = COMMENT_HEADER + astToString(await openapiTS(JSON.parse(schema)));

if (!process.argv.includes("--check")) {
  writeFileSync(target, fresh);
} else if (readFileSync(target, "utf8").replaceAll("\r\n", "\n") !== fresh) {
  console.error("API types are out of date. Run: npm --prefix frontend run api:generate");
  process.exit(1);
}
