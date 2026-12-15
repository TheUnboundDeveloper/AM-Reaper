# RT-BE Series "Reaper" — Backlog

> **Doc status:** current as of **v4.1.0** · 2026-12-14 <!--@stamp-->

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

- **[P2] AI Advisor: arming code and lockout move to reset-proof `/data/reaper/advisor/`** **[not scheduled]** ↳ notes: `advisor-arming-code-admin-reset.md`
- **[P2] Guest Portal on AiMesh nodes: sign-in and network separation for guests joining through a node** **[not verified]** ↳ notes: `guest-portal-aimesh-nodes.md`
- **[P2] DNS: names under "localhost" answered by the router itself, never forwarded (RFC 6761 section 6.3)** **[not started; after v4.1.0]** ↳ notes: `dns-localhost-local-answer-2026-12-14.md`
- **[P3] System Log: events only ASUS's Notification Center hears (AiMesh Ethernet join, a new device with Gatekeeper off, SSH lockout)** **[needs data]** ↳ notes: `nt-center-events-syslog-2026-12-08.md`
- **[P3] System Log: back-to-back DNS reloads at WAN start (one status block each, six a boot)** **[not started]** ↳ notes: `syslog-duplicate-lines-2026-12-13.md`, `node-log-collection-plan-2026-12-13.md`

---

## Audit Findings

*Open items from the security and code reviews, one line each. `↳ report:` names the maintainer's
private review report and the finding ID in it; review reports are never published.*

