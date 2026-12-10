import type { Metadata } from "next";
import { IBM_Plex_Mono, Outfit, Playfair_Display } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/providers";

const outfit = Outfit({
  subsets: ["latin"],
  variable: "--font-outfit",
});

const playfair = Playfair_Display({
  subsets: ["latin"],
  style: ["normal", "italic"],
  variable: "--font-playfair",
});

const ibmMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-ibm-mono",
});

export const metadata: Metadata = {
  title: "DineOS — The Operating System for Restaurants",
  description: "Every Table. Every Order. One Platform. A Product of Techmasters Innovations Pvt Ltd.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${outfit.variable} ${playfair.variable} ${ibmMono.variable}`}>
      <body className="min-h-screen bg-[#F7F4EE] font-sans text-[#171614] antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
