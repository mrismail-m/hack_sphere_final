## What scroll-driven and heavy motion components exist across baked.design, produx.design, fragment.im, and design.joinvoy.com?

### Takeaway
All four studios use scroll-linked or pointer-driven spatial showcases—ranging from `baked.design`'s 3D cylindrical case study wall and WebGL cloth flags, to `produx.design`'s interactive WebGL fluid-refraction footer and split-text reveals, `fragment.im`'s fixed `100svh` Spline 3D hero and scroll-triggered counters, and `design.joinvoy.com`'s infinite 7×3 panning hero grid, sticky scroll-zoomed work showcase, and 72-second orbital portrait ring.

### Cited Findings
- [T1] **baked.design — 3D Cylindrical Case Study Wall & Scroll-to-Open Burst (2026-12-05):** The hero (`.wh-stage` / `.wh-world`) arranges work cards in vertical columns around a 3D cylinder (`perspective: 1100px` desktop, `760px` mobile) with pointer-to-look-around, drag-to-spin, horizontal wheel support, edge-hover auto-pan, and a scroll-driven radial burst (`q = -o / Ne`) that opens into a centered case-study slider (`.wh-cases`) and a floating `.wh-chip` cursor badge — [Baked Design](https://baked.design/), [World.astro bundle](https://baked.design/_astro/World.astro_astro_type_script_index_0_lang.CZIX9cy3.js)
- [T1] **baked.design — Staggered 3D-Tilt Work Grid, WebGL Cloth Flags & Squash-Stretch Pill (2026-12-05):** Below the hero, `.wh-work` renders a 12-slot asymmetric grid with scroll-linked `perspective(1400px)` `rotateX`/`rotateY` tilt and `clipPath: inset(...)` reveals; `FlagLine.astro` renders WebGL fabric flags on an SVG rope; `.wh-float` animates a "Book a call" pill with squash-and-stretch keyframes when the hero exits — [Baked Design](https://baked.design/), [FlagLine.astro bundle](https://baked.design/_astro/FlagLine.astro_astro_type_script_index_0_lang.nQccaMWh.js)
- [T1] **produx.design — WebGL Fluid/Ink Refraction Footer & DOM-Synced Media Planes (2026-12-05):** Implements a two-pass WebGL fluid simulation (`simShader` + `composite`) reacting to mouse velocity and position over letter textures (`/footerShaderImages/A.png`, etc.), alongside DOM-mirrored WebGL `PlaneGeometry` meshes (`uBrightness`, `uDimOpacity`) and GSAP `ScrollTrigger` per-word split-text reveals and pinned sections — [Produx Design](https://www.produx.design/), [Produx chunk 02vobl3j](https://www.produx.design/_next/static/chunks/02vobl3j-dfa7.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot), [Produx chunk 08ua7y](https://www.produx.design/_next/static/chunks/08ua7y_wo347x.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot)
- [T1] **fragment.im — Fixed 3D Spline Hero, In-View Counters & Tabbed Service Motion (2026-12-05):** Features a `100svh` `<spline-viewer>` 3D hero (`.mobile-spline`), `FormattedNumberCounter` stats (`15+` years, `10+` awards, `110+` brands) triggered via Framer Motion `useInView`, an interactive `Brand` / `Web` / `Product` tabbed switcher (`Brand Motion`, `Web Motion`, `Product Motion`), 118 `data-framer-appear-id` scroll-appear elements, and looping `.mp4` project cards — [Fragment Studio](https://www.fragment.im/), [FormattedNumberCounter](https://framerusercontent.com/sites/1w0f0s83UjRlQ3a3DeRhZN/FormattedNumberCounter.Cru0XP6E.mjs)
- [T1] **design.joinvoy.com — Infinite 7×3 Hero Canvas, Sticky Scroll-Zoom Work Stage & Orbital Ring (2026-12-05):** Features a 21-cell wrapping hero grid with pointer-pan, drag-to-pan, and scroll-linked depth; a `position: sticky` "Our work at Voy" stage that shrinks a full-viewport mask into a card while zooming a single `2048×1342` image; a 72-second rotating orbital portrait ring (`#orbit`); split-word masked headings (`[data-split]`); and an adaptive contrast-sampling `.glass-nav` — [Voy Design](https://design.joinvoy.com/), [Voy app.js](https://design.joinvoy.com/app.js?v=0.77)

### Inferences
- None of the four sites rely on generic template scroll fades; each pairs a signature spatial centerpiece (3D cylinder, WebGL fluid shader, Spline 3D scene, or infinite 7×3 canvas) with reduced-motion fallbacks (`prefers-reduced-motion` checks observed in `baked.design` and `design.joinvoy.com`).

### Gaps
- Live WebGL/Spline visual output and interactive hover/drag states cannot be visually captured via static HTTP fetch.

---

## What tech stack and animation libraries are detectable in their HTML, scripts, and CSS?

### Takeaway
The four sites span four distinct modern stacks: `baked.design` uses Astro + Three.js + custom WebGL + Web Animations API; `produx.design` uses Next.js (Turbopack) + GSAP/ScrollTrigger + Lenis + Three.js; `fragment.im` uses Framer + Framer Motion + Spline; and `design.joinvoy.com` uses zero-dependency vanilla JS/CSS + Lottie + a tiny custom WebGL alpha unpacker.

### Cited Findings
- [T1] **baked.design Stack (2026-12-05):** Built with **Astro** (`/_astro/*.js`), **Three.js** (`three.module.Cf7AuOtx.js`, `GLTFLoader.DShFn-UO.js` lazy-loaded for `.wm` 3D model cards), **custom raw WebGL** (`FlagLine.astro`), **Web Animations API** (`Element.animate`), and `IntersectionObserver` — [Baked Design](https://baked.design/), [World.astro bundle](https://baked.design/_astro/World.astro_astro_type_script_index_0_lang.CZIX9cy3.js), [FlagLine.astro bundle](https://baked.design/_astro/FlagLine.astro_astro_type_script_index_0_lang.nQccaMWh.js)
- [T1] **produx.design Stack (2026-12-05):** Built with **Next.js (Turbopack)** (`/_next/static/chunks/turbopack-...`), **GSAP + ScrollTrigger**, **Lenis** smooth scroll, **Three.js** (`ShaderMaterial`, `OrthographicCamera`, `PerspectiveCamera`, `PlaneGeometry`, `Mesh`, `TextureLoader`), `IntersectionObserver`, and `ResizeObserver` — [Produx Design](https://www.produx.design/), [Produx chunk 02vobl3j](https://www.produx.design/_next/static/chunks/02vobl3j-dfa7.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot), [Produx chunk 08ua7y](https://www.produx.design/_next/static/chunks/08ua7y_wo347x.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot)
- [T1] **fragment.im Stack (2026-12-05):** Built on **Framer** (`<meta name="generator" content="Framer 0d9ff52">`, `framer.Cma68-54.mjs`), **Framer Motion** (`motion.BuOgONYX.mjs` via Rolldown), and **Spline** (`<spline-viewer>` web component with custom `MutationObserver` loader/cleanup scripts) — [Fragment Studio](https://www.fragment.im/), [FormattedNumberCounter](https://framerusercontent.com/sites/1w0f0s83UjRlQ3a3DeRhZN/FormattedNumberCounter.Cru0XP6E.mjs)
- [T1] **design.joinvoy.com Stack (2026-12-05):** Explicitly authored as `"A dependency-free prototype"` in **vanilla JS** (`app.js?v=0.77`, 111 KB) and **vanilla CSS** (`styles.css?v=0.77`, 72 KB), bundled with `assets/vendor/lottie.min.js` (raster & SVG Lottie players) and a custom WebGL shader (`createHeroAlphaRenderer`) — [Voy Design](https://design.joinvoy.com/), [Voy app.js](https://design.joinvoy.com/app.js?v=0.77), [Voy styles.css](https://design.joinvoy.com/styles.css?v=0.77)

### Inferences
- `design.joinvoy.com` demonstrates that high-complexity scroll-pinned choreography, orbital layouts, and shared-clock Lottie playback can be shipped without React, GSAP, or Lenis when native `position: sticky`, `IntersectionObserver`, and `requestAnimationFrame` are used directly.

### Gaps
- Exact npm package versions in `produx.design`'s minified Turbopack chunks (e.g., GSAP/Lenis/Three minor versions) and `baked.design`'s `three.module.Cf7AuOtx.js` version were not extracted.

---

## How is each notable motion/scroll component structured (trigger, scroll range/pinning, easing/physics, layout structure) for replication?

### Takeaway
Across all four sites, scroll-driven mechanics rely on normalized `[0, 1]` progress functions (`smoothstep` / quintic easing or GSAP `ScrollTrigger` scrub/enter triggers), native CSS `position: sticky` or fixed `100svh` containers to avoid wheel-hijacking, and exponential decay (`val *= decay ** dt`) for frame-rate-independent pointer/drag physics.

### Cited Findings
- [T1] **baked.design — Cylindrical Wall & Arc Slider Physics (2026-12-05):**
  - *Geometry:* Cylinder radius `R: 900`, `Z: 540`, `P: 1100`, card width `W: 250`, gap `34` (desktop); `R: 560`, `Z: 330`, `P: 760`, `W: 150`, gap `22` (mobile `<760px`). Cards positioned via `translate3d(d - W/2, u - h/2, f) rotateY(-c deg)`.
  - *Scroll & Physics:* Scroll progress `q = clamp(-heroTop / (innerHeight * 0.9), 0, 1)` smoothed with `1 - exp(-dt / 0.1)`. Drag momentum decays via `A *= 0.04 ** dt`; pointer-tilt (`de = F * 24`) eases via `1 - 4e-4 ** dt`. When `q` opens, `.wh-cases` renders cards along a horizontal arc (`R = 1600` desktop / `900` mobile) auto-drifting at `-45` px/s (slowing to `0.1x` on hover) — [World.astro bundle](https://baked.design/_astro/World.astro_astro_type_script_index_0_lang.CZIX9cy3.js)
- [T1] **baked.design — WebGL Flag Simulation & Pill Squash-Stretch (2026-12-05):**
  - *Flag Mesh:* 16×12 vertex grid (`384` UVs, `990` triangle indices), perspective projection `1600`, directional lighting `0.62 + 0.42 * max(dot(n, L), 0)`, and procedural weave `0.985 + 0.015 * sin(vUv.x * 900.0) * sin(vUv.y * 1200.0)` — [FlagLine.astro bundle](https://baked.design/_astro/FlagLine.astro_astro_type_script_index_0_lang.nQccaMWh.js)
  - *Pill Keyframes:* `.wh-float` uses WAAPI 720ms `Element.animate` sequence: `scale(.94, 1.1)` at `0.62` -> `scale(1.16, .8)` at `0.74` -> `scale(.95, 1.06)` at `0.87` -> `none` — [World.astro bundle](https://baked.design/_astro/World.astro_astro_type_script_index_0_lang.CZIX9cy3.js)
- [T1] **produx.design — Two-Pass WebGL Footer & ScrollTrigger Sync (2026-12-05):**
  - *Shader Uniforms:* `simShader` uses `uDamping: 0.93`, `uSpring: 0.005`, `uBrushSize: 0.63964`, `uPush: 2.18`, `uInkDissipation: 0.92559` on `PlaneGeometry(2,2)`; `composite` uses `uRefraction: 0.072`, `uDistStrength: 9.18`, `uDistScale: 0.72`, `uEdgeThreshold: 0.08` — [Produx chunk 02vobl3j](https://www.produx.design/_next/static/chunks/02vobl3j-dfa7.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot)
  - *ScrollTrigger Pattern:* Split-text timelines (`revealMode: "per word"`, `slideNorm: 0`) attach to `ScrollTrigger.create({ trigger, start, end, pin, onEnter, onLeaveBack })`, with a `ResizeObserver` on `document.body.scrollHeight` calling `ScrollTrigger.refresh(true)` — [Produx chunk 08ua7y](https://www.produx.design/_next/static/chunks/08ua7y_wo347x.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot)
- [T1] **fragment.im — Spline Lifecycle & Framer Motion Counter (2026-12-05):**
  - *Spline Lifecycle:* Inline head scripts use `MutationObserver` to watch `<spline-viewer>` `load-complete` events, set `fragment-loader-complete` (with a timeout fallback), and dispose removed viewers on Framer route transitions — [Fragment Studio](https://www.fragment.im/)
  - *Number Counter:* `FormattedNumberCounter` binds `useInView(ref, { once: !resetOnReentry })` to a `MotionValue` transformed via `useTransform` with selectable cubic-bezier presets (`circOut: [0, .55, .45, 1]`, `backOut: [.34, 1.56, .64, 1]`) — [FormattedNumberCounter](https://framerusercontent.com/sites/1w0f0s83UjRlQ3a3DeRhZN/FormattedNumberCounter.Cru0XP6E.mjs)
- [T1] **design.joinvoy.com — Sticky Scroll-Zoom, Orbital Ring & Alpha-Packed WebGL (2026-12-05):**
  - *Sticky Work Stage (`workSceneValues`):* Native `position: sticky` container scrubs `progress ∈ [0,1]` through quintic smootherstep `t³(t(6t-15)+10)`. Mask transitions from full viewport (`startHeight: viewport`) to card geometry (`radius: 48->32` desktop / `24->22` mobile) over `p ∈ [0.22, 0.92]`, while a single `2048×1342` image zooms `1 -> 2.24` (desktop) / `1.75` (mobile) toward shifting focal point `(.449, .421)` over `p ∈ [0.06, 0.92]`; `.work-day` pills stagger at `0.64 + index * 0.035` — [Voy app.js](https://design.joinvoy.com/app.js?v=0.77)
  - *Orbital Ring (`drawOrbit`):* `orbitSpeed = 2π / 72` rad/s clockwise on `radius = min(innerWidth * 0.26, 310) * 1.15` (desktop), rotating container coordinates while keeping each portrait upright — [Voy app.js](https://design.joinvoy.com/app.js?v=0.77)
  - *Video Alpha Unpacker (`createHeroAlphaRenderer`):* Packs RGB and grayscale alpha side-by-side in standard H.264 video and composites transparency on one small WebGL surface copied to visible tiles, avoiding WebM alpha decoding issues — [Voy app.js](https://design.joinvoy.com/app.js?v=0.77)

### Inferences
- Combining `position: sticky` with continuous `scrollY`-derived transforms (used by `design.joinvoy.com` and `baked.design`'s hero exit) preserves native wheel/touch momentum and browser scrollbar accuracy compared to JS scroll-hijacking, while `produx.design` relies on `Lenis` + `ScrollTrigger` for unified smooth-scroll pinning.

### Gaps
- Exact `ScrollTrigger` `start`/`end` pixel/percentage offsets for individual `produx.design` sections and `fragment.im`'s internal Framer scroll-transform keyframes (`motion.BuOgONYX.mjs`) were not unpacked in full.

---

## What is inaccessible in static inspection and requires live browser/runtime verification?

### Takeaway
Static HTML and JS/CSS bundle inspection exposed the complete architecture of `baked.design` and `design.joinvoy.com`, but runtime WebGL/Spline scenes, dynamic Framer route chunks, and exact visual keyframes on `produx.design` and `fragment.im` remain opaque without a headless/live browser.

### Cited Findings
- [T1] **Static Fetch Limitations (2026-12-05):** `research-cli.mjs fetch` returns Markdown text only, stripping `<script>`, `<link>`, inline `<style>`, and `<canvas>`/`<spline-viewer>` elements; raw HTML/JS inspection was required to uncover the underlying stacks — [Baked Design](https://baked.design/), [Produx Design](https://www.produx.design/), [Fragment Studio](https://www.fragment.im/), [Voy Design](https://design.joinvoy.com/)
- [T1] **Obfuscated / Binary Runtime Assets (2026-12-05):** `produx.design`'s Turbopack chunks minify React component boundaries and `04-bwyuzv3cp~.js` (`PerspectiveCamera` + `ShaderMaterial`) was not unpacked; `fragment.im`'s Spline scene URL and 3D interactions are compiled inside Framer's `.mjs` module graph and `.splinecode` binary — [Produx chunk 04-bwyuzv3cp](https://www.produx.design/_next/static/chunks/04-bwyuzv3cp~.js?dpl=dpl_jiFRk9S8Ht7YGoxf5nUYjFzrRjot), [Fragment Studio](https://www.fragment.im/)

### Inferences
- Recording Playwright/DevTools Performance traces and WebGL Spector.js captures on `produx.design` and `fragment.im` is the fastest way to verify their exact GPU frame budgets, Spline scene triggers, and ScrollTrigger pin durations.

### Gaps
- Uninspected sub-routes (`/work/*` case study pages on `baked.design`, `produx.design`, and `fragment.im`) may contain additional case-study-specific sliders or scroll mechanics not present on the homepages.
- `baked.design`'s `wall-model.DVKw1KTn.js` Three.js scene setup (camera/lighting for `.wm` GLTF cards) was not read in full.
