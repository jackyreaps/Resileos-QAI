import { handleHubProxy } from "../../_hub.js";

export function onRequest(context) {
  return handleHubProxy({ ...context, prefix: "social", parts: [] });
}
