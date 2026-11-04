# Sonobolt public site

Plain HTML, CSS and JS, with one small Node build script and no dependencies. Astro would add a toolchain to a single page and no bytes saved.

```
cd site
node build.mjs --serve 4173    # builds dist/ and serves http://localhost:4173/
```

Cloudflare Pages: build command `cd site && node build.mjs`, output directory `site/dist`. `dist/` is not committed. The build copies `site/app/` (owned by the app screens) as it is.

## What the build does

- Prepends `docs/brand/kit/tokens.css` to `site.css`, so tokens stay single-source.
- Copies logos and icons from the kit, and generates holding pages for Terms, Privacy, Copyright and 404.
- Fails on banned copy (the `docs/legal/RED-TEAM.md` phrases), on missing "only music you have rights to", and on critical JS over 100 KB.

## The hero

`lock.js` is one fragment shader with analytic ray-disc tests: no mesh, library or assets, 4.9 KB gzip. The Slit symbol is two quarter discs of radius 48 with centres 24 units apart, so the platters are the symbol's own geometry. Timeline, in beats at 125 BPM: symbol opens, platters run free at 121 and 129 BPM, tempos meet at 125, and on the downbeat blades cut them to the symbol, which rests with nothing being drawn.

The page is complete without it: `index.html` carries the same symbol as an inline SVG, and the rest frame matches that SVG to sub-pixel. `main.js` loads `lock.js` after `load`, on idle, only when the hero is visible. It stays off for `prefers-reduced-motion`, Save-Data, 2 GB memory or less, 2 cores or less, and software renderers. It pauses off-screen and in hidden tabs, has a pause button, and on sustained frames under 24 fps drops resolution, then gives the hero back to the SVG.

The symbol is shown upright and flat only. Tilt and spin apply to the platters before the cut.

Query flags for testing: `?gl` skips the device checks, `?beat=N` holds one pose (0 to 32; `10` free, `20.12` the cut, `21` the symbol).

## Slots and open items

- **Demo:** replace `.demo-slot` in `index.html` with `<audio controls preload="none" src="...">` once every song in the demo is licensed for this use.
- **Legal pages:** `/terms`, `/privacy` and `/copyright` are holding pages because `docs/legal` still has placeholders and no lawyer review. Replace them in `build.mjs` before launch. The company name and contact details are also absent from the footer for the same reason.
- **Domain:** none is decided. When it is, add `<link rel="canonical">` and `og:url`, and make `og:image` absolute.
- **Next tool:** add a list item under "Tools" in the phone menu and one to `.nav-links`.

## Fonts

`fonts/*.woff2` are subsets of the kit's OFL fonts: Basic Latin plus a few punctuation marks. Martian Mono keeps `wdth` 75 to 87.5 and `wght` 400 to 700; Host Grotesk keeps `wght` 400 to 600. Made with `subset-font` 2 (harfbuzz). The build copies the licence texts next to them.

## Measured (local server, Lighthouse 12 mobile, simulated throttling)

| Runs | Performance | LCP | CLS | TBT | Accessibility | Best practices | SEO |
|---|---|---|---|---|---|---|---|
| 2 runs on this build, 3D active | 98 and 100 | 1.4 s | 0 | 30 and 40 ms | 100 | 100 | 100 |

One run on an earlier build scored 94, with 210 ms TBT, so expect some spread. Page weight 52 KiB, critical JS 1.6 KB gzip. On a desktop Intel Arc GPU the animation held 120 fps with no frame over 25 ms. It has not been run on a real phone or a weak GPU; the fallback was tested by faking slow frame times.
