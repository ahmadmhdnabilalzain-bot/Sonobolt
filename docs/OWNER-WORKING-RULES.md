# Owner working rules

How the owner wants work on DJAI (product name Sonobolt) done. These rules were kept as notes in an assistant's private memory on the owner's PC, which is not backed up. This page copies them into the repository so any session or machine has them. The detailed instruction history is in `docs/USER-REQUIREMENTS-LEDGER.md` and the live status is in `docs/CHECKLIST.md`; if this page and the ledger disagree, the ledger (the owner's own words, dated) wins.

Dates are the dates the owner stated the rule.

## 1. Record every instruction

Every instruction the owner gives in chat goes into `docs/USER-REQUIREMENTS-LEDGER.md` and `docs/CHECKLIST.md` straight away, as an organised checklist of where the work stands (4 and 5 Nov 2026; ledger DJAI-131).

- Record it in the same turn it arrives.
- Check status against the code rather than trusting stale text.

## 2. His ear outranks the critics

The critic gave 9.4 out of 10 to a mix in which the owner called one transition "horrible" (5 Nov 2026). The critic finds technical faults; it does not judge musical sense, and averaging hides one bad join.

- Do not lead with the score and do not treat "0 blocking" as quality. Report it as what the machine measured.
- His listening notes outrank every critic and every critic score. Each note becomes a check.
- The standards are meant to be raised: the engine must reason like a professional producer (ledger DJAI-146).
- The same lesson applies to design: speed scores do not make a design good.

## 3. Reasoning, not trial and error

Improve the engine through knowledge, reasoning and logic with a clear plan, not by trying variants until one scores well (ledger DJAI-153; plan in `docs/ENGINE-PLAN.md`).

## 4. Use parallel agents

Always use several agents when possible, each owning its own files (4 Nov 2026; ledger DJAI-083).

- When one task waits on something, look for independent work (reviews, data rebuilds, other fix areas) and start agents on it now instead of queueing it behind the blocker.
- Scripts and CI jobs are not agents. Say honestly how many agents are running.

## 5. Choose the cheapest capable model, always at high effort

For every subagent (5 Nov 2026): Haiku for simple tasks, Sonnet for routine ones, Opus only where it is needed. Always set effort to high, never medium or low. The aim is lower token use without lowering effort. Agents already running when the rule was given finished as they were.

- Opus: hard design, deep research, engine logic, ML and creative work.
- Sonnet: reviews with a clear brief, fixes from a list, tests, docs.
- Haiku: lookups and mechanical checks.

## 6. No human helpers; Canva is a trial

No other person works on DJAI. Claude does all design and development ("you will do everything. no one will help in this", 4 Nov 2026).

- Build brand and web assets as files in the repository (SVG, HTML, code).
- The owner's Canva account is only a trial. Nothing may depend on Canva, Figma or a hand-off to a designer.

## 7. Website standard

The first Sonobolt website was rejected as a generic AI-built site (rated below 1 out of 10: too simple, messy animation and contrast, not futuristic, like something asked of any AI agent "in 10 minutes"). Legal warnings on the homepage felt "extremely freaky" to him.

- The bar is Apple-level premium craft and copy, language like the top brands.
- No legal warnings on the homepage. Legal text lives in the terms, the FAQ and the sign-up tick boxes.
- Keep black and white, with real depth and craft.
- Have an independent critic compare the work with top brand sites before showing it to him.

## 8. Clean up rejected work at once

Once the owner rejects something, remove it from the project in the same turn (5 Nov 2026, standing rule). He asked why rejected websites were still there when they were about to reach `main`.

1. Tag the work under `archive/` so it stays recoverable.
2. Remove it from `main` and from open PRs, through a PR.
3. Close its PR and drop its branch.
4. Take it off any preview.

Permanent local deletion of files is the owner's: Claude's rules bar hard-deleting, so Claude prepares a command (for example `tools/local/clean_sonobolt.py`, which only lists unless run with `--go`) and he runs it. Do not wait for a handover document to do this.

## 9. Short updates

The owner is often on his phone. Keep updates short; send rendered mixes as MP3 with the critic's review (ledger DJAI-080).

## 10. Only music the customer has rights to

The service is for music the customer has the right to use this way (their own recordings, or music they licensed or commissioned); it does not clear rights (`docs/legal/TERMS.md`, clause 3.5). Customers' songs are not sent to third-party separation services such as MVSEP, because the owner does not hold commercial rights to them (ledger DJAI-110), and no audio is committed to Git.

## 11. Browser checks use Edge

When he asks for something to be checked in a browser, use Microsoft Edge (5 Nov 2026). His GitHub email shows failures only, so he wants the real picture checked.

- Check `list_connected_browsers` first; the Claude browser extension showed none connected on 5 Nov and computer use gives only read-only access to Edge.
- Do not report CI as fine from memory. Count passes and failures with `gh run list`, across all workflows, not only the required one.

## 12. Facts about the product and founder (already public in the repository)

- **Name:** the owner chose Sonobolt on 4 Nov 2026, accepting a medium risk that Sonos objects. DJAI is only the code name. Planned domains `.com` and `.ae`; the owner bought the domain through tasjeel.ae on 4 Nov 2026; no trademark is registered. The product should grow into all audio and production solutions, not only mixing. He does not want Arabic roots in names. Details: `docs/brand/SONOBOLT-CHECK.md`.
- **Founder:** DJ Zaino (Ahmad Al Zain), sole founder. Story: private parties without hiring a DJ or gear; long drives without passing phones around; later retail, bars, pubs and clubs on quiet nights; the DJ on stage still brings energy and reads the crowd. Do not invent biography; mark unverified facts for his approval. He will supply a press kit for the About page.
- **Pricing (5 Nov 2026):** AED 100 per hour flat (replacing US$50), maximum 8 hours per mix, always a single file, never segments, download link valid 24 hours. He wants people not to think twice before paying. About 99 per cent of first users are expected in the UAE.
- **Venue marketing** is held until he approaches venues, because venues need their own performance licences.

## Where these came from

The ten notes in the assistant's private memory folder for this project: `MEMORY.md` (index), `use-parallel-agents`, `no-human-helpers`, `product-name`, `website-standard`, `ledger-every-instruction`, `founder-and-pricing`, `critic-score-not-quality`, `agent-model-choice`, `clean-rejected-immediately` and `use-edge-browser`. Rules 3, 9 and 10 are not in those notes; they come from ledger entries DJAI-153, DJAI-080 and DJAI-110 and from the terms.
