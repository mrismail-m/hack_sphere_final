import { ArrowRight, MessageSquare } from 'lucide-react';
import { CloudShader } from '@/components/ui/cloud-shader';

interface CtaFooterSectionProps {
  onNavigate?: (route: 'board' | 'sim') => void;
}

export function CtaFooterSection({ onNavigate }: CtaFooterSectionProps) {
  return (
    <>
      {/* CTA Section with CloudShader Background */}
      <section className="relative overflow-hidden py-24 lg:py-28">
        <CloudShader
          className="pointer-events-none !absolute inset-0 z-0 h-full w-full"
          speed={0.75}
          count={6}
          skyTopColor="#5a94d8"
          skyBottomColor="#d6e9f8"
          cloudColor="#fbf8f2"
        />
        {/* Soft top & bottom fades into white */}
        <div className="pointer-events-none absolute inset-x-0 top-0 z-0 h-24 bg-gradient-to-b from-white to-transparent" />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 z-0 h-24 bg-gradient-to-t from-white to-transparent" />

        <div className="relative z-10 mx-auto max-w-6xl px-6">
          {/* Glassy CTA Card */}
          <div className="mx-auto max-w-3xl rounded-3xl border border-white/75 bg-white/40 px-8 py-12 text-center shadow-[0_24px_64px_rgba(23,25,29,0.12)] ring-1 ring-inset ring-white/60 backdrop-blur-2xl sm:px-12 sm:py-14">
            <h2
              style={{ fontFamily: "'Plus Jakarta Sans', sans-serif" }}
              className="text-3xl font-medium tracking-[-0.025em] text-[#111318] sm:text-4xl"
            >
              One WhatsApp number. Every order verified.
            </h2>
            <p className="mx-auto mt-3.5 max-w-xl text-sm leading-relaxed text-[#272b36] sm:text-base">
              Launch the Owner Dashboard to track live orders and risk decisions, or test a mixed
              Roman Urdu message in the simulator.
            </p>

            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <button
                type="button"
                onClick={() => onNavigate?.('board')}
                style={{
                  background:
                    'radial-gradient(ellipse at 10% 0%, #f9dbd3, transparent 68%), linear-gradient(135deg, #ffaa6b, #ef8d42)',
                  color: '#402710',
                }}
                className="inline-flex h-11 items-center gap-2 rounded-full border border-white/70 px-6 text-sm font-semibold shadow-sm transition-opacity hover:opacity-90"
              >
                <span>Open Owner Dashboard</span>
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => onNavigate?.('sim')}
                className="inline-flex h-11 items-center gap-2 rounded-full border border-white/80 bg-white/60 px-6 text-sm font-medium text-[#17191d] backdrop-blur-md transition-colors hover:bg-white/80"
              >
                <MessageSquare className="h-4 w-4 text-[#465439]" />
                <span>Try Chat Simulator</span>
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* 100% Width Glassy Footer on clean white canvas (no CloudShader) */}
      <footer className="relative w-full overflow-hidden border-t border-[#e8e8ea] bg-white/75 backdrop-blur-2xl">
        {/* Subtle ambient washes for glassmorphism */}
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="h-48 w-[36rem] rounded-full bg-[#b8d0c4]/30 blur-3xl" />
        </div>

        <div className="relative z-10 mx-auto max-w-6xl px-6 pt-10 pb-6">
          <div className="flex flex-col items-start justify-between gap-4 border-b border-[#e8e8ea] pb-6 text-xs text-[#626773] sm:flex-row sm:items-center">
            <p className="font-medium text-[#17191d]">
              WhatsApp Kiryana &amp; Wholesale Operations
            </p>
            <nav className="flex flex-wrap items-center gap-6 font-medium">
              <a href="#problem" className="transition-colors hover:text-[#17191d]">
                Problem
              </a>
              <a href="#architecture" className="transition-colors hover:text-[#17191d]">
                Architecture
              </a>
              <button
                type="button"
                onClick={() => onNavigate?.('board')}
                className="transition-colors hover:text-[#17191d]"
              >
                Dashboard
              </button>
              <button
                type="button"
                onClick={() => onNavigate?.('sim')}
                className="transition-colors hover:text-[#17191d]"
              >
                Simulator
              </button>
            </nav>
          </div>

          {/* Big Glassy Brand Logo */}
          <div className="pt-8 pb-3 text-center select-none">
            <p
              style={{ fontFamily: "'Syne', sans-serif" }}
              className="text-[clamp(2.6rem,10.2vw,8.2rem)] leading-[1.06] font-extrabold tracking-[-0.04em] text-[#17191d]/90"
            >
              Grootiyana
            </p>
          </div>
        </div>
      </footer>
    </>
  );
}
