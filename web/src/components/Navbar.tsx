"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

const NAV_ITEMS = [
  { href: "/", label: "Home" },
  { href: "/jobs/", label: "All Jobs" },
  { href: "/eligibility/", label: "Eligibility Checker" },
  { href: "/saved/", label: "Saved" },
  { href: "/sources/", label: "Sources" },
];

function isNavActive(pathname: string, href: string): boolean {
  const normalized = pathname.endsWith("/") ? pathname : `${pathname}/`;
  if (href === "/") return normalized === "/";
  return normalized.startsWith(href);
}

export function Navbar() {
  const pathname = usePathname() || "/";
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="bg-white border-b border-[var(--color-border)] sticky top-0 z-40">
      <div className="jobsetu-container h-[68px] flex items-center justify-between gap-4">
        <div className="flex items-center gap-8 min-w-0">
          <Link
            href="/"
            className="flex items-center gap-2.5 no-underline shrink-0 py-2"
            onClick={() => setMenuOpen(false)}
          >
            <span
              aria-hidden="true"
              className="w-[30px] h-[30px] rounded-[8px] bg-[var(--color-navy)] relative overflow-hidden shrink-0 block"
            >
              <span className="absolute bottom-0 inset-x-0 h-[6px] bg-[var(--color-orange)] block" />
            </span>
            <span className="text-[20px] font-bold tracking-tight text-[var(--color-navy)]">
              JobSetu
            </span>
          </Link>

          <nav aria-label="Primary navigation" className="hidden min-[760px]:flex items-center gap-6">
            {NAV_ITEMS.map((item) => {
              const active = isNavActive(pathname, item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`relative py-[21px] text-[15px] no-underline whitespace-nowrap transition-colors ${
                    active
                      ? "text-[var(--color-navy)] font-semibold"
                      : "text-[var(--color-menu)] font-medium hover:text-[var(--color-navy)]"
                  }`}
                >
                  {item.label}
                  {active && (
                    <span
                      aria-hidden="true"
                      className="absolute bottom-0 inset-x-0 h-[2px] bg-[var(--color-orange)]"
                    />
                  )}
                </Link>
              );
            })}
          </nav>
        </div>

        <button
          type="button"
          aria-expanded={menuOpen}
          aria-controls="mobile-primary-nav"
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          onClick={() => setMenuOpen((prev) => !prev)}
          className="min-[760px]:hidden inline-flex items-center justify-center w-[44px] h-[44px] rounded-[10px] border border-[var(--color-input-border)] bg-white text-[var(--color-navy)] cursor-pointer"
        >
          {menuOpen ? (
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
          ) : (
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
          )}
        </button>
      </div>

      {menuOpen && (
        <nav
          id="mobile-primary-nav"
          aria-label="Mobile navigation"
          className="min-[760px]:hidden border-t border-[var(--color-border)] bg-white px-4 py-3 flex flex-col gap-1"
        >
          {NAV_ITEMS.map((item) => {
            const active = isNavActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                onClick={() => setMenuOpen(false)}
                className={`min-h-[44px] px-3 rounded-[10px] flex items-center justify-between no-underline text-[15px] ${
                  active
                    ? "bg-[#eef2fb] text-[var(--color-navy)] font-semibold border-l-4 border-[var(--color-orange)]"
                    : "text-[var(--color-menu)] font-medium hover:bg-[var(--color-page)]"
                }`}
              >
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>
      )}
    </header>
  );
}
