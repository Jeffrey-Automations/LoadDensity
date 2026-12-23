# progress.md: LoadDensity

Outstanding work only. When an item is done, delete it in the same commit and add a `#done` entry to `docs/updates/` (format and query commands: `docs/updates/README.md`). No finished items, no history, no rules (rules live in `CLAUDE.md`).
Item numbers (`#n`) are never reused. Tags: [DECIDE] needs the owner's decision, [BLOCKED] waits on something else, [UNVERIFIED] observed but not confirmed.
Cross-repo and workspace items live in `D:\Codes\progress.md` (relevant here: X-12).

## Open

- **#16** Asyncio full parity: add engine-neutral metrics/exporter adapters, remaining protocol capabilities and native master/worker execution with recovery semantics. Finish per-run report/persistence isolation across repeated runs and scheduler isolation when switching from Locust within an embedded process. Unsupported capabilities must fail preflight. Preserve the HTTP lifecycle/scenario/session/shape contract and existing CLI/action/summary APIs. Design: `docs/superpowers/specs/2026-10-02-testing-platform-roadmap.md`.
- **#18** Dashboard run-state views: expose engine, target, active users and lifecycle context through the live dashboard/SSE, connected to the same run handles used by the desktop supervisor. Design: `docs/superpowers/specs/2026-10-02-testing-platform-roadmap.md`.
- **#28** Shared record release activation: `je_action_core` 0.0.4 (2026-10-11) is the first release with `request_record`/`request_context`, but the floor here is still 0.0.2, so distributed records fail on import with an older core. Raise the floor, then add the cross-project installed-wheel fixtures. Design: `docs/superpowers/specs/2026-10-02-shared-record-design.md`.
- **#30** One script for functional/load/synthetic modes: extend APITestka's existing `integrations/load_density*.py` bridge and WebRunner's `utils/synthetic_monitoring/monitor.py` so common request/assertion steps are authored once and execution profiles choose functional correctness, capacity/SLA or periodic monitoring. Unsupported conversions must fail preflight and failed checks must reach monitor transitions. Depends on #28 and async parity #16; preserve existing CLI/action/summary contracts.

- **#31** `minimatch` in `editors/vscode/package-lock.json` (Dependabot GHSA-g3hv-75wg-m249, fixed in 11.0.1, and GHSA-c859-jr93-m5j4, fixed in 11.0.8; both moderate). Two copies: 5.1.9 ships in the extension through `vscode-languageclient` 9.0.1, and 12.0.0 (2026-11-27) is the first release on `minimatch` ^11.0.9, so upgrade it; 10.2.6 is a build tool's, through `@vscode/vsce` 4.1.1, and is fixed only in the 4.1.2 pre-releases.
