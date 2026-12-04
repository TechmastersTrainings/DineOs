import { PublicFooter, PublicHeader } from "@/components/public-chrome";

export default function AboutPage() {
  return (
    <div className="flex min-h-screen flex-col bg-[#F7F4EE] text-[#171614]">
      <PublicHeader />
      <main className="mx-auto w-full max-w-4xl flex-1 px-6 py-16">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-[#C84B31]">About Us</p>
        <h1 className="mt-2 font-serif text-5xl text-[#171614]">
          Made to make running a restaurant easy.
        </h1>
        <div className="mt-8 space-y-5 border-t border-[#E4DFD5] pt-8 text-base leading-relaxed text-[#615D56]">
          <p>
            <strong className="text-[#171614]">DineOS</strong> is built by{" "}
            <strong className="text-[#171614]">Techmasters Innovations Pvt Ltd</strong>.
          </p>
          <p>
            Our goal is simple: replace messy paper slips and complicated software with one easy system that connects
            your guests, waiters, kitchen, and billing in real time.
          </p>
        </div>
      </main>
      <PublicFooter />
    </div>
  );
}
