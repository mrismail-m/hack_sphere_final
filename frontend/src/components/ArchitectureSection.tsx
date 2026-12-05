import { Activity, Cpu, Database, Layers, ShieldCheck, Webhook } from 'lucide-react';

const LEFT_CARDS = [
  {
    step: '01',
    title: 'Channel Adapters & Dedupe',
    body: 'Meta Cloud API, Twilio sandbox, and /sim share one IncomingMessage contract with provider_msg_id transport deduplication.',
    icon: Webhook,
  },
  {
    step: '02',
    title: 'Multimodal Extraction',
    body: 'Groq whisper-large-v3 and Gemini Flash-Lite transcribe mixed Urdu/Roman Urdu voice notes and parchi photos into strict JSON with zero money fields.',
    icon: Cpu,
  },
  {
    step: '03',
    title: 'Customer Memory & Aliases',
    body: 'SQLite WAL stores past baskets for "the usual" and persists owner SKU corrections directly to a lookup table instead of bloating prompts.',
    icon: Database,
  },
];

const RIGHT_CARDS = [
  {
    step: '04',
    title: 'Deterministic Math Engine',
    body: 'Python + Pydantic v2 calculates all prices in integer paisa, normalizes dedh/paao/darjan, applies bulk tiers, and updates stock deltas.',
    icon: Layers,
  },
  {
    step: '05',
    title: 'Risk Guardrails & FSM',
    body: 'Hand-written state machine asks one question at a time and routes QTY_SANITY, DUPLICATE_90S, NEW_NUMBER_CREDIT, and packed edits to the owner.',
    icon: ShieldCheck,
  },
  {
    step: '06',
    title: 'Honest Trace & Outputs',
    body: 'Logs real provider token counts per span, pushes live SSE updates to the board, and exports Playwright EN/UR PDF invoices and ledgers.',
    icon: Activity,
  },
];

const HARNESS_PATHS = [
  // Left 3 cards -> center hub (200, 220)
  'M 0,68 C 95,68 105,220 170,220',
  'M 0,220 L 170,220',
  'M 0,372 C 95,372 105,220 170,220',
  // Center hub (230, 220) -> Right 3 cards
  'M 230,220 C 295,220 305,68 400,68',
  'M 230,220 L 400,220',
  'M 230,220 C 295,220 305,372 400,372',
];

export function ArchitectureSection() {
  return (
    <section
      id="architecture"
      className="relative overflow-hidden border-b border-[#e8e8ea] bg-white py-20 lg:py-28"
    >
      {/* Ambient soft color washes behind the glass */}
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
        <div className="relative h-[500px] w-[520px]">
          <div className="absolute top-8 left-6 h-56 w-56 rounded-full bg-[#b8d0c4]/55 blur-3xl" />
          <div className="absolute right-4 bottom-8 h-60 w-60 rounded-full bg-[#b8a5f4]/40 blur-3xl" />
          <div className="absolute top-1/2 left-1/2 h-48 w-48 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#ffaa6b]/30 blur-3xl" />
        </div>
      </div>

      <div className="relative z-10 mx-auto max-w-6xl px-6">
        {/* Section Header */}
        <div className="mx-auto mb-14 max-w-2xl text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#626773]">
            Technical Architecture
          </p>
          <h2
            style={{ fontFamily: "'Plus Jakarta Sans', sans-serif" }}
            className="mt-3 text-3xl font-medium tracking-[-0.025em] text-[#17191d] sm:text-4xl"
          >
            LLM proposes. Deterministic code disposes.
          </h2>
        </div>

        {/* 3-Column Layout: Left Glass Cards | Middle Harness + Shiny Lines | Right Glass Cards */}
        <div className="relative grid grid-cols-1 items-center gap-6 lg:grid-cols-3 lg:gap-0">
          {/* Left Column Glassy Cards */}
          <div className="relative z-10 space-y-4">
            {LEFT_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.step}
                  className="rounded-2xl border border-white/80 bg-white/45 p-5 shadow-[0_8px_32px_rgba(23,25,29,0.06)] ring-1 ring-inset ring-white/60 backdrop-blur-xl"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/70 bg-white/60 text-[#465439]">
                      <Icon className="h-4 w-4" />
                    </div>
                    <span className="font-mono text-[11px] font-medium text-[#626773]">
                      {card.step}
                    </span>
                  </div>
                  <h3 className="mt-3 text-sm font-semibold text-[#17191d]">{card.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#626773]">{card.body}</p>
                </div>
              );
            })}
          </div>

          {/* Middle Column: Abstract Glass Harness + White Shiny Connecting Lines */}
          <div className="relative hidden h-[440px] items-center justify-center lg:flex">
            {/* Shiny SVG Harness Lines connecting all 6 cards to center hub */}
            <svg
              viewBox="0 0 400 440"
              preserveAspectRatio="none"
              className="pointer-events-none absolute inset-0 h-full w-full overflow-visible"
              aria-hidden="true"
            >
              <defs>
                <filter id="white-glow" x="-20%" y="-20%" width="140%" height="140%">
                  <feGaussianBlur stdDeviation="2.5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>

              {HARNESS_PATHS.map((d, idx) => (
                <g key={idx}>
                  {/* Subtle base glass track */}
                  <path
                    d={d}
                    fill="none"
                    stroke="rgba(23, 25, 29, 0.08)"
                    strokeWidth="2"
                  />
                  {/* White shiny core line */}
                  <path
                    d={d}
                    fill="none"
                    stroke="rgba(255, 255, 255, 0.92)"
                    strokeWidth="1.5"
                    filter="url(#white-glow)"
                  />
                  {/* Animated white shine pulse traveling along the harness */}
                  <path
                    d={d}
                    fill="none"
                    stroke="#ffffff"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    strokeDasharray="24 180"
                    filter="url(#white-glow)"
                  >
                    <animate
                      attributeName="stroke-dashoffset"
                      from="204"
                      to="0"
                      dur={`${2.4 + (idx % 3) * 0.4}s`}
                      repeatCount="indefinite"
                    />
                  </path>
                </g>
              ))}
            </svg>

            {/* Single Glassy Sphere Harness Hub */}
            <div
              style={{
                background:
                  'radial-gradient(circle at 30% 28%, rgba(255,255,255,0.95) 0%, rgba(255,255,255,0.45) 48%, rgba(184,208,196,0.28) 100%)',
              }}
              className="relative z-10 flex h-36 w-36 flex-col items-center justify-center rounded-full border border-white/90 px-4 text-center shadow-[0_20px_50px_rgba(23,25,29,0.1)] ring-1 ring-inset ring-white/80 backdrop-blur-2xl"
            >
              <span
                style={{ fontFamily: "'Syne', sans-serif" }}
                className="text-sm font-bold tracking-tight text-[#17191d]"
              >
                Grootiyana
              </span>
            </div>
          </div>

          {/* Right Column Glassy Cards */}
          <div className="relative z-10 space-y-4">
            {RIGHT_CARDS.map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.step}
                  className="rounded-2xl border border-white/80 bg-white/45 p-5 shadow-[0_8px_32px_rgba(23,25,29,0.06)] ring-1 ring-inset ring-white/60 backdrop-blur-xl"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/70 bg-white/60 text-[#465439]">
                      <Icon className="h-4 w-4" />
                    </div>
                    <span className="font-mono text-[11px] font-medium text-[#626773]">
                      {card.step}
                    </span>
                  </div>
                  <h3 className="mt-3 text-sm font-semibold text-[#17191d]">{card.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#626773]">{card.body}</p>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
