import { Download } from 'lucide-react';

export function DownloadLink({ href, label }: { href: string; label: string }) {
  return (
    <a
      href={href}
      download
      className="inline-flex items-center gap-1.5 rounded-lg border border-[#e8e8ea] bg-white px-3 py-1.5 text-xs font-medium text-[#17191d] hover:bg-[#f3f3f1]"
    >
      <Download className="h-3.5 w-3.5" aria-hidden="true" />
      {label}
    </a>
  );
}
