import type { Metadata } from "next";
import { Instrument_Serif, Inter, JetBrains_Mono } from "next/font/google";

import { HudMeters } from "@/components/dimension/HudMeters";
import { RightMenu } from "@/components/dimension/RightMenu";
import { SceneWipe } from "@/components/dimension/SceneWipe";
import { GamepadHost } from "@/components/input/GamepadHost";
import { TelemetryListener } from "@/components/improve/telemetry-listener";
import { SetPieceHost } from "@/components/motion/SetPieceHost";
import { QualityBoot } from "@/components/quality/QualityBoot";
import { EmbodiedSoulHost } from "@/components/souls/EmbodiedSoulHost";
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

const instrument = Instrument_Serif({
  subsets: ["latin"],
  weight: "400",
  variable: "--font-instrument",
});

export const metadata: Metadata = {
  title: "Resileos — Souls, worlds, and work you can check",
  description: "Talk with Souls that learn, train them, build worlds and pictures, and check a receipt when you need to.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${inter.variable} ${jetbrains.variable} ${instrument.variable} h-full antialiased`}>
      <body className="min-h-full">
        <ThemeProvider>
          <TelemetryListener />
          <QualityBoot />
          <GamepadHost />
          <SetPieceHost />
          <SceneWipe />
          <HudMeters />
          <RightMenu />
          <EmbodiedSoulHost />
          <Shell>{children}</Shell>
        </ThemeProvider>
      </body>
    </html>
  );
}
