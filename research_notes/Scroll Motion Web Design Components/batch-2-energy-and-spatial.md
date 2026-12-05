# Batch 2 — Energy, Spatial & Editorial Report

Inspection date: `2026-12-05`. Covers `zetta-joule.com`, `kindle-energy.com`, `airform.space`, and `contralabs.com/creative-intelligence-report-2026`.

---

## ZettaJoule (`zetta-joule.com`) — Scroll-Driven & Heavy Motion Components

### Takeaway
ZettaJoule pairs a 140-frame scroll-scrubbed 2D canvas reactor explosion with Three.js particle fields, pinned desktop section transitions, dual-axis image parallax, and accessible SplitText typography.

### Cited Findings
- [T1] **140-frame scroll-scrubbed Reactor Canvas (`#sequence-canvas`)**: Inline Webflow script loads 140 `.webp` Redshift renders (`ZettaJoule_Exploded-Redshift_Reactor_Expand_3000.webp` to `3139.webp` from `zetta-joule.b-cdn.net`) and scrubs `sequence.frame` via GSAP `ScrollTrigger` triggered on `.reactor_component` / `.reactor_illustration`, rendering to a `devicePixelRatio`-scaled `<canvas>` (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **Three.js WebGL Particle Canvases (`#particles-canvas-container`, `#particles-footer-canvas`)**: Uses `THREE.PerspectiveCamera(50, 1, 0.1, 1000)` at `z = 20` and `THREE.WebGLRenderer({ antialias: true, alpha: true })` capped at `Math.min(window.devicePixelRatio, 2)` to render 3 horizontal particle rows (`dotsPerLine`: 35 desktop, 18 mobile; `rowSpacing: 0.75`), with static `[particles-fallback]` image fallbacks if WebGL fails (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **Sticky Section Overlap (`[data-animation-sticky="component"]`)**: Pins `sections[0]` while `sections[1]` (`zIndex: 5`) scrolls over it on viewports `>= 992px` (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **Global & Carousel Image Parallax**: `[data-image-parallax]` applies vertical `yPercent` scrubbing (`scrub: true`), while `.swiper.is-home-sector` combines vertical `yPercent: -6 -> 6` ScrollTrigger parallax with horizontal `xPercent: -progress * 8` GSAP tweening on slide drag (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **Accessible SplitText & Reduced-Motion Support**: Clones text into `.sr-only` spans with `aria-hidden="true"` on the animated target, supports Japanese word segmentation via `Intl.Segmenter('ja', { granularity: 'word' })`, and bypasses `.page-loader` when `prefers-reduced-motion: reduce` is active (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T2] **Awarded Awwwards SOTD**: Recognized on `2026-05-30` (score `7.25/10`) for 3D reactor schematics, "Joules energy 3D", and fullscreen motion (2026-05-30) — [Awwwards](https://www.awwwards.com/sites/zettajoule); [Zypsy Case Study](https://www.zypsy.com/work/zettajoule) (2026-07-17)

### Inferences
- Pre-rendering the exploded reactor in Redshift/Blender as a 140-frame WebP sequence avoids heavy runtime PBR/GLTF shader compilation while preserving 60fps scroll scrubbing.

### Gaps
- Exact `ScrollTrigger` `start`/`end` offsets for `#sequence-canvas` and `.section_transition` background-color interpolation were truncated in the script inspection log.

---

## ZettaJoule (`zetta-joule.com`) — Tech Stack & Component Architecture

### Takeaway
Built on Webflow with GSAP 3.15.0 (`ScrollTrigger`, `Flip`, `SplitText`, `ScrollToPlugin`), Lenis 1.0.23 smooth scroll, lazy-loaded Three.js r128, and Swiper 8.

### Cited Findings
- [T1] **Platform & CSS**: Webflow (`webflow.007027fc.2830831aa4651a95.js`, `zettajoule.webflow.shared.f0438cee2.min.css`) with jQuery 3.5.1 (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **Animation & Smooth Scroll**: GSAP `3.15.0` (`gsap.min.js`, `Flip.min.js`, `ScrollTrigger.min.js`, `SplitText.min.js`, `ScrollToPlugin.min.js`) paired with Lenis `1.0.23` (`lerp: 0.12`, `wheelMultiplier: 0.6`, `smoothTouch: false`), synced via `lenis.on('scroll', ScrollTrigger.update)`, `gsap.ticker.add((time) => lenis.raf(time * 1000))`, and `gsap.ticker.lagSmoothing(0)` (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **3D & Carousels**: Three.js `r128` lazy-loaded via singleton `window.loadThreeJS()` promise; Swiper `8` for `.is-home-sector` and mobile-only (`<= 767px`) `.is-home-team` (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T1] **Reusable Component Blueprints**:
  - *Sticky Overlap*: `gsap.matchMedia().add("(min-width: 992px)")`, `ScrollTrigger.create({ trigger: topSection, start: "bottom bottom", endTrigger: bottomSection, end: "top top", pin: true, pinSpacing: false })`.
  - *Parallax Image*: `scale = parseFloat(attr) || 1.1`, `moveLimit = ((scale - 1) * 100) / 2`, `fromTo(el, { yPercent: -moveLimit }, { yPercent: moveLimit, ease: "none", scrollTrigger: { scrub: true } })`.
  - *Stagger List*: `start: "top 99%"`, `toggleActions: "play none none none"`, `y: "2rem" -> "0rem"` (`power3.out`, `1.3s`, `stagger: 0.1`) + `opacity: 0 -> 1` (`power2.out`) (2026-12-05) — [ZettaJoule](https://zetta-joule.com/)
- [T2] **Design Tooling**: Figma and Blender listed alongside Webflow (2026-05-30) — [Awwwards](https://www.awwwards.com/sites/zettajoule)

### Inferences
- Wrapping `window.lenis.start` with a Consent Pro modal guard (`__consentGuard`) and compensating scrollbar width via `--scrollbar-comp` is a reusable pattern for preventing layout shift when modals lock smooth scroll.

### Gaps
- None for core library versions and primary component triggers.

---

## Kindle Energy (`kindle-energy.com`) — Scroll-Driven Components & Tech Stack

### Takeaway
Kindle Energy runs a Next.js App Router frontend on Vercel (`kindle-energy.vercel.app`) with Payload-style media APIs and bundled GSAP (`ScrollTrigger`), Motion, Lottie, and Rive dependencies driving a 5-chapter industrial narrative.

### Cited Findings
- [T1] **Hosting & Framework**: Canonical URL resolves to `https://kindle-energy.vercel.app/`; serves Next.js App Router chunks under `/_next/static/chunks/app/(frontend)/page-*.js` and `layout-*.js` (2026-12-05) — [Kindle Energy](https://kindle-energy.com/)
- [T1] **Detected Motion & CMS Signatures**: Inspection of Next.js frontend chunks identified `gsap`, `ScrollTrigger`, `motion`, `lottie`, `rive`, and `payload` strings, alongside `/api/media/file/` asset routes (2026-12-05) — [Kindle Energy](https://kindle-energy.com/)
- [T1] **Page Structure**: Structured into five sequential capability chapters (`DEVELOP`, `CONSTRUCT`, `OPERATE`, `OPTIMIZE`, `INVEST`) paired with case-study links (`Magnolia`, `Mountain Peak`, `Big Cajun II`, `Wolf Summit`) and a `0%` progress indicator element in the initial HTML (2026-12-05) — [Kindle Energy](https://kindle-energy.com/)
- [T2] **Typography**: Uses `nbInternational` and `nbInternationalMono` typefaces (2026-12-05) — [Shaw.ai index](https://www.shaw.ai/) (surfaced via search summary; exact URL not directly fetched)

### Inferences
- The `0%` marker in static SSR output paired with `ScrollTrigger` and `rive`/`lottie` chunk signatures indicates a scroll-linked chapter progress counter and vector/state-machine animations across the five capability sections.

### Gaps
- **JS-compiled animation logic**: Because GSAP/Motion/Rive/Lottie timelines are bundled inside 17 minified Next.js webpack chunks, exact `ScrollTrigger` pin ranges, easing curves, and interactive canvas states are not visible in static HTML and require headless browser inspection.

---

## Airform (`airform.space`) — Scroll-Driven Components & Tech Stack

### Takeaway
Airform One is a Vite-bundled React/SPA product showcase featuring a 3-step scroll/drag hardware narrative, an interactive multi-attribute unit configurator, and Rive animation runtime integration.

### Cited Findings
- [T1] **Bundle & Runtime**: Served as a Vite SPA loading `/assets/index-CeKeXGJx.js` (`359,451` bytes), with `rive` detected in the main JS bundle and `three`, `canvas`, and `rive` keywords present in the 180 KB HTML document (2026-12-05) — [Airform](https://airform.space/)
- [T1] **Scroll/Drag Narrative**: Features a `Scroll or drag to view more` section followed by numbered chapters (`01 Architectural by design`, `02 Effortless install. Every time.`, `03 No refrigerants between devices.`) (2026-12-05) — [Airform](https://airform.space/)
- [T1] **Interactive Hardware Configurator (`Take a closer look.`)**: Provides unit toggles (`Indoor unit` / `Outdoor unit`), finish/material options (`Dark Blue`, `Panel`, `Wood`, `Plastic`), airflow cover options (`Wing Fin`, `Wave Mesh`), `Color Shape` (`Square`, `Round`), and 6 feature callouts (`Wing Panel`, `Ambient Lighting`, `Smart Sensor`, `Liquid Cooling`, `Silent Operation`, `Smart Control`), plus a tabbed `Technical Specs` switcher (2026-12-05) — [Airform](https://airform.space/)
- [T2] **Design Showcase**: Indexed on Landing.Gallery as a featured hardware landing page (2026-11-27) — [Landing.Gallery](https://www.landing.gallery/websites/airform-one)

### Inferences
- The configurator controls (`Wing Fin` / `Wave Mesh`, `Square` / `Round`, `Panel` / `Wood` / `Plastic`) likely drive Rive state-machine inputs or WebGL/canvas material swaps at runtime.

### Gaps
- **Minified SPA & Canvas State**: Exact string checks for `gsap`, `ScrollTrigger`, `lenis`, `THREE.`, `WebGLRenderer`, and `@react-three` returned no matches in `/assets/index-CeKeXGJx.js` (possibly tree-shaken, mangled, or dynamically imported). Visual layout, 3D/Rive canvas behavior, and scroll-drag physics require headless browser execution to verify.

---

## Contra Labs Creative Intelligence Report 2026 (`contralabs.com/creative-intelligence-report-2026`) — Scroll-Driven Components & Tech Stack

### Takeaway
Built in Framer with Lenis 1.3.19 smooth scrolling, the report embeds interactive, tabbed data visualizations inside a multi-world scrollytelling journey (clouds, mushroom landscapes, underwater worlds, and a library).

### Cited Findings
- [T1] **Platform & Smooth Scroll**: Generated by Framer (`<meta name="generator" content="Framer d96cbe8">`, `framerusercontent.com/sites/4mczKcLotdb6v4fL61MTSr/script_main.98-yYOME.mjs`) and loads `https://unpkg.com/lenis@1.3.19/dist/lenis.css`; HTML/bundle markers include `lenis`, `framer`, `three`, `rive`, and `pixi` (2026-12-05) — [Contra Labs](https://contralabs.com/creative-intelligence-report-2026)
- [T1] **Interactive Data Visualizations**: Static HTML exposes bubble charts (`Creative AI tools by post mindshare`), 25-tile treemaps (`Most-used creative AI tools`), bar charts (`Barriers to AI adoption`, `0%–80%`), and multi-tab chart switchers (`Barriers & Concerns` / `by Experience Level` / `Reasons for Slow Adoption`; `LLM` / `Image generation` / `Video generation` / `Audio / voice` / `Coding / App Builders` / `Native creative tools`) with `?` tooltips and `Download image` actions (2026-12-05) — [Contra Labs](https://contralabs.com/creative-intelligence-report-2026)
- [T2] **Scrollytelling Structure**: Case study confirms the Framer build sequences scroll-driven scene transitions through clouds, mushroom landscapes, underwater worlds, and a library, linking each environment transition to report charts and insights (2026) — [Alex Designed This](https://alexdesignedthis.com/work/contra-labs-creative-intelligence-report-2026)

### Inferences
- Combining Framer's native scroll transforms with Lenis `1.3.19` and embedded `pixi`/`three`/`rive` code overrides allows editorial teams to pair illustrated/WebGL world transitions with interactive React/Canvas chart components.

### Gaps
- **Framer Module Obfuscation**: Exact `useScroll`/`useTransform` breakpoints, WebGL/Pixi/Rive scene parameters, and whether charts render via SVG or Canvas inside `framerusercontent.com` `.mjs` bundles were not inspected in a live browser.
