import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function shortHash(value: string | null | undefined, size = 8): string {
  const text = String(value || "");
  if (!text) return "";
  return text.length <= size ? text : text.slice(0, size);
}

export function plainToken(value: unknown): string {
  return String(value || "")
    .replace(/^world:/, "")
    .replace(/^user:/, "")
    .replace(/_/g, " ");
}
