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
  title: "Resileos — everyday apps for verified memory",
  description: "Ask questions, check websites, and share proofs from a verifiable .rslz memory.",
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
