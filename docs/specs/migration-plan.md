# Implementation Spec: OMP 19.4.0 Reactive TUI Migration

## Repository
https://github.com/narinsak-u/omp-plugins

## Goal

Migrate the extensions to the supported OMP 19.4.0 APIs. OMP 19.4.0 is the minimum supported host and the pinned development SDK baseline; test both that floor and the latest stable OMP release as it advances. Compatibility with OMP 18 is not required.

Preserve existing functionality, commands, configuration, and Agent Session behavior. Any behavior that public APIs cannot preserve requires a separately approved, named exception before release; documentation alone is not approval.

## Scope

Migrate the always-loaded Settings extension (`codesook-omp-plugin`) and all ten selectable root features:

1. headroom
2. prompt-border-style
3. shared-display
4. ponytail
5. caveman
6. codegraph
7. beads
8. rtk
9. process-monitor
10. skill-stats

Also migrate `pstack`, which is a separately installed OMP extension, not a root feature. Audit `theme-catppuccin` theme metadata and assets separately; it does not register an extension. Audit other entry points and shared utilities used by these packages.

## Phase 1 — Audit and Update SDK

- Pin the development SDK to OMP 19.4.0; set each affected package's peer minimum to the oldest host actually verified (initially 19.4.0).
- Inspect tagged 19.4.0 source and the [source-backed API findings](../research/omp-19-migration-api.md). The upstream migration prose contains a self-referential `pi-tui` typo; use tagged exports and declarations rather than guessing from that sentence or unversioned examples.
- Audit all imports from `@oh-my-pi/pi-tui`, `@oh-my-pi/pi-coding-agent`, and other OMP SDK packages across root features and standalone `pstack`; distinguish the supported reactive `pi-tui` package from its removed component classes and internal subpaths.
- Identify deleted or changed APIs, deep imports, and runtime assumptions. Reconcile each package's development dependencies, peer dependencies, and lockfile.
- Ensure each extension typechecks against the 19.4.0 SDK; typechecking alone does not establish runtime compatibility.

Do not blindly replace APIs with similarly named functions.

## Phase 2 — Refactor Settings Dependencies

Refactor always-loaded Settings so optional features remain independently loadable.

Move pure configuration, metadata, types, and style definitions out of optional extension entry points into side-effect-free modules where needed.

Requirements:

- Settings and Glyph Studio must not import Prompt Border's extension entry point.
- Selecting Ponytail and Caveman must not load Prompt Border.
- Audit Settings' runtime imports and package dependencies on Ponytail, Caveman, and other optional features; loading Settings without each optional extension must work.
- Preserve existing Root Plugin Configuration, section-aware migrations, defaults, and independent feature selection.

## Phase 3 — Migrate Reactive UI

Replace removed component classes with supported modern rendering mechanisms:

- `Text`, `Box`, `Container`, `Spacer`, and `Markdown` component instances become reactive nodes where appropriate.
- Replace `SettingsList`, `SelectList`, and `Input` implementations with supported views that preserve their keyboard, focus, scrolling, Apply/Cancel, and confirmation behavior.
- Use current `KeyEvent` IDs for nodes; rows objects may use `handleInput(data)` for interactive views. `{ render(width): readonly string[] }` is not limited to read-only views, but needs explicit repaint via its UI host.
- Replace removed width/truncation imports with the current `@oh-my-pi/pi-tui/text/width` utilities.
- Rework overlays, widget redraws, and focus around the current `ctx.ui.custom` and host interfaces; do not retain the old TUI object or removed overlay positioning handles.

Guarantee behavior in the interactive terminal TTY and graceful headless command behavior. Use reactive nodes for Tern-capable views when practical; identical Tern UI is not a release requirement. Do not add a legacy OMP compatibility adapter.

## Phase 4 — Migrate Composer

Refactor `prompt-border-style` to retain one owner for border and inside Context Rail rendering (ADR-0011 supersedes ADR-0001):

