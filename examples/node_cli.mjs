// Query the installed CLI without invoking a shell.
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { homedir } from "node:os";
import { join } from "node:path";

const execute = promisify(execFile);
const executable = process.env.MINDMESH_BIN || "mindmesh";
const database = process.env.MINDMESH_DB || join(homedir(), ".mindmesh", "personal.sqlite3");
const namespace = process.env.MINDMESH_NAMESPACE || "personal";
const agent = process.env.MINDMESH_AGENT_ID || "personal";
const query = process.argv[2] || "meeting";

try {
  const { stdout } = await execute(executable, [
    "search", query, "--db", database, "--namespace", namespace, "--agent-id", agent,
  ], { maxBuffer: 1024 * 1024 });
  console.log(JSON.stringify(JSON.parse(stdout), null, 2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
