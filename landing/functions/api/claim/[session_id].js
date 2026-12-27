import { apiBase, detail, json } from "../../_lib.js";
import { originAllowed, readSession } from "../../_auth.js";
import { applyCheckoutEntitlement } from "../../_stripe.js";
import { apiAccessAllowed, checkoutPlan, normalizeTier } from "../../_tiers.js";

export async function onRequestGet({ request, params, env }) {
  const sessionId = params.session_id;
  if (!sessionId || !/^(cs_test_|cs_live_)[A-Za-z0-9]+$/.test(sessionId)) {
    return detail("Invalid session.", 400);
  }
  if (!env.STRIPE_SECRET_KEY) return detail("Stripe is not configured in this preview.", 503);
  const kv = env.KEYS;
  if (!kv) return detail("Key storage is not bound.", 503);

  const claimed = await kv.get(`claim:${sessionId}`);
  if (claimed === "taken") {
    return detail(
      "Plan not ready yet (webhook pending) or already claimed. Refresh in a few seconds, or sign in with the checkout email.",
      404
    );
  }
  if (claimed) {
    await kv.put(`claim:${sessionId}`, "taken");
    return json(JSON.parse(claimed));
  }

  let session;
  try {
    const res = await fetch(`https://api.stripe.com/v1/checkout/sessions/${sessionId}`, {
      headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}` },
    });
    session = await res.json();
    if (!res.ok) return detail("Plan not ready yet (webhook pending) or already claimed.", 404);
  } catch {
    return detail("Could not reach Stripe to confirm checkout.", 503);
  }
  if (session.payment_status !== "paid" && session.status !== "complete") {
    return detail("Plan not ready yet (webhook pending) or already claimed.", 404);
  }

  const signedIn = await readSession({ kv, env, request, now: Date.now() });
  if (signedIn && !originAllowed(request, env)) {
    return detail("Cross-site request blocked.", 403);
  }

  const plan = checkoutPlan((session.metadata && session.metadata.plan) || "plus") || "plus";
  const email =
    (session.metadata && session.metadata.account_email) ||
    (signedIn && signedIn.email) ||
    (session.customer_details && session.customer_details.email) ||
    session.customer_email ||
    null;
  const applied = await applyCheckoutEntitlement({
    kv,
    email,
    plan,
    sessionId,
    customerId: session.customer,
    now: Date.now(),
  });
  if (!applied.ok) return detail(applied.detail, applied.status);

  const account = applied.account;
  const payload = {
    tier: normalizeTier(account.tier, account.plan),
    quota: account.quota,
    plan: account.plan,
    email,
    attached: Boolean(signedIn),
    api_access: apiAccessAllowed(account.tier, account.plan),
    credits: account.credits || { state_steps: 0, hdrift_escalations: 0 },
    base_url: apiBase(env),
    header: apiAccessAllowed(account.tier, account.plan) ? "X-API-Key" : null,
  };
  await kv.put(`claim:${sessionId}`, "taken");
  return json(payload);
}
