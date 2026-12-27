#!/usr/bin/env python3
"""Idempotently create Stripe products/prices for Resileos billing (test or live).

Reads STRIPE_SECRET_KEY from the environment. Use a test-mode secret for local
runs. Creates:
  Plus            $20/mo              → STRIPE_PRICE_PLUS
  Pro API         $79/mo              → STRIPE_PRICE_PRO_API
  Credit pack     $10 one-time        → STRIPE_PRICE_TOPUP_10
  Pro overage     $5 / 50k steps      → STRIPE_PRICE_PRO_OVERAGE (optional)

Usage:
  export STRIPE_SECRET_KEY
  python scripts/stripe_setup.py

Does not write .env — prints the lines to paste.
"""
from __future__ import annotations

import os
import sys

PLANS = [
    {
        "plan": "plus",
        "name": "Resileos Plus",
        "description": "Plus UI_ONLY — hosted memory, 20,000 state_steps/mo",
        "unit_amount": 2000,
        "env": "STRIPE_PRICE_PLUS",
        "recurring": {"interval": "month"},
        "product_meta": {"resileos_product": "plus_monthly"},
    },
    {
        "plan": "pro_api",
        "name": "Resileos Pro API",
        "description": "Pro API — X-API-Key, 100,000 state_steps/mo",
        "unit_amount": 7900,
        "env": "STRIPE_PRICE_PRO_API",
        "recurring": {"interval": "month"},
        "product_meta": {"resileos_product": "pro_api_monthly"},
    },
    {
        "plan": "topup_10",
        "name": "Resileos $10 credit pack",
        "description": "One-time pack — 25,000 state_steps + 500 hdrift_escalations",
        "unit_amount": 1000,
        "env": "STRIPE_PRICE_TOPUP_10",
        "recurring": None,
        "product_meta": {"resileos_product": "topup_10"},
    },
    {
        "plan": "pro_overage",
        "name": "Resileos Pro API overage",
        "description": "Metered $5 per 50,000 extra state_steps",
        "unit_amount": 500,
        "env": "STRIPE_PRICE_PRO_OVERAGE",
        "recurring": {"interval": "month", "usage_type": "metered"},
        "product_meta": {"resileos_product": "pro_overage"},
    },
]


def main() -> int:
    key = os.getenv("STRIPE_SECRET_KEY", "").strip()
    if not key:
        print("Set STRIPE_SECRET_KEY to your Stripe secret key.", file=sys.stderr)
        return 1
    try:
        import stripe
    except ImportError:
        print("pip install stripe", file=sys.stderr)
        return 1

    stripe.api_key = key
    mode = "TEST" if "test" in key[:12] else "LIVE"
    print(f"# Stripe mode: {mode}")
    print("# Paste into .env:\n")

    existing_products: dict[str, str] = {}
    for prod in stripe.Product.list(limit=100).auto_paging_iter():
        meta = prod.get("metadata") or {}
        plan = meta.get("resileos_plan") or meta.get("resileos_product", "").replace(
            "_monthly", ""
        )
        if plan:
            existing_products[plan] = prod["id"]

    existing_prices: dict[str, str] = {}
    for price in stripe.Price.list(limit=100, active=True).auto_paging_iter():
        meta = price.get("metadata") or {}
        plan = meta.get("resileos_plan")
        if plan:
            existing_prices[plan] = price["id"]

    lines = []
    for spec in PLANS:
        plan = spec["plan"]
        if plan in existing_prices:
            price_id = existing_prices[plan]
            print(f"# reused price for {plan}: {price_id}")
        else:
            product_id = existing_products.get(plan)
            if not product_id:
                product = stripe.Product.create(
                    tax_code="txcd_10103001",
                    name=spec["name"],
                    description=spec["description"],
                    metadata={
                        "resileos_plan": plan,
                        **spec["product_meta"],
                    },
                )
                product_id = product["id"]
                print(f"# created product {plan}: {product_id}")
            else:
                print(f"# reused product {plan}: {product_id}")
            kwargs = {
                "product": product_id,
                "unit_amount": spec["unit_amount"],
                "currency": "usd",
                "metadata": {"resileos_plan": plan},
            }
            if spec["recurring"]:
                kwargs["recurring"] = spec["recurring"]
            price = stripe.Price.create(**kwargs)
            price_id = price["id"]
            print(f"# created price {plan}: {price_id}")
        lines.append(f"{spec['env']}={price_id}")

    print()
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
