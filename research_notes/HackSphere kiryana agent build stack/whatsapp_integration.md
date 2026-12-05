# WhatsApp Integration for a FastAPI Hackathon Demo (HackSphere kiryana agent)

Research date: 2026-12-05. Sources fetched were Meta developer docs, Twilio docs, ngrok and Cloudflare docs, PyPI, plus some secondary sources (Hookdeck, a vendor blog from Whapi). A few facts come only from prior knowledge and could not be checked on an official page in this session. Those are marked **[UNVERIFIED]**. They are repeated in the Gaps sections.

---

## Q1. Meta WhatsApp Cloud API (direct): setup, limits, webhooks, media, tokens, versions

### Takeaway
Meta Cloud API with the free test business number is the most capable official option. Documents carry a real filename and caption, PDFs are uploaded to Meta (no public URL needed), and the per-number throughput is high. It has two big demo risks. Only a small allow-list of recipient numbers can receive replies (reported as 5, each OTP-verified), and the temporary token expires within about 24 hours. Use a System User permanent token, and pre-register every phone that will be used in judging.

### Cited Findings
**Setup and test number**
- When you finish Get Started, Meta generates and registers a test business phone number for you automatically. — [Meta: Business phone numbers](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers/)
- Get Started flow: pick a "From" test number, enter a "To" number to receive a test message, and keep the test phone number ID for API calls. The sample curl uses `https://graph.facebook.com/v23.0/<TEST_BUSINESS_PHONE_NUMBER_ID>/messages`. — [Meta: Cloud API Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started)
- Allow-list size: Meta's Get Started page did not state the number in the fetched copy. A vendor blog (Whapi, updated 2026-11-19) says "up to 5 OTP-verified numbers. Once added, a number cannot be removed," and says the test window is free for up to 90 days. — [Whapi blog (vendor, secondary)](https://whapi.cloud/blog/free-whatsapp-api-testing-sandbox-comparison). The 5-number limit matches common developer experience but was **not confirmed on an official Meta page**. The "cannot be removed" claim is **uncertain**.
- Business verification: Meta's Get Started page does not mention it. It says only that you select or create a business portfolio and "may see publishing requirements". — [Meta Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started). The Whapi vendor blog lists "business verification and a Facebook account" as requirements. — [Whapi blog](https://whapi.cloud/blog/free-whatsapp-api-testing-sandbox-comparison). **Conflict:** Meta's own flow does not require verification to use the test number. Verification matters for raising limits. Meta says new portfolios can register 2 numbers, rising to 20 after verification or after reaching a 2,000 messaging limit. — [Meta: Business phone numbers](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers/)

