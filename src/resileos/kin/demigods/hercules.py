"""Hercules — Chiral JEPA predictor and FEP reduction head.

Hercules grips the twin snakes, mirroring the chiral pair ψ+ ⊕ ψ−.
Context latent is ``state.psi_plus``; the target latent dual is
``state.psi_minus``. There is no EMA shadow network, no decoder, and
no VICReg loss.

This demigod serves; it does not rule. It never calls learn, never
writes scars, and never writes Titanos.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from resileos.harness.packet import ControlPacket
from resileos.substrate.chiral_shtuka import (
    FEAT_NESTING,
    MERSENNE_31,
    NESTED_FEAT_FRAMES,
    ChiralStateBundle,
    HelicalCycleResult,
    chiral_frobenius_twist,
    derive_frobenius_q,
    feat_rank_weight,
    graft_at_legs,
    residual_energy_kept,
    run_helical_cycle,
)

_GROUP_ORDER = MERSENNE_31 - 1


def modular_abs_diff(x: int, p: int = MERSENNE_31) -> int:
    """Symmetric modular distance of ``x`` from 0, in ``[0, (p-1)//2]``."""
    residue = int(x) % int(p)
    return min(residue, int(p) - residue)


def _action_payload(action_val: int) -> int:
    """Map an action integer into F_p^× as ``(action_val % (p-1)) + 1``."""
    return (int(action_val) % _GROUP_ORDER) + 1


class ChiralJEPAPredictor:
    """Predict the target dual from the context latent by twist and graft."""

    def predict_latent(
        self,
        state: ChiralStateBundle,
        action_z: dict[int, tuple[int, int]],
        q: int,
        uniformizer_u: int,
    ) -> ChiralStateBundle:
        """Advance one JEPA step.

        Each ``action_z`` entry ``leg_idx: (k_order, action_val)`` activates
        leg ``i`` with balanced conjugate orders ``d_plus = +k_order``,
        ``d_minus = -k_order`` and payload
        ``z_i = (action_val % (p-1)) + 1``. An empty action returns the
        pure Frobenius twist.
        """
        twisted = chiral_frobenius_twist(state, q)
        if not action_z:
            return twisted
        active_legs: list[int] = []
        d_plus: list[int] = []
        d_minus: list[int] = []
        residual: list[int] = []
        for leg_idx, (k_order, action_val) in action_z.items():
            k = int(k_order)
            active_legs.append(int(leg_idx))
            d_plus.append(k)
            d_minus.append(-k)
            residual.append(_action_payload(action_val))
        return graft_at_legs(
            twisted,
            active_legs,
            residual,
            d_plus,
            d_minus,
            uniformizer_u,
        )

    def compute_jepa_energy(
        self,
        state: ChiralStateBundle,
        predicted: ChiralStateBundle,
        q: int,
    ) -> int:
        """Energy between twisted context and the predicted target dual."""
        return sum(
            modular_abs_diff(pow(xp, int(q), MERSENNE_31) - ym, MERSENNE_31)
            for xp, ym in zip(state.psi_plus, predicted.psi_minus)
        )


@dataclass
class FEPInferenceResult:
    """One active-inference step: next state, free energy, and escalation."""

    next_state: ChiralStateBundle
    free_energy: int
    active_legs: list[int]
    escalate_hdrift: bool
    control_packet: ControlPacket | None


class FEPReductionHead:
    """Surprise gate that grafts only the channels whose prediction missed."""

    def __init__(
        self,
        fep_surprise_threshold: int,
        hdrift_escalation_cap: int,
        max_active_legs: int | None = None,
    ) -> None:
        self.fep_surprise_threshold = int(fep_surprise_threshold)
        self.hdrift_escalation_cap = int(hdrift_escalation_cap)
        self.max_active_legs = None if max_active_legs is None else int(max_active_legs)

    def step_active_inference(
        self,
        state: ChiralStateBundle,
        observation_r: Sequence[int],
        q: int,
        uniformizer_u: int,
    ) -> FEPInferenceResult:
        """Twist, measure surprise, then graft or escalate to HDRIFT."""
        if len(observation_r) != state.n:
            raise ValueError("observation_r must have length n")
        twisted = chiral_frobenius_twist(state, q)
        pred_readout = twisted.readout_interference()
        eps = [
            modular_abs_diff(int(obs) - int(pred), MERSENNE_31)
            for obs, pred in zip(observation_r, pred_readout)
        ]
        active_legs = [
            j for j, e in enumerate(eps) if e > self.fep_surprise_threshold
        ]
        free_energy = sum(eps[i] for i in active_legs)
        too_many_legs = (
            self.max_active_legs is not None
            and len(active_legs) > self.max_active_legs
        )
        if free_energy > self.hdrift_escalation_cap or too_many_legs:
            packet = _escalation_packet(
                free_energy=free_energy,
                active_legs=active_legs,
                cap=self.hdrift_escalation_cap,
                max_active_legs=self.max_active_legs,
            )
            return FEPInferenceResult(
                next_state=state,
                free_energy=free_energy,
                active_legs=active_legs,
                escalate_hdrift=True,
                control_packet=packet,
            )
        if not active_legs:
            return FEPInferenceResult(
                next_state=twisted,
                free_energy=free_energy,
                active_legs=active_legs,
                escalate_hdrift=False,
                control_packet=None,
            )
        d_plus = [1] * len(active_legs)
        d_minus = [-1] * len(active_legs)
        next_state = graft_at_legs(
            twisted,
            active_legs,
            observation_r,
            d_plus,
            d_minus,
            uniformizer_u,
        )
        return FEPInferenceResult(
            next_state=next_state,
            free_energy=free_energy,
            active_legs=active_legs,
            escalate_hdrift=False,
            control_packet=None,
        )


def _escalation_packet(
    *,
    free_energy: int,
    active_legs: list[int],
    cap: int,
    max_active_legs: int | None,
) -> ControlPacket:
    """Structured HDRIFT escalation. Bounded fields only; no scar writes."""
    packet = ControlPacket(id="hercules-hdrift")
    packet.risk_class = "ask"
    packet.verified = False
    packet.confidence = 0.0
    packet.state = {
        "source": "hercules",
        "signal": "hdrift_escalation",
        "escalate_hdrift": True,
        "free_energy": int(free_energy),
        "hdrift_escalation_cap": int(cap),
        "active_legs": list(active_legs),
        "n_active_legs": len(active_legs),
        "max_active_legs": max_active_legs,
    }
    packet.evidence = [
        {
            "source": "hercules-fep",
            "result": {
                "free_energy": int(free_energy),
                "n_active_legs": len(active_legs),
            },
        }
    ]
    packet.append(
        {
            "event": "hdrift_escalation",
            "source": "hercules",
            "free_energy": int(free_energy),
            "n_active_legs": len(active_legs),
        }
    )
    return packet


class Hercules:
    """Demigod facade over the chiral JEPA predictor and FEP head."""

    name = "hercules"

    def __init__(
        self,
        fep_surprise_threshold: int = 0,
        hdrift_escalation_cap: int = 1_000_000,
        max_active_legs: int | None = None,
        spiral_step: int = 1,
    ) -> None:
        self.predictor = ChiralJEPAPredictor()
        self.fep = FEPReductionHead(
            fep_surprise_threshold=fep_surprise_threshold,
            hdrift_escalation_cap=hdrift_escalation_cap,
            max_active_legs=max_active_legs,
        )
        self.spiral_step = int(spiral_step)
        self.q, self.q_inv = derive_frobenius_q(self.spiral_step)
        self.helical_cycle_count = 0
        self.active_feat_layer = NESTED_FEAT_FRAMES[0]
        self.consensus = FloatingConsensusCache()
        self.planner = OnlinePDPlanner()
        self.last_cycle: HelicalCycleResult | None = None
        self.last_conjugate_sum = 0

    def predict_latent(
        self,
        state: ChiralStateBundle,
        action_z: dict[int, tuple[int, int]],
        q: int | None = None,
        uniformizer_u: int = 3,
    ) -> ChiralStateBundle:
        return self.predictor.predict_latent(
            state,
            action_z,
            self.q if q is None else int(q),
            uniformizer_u,
        )

    def compute_jepa_energy(
        self,
        state: ChiralStateBundle,
        predicted: ChiralStateBundle,
        q: int | None = None,
    ) -> int:
        return self.predictor.compute_jepa_energy(
            state,
            predicted,
            self.q if q is None else int(q),
        )

    def step_active_inference(
        self,
        state: ChiralStateBundle,
        observation_r: Sequence[int],
        q: int | None = None,
        uniformizer_u: int = 3,
    ) -> FEPInferenceResult:
        return self.fep.step_active_inference(
            state,
            observation_r,
            self.q if q is None else int(q),
            uniformizer_u,
        )

    def refuse_learn(self, *_args: Any, **_kwargs: Any) -> None:
        """Hercules cannot call learn."""
        from resileos.kin.demigods.hierarchy import refuse_learn

        refuse_learn()

    def bind_session(self, session_id: str) -> None:
        """Open a live session/branch ref on the floating-consensus cache."""
        self.consensus.open_session(session_id)

    def release_session(self, session_id: str, *, reason: str = "finished") -> dict[str, Any]:
        """Drop a finished or FREE-tier-evicted branch without touching shared truths."""
        return self.consensus.release_session(session_id, reason=reason)

    def compact_session(self, session_id: str, compacted_prefix: Sequence[Any] | str) -> dict[str, Any]:
        """Replace a long branch history with a compacted prefix and evict dead tails."""
        return self.consensus.compact_session(session_id, compacted_prefix)

    def step_helical_feat(
        self,
        state: ChiralStateBundle,
        observation_r: Sequence[int],
        *,
        session_id: str | None = None,
        truth_prefix: Sequence[Any] | str | None = None,
        derived: Any = None,
        verified: bool = False,
        residual_energy: float | None = None,
        q: int | None = None,
        uniformizer_u: int = 3,
        cached_prefix_len: int = 0,
        uncached_len: int | None = None,
        decode_tokens: int = 1,
    ) -> HelicalCycleResult:
        """Run one helical feat cycle, retain consensus, and adapt the P:D split.

        Encode/prefill is ``d_plus``; derive/decode is ``d_minus``. The
        planner chooses how many legs each phase takes. Conjugate orders
        stay balanced. Residual energy under ``ε = 1/64`` is not retained
        as a new feat. ``frame_weight`` only ranks the active layer.
        """
        q_use = self.q if q is None else int(q)
        n = state.n
        q_work = int(n if uncached_len is None else uncached_len)
        plan = self.planner.plan(
            q=q_work,
            c=int(cached_prefix_len),
            t_out=max(1, int(decode_tokens)),
        )
        n_enc = max(1, min(n, int(round(float(plan["p_share"]) * n))))
        n_dec = max(1, min(n, n - n_enc if n > 1 else 1))
        encode_legs = list(range(n_enc))
        decode_legs = list(range(n - n_dec, n))
        next_cycle = self.helical_cycle_count + 1
        result = run_helical_cycle(
            state,
            observation_r,
            q_use,
            uniformizer_u,
            cycle=next_cycle,
            encode_legs=encode_legs,
            decode_legs=decode_legs,
        )
        energy = (
            float(residual_energy)
            if residual_energy is not None
            else min(1.0, float(sum(abs(int(x)) for x in observation_r) % 65) / 64.0)
        )
        retain = residual_energy_kept(energy)
        self.helical_cycle_count = next_cycle
        self.active_feat_layer = int(result.frame)
        self.last_cycle = result
        self.last_conjugate_sum = int(result.conjugate_sum)
        if session_id:
            self.consensus.open_session(session_id)
            if truth_prefix is not None and retain:
                payload = derived if derived is not None else {
                    "cycle": next_cycle,
                    "frame": int(result.frame),
                    "readout": result.next_state.readout_interference(),
                }
                if verified:
                    self.consensus.emit_dp_delta(
                        session_id,
                        truth_prefix,
                        payload,
                    )
                else:
                    self.consensus.insert(
                        session_id,
                        truth_prefix,
                        payload,
                        verified=False,
                    )
        p_time = float(plan["p_cost"]) * (1.0 + 0.01 * len(result.encode_legs))
        d_time = float(plan["d_cost"]) * (1.0 + 0.01 * len(result.decode_legs))
        self.planner.observe(
            q=q_work,
            c=int(cached_prefix_len),
            t_out=max(1, int(decode_tokens)),
            p_time=p_time,
            d_time=d_time,
        )
        return result

    def telemetry(self) -> dict[str, Any]:
        """Read-only JSON-serializable feat / consensus / planner summary."""
        cache = self.consensus.summary()
        p_share = float(self.planner.p_share)
        d_share = float(1.0 - p_share)
        return {
            "active_feat_layer": int(self.active_feat_layer),
            "helical_cycle_count": int(self.helical_cycle_count),
            "pd_split_ratio": float(p_share / d_share) if d_share else None,
            "p_share": p_share,
            "d_share": d_share,
            "floating_consensus_retention_count": int(cache["retention_count"]),
            "radix_prefix_dedup_savings_ratio": float(cache["savings_ratio"]),
            "evicted_branches": list(cache["evicted_branches"]),
            "nesting": FEAT_NESTING,
            "nested_frames": list(NESTED_FEAT_FRAMES),
            "frame_weight": float(feat_rank_weight(self.active_feat_layer)),
            "frame_weight_role": "ranking_only",
            "epsilon": 1.0 / 64.0,
            "epsilon_role": "residual_energy_floor",
            "conjugate_balance": int(self.last_conjugate_sum),
            "live_sessions": int(cache["live_sessions"]),
            "verified_truths": int(cache["verified_truths"]),
            "host_dedup_entries": int(cache["host_dedup_entries"]),
            "dp_delta_count": int(cache["dp_delta_count"]),
            "planner_observations": int(self.planner.observations),
        }


def _payload_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
        ensure_ascii=False,
    ).encode("utf-8")


