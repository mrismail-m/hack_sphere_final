# Batch 3 — AI Products, Logistics & Experimental Design (`pageloop.ai`, `perplexity.ai/products/computer`, `unitedcarriers.com`, `guise.apara.design`)

Inspection date: `2026-12-05`.

---

## 1. pageloop.ai — Scroll & Motion Components, Tech Stack, and Implementation Structure

### Takeaway
`pageloop.ai` is a custom **Next.js (Turbopack) + Tailwind CSS** marketing site (contradicting a third-party directory listing that attributed it to Framer) that achieves scroll-driven storytelling without GSAP, Lenis, or Framer Motion. Instead, it pairs **22 `<canvas>` elements**, **62 `<svg>` elements**, and **3 sticky containers** with vanilla `IntersectionObserver`, `requestAnimationFrame`, `getBoundingClientRect`, and `scrollY` listeners that mutate CSS custom properties (`--l`, `--rl`) for continuous scroll-linked color and layout transitions.

### Cited Findings
- [T1] **Framework & Bundling (2026-12-05):** Live HTML serves `/_next/static/chunks/turbopack-*.js` and `/_next/static/chunks/*.css` with Tailwind utility classes (`h-[1275px]`, `overflow-clip`, `bg-paper`). No `framer-motion`, `gsap`, `lenis`, `rive-app`, or `lottie` signatures appear in the inspected JS chunks — [Pageloop Homepage](https://www.pageloop.ai/).
- [T2] **Conflicting Directory Claim:** A SaaS design directory entry attributes `pageloop.ai` to Framer — [Saaspo](https://saaspo.com/); contradicted by [Pageloop Homepage](https://www.pageloop.ai/) (2026-12-05) serving Next.js Turbopack bundles.
- [T1] **Scroll & Observer APIs (2026-12-05):** Inspected JS chunks use `IntersectionObserver`, `requestAnimationFrame`, `getBoundingClientRect`, and `scrollY` directly — [Pageloop Homepage](https://www.pageloop.ai/).
- [T1] **Section & Component Inventory (2026-12-05):** 9 top-level `<section>` blocks (`hero`, `ship_story`, `steps`, `testimonials`, `features`, `onboarding`, `security`, `faq`, `cta`), 22 `<canvas>` elements, 62 `<svg>` elements, and 3 `sticky` elements — [Pageloop Homepage](https://www.pageloop.ai/).
- [T1] **Scroll-Scrubbed Theme & Ship Story (`ship_story`) (2026-12-05):** Uses inline CSS variable interpolation driven by `--l` and `--rl`: `--s2-bg: rgb(calc(255 - 6 * var(--l, 0)) calc(255 - 6 * var(--l, 0)) calc(255 - 4 * var(--l, 0)))` and `color-mix(in srgb, rgba(156,156,156,0.4) calc(var(--rl, 0) * 100%), rgba(10,10,10,0.12))`, alongside `data-ship-frame`, `data-ship-card-fade`, `data-reading-row`, `data-reading-ring`, `data-merge-out`, and `data-merge-in` — [Pageloop Homepage](https://www.pageloop.ai/).
- [T1] **Nav Theme Inversion Triggers (2026-12-05):** Sections declare `data-nav="blue" data-nav-white-after="760"` (hero) and `data-nav="blue" data-nav-white-after="720"` (`#faq` gradient `linear-gradient(180deg,#2d509c_4.5%,#5076ca_42.2%,#fff_100%)`) to flip fixed header contrast at exact scroll offsets — [Pageloop Homepage](https://www.pageloop.ai/).
- [T1] **Interactive Product Mockups (`#product` / `steps`) (2026-12-05):** 4-step workflow showcase ("Tracks releases automatically", "Thinks like a technical writer", "Review and publish from anywhere" with `Editor / MCP / Git` mode tabs, and "Collaborate with your team") plus a live-style release triage inbox (`PL-963` etc.) — [Pageloop Homepage](https://www.pageloop.ai/).

### Inferences
- **Replication Pattern (CSS-Variable Scroll Scrubbing):** Rather than importing a heavy scroll library, `pageloop.ai` computes normalized scroll progress (`0..1`) via `getBoundingClientRect()` inside a `requestAnimationFrame` loop and writes `--l` / `--rl` to the section root. All background luminance shifts, border mixes, and card fades react in CSS `calc()` / `color-mix()`, keeping JS-to-DOM writes to a single `style.setProperty` call per frame.
- **Replication Pattern (Canvas Micro-Visuals):** The 22 `<canvas>` nodes likely render lightweight procedural/pixel-crisp UI animations (e.g., reading rings `data-reading-ring`, release timelines, or merge diffs) rather than a single full-screen WebGL scene.

### Gaps
- Exact per-frame `<canvas>` drawing logic inside the minified Turbopack chunks was not decompiled beyond library/API detection.
- Live visual viewport timing (scroll pixel heights for `ship_story` and `steps` pinning) was not observed in a headless browser.

---

## 2. perplexity.ai/products/computer — Scroll & Motion Components, Tech Stack, and Implementation Structure

### Takeaway
Direct inspection of `https://www.perplexity.ai/products/computer` was **blocked by an HTTP `403` anti-bot challenge**. Based on search summaries and official Perplexity product documentation, Perplexity Computer is showcased using an Apple-style scrollytelling layout with pinned workflow breakdowns, parallax UI mockups, and multi-agent task decomposition visuals, though its exact client-side animation stack cannot be verified from primary HTML/JS.

### Cited Findings
- [T1] **Access Block (2026-12-05):** Fetching `https://www.perplexity.ai/products/computer` via `research-cli.mjs` returned `status: 403`, `reason: anti_bot_challenge` — [Perplexity Computer](https://www.perplexity.ai/products/computer).
- [T2] **Product & Motion Summary (2026):** Search summaries describe `perplexity.ai/products/computer` as a scrollytelling product page featuring sticky structural elements, parallax depth across simulated dashboard/code-runner/sub-agent UI mockups, and pinned viewport sections illustrating how a high-level prompt decomposes into parallel subtasks across frontier models — [Perplexity AI](https://www.perplexity.ai/products/computer).
- [T2] **General Perplexity Web Stack (2026):** Secondary reports note Perplexity uses Framer for several marketing landing pages and React/Next.js for core application layers, though the specific stack of `/products/computer` is unverified — [Framer Showcase / Search Summary](https://www.framer.com/).

### Inferences
- **Replication Pattern (Agentic Workflow Scrollytelling):** Product pages for multi-agent systems typically pin a split-screen or centered frame (`position: sticky; top: 0; height: 100svh`) while scroll progress steps through discrete agent states: `Prompt -> Task Decomposition -> Parallel Sub-Agent Execution -> Synthesized Deliverable`.

### Gaps
- **Critical Gap (`403 anti_bot_challenge`):** Unable to inspect live DOM, `<script>` bundles, CSS rules, or confirm whether `/products/computer` uses Framer, Next.js, GSAP, Motion, Rive, or WebGL.
- Exact scroll-range thresholds, easing curves, and interactive mockup DOM structure remain unverified.

---

## 3. unitedcarriers.com — Scroll & Motion Components, Tech Stack, and Implementation Structure

### Takeaway
`unitedcarriers.com` (designed/developed by **Bearplus**, Awwwards SOTD `2026-09-06`) is a **Webflow** site paired with a custom **Vite/Rolldown-bundled frontend (`united-carriers.netlify.app/main.js`)** that orchestrates **GSAP + ScrollTrigger**, **Lenis**, **Barba.js**, **Three.js** (custom GLSL ocean/wake shaders + 3D hero globe), and a **lerped `<canvas>` frame sequence** to turn freight forwarding into a continuous land-sea-air scroll journey.

### Cited Findings
- [T1] **CMS & Custom Bundle Architecture (2026-12-05):** Hosted on Webflow (`data-wf-domain`, `webflow.9d979e0d.ce21502f658531f1.js`, `@finsweet/attributes@2`, jQuery 3.5.1, Stripe v3) loading an external Vite/Rolldown ES module bundle from `https://united-carriers.netlify.app/main.js` (51,719 chars) — [United Carriers](https://unitedcarriers.com/) and [main.js](https://united-carriers.netlify.app/main.js).
- [T1] **Animation & Smooth Scroll Libraries (2026-12-05):** `main.js` imports `vendor-gsap-GRoENYFU.js` (GSAP + `Observer`), `lenis-_dxIi_hK.js` (Lenis smooth scroll, paired with `data-lenis-prevent` in DOM), `vendor-barba-DgBrL9HN.js` (Barba.js page transitions), `swiper-DZz_V6sl.js` (Swiper), and `vendor-three-DebrQqf4.js` (Three.js) — [main.js](https://united-carriers.netlify.app/main.js).
- [T1] **GSAP ScrollTrigger & Easing Curves (2026-12-05):** `Home-CZ3JhV-m.js` (129,674 chars) uses `gsap.timeline({ paused: true })`, `scrub: true`, `ease: "none"` for scrubbed timelines, and `"circ.inOut"`, `"expo.out"`, `"back.out(1.3)"`, `"power1.out"` for entrance/reveal timelines — [Home Chunk](https://united-carriers.netlify.app/chunks/Home-CZ3JhV-m.js).
- [T1] **Three.js Custom GLSL Shaders (2026-12-05):** `OceanScene-CggVSafL.js` (31,126 chars) and `WakeSimulation-BBrDm1Iz.js` (8,283 chars) implement a custom WebGL ocean with `uWakeIntensity`, `snoise`-based hull noise, ambient wave calming behind the ship, elongated foam streaks, and direct specular peak clipping. `globe-D0vi7Mg2.js` drives the hero 3D globe (`home-hero-globe-shadow`) — [OceanScene Chunk](https://united-carriers.netlify.app/chunks/OceanScene-CggVSafL.js) and [WakeSimulation Chunk](https://united-carriers.netlify.app/chunks/WakeSimulation-BBrDm1Iz.js).
- [T1] **Lerped Canvas Frame Sequence (2026-12-05):** `frame-sequence-DVzLzLQ6.js` (10,077 chars) scrubs image sequences onto `<canvas>` with `lerpFactor = 0.15` and `ease: "none"` for smooth frame interpolation — [Frame Sequence Chunk](https://united-carriers.netlify.app/chunks/frame-sequence-DVzLzLQ6.js).
- [T1] **DOM Motion Hooks (2026-12-05):** HTML includes `data-cursor` (custom cursor), `data-marquee` (partner airline/shipping line marquees), `data-lenis-prevent` (scroll-lock exclusions), and 5 `<canvas>` + 97 `<svg>` elements — [United Carriers](https://unitedcarriers.com/).
- [T2] **Agency & Award Context (2026-09-06):** Designed and built by Bearplus; awarded Awwwards Site of the Day on 2026-09-06 for its continuous land-sea-air cargo storytelling — [Awwwards](https://www.awwwards.com/).

### Inferences
- **Replication Pattern (Webflow + External Vite Bundle):** Hosting Webflow for CMS/editor agility while offloading all heavy WebGL/GSAP/Barba logic to an external Vite-chunked ES module (`main.js`) avoids Webflow's inline script size limits and enables code-splitting (`OceanScene`, `WakeSimulation`, `Home`, `About`, `Career` chunks).
- **Replication Pattern (Dual-Layer Scrubbing):** Heavy 3D scenes (`OceanScene` + `WakeSimulation`) handle continuous open-ocean segments, while `frame-sequence.js` (`lerpFactor: 0.15`) handles complex pre-rendered camera moves (e.g., port cranes/trucks/aircraft) without runtime 3D asset bloat.

### Gaps
- Exact ScrollTrigger `start`/`end` pixel/percentage offsets inside minified `Home-CZ3JhV-m.js` were not fully mapped.
- Barba.js transition hooks between `/`, `/about`, and `/services` were not executed in a live browser.

---

## 4. guise.apara.design — Scroll & Motion Components, Tech Stack, and Implementation Structure

### Takeaway
`guise.apara.design` (by Apara) is a **Next.js (Turbopack) + CSS Modules** site powered by **Lenis** smooth scroll, **Three.js** (hero 3D macOS window model), and **native `IntersectionObserver` / `ResizeObserver` / `getBoundingClientRect`** driving CSS `position: sticky; top: 0; height: 100svh` scrollytelling containers. Notably, it ships **separate desktop vs. mobile motion architectures**: pinned sticky beats on desktop (`ScrollStory`, `LivePrototypeSection`) and swipeable stacked cards (`MobileBeatCards`) on mobile.

### Cited Findings
- [T1] **Framework & Libraries (2026-12-05):** Next.js with Turbopack (`/_next/static/immutable/chunks/turbopack-*.js`) and CSS Modules (`HeroSection-module`, `ScrollStory-module`, `LivePrototypeSection-module`, `MobileBeatCards-module`). Inspected JS chunks contain `lenis`, `three`, `getBoundingClientRect`, `IntersectionObserver`, and `ResizeObserver`, with no `gsap` or `framer-motion` detected — [Guise](https://guise.apara.design/).
- [T1] **3D Hero Anchor (`HeroSection`) (2026-12-05):** Uses `data-hero-model-anchor="true"` alongside `three` to position and animate a 3D product/window model in the hero, paired with `data-desktop-smooth` (Lenis) — [Guise](https://guise.apara.design/).
- [T1] **Pinned ScrollStory (`ScrollStory`) (2026-12-05):** CSS module rule `.ScrollStory-module__IJ1zpW__stickyFrame { z-index: 5; pointer-events: none; height: 100svh; position: sticky; top: 0; overflow: visible }` wraps `data-scroll-story="true"` and `data-active-beat="-1"`, stepping through 6 narrative beats ("Make it count" -> "Any URL, framed clean") — [Guise](https://guise.apara.design/).
- [T1] **Pinned Live Prototype Showcase (`LivePrototypeSection`) (2026-12-05):** CSS module rule `.LivePrototypeSection-module__dG5Swa__stickyFrame { z-index: 4; height: 100svh; position: sticky; top: 0; overflow: visible }` pins the interactive Figma prototype window demo (`data-live-prototype-section="true"`) — [Guise](https://guise.apara.design/).
- [T1] **Responsive Mobile Fallback (`MobileBeatCards`) (2026-12-05):** Separate mobile DOM (`data-mobile-beat-cards="true"`, `data-swipe-reveal="false"`, `data-mobile-stack-card`, `data-mobile-swipe-cards`, `data-index`, `data-visible`) replaces desktop sticky scrollytelling with swipeable stacked cards — [Guise](https://guise.apara.design/).
- [T1] **Micro-Reveal & Line-Mask Primitives (2026-12-05):** Sections use `data-section-reveal="true"`, `data-section-visible="false"`, `data-section-pill`, `data-section-line-mask`, `data-section-line`, `data-permission-orb`, `data-sprung`, and `data-reveal-step="1|2"` for choreographed typography and orb/badge reveals — [Guise](https://guise.apara.design/).

### Inferences
- **Replication Pattern (Desktop Sticky Beats vs. Mobile Swipe Stack):** Using `data-active-beat` on a `100svh` `position: sticky` frame with `pointer-events: none` lets the underlying scroll track drive discrete state transitions on desktop, while rendering a dedicated `MobileBeatCards` swipe stack avoids `100svh` sticky-scroll jank on iOS/Android browsers.
- **Replication Pattern (Line-Mask + Pill Choreography):** Combining `data-section-pill`, `data-section-line-mask`, and `data-section-line` with `IntersectionObserver` (`data-section-visible="false" -> "true"`) enables clean CSS transform/clip-path text reveals without GSAP SplitText.

### Gaps
- Exact Three.js scene/geometry setup for `data-hero-model-anchor` and `data-permission-orb` spring physics parameters were not extracted from the minified Next.js chunks.
- Live scroll-to-beat threshold ratios inside `ScrollStory` were not measured in a headless browser.
