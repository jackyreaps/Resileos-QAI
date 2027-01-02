import { handleV1Proxy } from "../../../_v1.js";

export function onRequest(context) {
  const parts = Array.isArray(context.params && context.params.path) ? context.params.path : [];
  return handleV1Proxy({ ...context, prefix: "spectral", parts });
}
