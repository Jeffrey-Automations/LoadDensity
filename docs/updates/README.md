# docs/updates: update log index

`progress.md` holds only work that is **not done yet**. Everything that *was* done (what changed, measured numbers, decisions, snapshots) is recorded here: **one batch file per month**, one entry per piece of work, each entry with a fixed-format ID and tags, and one row per entry in the index below.

> No TODOs here. If an entry mentions something still open, it only points to it (e.g. "open item: `progress.md` #3"); the item itself lives in `progress.md`.

## How to query

Run from the repository root:

| To find | Command |
|---|---|
| every entry, one line each | `rg -n "^## U-2" docs/updates` |
| entries of one type | `rg -n "^## U-2.*#done" docs/updates` |
| entries with a topic tag | `rg -n "^## U-2.*#<tag>" docs/updates` |
| one day or one month | `rg -n "^## U-202609" docs/updates` |
| the full text of one entry | `rg -n -A 60 "^## U-20260922-01" docs/updates` |
| any keyword | `rg -n "keyword" docs/updates` |

Without `rg`: `git grep -n "^## U-2" -- docs/updates`, or in PowerShell `Select-String -Path docs/updates/*.md -Pattern '^## U-2'`.

## Entry format

```markdown
## U-YYYYMMDD-NN · YYYY-MM-DD · one-line title · #type #topic

- **What**: ...
- **Result / numbers**: ...
- **Files**: `path` ...
- **Evidence**: commit, file:line, link ...
- **Open items**: none / see `progress.md` ...
```

- **ID**: `U-` + date + two-digit sequence for that day. IDs are never renumbered or reused, so code comments and other documents can cite them.
- **Type tag** (exactly one): `#done` finished `progress.md` item, `#snapshot` measurement or inventory, `#decision`, `#incident`, `#migration`, `#docs`, `#release`.
- Topic tags are free-form (`#mcp`, `#wayland`, ...).
- Keep conclusions, numbers, files and evidence; drop the reasoning trail and dead ends.

## Batch rules

1. One file per month: `docs/updates/YYYY-MM.md`. Append new entries at the end.
2. Over about 800 lines, continue in `YYYY-MM-b.md` (then `-c`) and list it in the batch table below.
3. **Claim the ID under a lock.** Several sessions may write this log at the same time (for example parallel autonomous runs), and without a lock two of them pick the same number:
   1. `mkdir docs/updates/.id-lock`. Creating a directory is atomic, so only one writer succeeds. If it already exists, someone else is claiming: wait a few seconds and retry. A lock older than 10 minutes is stale and may be removed.
   2. Find the day's last number with `rg -n "^## U-YYYYMMDD" docs/updates` and write the heading line and the index row.
   3. `rmdir docs/updates/.id-lock`, then fill in the body. Git never tracks the empty lock directory.
   4. Before committing, `rg -c "^## U-<your ID>" docs/updates` must report one match in total. If not, renumber your entry under the lock and fix its index row. Whoever merges a branch renumbers entries that reuse an ID.
4. **One line per index row**: title only (about 60 characters), no summary.
5. Never rewrite a recorded entry. Correct it with a new `#decision` or `#incident` entry and add "→ corrected in U-..." to the old one.

## When a `progress.md` item is done

In the same commit: delete the item from `progress.md`, add a `#done` entry here that names it, and add its index row.

---

## Index (newest first)

