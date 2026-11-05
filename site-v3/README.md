# Sonobolt site v3

Static site, no framework. A plain index at `/`, four concept prototypes, and the working pages. Every page carries an "Under development" mark. Words: `docs/brand/copy/v3/`. Brand: `docs/brand/kit/`.

The Zip concept was rejected by the owner on 5 November 2026 and is not in this tree. It lives only in tag `archive/website-rejected-20261105`. The owner likes the four concepts below and wants them combined into one journey: see "Owner decision" in `docs/brand/SITE-V3-CONCEPTS.md`. **The combined build has not started.**

```
cd site-v3
npm ci --ignore-scripts
(cd concepts && npm ci --ignore-scripts)   # three.js, for the prototypes
node build.mjs                             # writes dist/, builds the concepts into it, fails on a placeholder or banned word
node tools/serve.mjs 4320                  # http://localhost:4320/
```

## What is here

| Path | What it is |
|---|---|
| `src/pages/*.mjs` | One module per page: index (`home.mjs`), create, pricing, questions, about, contact, terms, privacy, copyright, sign-in, sign-up, my-mixes, 404 |
| `src/chrome.mjs`, `src/nav.js`, `src/css/site.css` | Header, dropdown, phone sheet, footer, tokens, and the "Under development" mark |
| `src/create/app.js`, `src/ui/parts.js` | Create a mix. A plain progress/range line and loudness bars on canvas 2D |
| `src/legal/` | Terms, Privacy and Copyright texts, rendered as written |
| `src/pages-js/` | Forms and My mixes behaviour |
| `concepts/` | The four prototypes (`desk`, `lock`, `driver`, `range`), shared `lib/`, measured `data/mix.js`, `tools/`, `finalists/` (two 10 s phone clips and stills), `shots/` |
| `tools/` | `fonts.mjs` (font subsets), `serve.mjs` |

`concepts/build.mjs` writes each prototype's `index.html` and `bundle.js` (both ignored by Git). `build.mjs` copies only those two files per prototype into `dist/concepts/<name>/`. The clips and stills stay in the repository and are never deployed.

## What works, and what does not

- **Create a mix runs on sample data only.** Nothing is uploaded, nothing is charged, and no mix is made. It has no connection to any API. The states it shows are empty, songs, confirm, uploading, progress, result with tracklist, held, failed and queued. An earlier wiring to a real upload API existed in the v1 site (`site/app/js/api.js` and its neighbours), and it exists only in tag `archive/website-v1-20261105`.
- Sign in, Sign up, My mixes and the contact form are previews and say so.
- The prototypes carry no sound. Their numbers come from one real test run of the product, and nobody has confirmed that run sounds good (see `docs/brand/SITE-V3-CONCEPTS.md`).
- **No phone has run any of this.** The 60 fps target on iPhone 13 and up is not established. The clips in `concepts/finalists/` are scripted renders, not measurements on a device.
- The legal pages are drafts. Accounts, payments, licence details and the founder portrait are not built or not supplied.

## Deploy

`.github/workflows/site-preview.yml` builds this folder and deploys `dist/` to the Cloudflare Pages project `sonobolt-preview` when `site-v3/**` changes on `main`, or by hand. It sets `noindex` headers and `Disallow: /`, refuses audio or secrets in `dist/`, and never attaches a custom domain.