- **[P2] Gatekeeper: its rules rebuilt without taking them down first, as the other firewall layers are** **[planned 2026-12-14; not started]** ↳ notes: `gatekeeper-no-teardown-plan-2026-12-14.md`, `review-2026-12-13-surface.md`
- **[P2] Mesh firmware upgrade: a time limit for a unit that has its image and waits for the mesh to start the flash** **[needs data]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] jQuery Mobile 1.4.5 (end of life) ships for the AiMesh add-node wizard** **[with the wizard rewrite]** ↳ report: `review-2026-11-03` B-4
- **[P3] Review coverage not reached: closed listener parsers, closed ioctl handlers, closed packet-path objects, some stock pages** **[watch]** ↳ report: `review-2026-11-17` (section 10)
- **[P3] Maintainer tooling proposals (2026-11-11)** **[approved 2026-11-11; 11 of 18 done (1 dropped, 1 half)]** ↳ notes: `tooling-proposals-2026-11-11.md`
- **[P3] Unused closed programs to remove after a consumer check** **[group B left; ceventd stays]** ↳ report: `review-2026-11-03` F-11 · notes: `unused-programs-2026-11-09.md`
- **[P3] Web server: refuse a request addressed to a host name that is not the router's own** **[log-only trial first]** ↳ report: `review-2026-11-30` A-3 · notes: `review-2026-11-30-remediation.md`
- **[P3] Firewall: the guests' DNS redirect put back when the WAN-down redirect rules load** **[needs a closer look]** ↳ report: `review-2026-11-30` (section 5) · notes: `review-2026-11-30-remediation.md`
- **[P3] Package versions: monthly CVE re-check of network-facing packages** **[last 2026-12-01; next 2026-12-31]** ↳ report: `review-2026-11-30` F-9 · notes: `cve-check-2026-12-01.md`
- **[P3] libxml2: update 2.10.4** **[deferred: closed programs need .so.2; none reachable]** ↳ report: `review-2026-11-30` F-9 · notes: `cve-check-2026-12-01.md`
- **[P3] AP Isolation (Wi-Fi and LAN ports): stronger proof before a wired port counts as an AiMesh uplink** **[needs data]** ↳ report: `review-2026-11-30` C-5 · notes: `review-2026-11-30-remediation.md`
- **[P3] RT-BE86U: packet-buffer modules are the shared jumbo-frame builds; a reading from an RT-BE86U decides if it gets its own** **[needs data]** ↳ notes: `driver-check-followups-2026-12-07.md`
- **[P3] Web server: a request with a valid session never counts toward the slow-client limit** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Build checks: the board-id window check fails only for the models whose stock firmware checks it** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Tweaks: "Redirect the login page" says it needs HTTPS with a certificate the browser trusts** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Diagnostics: the stuck-process re-check samples all candidates together** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Update check: a router on a beta with the beta channel on - the stable of its number first, or a newer beta** **[owner call]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Dashboard: the "Whole mesh" label counts only AiMesh nodes that are online** **[needs data]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Code cleanup: leftovers of removed stock handlers (upload handlers, prototypes, the setup wizard's add-node branch)** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Code cleanup: one MAC-format check and one JSON escaper for rc, httpd and libovpn; page helpers into the shared kit** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Release pipeline: the two scan gates read a patch through the shared reader too** **[not started]** ↳ notes: `release-pipeline-plan-2026-12-14.md`

---

## UI / UX polish

- **[P3] Network page: the guest device picker lists only the router's own DHCP reservations, not ones an add-on keeps** **[not started]** ↳ notes: `field-feedback-v387-2026-11-30.md`
- **[P3] Aura RGB: stop shipping the stock light-effect page; the Reaper tab anchored on its own build switch, not on that file** **[after the tester check]** ↳ notes: `aura-rgb-supporting-models.md`
- **[P3] Firewall, Alerts tab, Email: the password field named "App password / SMTP key"; guide 4.1.1c lists the providers and their settings** **[not started]** ↳ notes: `alerts-email-auth-options-2026-12-14.md`

---

## Potential features to add

- **[P2] Code signing: manifest + images, with a pre-upload verdict** **[scheduled]** ↳ notes: `manifest-signing-shelved.md`
- **[P2] Two-tier admin credential for root-equivalent actions** **[designed 2026-10-19; owner call]** ↳ notes: `two-tier-admin-credential.md`
- **[P3] Security review: watch more settings** **[left: Wi-Fi security mode]** ↳ notes: `security-review-coverage.md`
- **[P3] Encrypted DNS on isolated guest networks: DoT / DoH to the network's own gateway, with the option 162 offer** **[field request 2026-11-22; owner call]** ↳ notes: `guest-isolated-encrypted-dns.md`
- **[P3] Dreadwatch lists on USB: a higher name limit while a USB store is attached** **[proposed; the limit to revisit]** ↳ notes: `dreadwatch-limit.md`
- **[P3] Language packs on demand: English-only image, the admin installs their language** **[idea, measured]** ↳ notes: `language-packs-on-demand.md`
- **[P3] Staged ("batch") changes: one save, minimal restarts** **[project]** ↳ notes: `staged-batch-changes.md`
- **[P3] Wallguard: "pause and record" - list what would have been blocked while a device was paused** **[idea; not started]** ↳ notes: `wallguard-pause-and-record.md`
- **[P3] Wallguard: show per device when its DNS bypasses the router** **[idea; not started]** ↳ notes: `wallguard-device-bypass-hint.md`
- **[P3] System Log: review the level each Reaper log line is written at (error, warning, info) and correct it** **[not started]** ↳ notes: `log-levels-review.md`
- **[P3] System Log: saved presets - named filters with a result (alarm raised / did it run), a starter set plus the user's own** **[planned 2026-12-06; not started]** ↳ notes: `system-log-presets-2026-12-06.md`
- **[P3] Ethernet port lock: a LAN port locks to the device first plugged into it until the admin clears it (sticky MAC)** **[idea; not started]** ↳ notes: `ethernet-port-lock.md`
- **[P3] AiMesh: recognise a device that uses a node's MAC where that node is not (log first; disconnect once the logs show no false hits)** **[needs data]** ↳ notes: `aimesh-node-impersonation-check.md`
- **[P3] AiMesh: node logs on the main router, labelled per node (client joins, leaves, deauth reasons, roaming; System Log and USB storage)** **[planned 2026-12-13; not started]** ↳ notes: `node-log-collection-plan-2026-12-13.md`, `aimesh-node-log-collection-2026-12-12.md`
- **[P3] Alerts, Webhook: an "Email API" format (Resend / Brevo / Mailgun style, JSON with a Bearer key) for mail without SMTP sign-in** **[not started]** ↳ notes: `alerts-email-auth-options-2026-12-14.md`
- **[P3] Alerts, ntfy: an optional "also email to" address, forwarded by the ntfy server** **[not started]** ↳ notes: `alerts-email-auth-options-2026-12-14.md`
- **[P3] Encrypted DNS advertisement (DHCP option 162): its own setting, with per-device exclusions** **[not started; after v4.1.0]** ↳ notes: `dnr-offer-switch-and-exclusions-2026-12-14.md`
- **[P4] Advanced tier: TLS interception for URL-level inspection** **[threat model first]** ↳ notes: `encrypted-dns.md`, `security-leftovers-plan-2026-11-10.md`

---

## Documentation

- **[P3] Add-on integration points: what an external audit may read** **[owner call]** ↳ notes: `secaudit-external-addon.md`
