---
policy_id: FP-PY-03
title: Missing incoming payments and payment tracing
owner: Payments
version: 1.0
applies_to: {products: [current_account, savings_account, payments], issues: [payment_or_transfer]}
---
# FP-PY-03 Missing incoming payments and payment tracing

## §1 Tracing
If a customer reports an incoming payment that has not arrived, we check our records for the amount and reference and, if not found, open a trace with the sending bank.

## §2 Funds received but not credited
If our records show the funds were received but not credited, we credit them immediately with interest (FP-RM-03).

## §3 Closed accounts
Funds received for a closed account are returned to the sender or paid to the customer's nominated account within 5 business days.