def _payload_key(payload: Any) -> str:
    return hashlib.sha256(_payload_bytes(payload)).hexdigest()


def _as_tokens(prefix: Sequence[Any] | str) -> tuple[str, ...]:
    if isinstance(prefix, str):
        parts = tuple(part for part in prefix.split("/") if part != "")
        return parts if parts else (prefix,)
    if not isinstance(prefix, Sequence) or isinstance(prefix, (bytes, bytearray)):
        raise ValueError("truth prefix must be a string or a sequence of tokens")
    tokens = tuple(str(item) for item in prefix)
    if not tokens:
        raise ValueError("truth prefix must be non-empty")
    return tokens


def _common_prefix_len(left: Sequence[str], right: Sequence[str]) -> int:
    n = min(len(left), len(right))
    i = 0
    while i < n and left[i] == right[i]:
        i += 1
    return i


@dataclass
class _RadixNode:
    """Compressed radix node for a shared truth prefix."""

    edge: tuple[str, ...] = ()
    children: dict[str, _RadixNode] = field(default_factory=dict)
    terminal: bool = False
    payload_key: str | None = None
    delta_key: str | None = None
    refcount: int = 0
    verified: bool = False
    strength: int = 0
    holders: set[str] = field(default_factory=set)


class FloatingConsensusCache:
    """Radix-prefix truth cache with session refcounts and D→P deltas.

    Shared prefixes are stored once. Live branches hold refcounts on the
    path they still need. Verified truths stay after a branch finishes.
    Unreferenced unverified tails are evicted. Identical payloads intern
    in a host-dedup pool.
    """

    def __init__(self) -> None:
        self.root = _RadixNode()
        self._sessions: dict[str, list[_RadixNode]] = {}
        self._host_pool: dict[str, Any] = {}
        self._host_refs: dict[str, int] = {}
        self._naive_bytes = 0
        self._inserts = 0
        self._dp_delta_count = 0
        self._evicted_branches: list[str] = []
        self._retention_events = 0

    def open_session(self, session_id: str) -> None:
        sid = str(session_id)
        if not sid:
            raise ValueError("session_id must be non-empty")
        self._sessions.setdefault(sid, [])

    def _intern(self, payload: Any) -> str:
        key = _payload_key(payload)
        if key not in self._host_pool:
            self._host_pool[key] = deepcopy(payload)
            self._host_refs[key] = 0
        self._host_refs[key] = int(self._host_refs.get(key, 0)) + 1
        return key

    def _release_payload(self, key: str | None) -> None:
        if not key:
            return
        left = int(self._host_refs.get(key, 0)) - 1
        if left <= 0:
            self._host_refs.pop(key, None)
            self._host_pool.pop(key, None)
        else:
            self._host_refs[key] = left

    def _walk(self, tokens: tuple[str, ...]) -> tuple[_RadixNode, int]:
        node = self.root
        index = 0
        while index < len(tokens):
            child = node.children.get(tokens[index])
            if child is None:
                return node, index
            matched = _common_prefix_len(child.edge, tokens[index:])
            if matched == 0:
                return node, index
            if matched < len(child.edge):
                return child, index + matched
            node = child
            index += matched
        return node, index

    def match_prefix(self, prefix: Sequence[Any] | str) -> dict[str, Any]:
        tokens = _as_tokens(prefix)
        node, matched = self._walk(tokens)
        payload = None
        if node.payload_key and matched == len(tokens) and node.terminal:
            payload = deepcopy(self._host_pool.get(node.payload_key))
        return {
            "matched": int(matched),
            "complete": bool(matched == len(tokens) and node.terminal),
            "verified": bool(node.verified) if matched == len(tokens) else False,
            "strength": int(node.strength) if matched == len(tokens) else 0,
            "payload": payload,
            "refcount": int(node.refcount) if matched else 0,
        }

    def _split(self, node: _RadixNode, at: int) -> _RadixNode:
        rest = node.edge[at:]
        child = _RadixNode(
            edge=rest,
            children=node.children,
            terminal=node.terminal,
            payload_key=node.payload_key,
            delta_key=node.delta_key,
            refcount=node.refcount,
            verified=node.verified,
            strength=node.strength,
            holders=set(node.holders),
        )
        # Shared prefix stays held by the same sessions after the split.
        node.edge = node.edge[:at]
        node.children = {rest[0]: child}
        node.terminal = False
        node.payload_key = None
        node.delta_key = None
        node.verified = False
        node.strength = 0
        return child

    def _ensure_path(self, tokens: tuple[str, ...]) -> tuple[_RadixNode, list[_RadixNode]]:
        node = self.root
        path = [node]
        index = 0
        while index < len(tokens):
            head = tokens[index]
            child = node.children.get(head)
            remaining = tokens[index:]
            if child is None:
                child = _RadixNode(edge=remaining)
                node.children[head] = child
                node = child
                path.append(node)
                break
            matched = _common_prefix_len(child.edge, remaining)
            if matched < len(child.edge):
                child = self._split(child, matched)
                node = child
                path.append(node)
                index += matched
                if index < len(tokens):
                    nxt = _RadixNode(edge=tokens[index:])
                    node.children[tokens[index]] = nxt
                    node = nxt
                    path.append(node)
                break
            node = child
            path.append(node)
            index += matched
        return node, path

    def _hold_path(self, session_id: str, path: list[_RadixNode]) -> None:
        held = self._sessions.setdefault(session_id, [])
        for node in path:
            if node is self.root:
                continue
            if session_id not in node.holders:
                node.holders.add(session_id)
                node.refcount += 1
            if node not in held:
                held.append(node)

    def insert(
        self,
        session_id: str,
        prefix: Sequence[Any] | str,
        payload: Any,
        *,
        verified: bool = False,
    ) -> dict[str, Any]:
        """Insert a truth prefix, sharing any existing radix path."""
        self.open_session(session_id)
        tokens = _as_tokens(prefix)
        encoded = _payload_bytes(payload)
        self._naive_bytes += len(encoded)
        self._inserts += 1
        leaf, path = self._ensure_path(tokens)
        if leaf.payload_key is None:
            leaf.payload_key = self._intern(payload)
        elif verified:
            # Repeated verified insert strengthens rather than duplicating.
            self._dp_delta_count += 1
            leaf.strength += 1
        leaf.terminal = True
        if verified:
            leaf.verified = True
            leaf.strength = max(1, leaf.strength)
        self._hold_path(str(session_id), path)
        if leaf.verified:
            self._retention_events += 1
        return {
            "matched_tokens": len(tokens),
            "shared": leaf.refcount > 1,
            "verified": bool(leaf.verified),
            "strength": int(leaf.strength),
            "payload_key": leaf.payload_key,
        }

    def emit_dp_delta(
        self,
        session_id: str,
        prefix: Sequence[Any] | str,
        derived: Any,
    ) -> dict[str, Any]:
        """Turn a verified decode into a D→P delta on the shared prefix.

        If the prefix is already a verified consensus truth, only the
        delta is interned and the shared payload is strengthened. A miss
        stores the derived payload as a new verified prefix.
        """
        self.open_session(session_id)
        tokens = _as_tokens(prefix)
        match = self.match_prefix(tokens)
        encoded = _payload_bytes(derived)
        self._naive_bytes += len(encoded)
        self._inserts += 1
        if match["complete"] and match["verified"]:
            leaf, path = self._ensure_path(tokens)
            delta = {
                "kind": "D->P",
                "prefix": list(tokens),
                "derived": derived,
                "prior_strength": int(leaf.strength),
            }
            if leaf.delta_key:
                self._release_payload(leaf.delta_key)
            leaf.delta_key = self._intern(delta)
            leaf.strength += 1
            leaf.verified = True
            self._hold_path(str(session_id), path)
            self._dp_delta_count += 1
            self._retention_events += 1
            return {
                "kind": "D->P",
                "strength": int(leaf.strength),
                "shared_prefix_len": len(tokens),
                "delta_key": leaf.delta_key,
                "payload_duplicated": False,
            }
        stored = self.insert(session_id, tokens, derived, verified=True)
        stored["kind"] = "store"
        stored["payload_duplicated"] = False
        return stored

    def _evict_unreferenced(self) -> int:
        evicted = 0

        def walk(node: _RadixNode) -> bool:
            nonlocal evicted
            dead_heads: list[str] = []
            for head, child in list(node.children.items()):
                keep_child = walk(child)
                if not keep_child:
                    dead_heads.append(head)
            for head in dead_heads:
                child = node.children.pop(head)
                self._release_payload(child.payload_key)
                self._release_payload(child.delta_key)
                evicted += 1
            if node is self.root:
                return True
            if node.refcount > 0:
                return True
            if node.verified:
                return True
            if node.children:
                return True
            return False

        walk(self.root)
        return evicted

    def release_session(self, session_id: str, *, reason: str = "finished") -> dict[str, Any]:
        sid = str(session_id)
        held = self._sessions.pop(sid, None)
        if held is None:
            return {
                "released": False,
                "session_id": sid,
                "reason": reason,
                "evicted_nodes": 0,
            }
        for node in held:
            if sid in node.holders:
                node.holders.discard(sid)
                node.refcount = max(0, node.refcount - 1)
        evicted_nodes = self._evict_unreferenced()
        self._evicted_branches.append(sid)
        return {
            "released": True,
            "session_id": sid,
            "reason": reason,
            "evicted_nodes": int(evicted_nodes),
            "verified_truths": self.verified_truth_count(),
        }

    def compact_session(
        self,
        session_id: str,
        compacted_prefix: Sequence[Any] | str,
    ) -> dict[str, Any]:
        """Drop a session's long unique tail down to a compacted prefix."""
        sid = str(session_id)
        if sid not in self._sessions:
            raise ValueError(f"unknown session: {sid}")
        tokens = _as_tokens(compacted_prefix)
        match = self.match_prefix(tokens)
        payload = match["payload"] if match["payload"] is not None else {"compacted": list(tokens)}
        verified = bool(match["verified"])
        # Release current holds, then re-bind the compacted prefix.
        held = self._sessions.get(sid, [])
        for node in held:
            if sid in node.holders:
                node.holders.discard(sid)
                node.refcount = max(0, node.refcount - 1)
        self._sessions[sid] = []
        self.insert(sid, tokens, payload, verified=verified)
        evicted_nodes = self._evict_unreferenced()
        return {
            "session_id": sid,
            "compacted_tokens": len(tokens),
            "evicted_nodes": int(evicted_nodes),
            "verified_truths": self.verified_truth_count(),
        }

    def verified_truth_count(self) -> int:
        count = 0

        def walk(node: _RadixNode) -> None:
            nonlocal count
            if node.verified and node.terminal:
                count += 1
            for child in node.children.values():
                walk(child)

        walk(self.root)
        return count

    def stored_bytes(self) -> int:
        return sum(len(_payload_bytes(payload)) for payload in self._host_pool.values())

    def savings_ratio(self) -> float:
        if self._naive_bytes <= 0:
            return 0.0
        stored = self.stored_bytes()
        return max(0.0, 1.0 - (float(stored) / float(self._naive_bytes)))

    def summary(self) -> dict[str, Any]:
        return {
            "retention_count": int(self._retention_events),
            "savings_ratio": float(self.savings_ratio()),
            "evicted_branches": list(self._evicted_branches),
            "live_sessions": len(self._sessions),
            "verified_truths": int(self.verified_truth_count()),
            "host_dedup_entries": len(self._host_pool),
            "dp_delta_count": int(self._dp_delta_count),
            "inserts": int(self._inserts),
            "naive_bytes": int(self._naive_bytes),
            "stored_bytes": int(self.stored_bytes()),
        }


