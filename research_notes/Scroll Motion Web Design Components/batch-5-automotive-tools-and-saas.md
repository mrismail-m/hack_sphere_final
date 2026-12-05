## car.capricorngroup.net — Scroll-Driven & Heavy Motion Components

### Takeaway
`car.capricorngroup.net` uses pinned full-viewport (`h-screen` / `h-svh`) sticky sections, multi-layer parallax vertical translations (`-50vh` to `50vh`, `-33%` to `33%`), scrubbed background scaling (`1.5` to `1`), scroll-scrubbed video playback, and horizontal CSS scroll-snap carousels.

### Cited Findings
- [T1] The DOM uses sticky full-viewport wrappers (`sticky top-0 left-0 z-100 h-screen w-full`, `hero-titles ... sticky top-0 z-1 flex h-svh`, `car-bg-gradient sticky top-0 left-0 h-screen w-full`, and `md:sticky md:h-screen md:overflow-clip`) paired with a horizontal scroll-snap track (`flex ... snap-x snap-mandatory scroll-smooth overflow-auto overscroll-x-contain no-scrollbar`) (2026-12-05) — [Capricorn 01 Zagato](https://car.capricorngroup.net/)
- [T1] Chunk `360-172a48c7838a885a.js` defines scrubbed `ScrollTrigger` timelines on `.car-bg-number` (`y: "-50vh"` to `"50vh"`), `.car-layer` (`y: "0%"` to `"80%"`), `.specs-bg` (`y: "-33%"` to `0`, `y: 0` to `"33%"`, and `scale: 1.5` to `1`), and `.slide-2-bg` (`y: "-50%"` to `"50%"` with an opacity fade `1` to `0.2` starting at timeline offset `0.6`) (2026-12-05) — [Capricorn Chunk 360](https://car.capricorngroup.net/_next/static/chunks/360-172a48c7838a885a.js)
- [T1] Chunk `819-bf6048e7ea4ab4ed.js` contains `currentTime` video-scrubbing logic, and the HTML references 17 `video` occurrences and 5 `rive` occurrences (2026-12-05) — [Capricorn 01 Zagato](https://car.capricorngroup.net/)

### Inferences
- The site relies on layered 2D/video compositing (`.car-layer`, `.car-bg-number`, `.specs-bg`, `.slide-2-bg`) and Rive vector/state-machine animations rather than a heavy real-time Three.js mesh configurator on the landing page.

### Gaps
- Exact Rive `.riv` asset URLs and the trigger bounds inside `819-bf6048e7ea4ab4ed.js` were not unpacked from all Next.js chunks.
- Runtime WebGL/canvas behavior and FPS telemetry were not observed because inspection used static HTTP fetch without a headless browser.

## car.capricorngroup.net — Tech Stack & Animation Libraries

### Takeaway
The site runs on Next.js App Router with Partial Prerendering (`(ppr)`), Tailwind CSS, GSAP (`ScrollTrigger`), Lenis smooth scrolling, and Rive.

### Cited Findings
- [T1] Scripts load from `/_next/static/chunks/app/%5Blocale%5D/(global)/(ppr)/page-e270964734540e90.js` and `layout-3028266966049bac.js`, confirming Next.js App Router with locale routing and Partial Prerendering (2026-12-05) — [Capricorn 01 Zagato](https://car.capricorngroup.net/)
- [T1] `layout-3028266966049bac.js` bundles `gsap`, `ScrollTrigger`, and `lenis`; `887-2e28b20bb93817a4.js` configures `lenis` with `lerp` and exposes a `setIsLocked` helper that disables `ScrollTrigger.getAll()`, calls `lenis.destroy()`, and sets `document.body.style.position = "fixed"` (2026-12-05) — [Capricorn Chunk 887](https://car.capricorngroup.net/_next/static/chunks/887-2e28b20bb93817a4.js)
- [T1] Chunk `360-172a48c7838a885a.js` uses React hook cleanup syntax `{dependencies:[...],scope:w,revertOnUpdate:!0}` characteristic of `@gsap/react` (`useGSAP`) (2026-12-05) — [Capricorn Chunk 360](https://car.capricorngroup.net/_next/static/chunks/360-172a48c7838a885a.js)

### Inferences
- Centralizing scroll locking in a store (`setIsLocked`) that coordinates both Lenis destruction and `ScrollTrigger` disabling prevents scroll-position jumps when modals or full-screen menus open.

### Gaps
- Exact npm package versions (e.g., GSAP 3.x minor version, Lenis version) are stripped in production minified chunks.

## car.capricorngroup.net — Component Architecture & Reusability

### Takeaway
Scroll effects are structured as short, paused `gsap.timeline` instances attached to `ScrollTrigger` with `scrub: true`, splitting entrance, exit, and scale transforms across overlapping viewport ranges.

### Cited Findings
- [T1] `.specs-bg` chains three separate `ScrollTrigger` timelines on container ref `w.current`: (1) `start: "top 100%", end: "top 0%", scrub: true` translating `y: "-33%" -> 0` (`ease: "none"`); (2) `start: "bottom 100%", end: "bottom 0%", scrub: true` translating `y: 0 -> "33%"` (`ease: "none"`); (3) `start: "top 100%", end: "bottom 50%", scrub: true` scaling `1.5 -> 1` (`ease: "power1.out"`) (2026-12-05) — [Capricorn Chunk 360](https://car.capricorngroup.net/_next/static/chunks/360-172a48c7838a885a.js)
- [T1] `.slide-2-bg` pairs a linear parallax `fromTo` (`y: "-50%" -> "50%", duration: 1, ease: "none"`) with a delayed fade (`opacity: 1 -> 0.2, duration: 0.4, ease: "power1.in"`, inserted at `0.6` on the 1-second normalized timeline) (2026-12-05) — [Capricorn Chunk 360](https://car.capricorngroup.net/_next/static/chunks/360-172a48c7838a885a.js)
- [T1] Hero CTA buttons use `transition-colors duration-400 hover:duration-10 ease-expo-out` for asymmetrical enter/leave hover snappiness (2026-12-05) — [Capricorn 01 Zagato](https://car.capricorngroup.net/)

### Inferences
- Splitting entry (`top 100%` to `top 0%`) and exit (`bottom 100%` to `bottom 0%`) parallax into two timelines keeps the background centered (`y: 0`) while the section is stationary in the viewport, avoiding awkward mid-section drift on tall viewports.

### Gaps
- The exact JSX/DOM hierarchy of the video-scrubbing component in `819-bf6048e7ea4ab4ed.js` was not extracted.

---

## grida.co — Scroll-Driven & Heavy Motion Components

### Takeaway
`grida.co` features a simulated open-canvas hero, a multi-tab desktop-window showcase (`Design`, `Present`, `Automate`) with node-based workflow diagrams, a 5-layer interactive parallax world (`Sky`, `Hills`, `Trees`, `Ground`, `Foreground`), and a horizontal multi-input model gallery.

### Cited Findings
- [T1] The hero renders an interactive canvas UI (`home-module__2dzOCa__heroCanvas`, `canvasTopline`, `canvasZoom` at `100%`, `heroComposition`, `canvasAnnotation`, `canvasToolbar`) above a brand strip (2026-12-05) — [Grida](https://grida.co/)
- [T1] The `canvas-journey-module__xzdebG__track` section houses a `stage` with `tabs`, `windowChrome`, `windowSurface`, `designPanel`, `generatePanel`, `workflowSteps`, `workflowWires`, `promptNode`, `modelNode`, and `13` `data-workflow-node` elements (2026-12-05) — [Grida](https://grida.co/)
- [T1] The "Build a world. Layer by layer." section renders 5 `data-world-layer` elements (`sky`, `hills`, `trees`, `ground`, `foreground`) with `data-world-parallax` values `0.08`, `0.22`, `0.45`, `0.75`, and `1`, `data-world-tile-ratio="1.7777777777777777"`, `--layer-offset` (`-2` to `2`), and `--layer-image` WebP assets; users can drag horizontally, use left/right arrow keys, pause/play motion, and adjust speed (2026-12-05) — [Grida](https://grida.co/)
- [T1] The "More ways to create." model gallery embeds looping `.mp4` assets (`/www/2026-10/fx-campaign/motion-v2.mp4`, `/www/2026-10/model-videos/coastal-romance-vhs-v4-editorial.mp4`, `/www/2026-10/model-videos/city-dance-3s.mp4`) and supports click, scroll, horizontal drag, and arrow-key navigation (2026-12-05) — [Grida](https://grida.co/)

### Inferences
- The `canvas-journey-module` `track` + `stage` naming indicates a tall scroll track enclosing a sticky stage that transitions between product modes or steps as the user scrolls or switches tabs.

### Gaps
- Exact scroll-progress math and pointer-drag physics inside the Turbopack JS chunks were not decompiled.
- Live `<canvas>` rendering (147 `<canvas>` occurrences in the HTML/RSC payload) could not be visually verified via static fetch.

## grida.co — Tech Stack & Animation Libraries

### Takeaway
`grida.co` is built with Next.js App Router (Turbopack), React, Tailwind CSS, CSS Modules, Radix UI primitives, Motion (`motion`), and OGL (WebGL), alongside native `<canvas>` and `<video>` elements.

### Cited Findings
- [T1] Static assets are served from Turbopack chunks (`/_next/static/chunks/turbopack-173hhfdfvlq-9.js`) with CSS Modules (`home-module__2dzOCa__*`, `canvas-journey-module__xzdebG__*`) (2026-12-05) — [Grida](https://grida.co/)
- [T1] HTML and RSC payloads contain `radix` (`43` occurrences, `data-radix-collection-item`, `data-slot`, `data-orientation`, `data-state`), `motion` (`19` occurrences), `ogl` (`5` occurrences), `canvas` (`147` occurrences), and `svg` (`340` occurrences) (2026-12-05) — [Grida](https://grida.co/)
- [T1] Grida's open-source platform architecture uses Next.js, TypeScript, Tailwind CSS, `shadcn/ui`, Supabase, and a Rust/WASM/Skia 2D canvas engine (`@grida/canvas`) (2026-12-05) — [Grida GitHub](https://github.com/gridaco/grida)

### Inferences
- Using OGL instead of full Three.js keeps the WebGL bundle lightweight for 2D/2.5D shader and canvas effects on the marketing site.

### Gaps
- Exact library versions in `package.json` for the marketing site (`grida.co`) were not directly observable from the production Turbopack bundle.

## grida.co — Component Architecture & Reusability

### Takeaway
The 5-layer parallax world is data-attribute-driven, decoupling artwork URLs, aspect ratios, z-index stacking, and parallax multipliers (`0.08` to `1.0`) from the animation controller via CSS custom properties.

### Cited Findings
- [T1] Each parallax layer declares `data-world-layer`, `data-world-tile-ratio="1.7777777777777777"` (16:9), `data-world-parallax` (`0.08`, `0.22`, `0.45`, `0.75`, `1`), `style="--layer-offset:<n>;--layer-image:url(...);z-index:<0..4>"` (2026-12-05) — [Grida](https://grida.co/)
- [T1] Workflow nodes use semantic `data-workflow-node` attributes paired with `workflowSteps` and `workflowWires` classes inside `windowSurface` (2026-12-05) — [Grida](https://grida.co/)

### Inferences
- Driving parallax speed with `data-world-parallax` and `--layer-offset` lets designers swap layer artwork or tune depth curves without modifying JavaScript.

### Gaps
- Exact CSS rules inside `0rn43j5dzc.cd.css` for `.worldLayer` tiling and `workflowWires` SVG/CSS positioning were not extracted.

---

## www.billdr.ai — Scroll-Driven & Heavy Motion Components

### Takeaway
`www.billdr.ai` implements a custom scroll-scrubbed hero `<video>` with a FLIP-style morph handoff into the problem section, an infinite edge-faded logo marquee, scroll-synced AI copilot tabs, and auto-advancing feature tabs with linear progress bars.

### Cited Findings
- [T1] `billdrheroscrub-1.0.0-1786455220222.js` scrubs `.hero_video` `currentTime` across a sticky hero (`span = sec.offsetHeight - window.innerHeight`), fades `.hero_inner` and `.hero_overlay` between scroll progress `0.42` and `0.62`, and at `0.97` triggers a `400ms` morph (`HC.play`) into `.section_problem` / `.problem_scene` (2026-12-05) — [Billdr Hero Scrub Script](https://cdn.prod.website-files.com/6a7aa570e97145ec1cf6548f%2F689e5ba67671442434f3ca35%2F6a7aac3e70620fa90431c483%2Fbilldrheroscrub-1.0.0-1786455220222.js)
- [T1] `billdrlogosticker-1.0.0.js` runs a CSS keyframe marquee (`btkScroll`) at `60` px/s with `mask-image` edge fades (`6%` and `94%`) and hover pause (2026-12-05) — [Billdr Logo Ticker Script](https://cdn.prod.website-files.com/6a7aa570e97145ec1cf6548f%2F689e5ba67671442434f3ca35%2F6a7ae2d6d9866e1262509387%2Fbilldrlogosticker-1.0.0.js)
- [T1] `billdrcopilots-1.0.0.js` syncs `.copilots_tab` active states to `.copilots_card` scroll visibility via `IntersectionObserver` (`rootMargin: '-20% 0px -35% 0px'`) and smooth-scrolls to cards on tab click/Enter/Space (2026-12-05) — [Billdr Copilots Script](https://cdn.prod.website-files.com/6a7aa570e97145ec1cf6548f%2F689e5ba67671442434f3ca35%2F6a7b101cab3d9cd59a2b89f7%2Fbilldrcopilots-1.0.0.js)
- [T1] `billdrfeaturestabs-1.0.0-1786460132547.js` cycles `.w-tab-link` every `6000ms` with a linear width transition on `.features_tab-rule`, paused when offscreen via `IntersectionObserver` (`threshold: 0.25`) (2026-12-05) — [Billdr Features Tabs Script](https://cdn.prod.website-files.com/6a7aa570e97145ec1cf6548f%2F689e5ba67671442434f3ca35%2F6a7b3704fdf7bb93b5d5cab8%2Fbilldrfeaturestabs-1.0.0-1786460132547.js)

### Inferences
- Separating the hero scrub, ticker, copilot scroll-spy, and tab auto-advance into four small, self-contained IIFE scripts allows Webflow designers to maintain layout in Webflow while keeping motion deterministic.

### Gaps
- GSAP `ScrollTrigger`, Rive (`25` HTML keyword hits), and OGL (`34` HTML keyword hits) inline/Webflow-embedded configurations inside the 470 KB HTML document were not individually extracted.

## www.billdr.ai — Tech Stack & Animation Libraries

### Takeaway
`www.billdr.ai` is built on Webflow with jQuery 3.5.1, GSAP 3.12.5 (`gsap.min.js` + `ScrollTrigger.min.js`), Rive, OGL, and four custom vanilla-JS modules hosted on `cdn.prod.website-files.com`.

### Cited Findings
- [T1] HTML includes `data-wf-domain="www.billdr.ai"`, `webflow.43f315f6.bc59972184874364.js`, `jquery-3.5.1.min`, `gsap/3.12.5/gsap.min.js`, and `gsap/3.12.5/ScrollTrigger.min.js` (2026-12-05) — [Billdr](https://www.billdr.ai/)
- [T1] HTML contains `25` `rive` references, `34` `ogl` references, `115` `video` references, and `328` `svg` references (2026-12-05) — [Billdr](https://www.billdr.ai/)

### Inferences
- The core hero video scrub deliberately avoids GSAP/ScrollTrigger for frame-by-frame `currentTime` updates, using a custom `requestAnimationFrame` lerp loop (`EASE = 0.12`) instead and calling `ScrollTrigger.refresh()` only after resetting hero height.

### Gaps
- Exact Rive and OGL canvas bindings embedded in Webflow's inline scripts were not audited line-by-line.

## www.billdr.ai — Component Architecture & Reusability

### Takeaway
The hero-to-section morph (`billdrheroscrub`) uses explicit state-machine phases (`idle`, `scrubbing`, `transitioning`, `handoff`, `locked`), scrollbar-gutter compensation during overflow lock, and mobile/reduced-motion fallbacks.

### Cited Findings
- [T1] `billdrheroscrub` defines constants `SCRUB = 0.95`, `TRIG = 0.97`, `F0 = 0.42`, `F1 = 0.62`, `EASE = 0.12`, `MORPH_MS = 400`, `MORPH_SCALE = 1.2`; it clamps progress `p`, eases video `cur += (t - cur) * 0.12` (snapping `< 0.004`, skipping when `vid.seeking`), and uses cubic ease-in-out (`eio`) for the `translate3d` + `scale` handoff (2026-12-05) — [Billdr Hero Scrub Script](https://cdn.prod.website-files.com/6a7aa570e97145ec1cf6548f%2F689e5ba67671442434f3ca35%2F6a7aac3e70620fa90431c483%2Fbilldrheroscrub-1.0.0-1786455220222.js)
- [T1] On `(max-width: 767px)` or `(prefers-reduced-motion: reduce)`, `billdrheroscrub` skips scrubbing and plays `.hero_video` as a standard muted loop; `billdrlogosticker` and `billdrfeaturestabs` also disable animation/auto-advance under `prefers-reduced-motion: reduce` (2026-12-05) — [Billdr Hero Scrub Script](https://cdn.prod.website-files.com/6a7aa570e97145ec1cf6548f%2F689e5ba67671442434f3ca35%2F6a7aac3e70620fa90431c483%2Fbilldrheroscrub-1.0.0-1786455220222.js)

### Inferences
- Measuring `window.innerWidth - document.documentElement.clientWidth` to apply `paddingRight` during `overflow: hidden` is a critical detail to prevent horizontal layout shift during the `400ms` morph handoff.

### Gaps
- None for the four standalone custom scripts; full source was retrieved and read.

---

## twin.so — Scroll-Driven & Heavy Motion Components

### Takeaway
`twin.so` renders an interactive client-side AI-agent showcase featuring scroll-driven CSS variable drift (`--phone-drift`), 3D perspective-tilted UI mockups (`rotateX(58deg)`), viewport-gated `requestAnimationFrame` loops, and Rive animations.

### Cited Findings
- [T1] `TwinEntry.DqUUAzC2.js` attaches passive `scroll` and `resize` listeners throttled by `requestAnimationFrame` to update CSS custom property `--phone-drift` in `px` (2026-12-05) — [TwinEntry Island JS](https://twin.so/_astro/TwinEntry.DqUUAzC2.js)
- [T1] `TwinEntry.DqUUAzC2.js` applies inline 3D perspective transforms (`transform: "rotateX(58deg)"`, `transformOrigin: "center top"`, layered `boxShadow`) and uses `ResizeObserver` (`v.clientWidth / 417`) to scale interactive product simulations (train booking browser, phone call UI, shopping list, invitation letter) (2026-12-05) — [TwinEntry Island JS](https://twin.so/_astro/TwinEntry.DqUUAzC2.js)
- [T1] Multiple animations in `TwinEntry.DqUUAzC2.js` are gated by `IntersectionObserver` (`threshold: 0.2` and default), `document.visibilitychange`, and `matchMedia("(prefers-reduced-motion: reduce)")`, pausing `requestAnimationFrame` and `setInterval` when offscreen or hidden (2026-12-05) — [TwinEntry Island JS](https://twin.so/_astro/TwinEntry.DqUUAzC2.js)

### Inferences
- Passing the entire interactive copy payload (`browser`, `call`, `shopping`, `dinner`) as serialized Astro island props enables instant client-side state transitions without extra API fetches.

### Gaps
- Because the main `<astro-island>` uses `client="only"`, static HTML fetch only captures the hero headline and task list; full interactive DOM states and Rive visual playback were not observed in a live browser.

## twin.so — Tech Stack & Animation Libraries

### Takeaway
`twin.so` uses **Astro v6.1.8** hydrating a single React `<astro-island client="only">` (`TwinEntry`), styled with Tailwind CSS, and animated with `motion`, Rive, CSS custom properties, and `requestAnimationFrame`.

### Cited Findings
- [T1] HTML declares `<meta name="generator" content="Astro v6.1.8">` and mounts `<astro-island component-url="/_astro/TwinEntry.DqUUAzC2.js" renderer-url="/_astro/client.CnE7PEbO.js" client="only" opts='{"name":"TwinApp","value":"react"}'>` (2026-12-05) — [Twin](https://twin.so/)
- [T1] `TwinEntry.DqUUAzC2.js` (`107,636` bytes) contains `motion` (`8` hits), `rive` (`5` hits), `requestAnimationFrame` (`4` hits), `IntersectionObserver` (`3` hits), and `svg` (`27` hits); `InteractiveTwinPage.P6_WGtqZ.css` defines Tailwind `@keyframes spin`, `ping`, and `pulse` (2026-12-05) — [TwinEntry Island JS](https://twin.so/_astro/TwinEntry.DqUUAzC2.js)

### Inferences
- Using Astro with a single `client="only"` React island avoids SSR hydration mismatches for complex viewport-measured (`ResizeObserver`), theme-aware (`localStorage` inline script), and Rive/Motion-driven UIs.

### Gaps
- Sub-chunks imported by `TwinEntry` (`TwinLogo`, `AssistantHeader`, `AssistantFooter`, `index.D9xbYxC2.js`) were not fetched individually.

## twin.so — Component Architecture & Reusability

### Takeaway
`twin.so` decouples scroll/viewport observers from rendering by writing scroll offsets to `--phone-drift`, scaling mockups against a `417px` reference width via `ResizeObserver`, and enforcing `prefers-reduced-motion` + `visibilitychange` guards on every `requestAnimationFrame` loop.

### Cited Findings
- [T1] The `ResizeObserver` computes a scale factor `v.clientWidth / 417` while an `IntersectionObserver` toggles active playback; the `requestAnimationFrame` loop clamps frame delta `Math.min(0.1, (now - last) / 1000)` and halts when `document.hidden` or `prefers-reduced-motion: reduce` is true (2026-12-05) — [TwinEntry Island JS](https://twin.so/_astro/TwinEntry.DqUUAzC2.js)
- [T1] An inline head script (`twin-theme`) resolves `light` / `dark` / `system` from `localStorage` before first paint to prevent theme flash (2026-12-05) — [Twin](https://twin.so/)

### Inferences
- Clamping `dt` to `0.1s` in the `requestAnimationFrame` loop prevents animation jumps when switching browser tabs, and the `417px` reference ratio pattern makes complex multi-element UI mockups responsive without media-query breakpoints.

### Gaps
- Exact CSS rules consuming `--phone-drift` in `TwinEntry.C-CjNxbp.css` were not extracted.
