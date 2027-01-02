# RT-BE Series "Reaper" — Backlog

> **Doc status:** current as of **v4.5.1** · 2027-01-01 <!--@stamp-->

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
(recorded in the changelog), except a **[partial: ...]** line: it goes back to its section with only the open part.
A **[not built]** line is wanted for the next version but not in the source yet: built before the cut, or it stays here.*

- **[P3] Page shell: the client and mesh counts from a counts-only request, not both full lists** **[not built]** ↳ report: `review-2026-12-20` P-19 · notes: `plan-2026-12-20-bugs-efficiency-lows.md`
- **[P3] Autofill guard: watch for new password boxes only on pages that have one or ask for it** **[not built: 17 pages need a scan() call first]** ↳ report: `review-2026-12-20` P-30 · notes: `plan-2026-12-20-bugs-efficiency-lows.md`
- **[P3] Front-chain script (hook.sh): its checks by shell built-ins** **[not built: the script runs once per build now]** ↳ report: `review-2026-12-20` C-P3 · notes: `plan-2026-12-20-bugs-efficiency-lows.md`

## Open bugs / under investigation

*Not fixed yet — work still to start or finish.*

- **[P2] Wi-Fi (BQ16 Pro, MLO on): radio firmware crash during a Wi-Fi restart, all radios down 30 minutes, no recovery; seen once** **[dumps read; the cause is in the closed radio firmware]** ↳ notes: `field-report-v420-bq16pro-wifi-crash-2026-12-21.md`
- **[P2] Wireless MAC Filter (BQ16 / BQ16 Pro): the list is saved for the base radio, not `wlN.1`, so a deny list blocks nobody** **[needs data: the tester's reply]** ↳ notes: `field-report-v420-bq16pro-wifi-crash-2026-12-21.md`
- **[P3] AiMesh (BQ16): three nodes' 2.4 GHz standby uplink stayed off after a router restart; the main links held** **[needs data: one node's log]** ↳ notes: `field-report-v450-bq16-mesh-drop-2026-12-30.md`
- **[P2] AiMesh (BQ16, MLO on): a node loses its MLO uplink for about six minutes; nodes connected through it drop too** **[node logs read: a node's radios stop answering; cause open]** ↳ notes: `field-report-v450-bq16-mesh-drop-2026-12-30.md`
- **[P2] AI Advisor: arming code and lockout move to reset-proof `/data/reaper/advisor/`** **[not scheduled]** ↳ notes: `advisor-arming-code-admin-reset.md`
- **[P2] Guest Portal on AiMesh nodes: sign-in and network separation for guests joining through a node** **[not verified]** ↳ notes: `guest-portal-aimesh-nodes.md`
- **[P2] QoS: "Trust DSCP marking" never applies to web ports, the built-in Web rule is checked first** **[not started]** ↳ notes: `qos-dscp-trust-2026-12-28.md`
- **[P3] Wi-Fi (GT-BE19000): the channel picker is the older build that can stop after a radar detection; no ASUS GPL has the newer one** **[left as it is by the owner; investigate later]** ↳ notes: `field-report-v450-bq16-mesh-drop-2026-12-30.md`
- **[P2] Security Review: watched files compared by a date text that changes when a file passes six months of age; compare the time as a number** **[needs the one-image row change; not started]** ↳ notes: `field-report-v450-be88u-review-fwlog-2026-12-31.md`
- **[P3] Security Review: an open port can carry the name of a child program that inherited it** **[watch; seen once, not reported as a change]** ↳ notes: `secaudit-feedback-2026-12-16.md`
- **[P3] System Log: an SSH lockout (only ASUS's Notification Center hears it) is not logged** **[needs a reading]** ↳ notes: `nt-center-events-syslog-2026-12-08.md`, `three-items-plan-2026-12-16.md`
- **[P3] Rules engine: a tester says custom rules do not reach IPv6 while the IPv6 sets are empty** **[needs a reading]** ↳ notes: `field-feedback-2026-12-21-secaudit-review-defaults.md`
- **[P3] QoS: "Trust DSCP marking" goes by a connection's first packet only; a later mark is not read** **[not started; study first]** ↳ notes: `qos-dscp-trust-2026-12-28.md`
- **[P3] Wi-Fi: switch off MSCS, SCS and DSCP Policy requests, which nothing serves (hex lines in the System Log)** **[not started]** ↳ notes: `wifi-mscs-hex-lines-2026-12-28.md`
- **[P3] Wi-Fi: a channel picker restart picks every radio's channel again; count restarts and moves before deciding on a Reaper check** **[proposed: watch-only first]** ↳ notes: `field-report-v450-bq16-mesh-drop-2026-12-30.md`
- **[P3] DDNS behind another router, lookup off, IPv6 update on: the private IPv4 address may be published beside the IPv6 one** **[read in the code only; not started]** ↳ notes: `field-report-v450-be98-ddns-private-wan-2026-12-30.md`
- **[P3] Self-monitor: with *Check IPv6 internet with a ping* on, IPv6 is judged by ping alone** **[not started]** ↳ report: `review-2026-12-20` E-6, F-2, F-B2 · notes: `plan-2026-12-20-bugs-efficiency-lows.md`, `field-report-bq16pro-2026-12-16.md`, `plan-2026-12-27-prerelease-fixes.md`
- **[P3] Top ribbon: the client count in access point, repeater and media bridge mode may read 0 or too low** **[nodes left out since v4.5.1; a reading in such a mode owed]** ↳ notes: `field-report-v450-be98-client-count-2026-12-30.md`

---

## Audit Findings

*Open items from the security and code reviews, one line each. `↳ report:` names the maintainer's
private review report and the finding ID in it; review reports are never published.*

- **[P3] Review 2026-12-20: the 28 low findings** **[open: C-6, C-7, E-4, F-4, the rest of B-2]** ↳ report: `review-2026-12-20` (section 3) · notes: `plan-2026-12-20-bugs-efficiency-lows.md`, `plan-2026-12-28-log-review-wallguard.md`
- **[P3] Review 2026-12-20: the 27 bugs with no security effect** **[one open: E-B2]** ↳ report: `review-2026-12-20` (section 4) · notes: `plan-2026-12-20-bugs-efficiency-lows.md`, `plan-2026-12-28-log-review-wallguard.md`
- **[P3] Review 2026-12-20: the 31 efficiency and performance items** **[open: P-09, 10, 14, 15, 31; on hold: P-13, 28, 29]** ↳ report: `review-2026-12-20` (section 10) · notes: `plan-2026-12-20-bugs-efficiency-lows.md`, `plan-2026-12-28-log-review-wallguard.md`
- **[P3] Watcher tick: the single-line settings read in one batch** **[deferred: needs a review-row hash test first]** ↳ report: `review-2026-12-20` E-P2 / E-P3 · notes: `plan-2026-12-20-bugs-efficiency-lows.md`
- **[P3] Web server: files served before login opened without following a link** **[deferred: add-on pages are links; needs a design]** ↳ notes: `review-2026-12-20-remediation.md`
- **[P3] Firewall log: the count of lines held back reads 0 for Warden's outbound chain** **[from v4.5.0; needs a decision on what to count]** ↳ report: `review-2027-01-01` F-1 · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] Review 2027-01-01: the deferred low findings** **[open: C-5, C-12, B-9.5, the rest of E-3]** ↳ report: `review-2027-01-01` · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] Review 2027-01-01: the efficiency items** **[open: D-3 / E-5, E-6, E-7, C-E1 to C-E7, A-6, F-7]** ↳ report: `review-2027-01-01` · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] Gatekeeper: a rule-script run started just before a restart of the layer can end after the new run and leave the older rules in force** **[open: rare; needs a run stamp in the script]** ↳ report: `review-2027-01-01-r11` C3-1 · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] Data Export: the Prometheus example loses its indentation in the built page (the page minify step joins spaces)** **[from before v4.5.1]** ↳ report: `review-2027-01-01-r11` D3-1 · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] Reviews of 2027-01-01 (second and third): the notes left open** **[open: see the note lists of the two reports]** ↳ report: `review-2027-01-01-r10`, `review-2027-01-01-r11` · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] DNSSEC: the old root key (KSK-2017, tag 20326) taken out of the trust anchors once it is revoked on 2027-01-11** **[not built: only in a version cut after that day]** ↳ notes: `dnssec-root-key-2027-01-01.md`
- **[P2] Mesh firmware upgrade: a time limit for a unit that has its image and waits for the mesh to start the flash** **[needs data]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] jQuery Mobile 1.4.5 (end of life) ships for the AiMesh add-node wizard** **[with the wizard rewrite]** ↳ report: `review-2026-11-03` B-4
- **[P3] Review coverage not reached: closed listener parsers, closed ioctl handlers, closed packet-path objects, some stock pages** **[watch]** ↳ report: `review-2026-11-17` (section 10)
- **[P3] Maintainer tooling proposals (2026-11-11)** **[approved 2026-11-11; 11 of 18 done (1 dropped, 1 half)]** ↳ notes: `tooling-proposals-2026-11-11.md`
- **[P3] Unused closed programs to remove after a consumer check** **[group B left; ceventd, nt_center, nt_monitor, wlc_nt stay]** ↳ report: `review-2026-11-03` F-11 · notes: `unused-programs-2026-11-09.md`
- **[P3] Package versions: monthly CVE re-check of network-facing packages** **[last 2026-12-27; next 2027-01-27; with the ASUS bulletins]** ↳ report: `review-2026-11-30` F-9 · notes: `cve-check-2026-12-19.md`, `cve-check-2026-12-27.md`
- **[P3] hostapd 2.10: a replayed 802.11r frame disconnects a client (CVE-2026-156772)** **[open: upstream fix does not cover this driver; 802.11r off]** ↳ notes: `cve-plan-v451-2026-12-29.md`
- **[P2] AiMesh: the node authentication and key hardening of ASUS firmware 102_39574 (December 2026)** **[needs a design; else waits for ASUS objects]** ↳ notes: `asus-39574-intake-2026-12-28.md`
- **[P3] Guest Portal: stricter handling of what a guest's device sends to the sign-in server (ASUS 102_39574)** **[part open code, part waits for ASUS]** ↳ notes: `asus-39574-intake-2026-12-28.md`
- **[P3] ASUS 102_39574: six security items that name no component, compared again once ASUS publishes the source** **[waits for the ASUS GPL]** ↳ notes: `asus-39574-intake-2026-12-28.md`
- **[P3] Wi-Fi: the radio firmware of 2026-11-16 (in ASUS 102_39574), compared and tried on an RT-BE88U** **[compared; on hold by the owner; needs a tester]** ↳ notes: `asus-39574-intake-2026-12-28.md`
- **[P3] ASUS bulletins CVE-2026-124614 and -75776: no component named** **[LAN only, a crash; waits for ASUS fixed objects]** ↳ notes: `cve-check-2026-12-27.md`
- **[P3] AP Isolation (Wi-Fi and LAN ports): stronger proof before a wired port counts as an AiMesh uplink** **[needs data]** ↳ report: `review-2026-11-30` C-5 · notes: `review-2026-11-30-remediation.md`
- **[P3] RT-BE86U: packet-buffer modules are the shared jumbo-frame builds; a reading from an RT-BE86U decides if it gets its own** **[needs data]** ↳ notes: `driver-check-followups-2026-12-07.md`
- **[P3] Build checks: the board-id window check fails only for the models whose stock firmware checks it** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Update check: a router on a beta with the beta channel on - the stable of its number first, or a newer beta** **[owner call]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Code cleanup: leftovers of removed stock handlers (upload handlers, prototypes, the setup wizard's add-node branch)** **[not started; the wizard branch still has a caller]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Code cleanup: one MAC-format check and one JSON escaper for rc, httpd and libovpn; page helpers into the shared kit** **[not started]** ↳ notes: `review-2026-12-13-surface.md`
- **[P3] Release pipeline: the two scan gates read a patch through the shared reader too** **[half done: the path check is; line reading is not]** ↳ notes: `release-pipeline-plan-2026-12-14.md`
- **[P3] Web server: refuse a request addressed to a host name that is not the router's own** **[logged since v4.2.0; refuse after a two-week soak]** ↳ report: `review-2026-11-30` A-3 · notes: `review-2026-11-30-remediation.md`, `plan-2026-12-18-eight-items.md`
- **[P3] Security Review: list a firmware program that runs code loaded from outside the firmware** **[not started]** ↳ notes: `plan-2026-12-28-log-review-wallguard.md`

---

## UI / UX polish

- **[P3] Pages: links without a style show in the browser's blue on 18 pages, hard to read on the dark background** **[not started; older than v4.5.1]** ↳ report: `review-2027-01-01` · notes: `plan-2027-01-01-v451-review-remediation.md`
- **[P3] Network page: the guest device picker lists only the router's own DHCP reservations, not ones an add-on keeps** **[not started]** ↳ notes: `field-feedback-v387-2026-11-30.md`
- **[P3] Wireless page: a radio that is off keeps its old channel until switched on; show the saved and the live value apart** **[needs a look]** ↳ notes: `field-report-bq16pro-2026-12-16.md`

---

## Potential features to add

- **[P2] Code signing: manifest + images, with a pre-upload verdict** **[on hold 2026-12-18: owner looking for another approach]** ↳ notes: `manifest-signing-shelved.md`
- **[P2] Two-tier admin credential for root-equivalent actions** **[designed 2026-10-19; owner call]** ↳ notes: `two-tier-admin-credential.md`
- **[P3] Encrypted DNS on isolated guest networks: DoT / DoH to the network's own gateway, with the option 162 offer** **[field request 2026-11-22; owner call]** ↳ notes: `guest-isolated-encrypted-dns.md`
- **[P3] Dreadwatch lists on USB: a higher name limit while a USB store is attached** **[proposed; the limit to revisit]** ↳ notes: `dreadwatch-limit.md`
- **[P3] Warden: a "Reset counters" button, as Dreadwatch and Wallguard have, and an optional reset at midnight** **[not started]** ↳ notes: `field-report-bq16pro-2026-12-16.md`
- **[P3] AiMesh: with no node paired, park the hidden backhaul networks on every band, 6 GHz included** **[field request 2026-12-18; owner call]** ↳ notes: `field-report-bq16pro-2026-12-16.md`, `aimesh-park-idle-backhaul.md`
- **[P3] Self-monitor: incident dumps older than 30 days removed (today the newest three stay until a new dump replaces one)** **[not started]** ↳ notes: `field-report-bq16pro-2026-12-16.md`
- **[P3] Wallguard and Dreadwatch: one never-block list for both (two files in two formats today)** **[idea; owner call]** ↳ notes: `field-report-bq16pro-2026-12-16.md`
- **[P3] Language packs on demand: English-only image, the admin installs their language** **[idea, measured]** ↳ notes: `language-packs-on-demand.md`
- **[P3] Staged ("batch") changes: one save, minimal restarts** **[project]** ↳ notes: `staged-batch-changes.md`
- **[P3] Wallguard: "pause and record" - list what would have been blocked while a device was paused** **[planned 2026-12-15; not started]** ↳ notes: `five-items-plan-2026-12-15.md`, `wallguard-pause-and-record.md`
- **[P3] Wallguard: show per device when its DNS bypasses the router** **[planned 2026-12-15; not started]** ↳ notes: `five-items-plan-2026-12-15.md`, `wallguard-device-bypass-hint.md`
- **[P3] Ethernet port lock: a LAN port locks to the device first plugged into it until the admin clears it (sticky MAC)** **[idea; not started]** ↳ notes: `ethernet-port-lock.md`
- **[P3] AiMesh: recognise a device that uses a node's MAC where that node is not (log first; disconnect once the logs show no false hits)** **[needs data]** ↳ notes: `aimesh-node-impersonation-check.md`
- **[P2] AiMesh: Reaper Optimization, a node uplink chosen from measured link quality (button with a confirm step, optional automatic mode)** **[planned 2026-12-28; not started]** ↳ notes: `plan-2026-12-28-reaper-mesh-optimization.md`
- **[P3] AiMesh: node logs on the main router, labelled per node (client joins, leaves, deauth reasons, roaming; System Log and USB storage)** **[planned 2026-12-13; not started]** ↳ notes: `node-log-collection-plan-2026-12-13.md`, `aimesh-node-log-collection-2026-12-12.md`
- **[P3] Alerts, Webhook: an "Email API" format (Resend / Brevo / Mailgun style, JSON with a Bearer key) for mail without SMTP sign-in** **[not started]** ↳ notes: `alerts-email-auth-options-2026-12-14.md`
- **[P3] Alerts, ntfy: an optional "also email to" address, forwarded by the ntfy server** **[not started]** ↳ notes: `alerts-email-auth-options-2026-12-14.md`
- **[P3] Encrypted DNS advertisement (DHCP option 162): its own setting, with per-device exclusions** **[planned 2026-12-15; not started]** ↳ notes: `five-items-plan-2026-12-15.md`, `dnr-offer-switch-and-exclusions-2026-12-14.md`
- **[P3] Policy Routing: an optional source on a destination-list rule, so a WireGuard rule bypasses the accelerator for that source only** **[field request 2026-12-16; not started]** ↳ notes: `pbr-source-scoped-wg-bypass-2026-12-16.md`
- **[P3] Security Review: about 27 more built-in settings, and the VPN user lists by user name** **[field request 2026-12-21; owner call]** ↳ notes: `field-feedback-2026-12-21-secaudit-review-defaults.md`
- **[P3] Firewall log: a choice to log only outbound dropped packets** **[field request 2026-12-31; owner call]** ↳ notes: `field-report-v450-be88u-review-fwlog-2026-12-31.md`
- **[P3] Alerts: an event for a successful SSH login** **[field request 2026-12-21; owner call]** ↳ notes: `field-feedback-2026-12-21-secaudit-review-defaults.md`
- **[P3] Wi-Fi: a banner and an Alerts event when a radio's firmware crashes and stays down; no automatic power cycle** **[waiting on the tester's report; owner call]** ↳ notes: `field-report-v420-bq16pro-wifi-crash-2026-12-21.md`
- **[P4] Advanced tier: TLS interception for URL-level inspection** **[threat model first]** ↳ notes: `encrypted-dns.md`, `security-leftovers-plan-2026-11-10.md`

---

## Documentation

- **[P3] Add-on integration points: what an external audit may read** **[owner call]** ↳ notes: `secaudit-external-addon.md`, `field-feedback-2026-12-21-secaudit-review-defaults.md`
- **[P3] Guide: a section for scripts - login and `http_id`, which posted fields a page saves, SSH logins per address, MLO's `apmN_mlo` values** **[not started]** ↳ notes: `field-report-bq16pro-2026-12-16.md`
