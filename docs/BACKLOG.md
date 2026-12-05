# RT-BE Series "Reaper" — Backlog

> **Doc status:** current as of **v3.9.0** · 2026-12-05 <!--@stamp-->

What is left to do, one line per item, grouped by area. Status where known: **[owed]** (must be done), **[blocked]** (external cause), **[shelved]** / **[deferred]** (deliberately set aside),
**[watch]** (not a defect today; a guard to keep), **[needs data]** (waiting on a capture or report).
Fixed items move to **Pending Cut** until they ship; **[partial: ...]** there names what stays open.

**Priority** by impact on user-facing function: **[P1]** core function broken or at risk ·
**[P2]** degraded function, meaningful annoyance, or privacy exposure · **[P3]** cosmetic, polish,
internal quality, or deferred by decision.

> This file only *identifies* each item. The full record behind it — evidence, code references,
> hypotheses ranked, what to capture next — lives in the maintainer's private notes, one file per
> item, named after each entry as `↳ notes: <file>`. Applied security fixes are tracked in
> [`REAPER-FIXES.md`](REAPER-FIXES.md); the per-version history in [`CHANGELOG.md`](CHANGELOG.md).
> **Completed items are not kept here** — when something ships it is recorded in the changelog and
> dropped from this file. The per-pass change log of this file lives in the private notes too
> (`HISTORY.md`).

---

## Contents