- Remove `CustomEditor` inheritance and `setEditorComponent`.
- Register a public 19.4.0 `ComposerShape` using `pi.registerComposerShape(shape)`; use `ctx.ui.composer` shape/key/decorator hooks where appropriate. A shape controls the chrome around the host-owned editor, not the editor internals.
- Preserve border styles, layouts, Context Rail placement/indicators, configuration, and session overrides.
- Preserve attachment and spinner behavior through supported APIs where possible. Before accepting any unavailable custom behavior, report its exact user-visible difference and obtain an explicit exception; never silently disable it.
- Remove deprecated internal composer/attachment imports and the current catch-and-disable fallbacks for required behavior.

## Phase 5 — Migrate Individual Plugins

Migrate each root feature and separately installed `pstack` independently, preserving:

- Existing slash commands, configuration, persistence, and Agent Session lifecycle.
- Subagent behavior, Shared Display's Display Host/Display Producer protocol, tool hooks and events.
- External CLI integrations, status widgets, and safety/confirmation behavior.

Pay particular attention to process-monitor's process termination confirmations, RTK's command rewriting, and `pstack`'s internal SDK imports. Do not install `pstack` as an umbrella feature; validate it separately. Check `theme-catppuccin` theme declarations/assets without treating it as an extension.

## Phase 6 — Tests

Cover every extension's import, registration, commands, and directly affected behavior, including:

- UI renderers, keyboard interactions, composer shapes, and interactive terminal TTY flows.
- Root Plugin Configuration migration, Agent Session lifecycle, Shared Display communication, and subagent behavior.
- Headless command paths and absent optional features, especially Settings loaded without Prompt Border.
- Process termination confirmation and RTK command rewriting safety.

Use deterministic isolated tests for integrations; live Headroom/CLI infrastructure is not required for every PR. Validate selected extensions using the actual OMP 19.4.0 binary and the latest stable binary, including real interactive TTY smoke for complex UI. Installation and `omp plugin doctor` do not exercise live UI or command behavior.

## Phase 7 — CI/CD

Update GitHub Actions to:

- Run Bun install with a frozen lockfile, typecheck, unit/integration tests, and all existing workspace checks.
- Require isolated installation, selected-extension loading, and interactive TTY smoke against both the pinned 19.4.0 minimum and the latest stable OMP (one version may satisfy both checks while latest remains 19.4.0).
- Install the complete root feature selector; verify standalone `pstack` independently and validate the theme pack's metadata/assets.

Neither a passing typecheck nor a passing plugin doctor replaces the runtime gates.

## Acceptance Criteria

- Every selected root feature and separately installed `pstack` installs and loads successfully in isolation; the theme pack's declarations/assets are valid.
- No removed component classes, missing exports, or unsupported internal imports prevent load.
- Every slash command registers correctly; interactive terminal UI and headless command behavior work on OMP 19.4.0 and latest stable.
- Root Plugin Configuration remains backward-compatible; optional features load independently.
- Existing unit tests and new targeted integration tests pass.
- No required feature is silently disabled; each unavoidable user-visible exception is approved individually before completion.
- Required GitHub Actions gates pass; README names OMP 19.4.0 as the minimum and records any approved migration exception.

## Required Final Verification

Use a disposable OMP home/installation, not the user's live plugin registry. From the updated checkout, first validate local links for the root package and `packages/pstack`; audit `theme-catppuccin` assets. Against the published fork, after separate authority to publish, run:

```bash
bun install --frozen-lockfile
bun run verify

omp plugin install 'github:narinsak-u/omp-plugins[headroom,prompt-border-style,shared-display,ponytail,caveman,codegraph,beads,rtk,process-monitor,skill-stats]'
omp plugin list
omp plugin doctor
```

Validate standalone `pstack` as a separate plugin, not a second installation from the same Git repository (which can displace the root plugin). Run each feature's commands and representative interactive TTY flows against OMP 19.4.0 and the latest stable release. Check doctor output, not just an exit status from `doctor --json`.

The implementation is not complete if only typecheck, install, or doctor passes.

## Deliverables

- Migrated source code, dependencies, and lockfile for all extensions, including standalone `pstack`.
- Automated regression tests, isolated OMP installation/TTY evidence, updated CI, and README minimum-version/migration notes.
- A record of any user-approved feature differences; otherwise preserve all required behavior.

Implement incrementally and keep each package independently testable. Do not stop after the initial import errors; validate each feature against the actual modern runtime.