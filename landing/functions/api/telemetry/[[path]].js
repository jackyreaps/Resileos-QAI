import { handleHubProxy } from "../../_hub.js";

export function onRequest(context) {
  const parts = Array.isArray(context.params && context.params.path) ? context.params.path : [];
  return handleHubProxy({ ...context, prefix: "telemetry", parts });
}
