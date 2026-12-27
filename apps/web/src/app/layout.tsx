import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import { AuthProvider } from "@/lib/auth-context";
import { CookieConsentBanner } from "@/components/legal/cookie-consent-banner";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-inter",
});

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  viewportFit: "cover",
  themeColor: "#F05400",
};

export const metadata: Metadata = {
  title: {
    default: "DineOS — Restaurant Management Operating System",
    template: "%s | DineOS",
  },
  description:
    "DineOS by Techmasters Innovations helps restaurants manage QR ordering, tables, kitchen operations, billing, inventory, staff, and analytics from one bright, secure workspace.",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "DineOS",
  },
  icons: {
    icon: "/dineos-logo.png",
    apple: "/dineos-logo.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-screen bg-white font-sans text-brand-navy antialiased">
        <a href="#main-content" className="skip-to-content">
          Skip to main content
        </a>
        <AuthProvider>{children}</AuthProvider>
        <CookieConsentBanner />
      </body>
    </html>
  );
}
