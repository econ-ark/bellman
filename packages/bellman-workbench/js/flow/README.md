---
title: The build of the graph's bundle
audience: developer
type: index
topic: [user-interface]
---

# The build of the graph's bundle

This folder builds the graph script and records the seven files served from `../../bellman_workbench/public/flow/`.

## The sources

The script is built from four sources. The header comment of each source states the rules that it implements.

- `src/index.js`: the entry of the bundle, which loads `globals.js`, `flow-layout.js` and `flow-canvas.js` in that order and gathers the layout's functions under `window.BellmanFlow.layout`.
- `src/globals.js`: React, React DOM and React Flow, set on `window` before the two other scripts run.
- `src/flow-layout.js`: the layout of one exported graph for the pane, computed with ELK.
- `src/flow-canvas.js`: the graph region, which mounts the graph and keeps the open layers and the selection of each graph.

`package.json` pins React and React DOM 18.3.1, React Flow 12.12.0, ELK 0.12.0, the Fontsource package of STIX Two Math 5.3.0, Rollup 4.63.5 and its plugins. `package-lock.json` fixes their dependencies. `licenses.mjs` calls the shared `../license-notices.mjs` function, which records every package in the lockfile, including optional packages absent on this platform.

`elk.bundled.js` is the unchanged file distributed by elkjs 0.12.0 under the Eclipse Public License 2.0, supplied beside it as `elkjs-LICENSE.md`. Its package's exact `repository` value is `{"type":"git","url":"https://github.com/kieler/elkjs.git"}`.

STIX Two Math is the `latin-400-normal.woff2` file from its Fontsource 5.3.0 package. Its SIL Open Font License notice stands beside it. The text fonts, Archivo and IBM Plex Mono, are copied to `bellman_workbench/public/fonts/` by `../fonts/build.sh`.

## The command

With Node 22 and npm, run `bash build.sh` from this folder. The script installs the lockfile with `npm ci`, builds one immediately invoked script with Rollup, writes the notices, and copies the seven files to `../../bellman_workbench/public/flow/`. Set `npm_config_cache` to choose a cache folder. Registry access is needed unless the cache holds the packages. `dist/` and `node_modules/` are not tracked.

Rollup reports three known upstream warnings: React Flow's `use client` directive is ignored in this browser bundle, d3-selection has circular imports, and the unchanged layout script's top-level `this` is rewritten to `undefined`. The layout script uses `self` in a browser. The recipe does not suppress these or other warnings.

## The record of the build

The table records the build of 10 December 2026, made with Node v22.17.1 and npm 10.9.2 on macOS (darwin-arm64) from the lockfile of the build of 16 October 2026. That earlier build ran with npm 10.9.2 on macOS (darwin-arm64). Lockfile version 3, 90 packages under `node_modules/`; lockfile SHA-256 `adcfca2830b8cb9e525ea0a0646ce57e2eb7d3d0ee454bb338d9c302f541c0d0`.

| File | Bytes | SHA-256 |
|---|---:|---|
| `bellman_workbench/public/flow/LICENSES.txt` | 130,842 | `61ec40ef99088da2d647e6342af5003dc64f9d4009937c681461ac30230a9332` |
| `bellman_workbench/public/flow/STIX-Two-Math-OFL.txt` | 4,391 | `0c8b99c034064cbb3c8ad9ba4531b89e179645b93d612da3e8be1cc52b393e58` |
| `bellman_workbench/public/flow/base.css` | 13,585 | `4171d20d683eae89681eb1fe7c3bf52d8d326103b28078484d26e2f370d81778` |
| `bellman_workbench/public/flow/bellman-flow.js` | 466,391 | `24078582707d6afce5b1ad76d09a9d484f468ef336e62504d86f94c6eb8273ca` |
| `bellman_workbench/public/flow/elk.bundled.js` | 1,609,707 | `1222e44f953ce7746af23801e723708f8e6f436b8b377a6a5fc7552f34a307b3` |
| `bellman_workbench/public/flow/elkjs-LICENSE.md` | 14,443 | `637e81f4a1b6b4079535c499fca05e238cf7605c1ff5b76d60d7da7ce96700c9` |
| `bellman_workbench/public/flow/stix-two-math-latin-400-normal.woff2` | 403,344 | `8b2a6834cfe1f4e0f3724ffa59fe92000013fc5a4c41e6a3f438006c26c60f0d` |
