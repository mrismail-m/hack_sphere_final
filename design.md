# design.md: UI design rules

> Owner: **Ismail**. This is a starter version with anti-AI-look rules only. **Ismail will add the full visual direction later** (palette, type, components, screens). Until then, every coding agent that touches `frontend/` must follow the rules below and run the self-check in §4 before pushing.
> Applies to: the owner dashboard (all pages), the `/sim` chat, the invoice HTML template (layout only; Adeel owns the file).

---

## 1. What this UI is

A **work tool for a shop owner** who glances at it between customers. It shows a shop's orders, stock, credit and decisions, so it should look like a well-made business tool. It must not look like an AI product demo or a marketing site. Information density and clarity beat decoration. The bot is a helper for the shop; the UI should not celebrate the AI.

## 2. Anti-AI design rules (do not do these)

These patterns make an interface look auto-generated. Coding agents tend to produce them by default, so treat each as forbidden unless Ismail explicitly allows it in §5.

**Color and effects**
1. No purple/indigo/violet → pink/blue **gradients**, no gradient text, no gradient buttons, no gradient borders.
2. No glowing orbs, blurred blobs, mesh backgrounds, aurora effects, or "noise" overlays.
3. No **glassmorphism** (frosted translucent cards, `backdrop-blur` panels) and no neon glow shadows.
4. No dark-mode-by-default with neon accents. Pick one calm, readable theme; color is reserved for **meaning** (status, flags, money deltas).
5. Don't ship untouched framework defaults as "the design" (e.g. stock shadcn slate + indigo everywhere). Every color used must have a reason.

**AI clichés**
6. No sparkle ✨ / magic-wand / robot / brain / "stars" icons, and no "AI-powered", "Smart", "Magic", "Copilot", "Genius" labels or badges.
7. No chatbot avatar, bouncing typing dots or "thinking…" shimmer on the owner dashboard. The `/sim` chat may show a plain "typing" line, as WhatsApp does.
8. No typewriter/streaming text effects for content that is already computed.

**Layout**
9. No landing-page patterns inside the app: no hero section, no big centered headline with a subtitle, no "Get started" call to action, no feature-card trio.
10. No grids of identical rounded cards with icons on top for things that are really a **table** (orders, stock, ledger, traces must be dense, aligned tables or the four-column board).
11. Don't center everything. Left-align text and tables; right-align numbers and money.
12. No oversized rounding and shadows everywhere (`rounded-2xl shadow-xl` on every box). Use small radii and at most one subtle elevation level, used consistently.
13. No excessive whitespace that pushes key data below the fold on a laptop screen. The Board, Decisions and Stock pages must show their key content without scrolling at 1366×768.

**Content and copy**
14. No lorem ipsum, fake charts, fake percentages or made-up stats. Every number comes from the API; empty states say plainly what's missing ("No orders yet today").
15. Plain, short, shop-language copy. Labels are nouns or verbs ("Mark packed", "Approve", "Stock"). No exclamation marks, no "Oops!", no "Let's…", no "Awesome!", no emoji in headings or buttons (emoji are allowed only inside customer message text and the WhatsApp templates the brief implies).
16. Don't explain the UI with paragraphs of helper text. If something needs a sentence, the design is wrong.
17. Don't show raw JSON to the owner anywhere except the **Trace** page (where judges expect it).

**Motion and icons**
18. No decorative animation: no bouncing, floating, parallax, confetti or pulsing CTAs. Allowed: ≤ 150 ms transitions for state changes, and a brief highlight when a card moves column or a new decision arrives.
19. One icon set (lucide-react), used sparingly and **always with a text label** on actions. No icon-only buttons except universally obvious ones (close, download), and those get `aria-label`.
20. No avatar circles with initials for every customer. A masked phone + name is enough.

## 3. Rules that are already decided (keep them)

- **Status colors are fixed meanings** and never decoration: e.g. new / needs clarification / packed / delivered each get one consistent hue; red only for problems (out of stock, decision needed, send failed, removed lines); green only for added/OK; yellow/amber only for changed/low.
- Never rely on color alone: every status also has a text label; flags are text chips (`QTY_SANITY`, `NEW_NUMBER_CREDIT`).
- **Money:** `Rs 1,870` format, tabular numerals (`font-variant-numeric: tabular-nums`), right-aligned, deltas with sign (`+Rs 420`).
- **Urdu text:** Noto Nastaliq Urdu (fallback Noto Naskh Arabic), `dir="rtl"`, line-height 2–2.4, numbers in LTR spans. Don't mirror the whole dashboard layout; only Urdu text blocks are RTL.
- **Phones always masked** in the UI (`+92-300-***-0192`).
- **Accessibility:** text contrast ≥ 4.5:1, visible focus states, every action reachable by keyboard, buttons ≥ 36 px tall on the Decisions page (one-tap).
- **Footer on every page:** git SHA (and red DIRTY badge if the tree is dirty), channel status, last webhook time.
- Board = four fixed columns (D-015), one-tap buttons on cards, no drag-and-drop.
- `/sim` chat looks like a plain messaging app: left/right bubbles, real tappable buttons/list for interactive messages, timestamps, PDF attachments as file rows. No AI branding.

## 4. Self-check before every frontend push (agents must run this)

- [ ] No gradient, glow, blur-glass, neon or blob anywhere (`grep -rE "gradient|backdrop-blur|blur-3xl|glow" frontend/src` returns nothing unexpected).
- [ ] No sparkle/robot/brain icons, no "AI-powered/Smart/Magic" text (`grep -riE "sparkle|wand|robot|brain|ai-powered|magic" frontend/src`).
- [ ] No lorem ipsum or hardcoded fake numbers (`grep -ri "lorem" frontend/src`); all data comes from the API.
- [ ] Tables for lists of records; money right-aligned with tabular numerals.
- [ ] Every action button has a text label; every status has text, not only color.
- [ ] Copy has no exclamation marks, no emoji in UI chrome, no marketing tone.
- [ ] Board, Decisions and Stock fit a 1366×768 screen without scrolling for key content.
- [ ] Urdu blocks render RTL in Nastaliq/Naskh; numbers stay LTR.
- [ ] Phones masked everywhere.
- [ ] `npm run build` passes.

## 5. To be added by Ismail

- [ ] Visual direction (mood, references)
- [ ] Palette with exact values and status color mapping
- [ ] Typography (families, sizes, weights)
- [ ] Spacing/radius/elevation scale
- [ ] Component rules (cards, tables, chips, buttons, dialogs, toasts)
- [ ] Page-by-page layouts (Board, Decisions, Order detail, Stock, Summary, Trace, Chat, Data, Health, Login)
- [ ] Exceptions to §2, if any (must be explicit)
