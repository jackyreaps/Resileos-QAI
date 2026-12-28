import { handleProofRequest } from "../_proof.js";

export function onRequest(context) {
  return handleProofRequest(context);
}
