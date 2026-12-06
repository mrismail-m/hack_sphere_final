# Grootiyana

Grootiyana helps kiryana and wholesale shops turn chat messages into orders and track them from confirmation to delivery. Customers can send text, voice notes, or photos of handwritten lists through the local chat simulator or the Baileys WhatsApp bridge. The agent can interpret Urdu, Roman Urdu, English, and messages that mix them.

Built by Adeel, Ubaid, and Ismail for HackSphere Round 2 at GDG On Campus COMSATS Attock.

## What you can do

- **Place an order in chat.** Ask for items by name, use local quantities such as `dedh dozen` or `paao`, or refer to a previous purchase. The agent matches items against the shop's catalog, asks one question at a time, and shows the total before the customer confirms.
- **Check stock, pricing, and credit.** The app checks availability and credit limits, applies bulk pricing, and can offer a substitute with the price difference. It sends unusual orders and requests that need a human decision to the owner.
- **Fulfill orders from a live dashboard.** Review open decisions, track packing and delivery, see low-stock alerts, and view daily sales. Edits before packing can produce a revised invoice. Edit requests at or after packing go to the owner for review.
- **Download invoices and reports.** Get versioned invoices in English or Urdu and export stock and sales or credit-ledger data as Excel or CSV files.

## Run the local demo

You’ll need Git, Python 3.12, and Node.js with npm. Add your own Groq and Gemini API keys to try live message extraction. The included seed data gives you a sample catalog, stock, and customer history.

Clone the repository and create a Python environment.

```sh
git clone https://github.com/mrismail-m/hack_sphere_final.git
cd hack_sphere_final
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on macOS or Linux, or `.\.venv\Scripts\Activate.ps1` in Windows PowerShell. Copy `.env.example` to `.env` and set the following values for the local demo.

```dotenv
APP_ENV=dev
CHANNELS=sim
DEMO_ADMIN_ENABLED=true
LOCAL_STT_ENABLED=false
GROQ_API_KEY=
GEMINI_API_KEY=
```

Fill in both key values in your local `.env`. With demo access enabled, run on the loopback address below and use the sample data.

Install the dependencies, build the dashboard, and start the app from the repository root.

```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m backend.app.cli seed
npm --prefix frontend ci
npm --prefix frontend run build
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

If Uvicorn reports `Accept failed on a socket` on Windows, append `--loop asyncio:SelectorEventLoop` to the startup command.

### Try an order

1. Open the [chat simulator](http://127.0.0.1:8000/sim) and select a seeded customer. Send `2 kg basmati chawal aur 1 dozen anday`, record a voice note, or upload a photo of a shopping list.
2. Answer any clarification, review the order total, and confirm the order.
3. Open the [owner dashboard](http://127.0.0.1:8000/board). Select the order to review its details and download an invoice, then use the board to update its fulfillment status. Use **Stock** and **Summary** to view inventory and sales.

## WhatsApp connections

The repository has two optional WhatsApp adapters. The Baileys bridge in [`baileys/`](baileys/) accepts text, voice notes, and images. The Meta WhatsApp Cloud API adapter in this version accepts incoming text messages. The local simulator works independently of both connections.

## Project structure

| Path | What’s inside |
| --- | --- |
| [`backend/app/`](backend/app/) | FastAPI, message processing, order rules, SQLite storage, invoices, and exports |
| [`frontend/`](frontend/) | React and TypeScript dashboard and chat simulator |
| [`seed/`](seed/) | Sample catalog, customers, and order history |
| [`tests/`](tests/) | Backend and order-flow tests |

Groq and Gemini interpret messages. The Python order engine calculates prices and handles stock, credit, and order status. See the [architecture notes](architecture.md) for the original technical design.