class OnlinePDPlanner:
    """Online iteration-time P:D split. No offline profiling.

    Prefill/encode cost follows ``cost(q, c)``:
    ``t_base + a*q + b*q*(c + q/2) + c_kv*c``. Decode/derive cost is
    ``(d_base + d_per * B) * t_out / B``. Observed cycle times update the
    coefficients by exponential averaging, then the split moves budget
    toward the slower phase.
    """

    def __init__(self) -> None:
        self.t_base = 1.0
        self.a_uncached = 1.0
        self.b_attn = 0.05
        self.c_kv = 0.1
        self.d_base = 1.0
        self.d_per = 1.0
        self.p_share = 0.5
        self.p_ema = 1.0
        self.d_ema = 1.0
        self.alpha = 0.4
        self.observations = 0

    def cost_qc(self, q: float, c: float) -> float:
        """Prefill/encode iteration cost ``cost(q, c)``."""
        qv = max(0.0, float(q))
        cv = max(0.0, float(c))
        if qv == 0.0:
            return 0.0
        return (
            self.t_base
            + self.a_uncached * qv
            + self.b_attn * qv * (cv + 0.5 * qv)
            + self.c_kv * cv
        )

    def decode_cost(self, t_out: float, batch: float = 1.0) -> float:
        b = max(1.0, float(batch))
        return (self.d_base + self.d_per * b) * max(0.0, float(t_out)) / b

    def plan(
        self,
        *,
        q: float,
        c: float,
        t_out: float = 1.0,
        batch: float = 1.0,
    ) -> dict[str, float]:
        p_cost = self.cost_qc(q, c)
        d_cost = self.decode_cost(t_out, batch)
        total = p_cost + d_cost
        instant = 0.5 if total <= 0.0 else p_cost / total
        # Blend toward the cost-balanced share; keep both phases alive.
        blended = 0.5 * self.p_share + 0.5 * instant
        self.p_share = min(0.9, max(0.1, blended))
        return {
            "p_share": float(self.p_share),
            "d_share": float(1.0 - self.p_share),
            "pd_split_ratio": float(self.p_share / (1.0 - self.p_share)),
            "p_cost": float(p_cost),
            "d_cost": float(d_cost),
        }

    def observe(
        self,
        *,
        q: float,
        c: float,
        t_out: float,
        p_time: float,
        d_time: float,
        batch: float = 1.0,
    ) -> dict[str, float]:
        """Update the online model from one measured cycle."""
        self.observations += 1
        pred_p = self.cost_qc(q, c)
        pred_d = self.decode_cost(t_out, batch)
        if pred_p > 0.0 and p_time > 0.0:
            scale_p = float(p_time) / pred_p
            mix = (1.0 - self.alpha) + self.alpha * scale_p
            self.a_uncached = max(1e-9, self.a_uncached * mix)
            self.t_base = max(1e-9, self.t_base * mix)
        if pred_d > 0.0 and d_time > 0.0:
            scale_d = float(d_time) / pred_d
            mix = (1.0 - self.alpha) + self.alpha * scale_d
            self.d_per = max(1e-9, self.d_per * mix)
            self.d_base = max(1e-9, self.d_base * mix)
        self.p_ema = (1.0 - self.alpha) * self.p_ema + self.alpha * max(0.0, float(p_time))
        self.d_ema = (1.0 - self.alpha) * self.d_ema + self.alpha * max(0.0, float(d_time))
        tot = self.p_ema + self.d_ema
        if tot > 0.0:
            # More budget to the slower phase: p_share falls when decode is slower.
            self.p_share = min(0.9, max(0.1, self.p_ema / tot))
        return {
            "p_share": float(self.p_share),
            "d_share": float(1.0 - self.p_share),
            "p_ema": float(self.p_ema),
            "d_ema": float(self.d_ema),
        }


