import type { Metadata } from "next";
import { JetBrains_Mono, Lora, Plus_Jakarta_Sans } from "next/font/google";
import { AuthProvider } from "@/components/AuthProvider";
import { BottomNav } from "@/components/Navigation";
import { NearBiteProvider } from "@/components/NearBiteProvider";
import "./globals.css";

const plusJakartaSans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-plus-jakarta",
  display: "swap",
});

const lora = Lora({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-lora",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["500", "700"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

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
    <html
      lang="en"
      className={`${plusJakartaSans.variable} ${lora.variable} ${jetbrainsMono.variable}`}
    >
      <body className="min-h-[100dvh] bg-canvas text-ink">
        <AuthProvider>
          <NearBiteProvider>
            <div className="min-h-[100dvh] pb-24 md:pb-12">{children}</div>
            <BottomNav />
          </NearBiteProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
