import { detail, json } from "../../_lib.js";
import {
  applyCheckoutEntitlement,
  applySubscriptionChange,
  verifyStripeSignature,
} from "../../_stripe.js";

export async function onRequestPost({ request, env }) {
  if (!env.STRIPE_WEBHOOK_SECRET) {
    return detail("Stripe webhook is not configured in this preview.", 503);
  }
  const kv = env.KEYS;
  if (!kv) return detail("Key storage is not bound.", 503);
  const payload = await request.text();
  const header = request.headers.get("stripe-signature") || "";
  const ok = await verifyStripeSignature(payload, header, env.STRIPE_WEBHOOK_SECRET);
  if (!ok) return detail("Webhook signature error.", 400);

  let event;
  try {
    event = JSON.parse(payload);
  } catch {
    return detail("Invalid webhook payload.", 400);
  }
  const etype = event && event.type;
  const data = (event && event.data && event.data.object) || {};
  const now = Date.now();

  try {
    if (etype === "checkout.session.completed") {
      const plan = (data.metadata && data.metadata.plan) || "plus";
      const email =
        (data.metadata && data.metadata.account_email) ||
        (data.customer_details && data.customer_details.email) ||
        data.customer_email ||
        "";
      await applyCheckoutEntitlement({
        kv,
        email,
        plan,
        eventId: event.id,
        sessionId: data.id,
        customerId: data.customer,
        now,
      });
    } else if (etype === "customer.subscription.deleted") {
      await applySubscriptionChange({
        kv,
        customerId: data.customer,
        env,
        deleted: true,
        now,
      });
    } else if (etype === "customer.subscription.updated") {
      const item = data.items && data.items.data && data.items.data[0];
      const priceId = item && item.price && item.price.id;
      await applySubscriptionChange({
        kv,
        customerId: data.customer,
        priceId,
        env,
        deleted: data.status === "canceled",
        now,
      });
    }
  } catch {
    return detail("Webhook could not update the account.", 503);
  }
  return json({ received: true });
}
