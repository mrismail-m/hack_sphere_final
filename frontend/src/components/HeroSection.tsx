import { type DragEvent, type ReactNode, useEffect, useRef, useState } from 'react';
import { CloudShader } from '@/components/ui/cloud-shader';
import {
  Activity,
  ArrowLeft,
  BatteryFull,
  Camera,
  Check,
  CheckCheck,
  FileText,
  LayoutGrid,
  Mic,
  MoreVertical,
  Package,
  Paperclip,
  Phone,
  Play,
  ShieldAlert,
  Smile,
  Store,
  Video,
  Wifi,
} from 'lucide-react';

interface HeroSectionProps {
  onNavigate?: (route: 'board' | 'sim') => void;
}

type KanbanCol = 'new' | 'clarify' | 'packed' | 'delivered';

interface KanbanCard {
  id: string;
  customer: string;
  items: string;
  total: string;
  col: KanbanCol;
  tag?: string;
}

const HEADING_WORDS = ['You', 'have', 'better', 'things', 'to', 'do.'];

const WAVEFORM_BARS = [
  3, 6, 9, 5, 11, 8, 4, 10, 12, 7, 5, 9, 11, 6, 4, 8, 10, 7, 5, 8, 6, 4, 3,
];

const INITIAL_CARDS: KanbanCard[] = [
  {
    id: '#103',
    customer: 'Bilal Traders',
    items: '10 kg Basmati, 5 kg Sugar',
    total: 'Rs 3,740',
    col: 'packed',
    tag: 'Bulk',
  },
  {
    id: '#102',
    customer: 'Ayesha K.',
    items: '2 dz Eggs, 4 pack Tarang',
    total: 'Rs 1,800',
    col: 'delivered',
  },
  {
    id: '#105',
    customer: 'Usman Store',
    items: 'Rs 18,000 Credit Order',
    total: 'Rs 18,000',
    col: 'clarify',
    tag: 'New #',
  },
];

function WhatsAppPhoneFrame({
  name,
  subtitle,
  scrollTrigger,
  children,
}: {
  name: string;
  subtitle: string;
  scrollTrigger: number;
  children: ReactNode;
}) {
  const chatRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = chatRef.current;
    if (!el) return;
    if (scrollTrigger <= 1) {
      el.scrollTo({ top: 0, behavior: 'auto' });
    } else {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    }
  }, [scrollTrigger]);

  return (
    <div className="h-[520px] w-[275px] shrink-0 rounded-[38px] border-[6px] border-[#17191d] bg-[#17191d] p-1.5 shadow-[0_24px_60px_rgba(21,22,41,0.16)] sm:w-[285px]">
      <div className="flex h-full flex-col overflow-hidden rounded-[32px] bg-[#efeae2]">
        {/* Mobile Status Bar + Dynamic Island */}
        <div className="flex items-center justify-between bg-[#008069] px-5 pt-2.5 pb-1 text-[10px] font-semibold text-white">
          <span>9:41</span>
          <div className="h-4 w-20 rounded-full bg-[#17191d]" />
          <div className="flex items-center gap-1">
            <Wifi className="h-3 w-3" />
            <BatteryFull className="h-3.5 w-3.5" />
          </div>
        </div>

        {/* WhatsApp Light Top App Bar */}
        <div className="flex items-center justify-between bg-[#008069] px-2.5 py-2 text-white shadow-xs">
          <div className="flex items-center gap-1.5 text-left">
            <ArrowLeft className="h-4 w-4 shrink-0" />
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-[#008069]">
              <Store className="h-4 w-4" />
            </div>
            <div className="leading-tight">
              <p className="text-[13px] font-semibold">{name}</p>
              <p className="text-[10px] text-emerald-100">{subtitle}</p>
            </div>
          </div>
          <div className="flex items-center gap-3 pr-1">
            <Video className="h-4 w-4" />
            <Phone className="h-3.5 w-3.5" />
            <MoreVertical className="h-4 w-4" />
          </div>
        </div>

        {/* Chat Area (WhatsApp Light Wallpaper) */}
        <div
          ref={chatRef}
          className="no-scrollbar flex-1 space-y-2.5 overflow-y-auto px-3 py-2.5 text-left"
          style={{
            backgroundImage:
              'radial-gradient(rgba(120, 113, 108, 0.14) 1px, transparent 1px)',
            backgroundSize: '14px 14px',
          }}
        >
          <div className="flex justify-center">
            <span className="rounded-md bg-white/90 px-2.5 py-0.5 text-[9px] font-medium uppercase tracking-wide text-stone-500 shadow-2xs">
              Today
            </span>
          </div>
          {children}
        </div>

        {/* WhatsApp Light Bottom Input Bar */}
        <div className="flex items-center gap-1.5 bg-[#efeae2] px-2 py-2">
          <div className="flex flex-1 items-center justify-between rounded-full bg-white px-3 py-1.5 text-stone-400 shadow-2xs">
            <div className="flex items-center gap-2">
              <Smile className="h-4 w-4" />
              <span className="text-xs">Message</span>
            </div>
            <div className="flex items-center gap-2.5">
              <Paperclip className="h-3.5 w-3.5 -rotate-45" />
              <Camera className="h-3.5 w-3.5" />
            </div>
          </div>
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#00a884] text-white shadow-xs">
            <Mic className="h-4 w-4" />
          </div>
        </div>

        {/* Home Indicator */}
        <div className="flex justify-center bg-[#efeae2] pb-1.5">
          <div className="h-1 w-24 rounded-full bg-stone-400/60" />
        </div>
      </div>
    </div>
  );
}

