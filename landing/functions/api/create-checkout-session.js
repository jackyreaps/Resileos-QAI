import { detail, json, priceEnvName, siteUrl } from "../_lib.js";
import { readSession } from "../_auth.js";
import { checkoutMode, checkoutUnavailable } from "../_stripe.js";
import { checkoutPlan } from "../_tiers.js";

function requestOrigin(request, env) {
  const fallback = siteUrl(env).replace(/\/$/, "") || "https://resileosai.fun";
  try {
    const url = new URL(request.url);
    const host = url.host;
    if (
      host === "resileosai.fun" ||
      host === "www.resileosai.fun" ||
      host.endsWith(".pages.dev") ||
      host.startsWith("localhost") ||
      host.startsWith("127.0.0.1")
    ) {
      return url.origin;
    }
  } catch {
    /* use the configured site */
  }
  return fallback;
}

function successTarget(request, env) {
  const origin = requestOrigin(request, env);
  const configured = (env.STRIPE_SUCCESS_URL || "").trim();
  if (!configured) return `${origin}/chat?checkout=success`;
  try {
    const url = new URL(configured, origin);
    const host = url.host;
    if (
      host === "resileosai.fun" ||
      host === "www.resileosai.fun" ||
      host.endsWith(".pages.dev") ||
      host.startsWith("localhost") ||
      host.startsWith("127.0.0.1")
    ) {
      return `${origin}/chat?checkout=success`;
    }
  } catch {
    /* keep a custom success URL */
  }
  return configured;
}

export async function onRequestPost({ request, env }) {
  let body = {};
  try {
    body = await request.json();
  } catch {
    return detail("Invalid JSON body", 400);
  }
  const plan = checkoutPlan(body.plan);
  const unavailable = checkoutUnavailable(env, body.plan);
  if (unavailable) {
    const status = plan ? 503 : 400;
    return detail(unavailable, status);
  }
  const priceKey = priceEnvName(plan);
  const priceId = env[priceKey];
  const mode = checkoutMode(plan);

  const success = successTarget(request, env);
  const cancel = env.STRIPE_CANCEL_URL || `${requestOrigin(request, env)}/pricing`;
  const params = new URLSearchParams();
  params.set("mode", mode);
  params.set("line_items[0][price]", priceId);
  params.set("line_items[0][quantity]", "1");
  params.set("success_url", `${success}${success.includes("?") ? "&" : "?"}session_id={CHECKOUT_SESSION_ID}`);
  params.set("cancel_url", cancel);
  params.set("metadata[plan]", plan);
  params.set("allow_promotion_codes", "true");
  const signedIn = env.KEYS ? await readSession({ kv: env.KEYS, env, request, now: Date.now() }) : null;
  const accountEmail = signedIn && signedIn.email;
  const postedEmail = typeof body.email === "string" && body.email.includes("@") ? body.email.trim() : "";
  const customerEmail = accountEmail || postedEmail;
  if (customerEmail) params.set("customer_email", customerEmail);
  if (accountEmail) params.set("metadata[account_email]", accountEmail);

  try {
    const res = await fetch("https://api.stripe.com/v1/checkout/sessions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`,
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: params,
    });
    const data = await res.json();
    if (!res.ok) {
      return detail(typeof data.error?.message === "string" ? data.error.message : "Stripe error", 502);
    }
    return json({ id: data.id, url: data.url });
  } catch {
    return detail("Could not reach Stripe Checkout.", 503);
  }
}