| ID | Date | Title | Tags | Batch |
|---|---|---|---|---|
| U-20261224-01 | 2026-12-24 | The packaging tool of the VS Code extension uses minimatch 11 | #security #editors #dependencies #done #31 | [2026-12](2026-12.md) |
| U-20261223-35 | 2026-12-23 | Locust runs start in a process that already loaded requests | #fix #reliability #locust #done | [2026-12](2026-12.md) |
| U-20261223-34 | 2026-12-23 | SQL steps can keep their changes, and Couchbase runs against a server in CI | #feature #test #protocols #ci #done #39 #40 | [2026-12](2026-12.md) |
| U-20261223-33 | 2026-12-23 | WebSocket users on Locust never came back after the server closed | #bugfix #protocols #records | [2026-12](2026-12.md) |
| U-20261223-32 | 2026-12-23 | Rebuild the manual and the READMEs | #docs #test #done #37 | [2026-12](2026-12.md) |
| U-20261223-31 | 2026-12-23 | The GitHub Action annotated nothing, and the browser recorder saved unusable bodies | #bugfix #ci #recording | [2026-12](2026-12.md) |
| U-20261223-30 | 2026-12-23 | Notifiers and exporters needed their secrets in the action file | #bugfix #security #executor | [2026-12](2026-12.md) |
| U-20261223-29 | 2026-12-23 | Kubernetes deployments never formed a cluster, and a Locust master saw no records | #feature #bugfix #distributed #deploy #ci | [2026-12](2026-12.md) |
| U-20261223-28 | 2026-12-23 | Throttle and network conditioner did not work per user, and the fast client retried 404 | #bugfix #scenario #engine | [2026-12](2026-12.md) |
| U-20261223-27 | 2026-12-23 | Connection settings could not name the environment, and Locust ignored some of them | #bugfix #security #engine #protocols | [2026-12](2026-12.md) |
| U-20261223-26 | 2026-12-23 | Run comparison missed new failures, and HTTP/3 users wrote to a closing connection | #bugfix #regression #http3 #asyncio | [2026-12](2026-12.md) |
| U-20261223-25 | 2026-12-23 | Locust counted refused connections as successes, and most user types ignored host | #bugfix #http #protocols #results | [2026-12](2026-12.md) |
| U-20261223-24 | 2026-12-23 | Pulsar kept no message that came after a timeout, LDAP failed outside Windows, canaries never passed | #bugfix #engine #protocols #sla | [2026-12](2026-12.md) |
| U-20261223-23 | 2026-12-23 | Every user type runs on the asyncio engine | #feature #fix #engine #protocols #done #16 | [2026-12](2026-12.md) |
| U-20261223-22 | 2026-12-23 | Desktop window rebuilt around one time axis | #feature #gui #ux #done #38 | [2026-12](2026-12.md) |
| U-20261223-21 | 2026-12-23 | MongoDB, Neo4j, SQL, Modbus, OPC-UA, CoAP and SNMP on the asyncio engine | #feature #fix #engine #protocols | [2026-12](2026-12.md) |
| U-20261223-20 | 2026-12-23 | Elasticsearch, etcd, FCM, APNs, Web Push and fuzzing on the asyncio engine | #feature #engine #protocols | [2026-12](2026-12.md) |
| U-20261223-19 | 2026-12-23 | One script for functional, load and synthetic runs | #cross-project #done #30 | [2026-12](2026-12.md) |
| U-20261223-18 | 2026-12-23 | fast_http_user sent its request options as query parameters | #bugfix #security #http | [2026-12](2026-12.md) |
| U-20261223-17 | 2026-12-23 | A value a response lacks can fail the request | #done #assertions #engine | [2026-12](2026-12.md) |
| U-20261223-16 | 2026-12-23 | The VS Code extension uses language client 12 | #done #editors #security | [2026-12](2026-12.md) |
| U-20261223-15 | 2026-12-23 | Dashboard and desktop window show the current run | #done #dashboard #gui #18 | [2026-12](2026-12.md) |
| U-20261223-14 | 2026-12-23 | Master and workers on the asyncio engine | #done #engine #distributed #16 | [2026-12](2026-12.md) |
| U-20261223-13 | 2026-12-23 | Nine more protocols and user mixes on the asyncio engine | #done #engine #protocols #16 | [2026-12](2026-12.md) |
| U-20261223-12 | 2026-12-23 | Switching to asyncio after Locust no longer hangs | #done #engine #bug | [2026-12](2026-12.md) |
| U-20261223-11 | 2026-12-23 | Shared request records, checked against APITestka | #done #records #ci #deps #28 | [2026-12](2026-12.md) |
| U-20261223-10 | 2026-12-23 | Refuse unlisted packages by default | #done #security #breaking #23 | [2026-12](2026-12.md) |
| U-20261223-09 | 2026-12-23 | Markdown report | #done #reports #ci #19 | [2026-12](2026-12.md) |
| U-20261223-08 | 2026-12-23 | Scenario state machine, and one scenario driver for all users | #done #scenarios #reliability #14 | [2026-12](2026-12.md) |
| U-20261223-07 | 2026-12-23 | Mix several kinds of users in one test | #done #users #locust #17 | [2026-12](2026-12.md) |
| U-20261223-06 | 2026-12-23 | Arrival-rate load and bench --rps | #done #engine #cli #36 | [2026-12](2026-12.md) |
| U-20261223-05 | 2026-12-23 | Check targets before a test starts | #done #reliability #cli #20 | [2026-12](2026-12.md) |
| U-20261223-04 | 2026-12-23 | Bound the memory of long runs | #done #records #performance #35 | [2026-12](2026-12.md) |
| U-20261223-03 | 2026-12-23 | A tripped failure budget stops the run; add the in-run SLA guard | #done #reliability #sla #34 | [2026-12](2026-12.md) |
| U-20261223-02 | 2026-12-23 | One request event channel for both engines and every runner mode | #done #metrics #async #distributed #33 | [2026-12](2026-12.md) |
| U-20261223-01 | 2026-12-23 | start_test no longer logs credentials | #done #security #32 | [2026-12](2026-12.md) |
| U-20261212-02 | 2026-12-12 | PySide6 6.12.1 on main to stop the 3.11 GUI exit crash | #incident #ci #gui | [2026-12](2026-12.md) |
| U-20261212-01 | 2026-12-12 | Dashboard DOM test waits up to 60 s for Node | #bugfix #test #ci | [2026-12](2026-12.md) |
| U-20261102-01 | 2026-11-02 | Require Python 3.11; stop supporting 3.10 | #migration #deps #ci | [2026-11](2026-11.md) |
| U-20261101-01 | 2026-11-01 | Patch the dependencies named in Dependabot security alerts | #bugfix #deps #security #ci | [2026-11](2026-11.md) |
| U-20261022-03 | 2026-10-22 | Bound Windows socket shutdown and avoid subprocess pipe hangs | #bugfix #deps #ci | [2026-10](2026-10.md) |
| U-20261022-01 | 2026-10-22 | Keep dependency metadata aligned | #bugfix #deps #ci | [2026-10](2026-10.md) |
| U-20261022-05 | 2026-10-22 | Bound Windows socket shutdown and avoid subprocess pipe hangs | #bugfix #deps #ci | [2026-10](2026-10.md) |
| U-20261022-04 | 2026-10-22 | Bound Windows socket shutdown and avoid subprocess pipe hangs | #bugfix #deps #ci | [2026-10](2026-10.md) |
| U-20261022-02 | 2026-10-22 | Preserve complete dependency locks | #bugfix #deps #ci | [2026-10](2026-10.md) |
| U-20261011-03 | 2026-10-11 | Include PyModbus serial import dependency | #done #ci | [2026-10](2026-10.md) |
| U-20261011-02 | 2026-10-11 | Avoid duplicate stable PyPI versions | #done #ci | [2026-10](2026-10.md) |
| U-20261011-01 | 2026-10-11 | Clarify reviewed socket server analysis findings | #done #ci | [2026-10](2026-10.md) |
| U-20261008-01 | 2026-10-08 | Reports go below TestPioneer's artifact directory | #feature #report #testpioneer | [2026-10](2026-10.md) |
| U-20261003-07 | 2026-10-03 | Align security annotations with argument-expression scan locations | #done #quality #security #ci | [2026-10](2026-10.md) |
| U-20261003-06 | 2026-10-03 | Harden smoke XML and document reviewed Codacy false positives | #done #security #quality #ci | [2026-10](2026-10.md) |
| U-20261003-05 | 2026-10-03 | Expose the shared worker stop query without private access | #done #quality #async | [2026-10](2026-10.md) |
| U-20261003-04 | 2026-10-03 | Retain async stop intent through transport cancellation | #done #fix #async #ci | [2026-10](2026-10.md) |
| U-20261003-03 | 2026-10-03 | Isolate extras probes and clean up cancelled async startup | #done #ci #quality #async #gui | [2026-10](2026-10.md) |
| U-20261003-02 | 2026-10-03 | Add isolated runners and canonical worker delivery | #done #async #gui #distributed #parameters #15 #24 #29 | [2026-10](2026-10.md) |
| U-20261003-01 | 2026-10-03 | Verify extras matrix and resolve quality findings | #done #ci #quality #25 | [2026-10](2026-10.md) |
| U-20261002-11 | 2026-10-02 | Share percentile bands and redesign live dashboard | #done #charts #ui #26 | [2026-10](2026-10.md) |
| U-20261002-10 | 2026-10-02 | Monitor worker health and rebalance native load | #done #distributed | [2026-10](2026-10.md) |
| U-20261002-09 | 2026-10-02 | Validate cloud launch outcomes and preserve partial failures | #done #cloud | [2026-10](2026-10.md) |
| U-20261002-08 | 2026-10-02 | Repair Qt Web Push and NATS installation probes | #done #ci #extras | [2026-10](2026-10.md) |
| U-20261002-07 | 2026-10-02 | Align CI install paths and isolate smoke container permissions | #done #ci | [2026-10](2026-10.md) |
| U-20261002-06 | 2026-10-02 | Gate publishing on Docker extras and protocol smoke checks | #done #ci #extras | [2026-10](2026-10.md) |
| U-20261002-05 | 2026-10-02 | Exercise installed wheels and propagate failed SLA status | #done #smoke | [2026-10](2026-10.md) |
| U-20261002-04 | 2026-10-02 | Scope persisted request IDs to their run | #done #records | [2026-10](2026-10.md) |
| U-20261002-03 | 2026-10-02 | Persist canonical request records transactionally | #done #records | [2026-10](2026-10.md) |
| U-20261002-02 | 2026-10-02 | Capture canonical records in Locust and asyncio runs | #migration #records | [2026-10](2026-10.md) |
| U-20261002-01 | 2026-10-02 | Testing platform design draft and outstanding work | #docs #design | [2026-10](2026-10.md) |
| U-20261001-12 | 2026-10-01 | Publish jobs build with the locked setuptools | #ci #security #X-13 | [2026-10](2026-10.md) |
| U-20261001-11 | 2026-10-01 | Publish jobs install hash-locked build tooling | #done #ci #security #X-13 | [2026-10](2026-10.md) |
| U-20261001-10 | 2026-10-01 | The sdist carries no tests | #done #packaging #X-13 | [2026-10](2026-10.md) |
| U-20261001-09 | 2026-10-01 | Wheels install only je_load_density | #done #packaging | [2026-10](2026-10.md) |
| U-20261001-08 | 2026-10-01 | CI publishes je_load_density_dev from the dev branch | #release #ci #X-13 | [2026-10](2026-10.md) |
| U-20261001-07 | 2026-10-01 | The control socket server moves to je_action_core | #migration #socket-server #L-6 | [2026-10](2026-10.md) |
| U-20261001-06 | 2026-10-01 | je_action_core comes from PyPI | #done #build #L-6 | [2026-10](2026-10.md) |
| U-20261001-05 | 2026-10-01 | Package gate in front of LD_add_package_to_executor | #done #security #X-12 | [2026-10](2026-10.md) |
| U-20261001-04 | 2026-10-01 | je_action_core pin moves to 19bfe0a | #build #L-6 | [2026-10](2026-10.md) |
| U-20261001-03 | 2026-10-01 | Executor and its helpers move to je_action_core | #migration #executor #L-6 | [2026-10](2026-10.md) |
| U-20261001-02 | 2026-10-01 | Every workflow job has a timeout | #ci #tests | [2026-10](2026-10.md) |
| U-20261001-01 | 2026-10-01 | architecture.md lists APITestka's load-test bridge | #docs #cross-project | [2026-10](2026-10.md) |
| U-20260925-03 | 2026-09-25 | CI and classifiers cover Python 3.13 and 3.14 | #ci #packaging #tests | [2026-09](2026-09.md) |
| U-20260925-02 | 2026-09-25 | Translated READMEs link back to the repository root | #docs #tests | [2026-09](2026-09.md) |
| U-20260925-01 | 2026-09-25 | Dependabot waits 7 days before proposing a new release | #ci #security #deps | [2026-09](2026-09.md) |
| U-20260924-02 | 2026-09-24 | Keep checkout credentials only in the job that pushes | #ci #security | [2026-09](2026-09.md) |
| U-20260924-01 | 2026-09-24 | Move CI to Node 24 actions pinned by commit | #ci #security #deps | [2026-09](2026-09.md) |
| U-20260923-35 | 2026-09-23 | JetBrains job: pin downloadSources so the lock holds in CI | #done #ci #editors | [2026-09](2026-09.md) |
| U-20260923-34 | 2026-09-23 | CI builds the editor extensions; the VS Code schema is committed | #done #ci #editors | [2026-09](2026-09.md) |
| U-20260923-33 | 2026-09-23 | Release 0.0.74 | #done #release | [2026-09](2026-09.md) |
| U-20260923-32 | 2026-09-23 | Asyncio templates resolve host names without the loop's thread pool | #done #bugfix | [2026-09](2026-09.md) |
| U-20260923-31 | 2026-09-23 | HTTP/3 template sends the request and reads the response | #done #bugfix | [2026-09](2026-09.md) |
| U-20260923-30 | 2026-09-23 | Fourteen more templates read the setter's connection | #done #bugfix | [2026-09](2026-09.md) |
| U-20260923-29 | 2026-09-23 | Released as 0.0.73 (PR #110); Dependabot alerts closed | #done #release | [2026-09](2026-09.md) |
| U-20260923-28 | 2026-09-23 | Codacy findings on PR #110: Chrome recorder, CI template injection, operator pod | #bugfix #security | [2026-09](2026-09.md) |
| U-20260923-27 | 2026-09-23 | Security helpers have real tests; two bugs fixed | #bugfix #tests #security | [2026-09](2026-09.md) |
| U-20260923-26 | 2026-09-23 | Remaining PR #110 security findings: Gradle lock, pinned workflow, intended payloads | #done #security #ci | [2026-09](2026-09.md) |
| U-20260923-25 | 2026-09-23 | Terraform module and operator image fixed; deploy/ is checked in CI | #done #bugfix #deploy #ci | [2026-09](2026-09.md) |
| U-20260923-24 | 2026-09-23 | Deploy manifests bounded; operator image runs as non-root | #done #deploy #security | [2026-09](2026-09.md) |
| U-20260923-23 | 2026-09-23 | generate_from_openapi works again; MCP tool paths are confined | #bugfix #security | [2026-09](2026-09.md) |
| U-20260923-22 | 2026-09-23 | Template setters' host and connection are step defaults | #done #bugfix | [2026-09](2026-09.md) |
| U-20260923-21 | 2026-09-23 | Python 3.10 import restored; XML refusals become XMLException | #bugfix #ci | [2026-09](2026-09.md) |
| U-20260923-20 | 2026-09-23 | cryptography floor 50 | #done #deps #security | [2026-09](2026-09.md) |
| U-20260923-19 | 2026-09-23 | Nine bugs in the protocol user templates | #bugfix | [2026-09](2026-09.md) |
| U-20260923-18 | 2026-09-23 | Protocol user templates have real tests | #tests | [2026-09](2026-09.md) |
| U-20260923-17 | 2026-09-23 | Counts quoted in the docs are checked against the code | #done #docs #tests | [2026-09](2026-09.md) |
| U-20260923-16 | 2026-09-23 | Five bugs found by those tests | #bugfix #security #performance | [2026-09](2026-09.md) |
| U-20260923-15 | 2026-09-23 | Real tests for the scenario, data, dx, governance and ai helpers | #tests | [2026-09](2026-09.md) |
| U-20260923-14 | 2026-09-23 | LoadDensity.log moves out of the working directory | #done #logging | [2026-09](2026-09.md) |
| U-20260923-13 | 2026-09-23 | Cloud launchers tested; warm Lambdas report their own run | #done #bugfix #tests | [2026-09](2026-09.md) |
| U-20260923-12 | 2026-09-23 | Excel output opens again; PDF titles and control characters handled | #done #bugfix #tests | [2026-09](2026-09.md) |
| U-20260923-11 | 2026-09-23 | Chaos helpers tested; Toxiproxy names are quoted | #done #bugfix #tests | [2026-09](2026-09.md) |
| U-20260923-10 | 2026-09-23 | Asyncio engine counts 4xx/5xx as failures and times the load, not the setup | #done #bugfix #tests | [2026-09](2026-09.md) |
| U-20260923-09 | 2026-09-23 | Report generators tested; service map follows real request order | #done #bugfix #tests | [2026-09](2026-09.md) |
| U-20260923-08 | 2026-09-23 | README covers the 2026-05 modules | #done #docs | [2026-09](2026-09.md) |
| U-20260923-07 | 2026-09-23 | CLAUDE.md project structure matches the package | #docs | [2026-09](2026-09.md) |
| U-20260923-06 | 2026-09-23 | Live chart and run history reachable from the GUI | #done #gui | [2026-09](2026-09.md) |
| U-20260923-05 | 2026-09-23 | dev.toml matches pyproject.toml; stale task lock removed | #done #packaging | [2026-09](2026-09.md) |
| U-20260923-04 | 2026-09-23 | PySide6 6.11.2 and Dependabot on dev | #done #deps #ci | [2026-09](2026-09.md) |
| U-20260923-03 | 2026-09-23 | Executor builtins become an allowlist | #done #security #executor | [2026-09](2026-09.md) |
| U-20260923-02 | 2026-09-23 | MCP server answers again: JSON-RPC over stdio without the SDK | #done #mcp #bugfix | [2026-09](2026-09.md) |
| U-20260923-01 | 2026-09-23 | Clear the Dependabot alerts in uv.lock and the VS Code extension | #done #security #deps | [2026-09](2026-09.md) |
| U-20260922-05 | 2026-09-22 | Commit the 2026-05 expansion in stages | #done #expansion | [2026-09](2026-09.md) |
| U-20260922-04 | 2026-09-22 | Contract test for the legacy CLI flags | #done #tests | [2026-09](2026-09.md) |
| U-20260922-03 | 2026-09-22 | Point project URLs at the Integration-Automation org | #done #metadata | [2026-09](2026-09.md) |
| U-20260922-02 | 2026-09-22 | Stop tracking .idea/ | #done #housekeeping | [2026-09](2026-09.md) |
| U-20260922-01 | 2026-09-22 | Adopt progress/architecture/docs-updates rules | #docs #migration | [2026-09](2026-09.md) |

## Batches

| File | Period | Entries |
|---|---|---:|
| [2026-12.md](2026-12.md) | 2026-12 | 37 |
| [2026-11.md](2026-11.md) | 2026-11 | 2 |
| [2026-10.md](2026-10.md) | 2026-10 | 39 |
| [2026-09.md](2026-09.md) | 2026-09 | 45 |
