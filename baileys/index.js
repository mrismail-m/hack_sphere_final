import fs from "node:fs";
import express from "express";
import pino from "pino";
import QRCode from "qrcode";
import qrcode from "qrcode-terminal";
import makeWASocket, {
  DisconnectReason,
  downloadMediaMessage,
  useMultiFileAuthState,
} from "@whiskeysockets/baileys";

const PORT = Number(process.env.BAILEYS_PORT || 3001);
const BACKEND_WEBHOOK = process.env.BACKEND_WEBHOOK || "http://127.0.0.1:8000/webhook/baileys";

const app = express();
app.use(express.json({ limit: "15mb" }));

let sock = null;
let connected = false;
let latestQr = null;
const JID_MAP_PATH = "./jid_map.json";
const jidByE164 = new Map(
  fs.existsSync(JID_MAP_PATH)
    ? Object.entries(JSON.parse(fs.readFileSync(JID_MAP_PATH, "utf8")))
    : [],
);

function saveJid(e164, jid) {
  jidByE164.set(e164, jid);
  fs.writeFileSync(JID_MAP_PATH, JSON.stringify(Object.fromEntries(jidByE164)));
}

function toJid(e164) {
  if (jidByE164.has(e164)) return jidByE164.get(e164);
  const digits = String(e164).replace(/[^0-9]/g, "");
  // WhatsApp @lid identifiers are typically 14-15+ digits and not valid E.164 phone numbers
  if (digits.length >= 14 && !digits.startsWith("92")) return `${digits}@lid`;
  return `${digits}@s.whatsapp.net`;
}

function jidToE164(jid) {
  const digits = String(jid || "").split("@")[0].split(":")[0].replace(/[^0-9]/g, "");
  return digits ? `+${digits}` : "";
}

async function startSocket() {
  const { state, saveCreds } = await useMultiFileAuthState("./auth_info");
  sock = makeWASocket({
    auth: state,
    logger: pino({ level: "silent" }),
    printQRInTerminal: false,
  });

  sock.ev.on("creds.update", saveCreds);

  sock.ev.on("connection.update", async ({ connection, lastDisconnect, qr }) => {
    if (qr) {
      latestQr = qr;
      connected = false;
      await QRCode.toFile("./qr.png", qr, { width: 420, margin: 2 });
      console.log("\nQR saved to baileys/qr.png (also at http://127.0.0.1:" + PORT + "/qr.png)");
      qrcode.generate(qr, { small: true });
    }
    if (connection === "open") {
      connected = true;
      latestQr = null;
      console.log("Baileys connected to WhatsApp.");
    }
    if (connection === "close") {
      connected = false;
      const code = lastDisconnect?.error?.output?.statusCode;
      if (code !== DisconnectReason.loggedOut) {
        setTimeout(startSocket, 2000);
      }
    }
  });

  sock.ev.on("messages.upsert", async ({ messages, type }) => {
    if (type !== "notify") return;
    for (const msg of messages) {
      if (!msg.message || msg.key.fromMe) continue;
      const remoteJid = msg.key.remoteJid || "";
      if (remoteJid.endsWith("@g.us") || remoteJid === "status@broadcast") continue;

      const phoneJid =
        remoteJid.endsWith("@lid") && msg.key.remoteJidAlt
          ? msg.key.remoteJidAlt
          : remoteJid;
      const senderE164 = jidToE164(phoneJid);
      if (!senderE164) continue;
      saveJid(senderE164, remoteJid);
      console.log(`Inbound from ${senderE164} (jid=${remoteJid})`);

      const m = msg.message;
      let msgType = "text";
      let text =
        m.conversation ||
        m.extendedTextMessage?.text ||
        m.imageMessage?.caption ||
        null;
      let mediaBase64 = null;
      let mediaMime = null;
      let interactiveId = null;
      let interactiveTitle = null;

      if (m.buttonsResponseMessage) {
        msgType = "interactive";
        interactiveId = m.buttonsResponseMessage.selectedButtonId;
        interactiveTitle = m.buttonsResponseMessage.selectedDisplayText;
      } else if (m.listResponseMessage) {
        msgType = "interactive";
        interactiveId = m.listResponseMessage.singleSelectReply?.selectedRowId;
        interactiveTitle = m.listResponseMessage.title;
      } else if (m.audioMessage) {
        msgType = "audio";
        mediaMime = m.audioMessage.mimetype || "audio/ogg";
        const buf = await downloadMediaMessage(msg, "buffer", {});
        mediaBase64 = buf.toString("base64");
      } else if (m.imageMessage) {
        msgType = "image";
        mediaMime = m.imageMessage.mimetype || "image/jpeg";
        const buf = await downloadMediaMessage(msg, "buffer", {});
        mediaBase64 = buf.toString("base64");
      } else if (!text) {
        msgType = "unsupported";
      }

      try {
        await fetch(BACKEND_WEBHOOK, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            provider_msg_id: msg.key.id,
            sender_e164: senderE164,
            timestamp: Number(msg.messageTimestamp) || Math.floor(Date.now() / 1000),
            type: msgType,
            text,
            media_base64: mediaBase64,
            media_mime: mediaMime,
            interactive_id: interactiveId,
            interactive_title: interactiveTitle,
          }),
        });
      } catch (err) {
        console.error("Failed to forward message to backend:", err.message);
      }
    }
  });
}

app.get("/status", (_req, res) => {
  res.json({ connected, qr: latestQr });
});

app.get("/qr.png", async (_req, res) => {
  if (!latestQr) return res.status(404).send("No active QR");
  const buf = await QRCode.toBuffer(latestQr, { width: 420, margin: 2 });
  res.type("image/png").send(buf);
});

app.post("/send", async (req, res) => {
  if (!sock || !connected) {
    return res.status(503).json({ error: "Baileys socket not connected" });
  }
  const { to_e164, text, document_base64, filename, caption } = req.body || {};
  if (!to_e164) return res.status(400).json({ error: "Missing to_e164" });
  const jid = toJid(to_e164);
  console.log(`Outbound to ${to_e164} (jid=${jid}): ${String(text || "").slice(0, 60)}`);

  try {
    let sent;
    if (document_base64) {
      sent = await sock.sendMessage(jid, {
        document: Buffer.from(document_base64, "base64"),
        mimetype: "application/pdf",
        fileName: filename || "invoice.pdf",
        caption: caption || text || "",
      });
    } else {
      sent = await sock.sendMessage(jid, { text: text || "" });
    }
    return res.json({ ok: true, provider_msg_id: sent?.key?.id || null });
  } catch (err) {
    return res.status(500).json({ error: err.message });
  }
});

app.listen(PORT, "127.0.0.1", () => {
  console.log(`Baileys bridge listening on http://127.0.0.1:${PORT}`);
  startSocket();
});
