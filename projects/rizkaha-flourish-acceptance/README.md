![Rizkaha / Flourish](banner.svg)

# Rizkaha / FLOURISH — Acceptance & Isolation Pack

Owner-isolation acceptance pack for a Firebase app: contract model, tests and candidate Firestore rules.

## The problem
A multi-user app must prove one user can never read or write another user's data before it can be trusted in production.

## What was built
A contract model with automated tests for owner save/read, cross-user read/write denial, anonymous denial and fail-closed behaviour, plus candidate owner-only Firestore rules and a guarded live-acceptance script. The main app code lives elsewhere and is not included here.

## Tech
Python (stdlib) contract model, Firestore rules, Node acceptance script

## Tests / verification
Automated tests: 6/6 passing (recorded 2026-12-20).

## Status (honest)
Acceptance pack complete; live production acceptance pending account access. Pre-revenue.

## Privacy note
This repository contains no client data, no prospect lists, no credentials and no personal contact details. Demo/sample data is synthetic.

---
Part of the portfolio of **Enjy Alkady** — AI operations & automation for small businesses (Egypt / GCC). More projects: https://github.com/enjyalkady1988155-design