**Tokens**
- Meta says the temporary access token "expires quickly and is not suitable for development purposes". — [Meta Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started). The vendor source says it expires within 24 hours. — [Whapi blog](https://whapi.cloud/blog/free-whatsapp-api-testing-sandbox-comparison)
- Permanent token (Step 5): create a System User in Business Settings. Assign it the app (Manage app, Full control) and the WhatsApp account (Manage WhatsApp Business accounts, Full control). Then generate a token with the required permissions. Meta calls this a permanent token. — [Meta Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started); see also [Meta blog on auth tokens](https://developers.facebook.com/blog/post/2022/12/05/auth-tokens)

**24-hour customer service window and templates**
- A 24-hour window opens when a user messages or calls you, and every new user message resets it. Inside the window you can send any service message type (text, document and so on). Outside it you can send only pre-approved templates. You can only message users who have opted in. — [Meta: Service messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages.md)
- Replying to your test message opens a 24-hour window in which you can send non-template messages. Get Started sends the `hello_world` template with the temporary token. — [Meta Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started)
- An API response only means the request was accepted. Delivery is reported through status webhooks. Meta advises waiting for `delivered` before sending the next message in a sequence, because delivery order is not guaranteed. — [Meta: Service messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages.md)
- Meta recommends marking messages as read (blue ticks) and showing a typing indicator when a reply will take a few seconds. — [Meta: Service messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages.md)

**Webhook verification and signature**
- GET verification: Meta sends `hub.mode=subscribe`, `hub.challenge` and `hub.verify_token`. Compare the verify token with your stored value and return HTTP 200 with the `hub.challenge` value as the body. Any other response fails verification. — [Meta: Create webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)
- POST: each event arrives with an `X-Hub-Signature-256` header. Compute HMAC-SHA256 of the **raw body** with the **app secret** and compare it with the value after `sha256=`. — [Meta: Create webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)
- The endpoint needs a valid TLS certificate. Self-signed certificates are not supported. mTLS is optional. — [Meta: Create webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)
- Failed deliveries are retried immediately, then at decreasing frequency for up to 7 days, after which they are dropped. There is no API to fetch past webhooks. Updates can be batched up to 1,000 per POST, but batching is not guaranteed. — [Meta: Create webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)
- The example payload has `object: whatsapp_business_account` and `field: messages`. Message status notifications (sent, delivered, read) arrive on the same webhook. — [Meta Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started)

**Media download (inbound voice notes and photos)**
- Download takes three steps. (1) Get the media ID from the webhook. (2) GET the Media API with that ID to receive a URL. (3) GET the URL with `Authorization: Bearer <token>`, which returns the binary file. — [Meta: Media](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media)
- Media URLs expire after 5 minutes, after which you must query the ID again. On a 404, fetch a fresh URL and retry, and if that also fails, renew the token. Media IDs from webhooks expire after 7 days. Uploaded media persists for 30 days. — [Meta: Media](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media)
- Size and format limits: audio 16 MB (AAC, AMR, MP3, M4A, and OGG, which must be OPUS codec and mono); images 5 MB (JPEG/PNG, 8-bit RGB/RGBA); documents 100 MB (including PDF). — [Meta: Media](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media)

**Sending a PDF invoice**
- Upload: POST `/<PHONE_NUMBER_ID>/media` with `messaging_product=whatsapp`, `file` and `type`. The response is a media ID. — [Meta: Media](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media)
- Send: `{"messaging_product":"whatsapp","recipient_type":"individual","to":"<num>","type":"document","document":{"id":"<MEDIA_ID>","caption":"...","filename":"invoice_123.pdf"}}`. Meta recommends `id` because a `link` to a file on your public server is slower. Captions can be up to 1024 characters. WhatsApp picks the file icon from the filename extension. — [Meta: Document messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/document-messages)

**Rate limits**
- Each business number gets 80 messages/second by default, upgradable to 1,000. Going over returns error 130429. Sending too many messages to the same user triggers a "pair rate limit" error. — [Meta: Throughput](https://developers.facebook.com/documentation/business-messaging/whatsapp/throughput)
- Hookdeck (secondary) gives the pair limit as one message every 6 seconds to the same user, with error 131056, and puts the payload cap at 3 MB. — [Hookdeck: WhatsApp webhooks in production](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts). The official throughput page did **not** state the 6-second figure or a burst allowance.

**Graph API version (Dec 2026)**
- Meta's version table: v26.0 released July 29, 2026 (expiry TBD); v25.0 Feb 18, 2026 (expires July 29, 2028); v24.0 Oct 8, 2025; v23.0 May 29, 2025 (expires Oct 8, 2027). — [Meta: Graph API versions](https://developers.facebook.com/docs/graph-api/changelog/versions) (copy retrieved 2026-10-27). Meta's Get Started sample still uses v23.0. — [Meta Get Started](https://developers.facebook.com/documentation/business-messaging/whatsapp/get-started)

### Inferences
- **Recommended version:** set `GRAPH_API_VERSION=v25.0` (or v26.0) through an env var. Any version from v23 to v26 will work on demo day. Making it an env var means the frozen code can still be adjusted.
- **Pair rate limit vs. "one question at a time":** the bot often sends a text confirmation, then an invoice text, then a PDF to the same user. Queue outbound messages per user with about 1 s spacing, or merge them (put the confirmation in the PDF `caption`). If the 6-second figure is strict, short bursts may still pass. **[UNVERIFIED]** Meta allows short bursts before the pair limit applies. Handle 131056 by backing off and retrying.
- **Inbound from non-allow-listed numbers:** **[UNVERIFIED, prior knowledge]** The test number receives webhooks from any WhatsApp user who messages it. Replies to numbers not on the allow-list fail, typically with error 131030 ("recipient not in allowed list"). The bot would then "see" a judge's message but stay silent on that phone. Rehearse this, and log the send error visibly on the dashboard.
- **[UNVERIFIED]** The test business number is a US +1 (555-range) number. Pakistani recipients can message it like any international chat.
- The temporary token expiring mid-judging is a classic demo killer. Generate the System User token before the build window and keep it only in `.env` (gitignored).
- Because Meta media URLs last only 5 minutes, download inbound media right away in the background task, before the STT/OCR step, and cache it to disk.

### Gaps
- No official Meta page fetched in this session confirmed the 5-recipient limit, whether numbers can be removed, the exact temporary-token lifetime (24 h comes from the vendor source), or the error code for non-allow-listed recipients.
- The official pair-rate-limit numbers (6 s, burst size) were not on the fetched throughput page.
- Whether a Pakistani Facebook account can finish the Meta developer/business portfolio steps without friction (phone verification, 2FA) was not found. Do this before the hackathon.
- Webhook response timeout: Meta publishes none. Hookdeck reports Meta's guidance as a median of ≤250 ms with <1% over 1 s. — [Hookdeck](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)

---

## Q2. Twilio WhatsApp Sandbox

### Takeaway
The Twilio Sandbox has a less fiddly setup and allows any number of testers. Each tester (including judges) only has to send `join <code>` once, which lasts 72 hours. Its limits are tighter: 1 message per 3 seconds, 100 free trial messages, no filename or caption on documents, and the PDF must be served from a public URL. It is a solid backup provider, and the better choice if many unknown judge phones must get replies.

### Cited Findings
- Each user sends `join <sandbox code>` to the shared sandbox number +14155238886 (or scans the QR code). `stop` leaves the sandbox. Many users can join, but each must send the join message individually. — [Twilio: WhatsApp Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)
- A joined session expires after 3 days (72 h), and the user must rejoin. A user message, including the join message, opens a 24-hour window for free-form text and media. — [Twilio Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)
- The sandbox sends at most one message every three seconds. Messaging a user who has not joined fails with error 63015. Business-initiated messages can only use 3 pre-approved templates. — [Twilio Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)
- Webhook: "When a Message Comes in" URL, plus a separate Status callback URL (queued, failed, sent, delivered, read). Both live under Sandbox settings in the **legacy Console**. Trial users on the new Console are pointed to "Try out WhatsApp". — [Twilio Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)
- Trial accounts get 100 WhatsApp messages in free units. After that, sandbox messages are billed at standard WhatsApp API pricing. Sending may be restricted for some countries (examples given: Brazil, Indonesia). The sandbox is for testing only and shows the Twilio logo. — [Twilio Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)
- The vendor source says the Twilio trial lasts 30 days. — [Whapi blog](https://whapi.cloud/blog/free-whatsapp-api-testing-sandbox-comparison)
- Inbound media: "Twilio enforces HTTP Basic Authentication for all media URLs", using an API key SID and secret (or account credentials) as username and password. — [Twilio: Media resource](https://www.twilio.com/docs/messaging/api/media-resource.md)
- Outbound media: `MediaUrl` is required. Twilio checks the `content-type` header at the URL and rejects mismatches. Supported types include PDF, OGG (opus only), JPG and PNG. Total message size is capped at 20 MB, with images at 5 MB. "Twilio does not support setting a filename or caption for documents that are sent as media messages over WhatsApp." — [Twilio: WhatsApp media guidance](https://www.twilio.com/docs/whatsapp/guidance-whatsapp-media-messages)

### Inferences
- **[UNVERIFIED, prior knowledge]** Inbound form fields are `From` (as `whatsapp:+92...`), `Body`, `NumMedia`, `MediaUrl0` and `MediaContentType0` (voice notes arrive as `audio/ogg`), plus `MessageSid` for deduplication. Validate requests with the `X-Twilio-Signature` header using `twilio.request_validator.RequestValidator(auth_token).validate(url, form_dict, signature)`. Behind a tunnel the URL must exactly match the public URL Twilio called (scheme and host), or validation fails. Twilio's webhook timeout is about 15 s, so return empty TwiML right away and send replies through the REST API.
- The PDF has to be fetchable by Twilio. Serve it from FastAPI at e.g. `GET /files/{random_token}.pdf` through the same tunnel or cloud URL, with `Content-Type: application/pdf`. Since filenames are unsupported, use a readable URL path (e.g. `/files/invoice-ORD123.pdf`), and send the confirmation text as a separate message.
- At 1 message per 3 s, a reply burst (question, invoice text, PDF) takes 6–9 s, so outbound messages must be queued. The 100-message trial allowance can run out during rehearsal. Add a card or a few dollars of credit, or ration rehearsals.
- Pakistan is not listed among restricted countries. Verify by sending a test early.

### Gaps
- `X-Twilio-Signature` details, inbound parameter names and the timeout were not fetched from Twilio's security page in this session. They are from prior knowledge.
- Whether trial accounts can send media to unverified recipients via the sandbox. Trial SMS requires verified caller IDs, but the WhatsApp sandbox relies on join. Not confirmed.
- Whether Twilio sign-up from Pakistan needs extra verification. Not found.

---

## Q3. Other options: BSPs (360dialog, Gupshup, Wati) and unofficial libraries (whatsapp-web.js, Baileys, WAHA, neonize)

### Takeaway
BSP sandboxes add sign-up overhead and are thinly documented for free use. They give no real advantage over Meta direct or Twilio in a 3-hour build. Unofficial WhatsApp-Web libraries are the fastest to get "any number can message" working, but they break WhatsApp's rules, risk the linked number being banned, and need Node/Chromium or a Docker sidecar. Don't make one the primary path for a judged demo. At most, keep one as an emergency backup on a spare SIM, and say openly that it is unofficial.

### Cited Findings
- The whatsapp-web.js README: "WhatsApp does not allow bots or unofficial clients on their platform, so this shouldn't be considered totally safe," and "it is not guaranteed you will not be blocked." It needs Node.js ≥18 and runs WhatsApp Web through Puppeteer. — [whatsapp-web.js GitHub](https://github.com/pedroslopez/whatsapp-web.js)
- A vendor comparison says self-hosted Baileys and whatsapp-web.js "carry ban risk". It reports unofficial hosted providers with tight free caps (a 3-day trial with 50 messages a day; another with 3 chats). Whapi's own sandbox claims 150 messages a day, 5 active conversations a month and no Meta verification. — [Whapi blog (vendor)](https://whapi.cloud/blog/free-whatsapp-api-testing-sandbox-comparison)
- 360dialog documents capacity, quality rating and messaging limits that follow Meta's tiers. — [360dialog docs](https://docs.360dialog.com/docs/messaging/capacity-quality-rating-and-messaging-limits) (only seen in search results; not read in detail)

### Inferences
- In a judged setting, an official API is easier to defend ("production path: Meta Cloud API, ToS-compliant"). Judges often ask about compliance and scale.
- Unofficial libraries on Windows add Node/Chrome or Docker (WAHA) dependencies and a QR-linking step that can drop on flaky Wi-Fi.

### Gaps
- No primary 2026 docs were fetched for the 360dialog, Gupshup or Wati sandboxes (free-tier terms, setup time), so no reliable comparison is possible. Search quality for WAHA/Baileys/neonize ban-risk material was low (SEO-spam domains), so it was excluded.

---

## Q4. Exposing the localhost webhook (Windows): ngrok vs Cloudflare Tunnel vs localtunnel vs cloud host

### Takeaway
ngrok's free plan is the best fit. It gives a free, fixed dev domain (`*.ngrok-free.app`) that survives restarts, so the Meta and Twilio webhook URLs only need setting once, and its browser-warning page does **not** affect webhooks. A Cloudflare quick tunnel is a good backup, but its URL is random per run, so the webhook must be re-registered. A cloud deploy removes the dependency on laptop Wi-Fi but costs build time.

### Cited Findings
- ngrok free plan: 1 GB/month bandwidth, 20,000 HTTP requests/month, 4,000 requests/min, up to 3 online endpoints, and **one automatically assigned dev domain that stays the same across agent restarts**. Custom or reserved domains are paid. Free endpoints have no session timeout. — [ngrok: Free plan limits](https://ngrok.com/docs/pricing-limits/free-plan-limits)
- ngrok's interstitial page appears only on browser GETs with a browser User-Agent, **not for webhooks**, curl or other non-browser clients. To skip it, send an `ngrok-skip-browser-warning` header, use a custom User-Agent, or pay. Browser `fetch` calls are affected unless they send the header. — [ngrok: Free plan limits](https://ngrok.com/docs/pricing-limits/free-plan-limits)
- Cloudflare quick tunnel: `cloudflared tunnel --url http://localhost:8080`. It gets a random `trycloudflare.com` subdomain, has a hard cap of 200 concurrent in-flight requests (429 above that), no SSE support, and is for testing and development only. — [Cloudflare: Quick Tunnels](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)
- Meta requires a valid TLS certificate on the webhook (no self-signed certificates). — [Meta: Create webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint). Both ngrok and Cloudflare tunnels provide valid HTTPS.

### Inferences
- **Simulator UI behind ngrok:** the interstitial would appear when judges open the web chat over the ngrok URL on their own phones. Show the simulator from `localhost` on the team laptop, or have the frontend send the `ngrok-skip-browser-warning` header.
- **[UNVERIFIED, prior knowledge]** localtunnel shows a password/IP reminder page to browser visitors, and its servers have been unreliable. Avoid it.
- **[UNVERIFIED, prior knowledge]** Render's free web services sleep after about 15 minutes idle (cold start can be 30–60 s), so Meta or Twilio would time out and retry on the first message. Use a paid or always-on tier, or keep the service warm. Railway, Fly.io and Cloud Run are alternatives. Cloud Run needs a GCP billing account. A cloud deploy also needs the LLM/STT keys as host env vars, which keeps the repo clean.
- **Wi-Fi resilience:** with a tunnel, the webhook path depends on the laptop's connection. Bring a phone hotspot (a Pakistani 4G SIM) as a backup uplink. The ngrok dev domain stays the same after reconnecting, so nothing needs re-registering.
- Put the ngrok authtoken in the user-level ngrok config (`%LOCALAPPDATA%\ngrok\ngrok.yml`, created by `ngrok config add-authtoken`), not in the repo. **[UNVERIFIED path]**

### Gaps
- Current localtunnel status and Render/Railway free-tier specifics were not checked on official pages in this session.

---

## Q5. Webhook semantics: fast 200, async processing, dedup, ordering, statuses vs messages

### Takeaway
Verify the signature, persist the event, return 200 immediately, and process in a background task. Deduplicate on the provider message ID (Meta `messages[].id`, the "wamid"; Twilio `MessageSid`), separately from the business-level "duplicate order within 2 minutes" rule. Order by provider timestamp, and process one message at a time per customer.

### Cited Findings
- Meta treats anything other than 200 as a failure (so 202/204 are retried). Retries go to all apps subscribed to the account, so another app's failure can cause duplicates for you. — [Hookdeck guide](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)
- Deduplicate messages on `messages[].id`. Deduplicate statuses on `statuses[].id` plus `statuses[].status`, since each outbound message can produce up to 3 status webhooks with the same id. Keep dedup keys for 7 days. — [Hookdeck guide](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)
- Order is not guaranteed and webhooks are delivered concurrently. Sort by `timestamp` (Unix seconds, so ties are possible). `read` may arrive without `delivered`. Branch on `field`, then on whether `value` has `messages` or `statuses`. Walk every `entry[].changes[].value`. — [Hookdeck guide](https://hookdeck.com/webhooks/whatsapp/guide-duplicates-ordering-retries-timeouts)
- Meta: deduplicate retried deliveries, store payloads yourself (no history API), and handle batched POSTs. — [Meta: Create webhook endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint)

### Inferences
- FastAPI pattern: `@app.post("/webhook/meta")` reads `await request.body()`, checks `hmac.compare_digest`, `INSERT OR IGNORE` into a `processed_messages(provider_msg_id)` table in SQLite, schedules `BackgroundTasks` (or an `asyncio.Queue` worker), and returns `Response(status_code=200)`. Use one `asyncio.Lock` per customer phone so a voice note and a quick text edit from the same customer are processed in order.
- Keep two kinds of "duplicate" apart. **Transport duplicates** (same wamid) are dropped silently. **Business duplicates** (same content from the same number within 2 minutes, but a new wamid) are what the judges test. The agent should flag those ("Looks like you sent this order again, should I add it twice?") rather than drop them. The judges' "duplicate message within 2 minutes" case is almost certainly the business kind.
- Status callbacks (`statuses`) should only update message delivery state in the dashboard and must never trigger the agent.

### Gaps
- Twilio's own retry and dedup semantics (whether it retries inbound webhooks on failure) were not verified this session.

---

## Q6. Handling judges' new phone numbers and the "new number" scenario

### Takeaway
On Meta's test number, replies only reach allow-listed numbers (reported limit 5, each OTP-verified on that phone), so judges' own phones are a risk. Pre-register team phones plus spare SIMs, and offer to add one judge's phone live (it takes about a minute). On the Twilio Sandbox any phone works after a 10-second `join <code>`, which can be shown as a QR code on the demo screen. In either case, define "new number" as new to the store's customer database, not new to WhatsApp.

### Cited Findings
- Meta test numbers send to up to 5 OTP-verified numbers (vendor source). — [Whapi blog](https://whapi.cloud/blog/free-whatsapp-api-testing-sandbox-comparison)
- Twilio: many users can join, each by sending `join <code>`, which lasts 72 h. Messaging a user who has not joined fails with 63015. — [Twilio Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)

### Inferences
- **Meta plan:** fill 3 to 4 allow-list slots with team phones and spare SIMs (one labelled "New customer", never used before in the app's DB) and keep 1 slot free for a judge. Don't use up all 5 slots during the build. The volunteer's test sequence (including "large credit request from a new number") can run from the spare SIM. To reset the "new number" state between rehearsals, add an admin endpoint or env-guarded CLI that wipes that customer's history, rather than relying on a truly new SIM.
- **Twilio plan:** put the sandbox QR code and join phrase on a slide. Pre-join all team phones within 72 h of judging (re-join the morning of judging to be safe).
- Risk logic should key on "no order history / no credit history for this phone in our DB" plus amount thresholds. That is demoable from any allow-listed number.

### Gaps
- Exactly how long Meta allow-list OTP verification takes, and whether the recipient phone must be physically present to read the code, was not confirmed this session. **[UNVERIFIED]** The code goes to the recipient's WhatsApp or SMS, so the judge must read it out.

---

## Q7. Fallback: built-in simulated WhatsApp-style web chat (channel adapter pattern)

### Takeaway
Build the agent pipeline to be channel-agnostic: `IncomingMessage(channel, sender_id, type, text, media_bytes, mime, provider_msg_id, ts)` goes in and `OutgoingMessage(text | document(bytes, filename, caption))` comes out. Write three thin adapters (Meta, Twilio, Simulator), chosen by env var. Then the demo can survive a WhatsApp, Wi-Fi or token failure without code changes, which matters because the code is frozen at submission.

### Cited Findings
- (Design pattern; no external source needed.) The supporting facts are that Meta and Twilio both deliver delivery status asynchronously, and that Meta's send API only confirms acceptance. — [Meta: Service messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages.md); [Twilio Sandbox](https://www.twilio.com/docs/whatsapp/sandbox.md)

### Inferences
- Env vars (all read at startup; `.env` gitignored, `.env.example` committed):
  - `CHANNELS=meta,sim` (any subset of `meta`, `twilio`, `sim`), `PUBLIC_BASE_URL=https://xxx.ngrok-free.app`
  - Meta: `META_ACCESS_TOKEN`, `META_PHONE_NUMBER_ID`, `META_APP_SECRET`, `META_VERIFY_TOKEN`, `GRAPH_API_VERSION=v25.0`
  - Twilio: `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM=whatsapp:+14155238886`
  - `VERIFY_SIGNATURES=true` (an escape hatch to turn off only if a tunnel or URL mismatch breaks validation during the demo), `OUTBOUND_MIN_INTERVAL_MS=1000` (raise to 3000 for Twilio)
- Simulator: a single-page WhatsApp-styled chat served by FastAPI (`/sim`), with a "phone number" field so the volunteer can impersonate several customers. Text, mic recording (MediaRecorder gives webm/ogg-opus) and image upload all POST to `/sim/inbound`, which produces the same `IncomingMessage`. Replies stream back via polling or WebSocket. PDFs show as download links. Serve the frontend locally to avoid the ngrok interstitial.
- Also run every real WhatsApp conversation through the same store, so the dashboard shows real and simulated chats side by side. That is how to present it: "Same brain, two front doors. If venue Wi-Fi drops, we switch to the simulator, and the identical pipeline runs." Showing a live WhatsApp message first (to prove it is real), then the full unseen test sequence on whichever channel is healthy, is a reasonable plan.
- **[UNVERIFIED]** Speech-to-text: WhatsApp voice notes are OGG/Opus (consistent with Meta's OGG/OPUS mono requirement for audio — [Meta: Media](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/media)). Most cloud STT APIs (e.g. Whisper-class APIs) accept `.ogg` directly, so ffmpeg conversion is probably unnecessary on Windows. Verify with your chosen STT.

### Gaps
- None material. This is architecture guidance.

---

## Q8. Python libraries and SDKs in 2026

### Takeaway
Use plain `httpx` for Meta (about 60 lines: send text, upload media, send document, fetch media, verify signature), or `pywa` 4.5.0, which is actively maintained and plugs into an existing FastAPI app. Use the official `twilio` package for Twilio, mainly for `RequestValidator` and the REST client. Skip `heyoo`. Its maintenance status was not confirmed, and it adds little over httpx.

### Cited Findings
- pywa: latest 4.5.0 (Sep 24, 2026), Python ≥3.10 (classifiers 3.10–3.14). It can "plug into your existing FastAPI / Flask app" via `WhatsApp(..., server=app, webhook_endpoint="/webhook")`. It takes `verify_token` and `app_secret` parameters, and supports `media.download()`, `wa.send_document(...)` and `wa.upload_media(...)`. Extras include `server`, `fastapi` and `flask`. — [PyPI: pywa](https://pypi.org/project/pywa/)

### Inferences
- With pywa, its handlers own the webhook route, which can conflict with a custom "200 then BackgroundTasks" flow and with your dedup table. A raw httpx adapter keeps full control and is easy to explain to judges. In 3 hours, either works. Choose httpx if the team is comfortable with HTTP, and pywa if they want fewer moving parts.
- **[UNVERIFIED]** The `twilio` Python package is the official SDK and actively maintained. Its version was not checked this session.

### Gaps
- Release status of `heyoo` and `twilio` in 2026 was not verified. pywa's default Graph API version was not stated on PyPI.

---

## Summary recommendation (for the report writer)

**Primary: Meta Cloud API test number + ngrok free dev domain + FastAPI (httpx or pywa).**
1. *Before the hackathon:* create a Meta developer app with the WhatsApp product, get the test number and phone number ID, create a **System User permanent token**, add team phones and spare SIMs to the allow-list (keep one slot free), and send `hello_world` to each to confirm.
2. Install ngrok on Windows, run `ngrok config add-authtoken`, and note the fixed `*.ngrok-free.app` dev domain. Run `ngrok http 8000`.
3. Set the callback URL `https://<dev-domain>/webhook/meta` and the verify token, and subscribe to the `messages` field. Implement the `hub.challenge` echo and `X-Hub-Signature-256` check.
4. Inbound handler: verify, dedup on `messages[].id`, return 200, then in the background download media (two steps, within 5 minutes), run STT/OCR, run the agent, and queue replies (about 1 s or more apart per user). Ignore `statuses` except for dashboard ticks.
5. PDF: generate, POST to `/media`, then send a `document` with `filename` and a short `caption`.
6. Mark messages as read and show a typing indicator during LLM latency.

**Secondary (pre-configured, switch by env var): Twilio Sandbox.** Use it when many unregistered judge phones must get replies (join QR on a slide). It is limited to 1 message per 3 s, 100 trial messages, no document filename, and the PDF must be served publicly through the tunnel.

**Last resort: built-in simulator** at `/sim` on the same pipeline, opened from localhost.

**Top demo-breaking gotchas:**
- Temporary token expiry
- Judge phone not on the allow-list, so the bot stays silent
- Pair rate limit or Twilio 1 message per 3 s when sending several replies in a row
- Media URL 5-minute expiry
- Signature validation failing behind a tunnel (wrong raw body / URL)
- Changing quick-tunnel URLs
- Twilio trial credits running out in rehearsal
- Twilio sandbox join expiring after 72 h
- Wi-Fi drop (bring a hotspot)
- Render free-tier sleep
- Secrets committed to the repo (keep `.env` gitignored so `git status` stays clean)
