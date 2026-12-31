# Web Change Contract

This Contract governs every change to enthali.com pages, assets, styles, templates, and build or hosting configuration.

## Definitions

- **Graph:** the typed content graph declared in `ontology/web-ontology.toml`. Nodes are pages, features, releases, projects, and assets; frontmatter references are its edges.
- **Seeds:** the node ids a change starts from. The Impact list is computed from them with `syspilot.web-graph impact <id>` before implementation.
- **Impact list:** the `### Impact` record. It lists every file the change touches or affects, one per line as ``- `path` ``. It is the contract: `syspilot.web-graph check` fails when the branch changes a file that is not listed, or when a file affected by the change is missing.
- **Hard reference:** a file that names another file or a page URL in its text, such as an image source or a link. Graph edges do not see these; `impact` finds them by text search.
- **Integration branch:** `development`. Each change works on `feature/<name>` cut from it and returns through a pull request to `development`.
- **Execution topology:** Project Manager acquires the crew lock, creates the feature branch in `<repo>.worktrees/{crew}`, leaves the main checkout on `development`, and acquires the `development` lock only to integrate and push. Crew Actors never acquire their own crew lock.
- **Operation Mode:** `user-guided` involves the User in decisions; `autonomous` pauses only when genuinely unsure. The User agrees one mode before start.
- **Start gate:** no Goal starts before `Intent & Release` is `checked @ <sha>`.

## Template

# Web Change Contract: {NAME}

**Status:** active | blocked | closed<br>
**Definitions:** `docs/<Project name> Contracts/web-change.md`. Read it first; this Contract applies.<br>
**Current responsibility:** Project Manager<br>
**Current blocker:** none | {action needed}<br>
**Created:** {DATE}<br>
**Assigned crew:** {crew}<br>
**Branch:** feature/{name} (cut from `development`)<br>
**Operation Mode:** user-guided | autonomous<br>

## Handover log

| Date-Time | From Actor | To Actor | Note |
|---|---|---|---|

## Resources

| Resource | Held by | Status |
|---|---|---|
| {crew} | Project Manager | held / released |
| `development` | Project Manager | not held / held at closure / released |

## Intent

**Intent:** {what changes and why}.<br>
**Seeds:** {node ids}.<br>
**Oracle:** {observable result proving the Intent}.

## Goals

| Goal | Owner | Oracle | Checked by | Status |
|---|---|---|---|---|
| **Intent & Release** | Project Manager | Intent, Seeds, Oracle, Operation Mode, and feature branch are recorded; User releases the Contract. | User | open |
| **Impact Analysis** | Technical Writer | `### Impact` holds the output of `impact` for the Seeds plus manual additions; every file the branch changes is listed. | Quality | open |
| **Infrastructure Impact** | Admin | `### Infrastructure & Tooling` records changes or a no-change assessment for hosting, DNS, build, and workflow files. | Quality | open / n/a (reason) |
| **Implementation** | Technical Writer | Pages, assets, and styles realize the Intent; `validate` passes. | Quality | open |
| **Verification** | Quality | `check --base development --impact <this Contract>` passes; links and asset references resolve. | Project Manager | open |
| **User Validation** | Quality | The rendered result is shown from the feature branch and accepted directly by User. | User | open |
| **Integration & Closure** | Project Manager | All other Goals are checked; the feature is merged into `development` and pushed; locks are released. | — | open |

## Records

### Impact

Seeds: {node ids}

- `path`

### Infrastructure & Tooling

| Surface | Change or assessment | Rationale | Commit |
|---|---|---|---|

### Verification

| Owner | Command, walkthrough, or review | Outcome | Commit |
|---|---|---|---|

### Findings & Final Approval

| Round | Severity | Goal | Owner | Finding or approval | Commit |
|---|---|---|---|---|---|
