import { PublicFooter, PublicHeader } from "@/components/public-chrome";
import { Card } from "@/components/ui";

export default function AboutPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F8F6F1]">
      <PublicHeader />
      <main className="mx-auto flex-1 max-w-4xl px-6 py-14">
        <h1 className="font-serif text-4xl font-semibold">About DineOS</h1>
        <Card className="mt-6 space-y-3 text-sm text-[#202321]">
          <p><strong>DineOS — The Operating System for Restaurants</strong> is engineered by <strong>Techmasters Innovations Pvt Ltd</strong>.</p>
          <p className="text-[#747A75]">Our mission is to replace fragmented restaurant tools with one reliable, multi-tenant operating system connecting guests, waiters, kitchens, cashiers, and owners in real time.</p>
        </Card>
      </main>
      <PublicFooter />
    </div>
  );
}
