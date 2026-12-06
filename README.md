<p align="center">
  <img src="docs/assets/cover.jpg" alt="omp-plugins cover: a layered paper-cut Japanese landscape in Catppuccin Mocha colors" width="100%">
</p>

# omp-plugins

> **Supported OMP version:** tested against [oh-my-pi](https://github.com/can1357/oh-my-pi) **19.4.0** (minimum 19.4.0; pstack needs 18.11.1 or newer).

Plugins for [oh-my-pi (OMP)](https://github.com/can1357/oh-my-pi), the terminal coding agent. They cut token spend, show what the agent is doing, and add engineering workflows:

- **Spend fewer tokens.** Large tool results go through a [Headroom](https://github.com/headroomlabs-ai/headroom) proxy and shell output goes through [rtk](https://github.com/rtk-ai/rtk) before the model reads them. Both show how many tokens they saved.
- **Steer the agent.** Caveman makes answers terse. Ponytail makes the agent write the smallest complete change.
- **See it at a glance.** One shared status line carries every plugin's state, and the prompt box gets border styles and a context-usage rail.
- **Use your tools.** CodeGraph and Beads integrations tell the agent when a project has a code graph or an issue tracker it can use.
- **Work in playbooks.** pstack adds `/poteto` mode, playbooks, guards and a multi-model review panel.

Every feature except pstack and the themes lives in one plugin, `omp-plugins`. You choose which features it loads; the rest stay off.

## What it looks like

Each package hooks one part of OMP. This section shows where, before the install reference below.

### Architecture

Each package attaches to OMP through the extension entry in its `package.json` `omp` field. The diagram groups the packages by role and names the OMP surface each group touches. The table lists every package.

```mermaid
flowchart LR
  IM["<b>Instruction Modes</b><br/>caveman<br/>ponytail"]
  TS["<b>Token savings</b><br/>headroom<br/>rtk"]
  PI["<b>Project integrations</b><br/>codegraph<br/>beads"]
  WT["<b>Workflow and tooling</b><br/>pstack<br/>process-monitor<br/>skill-stats"]
  DS["<b>Display</b><br/>shared-display<br/>prompt-border-style"]
  ST["<b>Settings and themes</b><br/>codesook-omp-plugin<br/>theme-catppuccin"]

  OMP(("OMP"))

  IM -->|"system prompt"| OMP
  PI -->|"system prompt"| OMP
  TS -->|"context event,<br/>bash calls"| OMP
  WT -->|"tool-call hooks,<br/>slash commands"| OMP
  DS -->|"status line,<br/>prompt box"| OMP
  ST -->|"/omp-plugins,<br/>themes"| OMP
```

| Package | Attaches to | What you see |
| --- | --- | --- |
| `caveman` | System prompt | Terse answers, `/caveman`, a Status Segment |
| `ponytail` | System prompt | The smallest complete change, `/ponytail`, a Status Segment |
| `codegraph` | System prompt | Runtime Integration Instructions for CodeGraph, `/codegraph`, a Status Segment |
| `beads` | System prompt | Runtime Integration Instructions for Beads, `/beads`, `/use-matt-pocock-workflow`, a Status Segment |
| `headroom` | `context` event | Large tool results compressed through the Headroom proxy, a Headroom Savings segment |
| `rtk` | `bash` tool calls and system prompt | Filtered shell output, one prompt line about `RTK_DISABLED` and `rtk recall`, an RTK Savings segment |
| `process-monitor` | `bash` tool calls | Commands tagged with the session, `/procs`, a Status Segment |
| `pstack` | Tool calls and subagent spawns | Guards on both, `/poteto`, `/pstack`, a Status Segment |
| `skill-stats` | Tool calls | Skill Uses recorded, `/skill-stats` |
| `shared-display` | Shared Display widget | One status line that composes every Status Segment |
| `prompt-border-style` | Prompt box | Border styles, the Context Rail, and optional spinner glyph overrides; custom attachment-band rendering and timed spinner animation remain blocked on OMP 19 pending public APIs |
| `codesook-omp-plugin` | Slash commands | `/omp-plugins` |
| `theme-catppuccin` | Themes in `/settings` | Latte, Frappé, Macchiato and Mocha |

A Display Producer publishes a Status Segment to the Shared Display, and the Display Host (`shared-display`) composes the segments into one widget. `headroom`, `rtk`, `caveman`, `ponytail`, `codegraph`, `beads`, `process-monitor` and `pstack` are Display Producers. Without a Display Host, `caveman`, `ponytail`, `codegraph`, `beads` and `process-monitor` fall back to a native status entry.

`codesook-omp-plugin` is the Settings feature. `headroom`, `rtk`, `caveman`, `ponytail`, `codegraph` and `beads` also register their own slash commands.

### Headroom

Headroom sits between OMP and the model provider. On each `context` event it sends large tool results to an External Proxy for compression. It then forwards the compressed text to the provider and publishes Headroom Savings as a Status Segment.

```mermaid
sequenceDiagram
  participant OMP
  participant HR as headroom extension
  participant Proxy as Headroom proxy
  participant Provider as Model provider
  participant SD as Shared Display

  OMP->>HR: context event with the messages of the next request
  HR->>HR: pick tool results of at least minMessageChars that are not errors and not run through rtk
  alt a new candidate, context of at least minContextTokens, proxy usable
    HR->>Proxy: POST /v1/compress with session_id
    Proxy-->>HR: compressed messages
    HR->>HR: keep each shorter, aligned result in the replay memo
  else no new candidate, small context, or proxy failure
    HR->>HR: no new compression
  end
  HR->>HR: replace every memoised result with its first forwarded text
  HR->>SD: publish Headroom Savings
  HR-->>OMP: messages with compressed tool results
  OMP->>Provider: request with compressed tool results
```

Replaying the first forwarded bytes for every result keeps the provider prompt cache valid. The proxy is never started by Headroom: `/headroom health` checks that it is reachable. See the [Headroom README](packages/headroom/README.md#compression-flow) for failure handling and the Headroom Savings formula.

### RTK

RTK works on the `bash` tool. Before a command runs, the `rtk` extension asks the `rtk` CLI for a filtered form of it. After the command finishes, it reads the savings that `rtk` recorded and publishes RTK Savings.

```mermaid
sequenceDiagram
  participant Model
  participant OMP as OMP bash tool
  participant Ext as rtk extension
  participant CLI as rtk CLI
  participant DB as history.db
  participant SD as Shared Display

  Model->>OMP: bash tool call
  OMP->>Ext: tool_call event
  Ext->>Ext: check the skip guards
  alt command not skipped
    Ext->>CLI: rtk rewrite command, 2 s timeout
    CLI-->>Ext: one changed line, or no rewrite
  end
  alt rewritten, or the command already runs rtk
    Ext->>OMP: run the command with the per-session RTK_DB_PATH and RTK_RECALL_DB exports
    OMP->>CLI: run the rewritten command
    CLI-->>OMP: filtered output
  else skipped, unchanged, or rtk missing
    Note over OMP: the original command runs with unfiltered output
  end
  OMP-->>Model: tool result
  OMP->>Ext: tool_execution_end event
  Ext->>DB: read tokens saved and input, query-only
  Ext->>SD: publish RTK Savings
```

Pipes, multiline commands, heredocs, `cat`-like readers, `git diff` and long-lived commands are skipped on purpose. Prefix a command with `RTK_DISABLED=1` for raw output, or run `rtk recall <hash>` for the full output behind a recovery hint. See the [rtk README](packages/rtk/README.md#behavior) for the full skip list.

### Context Rail

`prompt-border-style` registers border shapes for the prompt and adds the Context Rail, a row that shows context usage. A Placement puts the rail `inside`, `above` or `below` the prompt box.

![The OMP prompt box with a styled border; the Context Rail sits inside, above or below this box depending on its Placement](packages/prompt-border-style/assets/preview.png)

### Shared Display

Display Producers publish Status Segments, and the Display Host (`shared-display`) composes them into one widget. The Display Style sets the shape of the segments, the Display Palette sets their colors, and the layout sets the direction. Change all three in `/omp-plugins` under Shared Display. The defaults are `plain`, `theme` and `horizontal`.

`powerline` and `rounded` need a [Nerd Font](https://www.nerdfonts.com/) in your terminal. `plain` and `bracketed` do not.

#### Display Styles

Each preview uses the `catppuccin` palette and the `horizontal` layout.

`plain`

![Shared Display in the plain style: segments joined by a separator](docs/assets/readme/shared-display-style-plain.png)

`bracketed`

![Shared Display in the bracketed style: each segment wrapped in square brackets](docs/assets/readme/shared-display-style-bracketed.png)

`powerline`

![Shared Display in the powerline style: colored segments joined by arrows, with rounded ends](docs/assets/readme/shared-display-style-powerline.png)

`rounded`

![Shared Display in the rounded style: a gradient start and rounded joints between colored segments](docs/assets/readme/shared-display-style-rounded.png)

#### Display Palettes

Each preview uses the `powerline` style and the `horizontal` layout. `theme` follows the active OMP theme and is shown here with Catppuccin Mocha. `none` adds no color and renders the `plain` shape.

`none`

![Shared Display with the none palette: no color added](docs/assets/readme/shared-display-palette-none.png)

`theme`

![Shared Display with the theme palette, using the Catppuccin Mocha theme colors](docs/assets/readme/shared-display-palette-theme.png)

`gruvbox`

![Shared Display with the gruvbox palette](docs/assets/readme/shared-display-palette-gruvbox.png)

`catppuccin`

![Shared Display with the catppuccin palette](docs/assets/readme/shared-display-palette-catppuccin.png)

`pastel`

![Shared Display with the pastel palette](docs/assets/readme/shared-display-palette-pastel.png)

`tokyo-night`

![Shared Display with the tokyo-night palette](docs/assets/readme/shared-display-palette-tokyo-night.png)

#### Layouts

Each preview uses the `powerline` style and the `catppuccin` palette.

`horizontal`

![Shared Display in the horizontal layout: all segments on one line](docs/assets/readme/shared-display-layout-horizontal.png)

`vertical`

<img src="docs/assets/readme/shared-display-layout-vertical.png" alt="Shared Display in the vertical layout: one segment per row, right-aligned" width="365">

### Caveman

Caveman is an Instruction Mode that makes answers terse: the answer comes first, the fluff goes, and every technical fact stays. Its levels are `caveman`, `ultracave` and `megacave`. The Status Segment below shows the three levels, in that order from top to bottom.

<img src="docs/assets/readme/caveman.png" alt="Caveman Status Segments for the caveman, ultracave and megacave levels, top to bottom" width="203">

### Ponytail

Ponytail is an Instruction Mode that makes the agent act like a lazy senior developer and write the smallest complete change. Its levels are `off`, `lite`, `full` and `ultra`. The Status Segment below shows them top to bottom, with `review` last. `review` appears only when an older session entry holds it and cannot be set by command.

<img src="docs/assets/readme/ponytail.png" alt="Ponytail Status Segments for the off, lite, full, ultra and review levels, top to bottom" width="213">

### Matt Pocock Workflow

`/use-matt-pocock-workflow` prepares a project for the [Matt Pocock engineering skills](https://github.com/mattpocock/skills) with Beads as the issue tracker. It runs only when the `setup-matt-pocock-skills` skill is installed. The agent shows one draft and writes files after one confirmation.

```mermaid
flowchart TD
  Start["/use-matt-pocock-workflow"] --> Skill{"setup-matt-pocock-skills<br/>installed?"}
  Skill -->|"no"| Install["Stop with an error:<br/>npx skills@latest add mattpocock/skills"]
  Skill -->|"yes"| Ready{"Usable Beads<br/>workspace?"}
  Ready -->|"yes, team or stealth"| Reuse["Reuse it, nothing changes"]
  Ready -->|"no"| Hooks{"Hooks choice:<br/>No hooks or install"}
  Hooks -->|"Esc"| Stop["Stop, no files changed"]
  Hooks -->|"choose"| Init["Initialize a team workspace"]
  Reuse --> Handoff["Hand the agent the setup skill<br/>with pre-filled answers"]
  Init --> Handoff
  Handoff --> Draft["Agent shows one draft"]
  Draft --> Confirm{"One confirmation"}
  Confirm -->|"yes"| Files["Write AGENTS.md and docs/agents/*.md"]
  Confirm -->|"no"| Nothing["Nothing is written"]
```

The pre-filled answers are Beads as the tracker (seeded from the template shipped with `beads`), the five default triage labels, single-context domain docs, and `AGENTS.md`. `CLAUDE.md` is never edited. See the [Beads README](packages/beads/README.md#matt-pocock-workflow) for the full behavior.

## Features

| Feature | What it does | Default | Needs |
| --- | --- | --- | --- |
| Settings | `/omp-plugins` dialog that edits every plugin's settings in `~/.config/codesook-omp/config.json` | always on | — |
| `headroom` | Compresses large tool results before provider requests without breaking the provider prompt cache; shows Headroom Savings | on | A running Headroom proxy |
| `prompt-border-style` | Prompt editor border styles, the Context Rail, and optional spinner glyph overrides; custom attachment-band rendering and timed spinner animation remain blocked on OMP 19 pending public APIs | on | — |
| `shared-display` | One animated status line that the other features publish their Status Segments into | off | — |
| `caveman` | Caveman Instruction Mode: terse answers in `caveman`, `ultracave` or `megacave` level | off | — |
| `ponytail` | Ponytail Instruction Mode: a "lazy senior developer" who writes the smallest complete change | off | — |
| `rtk` | Rewrites `bash` commands through rtk so shell output is filtered before the model reads it; shows RTK Savings | off | `rtk` 0.51.0 or newer |
| `codegraph` | Tells the agent to explore code through [CodeGraph](https://github.com/colbymchenry/codegraph) in initialized projects | off | `codegraph` CLI and its MCP server |
| `beads` | On-demand [Beads](https://github.com/gastownhall/beads) issue-tracker guidance, ready/open issue counts in the status line, and a live `/beads tasks` list in initialized workspaces | off | `bd` CLI |
| `process-monitor` | `/procs` lists the processes OMP started with their ports and sessions, stops leftovers after a confirmation, and shows a `⚠ N ports` segment | off | `lsof` (macOS for full attribution) |
| `skill-stats` | Records every skill use (yours, the agent's, a subagent's) and shows `/skill-stats` dashboards with delete candidates | off | — |
| pstack | [pstack](https://github.com/cursor/plugins/tree/main/pstack) workflows: `/poteto` mode, playbooks, guards, a review panel on `pstack-*` model roles | separate plugin | OMP 19.4.0 or newer |
| Catppuccin themes | Latte, Frappé, Macchiato and Mocha themes for OMP `/settings` | separate installer | A checkout of this repository |

Each package documents its own behavior in `packages/<name>/README.md`.

## Quick start

Install every feature and pstack, then restart OMP:

```sh
omp plugin install 'github:seenark/omp-plugins[headroom,prompt-border-style,shared-display,ponytail,caveman,codegraph,beads,rtk,process-monitor,skill-stats]'
omp plugin install github:seenark/omp-pstack
omp plugin list
```

`omp plugin list` should show both `omp-plugins` and `@codesook/omp-pstack`. In OMP, run `/omp-plugins` to review settings and `/pstack setup` to choose pstack's models. A feature whose CLI or proxy is missing loads anyway and reports the missing prerequisite in its status; install it from [Prerequisites](#prerequisites).

Prefer a guided install? Ask your OMP agent to follow [`docs/agents/setup.md`](docs/agents/setup.md). It asks which features you want, checks conflicts and prerequisites, and confirms every step before it runs.

## Requirements

- OMP 19.4.0 or newer; pstack needs OMP 18.11.1 or newer.
- Bun 1.4.4 or newer.

```sh
omp --version
bun --version
```

## Install

### The `omp-plugins` plugin

The default install loads Settings, `headroom` and `prompt-border-style`:

```sh
omp plugin install github:seenark/omp-plugins
```

Choose features with a selector. Keep the quotes: `[` and `]` are special in most shells. Selectors are feature names, not directories.

```sh
omp plugin install 'github:seenark/omp-plugins[headroom,prompt-border-style]'
omp plugin install 'github:seenark/omp-plugins[shared-display,ponytail,caveman]'
omp plugin install 'github:seenark/omp-plugins[rtk]'
omp plugin install 'github:seenark/omp-plugins[*]'   # every feature
```

Turn features on or off later without reinstalling:

```sh
omp plugin features omp-plugins --enable=codegraph,beads
omp plugin features omp-plugins --disable=headroom
```

Settings is always loaded. `shared-display` is recommended with any other status-producing feature; without it each one falls back to its own native status entry.

### pstack

pstack is its own plugin, published as built releases in [`seenark/omp-pstack`](https://github.com/seenark/omp-pstack):

```sh
omp plugin install github:seenark/omp-pstack              # latest release
omp plugin install 'github:seenark/omp-pstack#v<version>' # pinned release
```

Run the same command again to upgrade. Shared Display, Caveman and Ponytail come from `omp-plugins`; pstack works without them, but then shows no Status Segment and cannot suspend Caveman and Ponytail while it runs.

Do not install pstack from `github:seenark/omp-plugins#<ref>`. OMP keeps one plugin per git repository, so that install evicts the root `omp-plugins` plugin.

After installing, run `/pstack setup` to pick the models for each `pstack-*` role, then start a task with `/poteto <task>`. See the [pstack README](packages/pstack/README.md) for commands, presets and the review panel.

### Catppuccin themes

The themes install from a checkout. The installer copies four JSON files into OMP's custom theme directory:

```sh
git clone https://github.com/seenark/omp-plugins.git
cd omp-plugins
bun packages/theme-catppuccin/bin/install.js
```

In OMP, open `/settings` and pick `catppuccin-latte` as the light theme and `catppuccin-mocha`, `catppuccin-macchiato` or `catppuccin-frappe` as the dark theme.

### Prerequisites

| Feature | Check | Install |
| --- | --- | --- |
| `rtk` | `rtk --version` (0.51.0 or newer) | `brew install rtk`, or see [rtk](https://github.com/rtk-ai/rtk) |
| `codegraph` | `codegraph status --json .` | `npm install -g @colbymchenry/codegraph` |
| `beads` | `bd --version` | See [Beads releases](https://github.com/gastownhall/beads) |
| `headroom` | `/headroom health` in OMP | Run the proxy with this repository's [`compose.yaml`](compose.yaml); steps in [`docs/agents/setup.md`](docs/agents/setup.md#phase-3-headroom-only-if-headroom-was-selected) |

CodeGraph also needs its MCP server in `~/.omp/agent/mcp.json`. Merge this entry into the file; do not replace it:

```json
{ "mcpServers": { "codegraph": { "type": "stdio", "command": "codegraph", "args": ["serve", "--mcp"] } } }
```

Then run `/codegraph init` or `/beads init` in a project to create its data. Detection alone never initializes anything.

Headroom never starts the proxy itself. After the proxy is up, save its token with `/headroom token` and check it with `/headroom health`.

### Replacing third-party plugins

`ponytail`, `rtk` and pstack replace `@dietrichgebert/ponytail`, `pi-rtk-optimizer` and the marketplace `pstack@omp-pstack`. Remove those first, so instructions and command rewrites are not applied twice:

```sh
omp plugin uninstall @dietrichgebert/ponytail
omp plugin uninstall pi-rtk-optimizer
omp plugin uninstall pstack@omp-pstack
```

### Update and uninstall

Update by running the install commands again. Uninstall with:

```sh
omp plugin uninstall omp-plugins
omp plugin uninstall @codesook/omp-pstack
```

`omp plugin uninstall` reinstalls the remaining plugins from `~/.omp/plugins/package.json`.

### From a local checkout

Link the checkout so edits load on the next OMP start:

```sh
bun install
omp plugin link "$PWD"
omp plugin features omp-plugins --enable=headroom,prompt-border-style,shared-display,ponytail,caveman,codegraph,beads,rtk,process-monitor,skill-stats
omp plugin link ./packages/pstack
readlink ~/.omp/plugins/node_modules/omp-plugins   # should print this checkout's path
```

Uninstalling any other plugin replaces the link with the GitHub copy and resets enabled features. Run the link commands again afterwards.

Install a single package from a checkout:

```sh
bun install
omp plugin install "$PWD/packages/headroom"
omp plugin install "$PWD/packages/prompt-border-style"
omp plugin install "$PWD/packages/shared-display"
omp plugin install "$PWD/packages/ponytail"
omp plugin install "$PWD/packages/caveman"
omp plugin install "$PWD/packages/codegraph"
omp plugin install "$PWD/packages/beads"
omp plugin install "$PWD/packages/rtk"
omp plugin install "$PWD/packages/process-monitor"
omp plugin install "$PWD/packages/skill-stats"
```

### Packages

| Package | Feature | Entry |
| --- | --- | --- |
| `@codesook/omp-plugin-settings` | Settings | `packages/codesook-omp-plugin/index.ts` |
| `@codesook/omp-headroom` | `headroom` | `packages/headroom/index.ts` |
| `@codesook/omp-prompt-border-style` | `prompt-border-style` | `packages/prompt-border-style/src/main.ts` |
| `@codesook/omp-shared-display` | `shared-display` | `packages/shared-display/src/index.ts` |
| `@codesook/omp-caveman` | `caveman` | `packages/caveman/src/index.ts` |
| `@codesook/omp-ponytail` | `ponytail` | `packages/ponytail/src/index.ts` |
| `@codesook/omp-codegraph` | `codegraph` | `packages/codegraph/src/index.ts` |
| `@codesook/omp-beads` | `beads` | `packages/beads/src/index.ts` |
| `@codesook/omp-rtk` | `rtk` | `packages/rtk/src/index.ts` |
| `@codesook/omp-process-monitor` | `process-monitor` | `packages/process-monitor/src/index.ts` |
| `@codesook/omp-skill-stats` | `skill-stats` | `packages/skill-stats/src/index.ts` |
| `@codesook/omp-pstack` | separate plugin | `packages/pstack/src/index.ts` |
| `@codesook/omp-theme-catppuccin` | theme installer | `packages/theme-catppuccin/bin/install.js` |

## Command tree

```text
/omp-plugins
/omp-plugins status
/omp-plugins init config
/headroom [status|on|off|health|stats|token|init [config|glyphs|all]]
/ponytail [status|off|lite|full|ultra|review]
/caveman [status|off|caveman|ultracave|megacave]
/poteto <task>
/pstack [status|setup|preset <name>|doctor]
/ultracave
/megacave
/codegraph [init|status|auto|off]
/beads [init|status|tasks|auto|off]
/use-matt-pocock-workflow
/procs
/skill-stats [project|reset [skill]|project reset [skill]|import]
/prompt-border [status|<style> [layout]|layout <layout>|reset|rail toggle|glyphs debug [frames|demo|on|off]]
```

In interactive OMP, accept bare `/codegraph` or `/beads` with Tab to insert a trailing space and show existing action suggestions. Choose an action to insert command text only; press Enter to execute it. Press Enter on the bare command to open the native description-bearing action menu. Esc dismisses that menu without action. `/headroom`, `/caveman`, and `/prompt-border` without arguments also open action choices. Native selectors show a description of each choice; longer menus show the selected choice's description. **Choose…** items open further choices rather than applying a setting. Use the terminal's normal navigation and confirmation keys; Esc cancels a menu without running its action.

Incomplete `/prompt-border style`, `layout`, `rail`, `glyphs`, and `glyphs debug` routes open the matching choices. Border style first offers **Choose uniform borders** or **Choose mixed and line borders**, then the styles in that group, keeping descriptions visible in short terminals. A style choice keeps the current layout; a layout choice keeps the current style. Complete commands, including `<style> <layout>`, still run directly. Context Rail offers only the existing session toggle here; saved rail settings remain in root settings. There is no standalone `/context-rail` command.

The Headroom menu's **Choose files to initialize** opens configuration, glyph, or combined choices. Explicit `/headroom init` still initializes **all** files directly. Existing files retain per-file overwrite prompts: declining an overwrite skips that file, not the whole operation. **Set proxy token** opens visible token input; saving replaces the configured token and checks proxy health.

Beads initialization reuses ready data without setup choices. A new workspace opens a mode choice, then a Git-hook choice; their descriptions explain the continuation and native Git effects. Esc at either choice cancels initialization. CodeGraph initialization starts its existing native operation immediately. Neither operation changes project policy.

`/use-matt-pocock-workflow` reuses the same initialization with the mode choice removed: it always creates a team workspace and still offers the hooks choice. See [Beads project integration](#beads-project-integration).

Without an interactive selector, bare commands and incomplete menu routes show the available explicit commands and their outcomes. Explicit status routes remain accessible even when persistent status is hidden.

Root settings owns persisted configuration. Feature commands own session behavior; CodeGraph and Beads policy commands explicitly write shared project policy. Feature `config` commands and `/shared-display` are removed. Status commands open focused read-only overlays; Enter/Esc closes. `/omp-plugins init config` creates the v1 global config only when absent and seeds only missing glyph files.

`/omp-plugins` opens a two-level overlay that edits a draft. The first screen lists one entry per section (Presence, CodeGraph, Beads, Shared Display, Ponytail, Caveman, pstack, Headroom, RTK, Prompt Border, Context Rail), each showing its count of changed values and a `not loaded` badge when that feature is not enabled in omp-plugins (pstack, which installs only as its own package, reads `not installed`), followed by the actions. ↑↓ moves, Enter opens a section and edits values there, Esc returns from a section to the list. The header shows the total unsaved count.

Shift+Enter applies directly from any screen. Bare Enter on Apply opens confirmation inside the same focused overlay without saving. Enter confirms; Esc declines and returns to the unchanged draft without writes or live-change events. Esc on the section list, or the Cancel action, closes at once when nothing changed. With unsaved changes it asks first: Enter discards the draft, Esc keeps editing, Shift+Enter applies instead. Reload discards the draft without asking and leaves persisted and live state unchanged.

The root settings **Create missing files** action runs immediately from **saved settings**, independently of the draft and Apply. It creates missing configuration and glyphs, preserves existing files, and keeps the draft open. Results appear in the same focused overlay; use ↑↓ to scroll and Enter/Esc to return to editing. Cancel afterward does not undo files created by this explicit action. `/omp-plugins init` exposes the same initialization choice; the complete `init config` command still runs directly.

### Command menu update

All existing feature command families now provide described native choices. Root settings keeps its staged editing surface and exposes its previously command-only initialization action. No tools, servers, plugins, or new operations are installed or started by opening a menu.

## Configuration and migration

All feature settings persist in one root envelope:

```text
~/.config/codesook-omp/config.json
```

Shape:

```json
{
  "version": 1,
  "display": {},
  "behavior": {}
}
```

`display` stores presentation settings. `behavior` stores feature runtime settings. Glyph/frame bytes stay in external files:

```text
~/.config/codesook-omp/caveman/glyphs/
~/.config/codesook-omp/ponytail/
~/.config/codesook-omp/headroom/
~/.config/codesook-omp/prompt-border/
~/.config/codesook-omp/context-rail/
```

Missing valid legacy package/settings files migrate into missing root sections. Invalid root JSON wins and is never overwritten. Successful migration removes only valid imported legacy JSON; invalid files remain for repair. Asset files remain external.

### CodeGraph project integration

CodeGraph detects existing native Tool Workspaces without automatically initializing, indexing, installing tools, changing MCP setup, or writing agent instructions. `/codegraph init` explicitly prepares new project data and its initial graph, reuses valid existing workspaces, and leaves project policy unchanged, including off. Ready requires successful CLI project-data inspection and an active configured exploration MCP tool. Status distinguishes suppression, missing data/prerequisites, readiness, and errors; MCP connection health was not tested.

Global defaults use `behavior.codegraph.policy` (`auto`/`off`) and `display.codegraph.visibility` (`ready`/`always`/`never`). Shared project overrides use the same v1 envelope in `<Integration Project>/.omp/codesook-omp.json`; project values win. The nearest Git working tree owns policy, or the operating directory outside Git. Native CodeGraph ancestor discovery and overrides can resolve a different Tool Workspace. Detailed status identifies both.

The unified dialog stages global values and project overrides; inherit removes an override. Invalid policy is reported, preserved, and fails closed. Unknown fields survive writes. Detection, Reload, and Cancel create no project settings; explicit Apply or policy commands may write them, never commit them.

Both integrations fail closed when Git cannot inspect the Integration Project, including missing Git, permission errors, and unsafe repository ownership. Repair the reported Git error before enabling guidance or saving project settings. The operating-directory fallback applies only when Git confirms that the directory is outside a repository; inspection errors never select a child directory as a new policy root.

When either integration cannot resolve project scope, valid global visibility still controls persistent error display: `always` shows the error, while `never` keeps it hidden. This display-only fallback never permits guidance or reads a guessed project settings file; read-only status remains available.

Permitted ready integrations append CodeGraph-first guidance with an explicit resolved `projectPath`, preserving prior prompt entries and allowing grep/read for missing or stale source. Off suppresses only this plugin's instructions. Visibility defaults to ready; always shows all states, never hides persistent status only. CodeGraph uses Shared Display when its host is active, otherwise the native footer, never both. Refresh runs on startup, before turns, commands, settings changes, and session switches; no idle polling.

See [CodeGraph package documentation](packages/codegraph/README.md) for installation, native MCP configuration, and the shared policy/client interfaces.

### Beads project integration

Beads detects a usable existing native Tool Workspace through the installed `bd` CLI. Discovery respects ancestor lookup, environment overrides, redirects, and worktree sharing; a folder or location result alone is not readiness. Status identifies the Integration Project, Tool Workspace, database, policy, and errors. `/beads init` reuses existing usable workspaces first. New initialization offers standard/team or personal stealth mode, with supported Git hooks opt-in and off by default; Esc in either choice cancels the entire operation. Agent generation is always skipped. Initialization preserves policy, including off, and does not authorize issue operations, install tools, provision servers, or add automatic remote push/sync.

New data belongs to the Integration Project. Linked-worktree initialization uses a one-command native `BEADS_DIR` target, then verifies ordinary discovery without the override; existing native shared/redirected/environment-selected workspaces remain unchanged. Partial data, native backend failures, invalid settings, and remote-history refusals are never bypassed. Native Beads 1.3.1 standard init makes a Git commit, including staged or auto-staged user files. The plugin refuses unsafe staged entries and dirty setup/root Markdown files before invoking it; explicit stealth preserves the index. See the package documentation for the safety boundary and native hook behavior.

Global `behavior.beads.policy` (`auto`/`off`) and `display.beads.visibility` (`ready`/`always`/`never`) use the same settings envelope and staged project overrides as CodeGraph, independently. Invalid configuration fails closed and remains unchanged. Beads depends on Shared Display's 1.2.0 client/settings contracts, not on an active host or the CodeGraph plugin.

Ready, permitted Beads guidance authorizes issue operations only after an explicit user request and within its scope. Availability alone never enables automatic issue tracking for unrelated work. Off removes only plugin guidance, not CLI access, data, or existing repository obligations. Status remains a read-only overlay even with hidden persistent display. Host-active display uses one shared segment; otherwise it uses the native footer. With open issues the segment shows `Beads: <ready> ready · <open> open` (template `display.beads.template`, tokens `{ready}`, `{open}`, `{inProgress}`), and `/beads tasks` opens a live read-only list grouped by status. Refresh follows startup, turns, commands, settings changes, project switches, and Beads writes to the workspace (a debounced directory watch, never timer polling).

`/use-matt-pocock-workflow` sets up the Matt Pocock Workflow with Beads as the issue tracker. It needs the `setup-matt-pocock-skills` skill, installed with `npx skills@latest add mattpocock/skills`, and checks for it before it changes anything. When no usable workspace exists, it initializes a team (standard) workspace without the mode choice and still offers the hooks choice. A ready workspace, team or stealth, is reused untouched. Esc at the hooks choice, or any initialization refusal, stops the command before the hand-off. The command then hands the agent the setup skill with the answers filled in: Beads as the tracker through the shipped seed template, the five default triage labels, single-context domain docs, and `AGENTS.md` always, never `CLAUDE.md`. The agent shows one draft and waits for one confirmation before it writes files. Guidance policy is unchanged, and the command performs no issue operations.

See [Beads package documentation](packages/beads/README.md) for independent installation and operation.

## Implemented ownership

- Shared Display owns the single `codesook-shared-display` widget, source composition, and animation clock.
- Headroom remains a compression producer and continues working without Shared Display; proxy lifecycle is external, while health checks may run at session start or live config change and never start the proxy.
- Caveman injects the pinned skill, recovers session Mode Levels from branch entries, and publishes custom/native status independently.
- Ponytail injects its pinned skill, recovers session Mode Levels from branch entries, and publishes custom/native status independently.
- Prompt Border owns the composer shapes, Context Rail, and optional spinner glyph overrides. Custom attachment-band rendering and timed spinner animation remain blocked until OMP exposes public APIs. It does not publish Shared Display sources.
- Root settings detects OMP feature presence through `omp plugin list --json`; it never unloads or loads plugins.
- CodeGraph owns native project-data inspection, permitted runtime guidance, read-only status, and exclusive Shared Display/footer routing.
- Beads owns explicit consent-based initialization, native workspace/database inspection, on-demand runtime guidance, read-only status, and exclusive Shared Display/footer routing.

Ponytail and Caveman producers publish complete frame sequences and never create producer-side animation timers or fallback widgets. Native status visibility is independent from custom Shared Display visibility.

## Development

```sh
bun install
bun run typecheck
bun run test
bun run check
bun run pack:check
bun run verify
```

### README images

The images in [What it looks like](#what-it-looks-like) are rendered from the real display code. Regenerate them after you change a Display Style, a Display Palette or a mode glyph:

```sh
bun run readme:images
```

The script writes PNGs to `docs/assets/readme/`. It needs three things on the machine:

- `freeze` on `PATH`. Install it with `go install github.com/charmbracelet/freeze@latest` or `brew install charmbracelet/tap/freeze`.
- A Nerd Font Mono Regular `.ttf` with a 0.6em advance, so the Display Style joints line up. Put a `*NerdFontMono-Regular.ttf` file in `~/Library/Fonts`, or point `README_IMAGES_FONT=/path/to/font.ttf` at one.
- Chrome or Chromium, or `CHROME_BIN` pointing at either. It rasterizes the SVG that `freeze` writes, so the Nerd Font is applied.

## Releasing pstack

Users install pstack from the dist repository [`seenark/omp-pstack`](https://github.com/seenark/omp-pstack) (see [pstack](#pstack) above). That repository holds only built releases.

To cut a release, bump `version` in `packages/pstack/package.json` and merge to `main`. The Release workflow (`.github/workflows/release.yml`) builds the plugin tree, commits it to `main` of `seenark/omp-pstack`, and tags it `v<version>`. It pushes with the `PSTACK_DIST_DEPLOY_KEY` repository secret, the private half of a write deploy key on `seenark/omp-pstack`. A version already tagged there does nothing. Preview the decision and build the tree locally:

```sh
bun run build:release -- --decide
bun run build:release -- --out /tmp/pstack-release
```

The CI workflow runs `bun run verify` on every pull request and push to `main`.

## Local OMP smoke loading

Load extension entries directly from a disposable home/session tree:

```sh
HOME="$TMP_HOME" XDG_CONFIG_HOME="$TMP_XDG" \
PI_CODING_AGENT_DIR="$TMP_AGENT" PI_CODING_AGENT_SESSION_DIR="$TMP_SESSIONS" \
omp --cwd "$TMP_WORK" --session-dir "$TMP_SESSIONS" \
  --extension "$PWD/packages/codesook-omp-plugin/index.ts" \
  --extension "$PWD/packages/shared-display/src/index.ts" \
  --extension "$PWD/packages/ponytail/src/index.ts" \
  --extension "$PWD/packages/caveman/src/index.ts" \
  --extension "$PWD/packages/headroom/index.ts" \
  --extension "$PWD/packages/prompt-border-style/src/main.ts"
```

Use disposable homes only. The repository's focused tests use injected temporary paths for migration, staged Apply/Cancel, EventBus replay, and source lifecycle behavior.
