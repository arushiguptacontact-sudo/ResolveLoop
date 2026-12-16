---
policy_id: FP-PY-01
title: Payment execution and incorrect execution
owner: Payments
version: 1.0
applies_to: {products: [current_account, savings_account, payments], issues: [payment_or_transfer]}
---
# FP-PY-01 Payment execution and incorrect execution

## §1 Execution times
Outgoing transfers in euro (SEPA) and UK Faster Payments are credited to the payee's bank by the end of the next business day at the latest; instant payments within seconds.

## §2 Incorrect or late execution by Ferrow
If Ferrow fails to execute a payment correctly (wrong amount, duplicated, late, or not at all), we refund the incorrect amount without undue delay and restore the account, including fees and interest (FP-RM-03).

## §3 Deposits recorded incorrectly
If a deposit is recorded for less than the amount received, we correct it once our records (or the depositing channel's records) confirm the amount.
