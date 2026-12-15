# Aether Web 3 · Immersive Experience

Source of the public website at **https://aetheros-official.pages.dev/**.
The generated `index.html` is self-contained and continues to work with the
existing Cloudflare Pages build command:

```sh
mkdir -p public && cp index.html public/index.html
```

The source is kept in `website/` on the `gh-pages` branch. The repository's APT
directories, public signing key and `.nojekyll` must remain intact.

## Build

The site and build use Python 3 and Node.js without runtime npm dependencies.
The optional desktop regression suite uses jsdom as a development-only dependency.

```sh
python3 website/build.py --output index.html
node --test website/test-releases.cjs
python3 website/validate-site.py index.html
# Desktop regression suite, when dependencies have not yet been installed:
npm ci --prefix website/desktop-tests
node --test website/desktop-tests/test-desktop.cjs
node --test website/desktop-tests/test-hub.cjs
```

Commit the source changes **and** the rebuilt root `index.html`. Cloudflare
deploys the new branch commit automatically. Publishing a website does not
compile, qualify, sign or upload an operating-system release.

## Modules

| Source | Responsibility |
| --- | --- |
| `page.html`, `site.css`, `ui.js` | Page, navigation, IT/EN, themes, reduced motion, command search and guided tour |
| `desktop.*` | Browser-only desktop, independent windows, Spaces, Launchpad, search, Notes and activity island |
| `studio.*`, `wallpaper-prism.svg` | Original wallpaper, palette selection and local SVG / 4K PNG export |
| `gallery.*`, `gallery-data.json`, `gallery-assets/` | Real native application test renders with scope and source |
| `hub.*` | Installation guide, documentation, roadmap, hardware evidence, measurement protocol, apps and issue drafts |
| `release.js` | Public GitHub releases, direct ISO download, filters, checksums and text-only release notes |
| `build.py` | Reproducible, dependency-free single-file assembly |
| `validate-site.py`, `test-*.cjs` | Structural checks and focused behavior tests |

## Interaction and privacy

- Site search: `Ctrl+K` / `Command+K`; use arrows and Enter to choose.
- Native dialogs close with Escape. Window titlebars support keyboard movement.
- The desktop is explicitly an **illustrative web demo**, not an OS session.
- Notes are stored in the visitor's browser where storage is available and can
  be exported. Resetting the desktop does not erase saved notes.
- Preferences stay in local storage. No analytics, account, ad SDK, third-party
  font request or tracking cookie is included.
- The only automatic network request made by authored JavaScript is the public
  GitHub release catalogue. Manual refresh makes another request. There is no
  background polling.
- Community actions prepare a GitHub draft opened by the visitor; they never
  send a report automatically.
- Wallpaper exports and measurement templates are produced locally.

## Trust and release behavior

Release metadata is untrusted. The client accepts only positive-size uploaded
assets, validates the HTTPS host, repository, path, filename and architecture,
and renders remote names and notes as text. It prefers a stable ISO and then a
preview with a compatible ISO. Drafts are excluded.

The download button remains disabled when no valid ISO exists, or when the
catalogue cannot be verified. An archive link remains available. The visible
catalogue shows at most the 20 releases returned by GitHub; its archive link
provides full history. Filters affect the history, not the recommended ISO.

## Evidence and scope

Roadmap entries distinguish implemented components, preview code, qualification
work and future proposals. Historical RC3 results are not silently relabelled
as RC4. Native renders use disposable test data and do not demonstrate a full
booted OS, battery duration, GPU performance or universal hardware support.

Changes to `development/aurora` belong to a development branch until separately
built, installed and qualified. The optional local assistant is an integration
for an existing Ollama engine and local model; no model is bundled and the
website does not perform inference. A complete independent recovery environment
and Linux ports of other ecosystem products are not represented as delivered.

See `QA.it.md` for the concrete website checks and their scope.

## License

Original Aether website code and artwork: **GPL-3.0-or-later**; see `LICENSE`.
The bundled variable Manrope font retains the **SIL Open Font License**, included
in `OFL-Manrope.txt` and in the built page. Existing upstream projects retain
their names and licenses.
