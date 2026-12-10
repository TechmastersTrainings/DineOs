import Image from "next/image";
import Link from "next/link";
import { ArrowRight, Check, Lock } from "lucide-react";
import { BookFoldSection } from "@/components/book-fold";
import { HomeFAQ, InteractivePlatformShowcase } from "@/components/home-showcase";
import { PublicFooter, PublicHeader } from "@/components/public-chrome";

export default function HomePage() {
  const workflow = [
    {
      step: "01",
      role: "Guest",
      title: "Scan the table QR code",
      desc: "Guests scan the code on their table and see the menu right away in their phone browser. No app download needed.",
    },
    {
      step: "02",
      role: "Table",
      title: "Everyone orders together",
      desc: "Everyone sitting at the same table can add food to one shared list, with each person's name shown next to their dish.",
    },
    {
      step: "03",
      role: "Waiter",
      title: "Waiter locks the table & checks the order",
      desc: "A waiter claims the table so no one else touches it, gets all calls from that table, and sends the order to the kitchen.",
    },
    {
      step: "04",
      role: "Kitchen",
      title: "Kitchen cooks & marks it ready",
      desc: "The kitchen sees clear orders on a screen with a timer. Once cooked, one tap tells the table's waiter to pick it up.",
    },
    {
      step: "05",
      role: "Payment",
      title: "Pay by UPI or cash & send WhatsApp bill",
      desc: "Waiter takes UPI or cash with zero extra fees, prints a clean bill, and sends the PDF bill straight to the guest's WhatsApp.",
    },
  ];

  const portals = [
    {
      tag: "For Guests",
      title: "Easy Phone Menu (QR)",
      desc: "Simple menu on the guest's phone with Veg/Non-Veg filter, live waiter name, and 1-tap buttons to call the waiter or ask for the bill.",
    },
    {
      tag: "For Waiters",
      title: "Waiter Screen",
      desc: "Pick any tables you want to handle, lock them to your name, receive calls only from your tables, and pass a table to another waiter anytime.",
    },
    {
      tag: "For Chefs",
      title: "Kitchen Screen (KDS)",
      desc: "Clear, big order cards for the kitchen with a timer and total dish count so no order is ever missed or forgotten.",
    },
    {
      tag: "For Billing",
      title: "Direct UPI & WhatsApp Bill",
      desc: "Take UPI payments straight to your restaurant account with 0% commission, print bills, and send PDF bills on WhatsApp.",
    },
    {
      tag: "For Owners",
      title: "Daily Sales & Stock",
      desc: "See today's total sales, UPI vs cash collection, most popular dishes, customer reviews, and low-stock alerts in one place.",
    },
    {
      tag: "For Management",
      title: "Full Control & Backups",
      desc: "Manage multiple branches, track every staff action, and download your sales reports or data anytime.",
    },
  ];

  const subscriptionFeatures = [
    "Table QR ordering for all guests at a table",
    "Waiter table locking, calls & table transfer",
    "Kitchen screen with timers & dish totals",
    "0%-fee direct UPI, cash & WhatsApp PDF bills",
    "Owner daily sales reports & stock tracking",
    "Works on any phone, tablet, or computer",
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F4EE] text-[#171614]">
      <PublicHeader />

      <main className="flex-1">
        {/* 1. Simple, Clear Hero */}
        <section className="relative overflow-hidden bg-[#11100E] text-white">
          <Image
            src="/images/hero-dining.jpg"
            alt="Restaurant dining table with freshly served food"
            fill
            priority
            sizes="100vw"
            className="object-cover object-center opacity-50"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#11100E] via-[#11100E]/80 to-[#11100E]/35" />

          <div className="relative z-10 mx-auto grid max-w-6xl items-end gap-12 px-6 py-20 lg:grid-cols-[1.2fr_0.8fr] lg:py-28">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#E4DFD5]/80">
                Made for Restaurants &amp; Cafes
              </p>
              <h1 className="mt-4 font-serif text-5xl leading-[1.04] tracking-tight text-white sm:text-6xl lg:text-7xl">
                Run your whole restaurant from{" "}
                <em className="italic text-[#E88D72]">one simple screen.</em>
              </h1>
              <p className="mt-6 max-w-xl text-base leading-relaxed text-[#D6D0C6]">
                Guests scan the table QR to order. Waiters lock tables and send orders to the kitchen. Kitchen cooks it
                faster. You collect UPI or cash with zero extra fees.
              </p>
              <div className="mt-9 flex flex-wrap items-center gap-5">
                <Link
                  href="/get-started"
                  className="inline-flex items-center gap-2 rounded-lg bg-[#C84B31] px-6 py-3.5 text-sm font-semibold text-white transition-colors hover:bg-[#A83B24]"
                >
                  Start Your Restaurant <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/login"
                  className="border-b border-white/40 pb-1 text-sm font-semibold text-white transition-colors hover:border-white"
                >
                  Staff &amp; Owner Sign In
                </Link>
              </div>
            </div>

            {/* Simple Live Table Example */}
            <div className="rounded-xl border border-white/15 bg-[#11100E]/85 p-6 backdrop-blur-md">
              <div className="flex items-center justify-between border-b border-white/10 pb-3.5">
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[#A8A29E]">
                    Live Table View
                  </div>
                  <div className="mt-0.5 text-base font-semibold text-white">Table 04 · Main Hall</div>
                </div>
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-400">
                  <Lock className="h-3.5 w-3.5" /> Waiter: Don
                </span>
              </div>

              <div className="divide-y divide-white/10 text-xs">
                <div className="flex items-center justify-between py-3">
                  <div>
                    <div className="font-semibold text-white">1x Margherita Pizza</div>
                    <div className="text-[#A8A29E]">Ordered by Aarav</div>
                  </div>
                  <span className="font-mono text-white">₹480.00</span>
                </div>
                <div className="flex items-center justify-between py-3">
                  <div>
                    <div className="font-semibold text-white">1x Fresh Garden Salad</div>
                    <div className="text-[#A8A29E]">Ordered by Meera</div>
                  </div>
                  <span className="font-mono text-white">₹340.00</span>
                </div>
              </div>

              <div className="mt-2 flex items-center justify-between border-t border-white/15 pt-3.5 text-sm font-semibold">
                <span className="text-[#D6D0C6]">Table Total</span>
                <span className="font-mono text-white">₹820.00</span>
              </div>
            </div>
          </div>
        </section>

        {/* 2. How It Works */}
        <BookFoldSection>
          <section className="border-b border-[#E4DFD5] bg-white py-20">
            <div className="mx-auto grid max-w-6xl gap-12 px-6 lg:grid-cols-12">
              <div className="lg:col-span-4">
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">How It Works</p>
                <h2 className="mt-3 font-serif text-4xl leading-tight text-[#171614]">
                  Simple steps from first scan to final bill.
                </h2>
                <p className="mt-4 text-sm leading-relaxed text-[#615D56]">
                  Anyone on your staff can learn it in 5 minutes. Guests, waiters, and chefs always stay on the same page.
                </p>
              </div>

              <div className="divide-y divide-[#E4DFD5] border-y border-[#E4DFD5] lg:col-span-8">
                {workflow.map((w) => (
                  <div key={w.step} className="grid gap-3 py-5 sm:grid-cols-[90px_1fr] sm:items-baseline">
                    <div className="font-mono text-xs font-semibold text-[#C84B31]">
                      {w.step} · {w.role}
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-[#171614]">{w.title}</h3>
                      <p className="mt-1 text-sm leading-relaxed text-[#615D56]">{w.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </BookFoldSection>

        {/* 3. Live Screen Preview */}
        <BookFoldSection>
          <section className="mx-auto max-w-6xl px-6 py-20">
            <div className="mb-10 max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#2D6A4F]">See It Live</p>
              <h2 className="mt-2 font-serif text-4xl text-[#171614]">
                Click each tab to see how every screen looks.
              </h2>
            </div>
            <InteractivePlatformShowcase />
          </section>
        </BookFoldSection>

        {/* 4. Kitchen & Waiter Teamwork */}
        <BookFoldSection>
          <section className="bg-[#11100E] text-white">
            <div className="mx-auto grid max-w-6xl items-center gap-12 px-6 py-20 lg:grid-cols-2">
              <div className="overflow-hidden rounded-xl border border-white/10">
                <Image
                  src="/images/kitchen-pass.jpg"
                  alt="Chef finishing a fresh dish at the kitchen counter"
                  width={1200}
                  height={800}
                  sizes="(max-width: 1024px) 100vw, 50vw"
                  className="h-full w-full object-cover"
                />
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#E88D72]">
                  No Mistakes in the Kitchen
                </p>
                <h2 className="mt-3 font-serif text-4xl leading-tight text-white">
                  Waiters check every order before the kitchen starts cooking.
                </h2>
                <p className="mt-4 text-sm leading-relaxed text-[#D6D0C6]">
                  Guest orders go to the table&apos;s waiter first—not straight to the kitchen. With one tap, the waiter
                  approves the order and sends a clean ticket to the kitchen screen.
                </p>
                <div className="mt-8 grid gap-6 border-t border-white/15 pt-6 sm:grid-cols-2">
                  <div>
                    <h3 className="text-sm font-semibold text-white">Calls Go to the Right Waiter</h3>
                    <p className="mt-1 text-xs leading-relaxed text-[#A8A29E]">
                      When a guest taps &ldquo;Call Waiter&rdquo;, only the waiter handling that table gets the alert.
                    </p>
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-white">Easy Table Transfer</h3>
                    <p className="mt-1 text-xs leading-relaxed text-[#A8A29E]">
                      Going on break? Pass your table to another waiter in one click, and the guest sees the new name.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </section>
        </BookFoldSection>

        {/* 5. Everything Included */}
        <BookFoldSection>
          <section className="mx-auto max-w-6xl px-6 py-20">
            <div className="mb-10 max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">All-In-One System</p>
              <h2 className="mt-2 font-serif text-4xl text-[#171614]">
                One place for guests, waiters, chefs, and owners.
              </h2>
            </div>

            <div className="grid gap-x-10 gap-y-8 border-t border-[#E4DFD5] pt-8 md:grid-cols-2">
              {portals.map((item) => (
                <div key={item.title} className="border-l-2 border-[#C84B31] pl-5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[#615D56]">{item.tag}</div>
                  <h3 className="mt-1 text-lg font-bold text-[#171614]">{item.title}</h3>
                  <p className="mt-1.5 text-sm leading-relaxed text-[#615D56]">{item.desc}</p>
                </div>
              ))}
            </div>
          </section>
        </BookFoldSection>

        {/* 6. Simple One-Plan Pricing */}
        <BookFoldSection>
          <section className="border-y border-[#E4DFD5] bg-white py-20">
            <div className="mx-auto max-w-6xl px-6">
              <div className="mb-12 max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">Simple Pricing</p>
                <h2 className="mt-2 font-serif text-4xl text-[#171614]">
                  One simple plan. Everything included.
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-[#615D56]">
                  No confusing plans or hidden charges. Every restaurant gets all features from day one.
                </p>
              </div>

              <div className="grid overflow-hidden rounded-xl border border-[#171614] lg:grid-cols-[1.2fr_0.8fr]">
                <div className="bg-[#F7F4EE] p-8 sm:p-10">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[#615D56]">
                    What You Get
                  </div>
                  <h3 className="mt-2 font-serif text-3xl text-[#171614]">Every tool your restaurant needs.</h3>
                  <ul className="mt-6 grid gap-3.5 text-sm font-medium text-[#171614] sm:grid-cols-2">
                    {subscriptionFeatures.map((feat) => (
                      <li key={feat} className="flex items-start gap-2.5">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-[#2D6A4F]" />
                        <span>{feat}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="flex flex-col justify-between bg-[#11100E] p-8 text-white sm:p-10">
                  <div>
                    <span className="inline-block rounded bg-[#C84B31] px-2.5 py-0.5 text-xs font-semibold text-white">
                      Single Plan
                    </span>
                    <div className="mt-5 flex items-baseline gap-2">
                      <span className="font-mono text-5xl font-bold tabular-nums">₹999</span>
                      <span className="text-sm text-[#A8A29E]">/ month</span>
                    </div>
                    <div className="mt-4 rounded-lg border border-white/15 bg-white/5 px-4 py-3 text-xs">
                      <div className="font-semibold text-white">First Month (with Setup): ₹1,499/-</div>
                      <div className="mt-0.5 text-[#A8A29E]">
                        Pay ₹1,499/- for the first month including setup, then only ₹999 every month after that.
                      </div>
                    </div>
                  </div>

                  <Link
                    href="/get-started"
                    className="mt-8 block rounded-lg bg-[#C84B31] px-5 py-3 text-center text-sm font-semibold text-white transition-colors hover:bg-[#A83B24]"
                  >
                    Start Now — ₹1,499 First Month
                  </Link>
                </div>
              </div>
            </div>
          </section>
        </BookFoldSection>

        {/* 7. Common Questions */}
        <BookFoldSection>
          <section className="mx-auto max-w-3xl px-6 py-20">
            <h2 className="mb-8 font-serif text-4xl text-[#171614]">Common Questions</h2>
            <HomeFAQ />
          </section>
        </BookFoldSection>

        {/* 8. Final Call to Action */}
        <BookFoldSection>
          <section className="border-t border-[#E4DFD5] bg-[#11100E] px-6 py-20 text-white">
            <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-8 md:flex-row md:items-center">
              <div className="max-w-xl">
                <h2 className="font-serif text-4xl leading-tight">
                  Ready to set up your restaurant today?
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-[#A8A29E]">
                  Create your restaurant account in 2 minutes and start using QR ordering, waiter screens, kitchen
                  screens, and direct UPI billing right away.
                </p>
              </div>
              <Link
                href="/get-started"
                className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-[#C84B31] px-7 py-3.5 text-sm font-semibold text-white transition-colors hover:bg-[#A83B24]"
              >
                Start Your Restaurant <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </section>
        </BookFoldSection>
      </main>

      <PublicFooter />
    </div>
  );
}
