import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";

import { TelemetryListener } from "@/components/improve/telemetry-listener";
import { Shell } from "@/components/shell";
import { ThemeProvider } from "@/components/theme-provider";

import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

const jetbrains = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains",
});

export const metadata: Metadata = {
  title: "Resileos — Souls, worlds, and work you can check",
  description: "Talk with Souls that learn, train them, build worlds and pictures, and check a receipt when you need to.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${inter.variable} ${jetbrains.variable} h-full antialiased`}>
      <body className="min-h-full">
        <ThemeProvider>
          <TelemetryListener />
          <Shell>{children}</Shell>
        </ThemeProvider>
      </body>
    </html>
  );
}
