"use client";

import { useEffect } from "react";

import { installWindowErrorReporting } from "@/lib/telemetry";

export function TelemetryListener() {
  useEffect(() => installWindowErrorReporting(), []);
  return null;
}