const COLUMNS: { key: KanbanCol; label: string; dot: string }[] = [
  { key: 'new', label: 'New', dot: 'bg-[#82a798]' },
  { key: 'clarify', label: 'Clarify', dot: 'bg-amber-400' },
  { key: 'packed', label: 'Packed', dot: 'bg-sky-400' },
  { key: 'delivered', label: 'Delivered', dot: 'bg-emerald-400' },
];

function OwnerMacWindow({
  centerStep,
  milkChoice,
}: {
  centerStep: number;
  milkChoice: 'tarang' | 'skip' | null;
}) {
  const [cards, setCards] = useState<KanbanCard[]>(INITIAL_CARDS);
  const [draggedId, setDraggedId] = useState<string | null>(null);
  const [dragOverCol, setDragOverCol] = useState<KanbanCol | null>(null);

  const orderConfirmed = centerStep >= 5;
  const orderTotal = milkChoice === 'skip' ? 'Rs 1,180' : 'Rs 1,450';

  useEffect(() => {
    setCards((prev) => {
      const without104 = prev.filter((c) => c.id !== '#104');
      if (centerStep < 3) return without104;

      const existing104 = prev.find((c) => c.id === '#104');
      const targetCol: KanbanCol =
        existing104 && (existing104.col === 'packed' || existing104.col === 'delivered')
          ? existing104.col
          : orderConfirmed
            ? 'new'
            : 'clarify';

      const live104: KanbanCard = {
        id: '#104',
        customer: 'Tariq M.',
        items:
          orderConfirmed && milkChoice !== 'skip'
            ? '2 kg Basmati, 1.5 dz Eggs, 1 Tarang'
            : '2 kg Basmati, 1.5 dz Eggs',
        total: orderConfirmed ? orderTotal : 'Rs 1,180',
        col: targetCol,
        tag: orderConfirmed ? 'v1 PDF' : 'Tarang sub?',
      };

      return [live104, ...without104];
    });
  }, [centerStep, orderConfirmed, orderTotal, milkChoice]);

  const handleDragStart = (e: DragEvent<HTMLDivElement>, id: string) => {
    setDraggedId(id);
    e.dataTransfer.effectAllowed = 'move';
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>, targetCol: KanbanCol) => {
    e.preventDefault();
    if (!draggedId) return;
    setCards((prev) =>
      prev.map((c) => (c.id === draggedId ? { ...c, col: targetCol } : c))
    );
    setDraggedId(null);
    setDragOverCol(null);
  };

  return (
    <div className="flex h-[520px] w-full flex-col overflow-hidden rounded-[14px] border border-[#e8e8ea] bg-white/90 shadow-[0_24px_60px_rgba(21,22,41,0.12)] backdrop-blur-xl">
      {/* Authentic macOS Titlebar */}
      <div className="relative flex h-10 shrink-0 items-center justify-center border-b border-[#e8e8ea] bg-[#f3f3f1]/90 px-3.5">
        <div className="absolute left-3.5 flex items-center gap-2">
          <span className="h-3 w-3 rounded-full border border-black/15 bg-[#ff5f57]" />
          <span className="h-3 w-3 rounded-full border border-black/15 bg-[#febc2e]" />
          <span className="h-3 w-3 rounded-full border border-black/15 bg-[#28c840]" />
        </div>
        <span className="text-[12px] font-semibold tracking-tight text-[#17191d]">
          Grootiyana
        </span>
      </div>

      {/* macOS Sidebar + Main Content Split */}
      <div className="flex flex-1 overflow-hidden">
        {/* Translucent macOS Sidebar */}
        <aside className="hidden w-[132px] shrink-0 flex-col justify-between border-r border-[#e8e8ea] bg-[#f3f3f1]/70 p-2.5 text-left sm:flex">
          <div>
            <p className="px-2 pb-1.5 text-[9px] font-semibold uppercase tracking-wider text-[#626773]">
              Operations
            </p>
            <nav className="space-y-0.5 text-[11px]">
              <div className="flex items-center gap-2 rounded-md bg-[#eeedf1] px-2 py-1.5 font-medium text-[#17191d]">
                <LayoutGrid className="h-3.5 w-3.5 text-[#465439]" />
                <span>Board</span>
              </div>
              <div className="flex items-center justify-between rounded-md px-2 py-1.5 text-[#626773]">
                <span className="flex items-center gap-2">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  <span>Decisions</span>
                </span>
                <span className="rounded bg-[#f3e9d8] px-1 text-[9px] font-semibold text-[#826338]">
                  1
                </span>
              </div>
              <div className="flex items-center gap-2 rounded-md px-2 py-1.5 text-[#626773]">
                <Package className="h-3.5 w-3.5" />
                <span>Stock</span>
              </div>
              <div className="flex items-center gap-2 rounded-md px-2 py-1.5 text-[#626773]">
                <Activity className="h-3.5 w-3.5" />
                <span>Trace</span>
              </div>
            </nav>
          </div>

          <div />
        </aside>

        {/* Main Workspace */}
        <div className="flex flex-1 flex-col overflow-hidden bg-white/80">
          {/* Top Metric Cards using hack_sphere Overview Tab Gradients */}
          <div className="grid grid-cols-3 gap-2.5 border-b border-[#e8e8ea] p-3 text-left text-[11px]">
            <div
              className="rounded-xl border border-white/60 px-3 py-2.5 shadow-xs"
              style={{
                background:
                  'radial-gradient(ellipse at 12% 0%, #e5f5a6, transparent 70%), linear-gradient(135deg, #9bdb70, #4bb875)',
                color: '#192e21',
              }}
            >
              <p className="text-[10px] font-medium opacity-85">Sales Today</p>
              <p className="mt-0.5 text-sm tabular-nums font-semibold">
                {orderConfirmed ? 'Rs 6,990' : 'Rs 5,540'}
              </p>
            </div>
            <div
              className="rounded-xl border border-white/60 px-3 py-2.5 shadow-xs"
              style={{
                background:
                  'radial-gradient(ellipse at 10% 0%, #f9dbd3, transparent 68%), linear-gradient(135deg, #ffaa6b, #ef8d42)',
                color: '#402710',
              }}
            >
              <p className="text-[10px] font-medium opacity-85">Active Orders</p>
              <p className="mt-0.5 text-sm tabular-nums font-semibold">{cards.length}</p>
            </div>
            <div
              className="rounded-xl border border-white/60 px-3 py-2.5 shadow-xs"
              style={{
                background: 'linear-gradient(145deg, #f4ecff, #b8a5f4)',
                color: '#33294b',
              }}
            >
              <p className="text-[10px] font-medium opacity-85">Out of Stock</p>
              <p className="mt-0.5 text-sm font-semibold">Olper&apos;s 1L</p>
            </div>
          </div>

          {/* 4-Column Draggable Kanban Board */}
          <div className="grid flex-1 grid-cols-4 gap-2 overflow-hidden p-2.5 text-left">
            {COLUMNS.map((column) => {
              const colCards = cards.filter((c) => c.col === column.key);
              const isOver = dragOverCol === column.key;
              return (
                <div
                  key={column.key}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragOverCol(column.key);
                  }}
                  onDragLeave={() => setDragOverCol(null)}
                  onDrop={(e) => handleDrop(e, column.key)}
                  className={`flex flex-col rounded-xl border p-1.5 transition-colors ${
                    isOver
                      ? 'border-[#465439] bg-[#dbeee1]/60'
                      : 'border-[#e8e8ea] bg-[#f3f3f1]/75'
                  }`}
                >
                  <div className="mb-1.5 flex items-center justify-between px-0.5">
                    <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-[#17191d]">
                      <span className={`h-1.5 w-1.5 rounded-full ${column.dot}`} />
                      {column.label}
                    </span>
                    <span className="rounded bg-[#eeedf1] px-1 text-[9px] font-semibold text-[#626773]">
                      {colCards.length}
                    </span>
                  </div>

                  <div className="flex-1 space-y-2 overflow-y-auto">
                    {colCards.map((card) => (
                      <div
                        key={card.id}
                        draggable
                        onDragStart={(e) => handleDragStart(e, card.id)}
                        onDragEnd={() => {
                          setDraggedId(null);
                          setDragOverCol(null);
                        }}
                        className={`cursor-grab rounded-lg border bg-white p-2.5 text-[11px] shadow-2xs transition-colors active:cursor-grabbing ${
                          card.id === '#104'
                            ? 'border-[#465439]/50 ring-1 ring-[#465439]/15'
                            : 'border-[#e8e8ea] hover:border-[#626773]/40'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#17191d]">{card.id}</span>
                          <span className="tabular-nums font-semibold text-[#465439]">
                            {card.total}
                          </span>
                        </div>
                        <p className="mt-1 truncate text-[10px] text-[#626773]">
                          {card.customer}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

export function HeroSection({ onNavigate: _onNavigate }: HeroSectionProps) {
  const [runId, setRunId] = useState(0);
  const [centerStep, setCenterStep] = useState(1);
  const [milkChoice, setMilkChoice] = useState<'tarang' | 'skip' | null>(null);

  useEffect(() => {
    setCenterStep(1);
    setMilkChoice(null);

    const timers: number[] = [];

    timers.push(window.setTimeout(() => setCenterStep(2), 700));
    timers.push(window.setTimeout(() => setCenterStep(3), 1500));
    timers.push(
      window.setTimeout(() => {
        setMilkChoice((prev) => prev ?? 'tarang');
        setCenterStep(4);
      }, 3900)
    );
    timers.push(window.setTimeout(() => setCenterStep(5), 4900));
    timers.push(window.setTimeout(() => setRunId((n) => n + 1), 8500));

    return () => timers.forEach((t) => window.clearTimeout(t));
  }, [runId]);

  const handleMilkTap = (choice: 'tarang' | 'skip') => {
    setMilkChoice(choice);
    setCenterStep(4);
    window.setTimeout(() => setCenterStep(5), 700);
  };

  const centerSubtitle = centerStep === 2 ? 'typing...' : 'online';
  const confirmedTotal = milkChoice === 'skip' ? 'Rs 1,180' : 'Rs 1,450';

  return (
    <section className="relative overflow-hidden border-b border-[#e8e8ea]">
      {/* CloudShader WebGL Hero Background */}
      <CloudShader
        className="pointer-events-none !absolute inset-0 z-0 h-full w-full"
        speed={0.85}
        count={6}
        skyTopColor="#5a94d8"
        skyBottomColor="#d6e9f8"
        cloudColor="#fbf8f2"
      />
      {/* Soft horizon fade into white */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 z-0 h-28 bg-gradient-to-b from-transparent to-white" />

      <div className="relative z-10 mx-auto max-w-7xl px-4 pt-20 pb-16 text-center sm:pt-28 lg:pt-32 lg:pb-20">
        {/* Straight Heading with Split-Text Staggered Reveal */}
        <h1 className="mx-auto max-w-4xl text-4xl font-semibold tracking-[-0.035em] text-[#111318] sm:text-5xl lg:text-6xl lg:leading-[1.08]">
          {HEADING_WORDS.map((word, idx) => (
            <span key={word} className="inline-block overflow-hidden align-bottom mr-[0.26em] last:mr-0">
              <span
                className="split-word"
                style={{ animationDelay: `${idx * 65}ms` }}
              >
                {word}
              </span>
            </span>
          ))}
        </h1>

        {/* Subheading */}
        <p className="mx-auto mt-4 max-w-2xl text-base leading-relaxed text-[#272b36] sm:text-lg">
          Your WhatsApp store agent decodes messy voice notes, handwritten parchis, and live stock
          math—so you only step in when a decision needs you.
        </p>

        {/* 2 Synced Equal-Height Views: macOS Owner Kanban (Left) + Customer WhatsApp Phone (Right) */}
        <div className="mx-auto mt-14 flex max-w-7xl flex-col items-center justify-center gap-8 lg:flex-row lg:items-center lg:gap-8">
          {/* LEFT: macOS OWNER KANBAN WINDOW */}
          <div className="hidden w-full max-w-[820px] flex-1 md:block">
            <OwnerMacWindow centerStep={centerStep} milkChoice={milkChoice} />
          </div>

          {/* RIGHT: CUSTOMER WHATSAPP PHONE */}
          <div>
            <WhatsAppPhoneFrame
              name="Grootiyana"
              subtitle={centerSubtitle}
              scrollTrigger={centerStep}
            >
              <div className="ml-auto max-w-[88%] rounded-lg rounded-tr-none bg-[#d9fdd3] p-2.5 text-stone-900 shadow-2xs">
                <div className="flex items-center gap-2.5">
                  <div className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#00a884] text-white">
                    <Play className="ml-0.5 h-3.5 w-3.5 fill-current" />
                  </div>
                  <div className="flex-1">
                    <div className="flex h-4 items-center gap-[2px]">
                      {WAVEFORM_BARS.map((height, idx) => (
                        <span
                          key={idx}
                          className={`w-[2.5px] rounded-full ${
                            idx < 14 ? 'bg-[#00a884]' : 'bg-stone-400/60'
                          }`}
                          style={{ height: `${height}px` }}
                        />
                      ))}
                    </div>
                    <div className="mt-1 flex items-center justify-between text-[9px] text-stone-500">
                      <span>0:06</span>
                      <span className="flex items-center gap-0.5">
                        11:42 AM <CheckCheck className="h-3 w-3 text-[#53bdeb]" />
                      </span>
                    </div>
                  </div>
                </div>
                <p className="mt-2 border-t border-emerald-900/10 pt-1.5 text-[11px] leading-snug text-stone-700">
                  &ldquo;2 kg chawal, dedh dozen anday, aur wohi doodh jo pichli baar liya tha.&rdquo;
                </p>
              </div>

              {centerStep >= 3 && (
                <div className="mr-auto max-w-[92%] rounded-lg rounded-tl-none bg-white p-2.5 text-[11px] text-stone-900 shadow-2xs">
                  <p className="font-semibold text-stone-900">Order Draft #104</p>
                  <ul className="mt-1.5 space-y-1 text-stone-700">
                    <li>
                      • 2 kg Super Kernel Basmati —{' '}
                      <span className="tabular-nums font-medium text-stone-900">Rs 640</span>
                    </li>
                    <li>
                      • 1.5 dozen Farm Fresh Eggs —{' '}
                      <span className="tabular-nums font-medium text-stone-900">Rs 540</span>
                    </li>
                  </ul>
                  <div className="mt-2 rounded border border-amber-200 bg-amber-50 px-2 py-1.5 text-amber-950">
                    <strong>Olper&apos;s 1L</strong> is out of stock. <strong>Tarang 1L</strong> is{' '}
                    <strong>Rs 20 cheaper</strong> (Rs 270). Add Tarang?
                  </div>
                  <p className="mt-1 text-right text-[9px] text-stone-400">11:42 AM</p>
                </div>
              )}

              {centerStep === 3 && (
                <div className="mr-auto grid max-w-[92%] grid-cols-2 gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleMilkTap('tarang')}
                    className="flex items-center justify-center gap-1 rounded-lg bg-white py-2 text-[11px] font-medium text-[#008069] shadow-2xs transition-colors hover:bg-emerald-50"
                  >
                    <Check className="h-3.5 w-3.5" />
                    <span>Yes, add Tarang</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleMilkTap('skip')}
                    className="flex items-center justify-center rounded-lg bg-white py-2 text-[11px] font-medium text-[#008069] shadow-2xs transition-colors hover:bg-stone-50"
                  >
                    Skip milk
                  </button>
                </div>
              )}

              {centerStep >= 4 && (
                <div className="ml-auto max-w-[75%] rounded-lg rounded-tr-none bg-[#d9fdd3] px-2.5 py-1.5 text-[11px] text-stone-900 shadow-2xs">
                  <p>{milkChoice === 'skip' ? 'Skip milk' : 'Yes, add Tarang'}</p>
                  <div className="mt-0.5 flex items-center justify-end gap-1 text-[9px] text-stone-500">
                    <span>11:43 AM</span>
                    <CheckCheck className="h-3 w-3 text-[#53bdeb]" />
                  </div>
                </div>
              )}

              {centerStep >= 5 && (
                <div className="mr-auto max-w-[92%] rounded-lg rounded-tl-none bg-white p-2 text-[11px] text-stone-900 shadow-2xs">
                  <p className="font-semibold text-[#008069]">
                    Confirmed • Total {confirmedTotal}
                  </p>
                  <div className="mt-1.5 flex items-center gap-2 rounded border border-stone-200 bg-stone-50 px-2 py-1.5">
                    <FileText className="h-4 w-4 shrink-0 text-red-700" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-stone-800">Invoice_104_v1.pdf</p>
                      <p className="text-[9px] text-stone-500">EN / UR • 1 page</p>
                    </div>
                  </div>
                  <p className="mt-1 text-right text-[9px] text-stone-400">11:43 AM</p>
                </div>
              )}
            </WhatsAppPhoneFrame>
          </div>
        </div>
      </div>
    </section>
  );
}
