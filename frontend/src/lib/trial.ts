export const TRIAL_FRIENDLY =
  "You have used today's signed-out visits. Sign in to keep going, or see plans if you want a saved memory.";

export function isTrialExhausted(status: number, body: unknown, message = ""): boolean {
  const text = `${message} ${typeof body === "object" && body && "detail" in body ? String((body as { detail: unknown }).detail) : ""} ${
    typeof body === "object" && body && "code" in body ? String((body as { code: unknown }).code) : ""
  }`;
  return status === 429 || /trial_exhausted|daily trial|trial limit/i.test(text);
}

export function friendlyApiMessage(status: number, body: unknown, fallback: string): string {
  if (isTrialExhausted(status, body, fallback)) return TRIAL_FRIENDLY;
  if (status === 401 || /missing api key|x-api-key|authorization: bearer/i.test(fallback)) {
    return "Sign in to load this live account data. The rest of the page still works.";
  }
  return fallback;
}
