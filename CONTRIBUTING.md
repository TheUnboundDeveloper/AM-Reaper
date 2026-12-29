# Contributing

> **Doc status:** current as of **v4.2.0** · 2026-12-27 <!--@stamp-->

Thanks for wanting to help harden the RT-BE Series. The **RT-BE96U** is the primary
model; the project also ships **RT-BE86U**, **RT-BE88U**, **GT-BE98**, **GT-BE98 Pro**,
**GT-BE19000**, **ZenWiFi BQ16** and **ZenWiFi BQ16 Pro** (BCM4916 / WiFi 7) from one tree
(Asuswrt-Merlin 3006.102.10) plus a per-model overlay. Development happens on the branch `Dev-Uni`;
stable releases come from `Uni-Main`, which is reached by pull request from `Dev-Uni`. Open pull
requests against `Dev-Uni`.

1. **Set up the build environment** — read [`docs/DEV-SETUP.md`](docs/DEV-SETUP.md). It covers fetching the upstream source and toolchains, applying [`patches/`](patches/), the WSL/gcc-10.3 build recipe, and how to verify a change compiles and links.
2. **Understand what's already fixed** — [`docs/REAPER-FIXES.md`](docs/REAPER-FIXES.md) is the authoritative fix list. Check it (including the "deferred by decision" items) before re-reporting or re-fixing something.
3. **Security findings** — see [SECURITY.md](SECURITY.md). Please don't open public issues for exploitable bugs.
4. **Submitting changes** — open a PR that adds/modifies patch files in `patches/` (generated with `git format-patch` against upstream commit `ca72a61f8bc`, Asuswrt-Merlin 3006.102.10), with a note on how you build-verified it. Keep patches focused: one finding or one tightly-related class per patch.

Scope guardrails: the RT-BE Series (RT-BE96U primary, plus its BCM4916 siblings) only, open-source userspace only (never the proprietary blobs), and no behavior changes beyond what the hardening requires.
