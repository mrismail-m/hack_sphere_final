# Batch 1 — Creative Agencies & Studios: Scroll Motion & Tech Stack Analysis

Inspected live as of **2026-12-05** across:
1. `https://www.wearetheromans.com/`
2. `https://www.hatypo.studio/`
3. `https://www.thinkcompany.com/`
4. `https://duo-studio.co/`

---

## 1. The Romans (`https://www.wearetheromans.com/`)

### What scroll-driven and heavy motion components exist?

#### Takeaway
`wearetheromans.com` implements scroll-driven pinning, parallax shifts, vertical rises, and clip-path inset reveals using native CSS `@keyframes` bound to `animation-timeline: view()`, paired with a custom cursor module and intro-reveal state attributes.

#### Cited Findings
- [T1] Live CSS chunks define four core scroll-driven `@keyframes` primitives: `scroll-pin` (`translateY(-100svh)` to `0`), `scroll-rise` (`translateY(50svh)` to `0`), `scroll-inset` (`clip-path: inset(0 var(--gutter))` to `clip-path: inset(0)`), and `scroll-shift` (`translateY(calc(var(--parallax-amount) * -1))` to `translateY(var(--parallax-amount))`) (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] Live CSS binds `[data-scroll]`, `[data-scroll=inset]>:first-child`, and `[data-scroll=shift-first-child]>:first-child` to `animation-timing-function: linear; animation-fill-mode: both; animation-timeline: view()` inside `@media (prefers-reduced-motion: no-preference)` and `@supports (animation-timeline: view()) and (z-index: sibling-index())` (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] Live CSS defines named view timelines for hero containers: `.hero-module-scss-module__5KU1KW__container` (`view-timeline-name: --home-hero-scroll; view-timeline-axis: block; height: 200svh` at `min-width: 768px`) with a `stickyContainer`, and `.hero-module-scss-module__Rj_lMG__container` (`view-timeline-name: --case-study-hero-scroll; view-timeline-axis: block`) (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] Live CSS and HTML include a custom cursor system (`cursor-module-scss-module__KHREJW__container` with `reset-opacity`, `reset-translate`, `reset-italic` `skewX(var(--skew-deg))`) and hover/reveal attributes (`data-hover-type`, `data-has-hover`, `data-can-play-intro`, `data-has-complete-intro-animation`, `data-is-in-view`, `data-can-reveal`, `data-animate-on-load`) (2026-12-05) — [The Romans](https://www.wearetheromans.com/).

#### Inferences
- Offloading parallax (`scroll-shift`), pinning (`scroll-pin`), and clip-path reveals (`scroll-inset`) to native CSS `animation-timeline: view()` keeps scroll-linked transforms on the compositor thread without GSAP ScrollTrigger overhead.

#### Gaps
- Exact `animation-range` values on each `data-scroll` variant and custom cursor pointer-tracking physics were inside minified Turbopack JS/CSS chunks not dumped in full.
- Fallback behavior in browsers without `z-index: sibling-index()` or `animation-timeline: view()` was not tested in a live browser.

---

### What tech stack / animation libraries are detectable?

#### Takeaway
The site runs on **Next.js (Turbopack)** hosted on **Vercel**, backed by **Storyblok** CMS, using **Lenis** for smooth scrolling, **native CSS Scroll-Driven Animations** (`view()`), and `IntersectionObserver` — with no GSAP or Framer Motion detected.

#### Cited Findings
- [T1] HTTP response headers show `server: Vercel` and `x-vercel-id`, while HTML and scripts use `/_next/static/chunks/` (Turbopack), `_buildManifest.js`, `_ssgManifest.js`, `data-next-head`, `data-next-font`, and `data-nimg` (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] HTML references `storyblok` for headless content delivery (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] JS and CSS chunks include `Lenis` (`new Lenis`, `.lenis.lenis-stopped{overflow:hidden}`, `data-lenis-prevent`) and `IntersectionObserver`, while scans for `gsap`, `ScrollTrigger`, `framer-motion`, and `SplitText` returned zero matches (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T2] Awwwards lists `wearetheromans.com` (designed by Neutral Studio) as an Honorable Mention (2026-12-05) — [Awwwards](https://www.awwwards.com/).

#### Inferences
- This architecture represents a lightweight, modern alternative to GSAP-heavy agency stacks: React/Next.js + Lenis + CSS View Timelines.

#### Gaps
- Exact `Lenis` constructor options (`lerp`, `duration`, `wheelMultiplier`) were not extracted from the minified Next.js chunk.

---

### How is each notable motion/scroll component structured for design-system reuse?

#### Takeaway
Motion primitives are structured as declarative `data-scroll` attributes paired with CSS custom properties (`--gutter`, `--parallax-amount`, `--parallax-amount-small`) and SCSS module view timelines.

#### Cited Findings
- [T1] `[data-scroll="pin"]` computes stacking order dynamically via `z-index: calc(-1 * sibling-index())` and translates `Y` from `-100svh` to `0` over the view timeline (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] `[data-scroll="shift-first-child"]` wraps media components (e.g., `<div data-scroll="shift-first-child" style={{"--parallax-amount": "var(--parallax-amount-small)"}}><Image ... /></div>`) so the inner asset shifts vertically without shifting its outer layout box (2026-12-05) — [The Romans](https://www.wearetheromans.com/).
- [T1] All scroll-driven rules are gated behind `@media (prefers-reduced-motion: no-preference)` and `@supports (animation-timeline: view()) and (z-index: sibling-index())` (2026-12-05) — [The Romans](https://www.wearetheromans.com/).

#### Inferences
- Exposing `--parallax-amount` as an inline CSS variable per instance makes the `shift-first-child` wrapper directly reusable across hero, grid, and office-card components in a design system.

#### Gaps
- Exact pixel/`svh` values of `--parallax-amount-small` and `--gutter` tokens were not extracted from the root CSS variables.

---

### What is inaccessible?

#### Takeaway
Static HTML and chunk inspection exposed CSS keyframes, data attributes, and library signatures, but runtime Lenis parameters and visual rendering across browsers could not be directly observed.

#### Cited Findings
- [T1] HTTP fetch returned `200 OK` for HTML (122,767 bytes) and all Next.js JS/CSS chunks without Cloudflare or bot blocks (2026-12-05) — [The Romans](https://www.wearetheromans.com/).

#### Inferences
- No anti-bot barrier blocked inspection; remaining unknowns are solely due to JS minification and lack of headless browser execution.

#### Gaps
- Live computed styles, frame rates, and non-Chromium fallback behavior remain unverified.

---

## 2. Hatypo Studio (`https://www.hatypo.studio/`)

### What scroll-driven and heavy motion components exist?

#### Takeaway
`hatypo.studio` is the most motion-dense site in this batch, featuring a 3D scroll-and-cursor-driven radial card gallery, a 16×12 pixelated grid scroll transition, floating mouse-follow service previews, an expanding award showcase, full/half-viewport section overlaps, and a scroll-velocity-reactive marquee.

#### Cited Findings
- [T1] **3D Radial-to-Stack Interactive Gallery**: Four scrubbed `ScrollTrigger` instances (`top center` → `55% center`, `55%` → `65%`, `65%` → `75%`, `75%` → `bottom center`) transition cards from off-screen horizontal offsets into a center stack and then into a circular ring (`S.radius * Math.cos/sin(angle)`, `rotateZ: 67`, `y: "-60vh"`). On desktop (`width >= 1000`) during active scroll progress (`0.001 < d < 0.999`), `mousemove` tilts `.gallery-container` (`rotateX/Y` ±15°, `rotation` ±5°) and repels nearby cards (`rotationY: 180*falloff`, `scale: 1+0.3*falloff`) via a `requestAnimationFrame` lerp loop, paired with `SplitText` (`type: "lines", mask: "lines"`) (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] **Pixelated Grid Scroll Transition (`.grid-transition`)**: Generates 192 `.grid-transition-item` cells (`16` columns × `12` rows), shuffles them (`Math.random() + n/len`), and scrubs `opacity: 0 → 1` with `stagger: { amount: 1.3, grid: [cols, rows], axis: "y" }`, `ease: "power2.out"`, `start: "top center"`, `end: "bottom center"` (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] **Interactive Service List (`.service-item`)**: Hovering plays a `SplitText` (`chars, words`) vertical swap (`yPercent: -100`, `stagger: { amount: 0.15 }`, `0.3s`, `power2.out`) and pops `.service-item-img` (`scale: 0 → 1`, random stagger), while `mousemove` drives `gsap.quickTo` (`duration: 0.8`, `power2.out`, ±32px range) on the floating preview (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] **Award Block (`.award-block`)**: Expands `.award-wrapper` from `21.875em × 21.875em` to `100% × 100%` (`start: "top top"`, `end: "30% top"`, `scrub: true`), reveals `SplitText` chars, slides `.is-top` / `.is-bottom` award items in opposite Y directions, and scales `.award-heading` to `0.667` (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] **Section Overlap Curtains**: `[data-overlap-full]`, `[data-overlap-half]`, `[data-overlap-next]`, `[data-overlap-previous]`, and `[data-overlap-footer]` (desktop `min-width: 992px` via `gsap.matchMedia()`) inject `.dark-section-overlay` or `.g_section-overlay`, scrub `y` (`100vh`, `50vh`, or `±25vh`) with `rotate: 0.001`, and swap `zIndex` (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] **Velocity-Reactive Marquee (`[tr-marquee-element='component']`)**: Infinite `xPercent`/`yPercent` loop (`repeat: -1`, `ease: "none"`) whose `timeScale` reverses with scroll direction and accelerates with `ScrollTrigger.getVelocity() * 0.006` (clamped `-20` to `20`), pausing smoothly on hover/click (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).

#### Inferences
- Using `rotate: 0.001` on scrubbed `y` overlap sections is a deliberate GPU layer-promotion trick to prevent subpixel jitter during scroll-linked curtain transitions.

#### Gaps
- Specific Webflow native IX2 interactions inside `webflow.a0aa6ca1.b0113a322562eced.js` and Barba page-transition hooks in the earlier portion of `index.js` were not inspected line-by-line.

---

### What tech stack / animation libraries are detectable?

#### Takeaway
`hatypo.studio` is built on **Webflow** behind **Cloudflare**, loading **GSAP 3.15.0** (full plugin suite including `ScrollTrigger`, `SplitText`, `Flip`, `CustomEase`, `Draggable`, `MorphSVG`, `DrawSVG`, `Physics2D`), **Lenis** (`1.3.23` / `1.3.18`), **Barba.js** (`@barba/core`), **Swiper v12**, **Finsweet Attributes v2**, and **jQuery 3.5.1**, orchestrated by a custom script on Cloudflare Pages.

#### Cited Findings
- [T1] HTML includes `<meta content="Webflow" name="generator"/>`, Cloudflare headers (`server: cloudflare`, `cf-ray`), and `webflow.a0aa6ca1.b0113a322562eced.js` (2026-12-05) — [Hatypo Studio](https://www.hatypo.studio/).
- [T1] HTML loads GSAP `3.15.0` from `cdn.prod.website-files.com/gsap/3.15.0/` (`gsap.min.js`, `Flip.min.js`, `ScrollTrigger.min.js`, `SplitText.min.js`, `InertiaPlugin.min.js`, `Draggable.min.js`, `DrawSVGPlugin.min.js`, `MorphSVGPlugin.min.js`, `MotionPathPlugin.min.js`, `Observer.min.js`, `Physics2DPlugin.min.js`, `PhysicsPropsPlugin.min.js`, `ScrambleTextPlugin.min.js`, `CustomEase.min.js`, `TextPlugin.min.js`, `ScrollToPlugin.min.js`) (2026-12-05) — [Hatypo Studio](https://www.hatypo.studio/).
- [T1] HTML loads `@finsweet/attributes@2`, `swiper@12`, `lenis@1.3.23`, `@barba/core`, and `https://hatypo-revamp.pages.dev/index.js` (47,885 bytes), plus a leftover `http://localhost:3000/script.js` tag (2026-12-05) — [Hatypo Studio](https://www.hatypo.studio/).
- [T1] `hatypo-revamp.pages.dev/index.js` registers four named `CustomEase` curves: `primary-ease` (`0.62, 0.05, 0.01, 0.99`), `primary-ease-out` (`0.17, 0.84, 0.44, 1`), `smooth` (`0.15, 0.9, 0.34, 0.95`), and `custom` (`0.76, 0, 0.24, 1`) (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).

#### Inferences
- The studio uses Webflow for CMS and layout authoring while maintaining an externalized, versioned GSAP/Lenis/Barba animation engine on Cloudflare Pages (`hatypo-revamp.pages.dev`).

#### Gaps
- None on the primary library stack; all scripts and the custom bundle were directly readable.

---

### How is each notable motion/scroll component structured for design-system reuse?

#### Takeaway
Components are decoupled from Webflow classes via `data-*` and `tr-marquee-*` attribute contracts, making the overlap curtains, velocity marquee, counters, and pixel grid portable across projects.

#### Cited Findings
- [T1] Overlap sections require only `[data-overlap-full]`, `[data-overlap-half]`, `[data-overlap-next]`, `[data-overlap-previous]`, or `[data-overlap-footer]` on a section; the script automatically injects `.dark-section-overlay` / `.g_section-overlay` into the adjacent sibling and binds `ScrollTrigger` inside `gsap.matchMedia().add("(min-width: 992px)", ...)` (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] The marquee component reads `tr-marquee-element='component'`, `'panel'`, `'triggerhover'`, `'triggerclick'`, and boolean/numeric attributes `tr-marquee-speed`, `tr-marquee-vertical`, `tr-marquee-reverse`, `tr-marquee-scrolldirection`, and `tr-marquee-scrollscrub` (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).
- [T1] A developer grid overlay toggle is bound to `Shift + G` (`.grid-guide`) (2026-12-05) — [Hatypo Custom Script](https://hatypo-revamp.pages.dev/index.js).

#### Inferences
- Adopting attribute-driven contracts (`data-overlap-*`, `tr-marquee-*`, `data-split-lines`, `data-counter`) allows designers to compose complex scroll choreography directly in HTML/Webflow without touching JS.

#### Gaps
- Exact `data-aos` and `data-counter` helper implementations (functions `mt`, `vt`, `ft`, etc. in `index.js`) were not individually printed.

---

### What is inaccessible?

#### Takeaway
No bot blocks were encountered on `hatypo.studio` or its Cloudflare Pages script; only a stray `localhost:3000/script.js` reference is unreachable.

#### Cited Findings
- [T1] Both `https://www.hatypo.studio/` (927,668 bytes) and `https://hatypo-revamp.pages.dev/index.js` (47,885 bytes) returned HTTP `200` (2026-12-05) — [Hatypo Studio](https://www.hatypo.studio/).

#### Inferences
- None.

#### Gaps
- `http://localhost:3000/script.js` (dev-server artifact left in HTML) is not publicly accessible.

---

## 3. Think Company (`https://www.thinkcompany.com/`)

### What scroll-driven and heavy motion components exist?

#### Takeaway
`thinkcompany.com` pairs **Unicorn Studio** WebGL shader backgrounds with **Taxi.js** SPA page transitions, **Lenis** smooth scrolling, **GSAP ScrollTrigger** reveals, and `position: sticky` layouts.

#### Cited Findings
- [T1] HTML embeds Unicorn Studio WebGL scenes via `data-unicorn-background`, `data-us-fps`, `data-us-scale`, `data-us-dpi`, `data-us-playback`, `data-us-fixed`, `data-us-project-src`, and `data-us-skip-mobile` (2026-12-05) — [Think Company](https://www.thinkcompany.com/).
- [T1] HTML and Astro JS implement a declarative reveal system (`data-reveal`, `data-reveal-item`, `data-reveal-effect`, `data-reveal-from`, `data-reveal-from-opacity`, `data-reveal-on`, `data-reveal-trigger`, `data-animation-config`, `data-animation-bounds`) backed by GSAP `ScrollTrigger` (`/_astro/ScrollTrigger.DDi3XPDo.js`, 112,811 bytes) (2026-12-05) — [Think Company](https://www.thinkcompany.com/).
- [T1] Navigation uses Taxi.js (`data-taxi`, `data-taxi-view`) to fetch same-origin pages with `X-Requested-With: Taxi` and swap views without full-page reloads (2026-12-05) — [Think Company Astro Bundle](https://www.thinkcompany.com/_astro/Root.astro_astro_type_script_index_0_lang.D0N1E2DR.js).
- [T1] CSS bundle (`Default.Xx3OH66D.css`) uses `position: sticky`, `cubic-bezier` easing, and `data-frosted-button` styling, while `shared.NdkX_Nyr.js` provides a `(min-width: 980px)` breakpoint watcher, `prefers-reduced-motion: reduce` check, `IntersectionObserver` (`rootMargin: 200px 0px`), and cosine-interpolated deterministic noise (2026-12-05) — [Think Company Shared JS](https://www.thinkcompany.com/_astro/shared.NdkX_Nyr.js).

#### Inferences
- Using Unicorn Studio with `data-us-skip-mobile` and explicit FPS/DPR controls lets the site deliver GPU shader ambiance on desktop while protecting mobile battery and frame budgets.

#### Gaps
- The Unicorn Studio JSON scene payloads (`data-us-project-src`) and specific `ScrollTrigger` timelines inside `mixtape-detail-hero.BhixKvxD.js` were not fetched.

---

### What tech stack / animation libraries are detectable?

#### Takeaway
Built on **Astro v7.1.3** hosted on **Vercel** with **Sanity** CMS, using **Lenis v1.3.23**, **GSAP + ScrollTrigger**, **Taxi.js** (`@unseenco/taxi`), and **Unicorn Studio** WebGL.

#### Cited Findings
- [T1] HTML contains `<meta name="generator" content="Astro v7.1.3">`, `server: Vercel`, `x-vercel-id`, `sanity` references, and `/_astro/` module chunks (2026-12-05) — [Think Company](https://www.thinkcompany.com/).
- [T1] `/_astro/smooth-scroll.DQHa4WFG.js` bundles Lenis version `1.3.23`, and `/_astro/ScrollTrigger.DDi3XPDo.js` bundles GSAP + `ScrollTrigger` (2026-12-05) — [Think Company Smooth Scroll](https://www.thinkcompany.com/_astro/smooth-scroll.DQHa4WFG.js).
- [T1] `/_astro/Root.astro_astro_type_script_index_0_lang.D0N1E2DR.js` bundles Taxi.js (`Taxi encountered a non 2xx HTTP status code`) and `AccessibleNavs` keyboard/ARIA management (`aria-manager.oGCjm1Lq.js`) (2026-12-05) — [Think Company Astro Bundle](https://www.thinkcompany.com/_astro/Root.astro_astro_type_script_index_0_lang.D0N1E2DR.js).

#### Inferences
- Older third-party search summaries describing Think Company as WordPress/legacy-only are outdated following their 2026 brand and site relaunch on Astro v7.1.3 + Sanity.

#### Gaps
- Exact Taxi transition classes (`chooseTransition`) were not extracted in full.

---

### How is each notable motion/scroll component structured for design-system reuse?

#### Takeaway
Motion and WebGL behaviors are parameterized via `data-*` attributes (`data-reveal-*`, `data-animation-config` JSON, `data-us-*`) with built-in accessibility guards (`aria-manager`, `prefers-reduced-motion`).

#### Cited Findings
- [T1] `shared.NdkX_Nyr.js` parses `element.dataset.animationConfig` as JSON merged onto component defaults and resolves `element.dataset.animationBounds` via `closest()` or `querySelector()` (2026-12-05) — [Think Company Shared JS](https://www.thinkcompany.com/_astro/shared.NdkX_Nyr.js).
- [T1] `AccessibleNavs` manages `aria-expanded`, `aria-hidden`, focus trapping/disabling (`disableTabbable()`), and arrow/Escape keyboard navigation alongside CSS opacity transitions (`focusWithTransition`) (2026-12-05) — [Think Company Astro Bundle](https://www.thinkcompany.com/_astro/Root.astro_astro_type_script_index_0_lang.D0N1E2DR.js).

#### Inferences
- Combining `data-animation-config` JSON overrides with `data-animation-bounds` makes reveal primitives configurable per Astro/CMS block without writing per-page JS.

#### Gaps
- Default property schemas accepted by `data-reveal-effect` and `data-animation-config` were not fully enumerated.

---

### What is inaccessible?

#### Takeaway
All HTML, Astro JS chunks, and CSS returned `200 OK`; only the external WebGL shader scene files and full `ScrollTrigger` timeline bodies remain uninspected.

#### Cited Findings
- [T1] `https://www.thinkcompany.com/` (67,475 bytes) and its `/_astro/` assets returned HTTP `200` without bot protection (2026-12-05) — [Think Company](https://www.thinkcompany.com/).

#### Inferences
- None.

#### Gaps
- Live WebGL canvas output (`UnicornStudio`) and `mixtape-detail-hero` scroll choreography cannot be observed from static HTML/JS alone.

---

## 4. Duo Studio (`https://duo-studio.co/`)

### What scroll-driven and heavy motion components exist?

#### Takeaway
`duo-studio.co` features a stateful page-loader gate (`data-page-gate`), kinetic hero word/character roll typography (`data-hero-word`), 3D `SplitText` line reveals, SVG path scroll reveals, sticky/parallax layouts, and a footer-triggered theme/state toggle.

#### Cited Findings
- [T1] **Page Gate Loader (`data-page-gate`)**: Coordinates `playsHomeLoader()` and `isInstantFirstView()` with Zustand (`usePageStore.getState().pagePlay()` / `pageEnter()`), fading `main, footer` from `opacity: 0` to `1` before removing `data-page-gate` (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] **Kinetic Hero Typography (`data-hero-word`)**: Wraps words in `.rollBox` → `.track` / `.trackStack` → `.word[data-hero-word]` → `.wordInk` → `.char` spans, exposing `motionIn` and `onHover` imperative handles triggered via `ScrollTrigger.create({ start: "top+=${calcThreshold()}% bottom", once: true })` (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] **3D Line SplitText (`lines__3d`)**: Waits for `isFontReady()`, splits text with `SplitText` + `useResplitOnResize`, sets `{ yPercent: 105, rotationX: -90, rotationY: -30 }`, and animates lines into view on scroll (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] **Masked Char SplitText (`mask-char__left`)**: Uses `useGSAP` + `SplitText` (`type: "chars", charsClass: "char"`) with `will-change-transform` (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] **SVG Path Reveal & Footer State ScrollTrigger**: Animates SVG `<path>` elements from `y: 256.45` to `0` (`start: "top 85%", once: true, stagger: 0.05`) guarded by `prefers-reduced-motion: reduce`; a separate `ScrollTrigger` on the footer (`start: "top bottom", end: "bottom top"`) toggles state between `"footer"` and `"page"` (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] CSS and JS chunks also include `position: sticky` (2 CSS chunks), `marquee`, and `parallax` patterns (2026-12-05) — [Duo Studio](https://duo-studio.co/).

#### Inferences
- Waiting for `isFontReady()` and pairing `SplitText` with a `useResplitOnResize` hook prevents line-break/glyph-metric bugs common in responsive kinetic typography.

#### Gaps
- Exact `v.DURATION` / `v.EASE` token values and the internal implementation of the `marquee` and `parallax` components were not extracted from the 21 minified chunks.

---

### What tech stack / animation libraries are detectable?

#### Takeaway
Built on **Next.js (Turbopack)** hosted on **Vercel** with **Sanity** (`SanityLive`), using **GSAP + ScrollTrigger + SplitText v3.15.0** (`useGSAP`), **Lenis**, **Zustand** (`usePageStore`), and CSS Modules.

#### Cited Findings
- [T1] HTTP headers show `server: Vercel` and `x-powered-by: Next.js`, with immutable Turbopack chunks under `/_next/static/immutable/chunks/` (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] JS chunks bundle `gsap`, `ScrollTrigger`, `SplitText` (`version="3.15.0"`), `@gsap/react` (`useGSAP`), `Lenis` (`new Lenis`, `data-lenis-prevent`), `SanityLive`, and `usePageStore` (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T2] Duo Studio has earned 3x Awwwards and 2x CSS Design Awards recognitions as listed on their site and Awwwards (2026-12-05) — [Duo Studio](https://duo-studio.co/).

#### Inferences
- Pairing `useGSAP` with Next.js App Router + `SanityLive` provides clean React lifecycle cleanup (`e?.kill()`, `textRevert?.()`) during client-side route transitions.

#### Gaps
- Exact `Lenis` configuration parameters and whether any WebGL canvas exists on inner case-study pages were not checked.

---

### How is each notable motion/scroll component structured for design-system reuse?

#### Takeaway
Motion components are encapsulated as reusable React hooks/primitives (`useGSAP`, `useResplitOnResize`, `isFontReady()`, `calcThreshold()`, `rollBox` text-roll wrappers) with centralized duration/ease tokens and `prefers-reduced-motion` checks.

#### Cited Findings
- [T1] Scroll triggers compute dynamic thresholds via `calcThreshold({ element })` (`start: "top+=${threshold}% bottom", once: true`) and skip creating a `ScrollTrigger` if `element.getBoundingClientRect().top < window.innerHeight` (animating immediately instead) (2026-12-05) — [Duo Studio](https://duo-studio.co/).
- [T1] Section-spy navigation uses a `ScrollTrigger.create` per block (`start: () => "top " + (offset + 1)`, `end: () => "bottom " + (offset + 1)`, `invalidateOnRefresh: true`) calling `onActive` on `onEnter` and `onEnterBack` (2026-12-05) — [Duo Studio](https://duo-studio.co/).

#### Inferences
- Checking `getBoundingClientRect().top < window.innerHeight` before registering `ScrollTrigger` avoids missed reveals on above-the-fold elements after client-side navigation.

#### Gaps
- Exact `calcThreshold` formula was not extracted from the minified chunk.

---

### What is inaccessible?

#### Takeaway
All HTML, CSS, and JS chunks returned `200 OK`; only runtime visual timing and inner case-study pages were not inspected.

#### Cited Findings
- [T1] `https://duo-studio.co/` (252,262 bytes) and all `/_next/static/immutable/chunks/` assets returned HTTP `200` (2026-12-05) — [Duo Studio](https://duo-studio.co/).

#### Inferences
- None.

#### Gaps
- Inner `/work/*` case-study pages and live browser rendering were not inspected.
