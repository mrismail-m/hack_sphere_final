import { useEffect, useRef, useState } from 'react';
import { MessageCircle } from 'lucide-react';

const PROBLEM_WORDS =
  'Your kiryana & wholesale business is scattered across voice notes, handwritten parchis, WhatsApp chats, notebooks, and disconnected stock lists.'.split(
    ' '
  );

const RESOLVE_WORDS =
  'With Grootiyana, no more scattered parchis or missed edits. Just one connected store operation. From WhatsApp to the packing counter.'.split(
    ' '
  );

export function ProblemSection() {
  const trackRef = useRef<HTMLElement>(null);
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    const updateProgress = () => {
      const el = trackRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const totalScrollable = el.offsetHeight - window.innerHeight;
      if (totalScrollable <= 0) {
        setProgress(1);
        return;
      }
      const raw = -rect.top / totalScrollable;
      setProgress(Math.max(0, Math.min(1, raw)));
    };

    updateProgress();
    window.addEventListener('scroll', updateProgress, { passive: true });
    window.addEventListener('resize', updateProgress);
    return () => {
      window.removeEventListener('scroll', updateProgress);
      window.removeEventListener('resize', updateProgress);
    };
  }, []);

  const p1 = Math.max(0, Math.min(1, (progress - 0.04) / 0.40));
  const problemRevealedCount = Math.floor(p1 * PROBLEM_WORDS.length);
  const sublineVisible = progress >= 0.41;

  const cardsVisible = progress >= 0.44 && progress < 0.60;
  const phase1Active = progress < 0.60;

  const p3 = Math.max(0, Math.min(1, (progress - 0.62) / 0.34));
  const resolveRevealedCount = Math.floor(p3 * RESOLVE_WORDS.length);
  const phase3Active = progress >= 0.60;

  const cardTransition = (delayMs: number) => ({
    transitionDelay: cardsVisible ? `${delayMs}ms` : '0ms',
  });

  return (
    <section
      ref={trackRef}
      id="problem"
      className="relative h-[380vh] border-b border-[#e8e8ea] bg-white"
    >
      {/* Sticky 100vh Stage */}
      <div className="sticky top-0 flex h-screen w-full items-center justify-center overflow-hidden px-6">
        {/* Ambient gradient washes behind content — grow more visible on scroll */}
        <div
          style={{ opacity: Math.min(1, progress * 1.25) }}
          className="pointer-events-none absolute inset-0 flex items-center justify-center transition-opacity duration-200"
        >
          <div className="relative h-[580px] w-[740px]">
            <div className="absolute top-2 left-4 h-72 w-72 rounded-full bg-[#9bdb70]/45 blur-3xl" />
            <div className="absolute top-10 right-6 h-72 w-72 rounded-full bg-[#8bc5ff]/45 blur-3xl" />
            <div className="absolute bottom-2 left-1/4 h-72 w-72 rounded-full bg-[#b8a5f4]/50 blur-3xl" />
            <div className="absolute right-12 bottom-6 h-68 w-68 rounded-full bg-[#ffaa6b]/45 blur-3xl" />
          </div>
        </div>

        <div className="relative z-10 mx-auto w-full max-w-6xl">
          {/* STAGE 1: Problem Statement + Scattered Cards */}
          <div
            className={`relative py-16 transition-all duration-500 ${
              phase1Active
                ? 'pointer-events-auto translate-y-0 opacity-100'
                : 'pointer-events-none -translate-y-6 opacity-0'
            }`}
          >
            {/* Desktop/tablet scattered artefacts (balanced neutrals + soft pastel accents) */}
            <div className="pointer-events-none hidden md:block">
              {/* 1. Actual Microsoft Excel SVG Icon + Caption */}
              <div
                style={cardTransition(0)}
                className={`absolute -top-8 left-4 -rotate-6 flex flex-col items-center transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                <svg
                  viewBox="0 0 48 48"
                  className="h-14 w-14 drop-shadow-[0_8px_18px_rgba(0,0,0,0.14)]"
                  aria-hidden="true"
                >
                  <path fill="#185C37" d="M27 6h13a2 2 0 0 1 2 2v10H27V6z" />
                  <path fill="#21A366" d="M27 18h15v12H27V18z" />
                  <path fill="#107C41" d="M16 6h11v12H16V6z" />
                  <path fill="#33C481" d="M27 30h15v10a2 2 0 0 1-2 2H27V30z" />
                  <path fill="#185C37" d="M16 18h11v24H16V18z" />
                  <rect x="6" y="13" width="22" height="22" rx="3" fill="#107C41" />
                  <path
                    fill="#FFFFFF"
                    d="M12.2 18.5h2.7l2.2 3.8 2.2-3.8h2.6l-3.4 5.5 3.6 5.5h-2.7l-2.4-4-2.4 4h-2.6l3.6-5.5-3.4-5.5z"
                  />
                </svg>
                <span className="mt-1.5 rounded-md bg-white/95 px-2 py-0.5 font-mono text-[10px] font-medium text-black shadow-2xs">
                  stock_khata_v3.xlsx
                </span>
              </div>

              {/* 2. Neutral White + WhatsApp Teal unread orders */}
              <div
                style={cardTransition(80)}
                className={`absolute -top-10 left-[44%] rotate-2 rounded-full border border-[#e8e8ea] bg-white/95 px-3.5 py-2 text-[#17191d] shadow-[0_7px_20px_rgba(21,22,41,0.06)] backdrop-blur-md transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                <div className="flex items-center gap-2.5">
                  <div className="relative flex h-6 w-6 items-center justify-center rounded-full bg-[#008069] text-white">
                    <MessageCircle className="h-3.5 w-3.5" />
                    <span className="absolute -top-1.5 -right-2 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-600 px-1 text-[9px] font-bold text-white">
                      64
                    </span>
                  </div>
                  <span className="text-xs font-medium text-[#626773]">Unread orders</span>
                </div>
              </div>

              {/* 3. Soft Amber Sanity Question */}
              <div
                style={cardTransition(150)}
                className={`absolute -top-2 right-0 max-w-[215px] rotate-3 rounded-2xl rounded-br-xs border border-[#ebd7b7] bg-[#f9f2e7]/95 px-4 py-2.5 text-left text-xs font-medium text-[#6b4e23] shadow-[0_7px_20px_rgba(21,22,41,0.06)] backdrop-blur-md transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                &ldquo;500 kg cheeni—did they mean 5 kg?&rdquo;
              </div>

              {/* 4. Crisp White + Sky accent Stock Question */}
              <div
                style={cardTransition(220)}
                className={`absolute top-1/2 -left-2 max-w-[195px] -translate-y-1/2 -rotate-3 rounded-2xl rounded-bl-xs border border-[#cde3f5] bg-[#f4f9fe]/95 px-3.5 py-2 text-left text-xs font-medium text-[#213d54] shadow-[0_7px_20px_rgba(21,22,41,0.06)] backdrop-blur-md transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                &ldquo;Is Olper&apos;s 1L in stock or out?&rdquo;
              </div>

              {/* 5. Soft Lavender Packed Edit Question */}
              <div
                style={cardTransition(280)}
                className={`absolute top-[46%] -right-2 max-w-[195px] rotate-2 rounded-2xl rounded-bl-xs border border-[#dfd5fb] bg-[#f7f3ff]/95 px-3.5 py-2 text-left text-xs font-medium text-[#33294b] shadow-[0_7px_20px_rgba(21,22,41,0.06)] backdrop-blur-md transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                &ldquo;Can I change rice to 5 kg after packing?&rdquo;
              </div>

              {/* 6. Actual PDF Document SVG Icon + Caption */}
              <div
                style={cardTransition(340)}
                className={`absolute -bottom-12 left-8 rotate-3 flex flex-col items-center transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                <svg
                  viewBox="0 0 48 48"
                  className="h-14 w-14 drop-shadow-[0_8px_18px_rgba(0,0,0,0.14)]"
                  aria-hidden="true"
                >
                  <path
                    fill="#FFFFFF"
                    stroke="#E5E7EB"
                    strokeWidth="1.5"
                    d="M11 6h18l10 10v24a2 2 0 0 1-2 2H11a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z"
                  />
                  <path fill="#E5E7EB" d="M29 6l10 10H31a2 2 0 0 1-2-2V6z" />
                  <rect x="6" y="25" width="32" height="12" rx="2.5" fill="#DC2626" />
                  <text
                    x="22"
                    y="33.5"
                    textAnchor="middle"
                    fill="#FFFFFF"
                    fontSize="8.5"
                    fontWeight="700"
                    fontFamily="sans-serif"
                  >
                    PDF
                  </text>
                  <path
                    fill="none"
                    stroke="#9CA3AF"
                    strokeWidth="1.5"
                    strokeLinecap="round"
                    d="M15 16h9M15 20h14"
                  />
                </svg>
                <span className="mt-1.5 rounded-md bg-white/95 px-2 py-0.5 font-mono text-[10px] font-medium text-black shadow-2xs">
                  Invoice_104_manual.pdf
                </span>
              </div>

              {/* 7. Crisp White Udhaar Bubble */}
              <div
                style={cardTransition(400)}
                className={`absolute -bottom-12 left-[38%] -rotate-2 rounded-full border border-[#e8e8ea] bg-white/95 px-4 py-2.5 text-xs font-medium text-[#17191d] shadow-[0_7px_20px_rgba(21,22,41,0.06)] backdrop-blur-md transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                &ldquo;Did Tariq pay Rs 1,200 or is it on udhaar?&rdquo;
              </div>

              {/* 8. Stacked Parchi Image Thumbnails */}
              <div
                style={cardTransition(460)}
                className={`absolute -bottom-10 right-4 flex items-end transition-all duration-500 ${
                  cardsVisible
                    ? 'translate-y-0 scale-100 opacity-100'
                    : 'translate-y-4 scale-90 opacity-0'
                }`}
              >
                <div className="-mr-5 -rotate-6 rounded-lg border border-[#e8e8ea] bg-white p-1.5 shadow-md">
                  <div className="flex h-14 w-14 flex-col justify-between rounded bg-[#faf7f0] p-1.5">
                    <span className="self-start rounded bg-[#826338]/15 px-1 text-[7px] font-bold text-[#826338]">
                      JPG
                    </span>
                    <div className="space-y-1">
                      <span className="block h-1 w-full rounded bg-[#d9cbb0]" />
                      <span className="block h-1 w-4/5 rounded bg-[#d9cbb0]" />
                      <span className="block h-1 w-3/5 rounded bg-[#d9cbb0]" />
                    </div>
                  </div>
                  <p className="mt-1 text-center font-mono text-[8px] text-[#626773]">parchi_1</p>
                </div>
                <div className="rotate-3 rounded-lg border border-[#b7dec3] bg-white p-1.5 shadow-md">
                  <div className="flex h-14 w-14 flex-col justify-between rounded bg-[#eaf8ef] p-1.5">
                    <span className="self-start rounded bg-[#008069]/15 px-1 text-[7px] font-bold text-[#008069]">
                      IMG
                    </span>
                    <div className="space-y-1">
                      <span className="block h-1 w-full rounded bg-[#9dd4b0]" />
                      <span className="block h-1 w-3/4 rounded bg-[#9dd4b0]" />
                      <span className="block h-1 w-4/5 rounded bg-[#9dd4b0]" />
                    </div>
                  </div>
                  <p className="mt-1 text-center font-mono text-[8px] text-[#355d45]">parchi_2</p>
                </div>
              </div>
            </div>

            {/* Center Problem Statement */}
            <div className="relative z-10 mx-auto max-w-3xl px-8 py-14 text-center md:px-16">
              <h2
                style={{ fontFamily: "'Plus Jakarta Sans', sans-serif" }}
                className="text-3xl font-normal tracking-[-0.025em] sm:text-4xl lg:text-[40px] lg:leading-[1.2]"
              >
                {PROBLEM_WORDS.map((word, idx) => (
                  <span
                    key={idx}
                    className={`inline-block mr-[0.26em] transition-opacity duration-300 ${
                      idx < problemRevealedCount
                        ? 'text-black opacity-100'
                        : 'text-black opacity-0'
                    }`}
                  >
                    {word}
                  </span>
                ))}
              </h2>
              <p
                className={`mt-5 text-lg font-medium text-black/75 transition-all duration-500 sm:text-xl ${
                  sublineVisible ? 'translate-y-0 opacity-100' : 'translate-y-2 opacity-0'
                }`}
              >
                Too much slipping through the cracks.
              </p>
            </div>

            {/* Mobile artefact grid */}
            <div
              className={`mt-4 grid grid-cols-1 gap-3 transition-all duration-500 sm:grid-cols-2 md:hidden ${
                cardsVisible ? 'translate-y-0 opacity-100' : 'translate-y-4 opacity-0'
              }`}
            >
              <div className="flex items-center gap-2.5 rounded-xl border border-[#e8e8ea] bg-white/85 px-3.5 py-2.5 text-xs backdrop-blur-md">
                <span className="rounded bg-[#217346] px-1.5 py-0.5 text-[9px] font-bold text-white">
                  XLS
                </span>
                <span className="font-mono font-medium">stock_khata_v3.xlsx</span>
              </div>
              <div className="flex items-center gap-2.5 rounded-xl border border-[#e8e8ea] bg-white/85 px-3.5 py-2.5 text-xs backdrop-blur-md">
                <MessageCircle className="h-4 w-4 text-[#008069]" />
                <span className="font-medium">64 unread voice notes &amp; chats</span>
              </div>
            </div>
          </div>

          {/* STAGE 2: Resolve Statement */}
          <div
            className={`absolute inset-0 flex items-center justify-center px-4 text-center transition-all duration-500 ${
              phase3Active
                ? 'pointer-events-auto translate-y-0 opacity-100'
                : 'pointer-events-none translate-y-6 opacity-0'
            }`}
          >
            <p
              style={{ fontFamily: "'Plus Jakarta Sans', sans-serif" }}
              className="mx-auto max-w-3xl text-3xl font-medium tracking-[-0.025em] sm:text-4xl lg:text-[42px] lg:leading-[1.22]"
            >
              {RESOLVE_WORDS.map((word, idx) => (
                <span
                  key={idx}
                  className={`inline-block mr-[0.26em] transition-opacity duration-300 ${
                    idx < resolveRevealedCount
                      ? 'text-black opacity-100'
                      : 'text-black opacity-0'
                  }`}
                >
                  {word}
                </span>
              ))}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
