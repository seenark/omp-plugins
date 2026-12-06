# OMP plugins

`omp-plugins` is a monorepo of optional plugins for [oh-my-pi (OMP)](https://github.com/can1357/oh-my-pi). Its features add token-saving tools, Instruction Modes, project integrations, prompt styling, and a Shared Display. The `pstack` plugin and Catppuccin themes install separately.

## OMP 19 compatibility

Yes. The root plugin declares OMP package peer dependencies at `>=19.4.0`. The migration's TTY smoke passed on OMP 19.4.0 and 19.4.1.

The migration does not restore every composer feature. Prompt Border uses OMP 19's composer API for its border and Context Rail. OMP owns attachment rendering and exposes no public redraw hook for a timed spinner inside the composer. Custom attachment-band rendering and in-composer spinner animation remain unavailable.

## Install

OMP 19.4.0 or newer is required.

Install the default features: Settings, `headroom`, and `prompt-border-style`.

```sh
omp plugin install 'github:narinsak-u/omp-plugins'
omp plugin list
```

After the migration reaches `main`, install from your fork's default branch:

```sh
omp plugin install github:narinsak-u/omp-plugins
```

To choose features after the migration reaches `main`, use a quoted selector:

```sh
omp plugin install 'github:narinsak-u/omp-plugins[shared-display,ponytail,caveman]'
```

Install `pstack` separately if needed:

```sh
omp plugin install github:seenark/omp-pstack
```

Restart OMP after installation. In OMP, run `/omp-plugins` to review settings. For pstack, run `/pstack setup` to configure its model roles.

For a developer checkout:

```sh
bun install
omp plugin link "$PWD"
omp plugin features omp-plugins --enable=shared-display,ponytail,caveman
```

The root README's install commands target `seenark/omp-plugins`. Use the fork commands above to install this repository.

## More information

- [Feature catalog and package details](../README.md)
- [Guided setup procedure](agents/setup.md)
- [Prompt Border details and OMP limitations](../packages/prompt-border-style/README.md)
- [pstack commands and setup](../packages/pstack/README.md)
