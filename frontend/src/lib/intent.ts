const URL_RE = /^https?:\/\/[^\s]+$/i;

export type Intent = "crawl" | "learn" | "ask";

export function looksLikeUrl(text: string): boolean {
  return URL_RE.test(text.trim());
}

export function looksLikeQuestion(text: string): boolean {
  const value = text.trim();
  if (!value) return false;
  if (value.endsWith("?")) return true;
  return /^(what|who|where|when|why|how|is|are|does|do|can|which)\b/i.test(value);
}

export function looksLikeNotes(text: string): boolean {
  const value = text.trim();
  if (!value || looksLikeUrl(value) || looksLikeQuestion(value)) return false;
  if (value.includes("\n")) return true;
  return /\b(works at|located in|capital of|is a|depends on)\b/i.test(value);
}

export function routeIntent(text: string): Intent {
  if (looksLikeUrl(text)) return "crawl";
  if (looksLikeNotes(text)) return "learn";
  return "ask";
}