def tiered_sptf(
    jobs: Sequence[dict[str, Any]],
    planner: OnlinePDPlanner | None = None,
) -> list[dict[str, Any]]:
    """Tiered shortest-processing-time order.

    Jobs rank first by feat ``frame_weight`` (level order only), then by
    online ``cost(q, c)``. The weight is never applied as a gain.
    """
    model = planner if planner is not None else OnlinePDPlanner()
    ranked: list[tuple[float, float, int, dict[str, Any]]] = []
    for index, job in enumerate(jobs):
        frame = int(job["frame"])
        weight = feat_rank_weight(frame)
        cost = model.cost_qc(float(job.get("q", 0.0)), float(job.get("c", 0.0)))
        ranked.append((-weight, cost, index, dict(job)))
    ranked.sort(key=lambda row: (row[0], row[1], row[2]))
    return [row[3] for row in ranked]


def make_hercules(
    fep_surprise_threshold: int = 0,
    hdrift_escalation_cap: int = 1_000_000,
    max_active_legs: int | None = None,
    spiral_step: int = 1,
) -> Hercules:
    """Factory matching the other Kin constructors."""
    return Hercules(
        fep_surprise_threshold=fep_surprise_threshold,
        hdrift_escalation_cap=hdrift_escalation_cap,
        max_active_legs=max_active_legs,
        spiral_step=spiral_step,
    )
