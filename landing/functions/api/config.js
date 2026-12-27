import { json, apiBase } from "../_lib.js";
import { publicCheckoutConfig } from "../_stripe.js";
import { DEFAULT_TIERS, CREDIT_PACK } from "../_tiers.js";

export async function onRequestGet({ env }) {
  const billing = publicCheckoutConfig(env);
  return json({
    api_base_url: apiBase(env),
    checkout_enabled: billing.checkout_enabled,
    plans: {
      ...billing.plans,
      free: {
        ...billing.plans.free,
        state_steps: DEFAULT_TIERS.FREE.state_steps,
        hdrift_escalations: DEFAULT_TIERS.FREE.hdrift_escalations,
      },
      plus: {
        ...billing.plans.plus,
        state_steps: DEFAULT_TIERS.PLUS.state_steps,
        hdrift_escalations: DEFAULT_TIERS.PLUS.hdrift_escalations,
      },
      pro_api: {
        ...billing.plans.pro_api,
        state_steps: DEFAULT_TIERS.PRO_API.state_steps,
        hdrift_escalations: DEFAULT_TIERS.PRO_API.hdrift_escalations,
      },
      topup_10: {
        ...billing.plans.topup_10,
        state_steps: CREDIT_PACK.state_steps,
        hdrift_escalations: CREDIT_PACK.hdrift_escalations,
      },
    },
    demo_namespace: {
      status: "live",
      note: "Chat opens with a pre-seeded read-only demo hub.",
    },
    mouth_default: "off",
  });
}
