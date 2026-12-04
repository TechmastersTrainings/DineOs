"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, ChevronDown, Menu, Utensils, X } from "lucide-react";

const NAV_LINKS = [
  { href: "/features", label: "Features" },
  { href: "/solutions", label: "Solutions" },
  { href: "/pricing", label: "Pricing" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];

const PORTAL_LINKS = [
  { href: "/login", title: "Owner & Manager", desc: "Analytics, menu, staff & live floor" },
  { href: "/waiter/login", title: "Waiter Command", desc: "Table locking, calls & UPI billing" },
  { href: "/kds/login", title: "Kitchen Display", desc: "Live KDS tickets & SLA timers" },
  { href: "/pos/login", title: "Cashier & POS", desc: "Consolidated GST invoices & cash" },
];

export function PublicHeader() {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [portalsOpen, setPortalsOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={`sticky top-0 z-50 transition-all duration-300 ${
        scrolled
          ? "border-b border-white/12 bg-[#11100E]/95 shadow-[0_14px_40px_rgba(0,0,0,0.28)] backdrop-blur-xl"
          : "border-b border-white/10 bg-[#11100E]/90 backdrop-blur-md"
      } text-white`}
    >
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-6 py-3.5">
        {/* Bespoke Brand Lockup */}
        <Link href="/" className="group flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/15 bg-gradient-to-b from-[#25221E] to-[#141210] text-[#E88D72] shadow-inner transition-colors group-hover:border-[#C84B31]/60 group-hover:text-white">
            <Utensils className="h-4 w-4" />
          </span>
          <div className="flex items-center gap-2.5">
            <span className="font-serif text-2xl tracking-tight text-white">DineOS</span>
            <span className="hidden h-4 w-px bg-white/15 sm:inline-block" />
            <span className="hidden font-mono text-[10px] font-medium uppercase tracking-[0.22em] text-[#A8A29E] sm:inline-block">
              Hospitality OS
            </span>
          </div>
        </Link>

        {/* Desktop Navigation */}
        <nav className="hidden items-center gap-7 text-[13px] font-medium text-[#D6D0C6] md:flex">
          {NAV_LINKS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`relative py-1.5 transition-colors hover:text-white ${
                  active ? "font-semibold text-white" : ""
                }`}
              >
                {item.label}
                {active && (
                  <span className="absolute bottom-0 left-0 right-0 h-[2px] bg-[#C84B31]" />
                )}
              </Link>
            );
          })}

          {/* Portals Dropdown */}
          <div
            className="relative"
            onMouseEnter={() => setPortalsOpen(true)}
            onMouseLeave={() => setPortalsOpen(false)}
          >
            <button
              type="button"
              onClick={() => setPortalsOpen((v) => !v)}
              className="inline-flex items-center gap-1 py-1.5 text-[13px] font-medium text-[#D6D0C6] transition-colors hover:text-white"
            >
              Portals
              <ChevronDown className={`h-3.5 w-3.5 transition-transform duration-200 ${portalsOpen ? "rotate-180" : ""}`} />
            </button>

            {portalsOpen && (
              <div className="absolute left-1/2 top-full w-72 -translate-x-1/2 pt-2">
                <div className="rounded-xl border border-white/12 bg-[#161412] p-2 shadow-[0_24px_60px_rgba(0,0,0,0.55)]">
                  {PORTAL_LINKS.map((p) => (
                    <Link
                      key={p.href}
                      href={p.href}
                      onClick={() => setPortalsOpen(false)}
                      className="flex items-start justify-between rounded-lg px-3.5 py-2.5 transition-colors hover:bg-white/5"
                    >
                      <div>
                        <div className="text-xs font-semibold text-white">{p.title}</div>
                        <div className="mt-0.5 text-[11px] text-[#A8A29E]">{p.desc}</div>
                      </div>
                      <ArrowUpRight className="mt-0.5 h-3.5 w-3.5 text-[#A8A29E]" />
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
        </nav>

        {/* Actions */}
        <div className="hidden items-center gap-3 md:flex">
          <Link
            href="/login"
            className="rounded-lg border border-white/15 px-4 py-2 text-xs font-semibold tracking-wide text-white transition-colors hover:border-white/35 hover:bg-white/5"
          >
            Sign In
          </Link>
          <Link
            href="/get-started"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#C84B31] px-4 py-2 text-xs font-semibold tracking-wide text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.2)] transition-colors hover:bg-[#A83B24]"
          >
            Onboard Restaurant
            <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {/* Mobile Toggle */}
        <button
          type="button"
          aria-label="Toggle navigation menu"
          onClick={() => setMobileOpen((v) => !v)}
          className="rounded-lg border border-white/15 bg-white/5 p-2 text-white md:hidden"
        >
          {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t border-white/10 bg-[#11100E] px-6 py-5 md:hidden">
          <nav className="flex flex-col space-y-2.5 text-sm font-medium text-[#D6D0C6]">
            {NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="py-1.5 hover:text-white"
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="mt-4 border-t border-white/10 pt-4">
            <div className="mb-2 font-mono text-[10px] uppercase tracking-widest text-[#8C867E]">
              Staff Portals
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              {PORTAL_LINKS.map((p) => (
                <Link
                  key={p.href}
                  href={p.href}
                  onClick={() => setMobileOpen(false)}
                  className="rounded-lg border border-white/10 bg-white/5 px-3 py-2 font-semibold text-white"
                >
                  {p.title}
                </Link>
              ))}
            </div>
          </div>

          <div className="mt-5 flex flex-col gap-2.5 border-t border-white/10 pt-4">
            <Link
              href="/login"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg border border-white/15 px-4 py-2.5 text-center text-xs font-semibold text-white"
            >
              Staff &amp; Owner Sign In
            </Link>
            <Link
              href="/get-started"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg bg-[#C84B31] px-4 py-2.5 text-center text-xs font-semibold text-white"
            >
              Onboard Restaurant
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}

export function PublicFooter() {
  return (
    <footer className="border-t border-[#2A2723] bg-[#11100E] text-[#A8A29E]">
      <div className="mx-auto max-w-6xl px-6 py-14">
        <div className="grid gap-10 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-3">
            <div className="flex items-center gap-2.5">
              <span className="flex h-7 w-7 items-center justify-center rounded-md bg-[#C84B31] text-white">
                <Utensils className="h-3.5 w-3.5" />
              </span>
              <span className="font-serif text-xl tracking-tight text-white">DineOS</span>
            </div>
            <p className="text-xs leading-relaxed text-[#8C867E]">
              The multi-tenant operating system connecting dining rooms, waiters, kitchens, and finance in real time.
            </p>
            <p className="font-mono text-xs text-[#8C867E]">sales@dineos.in</p>
          </div>

          <div>
            <h3 className="mb-3.5 text-xs font-semibold uppercase tracking-wider text-white/80">Product</h3>
            <ul className="space-y-2.5 text-xs">
              <li><Link href="/features" className="transition-colors hover:text-white">Platform Features</Link></li>
              <li><Link href="/solutions" className="transition-colors hover:text-white">Solutions by Format</Link></li>
              <li><Link href="/pricing" className="transition-colors hover:text-white">Pricing</Link></li>
              <li><Link href="/get-started" className="transition-colors hover:text-white">Onboard Restaurant</Link></li>
            </ul>
          </div>

          <div>
            <h3 className="mb-3.5 text-xs font-semibold uppercase tracking-wider text-white/80">Staff Portals</h3>
            <ul className="space-y-2.5 text-xs">
              <li><Link href="/login" className="transition-colors hover:text-white">Owner &amp; Manager Login</Link></li>
              <li><Link href="/waiter" className="transition-colors hover:text-white">Waiter Control Centre</Link></li>
              <li><Link href="/kds" className="transition-colors hover:text-white">Kitchen Display (KDS)</Link></li>
              <li><Link href="/pos" className="transition-colors hover:text-white">Cashier &amp; POS</Link></li>
            </ul>
          </div>

          <div>
            <h3 className="mb-3.5 text-xs font-semibold uppercase tracking-wider text-white/80">Company</h3>
            <ul className="space-y-2.5 text-xs">
              <li><Link href="/about" className="transition-colors hover:text-white">About Techmasters</Link></li>
              <li><Link href="/contact" className="transition-colors hover:text-white">Contact Sales</Link></li>
              <li><Link href="/privacy" className="transition-colors hover:text-white">Privacy Policy</Link></li>
              <li><Link href="/terms" className="transition-colors hover:text-white">Terms of Service</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 border-t border-white/10 pt-6 text-xs text-[#8C867E]">
          <span>© {new Date().getFullYear()} DineOS — Techmasters Innovations Pvt Ltd.</span>
          <span>Engineered for Hospitality Operations</span>
        </div>
      </div>
    </footer>
  );
}
