# progress.md: LoadDensity

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-12).

## Open

- **#16** Asyncio parity: 16 of the 41 user types still need Locust (`_USER_REGISTRY` minus `engine.user_types.ASYNC_USERS`). Add them as session classes in `engine/protocols/`, with an asyncio client rather than a blocking one in a thread. Until then the engine refuses them before the run.

- **#31** [BLOCKED] `minimatch` 10.2.6 in `editors/vscode/package-lock.json` (Dependabot GHSA-c859-jr93-m5j4, moderate). It belongs to the build tool `@vscode/vsce` 4.1.1 and does not ship in the extension. Only the 4.1.2 pre-releases of `vsce` have the fix; upgrade once 4.1.2 is stable.
- **#32** Rebuild the documentation: write `README.md` anew, then both translations and the Sphinx docs (En, Zh, API) with one structure, checked against the code. Do it once the list of asyncio user types is final (#16).
- **#33** Rebuild the desktop GUI (`je_load_density/gui/`) with better usability: a clear path from target to result, validation next to the field, live state, readable at every size and theme, keyboard use, all languages. Keep `test/smoke/gui_probe.py` and the CLI entry working.
