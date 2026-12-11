---
title: The build of the editor bundle
audience: developer
type: index
topic: [user-interface]
---

# The build of the editor bundle

This folder holds the recipe for the files under `../../bellman_workbench/public/codemirror/`, which Bellman Workbench's page loads as the file region:

- `bellman-workbench.js`, one script that defines `window.bellmanEditor`;
- `LICENSES.txt`, the license notices of the packages it is built from;
- `katex/`, KaTeX's stylesheet without its `@font-face` rules and its license, which the preview of a note reads.

The preview draws its mathematics in the KaTeX faces that Solara's stylesheet `main8.css` declares, from font files with the same bytes as KaTeX's. No file there is edited by hand; all are the output of `build.sh`.

## The sources

The script is built from eight sources:

- `src/editor.js`: the bundle's interface, whose header comment documents `create`, the handle's methods and the five events.
- `src/bl_language.js`: the stream language that colors `.bl` files, written from the patterns of the VS Code extension's grammar and presentation only. It tells a perch tag, a role tag (one of the words `setRoleWords` was given) and any other tag apart, and its `stageName` reads the stage name from the language's syntax tree.
- `src/decorations.js`: the decorations of the stage name, of its line's gutter elements and of the annotated lines, drawn only, which change no character of the document.
- `src/minimap.js`: the text minimap, a strip at the editor's right edge with one mark per line, which reads the document's lines, `stageName` and the pattern `GROUP_HEAD` and changes no character of the document.
- `src/hidden_types.js`: the rule that hides the bracket groups carrying an identity.
- `src/notes.js`: the notes, the quoted explanations of the annotations, each drawn as a note glyph whose preview renders the explanation as Markdown with markdown-it and typesets its mathematics with KaTeX.
- `src/shortcuts.js`: the rule that expands the Unicode shortcuts of the extension's snippets on Tab.
- `src/theme.js`: the editor's theme, whose every color is a custom property of `bellman_workbench/brand.css`, with the token colors, the line treatments, the mark of the line a preview shows and the wrap column.

`rollup.config.mjs` bundles `src/editor.js` as one immediately invoked script named `bellmanEditor` and gives it the version string of the CodeMirror packages. `package.json` names every package at an exact version, and `package-lock.json` fixes the whole tree. `licenses.mjs` writes the notices from the lockfile and the license files under `node_modules`.

| Package | Version |
|---|---|
| `codemirror` | 6.0.2 |
| `@codemirror/autocomplete` | 6.20.3 |
| `@codemirror/commands` | 6.11.1 |
| `@codemirror/language` | 6.12.4 |
| `@codemirror/legacy-modes` | 6.5.4 |
| `@codemirror/lint` | 6.9.7 |
| `@codemirror/search` | 6.7.2 |
| `@codemirror/state` | 6.7.6 |
| `@codemirror/view` | 6.43.13 |
| `@lezer/highlight` | 1.2.5 |
| `katex` | 0.19.0 |
| `markdown-it` | 15.0.2 |
| `rollup` | 4.63.5 |
| `@rollup/plugin-node-resolve` | 16.0.3 |
| `@rollup/plugin-terser` | 1.0.0 |

## The command

Under Node 22 and npm, in this folder:

```
NODE_EXTRA_CA_CERTS=<ca bundle> bash build.sh
```

`build.sh` takes these steps:

1. `npm ci` installs the exact versions of the lockfile, a network request unless the npm cache holds them.
2. `npx rollup -c` writes `dist/bellman-workbench.js`.
3. `node licenses.mjs > dist/LICENSES.txt` writes the notices.
4. The script copies the two files to `../../bellman_workbench/public/codemirror/`.
5. It writes `katex/` there again from `node_modules/katex/`: `dist/katex.min.css` without its `@font-face` rules, and `LICENSE`.
6. It prints the Node version and the digests of the script, the notices, the stylesheet and the license.

`dist/` and `node_modules/` are not tracked. The variable `NODE_EXTRA_CA_CERTS` is needed only where npm reaches the registry through a proxy with its own certificate.

## The record of the build

Built on 27 November 2026 by `build.sh`, with Node v22.17.1, npm 10.9.2, macOS (darwin-arm64). Lockfile version 3; lockfile SHA-256 `4eded73f561afe414c800c527aa78197773abd15591c39466364eb6ca938b6c0`; `npm ci` added 57 packages on this platform.

| File | Bytes | SHA-256 |
|---|---:|---|
| `bellman_workbench/public/codemirror/LICENSES.txt` | 109,680 | `f942b36af4e75888a6aea4b1c82374e58fcd0d31de551756908ee4e3c96aa794` |
| `bellman_workbench/public/codemirror/bellman-workbench.js` | 736,683 | `127a83f8fbd685e9de0e961347fd1b3cbdad020a64f2e0832c2bdb3a9bfc81ac` |
| `bellman_workbench/public/codemirror/katex/LICENSE` | 1,107 | `766ccc1f306c885aa45542a9846bbd0a505b27a0374f146778171c2254ce18e3` |
| `bellman_workbench/public/codemirror/katex/katex.min.css` | 19,710 | `7c3e2c22b31853da396a12043d248efa8569498487fd5ef5fe1b25fbc62f269d` |

`katex/katex.min.css` is KaTeX 0.19.0's file without its 20 `@font-face` rules, and `katex/LICENSE` is KaTeX's MIT license. Solara's stylesheet `main8.css` declares the same 20 faces, by family, weight and style, from fonts with the same bytes as KaTeX's 20 WOFF2 files: 14 are files beside it and 6 are data written in it.

`LICENSES.txt` lists every package of the lockfile. A package that the lockfile marks optional for another platform is listed with the sentence that npm did not install it. On another platform that sentence stands at other packages, so `LICENSES.txt` is byte-identical between rebuilds on one platform only.
