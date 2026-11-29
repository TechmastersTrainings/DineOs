import Link from "next/link";
import { Utensils } from "lucide-react";

export function PublicHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-[#E9E5DC] bg-[#F8F6F1]/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-3.5">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#202321] text-[#F8F6F1]">
            <Utensils className="h-4 w-4 text-[#C76E4A]" />
          </span>
          <span className="text-lg font-bold tracking-tight text-[#202321]">DineOS</span>
        </Link>

        <nav className="hidden items-center gap-7 text-sm font-medium text-[#202321] md:flex">
          <Link href="/features" className="transition-colors hover:text-[#C76E4A]">Features</Link>
          <Link href="/solutions" className="transition-colors hover:text-[#C76E4A]">Solutions</Link>
          <Link href="/pricing" className="transition-colors hover:text-[#C76E4A]">Pricing</Link>
          <Link href="/about" className="transition-colors hover:text-[#C76E4A]">About</Link>
          <Link href="/contact" className="transition-colors hover:text-[#C76E4A]">Contact</Link>
        </nav>

        <div className="flex items-center gap-2.5">
          <Link
            href="/login"
            className="rounded-md border border-[#E9E5DC] bg-white px-3.5 py-2 text-sm font-semibold text-[#202321] transition-colors hover:bg-[#E9E5DC]/50"
          >
            Sign In
          </Link>
          <Link
            href="/get-started"
            className="rounded-md bg-[#C76E4A] px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-[#B45D3A]"
          >
            Get Started
          </Link>
        </div>
      </div>
    </header>
  );
}

export function PublicFooter() {
  return (
    <footer className="border-t border-[#E9E5DC] bg-[#202321] text-[#E9E5DC]">
      <div className="mx-auto max-w-6xl px-6 py-12">
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <Utensils className="h-4 w-4 text-[#C76E4A]" />
              <span className="text-base font-bold text-white">DineOS</span>
            </div>
            <p className="text-xs leading-relaxed text-[#87968A]">
              The Operating System for Restaurants. Every Table. Every Order. One Platform.
            </p>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[#87968A]">Product</h3>
            <ul className="space-y-2 text-xs">
              <li><Link href="/features" className="hover:text-white">Features</Link></li>
              <li><Link href="/solutions" className="hover:text-white">Solutions</Link></li>
              <li><Link href="/pricing" className="hover:text-white">Pricing</Link></li>
              <li><Link href="/get-started" className="hover:text-white">Onboard Restaurant</Link></li>
            </ul>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[#87968A]">Portals</h3>
            <ul className="space-y-2 text-xs">
              <li><Link href="/login" className="hover:text-white">Owner &amp; Staff Login</Link></li>
              <li><Link href="/waiter" className="hover:text-white">Waiter Control Centre</Link></li>
              <li><Link href="/kds" className="hover:text-white">Kitchen Display (KDS)</Link></li>
              <li><Link href="/pos" className="hover:text-white">Cashier &amp; POS</Link></li>
            </ul>
          </div>

          <div>
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[#87968A]">Company &amp; Legal</h3>
            <ul className="space-y-2 text-xs">
              <li><Link href="/about" className="hover:text-white">About Techmasters</Link></li>
              <li><Link href="/contact" className="hover:text-white">Contact</Link></li>
              <li><Link href="/privacy" className="hover:text-white">Privacy Policy</Link></li>
              <li><Link href="/terms" className="hover:text-white">Terms &amp; Conditions</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-[#323633] pt-6 text-xs text-[#87968A]">
          <span>© {new Date().getFullYear()} DineOS. All rights reserved.</span>
          <span className="font-medium text-[#E9E5DC]">A Product of Techmasters Innovations Pvt Ltd</span>
        </div>
      </div>
    </footer>
  );
}