- [Pending Cut](#pending-cut)
- [Open bugs / under investigation](#open-bugs--under-investigation)
- [Audit Findings](#audit-findings)
- [UI / UX polish](#ui--ux-polish)
- [Potential features to add](#potential-features-to-add)
- [Documentation](#documentation)

---

## Pending Cut

*Fixed in the source; ships with the next version. At the cut every line here leaves the backlog
(recorded in the changelog), except a **[partial: ...]** line: it goes back to its section with only the open part.*


---

## Open bugs / under investigation

*Not fixed yet — work still to start or finish.*

- **[P2] MLO on: a soft restart can leave Wi-Fi accepting no devices until a power cycle** **[cause open]** ↳ notes: `mlo-restart-radio-link.md`
- **[P3] Security review: the firmware's own one-time list entries show as changes to review** **[not started]** ↳ notes: `review-2026-11-24-cut-readiness.md`
- **[P2] GT-BE98: a 5 GHz Wi-Fi bridge (WDS) station drops for ~30 s** **[data asked of the reporter]** ↳ notes: `gt-be98-wds-drop-log-noise.md`
- **[P2] USB 3 writes run at half of reads on BCM4912 / BCM4916 models** **[A/B run owed]** ↳ notes: `usb3-write-ceiling.md`
- **[P2] AI Advisor: arming code and lockout move to reset-proof `/data/reaper/advisor/`** **[not scheduled]** ↳ notes: `advisor-arming-code-admin-reset.md`
- **[P2] Guest Portal on AiMesh nodes: sign-in and network separation for guests joining through a node** **[not verified]** ↳ notes: `guest-portal-aimesh-nodes.md`
- **[P3] Update-manifest signature stays inert (R09)** **[accepted]** ↳ notes: `manifest-signature-inert-r09.md`
- **[P3] DDNS: intermittent updates (v3.7.9)** **[reporter still checking]** ↳ notes: `ddns-flaky-v379.md`
- **[P2] BQ16: the Devices page reportedly does not show MLO devices properly** **[details needed]** ↳ notes: `bq16-devices-mlo-display.md`
- **[P2] Dashboard: clients shown on bands that do not match the Wireless Log (System Log)** **[reported; not started]** ↳ notes: `dashboard-band-vs-wireless-log.md`
- **[P2] Aqara G410 doorbell: control works but no video in the Aqara app or Apple Home (Bastion off)** **[reported; data asked]** ↳ notes: `aqara-g410-doorbell-no-video.md`
- **[P2] Alpha line: check the rest of the closed-object swap list for pairs that must cross together (the conn_diag case)** **[BQ16, BQ16 Pro checked; GT-BE19000, GT-BE98 left]** ↳ notes: `conn-diag-crash-bq16-alpha.md`

---

## Audit Findings

*Open items from the security and code reviews, one line each. `↳ report:` names the maintainer's
private review report and the finding ID in it; review reports are never published.*

- **[P1] Every supported model and hardware revision ships the drivers and radio firmware it needs: full per-model review** **[tester readings owed]** ↳ notes: `model-driver-completeness-review.md`
- **[P3] jQuery Mobile 1.4.5 (end of life) ships for the AiMesh add-node wizard** **[with the wizard rewrite]** ↳ report: `review-2026-11-03` B-4
- **[P3] Review coverage not reached: closed listener parsers, closed ioctl handlers, closed packet-path objects, some stock pages** **[watch]** ↳ report: `review-2026-11-17` (section 10)
- **[P3] Maintainer tooling proposals (2026-11-11)** **[approved 2026-11-11; 7 of 19 done]** ↳ notes: `tooling-proposals-2026-11-11.md`
- **[P3] Unused closed programs to remove after a consumer check** **[group B left; ceventd stays]** ↳ report: `review-2026-11-03` F-11 · notes: `unused-programs-2026-11-09.md`
- **[P3] Package versions: re-check network-facing packages against published CVEs** **[last 2026-12-01; 1-8 fixed, 9-11 wait on upstream]** ↳ report: `review-2026-11-30` F-9 · notes: `cve-check-2026-12-01.md`
- **[P3] Review 2026-11-30: 14 code defects that cannot be reached today** **[watch]** ↳ report: `review-2026-11-30` (section 5)
- **[P3] AP Isolation (Wi-Fi and LAN ports): stronger proof before a wired port counts as an AiMesh uplink** **[needs data]** ↳ report: `review-2026-11-30` C-5 · notes: `review-2026-11-30-remediation.md`
- **[P3] Release pipeline: the release run is tied to the tag's commit** **[not started]** ↳ report: `review-2026-11-30` F-5 · notes: `review-2026-11-30-remediation.md`
- **[P3] Release pipeline: the overlay gate checks closed objects, bootloader files and build flags** **[not started]** ↳ report: `review-2026-11-30` F-2 · notes: `review-2026-11-30-remediation.md`
- **[P3] Release pipeline: the cut records the platform tree in the provenance record** **[not started]** ↳ report: `review-2026-11-30` F-3 · notes: `review-2026-11-30-remediation.md`
- **[P3] Release pipeline: build image pinned by digest; the toolchain check becomes an error** **[after the first CI run]** ↳ report: `review-2026-11-30` F-6 · notes: `review-2026-11-30-remediation.md`

---

## UI / UX polish

- **[P3] Network page: the guest device picker lists only the router's own DHCP reservations, not ones an add-on keeps** **[not started]** ↳ notes: `field-feedback-v387-2026-11-30.md`
- **[P3] Reaper pages: the polishing redesign and formatting pass** **[not started]** ↳ notes: `loading-overlay-redesign.md`

---

## Potential Features to add

- **[P2] Code signing: manifest + images, with a pre-upload verdict** **[scheduled]** ↳ notes: `manifest-signing-shelved.md`
- **[P2] Two-tier admin credential for root-equivalent actions** **[designed 2026-10-19; owner call]** ↳ notes: `two-tier-admin-credential.md`
- **[P3] Security review: watch more settings** **[left: Wi-Fi security mode]** ↳ notes: `security-review-coverage.md`
- **[P3] Aura RGB lighting: merge ASUS's Aura LED support into every model that has the lights** **[not started]** ↳ notes: `aura-rgb-supporting-models.md`
- **[P3] Encrypted DNS on isolated guest networks: DoT / DoH to the network's own gateway, with the option 162 offer** **[field request 2026-11-22; owner call]** ↳ notes: `guest-isolated-encrypted-dns.md`
- **[P3] Dreadwatch lists on USB: a higher name limit while a USB store is attached** **[proposed; the limit to revisit]** ↳ notes: `dreadwatch-limit.md`
- **[P3] Language packs on demand: English-only image, the admin installs their language** **[idea, measured]** ↳ notes: `language-packs-on-demand.md`
- **[P3] Staged ("batch") changes: one save, minimal restarts** **[project]** ↳ notes: `staged-batch-changes.md`
- **[P3] Wallguard: "pause and record" - list what would have been blocked while a device was paused** **[idea; not started]** ↳ notes: `wallguard-pause-and-record.md`
- **[P3] Wallguard: show per device when its DNS bypasses the router** **[idea; not started]** ↳ notes: `wallguard-device-bypass-hint.md`
- **[P3] System Log: review the level each Reaper log line is written at (error, warning, info) and correct it** **[not started]** ↳ notes: `log-levels-review.md`
- **[P3] Ethernet port lock: a LAN port locks to the device first plugged into it until the admin clears it (sticky MAC)** **[idea; not started]** ↳ notes: `ethernet-port-lock.md`
- **[P3] AiMesh: recognise a device that uses a node's MAC where that node is not (log first; disconnect once the logs show no false hits)** **[needs data]** ↳ notes: `aimesh-node-impersonation-check.md`
- **[P4] Advanced tier: TLS interception for URL-level inspection** **[threat model first]** ↳ notes: `encrypted-dns.md`, `security-leftovers-plan-2026-11-10.md`

---

## Documentation

- **[P3] Add-on integration points: what an external audit may read** **[owner call]** ↳ notes: `secaudit-external-addon.md`
