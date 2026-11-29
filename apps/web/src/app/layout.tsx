import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: "DineOS — The Operating System for Restaurants",
  description: "Every Table. Every Order. One Platform. A Product of Techmasters Innovations Pvt Ltd.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#F8F6F1] text-[#202321]">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
