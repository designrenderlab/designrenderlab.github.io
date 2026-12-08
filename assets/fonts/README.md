# Fonts

Self-hosted copies of two Google Fonts, served from this site instead of
fonts.googleapis.com so the browser can preload them and the page does not
shift when they arrive.

| File | Font | Subset |
| --- | --- | --- |
| `fraunces-normal-latin.woff2`, `fraunces-normal-latin-ext.woff2` | Fraunces (variable: opsz 9–144, wght 400–600) | latin / latin-ext |
| `fraunces-italic-latin.woff2`, `fraunces-italic-latin-ext.woff2` | Fraunces Italic 400 | latin / latin-ext |
| `inter-normal-latin.woff2`, `inter-normal-latin-ext.woff2` | Inter (variable: wght 400–700) | latin / latin-ext |

Downloaded from Google Fonts on 8 December 2026. The `@font-face` rules are at
the top of `assets/css/style.css`; the two `-normal-latin` files are preloaded
in `<head>` by `build.py`.

Both fonts are licensed under the SIL Open Font License 1.1, which allows
self-hosting and redistribution with the site:

- Fraunces: https://github.com/undercasetype/Fraunces (OFL.txt)
- Inter: https://github.com/rsms/inter (LICENSE.txt)
- License text: https://openfontlicense.org/open-font-license-official-text/
