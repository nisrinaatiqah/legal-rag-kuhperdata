'use client';

import Link from 'next/link';
import { usePathname, useSearchParams } from 'next/navigation';
import { useState, Suspense } from 'react';
import { Menu, X } from 'lucide-react';

const navLinks = [
  { href: '/', label: 'Beranda', id: 'home' },
  { href: '/database?source=KUHPerdata', label: 'KUHPerdata', id: 'kuhperdata' },
  { href: '/database?source=HIR', label: 'HIR', id: 'hir' },
  { href: '/chat', label: 'Chatbot', id: 'chat' },
];

function NavbarContent() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const sourceParam = searchParams.get('source');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const checkIsActive = (link: (typeof navLinks)[0]) => {
    if (link.id === 'home') return pathname === '/';
    if (link.id === 'chat') return pathname === '/chat';
    if (link.id === 'kuhperdata') {
      return pathname === '/database' && (sourceParam === 'KUHPerdata' || !sourceParam);
    }
    if (link.id === 'hir') {
      return pathname === '/database' && sourceParam === 'HIR';
    }
    return false;
  };

  return (
    <div className="fixed top-0 left-0 w-full px-4 md:px-8 py-4 z-50 flex justify-center pointer-events-none">
      <nav className="pointer-events-auto flex items-center justify-between px-6 md:px-8 py-3 bg-white/95 backdrop-blur-md shadow-lg shadow-[#75162D]/5 w-full max-w-5xl rounded-full border border-[#E8DEC9] font-montserrat relative">
        {/* Brand / Logo in Cyntho Next */}
        <Link href="/" className="flex items-center gap-3 group shrink-0">
          <svg
            aria-hidden="true"
            viewBox="0 0 40 40"
            className="w-9 h-9 shrink-0 transition-transform group-hover:scale-105"
            fill="none"
          >
            <circle cx="20" cy="20" r="19" fill="#75162D" />
            <path d="M25.8 12.3a10.2 10.2 0 1 0 0 15.4" stroke="#F2E5C6" strokeWidth="2.8" strokeLinecap="round" />
            <path d="M20 14.2v10.2M15 17h10M15.2 17l-3 5h6l-3-5Zm9.6 0-3 5h6l-3-5ZM17.4 26h5.2" stroke="#F2E5C6" strokeWidth="1.35" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <div className="flex flex-col">
            <span className="font-cyntho text-lg font-bold tracking-tight text-[#3B010B]">
              CiviLex<span className="text-[#75162D]">.AI</span>
            </span>
          </div>
        </Link>

        {/* Desktop Navigation */}
        <div className="hidden md:flex items-center gap-8 font-bold text-sm">
          {navLinks.map((link) => {
            const isActive = checkIsActive(link);
            return (
              <Link
                key={link.id}
                href={link.href}
                className={`relative py-1 transition-colors ${
                  isActive
                    ? 'text-[#75162D] font-bold'
                    : 'text-[#6B5559] hover:text-[#3B010B]'
                }`}
              >
                <span>{link.label}</span>
                {isActive && (
                  <span className="absolute left-0 bottom-0 h-[2px] bg-[#75162D] w-full rounded-full" />
                )}
              </Link>
            );
          })}
        </div>

        {/* Mobile menu trigger */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="md:hidden p-2 rounded-full text-[#3B010B] hover:bg-[#F2E5C6]/50 transition-colors"
          aria-label="Toggle navigation"
        >
          {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </nav>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="pointer-events-auto absolute top-20 inset-x-4 max-w-lg mx-auto bg-white/95 backdrop-blur-md rounded-2xl border border-[#E8DEC9] p-5 shadow-xl flex flex-col gap-3 font-montserrat">
          {navLinks.map((link) => {
            const isActive = checkIsActive(link);
            return (
              <Link
                key={link.id}
                href={link.href}
                onClick={() => setMobileMenuOpen(false)}
                className={`text-sm font-semibold py-2 px-3 rounded-lg transition-colors ${
                  isActive ? 'bg-[#F2E5C6]/60 text-[#75162D] font-bold' : 'text-[#6B5559]'
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function Navbar() {
  return (
    <Suspense
      fallback={
        <div className="fixed top-0 left-0 w-full px-4 md:px-8 py-4 z-50 flex justify-center pointer-events-none">
          <nav className="pointer-events-auto flex items-center justify-between px-6 md:px-8 py-3 bg-white/95 backdrop-blur-md w-full max-w-5xl rounded-full border border-[#E8DEC9]" />
        </div>
      }
    >
      <NavbarContent />
    </Suspense>
  );
}
