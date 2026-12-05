## 1. WhatsApp Text Formatting Rules and Mobile Readability Constraints

### Takeaway
WhatsApp supports 8 native text-formatting syntaxes—4 inline styles (`*bold*`, `_italic_`, `~strikethrough~`, triple-backtick monospace, plus single-backtick `` `inline code` ``) and 4 structural formats (`- `/` * ` bulleted lists, `1. ` numbered lists, `> ` blockquotes, and line breaks)—while Meta's Cloud API enforces strict character budgets (4,096 chars for session body text, 1,024 chars for template bodies, 60 chars for headers/footers, and 20–24 chars for buttons/list row titles) that favor short, front-loaded, scannable mobile messages.

### Cited Findings
- [T2] On February 21, 2024, WhatsApp rolled out 4 structural formatting options across iOS, Android, Web, and Mac (including one-on-one chats, groups, and Channels): bulleted lists (`- ` or `* ` followed by a space), numbered lists (digit + `.` + space, e.g. `1. `), blockquotes (`> ` followed by a space), and inline code (`` `text` ``), adding to existing bold (`*text*`), italic (`_text_`), strikethrough (`~text~`), and monospace (```` ```text``` ````) (2024-02-21) — [TechCrunch](https://techcrunch.com/2024/02/21/whatsapp-adds-formatting-support-for-lists-block-quotes-and-inline-code/)
- [T1] Meta's Interactive List Messages API enforces a maximum of 4,096 characters for `body.text`, 60 characters for optional `header.text` and `footer.text`, 20 characters for the action `button` label, 24 characters for `section` titles and `row` titles, and 72 characters for `row` descriptions, across up to 10 sections and 10 total rows (accessed 2026) — [Meta for Developers: Interactive List Messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/interactive-list-messages)
- [T1] Meta's Direct Send / business-initiated template limits restrict `body` text to 1,024 characters, `header` and `footer` to 60 characters, and `button` display text to 20 characters (25 characters for OTP copy/autofill labels) (accessed 2026) — [Meta for Developers: Direct Send Supported Features and Limits](https://developers.facebook.com/documentation/business-messaging/whatsapp/direct-send/supported-features-and-limits)
- [T1] Nielsen Norman Group's 2026 study of 8 AI chatbots found that users approach chatbots like search bars, submit short and typo-laden queries, and reject conversational filler ("great question!"); NN/g states that web-writing scannability rules are even more critical in chat because the viewport is much smaller, recommending direct answers first with detail on demand (2026-04-17) — [Nielsen Norman Group: Less Chat, More Answer](https://www.nngroup.com/articles/less-chat-more-answer/)

### Inferences
- For kiryana bills, order diffs, and option menus on mobile screens, pairing WhatsApp's native formatting—`*bold*` for totals and item names, `~strikethrough~` for removed/substituted items, `- ` or `1. ` for line items, `> ` for summary callouts or quoted user requests, and `` `₹120` `` or monospace for aligned prices/IDs—with NN/g's "answer-first, scannable" rule prevents horizontal wrapping and scrolling fatigue.
- Keeping interactive button labels under 20 characters and list row titles under 24 characters is a hard API constraint; any item name or price suffix exceeding 24 characters in a list row must move into the 72-character `description` field.

### Gaps
- Official WhatsApp Help Center (`faq.whatsapp.com`) pages returned `fetch failed` (status 0) in `research-cli`, so exact nesting edge-case rules (e.g., whether `*~bold strikethrough~*` or spaces adjacent to punctuation fail on specific OS clients) were not directly verified from `faq.whatsapp.com` and rely on TechCrunch's 2024 rollout report and secondary summaries.
- No quantitative A/B study in the retrieved 2024–2026 sources measured exact character-count thresholds (e.g., 300 vs. 600 chars) for mobile WhatsApp bill comprehension.

---

## 2. Fast-Ordering Conversational UX Patterns for Repeat Customers

### Takeaway
Minimizing turn count and typing burden requires combining natural-language/voice intent parsing with structured WhatsApp native UI—Reply Buttons (up to 3 options) for 1-tap confirmations, List Messages (up to 10 rows) for disambiguation and time-slot selection, Multi-Product Messages (up to 30 items) or WhatsApp Flows (1–3 pre-filled screens) for repeat-basket edits—and showing an explicit itemized spend summary before locking an order.

### Cited Findings
- [T1] Meta's Interactive Messages guide states that chatbots using interactive features (Reply Buttons with up to 3 options, List Messages with up to 10 options, Multi-Product Messages with up to 30 items, Location Request Messages, and Flows Messages) achieved significantly higher response rates and comprehension than text-only bots; Meta specifically recommends Reply Buttons for "Reordering a previous order," "Adding optional extras," and "Choosing a payment method," and List Messages for "Choosing a recent order to repeat" (accessed 2026) — [Meta for Developers: Interactive Messages](https://developers.facebook.com/docs/whatsapp/guides/interactive-messages/)
- [T1] Nielsen Norman Group's chatbot usability research found that users strongly prefer tapping predetermined buttons/links for common inputs over typing free text, while still needing a free-text input path to deviate from rigid scripts (2018-11-25, updated 2024-02-20) — [Nielsen Norman Group: The User Experience of Chatbots](https://www.nngroup.com/articles/chatbots/)
- [T1] Twilio reports that grocery ordering startup Newtail reduced time to close orders by 20% on WhatsApp Business API by replacing free-text entry with interactive Quick Reply buttons to confirm delivery date and time (2021-06-15, modified 2024-05-23) — [Twilio Blog](https://www.twilio.com/en-us/blog/using-whatsapp-quick-reply-buttons-for-more-engaging-customer-experiences)
- [T2] Infobip reports that 53% of retailers automate messaging over the WhatsApp Business Platform and highlights WhatsApp case studies showing 66% of customers make a purchase after interacting with a brand on WhatsApp, recommending click-to-chat QR entry points, quick replies, automated order confirmations, and in-chat payments (2025-11-12, modified 2026-06-18) — [Infobip](https://www.infobip.com/blog/the-whatsapp-ecommerce-customer-journey)
- [T2] AI UX Playground's Agent Payment Approval pattern specifies that before any financial commitment, the agent must present a distinct "spend request" showing merchant, itemized line items (title, quantity, price), total including taxes/fees, one-line reason/match, and payment method, giving Approve and Decline equal weight and treating timeouts as Decline rather than auto-approval (2026-10-28) — [AI UX Playground](https://aiuxplayground.com/pattern/agent-payment-approval)

### Inferences
- For a repeat kiryana customer, the lowest-friction ordering loop is: (1) accept messy free-text or voice-note input (e.g., "same as last time + 2L milk"), (2) echo back a single scannable cart summary with explicit line-item prices and any out-of-stock substitute pricing side-by-side, and (3) offer 1-tap Reply Buttons (`Confirm ₹485`, `Edit Items`, `Cancel`) or 1-word confirmation (`yes` / `ok`).
- When an item is ambiguous (e.g., "atta" without weight/brand), numbered choices (`1.`–`3.`) in text or a 3-button Reply / ≤10-row List Message with price per SKU eliminates multi-turn back-and-forth.
- Note a platform constraint from Meta docs: WhatsApp Flows are not supported on WhatsApp Web (`developers.facebook.com`), so mobile-first kiryana flows should fall back gracefully to Reply Buttons or numbered text replies when a customer orders from Web/Desktop.

### Gaps
- No primary peer-reviewed benchmark was found comparing 1-word text confirmation vs. Reply Button tap completion rates specifically in Indian kiryana / neighborhood grocery WhatsApp commerce.
- Exact conversion lift figures for substitute-pricing presentation formats (e.g., showing price delta `+₹15` vs. full substitute price `₹65`) were not verified in primary 2024–2026 sources.

---

## 3. Handling Confused, Risky, or Angry Customers Without Guessing Money-Affecting Details

### Takeaway
Effective error and complaint handling relies on upfront bot transparency, never guessing ambiguous or money-affecting parameters, escalating on three explicit trigger types (customer request, repeated bot misunderstanding after 2–3 turns, and negative sentiment/all-caps/urgency), and preserving full chat and order context during human handoff.

### Cited Findings
- [T1] Nielsen Norman Group recommends disclosing upfront when a user is interacting with a bot so users calibrate expectations and use direct keyword phrasing, and advises in 2026 that when a chatbot cannot help, it must say so plainly rather than fabricating or padding responses with sycophancy (2018-11-25, updated 2024-02-20; 2026-04-17) — [NN/g: Chatbots](https://www.nngroup.com/articles/chatbots/); [NN/g: Less Chat, More Answer](https://www.nngroup.com/articles/less-chat-more-answer/)
- [T2] eesel AI's 2026 chatbot escalation guide defines three escalation triggers: (1) customer-driven ("talk to a human"), (2) AI-driven (repeated misunderstandings after 2–3 attempts, ambiguous queries, or complex billing/niche issues where guessing is unsafe), and (3) sentiment-driven (ALL CAPS, negative keywords like "frustrating" or "useless," or rapid consecutive messages), and stresses preserving full conversation history so customers never repeat themselves (2025-10-14, modified 2026-09-27) — [eesel AI](https://www.eesel.ai/blog/chatbot-escalation)
- [T2] AI UX Playground's Agent Payment Approval rules prohibit approving totals without itemized breakdowns, silently expiring pending confirmations, or auto-approving on timeout; any change in amount, fees, or items since the user's last agreement requires a fresh explicit approval (2026-10-28) — [AI UX Playground](https://aiuxplayground.com/pattern/agent-payment-approval)

### Inferences
- Money-affecting guardrails for a kiryana agent follow directly from AI UX Playground and NN/g: if quantity, unit (`kg` vs `g` vs `packet`), brand/variant, or price changes (e.g., an anomalous `50 kg` order vs. usual `5 kg`, or a substitute item costing more), the bot must pause, flag the anomaly plainly, and require explicit confirmation rather than silently defaulting or rounding.
- For angry customers (missing item, spoiled goods, wrong bill) or out-of-scope requests (credit ledger disputes, bulk/wholesale quotes), immediately acknowledging the specific issue without robotic apologies, summarizing the order ID/context, and routing to the store owner/human agent with full chat history prevents "rage loops."

### Gaps
- No primary UX study was found specifying exact numerical thresholds for quantity sanity checks in grocery chatbots (e.g., `>3x` historical order quantity or absolute ₹ cap); thresholds must be calibrated per store.
- Specific de-escalation copy A/B tests for bilingual/code-mixed WhatsApp commerce (e.g., Hinglish) were not found in the retrieved 2024–2026 primary sources.
