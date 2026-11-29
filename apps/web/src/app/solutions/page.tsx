import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function SolutionsPage() {
  const solutions = [
    ["Fine Dining & Bistros", "Course-by-course table sessions, waiter assistance calls, and split-bill settlement."],
    ["Cafes & Quick Service", "Fast QR ordering, instant KDS prep timers, and UPI/Counter POS."],
    ["Multi-Branch Chains", "Centralized owner oversight with branch-level staff RBAC, tables, and inventory."],
  ];
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-5xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">Solutions by Format</h1>
        <div className="mt-8 grid gap-5 sm:grid-cols-3">
          {solutions.map(([t, d]) => (
            <Card key={t}><h2 className="text-base font-semibold">{t}</h2><p className="mt-2 text-sm text-[#747A75]">{d}</p></Card>
          ))}
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
