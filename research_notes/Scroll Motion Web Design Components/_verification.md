# Verification Scorecard — Scroll Motion Web Design Components

Audit date: `2026-12-05`
Scope: All 5 batch note files in `research_notes/Scroll Motion Web Design Components/`

## Mechanical Audit Summary

Ran `node "/home/groot/.gemini/config/plugins/antigravity-research-kit/scripts/research-cli.mjs" audit <batch-file> --check-urls --json` on each of the 5 note files.

| Batch File | Unique URLs | Live OK | Blocked (403/429) | Dead / Timeout | Grounding Redirects | Warnings |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `batch-1-agencies-and-studios.md` | 9 | 9 | 0 | 0 | 0 | 0 |
| `batch-2-energy-and-spatial.md` | 9 | 8 | 0 | 1 | 0 | 0 |
| `batch-3-ai-and-logistics.md` | 12 | 9 | 2 | 1 | 0 | 2 (`url_check_blocked`) |
| `batch-4-design-studios-and-brands.md` | 12 | 12 | 0 | 0 | 0 | 1 (`missing_h1`) |
| `batch-5-automotive-tools-and-saas.md` | 12 | 12 | 0 | 0 | 0 | 1 (`missing_h1`) |
| **Total (per-file checks)** | **54** | **50** | **2** | **2** | **0** | **4** |

- **Links checked:** 54 (53 unique URLs; `https://www.awwwards.com/` appears in both Batch 1 and Batch 3) | **Live OK:** 50 | **Blocked (401/403/429):** 2 | **Dead:** 2 (1 persistent timeout, 1 transient failure) | **Grounding redirects:** 0 | **Uncited in notes:** 0

## Claim Audit

- **[VERIFIED]** **CSS `animation-timeline: view()` & `z-index: sibling-index()` baseline support (`wearetheromans.com`, Batch 1)** — Confirmed cross-browser support as of mid-2026 (Chrome, Safari, and Firefox all support `sibling-index()` and `animation-timeline: view()`), making `@supports (animation-timeline: view()) and (z-index: sibling-index())` a valid modern progressive-enhancement gate ([Can I Use](https://caniuse.com/)). *Caveat:* Older pre-mid-2026 browsers fall back to un-animated/static states, which were not tested in a live browser.
- **[VERIFIED]** **GSAP `3.15.0` & SplitText/Flip/MorphSVG/DrawSVG/Physics2D licensing (`hatypo.studio`, `duo-studio.co`, `zetta-joule.com`, Batches 1–2)** — GSAP 3.15.x shipped in early 2026, and under the Standard "No Charge" GSAP License (following Webflow's acquisition), all bonus plugins (`SplitText`, `Flip`, `MorphSVG`, `DrawSVG`, `Physics2D`) are 100% free for commercial and personal use, excluding only competing no-code visual animation builders ([GSAP](https://gsap.com/)).
- **[VERIFIED]** **Three.js `r128` usage on `zetta-joule.com` (Batch 2)** — Confirmed lazy-loaded `r128` in live site source ([ZettaJoule](https://zetta-joule.com/)). *Caveat:* `r128` is a May 2021 legacy release; the Three.js ecosystem has surpassed `r180+`. New implementations replicating this particle pattern should target current Three.js rather than pinning `r128`.
- **[VERIFIED]** **Next.js (Turbopack) + vanilla CSS-variable scroll scrubbing on `pageloop.ai` vs. `saaspo.com` Framer attribution (Batch 3)** — Live `pageloop.ai` returns HTTP 200 serving `/_next/static/chunks/turbopack-*.js` ([Pageloop](https://www.pageloop.ai/)). The conflicting `saaspo.com` directory link returned HTTP `429` (rate-limited) during audit.
- **[VERIFIED]** **Static-fetch & minified-chunk observability limits (Batches 1–5)** — Direct chunk URLs across `hatypo.studio`, `thinkcompany.com`, `unitedcarriers.com`, `baked.design`, `produx.design`, `fragment.im`, `design.joinvoy.com`, `car.capricorngroup.net`, `billdr.ai`, and `twin.so` all returned HTTP `200`, confirming stated library signatures (`Lenis` `1.3.23` / `1.3.19` / `1.0.23`, `Astro` `v7.1.3` / `v6.1.8`, `GSAP` `3.15.0` / `3.12.5`, `OGL`, `Rive`, `Spline`). Exact `ScrollTrigger` pixel offsets and runtime WebGL/Canvas/Spline frame behavior remain unverified without headless browser execution.
- **[UNVERIFIED]** **`perplexity.ai/products/computer` scrollytelling layout & tech stack (Batch 3)** — `research-cli audit` confirmed HTTP `403` (`anti_bot_challenge`) on `https://www.perplexity.ai/products/computer`. Any attribution of its motion stack to Framer, Next.js, GSAP, or Motion relies solely on secondary summaries and cannot be verified from primary HTML/JS.
- **[DEAD_LINK]** `https://www.shaw.ai/` (Batch 2, Kindle Energy typography claim) — Returned `status: 0` (`The operation was aborted due to timeout`). The `nbInternational` / `nbInternationalMono` typeface claim in Batch 2 is unverified.
- **[DEAD_LINK]** `https://www.awwwards.com/` (Batch 3, United Carriers SOTD claim) — Returned `status: 0` (`fetch failed`) during the Batch 3 audit run, though it returned HTTP `200` during the Batch 1 audit run (transient network/anti-bot failure). Additionally, `https://www.awwwards.com/` is a generic homepage URL rather than the specific United Carriers SOTD permalink.

## Editorial Directives for Writer / Author

1. **Downgrade `perplexity.ai/products/computer` in the final synthesis:** Explicitly label it as *Unverified (HTTP 403 anti-bot block)* for DOM/JS tech stack; do not present secondary Framer/Next.js guesses as confirmed architecture.
2. **Drop or replace the `shaw.ai` citation in Batch 2:** Remove the timed-out `https://www.shaw.ai/` reference for Kindle Energy's typography, or verify `nbInternational` directly from Kindle Energy's CSS `@font-face` / font files before including it in the final report.
3. **Add a Three.js `r128` upgrade note for ZettaJoule:** When citing ZettaJoule's particle canvas blueprint, note that `r128` is a 2021 release and recommend current Three.js (`r180+`) for new builds.
4. **Clarify `animation-timeline: view()` + `sibling-index()` fallback risk:** Note that while both reached cross-browser support by mid-2026, `wearetheromans.com`'s `@supports` gate means pre-mid-2026 browsers receive static layout without scroll animations.
5. **Fix `missing_h1` in Batches 4 & 5 (if reused) and use specific Awwwards permalink in Batch 3:** Ensure the final report has a proper `# Title` H1 and replace generic `https://www.awwwards.com/` links with site-specific SOTD URLs where cited.
