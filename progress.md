# progress.md: LoadDensity

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-12).

## Open

- **#31** [BLOCKED] `minimatch` 10.2.6 in `editors/vscode/package-lock.json` (Dependabot GHSA-c859-jr93-m5j4, moderate). It belongs to the build tool `@vscode/vsce` 4.1.1 and does not ship in the extension. Only the 4.1.2 pre-releases of `vsce` have the fix; upgrade once 4.1.2 is stable.
- **#39** [DECIDE] `sql_user` never commits, on either engine: an `INSERT` or `UPDATE` is measured and then rolled back (the user type reference says so). Committing by default would change the data of existing tests; a `"commit": true` field for a step would not. Files: `wrapper/user_template/sql_user_template.py`, `engine/protocols/database_sessions.py`.
- **#40** [UNVERIFIED] `couchbase_user` was only tested with a stand-in for its client library, on both engines. Add Couchbase to `docker/ci-services.yml` and `test/smoke/async_service_probe.py`.
