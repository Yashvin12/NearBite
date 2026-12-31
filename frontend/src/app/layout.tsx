import type { Metadata } from "next";
import { BottomNav } from "@/components/Navigation";
import { NearBiteProvider } from "@/components/NearBiteProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "NearBite — Affordable Food. Nearby Messes.",
  description:
    "Discover nearby messes, compare coupon-adjusted thali prices, verify daily menus, and manage local mess operations smarter.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&family=Lora:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-[100dvh] bg-canvas text-ink">
        <NearBiteProvider>
          <div className="min-h-[100dvh] pb-24 md:pb-12">{children}</div>
          <BottomNav />
        </NearBiteProvider>
      </body>
    </html>
  );
}
