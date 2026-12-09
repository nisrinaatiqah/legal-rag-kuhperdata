'use client';

import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { Copy, Check, X, ArrowUpRight } from 'lucide-react';
import { formatPasalText } from './formatPasal';

export interface ArticleDoc {
  pasal: string;
  source: string;
  buku?: string;
  bab?: string;
  bagian?: string;
  bab_title?: string;
  content: string;
  score?: number;
  sha256?: string;
  is_poisoned?: boolean;
}

const hasValue = (v?: string) => !!v && v.trim() !== '' && v.trim() !== '-';

export default function PasalCard({ article, index }: { article: ArticleDoc; index?: number }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  // Teks pasal dirapikan dari pindah baris bawaan PDF (hanya tampilan)
  const cleanContent = formatPasalText(article.content);

  const copyToClipboard = () => {
    const textToCopy = `${article.source} Pasal ${article.pasal}:\n${cleanContent}`;
    navigator.clipboard.writeText(textToCopy);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Tutup dengan tombol Escape & kunci scroll halaman selama jendela detail terbuka
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    window.addEventListener('keydown', onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', onKey);
    };
  }, [open]);

  // Baris keterangan kecil di atas judul: "KUHPerdata · Buku Kedua · BAB III · Bagian 1"
  const metaLine = [article.source, article.buku, article.bab, article.bagian]
    .filter((v): v is string => hasValue(v))
    .join(' · ');

  return (
    <>
      {/* Kartu ringkas: klik untuk membuka isi lengkap */}
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="group text-left w-full bg-white/95 backdrop-blur-sm border border-[#E8DEC9] rounded-2xl p-5 md:p-6 transition-all hover:border-[#75162D] hover:shadow-md font-sans shadow-sm cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#75162D]/30"
        title={`Lihat isi lengkap Pasal ${article.pasal}`}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 mb-3">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-bodoni text-base md:text-lg font-bold tracking-tight text-[#3B010B]">
                Pasal {article.pasal}
              </span>
              {article.buku && (
                <span className="text-[10px] uppercase tracking-wider font-semibold px-2.5 py-0.5 rounded-full bg-white text-[#75162D] border border-[#E8DEC9] font-sans">
                  {article.buku}
                </span>
              )}
              {article.bagian && (
                <span className="text-[10px] uppercase tracking-wider font-semibold px-2.5 py-0.5 rounded-full bg-white text-[#75162D] border border-[#E8DEC9] font-sans" title={article.bagian}>
                  {article.bagian.split('.')[0] || article.bagian}
                </span>
              )}
            </div>
            {hasValue(article.bab_title) && (
              <p className="text-xs text-[#75162D] mt-1 font-semibold font-sans">{article.bab_title}</p>
            )}
          </div>
          <ArrowUpRight className="w-4 h-4 text-[#75162D] shrink-0 opacity-40 group-hover:opacity-100 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-all" />
        </div>

        {/* Pratinjau isi (maks. 3 baris) */}
        <p className="text-sm sm:text-[15px] text-[#2A171A] leading-[1.7] font-normal font-sans line-clamp-3">
          {cleanContent}
        </p>
      </button>

      {/* Jendela detail pasal (dipasang ke document.body agar tidak terpengaruh transform induk) */}
      {open &&
        createPortal(
          <div
            className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-[#2A171A]/40 backdrop-blur-sm animate-fade-in"
            onClick={() => setOpen(false)}
            data-lenis-prevent
          >
            <div
              role="dialog"
              aria-modal="true"
              aria-label={`Pasal ${article.pasal} ${article.source}`}
              className="w-full max-w-2xl max-h-[85vh] flex flex-col bg-white rounded-3xl shadow-2xl border border-[#E8DEC9] p-6 sm:p-8 font-sans animate-fade-up"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="flex items-start gap-4">
                <div className="flex-1 min-w-0">
                  <p className="text-xs text-[#75162D] font-semibold uppercase tracking-wider">{metaLine}</p>
                  <h3 className="font-bodoni text-2xl sm:text-3xl font-bold text-[#3B010B] tracking-tight leading-tight mt-1">
                    Pasal {article.pasal}
                  </h3>
                  {hasValue(article.bab_title) && (
                    <p className="text-sm text-[#6B5559] font-medium mt-1">{article.bab_title}</p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="shrink-0 p-1.5 rounded-full text-[#8C7A7C] hover:text-[#3B010B] hover:bg-[#FAF6EE] transition-colors"
                  title="Tutup (Esc)"
                  aria-label="Tutup"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {/* Isi pasal lengkap */}
              <div className="mt-6 rounded-2xl bg-[#FAF6EE] border border-[#E8DEC9] p-5 sm:p-6 flex flex-col min-h-0">
                <div className="flex items-center justify-between gap-3 mb-3">
                  <span className="text-[11px] font-bold uppercase tracking-[0.15em] text-[#75162D]">Isi Pasal</span>
                  <button
                    type="button"
                    onClick={copyToClipboard}
                    className="px-3 py-1.5 rounded-full bg-white hover:bg-[#F2E5C6] text-[#560B18] border border-[#E8DEC9] transition-all flex items-center gap-1.5 text-[11px] font-bold"
                    title="Salin rujukan pasal"
                  >
                    {copied ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-[#15803d]" />
                        <span className="text-[#15803d]">Tersalin</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" />
                        <span>Salin</span>
                      </>
                    )}
                  </button>
                </div>
                <div className="overflow-y-auto min-h-0">
                  <p className="text-sm sm:text-[15px] leading-[1.8] text-[#2A171A] whitespace-pre-line">
                    {cleanContent}
                  </p>
                </div>
              </div>
            </div>
          </div>,
          document.body
        )}
    </>
  );
}
