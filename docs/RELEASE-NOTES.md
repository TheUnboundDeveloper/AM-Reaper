# "Reaper" — Release Notes

> **Doc status:** current as of **v4.5.0** · 2026-12-29 <!--@stamp-->

| | |
|---|---|
| **Current rung** | **v4.5.0** <!--@treever--> — `3006.102.10_Reaper_v4.5.0`. **Internet-only and guest-pass devices reach only the router's basic services; a Policy Routing source rule takes the device's IPv6 and encrypted DNS with it; an AiMesh node is exempt only while it is online; Warden statistics that last; the checks that contact outside hosts are off by default; a WireGuard client's DNS address no longer pulls the router's own traffic into the tunnel; strongSwan, Samba, SQLite, FFmpeg and scp fixes; the ZenWiFi BQ16 and BQ16 Pro test releases v4.2.0a to v4.2.0c are part of the shared source.** Everything in v4.2.0 is included. See [`CHANGELOG.md`](CHANGELOG.md#v450--gatekeeper-limits-what-an-internet-only-device-may-use-of-the-router-policy-routing-takes-ipv6-warden-statistics-that-last-outside-checks-behind-switches-the-zenwifi-bq16-test-releases-folded-in). |
| **Newest published** | **v4.0.0** <!--@pubver--> (2026-12-09 <!--@pubdate-->), on all eight models, both variants each — the newest **release** image, and what "current version" means in [`../README.md`](../README.md). The router's own update check reads `updates/manifest_3006.txt` on the `main` branch; [`releases/latest.json`](../releases/latest.json) is its machine-readable mirror. Newer rungs also appear on the Releases page as **pre-releases**, marked `_BETA` in the filename and on the router's dashboard; the router's own update check offers those only when its beta channel is switched on. |
| **Base** | Asuswrt-Merlin 3006.102.10, ASUS GPL 102_40585 (upstream Asuswrt-Merlin/asuswrt-merlin.ng, commit `ca72a61f8bc`) from v3.6.0 for the RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro; 3006.102.8 before. The GT-BE98, GT-BE19000, ZenWiFi BQ16 and ZenWiFi BQ16 Pro were built on 3006.102.8 (branch `Dev-102.8`) from v3.6.0 to v3.9.0; from v4.0.0 they build from the same 3006.102.10 tree with the closed objects of their own ASUS GPL release |
| **Models** | ASUS **RT-BE96U** (primary) + **RT-BE86U**, **RT-BE88U**, **GT-BE98**, **GT-BE98 Pro** siblings (WiFi 7, Broadcom BCM4916), from v3.1.4 the **GT-BE19000** from v3.3.2 the **ZenWiFi BQ16** (BE25000, quad-band) and from v3.3.4 the **ZenWiFi BQ16 Pro** (BE30000, quad-band), all of which build and pass verification. From v4.0.0 all eight publish stable releases as well as `_BETA` pre-releases. |
| **Images** | Two variants per model — **with** or **without** the AI Advisor (§2) |
| **Rungs without images** | Many intermediate rungs were cut (or folded into the next cut) without a published full-fleet image — including v2.5.8–v2.5.9, v2.6.1–v2.6.9, v2.7.0, v2.7.2 and v2.7.4–v2.7.5. **Published full-fleet:** v2.4.9, v2.5.3, v2.5.7, v2.6.0, v2.7.1, v2.7.3, v2.7.6, v2.8.8, v3.1.0, v3.2.3, v3.6.2, v3.8.3 and **v4.0.0** (newest; the first with all eight models); later rungs appear as `_BETA` pre-releases. Every rung from v2.5.4 on is built on RT-BE96U, both variants; open items that need a second box or a reporter are listed in [`BACKLOG.md`](BACKLOG.md). |
| **Prior full-fleet releases** | **v3.8.3**, **v3.6.2**, **v3.2.3**, **v3.1.0**, **v2.8.8**, **v2.7.6**, **v2.7.3**, **v2.7.1**, **v2.6.0**, **v2.5.7**, **v2.5.3**, **v2.4.9** |
| **Per-version summaries** | The *What's new* sections below end at v3.4.8. From v3.4.9 the sections of [`CHANGELOG.md`](CHANGELOG.md) are the release notes. |

> A security-hardened, rebranded, de-clouded build of Asuswrt-Merlin for the
> RT-BE96U. This document is the release summary; the exhaustive security detail
> is in [`REAPER-FIXES.md`](REAPER-FIXES.md), the per-version history in
> [`CHANGELOG.md`](CHANGELOG.md), and the maintainer merge guide in
> [`GPL-MERGE.md`](GPL-MERGE.md).

---

## What's new in v3.4.8 — Dreadwatch, Security Review watch rules, the latency and loss chart

**Dreadwatch (off by default).** Warden's threat-domain blocking has its own page, **Warden › Dreadwatch**,
and now shows what it did: how many lookups it blocked, per feed, which names and which devices, and the
most recent blocked lookups. The router's resolver records only the lookups it blocks — never ordinary ones —
and the counts survive reboots. A **Test now** button proves the list is in force, and a coverage card says
whether devices with their own DNS or Firefox's DNS-over-HTTPS can get around it. Warden must be on; its
address feeds and countries can stay empty.

**Security Review you can tune.** Watch rules decide what is hashed, what is only checked for existence and
what is ignored, so files an add-on rewrites every hour stop filling the list. Each row can be accepted on its
own, or turned into a rule with one click. Every acceptance and rules change is logged — on the card, in the
system log and in `/jffs` — with who did it and what it covered. The rules survive firmware updates and travel
with a settings backup.

**Latency and loss chart.** With the latency probe on, the Traffic Analyzer draws latency and packet loss in
their own chart under WAN throughput, on the live view as well as the history windows, each on its own axis.

**Security fixes.** A full review of v3.4.7 found no unauthenticated way in at factory defaults; the one medium
finding (in the opt-in IPv6 device names) and five low ones are fixed. A device held by Gatekeeper can no
longer look names up through the router — every name points at the router, so the sign-in sheet still appears.
Files that older firmware left writable by every user under `/jffs` (among them the SSH authorized keys and the
VPN keys) lose that permission at every boot, and the Security Review lists any that gets it back. Detail in
[`REAPER-FIXES.md`](REAPER-FIXES.md).

**Smaller changes.** The abuse.ch feed hosts' addresses are added to Warden's whitelist once (removable), so a
country block can never stop the router fetching its own lists; Diagnostics v1.3.45.

## What's new in v3.4.7 — security review, threat domains, login watch

**Security review (off by default).** On Firewall › Status you can switch on a review that watches the
things router malware changes to survive: scripts and configuration files under `/jffs`, SSH keys, add-on
files, cron entries, and the settings that expose the router to the internet. Press **Accept current state
as baseline** once; from then on anything added, changed or removed is listed on that card, logged once, and
shown on the dashboard (an amber bar and the Security Review row on the Security Posture card) until you
accept the new state. Nothing is undone and no failure is declared — most changes are your own. After a
reboot the first check can take up to 10 minutes. The same card lists bursts of failed SSH or web logins
(ten or more from one source in five minutes). This is detection, not a wall: anyone with your admin login
can accept a baseline, and every acceptance is logged.

**Warden threat domains (off by default).** Warden can now block by name as well as by address: the
URLhaus and ThreatFox lists from abuse.ch become names that every network on the router answers with
"no such domain". Lists refresh with the nightly update, keep the previous download if a fetch fails, never
block the feed hosts, your NTP, DDNS or DNS-over-TLS names, and you can list exemptions. Only devices that
resolve through the router are covered.

**SSH over IPv6 from the internet is rate-limited.** The stock brute-force guard only ever covered IPv4;
with SSH open to the internet and IPv6 on, a sixth new connection from one /64 inside a minute is now
dropped. No setting; LAN access is never limited.

**Long-term storage on one USB volume.** A disk with two partitions could end up with history on both.
The Storage page now shows which volume holds Reaper's history and keeps it there; a box upgraded with
history already on a disk adopts the right volume by itself.

**Smaller fixes.** Devices behind an AiMesh node show the right connection and go offline promptly, and the
Devices page refreshes on its own; the Traffic Analyzer's latency and loss tiles stay put and the page says
when the collector is off; the Firmware page no longer badges every mesh node "Different version"; the
AiMesh channel fit treats an unknown DFS status as DFS and keeps a 160 MHz node's backhaul on a channel it
can hold; Warden's country-list host is whitelisted once so the router's own downloads are never blocked;
the front-chain watchdog names the rule it found; Diagnostics v1.3.41.

## What's new in v3.4.6 — the channel picker follows the AiMesh nodes, portal passcodes, WAN link reset

**AiMesh channel fit.** The 5 GHz channel picker stays on channels every mesh node can use; a radio found
outside the plan is moved back, and the controller holds still while a node joins. On by default, inert
without a node; switch on the Wireless page.

**Guest portal passcodes.** A passcode of 16 or more characters could never match; the field now stops at
15 and a longer stored value shows a hint.

**10G fibre ONTs.** The WAN port is power-cycled at switch init so the link renegotiates before
Energy-Efficient Ethernet goes off (ASUS's fix, via Asuswrt-Merlin 3006.102.10), plus the other hardening
carried from that release.

## What's new in v3.4.5 — Reaper routers as AiMesh nodes, mode changes in Reaper

**A Reaper router as an AiMesh node.** A factory-fresh Reaper router could not be added to a mesh. Reaper
keeps WPS switched off, and that also blocked the one WPS exchange a new node uses to receive the mesh's
settings. The router now turns WPS on for that exchange only, while it is joining; your WPS setting stays
off.

**Changing the operation mode.** Switching to Access Point, Media Bridge or back to Router now runs a
Reaper page instead of ASUS's setup wizard, and saves the same settings the wizard would. The MLO page's
"Get started" button opens Reaper's Wireless settings. Repeater mode still uses the ASUS wizard.

**QoS page.** The engine cards use two colours: green for what an engine does, amber for what it lacks.

## What's new in v3.4.4 — AiMesh with a Reaper main router, cleaner Wi-Fi logs

**AiMesh with a Reaper main router.** Upgrading the mesh from a Reaper main router could flash and reboot
the main router before the nodes had their image, and nodes showed a garbled version. The router now
follows AiMesh's own upgrade steps, nodes report the version correctly, and the firmware page can check
and upgrade nodes again. On a router that has not finished setup, the AiMesh page explains that AiMesh
starts once setup is done and links to it.

**Cleaner Wi-Fi logs.** Two kinds of log lines were noise: `WLC_SCB_DEAUTHORIZE error (-30)` after a
device left, and `RADIUS: starting accounting session` on every connection although RADIUS is not used.
Neither meant anything was wrong, and both are gone.

**Fewer restarts.** A USB disk with several partitions no longer restarts file sharing and the media
server once per partition, and file sharing no longer restarts (dropping open files) every time the
internet connection is renewed.

**Smaller fixes.** The QoS page's engine cards describe each engine correctly, the header tooltip says
what the System Log really holds, and Diagnostics v1.3.39 reports DNS Director per network.

## What's new in v3.4.3 — dropped packets on IPv6 DNS-over-TLS fixed, radios no longer lost on a network restart

**Dropped packets with IPv6 DNS-over-TLS.** If you used DNS-over-TLS with an IPv6 server through a 6in4
tunnel, the router's network hardware dropped some of those packets and the log filled with
`exceed max_sg_array 4` lines. The kernel now reshapes those packets before the hardware sees them. If you
added the `max_skb_frags` workaround to `services-start`, remove it after this upgrade.

**5 GHz and 6 GHz stay up through a network restart.** With Dynamic preamble puncturing on, changing an IPv6
or LAN setting could crash the 5 GHz and 6 GHz radios: they looked enabled but broadcast nothing, every device
fell back to 2.4 GHz, and only a power cycle brought them back. Reaper now pauses its radio monitors before any
network restart, so the radios survive it.

**Diagnostics v1.3.38** shows both: the hardware cap and its counters, DNS-over-TLS servers by family, a radio
whose firmware is down, and any radio crash with the restart that preceded it.

## What's new in v3.4.2 — the TCP-load hang fixed, a fixed WAN port at factory, the stock wizard closed, lldpd and OpenVPN security fixes

This rung replaces the withdrawn v3.4.0 beta and includes everything in it.

**The hang is fixed.** v3.4.0 could freeze or reboot under heavy TCP load because one of its kernel security
fixes could deadlock on its own timer. That path now carries the guard the upstream kernel has.

**Your WAN port stays yours.** A new or factory-reset router used to find its internet port by briefly joining
every port to the LAN. The factory default is now the port labelled WAN, so the ISP port never becomes a LAN
port; Auto-detect is still there on the WAN Ports page if you want it. An upgrade keeps whatever you chose.

**Quieter DNS defaults.** Device names across networks, IPv6 device names and the LAN name resolution check
now start switched off, like the rest of the DNS Failover page. Each is one click to turn on; an upgrade keeps
your settings.

**No more stock setup wizard.** Every remaining way into ASUS's first-run wizard is closed; a factory-fresh
router goes straight to the login and the Dashboard. The one window Reaper keeps - adding an AiMesh node - now
looks like the rest of Reaper and reads clearly in all 25 languages.

**The clock is right from the first boot.** In a zone with daylight saving, the setup page now writes the
correct DST rule for the zone you pick; before, a fresh router could run an hour behind from October.

**Security fixes:** lldpd (the daemon AiMesh uses for wired topology) could be crashed by a crafted frame from
the LAN (CVE-2026-46433); OpenVPN carries the 2.7.8 fixes (CVE-2026-88964, CVE-2026-84790); Samba's private
directory is no longer world-writable.

**Also:** IPv6 device names no longer flush the DNS cache every few minutes; Diagnostics v1.3.37 redacts IPv6
prefixes, client names and domains more thoroughly; a boot without internet can write its incident bundle
before the clock syncs; the LAN name check no longer slows its own cadence while an upstream is silent.

## What's new in v3.4.0 — SMB login works on the first start, the LAN name check, the header tooltip on every page, five kernel CVE fixes

**Shared folders: logging in works the first time.** On every boot - or the moment you switched the file server
on - the router's SMB password list was created empty, so Windows and every other client was refused until
something restarted Samba. Fixed: the accounts are enrolled before the server starts. If you had been working
around it with a restart, there is nothing to undo.

**The Internet status tells you when your devices cannot resolve names.** The router now checks, once a minute,
whether a device on your LAN can look up a name the way your devices do. While that fails, the Internet dot and
word on the Dashboard turn amber and a tooltip explains why (which servers went silent, for how long). Hover,
tap or focus the WAN pill or the Internet card. The check is on by default; the switch and the probe domain are
on the DNS Failover page, and the Diagnostics bundle reports it.

**That tooltip is on every page now, not just the Dashboard.** The header on every other page shows the same box,
the same readings and the same colours; an AP, repeater or bridge shows its mode there instead of a false
"Disconnected".

**Five kernel security fixes** (CVE-2023-52881, CVE-2024-47684, CVE-2024-50154, CVE-2023-6932, CVE-2024-50299),
all low severity on this platform.

**Also:** large host-list pastes on the Firewall and Policy Routing pages save correctly (they used to overflow
the request and silently keep rows the router never stored); renaming the router login no longer stops the
scheduled jobs until the next reboot; the navigation icons match between the Dashboard and the other pages;
Diagnostics v1.3.34.

## What's new in v3.3.9 — hardware QoS never shapes a shared LAN trunk, the ZenWiFi client list fills, one networkmap build on every model

**GT-BE98 and GT-BE98 Pro owners: v3.3.8 could make your main router unusable; v3.3.9 fixes it.** If your
internet cable is in the 2.5G WAN/LAN-1 jack and Hardware QoS is on, v3.3.8 applied the upload shaper to the
switch that also carries LAN ports 2-4 and a wired AiMesh node: very high CPU, a crawling GUI, no internet, a
node that would not rejoin. Reverting to v3.3.6 cured it, and so does v3.3.9: hardware QoS never shapes a port
that also carries your LAN. On that jack it stays off (the QoS page says so); move the cable to the 10G WAN
port to use hardware QoS, or use a software engine. Confirmed by the reporter on test images.

**ZenWiFi BQ16 / BQ16 Pro: the client list works.** The Dashboard client counts, the stock client list and the
AiMesh topology's per-node counts were empty on these two models since their first build (the Devices page
was always right). The router read the client tracker's table with the wrong layout; it now matches.

**GT-BE19000:** the clean room now builds it with the same client-tracker binary as every other model, so its
client list will populate once a unit runs in router mode.

## What's new in v3.3.8 — a kernel TCP race fixed, no world-writable files from rc, Traffic Analyzer tables to 50 rows, the sibling builds link again

**This is the first image with the v3.3.7 changes.** The v3.3.7 build failed on four models and on every
image without the AI Advisor, so there are no v3.3.7 images; everything listed under v3.3.7 below arrives
with v3.3.8.

**A kernel security fix (CVE-2026-43198).** A race when an IPv4 device connects to a router service that
listens on both IPv4 and IPv6 could let the kernel use a connection before it was fully set up.

**Files the router's services create are no longer writable by every user.** Until now they were, which let
a non-root service change a file before the router read it back. If you run an add-on that writes into such a
file as a non-root user, it now has to set its own permissions.

**Traffic Analyzer.** Top Devices and Top Talkers each have a 10 / 20 / 30 / 50 rows selector, remembered in
your browser, and the tables keep their layout as rows come and go.


## What's new in v3.3.7 — IPv6 across the firmware, names across networks, a private /tmp, the app installer removed

**IPv6 works throughout.** If your connection has IPv6 (native or a tunnel), the Dashboard, Devices,
Connections, Traffic Analyzer, Gatekeeper, Service Intercept and the watchdog now see and handle it.
The Dashboard's Internet card shows your IPv6 address as soon as it comes up, without a reload, and the
client list shows each device's IPv6 address.

**Device names across networks.** A DNS filter or log on one of your VLANs (AdGuard, Pi-hole) now sees
main-LAN devices by name instead of by address, and the other way round - including devices that talk
over IPv6. Guest networks are never included. Both are switches on the DNS Failover page, on by default.

**DNS failover handles dual-stack resolvers.** A LAN DNS server with both an IPv4 and an IPv6 address
is checked on both, and a face that stops answering is set aside on its own.

**A firewall-wiping bug is gone.** Every time the dynamic DNS client stopped (each internet reconnect,
each DDNS retry), a stock routine rebuilt the firewall from an old copy and silently dropped guest
isolation, Gatekeeper, Warden and your rules. It no longer does.

**Hardware QoS works on PPPoE.** On a PPPoE (or PPTP/L2TP) internet connection, Hardware QoS sorted
traffic into its classes but never applied the upload limit, so nothing was actually prioritised. It
now shapes the physical internet port. Set the upload speed a little below what your line delivers.

**Security.** Your dynamic-DNS password no longer appears in the system log. The router's temporary
files are now private to the router itself, so a compromised service cannot tamper with them. The ASUS
app installer for USB add-ons (Download Master and similar) is removed: it downloaded over an
unencrypted connection, and nothing else on the USB Application page changes. Site Survey exports open
safely in a spreadsheet.

Also: the Firewall page's Apply responds to the first click, the Devices page no longer cuts off its
last column, Rule Status never uses a real device's address as a test address, and the diagnostics
report covers all of the above.


## What's new in v3.3.6 — the WAN port stays out of the LAN, WAN Ports replaces the Dual WAN tab, a quieter Traffic Analyzer, real Site Survey security names

**Your internet port stays out of your local network.** With the WAN port on Auto (the factory
setting), the router used to find the internet port by joining the candidate ports to your local
network - at every boot and every time the internet link dropped - for about half a minute each time.
v3.3.6 remembers the port once it has found it and never joins it to the local network again. If you
move the cable, pick the new port or press **Detect again**.

**WAN > WAN Ports** replaces the Dual WAN tab. It shows which port carries your internet connection,
says plainly that Auto searches several ports even with Dual WAN off, and holds everything the Dual WAN
tab held. It saves exactly what the old tab saved.

**Traffic Analyzer no longer loads the router on a busy network** (for example a device holding
thousands of connections open): it reads the connection table at a pace set by how long the read takes.

**Site Survey** names each network's security the way your phone does (WPA2-Personal,
WPA2/WPA3-Personal, WPA2-Enterprise ...) instead of showing many as WEP, says "0 networks" for an empty
band instead of a refused scan, and keeps its column headings in view while you scroll.

Also: three fixes from the 2026-10-06 security audit (a WireGuard client file needs a login, the name
map listens to your LAN only, strongSwan 6.0.6 security fixes) and a smoother Flow Explorer detail
panel.


## What's new in v3.3.5 — an update keeps the DTIM Interval you set

**Your DTIM Interval is yours again.** Updating to v3.3.4 from an earlier Reaper reset the DTIM
Interval to 1 on every radio, even when you had set a different value (for example 3, which
Apple recommends for battery life). v3.3.5 removes that: a firmware update never changes the DTIM
Interval you have. A new or factory-reset router still starts at 1.

If you ran v3.3.4, check Wireless > Wireless Settings. The system log line "DTIM interval set to
1 ... (was N)" shows the value you had. Everything else in v3.3.5 is the same as v3.3.4, whose
prerelease images have been withdrawn.


## What's new in v3.3.4 — a real Site Survey, destination names in the Flow Explorer, Policy Routing rebuilds without a gap, the ZenWiFi BQ16 Pro joins

**A real Site Survey.** Network Tools > WiFi Site Survey now lists every network each radio can
hear, not just the first few channels, and tells you what each radio did: how many networks it
found, or why it found none. Neighbouring networks are shown as one card per channel, with your
router's channel marked. A 5 GHz radio on a radar channel cannot scan where it is; the new **Scan
with channel move** button briefly moves it to a channel that can scan, lists the band, and moves it
back. Its clients drop for the scan, and you confirm before it starts.

**Names in the Flow Explorer.** System Log > Connections now shows the name a device looked up
(for example `video.example.com`) above the address it connected to. The names come from the DNS
answers your devices already receive; nothing extra is looked up. A **Names** switch on the page
turns the feature off and deletes what was learned. In Advanced view the detail panel now follows
you down the list.

**Steadier connections.** Applying a Policy Routing change no longer drops traffic for a moment
while the rules are rebuilt. A brief ISP outage no longer makes the router switch DNS servers back
and forth. A router whose clock was already right at boot now reports it as synced, so VPN clients,
scheduled jobs and add-ons start on time instead of waiting twenty minutes or more.

**Under the hood.** The firewall checks its own rules and restores them if something changes them
behind its back; the Diagnostics report reads a boot that rotated out of the live log and flags a
clock that never synced; a stray file that could never run on this router is gone from the image;
the DTIM Interval defaults to 1 on every radio; the Rule Status page now checks that LAN
traffic leaves with the router's address; two misleading boot log lines are gone; the Wireless
Settings schedule grid opens next to the row you clicked; the firmware page no longer shows buttons
that do nothing; 94 more interface strings are translated in all 25 languages.

**Known issue: check your DTIM Interval after updating.** The first boot of v3.3.4 over an earlier
Reaper sets the DTIM Interval to 1 on every radio, replacing a value you chose (for example 3,
which Apple recommends for battery life). The system log line "DTIM interval set to 1 ... (was N)"
shows the old value. Set it again under Wireless > Wireless Settings; it is not changed after that.
v3.3.5 removes this, and the v3.3.4 prerelease images were withdrawn.

**New model: ZenWiFi BQ16 Pro** (BE30000). It builds and passes the same verification as the other
models and publishes as a prerelease. No one has run it on hardware yet, so treat the first image
as a test build.


## What's new in v3.3.3 — USB volumes survive the boot order and a reboot, dnsmasq rides out a WAN re-home, client lists fill in Access Point mode, less background churn

**USB drives at boot and reboot.** If a program on your USB drive is part of the LAN's DNS - an
Entware setup whose dnsmasq log or config lives on the drive - the router no longer loses DNS and
DHCP while the drive is still coming up at boot: the resolver starts without the missing file and
is restarted with it once the drive is mounted. A drive whose first mount fails is tried again, a
disk check that overruns is stopped cleanly instead of blocking the mount for good, and a reboot
now stops the programs on the drive, turns off a swap file on it and unmounts it cleanly - the
same fix v3.3.2 made for firmware flashes. A kernel safety that could turn a long stall on a slow
USB disk into a silent reboot loop is held off through boot and every mount.

**DNS during a WAN hiccup.** When the ISP link dropped and came back, the router's resolver could
exit for about twenty seconds, taking LAN DNS and DHCP with it. It now rides the hiccup out.

**Access Point mode.** On a router running as an access point, the Network page, Parental Controls
and the QoS device pickers now list your clients; they were empty because those pages rely on
DHCP data an access point does not have.

**Snappier interface, quieter router.** The Diagnostics report no longer freezes the web interface
while it is collected; the Warden page's status poll and the firewall rebuilds do far less work;
the traffic collector spawns one process per query instead of four; a 230-line memory dump no
longer lands in the system log on every boot. The dashboard's Security Posture card no longer cuts
off its right column on a laptop-width window, the interface fits phone screens edge to edge, and
the Warden list boxes stack on narrow screens.

## What's new in v3.3.2 — a flash releases the USB volumes first, the setup box ends in the reboot screen, the ZenWiFi BQ16 joins

**Firmware upgrades with a USB drive attached.** Upgrading used to unplug the USB drive in
software while Entware, a dnsmasq writing its log to the drive and the traffic history were
still using it. The unplug failed for about forty seconds, the router flashed anyway, and the
drive came back dirty: on the next boot it mounted late, and anything that needed it at startup
(an Entware-based DNS setup, for one) failed. A flash now stops those programs first, the way a
normal reboot does - your `services-stop` script runs, then anything still using the drive is
stopped - and unplugs a drive nothing is using. A router that has just been flashed also no
longer refuses its first service restarts.

**First boot.** The setup box shown after a factory reset no longer lets a browser's saved login
fill the router password into the Wi-Fi password field. Nothing is filled in for you, the router
login name is lowercase only, and the button now reads **Apply & Reboot**: after it, the page
shows the same rebooting countdown as the Reboot button and returns to the login page when the
router is back, instead of reloading itself while the router restarts.

**New model: ZenWiFi BQ16 (BE25000).** The quad-band ZenWiFi BQ16 now builds from the same tree
as the rest of the fleet, both variants. It is published only as a prerelease until a unit has
run it; if you have one and can test, see the issue tracker.

## What's new in v3.3.1 — a minimum channel width on Auto, one factory state, the setup box finishes the main network

**Wireless.** A new per-radio switch on Wireless › Settings, **Minimum width on Auto**, keeps the
automatic channel picker at 80 MHz or wider - "80/160 MHz" on 5 GHz, "80/160/320 MHz" on 6 GHz -
instead of letting it narrow the whole channel to 40 or 20 MHz when part of it is busy. Those are
the widths preamble puncturing works at, so the two pair: the picker keeps the wide channel and
puncturing cuts the busy slice out of it, and the puncturing rows, locked on Auto bandwidth until
now, open once the floor is on. Each client still uses what it supports within the width
the radio is on. If the radio cannot hold it - after radar, or with no wide channel free - the floor
is lifted for 30 minutes and re-arms by itself; the Settings cell says so. Off by default. Dynamic
puncturing's confirmation scan now also uses the neighbouring networks it hears and each channel's
noise and PHY error figures, and with a scan source an excluded slice is put back only after a scan
agrees it is clean; the Wireless Quality card shows what the scan found. It now also watches the
radio's own noise and error figures, which can reveal interference that never shows as busy
time, and uses them to decide when a confirmation scan is worth running. After each change it
checks whether your devices' speeds and retries got better or worse, and takes a slice back off
if most of them got worse. A confirmation scan that loses a connected device stops all further
scans on that radio, and the Active source no longer scans while the radio itself is busy. When
the minimum width re-arms on a radio that is already wide, it no longer restarts the channel
picker, so the channel stays put. A new **Interference mitigation** row exposes the radio driver's
hardware adjacent-channel mitigation; in testing it did not improve speeds, so leave it on Driver
default unless advised otherwise.

**IPv6.** Stateful mode now also offers SLAAC, so devices without a DHCPv6 client (Android, most
Linux VMs and containers) get an IPv6 address again. Devices that use DHCPv6 may now show a SLAAC
address beside their lease.

**DNS on a VLAN network.** A DNS server that lives on one of the router's VLAN (Guest Network Pro)
networks and is set as the WAN DNS server is no longer routed out the WAN, which made every query
to it time out.

**First boot.** Every model now resets to the same state: admin/admin and open Wi-Fi, secured
through the setup box. Units with a printed Wi-Fi key used to skip the box, which left the main
network's card unclickable on the Network page. The box now reboots the router after saving (about
three minutes) so the main network is created properly, and the Network page points to the box
while it is missing.

**Dual WAN.** The WAN pill at the top of every page follows the line that is carrying traffic after
a fail-over, as the dashboard already did.

**AiMesh in Access Point mode.** On a router set to Access Point, repeater or media-bridge mode, the
AiMesh page's node cards showed no connected devices. They now list and count the devices on each
node and on the router itself, from the same presence data the dashboard has used in those modes
since v3.1.6. A router in normal routing mode is unchanged.

## What's new in v3.3.0 — pppd, strongSwan and Tor security fixes, Gatekeeper and firewall restarts

**Security.** pppd fixes CVE-2026-85495: a PPPoE peer on the WAN side could overrun a buffer before
authentication by repeating a configuration option. If you connect over PPPoE, update. An MS-CHAP
challenge that was too short is no longer read past its end. strongSwan takes the seven official
patches from 2026-09-07 (certificate parsing and EAP identity binding) and Tor moves to 0.4.9.13;
both are off unless you turned them on.

**Gatekeeper.** Applying settings that restart the firewall (the System page, for one) while
Gatekeeper was on could make two copies of Gatekeeper's rules collide. Its per-device rules came out
in the wrong order and a VLAN network lost internet access for new connections until that network
was restarted. Gatekeeper now waits for the firewall restart to finish.

**Rule Status.** On a router blocking about 30 or more countries in Warden, the VPN-server and
port-forward rows could show Unsuccessful because they were tested from an address the threat feed
blocks. Only the report was wrong; real traffic was not affected.

## What's new in v3.2.9 — OpenSSL 3.5.9, first-boot setup, Dual WAN backup, USB format

**Security.** OpenSSL 3.5.9 fixes CVE-2026-84782 (High: a DTLS retransmission could disclose heap
memory to the peer or crash) and five Low issues in CRL handling, QUIC and elliptic-curve timing.
Also fixed: CVE-2023-52340 (forged IPv6 "packet too big" messages could fill the route cache and take
IPv6 down) and CVE-2022-1304 (a crafted USB disk could crash the disk check).

**First-boot setup box.** After a factory reset, setting up through the banner's box now leaves the
main network usable on the Network page. Before, its card could not be opened until a guest network
was added.

**USB Format and Scan** act on the disk you picked (field report: Format did nothing), and a scan says
when a FAT or exFAT disk cannot be checked.

**Dual WAN.** When the backup line takes over, the Dashboard shows it as connected with its address,
and the WAN LED lights red and white together (red alone while the backup is down).

**Wireless.** Dynamic preamble puncturing no longer disturbs a radio restart (field report: a radio
died until reboot). AiMesh "Ethernet Backhaul Mode" is renamed "Ethernet-Only Backhaul", which is
what it does.

**Firewall.** The rules engine refuses lists longer than it can apply instead of dropping the rest,
and a save that fails for lack of space keeps your edits and the last good ruleset. Warden applies
its rules in one batch. Rule Status now tests each rule from the zone it names.

**Diagnostics** (v1.3.24) add roaming, scheduler, DFS and security settings and a warning when logs
are kept in RAM while a USB disk is attached.

## What's new in v3.2.8 — preamble puncturing, a Dual WAN that settles at boot, and add-ons find their menu again

**Preamble puncturing (Wireless › Settings, 5 and 6 GHz, Wi-Fi 7 at 80 MHz or wider).** A radio can
now exclude one slice of a wide channel from transmission and keep using the rest, instead of
narrowing the whole channel because a neighbour sits inside it. Four modes per radio: **Off**
(default), **Fixed channel**, **Follow channel** (survives automatic channel changes) and
**Dynamic**. The slice applies live with no radio restart, the beacon advertises it, and Wi-Fi 6
clients are narrowed by the driver where needed. Only the slices the driver accepts are offered;
the primary is never punctured.

**Dynamic mode** is a slow, conservative controller (`rpunctd`): it reads the radio's own
carrier-sense counters without disturbing clients and switches a slice off only when it stays busy,
the change is legal and the expected capacity gain is meaningful, then leaves it alone for the
minimum interval. Sensitivity presets (Conservative by default, Balanced, Aggressive), three
monitoring sources (Passive, plus optional short confirmation scans) and overrides for gain and hold.
Every decision is one log line that says why; Wireless › Wireless Quality gains a card showing it.
This is Reaper's own policy layer over the static control: Broadcom's dynamic puncturing is not in
this SDK.

**Add-ons.** Installers that register their page by editing the menu after a stock page (Skynet,
MerlinAU, YazFi) now find that anchor again: the stock lines Reaper replaced are kept as hidden
entries, and the add-on lands in the Addons section like every other. FlexQoS still cannot install:
it requires Adaptive QoS, which Reaper does not carry.

**Dual WAN settles at boot.** Switching lines restarts the line being left, and the stock watchdog
allowed only about 6 s before the next switch while a LAN-port WAN needs 15–20 s to come back, so
from boot the two lines could keep failing each other over. After a switch the next one now waits up
to 30 s, ending as soon as the new line connects; a line that is really down still fails over.

**WAN watchdog fixes.** Nine defects in the stock ASUS watchdog are fixed: a backup-line DNS check that
could leave a stray copy of the watchdog running, a small leak on every check while on the backup, a
ping target that could skip validation, and several bugs in the "no internet" redirect page's small
web server, including idle connections that were never closed and could lock it up.

**Firewall.** A rule placed ahead of Reaper's chains in FORWARD that matched only a port or an
interface is no longer treated as safe; only a destination-specific rule is. Rule Status "Re-check
now" runs in the background instead of stalling the admin pages.

**Security.** strongSwan CVE-2026-78127, CVE-2026-78135 and CVE-2026-78133 (upstream 6.1.0 fixes; the
IPsec server ships off) and kernel CVE-2026-90110 (inetpeer, reachable from the WAN).

**Diagnostics** (v1.3.22, v1.3.23) report both puncturing modes, and for Dual WAN the mode, watchdog
and probe settings, both units and the live default route, plus a finding when the log level is
hiding the router's own WAN decisions; a hardware block names the SoC, clocks, board ID, LAN switch
and radio chips.

## What's new in v3.2.7 — Dual WAN fail-back fix

**The primary WAN stays up after fail-back.** In Dual WAN fail-back mode, when the primary line
recovered and the router switched back to it, a single slow check right after the switch was enough
to fail over to the backup again and restart the primary connection. On PPPoE that showed as the
primary WAN flapping until the backup cable was unplugged. The cause was a counter in the stock ASUS
WAN watchdog that carried over from the fail-back wait; it is now cleared when the router returns to
the primary. Failover itself is unchanged.

## What's new in v3.2.6 — Asuswrt-Merlin 3006.102.9 carried

**Upstream fixes and updates.** OpenVPN 2.7.7, amtm 7.0, Wireless Log fixes for Repeater and Media
Bridge modes, and a System Log page that stops polling the router while auto-refresh is off, all from
Asuswrt-Merlin 3006.102.9. Most of that release (OpenSSL 3.5, Tor with IPv6) was already in Reaper.

**Current time zones.** The time-zone database was 2017 data. Places that changed their rules since
(Mexico, Egypt, Greenland, Kazakhstan, Mongolia, Paraguay and others) now show the right local time
wherever the router uses the database; US zones were already correct.

**A weak OpenVPN server key is replaced, not used.** Diffie-Hellman parameters under 2048 bits are
swapped for a built-in 2048-bit set. Before, 1024–2047-bit parameters were only warned about, and
OpenSSL 3.5 can refuse them.

## What's new in v3.2.5 — Samba and the Traffic Analyzer ship off

**Nothing optional starts on its own.** A factory-reset or new router no longer runs an SMB file
server the moment a disk is plugged in; turn sharing on under USB Application › Network Place. The
Traffic Analyzer also starts off; switch it on from the Traffic page. An upgraded router keeps the
settings it already has, so if sharing is on today and you do not use it, switch it off yourself.

## What's new in v3.2.4 — a policy-routing rule to a WireGuard client brings the replies home

**A source rule to a WireGuard client works.** Replies to a device routed through a WireGuard client
went back into the tunnel instead of reaching the device, so the connection never completed.
OpenVPN targets and VPN Director were unaffected. Replies now leave the policy-routing chain before
its marks are restored and route normally. The reporter's confirmation on metal is still owed.

## What's new in v3.2.3 — locked Settings cells say why, four-radio fixes, Warden and boot efficiency

**A greyed control tells you why.** Hover any locked cell on the Wireless › Settings tab and the
tooltip names the setting that holds it: MLO keeping the radio on, Legacy mode, the OFDMA choice, a
fixed channel, AMPDU RTS turned off. Nothing else about the lock changes; greyed is still the
signal.

**Fixes from a four-radio tester.** Numeric boxes line up with the selects around them. The
auto-channel options that one nvram key shares between two 5 GHz columns now move together and are
saved once, so a tick under the first 5 GHz radio is no longer silently dropped by the untouched box
under the second. Extension Channel only offers the sideband that exists for your channel. The
Fragmentation Threshold row says it is editable in Legacy mode only. And *Set AP Isolated* is no
longer on this tab: on this build isolation belongs to each network on the Network menu, and the
per-radio setting here only reached the primary network.

**Warden arms with the WAN, not before it.** At boot the router used to run Warden's full apply
inside the start-up sequence, several seconds of work that the firewall build at WAN-up threw away
and redid. Warden now arms at that first firewall build. Turning it on from the page later still
applies immediately, and a router that never gets a WAN is armed by the watchdog, which says so in
the log.

**A quieter idle router.** Two things woke the init process more than once a second, each wake a
full scan of every process: the stock WAN watcher restarting the port prober every five seconds
while the WAN was already connected, and the traffic collector leaving a stray sleep behind on every
QoS query. The prober now runs once a minute while connected and the collector cleans up after
itself. Four fixed waits in the boot sequence now end as soon as the thing they waited for is ready.

## What's new in v3.2.2 — one Wireless Settings tab replaces General and Professional, Warden's counters add up

**One Wireless › Settings tab now holds every radio setting you can change.** It replaces the
General and Professional tabs, which redirect to it, and lays the bands side by side so one Apply
restarts the radios once. Network name, security, Wi-Fi 6 and 7 mode and Smart Connect live on the
Network menu, because on this hardware the main network is a profile there. Channel and bandwidth
offer what the driver actually supports on each band, and the wireless scheduler is a grid of hours
you paint. A greyed control is held by another setting rather than hidden: Legacy mode parks what
stock parks, WMM becomes a choice only in Legacy, MU-MIMO follows the OFDMA choice, and the
scheduler is held off while MLO keeps every radio on. The seven rows v3.2.0 removed are back under
those rules, and the v3.2.1 Wireless Mode row keeps looking after Wi-Fi 6. Long option lists stay
open while you scroll them.

**The radio switch knows about the other tabs that drive it.** It refuses to turn a radio off while
MLO is enabled, since the MLO tab needs every radio on, and turning a radio off on an AiMesh router
asks first, because the setting reaches the nodes. Setting AMPDU RTS to Disable greys that radio's
RTS threshold.

**Warden's numbers add up, and the page says what they mean.** The blocked total and its country,
threat-feed and manual buckets were read from separate firewall listings, so packets arriving
between the reads drifted the buckets above the total a little at every 15-minute checkpoint,
forever. Every figure now comes from one snapshot. The stat is labelled Blocked packets, because
that is what it counts, and a card under How Warden works explains why it never matches the log
view, which shows the last 400 lines and only when logging is on.

**Traffic, QoS and QoS Diag say Download and Upload in every language.** The pages borrowed the
stock file-upload button's word for the Upload label, and in Russian that is the same word stock
uses for Download, so the legend read one word twice. The labels are proper nouns now in all 25
languages.

## What's new in v3.2.1 — Wireless Mode returns with its Wi-Fi 6 coupling, the Professional page keeps only settings a user can change, Rule Status walker fixes

**Wireless Mode is back on the WiFi Professional page, and this time it looks after Wi-Fi 6.** The
row offers, per radio, the same choices stock does: Auto, N only or Legacy on 2.4 GHz; Auto, AX
only, N/AC/AX mixed or Legacy on 5 GHz; Auto or AX only on 6 GHz. Every choice other than Auto,
N/AC/AX mixed and AX only turns Wi-Fi 6 off on that band, and with it Wi-Fi 7, which is what v3.2.0
warned about. The part nobody could see: the firmware never turned Wi-Fi 6 back on afterwards, so a
band once set to N only stayed at Wi-Fi 4 or 5 even after Auto was chosen again. The page now
restores it when an Auto or AX-capable mode is applied, greys the controls a mode makes meaningless
(OFDMA under N only or Legacy, AMPDU RTS and RTS Threshold under Legacy, Disable 802.11b unless
Auto), and asks before a mode that drops Wi-Fi 6 or admits only Wi-Fi 6 clients. The manual
`nvram set` recovery from v3.2.0 is no longer needed.

**Seven Professional settings are gone because they could only mislead or degrade.** WMM, MU-MIMO,
explicit and universal beamforming, modulation scheme, AMPDU aggregation and Bluetooth coexistence
are hidden on Wi-Fi 7 hardware by stock as well: the firmware forces WMM on, derives beamforming and
MU-MIMO from other choices, and would silently degrade a band if these were changed by hand. MU-MIMO
now follows the OFDMA choice, as stock derives it. The roaming assistant accepts -90 to -40 dBm, or
0 for off, as stock does.

**The radio switch knows about the other tabs that drive it.** It refuses to turn a radio off while
MLO is enabled, since the MLO tab needs every radio on; a radio the wireless scheduler owns is
marked, because the schedule decides when it is actually up; and turning a radio off on an AiMesh
router asks first, because the setting reaches the nodes. Setting AMPDU RTS to Disable greys that
radio's RTS and Fragmentation thresholds.

**Rule Status sees every policy-routing rule again, and its last row is no longer cut off.** The
walker stopped after eight policy-routing rows and counted the "not witnessed" notes for
address-list rules against that limit, so a rule routing a single device behind eight list rules
never appeared. The limit is 32 now. The out-of-scope note at the bottom was truncated mid-word in
both columns; it is shown whole. The group that holds VPN servers, policy routing and the Killswitch
is labelled "VPN".

## What's new in v3.2.0 — the Professional page keeps to its own settings, and a bridging box says why Traffic is empty

**The WiFi Professional page no longer offers WiFi 7 Mode or Wireless Mode.** Both rows set a
per-radio value through the page's generic apply without the checks the rest of the firmware puts
around them. Wi-Fi 7 needs an SAE-capable security mode to advertise itself, and the Network menu
enforces that coupling while this page did not, so a band could be told to run Wi-Fi 7 and never
show it. Wireless Mode was worse: "N only" quietly removed Wi-Fi 6 and therefore Wi-Fi 7 from the
band, which is what a GT-BE98 owner saw on 2026-09-18 when their phone dropped the Wi-Fi 7 badge on
2.4 GHz alone. Choose Wi-Fi 7 per network on the Network menu. Wireless Mode is not exposed anywhere
in Reaper now; a band left on "N only" recovers with the one-line command in the changelog.

**The Traffic Analyzer explains itself in Access Point, repeater or media-bridge mode.** Per-device
accounting reads the router's connection table, which a bridging box never fills, so the collector
is deliberately idle there and the page used to be blank. It now says so and names the mode.

**Two help buttons reach the guide again.** The Storage and Analytics page buttons pointed at a
heading that was renamed in August, and the Failover page's button on v3.1.1 images points at one
renamed in v3.1.2. GitHub shows the top of the guide for an unknown heading, so those clicks went
nowhere useful. The links and the guide now agree, and the guide keeps the old targets alive for
routers already in the field.

**Still true from v3.1.9:** Policy Routing is first-match-wins. Put specific rules above broad ones,
and re-read a list you built around the old order.

**Observed on the RT-BE96U, v3.2.0 beta image, after fifteen hours:** Rule Status 102 green and 0
red across 111 witnesses, all three retry counters at zero, the DoS guard reported armed on the WAN,
the DNS-gated intercept closed at boot and reopened when the watched resolver answered, and the
vendor WLCSM libraries hash-identical to the pinned archive with no orphaned protocol-31 sockets.

## What's new in v3.1.9 — Policy Routing follows the order you wrote it in, and a firewall rebuild stops fighting itself

**Policy Routing follows the order you wrote it in.** A rule naming a destination, an address list
or a domain could be silently overruled by a broader source rule further down the list, because every
rule wrote its decision over the one before it and the last to match won. The giveaway was that it
only failed one way round: a device sent to a tunnel by a Policy Routing source rule stopped following
its own destination rules, while the same device sent to the same tunnel by VPN Director kept
following them. That looked like a VPN fault and was not one. The two paths simply resolved
differently, one by position in a single chain and the other by routing-rule precedence. The first
rule that matches now decides and nothing later can overturn it, which is how an ordered list is meant
to read. Put specific rules above broad ones. A list built around the old behaviour will route
differently, so it is worth a look after updating.

**Rule Status stops showing its test addresses as if they were devices.** The tab has no traffic of
its own. It walks each feature's promise through the live tables using stand-in addresses it makes up,
one of which looks like an ordinary LAN client, and nothing is ever sent to them. Those addresses are
now named as stand-ins at the top of the tab rather than appearing bare in every row that uses one.

**A firewall rebuild no longer takes DNS away from restricted devices.** One QoS apply on the
RT-BE96U rebuilt the firewall, and for the next fifty seconds three Reaper layers, the shared front
hook, the watchdog and a hand-written DNS carve-out watcher took turns re-inserting rules at the head
of the FORWARD chain, each undoing the last. Every round cost the access-restricted devices their
DNS. Four things changed so that cannot recur. Gatekeeper lets an internet-only device's DNS through
when the *router itself* redirected it (a Service Intercept to a resolver on another network), so no
carve-out has to sit ahead of the Reaper hook at all. The front hook keeps its place behind a narrow
carve-out or a declared exemption instead of re-pinning to position 1 on every layer apply. Warden's
apply builds and refills its sets *before* it touches the chain and replays the cached feeds in one
pass, so the chain is absent for milliseconds instead of the seventeen seconds a large cache took.
And the watchdog confirms a missing Warden chain on two ticks, re-checks under the firewall lock and
only then re-applies, so a rebuild in progress is no longer reported as an outage or "healed" with a
third apply.

**A firewall rule can no longer vanish silently.** This platform's iptables has no lock, so when two
things edit the tables in the same instant one of the changes can fail, and the Gatekeeper and Warden
apply scripts made a few hundred rule additions each without checking any of them. On the RT-BE96U
two rules out of 126 went missing at boot; one was an internet-only device's pass rule, so that device
had no internet until the chains were rebuilt. Every addition is now retried once, anything that still
fails is counted and named in the log, and the Gatekeeper daemon re-applies when the count is not
zero. The Rule Status walker also stops using a fixed test address for "reaches the internet" rows:
if the operator has blocked that address it moves to the next public candidate and says so, instead
of painting every WAN-bound row red.

**DoS protection says whether it is armed.** "DoS protection not enabled when toggled on" was the
page showing the setting rather than the state: the engine hooks the guard only while the firewall
master switch is on and the router is routing, so a DoS toggle under a switched-off firewall saved
fine and armed nothing. The toggle is now dimmed with the reason when the master switch is off, the
status strip reports the armed state, and the Rule Status tab has a row that asks the live table
whether the WAN actually jumps to the guard, naming the master switch when it does not. The
Dashboard's own left rail, which never marked the Dashboard entry as the current page, does now.

**A DNS intercept fails open.** A Service Intercept aimed at the resolver the DNS Health Check
watches is closed while that resolver is down and reopened when it answers, with the port's
connection entries flushed at each switch, so clients fall through to the router's own DNS instead
of being redirected into a dead host. This replaces the hand-written watcher some installs ran for
the same purpose.

**Two QoS options are gone: L4S marking and Wi-Fi downstream priority (WMM).** L4S was never
accepted by the traffic manager on the validated port, and until now its rejection silently
abandoned the whole priority correction, leaving the class queues at the stock inverted layout for
as long as the toggle stayed on. The WMM lift was measured to halve wireless throughput in both
directions, because lifting the top class to the voice access category defeats frame aggregation.
Neither had a setup where it helped, so both are removed from the page, the engine and the defaults.
The download policer stays, opt-in, and its help now says plainly that a policer drops rather than
delays and should stay off on a network that carries calls.

**Validation.** Every fix above ran on the RT-BE96U before the cut: after a QoS apply and a firewall
restart, Rule Status reads 95 green / 0 red, both retry counters are zero, the Gatekeeper audit is
clean and the DNS intercept leaks nothing. The sibling models take the same code through the
clean-room build.

## What's new in v3.1.8 — the "stuck router" gets the vendor's own fix, Rule Status stops crying wolf, and System Information is rebuilt

**The WLCSM socket leak, fixed the way the vendor fixed it.** The settings store on this platform
could wedge — a page hangs, `nvram` calls never return, Warden quietly stops, and only a reboot
clears it. The cause sits inside two closed Broadcom libraries no one outside ASUS can rebuild, so
Reaper shipped a shim that steered the vendor's socket allocator around the collision. ASUS's public
9.0.0.6.102_42015 firmware, on the same platform release as this build, carries a real fix in exactly
those two files, `libnvram.so` and `libwlcsm.so`: the initialisation closes its channels on re-init,
the port candidate no longer aliases the saved process ID, the error path cleans up, and the
settings-dump retry is bounded with backoff. Those two files, unmodified, now ship in every model's
image. Sibling branches carry them on their own platform trees and the clean-room build copies them
from a hash-pinned archive (`overlays/wlcsm-42015-blobs.tar.gz`), so no model builds with the leaking
libraries. The shim is retired — its toggle under Tools → Other Settings is gone, and a leftover
preload file from an older build is cleaned up once — and the watchdog's hung-nvram reaper stays.
The provenance record (source image, hash, disassembly deltas) travels with the archive.

**Rule Status: false reds gone, and advisory by design.** Two testers reported red rows on healthy
firewalls; both had one cause. The walker's synthetic witness addresses could fall inside a live
source list — a threat feed's bogon range, an access-restriction allowlist, the wrong bridge's
address — and a row then tested the address rather than the feature. Witness addresses are now
probed against every source-side set and the first unclaimed candidate is used; when every candidate
is claimed the row says so. A review over every connection class fixed the remaining false reds
(multicast, negated ICMP type names, dual-WAN units, DHCP's source port, the admin allowlist on
WAN-side admin rows, DMZ and linked guest networks, unknown protocol names, inert targets) and added
three rows that had been wrongly green: a router-address high port that must not be translated, and
INVALID-state traffic toward the LAN and toward the router. A routing row keyed on an address list
now reports that its members resolve at run time rather than turning red, and three rows that could
never have fired in the field now read Warden's real ban list. The tab is advisory: the watchdog
logs one line when the red set changes and never raises a failure over it, the diagnostics bundle
files it as information, the sidebar badge is gone, and the tab says so in a banner.

**System Information, native.** The same facts as the stock page, regrouped by the question being
asked: what is this box, is it struggling, am I running out of something, how loaded is it, what can
it do. The page reads the same three status endpoints but parses them instead of executing the
response as script, and takes band labels from the radios rather than a hardcoded model list. The
stock page is retired behind a redirect and left untouched.

**Docs.** The WireGuard policy-routing guide said a rule that would overflow the accelerator-bypass
table, or that named a tunnel whose interface was absent, was refused. It never was, since v3.1.2:
the rule goes in, a missing bypass is a named partial failure, and since v3.1.7 a bypass for a tunnel
not yet up is recorded as pending and installed when the client starts. The guide now says that,
explains why an already-accelerated flow cannot be pulled back by a later rule, and gives the
troubleshooting path for a source rule that still leaves by the WAN.

## What's new in v3.1.7 — the firewall says whether it is actually doing what you asked

**Rule Status.** Every feature owns a handful of witness packets; after every firewall change the
router walks each one through the live tables in kernel order and reports the verdict with the rule
that decided it. Green means the promise holds; red names the rule that broke it; *depends* marks a
match the walker does not model; *n/a* means the router has no such network. The walker also reads
the routing policy database, so a VPN kill switch — a routing rule, invisible to any walk of the
firewall tables — is witnessed too. The verdict reaches the dashboard's Security card, the Firewall
page's Status tab and the sidebar without a visit to the tab.

**Fixes.** A firewall restore that lost a race against a user `nat-start` script (this platform's
`iptables` has no lock) is retried before any line is stripped; a device removed from Gatekeeper no
longer reappears as pending; "Applying settings" no longer hangs on a VLAN or guest-network change;
WireGuard policy routing no longer sends a redirected flow out of the WAN after its rule changed,
and re-installs its flow-cache bypass when the client starts; Top Talkers counts conversations, not
your own browser's connections; links, the beta badge and the Rule Status table follow the theme.

## What's new in v3.1.6 — one refused firewall line no longer costs you the whole table, and an Access Point is a real box

**A refused filter table is loud and survivable.** `iptables-restore` is atomic: one line the kernel
would not take discarded the whole filter table and the restore's own error went to `/dev/null`, so
a router could run for two weeks on the boot skeleton with no port forwards and no VPN server
chains. The restore now keeps that output, names the refused line in the system log and applies the
table without it; the watchdog and the diagnostics report recognise the skeleton.

**Access Point, repeater and media-bridge boxes.** The GT-BE19000 tester's box was in Access Point
mode, and three of the four items were Reaper surfaces assuming a routing box in code every model
shares: the socket-buffer ceilings that `start_firewall()` returned before reaching, client tiles
filtering on a lease-derived flag a bridging box never sets, and an Internet card painting a healthy
router red. All three are fixed by operation mode, so a routing box behaves as before. Warden's
outbound total survives its own statistics window, Policy Routing greys a Status cell that is not a
live verdict, and a third pass over the inherited components closed the remaining netatalk and Quagga
entries in code.

## What's new in v3.1.5 — the security review lands, and the routing target is an interface again

The full account, item by item, is in [`CHANGELOG.md`](CHANGELOG.md#v315--the-policy-routing-target-column-and-a-sixteen-item-security-review) and the
review record in [`REAPER-FIXES.md`](REAPER-FIXES.md). In short:

- **Six inherited components fixed:** netatalk CVE-2022-43634 (present, contrary to the 08-30 check; `SECURITY.md` corrected),
  strongSwan CVE-2026-47895, Tor 0.4.9.12, the avahi CNAME trio, lighttpd CVE-2018-25103, net-snmp CVE-2022-44792/-44793.
- **Policy Routing failure paths:** a Killswitch or enable toggled inside the commit-confirm window is honoured on both the
  pending candidate and its recovery; an uninstallable WireGuard bypass is a counted failure the page reports; `ip rule` adds
  are checked and healed against the intended count per family; a rule's object is resolved (groups expand, geo/MAC refused).
- **Two release checks that a compile cannot replace:** the firmware's own OpenVPN PKI chain runs on the staged binaries under
  qemu on every build, and the port-forward emitter is executed against known rule lists. The second found a malformed-port
  case that would have aborted the whole nat table; it is now gated.
- **OpenVPN server certificates, second cause:** the scripts give OpenSSL 3.x a writable RANDFILE. **reaper_diag 1.3.15** adds
  section 14f, the port-forwarding truth in one command.
- **The routing target is an interface again** (reviewer round): Target = interface, a Status column, and the Killswitch counts
  only for an enabled client, exactly as VPN Director. Language packs lockstep 6921.

## What's new in v3.1.4 — an OpenVPN server can be created again, DDNS stops restarting itself, and the GT-BE19000 joins the fleet

*Cut as patches 0649–0652, bringing the series to 652. The RT-BE86U, RT-BE88U, GT-BE98, GT-BE98 Pro
and — for the first time — the GT-BE19000 take it from the series.*

**An OpenVPN server can be created again.** From the OpenSSL 3.5 move in v3.1.0 onward, every server
certificate this firmware tried to generate came out as a key with no certificate — first-time setup and
the v3.1.1 repair path alike, since the repair merely inherited the same call. `pkitool --server` put
`-extensions server` on the certificate *request* as well as on the signing call, and that section carries
an `authorityKeyIdentifier`. An authority key identifier cannot be computed for a request: there is no
issuer yet. OpenSSL 1.x ignored that; 3.x refuses the whole request, which stopped pkitool before it ever
reached `openssl ca`. The extensions now go only on the signing call, where the issuer exists and they
resolve. That was confirmed on the router itself: the issued certificate carries its server extensions,
including a real authority key identifier. Dropping them from the request costs nothing, because
`openssl ca` never copied request extensions to begin with. The repair path's diagnostics were rebuilt at
the same time — it used to discard the tools' output and then report "does not verify against the CA"
for every failure, including the one where no certificate had been created at all. It now keeps the log
and names the stage that failed.

**DDNS no longer restarts itself every 30 seconds on a dual-WAN router whose IPv6 lives on the other
WAN.** A router with IPv4 on the primary WAN and native IPv6 only on the secondary logged the same four
lines every half-minute for the life of the boot. Three stock behaviours lined up to cause it: the DDNS
start tests *its own WAN's* interface for an IPv6 address while the enable check is global; failing that
cleared the "IPv6 updated" flag; and the watchdog's "already updated, stop retrying" exit requires that
flag whenever IPv6 DDNS is on — which is the default. The retry machinery exists for an address that has
not arrived *yet*; this configuration made "yet" never come. It now reports the missing address once,
when the state changes, records that this WAN has no IPv6, and the watchdog stands down — the IPv4
record is already correct and the IPv6 one is unobtainable. It resumes without polling the moment any
interface gains IPv6, or when you apply the DDNS page. The `current ipv6_service` line that printed on
every run now prints only when the service changes.

**The EDNS Client Subnet option is gone.** Page, emitter, nvram default and all 25 language packs — a
niche switch, removed at the root so a router that had it enabled is not left sending client addresses
with no way to stop. Nothing else changes.

**The GT-BE19000 joins the fleet.** Same BCM4916 silicon, tri-band radios and NAND layout as the
RT-BE96U. Its onboarding had imported four of the fifty per-model directories the tree carries; the
other forty-six are each copied by a rule that fails silently, so the first builds died one missing
file at a time — `lzop`, then `libptcsrv.so`, then `libbcm.so`, then three symlinks a directory-only
audit had never seen. All of it came from the model's own GPL drop. Its radio firmware could not: no GPL
drop ships it. Both radio chips' firmware (`6717a0` and `6726b0`) come from the vendor's own GT-BE19000
image — the non-AI SKU this build targets. That distinction was earned the hard way: the AI SKU's image
carries only `6726b0`, and reading the chip set off it first would have shipped a radio with no firmware.
Each blob matches the host driver's Broadcom version exactly. Because the wrong radio firmware does not merely
disable a radio but locks the router out, the build now proves every blob names the model it is installed into —
before compiling, in both the local engine and the clean room, and again on the finished image.
It carries its own u-boot rtl8372 archive, because its blob differs from every other model's; a platform
archive for the closed layer the pinned upstream does not have, exactly as GT-BE98 does; and a first
identity overlay of twelve files, derived rather than hand-listed, which is why it already includes the
first-boot Wi-Fi page every earlier overlay had missed. It is on the CI roster and publishes as a
prerelease.

**The fleet cut can now delete a language-pack key.** Its dictionary guard is meant to tolerate keys that
canon removed since a sibling last synced — its own comment says blocking them "would make it impossible
to ever delete a dict key" — but it measured "last synced" with `merge-base`. Sibling branches are ported
by file copy and never merged, so that base sat frozen at July's v1.5.0d, before any of this rung's removed
keys existed, and the first rung to delete one blocked the whole fleet port. The reference is now canon's
previous version commit, which is what every sibling actually synced from. A key canon *never* had still
blocks, as it should.

## What's new in v3.1.3 — your Killswitch decides, and the firewall watchdog stops fighting a rule you meant

*Built on RT-BE96U. Cut as patches 0644–0648, bringing the series to 648. The RT-BE86U, RT-BE88U,
GT-BE98 and GT-BE98 Pro take it from the series.*

**Policy Routing follows each VPN client's Killswitch instead of overriding it.** A rule that sent
traffic to a VPN client also added a block beneath it, so when that tunnel dropped the traffic
stopped — whatever the client's own Killswitch said. That was Reaper re-deciding something you had
already decided on the VPN page, and it disagreed with VPN Director on the same router. A rule now
only chooses the path; whether a tunnel that is down blocks the traffic or lets it use the WAN is
that client's Killswitch, exactly as for VPN Director, and it takes effect the moment you change it
there rather than waiting for a Policy Routing apply. **This changes behaviour on upgrade:** a rule
targeting a client whose Killswitch is *off* now falls back to the WAN while the tunnel is down,
where it used to block. To keep the old protection, turn that client's Killswitch on. The rules
table says which applies to each rule while its client is off, states the rule once beneath the
table, names the interface in the Target column instead of narrating consequences, and badges the
one row that costs the whole LAN its hardware acceleration. Apply now dims the button and keeps its
overlay up until the Keep / Revert bar appears, instead of leaving the page looking dead for the few
seconds the rules take to go live.

**The firewall watchdog no longer fights a rule you put ahead of it on purpose.** v3.1.2's
chain-integrity watchdog re-pinned Reaper's front chains to the head of the base chains every ten
minutes. That is right for an add-on that shoved them aside and wrong for a narrow carve-out that
has to sit in front — a DNS rule that must beat Gatekeeper so restricted devices keep resolving, for
instance. The two traded places indefinitely, taking DNS away from those devices for a couple of
seconds each round and leaving the watchdog permanently red. It now looks at *what* is in front of
it: a rule that can only affect a narrowed class of traffic, or a chain you have named in
`/jffs/reaper/front_exempt`, is tolerated and logged once; a rule that could wave anything through
is still repaired. If a repair is undone twice, it says what is happening, names the file that ends
it, and stops.

**The diagnostic report stops overstating what it found.** Six figures in `reaper_diag` counted the
wrong thing: conntrack totals that could not be reconciled with the per-protocol breakdown because
each line re-read a moving table; syslog counts inflated about 2.2x by treating the USB mirror and
the log it mirrors as two logs; panic counts that included the lab assistant's echo of your own
typed commands; "boots" that were really syslogd restarts; a panic pattern that matched the ordinary
word "oops"; and a kernel taint bitmask printed as though it were a count. Each is fixed, and the
chain that by design never exists stopped being reported as missing. Details in
[`CHANGELOG.md`](CHANGELOG.md).

**Smaller, in the same rung.** The Administration tab is now called **DNS Failover** — "Failover"
alone reads as Dual-WAN. Two silent behaviours in Policy Routing now log when
they overrule what nvram says, and the watchdog's generated script reports success when the router
is healthy instead of failure. The first-boot Wi-Fi page shows its header again on every sibling
model. And for maintainers, the build's own test suites now run in CI, discovered by glob, with a
run that executed nothing treated as a failure.

---

## What's new in v3.1.2 — a WireGuard policy rule that no longer reboots the router, and a pre-release that says it is one

*Built on RT-BE96U. Cut as patches 0637–0643, bringing the series to 643. The RT-BE86U, RT-BE88U,
GT-BE98, GT-BE98 Pro take it from the series.*

**Routing a device through WireGuard no longer reboots the router.** Policy routing to an OpenVPN
client, to the WAN, or to a block worked. Pick a WireGuard client and the router restarted a few
seconds after Apply and Confirm, every time, and then kept doing it. It was never a reboot: it was a
kernel panic, which is why nothing in the policy-routing code could have caused it and why nothing
was ever found there. WireGuard is the one target that needs the router to tell the traffic
accelerator to leave those flows alone, and the accelerator's list lives in a file the kernel
publishes. Reading that file back — which the router does so that it only ever removes entries it
added itself, and never one belonging to your own WireGuard server or a VPN Director rule — hit a
fault in the kernel's handler for it, and this kernel is built to reboot rather than carry on after a
fault like that. The handler is fixed. Nothing else in the system had ever read that file, which is
why the fault sat there untouched; an empty list never reached it, so it only ever bit once you had a
rule. The two neighbouring handlers had a related flaw that a badly formed write could have used to
corrupt kernel memory, and those are fixed at the same time. All six models shared the code and all
six could be restarted the same way; every one of them now carries the fix, and a build-time check
refuses to build any of them without it — which matters, because that file sits outside the part of
the tree a model port normally copies and the fix leaves no trace an ordinary build check could look
for.

**A pre-release says so, in its filename and on the router.** Every build is marked `_BETA` unless it
is explicitly built as a release, so the firmware file is named for what it is and the dashboard shows
a **Beta** tag beside the version. That way round on purpose: an image only becomes stable when the
Dev branch is merged, so a pre-release is what a build normally *is*, and forgetting to say so can
then only ever label something too cautiously — never pass a beta off as a release. The marker is
uppercase so it can be picked out of a folder of long filenames without opening anything. Two
different builds could previously end up sharing one name; staging now compares contents rather than
names, leaves an identical image alone, stages a genuinely different one under its own name, and
always rewrites the checksum list to match what is actually there.

**The router watches its own firewall chains.** With add-on scripts and other software writing
firewall rules on the same box, nothing had ever checked that Reaper's rules were still where they
were put — and the dangerous direction is not deletion but insertion, because a rule slipped in
front of a block lets traffic through while the chain still looks present and still ends in a block.
Two things are now checked every few minutes: that each of Warden's block chains still ends in the
block itself with nothing in front of it, and that Reaper's own entry points are still first in line.
A chain found disarmed is reported as critical; displaced entry points are re-pinned automatically
and the displacement is logged, so it is visible rather than merely repaired.

**Warden's outbound block logging is held in place by a test, and says why it is quiet.** This had
been fixed before and come back more than once, which is a sign the guard was in the wrong place: the
existing check confirmed the log lines were *accepted*, but nothing required the outbound ones to be
*produced*. Remove them and everything still looked healthy. The check now covers the whole path — a
distinct outbound label, logged before the block rather than after, on the same switch as inbound, on
a rule that is actually reachable, counted correctly, and told apart from the others on the Logging
page — and it ships with a suite that deliberately reintroduces eleven past and plausible versions of
the fault and confirms each one is caught, so the check is known to work rather than assumed to.
Separately, an empty outbound log used to mean four indistinguishable things: outbound filtering off,
the chain missing, logging off, or simply nothing having matched. The last is the ordinary case —
something on your network has to reach *for* a flagged address, where inbound gets a steady supply
from the internet — and the state is now logged once whenever it changes, with the count so far.

**Firewall › Logging reads correctly.** The first two headings were the wrong way round — the action
column headed *Time*, the timestamp column *Action* — and the third was headed *Chain* while showing
the interface the traffic arrived on. Outbound and router-originated blocks had also been folded back
under a single **WARDEN** label, despite having been given separate log prefixes precisely so they
could be told apart; they carry their own badges again.

**The Addons menu opens a page, like every other menu.** It was the one item in the navigation that
did not go anywhere when clicked: it unfolded a list of sub-entries instead. It now opens the first
installed add-on page, with the rest as tabs across the top. Both the dashboard's rail and the shell's
rail changed together.

**DNS-over-TLS servers can be used in order instead of at random.** With DNS Privacy on, the router
rotates between the DoT servers you list, so they share the traffic and none of them is a standby —
there is no failover order at all. A new switch on the Failover tab uses them in the order given
instead: the first until it stops answering, the rest in reserve. Off by default, and the page says so
plainly when DNS Privacy is off and the switch has nothing to act on. Worth knowing either way: with
DNS Privacy on, these servers replace the router's WAN DNS list, so a filter on your own network is
out of the path unless it is itself one of them.

**The resolver health check prefers IPv6 and falls back to IPv4 instead of giving up.** It could hold
only one address for the server it watches, so an IPv6 address plus an IPv6 outage meant the check
quietly stopped. The server can now carry both addresses. IPv6 is tried first and IPv4 is used
whenever IPv6 is unavailable or does not answer, so the same server stays watched right through an
outage; whether the router has IPv6 at all is checked locally before any query goes out, so a router
without it spends nothing; and a server counts as down only when *every* address it has has failed, so
a broken IPv6 path can no longer push aside a server answering perfectly well on IPv4.

**Also in this rung.** Auto-logout is an inactivity timeout on every page, including the fourteen
live-updating pages that used to switch it off and never switch it back on, and the dashboard reads
the "Logout after … minutes" setting instead of its own fixed fifteen — 0 really does mean off. The
AiMesh backhaul carrier is no longer parked out from under a node that has just joined.

## What's new in v3.1.1 — a standby for the router's DNS list, and a VPN certificate that survives a save

*Built on RT-BE96U. Cut as patches 0621–0636, bringing the series to 636. The RT-BE86U, RT-BE88U,
GT-BE98, GT-BE98 Pro take it from the series.*

**Pointing every client at one filter no longer means its outage is the house's.** If you run AdGuard
Home or Pi-hole on the LAN, the clean way to set it up is to hand out the router as the only DNS server
and let the router forward to the filter — that way the filter cannot be bypassed, and the router can
fall back if it dies. The catch is that dnsmasq keeps no memory of an upstream that stopped answering.
In strict order it tries the first server again for every new name and only a client's retransmission
moves it along, so an outage costs a timeout per new name rather than one timeout in total. The new
**Reaper resolver health check** watches one DNS server you name with a real query every few seconds;
after a run of misses it moves that server to the end of the router's list and reloads dnsmasq, so the
first server tried is one that answers, and after a run of hits it puts it back first. Interval, timeout,
both thresholds, the name queried and whether a refusal counts as alive are yours to set, and every
switch is in the system log. It has its own **Failover** tab under Administration, with a live strip that
lights while the server is down, next to three dnsmasq switches that used to need a config file: upstream
order, client addresses, and turning the router's own DNS cache off. The server you watch can be IPv4 or,
while IPv6 is on, IPv6.

**An empty box on the VPN page no longer deletes a certificate.** Saving the OpenVPN server page sent
every certificate field to the router, and the router read an empty field as an instruction to delete
the key it held. One save with one empty box destroyed a working server certificate silently — and
nothing could put it back, because the firmware only generates a fresh set when the authority, the
server key and the certificate are *all* gone. Losing exactly one left a server that would not start and
a page with no button that helped; the only way out was to wipe the VPN server, which makes a new
certificate authority and invalidates every client profile already handed out. An empty field is now
ignored and the stored key kept, with a line in the log; deleting a key is something the firmware has to
ask for by name, which is what a reset does. A router found in the broken state rebuilds only the
server's own certificate, from the authority it still has, verifies it against that authority before
installing it, and never touches the authority — so the profiles on your phones and laptops keep
working. A missing required key is now named in the log instead of failing in silence. This came from a
field report; OpenSSL 3.5 was suspected and tested clean, so it is an old fault that was waiting to be
hit.

**Cancel on the firmware page cancels.** The page covers itself while an image transfers so a
half-finished flash cannot be clicked into, and the cover's escape button used to say *Close* and only
hide it — the transfer ran on underneath. During an upload it now says **Cancel** and stops the upload;
the router gets an incomplete image, which cannot pass its own check, so nothing is written. It is
offered immediately instead of after 25 seconds, and withdrawn the moment the last byte has gone,
because from there the router may already be writing. During a download from the update server it still
says *Close* and still only hides the cover: that download runs on the router in one piece with the
verify and the flash, and there is nothing to interrupt. The button now says what it does.

**Gatekeeper tells the truth about how a device is connected.** A Wi-Fi 7 client that uses more than one
radio at once is listed by the router under the address of the individual link, while its lease, its
name and its access rule are all filed under the device's real address — and nothing was reading the
field that connects the two. So Gatekeeper kept the guess it cached at first sight and showed a 6 GHz PC
as *Wired*, and the page listed one device twice. A band cached once and gone stale is corrected too,
using only this router's own view, so a mesh node's second-hand report cannot overrule what the router
saw itself. Separately, when several devices announce the same name — three phones all called *iPhone* —
dnsmasq lets only one lease keep it and the rest went blank, which is why they sat in Gatekeeper as
*Unknown device* and stayed that way after approval. The router now remembers the name each client
announced, and a device that announces none falls back to its vendor label.

## What's new in v3.1.0 — OpenSSL 3.5 under every TLS path, first boot in one box, a faster factory reset

*Built on RT-BE96U. Cut as patches 0609–0620, bringing the series to 620. The OpenSSL 3.5 source (5,767
files) is too large to publish as a patch and ships beside the series as the hash-pinned
`overlays/openssl-3.5-source.tar.gz`, unpacked by the public build after the series is applied. The
RT-BE86U, RT-BE88U, GT-BE98, GT-BE98 Pro take it from the series.*

**The firmware moves from OpenSSL 1.1.1w to OpenSSL 3.5.8.** 1.1.1 has been end of life since September
2023. Every source-built consumer — hostapd and wpa_supplicant, httpd, curl and wget, OpenVPN, strongSwan,
inadyn, Tor, vsftpd, lighttpd, net-snmp, the Reaper Advisor daemon and 110 more — now links the real 3.5
library directly. The closed ASUS binaries that cannot be rebuilt (AiMesh's cfg_server and friends, the
Let's Encrypt helper, the lighttpd modules) keep their OpenSSL 1.1 ABI through a small forwarding shim that
hands every call to 3.5. The port is Asuswrt-Merlin upstream work by **RSDNTWK** (the shim and the 3.5
integration) and **Eric "Merlin" Sauvageau** (the parallel-compile fix), carried as cherry-picks with their
authorship intact; the Reaper Advisor daemon links 3.5 alone.

**Why the first attempt (v3.0.3) broke Wi-Fi and this one does not.** hostapd is compiled in the wireless
SDK tree, and its link rule never sees a library change, so the September 1 image shipped a hostapd still
bound to the 1.1 name — which now resolved to the shim, which does not carry the elliptic-curve functions
WPA3-SAE needs. This rung purges every object compiled against the old headers before the swap, including
the ones git ignores, and adds a release gate (check 22) that names the only binaries allowed to depend on
the 1.1 name in a 3.5 image and fails on any other; hostapd is required by that gate to link
`libcrypto.so.3` outright, verified with `readelf`. Proven on the RT-BE96U before it was written up: 31
minutes on the test image with hostapd never restarting, five stations through WPA3-SAE on 6 GHz at
320 MHz, HTTPS UI and outbound TLS working, the router's certificate unchanged across the flash. OpenSSL 3.x
is Apache-2.0; its text is added under `LICENSES/`, and the notices no longer misdescribe OpenSSL as
BSD/MIT.

**First boot is one box.** The security banner's Wi-Fi step used to open the stock Wireless page, which
edits the primary radios — on this build the hidden AiMesh backhaul, while the network people join lives on
the virtual networks the mesh daemon rebuilds afterwards. A factory box now gets one Reaper page: network
name, Wi-Fi password, router login password. It writes what the stock apply writes on every band (one name,
WPA2/WPA3 on 2.4 and 5 GHz, WPA3 on 6 GHz, Smart Connect on) and fires the same restart, so the mesh
daemon's split is unchanged; the login change follows the same committed path as the password page. Keys
under 8 characters are refused in the page and in the router. The banner itself is down to one row and one
button: while both the login and the Wi-Fi are factory it says so once and offers **Set up this router**;
only the half that remains gets its own button after that. A release check locks the whole chain — page,
gate, banner target, 25 language packs.

**Factory reset takes the short road, and the page says how to get back.** Three waits came out of the
reset chain, none of them doing work: the web server no longer waits up to two minutes for a USB
application to stop when none is mounted; the reset request is handed to the service manager in the form
that waits for it rather than the one that gives up after 15 seconds; and the reset routine takes the
reboot lock first, the way a plain reboot does, so the shutdown can never spin half a minute on a lock left
by a daemon that died mid-write. The router logs a timestamp at each step. The Backup page's veil now says
that the router comes back on its open factory network at its default address, and links to it; it no
longer mistakes the web server's busy seconds for the reboot and bounces to a sign-in page that is about to
vanish; and if the router has not gone down within three minutes it says so and hands the page back.

**AiMesh backhaul parking stays in sync with wireless restarts.** Any apply that restarts the radios, from
the Network or Wireless page or from the mesh daemon itself, re-creates the parked carriers, and the parking
service kept believing they were down. It now checks the live state on every pass, logs that the carrier
came back, and parks it again within five seconds.

**Phones get the full width.** Below 680 px the shell collapses its rail into a sticky icon strip under the
header, the way the dashboard already did, and the page takes the whole screen; stock pages framed in the
shell pan sideways until each is replaced by a native one. Two small labels with it: the Connections page
no longer calls a class "WRR" (every port has run strict priority since v2.5.4), the QoS page no longer
explains Weighted classes that cannot be created, and the Advisor's client-pin hint no longer clips inside
its box.

**The update check learns a beta channel.** A **Beta Channel** switch on the Firmware page, off by
default, lets the check also read the Dev branch's beta line in the update manifest. A beta is offered
only to a router that already runs the newest stable release, and only when the beta's number is higher
than that stable's; when the stable release carries the same number, only the stable one is offered. A
beta offer is labelled as one on the page and on the dashboard badge, and its release note opens with
the beta warning. Firmware older than v3.1.0 cannot match the beta line and keeps seeing stable releases
only.

## What's new in v3.0.9 — the backup file guarded five ways, the idle backhaul parked, six small fixes

*Built on RT-BE96U. Cut as patches 0603–0608, bringing the series to 608. This cut carries both v3.0.8
and v3.0.9; the RT-BE86U, RT-BE88U, GT-BE98, GT-BE98 Pro take it from the series.*

**The backup file is no longer the softest way in** (v3.0.8). A backup is the whole router in one file:
Wi-Fi passwords, the admin password, VPN keys, the HTTPS and SSH private keys, the traffic and
web-history databases. It was plain gzip, and pulling it needed only a logged-in session. Five guards:
both exports can be **sealed with a passphrase** (AES-256-GCM, key from scrypt; a sealed file is
unreadable without it and refuses to open if a byte was altered, and the passphrase is never stored);
every download **asks for the admin password again** and checks it on the request itself, with a
one-minute lockout after five wrong answers; every export, import and refusal line in the syslog
**carries the client address**; each backup card **names the credentials** its file contains; and a
restore **refuses to write through a link** a crafted `/jffs` archive planted earlier. A sealed settings
file restores on the router rather than in the browser, on the same model or another, exactly as the
plain file does. Older backups restore unchanged.

**AiMesh backhaul parking** (v3.0.8, Wireless page, off by default). With no node paired, the hidden
backhaul network is still on the air on every band, a full beacon stream on 2.4 and 5 GHz and a WPA
network accepting connections with a key you never chose. Parking takes the 2.4 and 5 GHz carriers off
the air while no node is paired and no search is running, releases them the moment you search for or
add a node, and parks them again if the search ends without one. It never parks 6 GHz by hand; with
MLO the three carriers are one link set and drop and return together, which the daemon detects, logs
and raises whole on release. Every transition is in the syslog.

**Six fixes that needed no field data** (v3.0.9). The Wireless Quality page polls until the router
answers again after a Lock or Unlock and repaints, and says so if it never does. Gatekeeper no longer
calls a wireless client "Wired" from a stale snapshot. rwatch heals a Warden chain that is missing, not
only one that is poisoned. The dashboard device list caps at four rows and scrolls the rest. Backhaul
parking handles the GT-BE98 family's fourth radio in the MLO link set. The speed test's notice box
grows with its text instead of cutting the failure reason off at the stock 200 px. The metrics-export
masking rewrites its file once, five orphaned dashboard style blocks are gone, and the developer setup
guide's first section is no longer numbered zero.

**The cut refuses code a person cannot read.** Every rung's added lines are now scanned, before the
patches are installed, for bidirectional overrides, zero-width and control characters, invalid UTF-8
and look-alike letters inside identifiers; the overlays get the same scan and CI repeats it over the
whole series on every push. A hit in Reaper code is fixed in the source, never by editing the allowlist.

## What's new in v3.0.7 — the 3.0.x window on every model

*Built on RT-BE96U. Cut as patches 0594–0602, bringing the series to 602. This is the fleet rung: the
RT-BE86U, RT-BE88U, GT-BE98, GT-BE98 Pro take everything since v3.0.0 from the series.*

**Policy Routing keeps its word.** Two boot-time defects are gone: the mark chain no longer fails open
on every boot and WAN re-dial (an upstream routine flushes the whole IPv4 rule table on `wan_up`, and
Reaper's rules now re-assert after it), and the self-heal that was meant to catch exactly that had
never run at all, because it invoked its applet in a form `rc` silently ignores.
On the page, Apply, Keep and Revert now report what actually happened: the poll waits for the real
window, a revert that fails says so, and a confirm that could not save everything says which half
it saved.

**The speed test says why it failed.** The engine's own output is kept for every run and a failed
run's output is kept aside until the next failure, the page names the failure instead of collapsing
four causes into one sentence, and when the Hardware QoS shaper is the ceiling for a WAN test the page
says so. The diagnostics report (`reaper_diag` v1.3.13) shows the offload state and the last run's
messages, and reads the dnsmasq servers file in its real `server=` form, so it stops reporting a
resolver that is forwarding as one that is not.

**The self-heals wait for the box to finish booting.** The revived watchdog jobs hold off for the
first five minutes of uptime so they never fight the boot. In the same rung an OpenSSL 3.5 migration
was withdrawn: it built clean and passed the gate, but the access-point daemon this platform ships
prebuilt needs symbols the compatibility shim did not export, and 6 GHz Wi-Fi went down with it. The
gate now checks that every binary linking OpenSSL can resolve the symbols it imports, so that class
of defect cannot pass again.

**One backup that really is everything.** The `.rbk` full backup now carries the whole `/jffs`
partition — addon scripts, certificates, every Reaper data store — and a restore that has it replaces
`/jffs` the way the stock JFFS restore did, with nothing to click after the reboot. The settings
export embeds the router's own `.CFG`, so importing it on the same model restores the router settings
too. The Backup & Restore page is two panels instead of four.


## What's new in v2.8.3 — Warden lists survive the move to flash, and the LAN shield is whole again

*Built on RT-BE96U, both variants. Cut as patch 0553, bringing the series to 553.*

**Your Warden block and allow lists are no longer destroyed when they move to flash storage.** These
lists were moved out of the router's settings store so they would stop being silently capped at about
63 entries. The one-time copy that moves an existing list read it back through a path that returns
*nothing* for values past roughly 250 characters — so it wrote an empty file, then cleared the
original. A longer list was not shortened, it was gone, and the page reported a successful migration.
The copy now reads through a path proven to return the list in full, and the original is deliberately
left in place, so the worst outcome is a list that did not move rather than one that no longer
exists. Checked on hardware with a 60-entry list: copied byte for byte, every entry live in the
filter, and the original still present afterwards.

**The LAN shield is built correctly again.** The rule that stops your own devices being caught by a
threat or country feed was assembled from a text pattern that lost a character, leaving it with no
network to protect. It is rebuilt and verified against every common home network size. This is the
rule that makes a bad feed entry survivable, so it should never have been able to go missing
quietly — it was found by reading the script the router actually generates, which is now part of how
these changes get checked.

**Warden updates are all-or-nothing.** Updates, folds and statistics are published atomically, so an
interrupted refresh can no longer leave a half-written list in force. A custom feed that stalls is
given a deadline rather than being allowed to consume the time the other feeds need.

**Gatekeeper is steadier.** It no longer grants a time-based allowance before the router knows the
correct time, it retires its oldest tracked devices instead of growing without limit, and it says so
in the log when a device list is too long to load rather than truncating in silence.

**The Warden log no longer cries wolf at every start.** With a block list in use, the router
reported "protection deferred" every time the service started, while protection was in fact fully
active — the last cleanup step in its own setup script reports "nothing to do" as a failure, and a
script is judged by its last step. Harmless on its own, but it buried the *real* version of that
warning, which means protection genuinely has not come up yet.

Also in this rung: the router now watches for the condition behind the long-standing "stuck settings"
fault and reports it rather than acting on it; the firewall rules engine loads its saved
configuration as soon as it is switched on; a saved list that exists but cannot be read is no longer
treated as an empty one; and every generated maintenance script reads settings through the guarded
path, so none of them can hang waiting on the settings store.

---

## What's new in v2.7.7 — AdGuard removed, the update check runs again, Policy Routing's field batch

*Built on RT-BE96U, both variants. Cut as patches 0536–0541, bringing the series to 541.*

**AdGuard has been removed from the firmware entirely.** Users asked for it gone whether or not it
was ever configured — an unused third-party DNS service is still a third-party data collector
sitting in the GUI, and the feature's own privacy text said your information would be collected. All
three places it appeared are gone: the **AdGuard tab under Parental Controls** and its page, the
**AdGuard entries in the DNS Director and DNS-over-TLS provider lists**, and the two **AdGuard cards
in AiBoard**. The per-network AdGuard switch in SDN profiles goes with them. Nothing else changes —
every other DNS provider, SDN setting and AiBoard card is untouched.

**"Check for update" works again — and now says something useful when it does not.** The button
could report a failed check and point at a log file that did not exist, which made it impossible to
diagnose. The cause was not the check itself: the script was being installed into the firmware
without its execute bit, so the router's service manager could not run it and gave up silently. Run
by hand it had always worked. The build now forces the executable bit on all three update scripts,
so the check runs — and a genuine failure leaves a genuine log behind.

**Policy Routing: the six problems reported from the field.** A WireGuard target could reboot the
router; the apply now logs, by name, a hardware-acceleration bypass entry it could not install
because the bypass table is full or the tunnel interface is down (the rule itself still goes in;
v3.1.5 counts the missing bypass as a partial failure and v3.1.7 installs a pending one when the
client starts), and the entry is written exactly the way the vendor's own code writes it.
Apply reliably reaches the Confirm step, a confirmed change survives a reboot without leaving a
phantom "awaiting confirmation", and the armed card now says plainly that Keep is what makes a
change outlive the timer and a reboot. The target list hides tunnels you have not configured and
flags ones that are configured but currently down. `firewall-start` add-on scripts run last, so
their rules are no longer reordered underneath them. Lost routing rules now repair themselves the
way a lost firewall chain already did.

Also in this rung: on the Policy Routing page the acceleration-bypass note read as a warning about
something larger than it is — **"Whole LAN" is now just "LAN"**, reworded in all 25 languages. **The
translation pass is complete**: the remaining functional interface text is translated across all 24
non-English languages, with the credits and their jokes left in English by choice. And the
**Gatekeeper diagnostics report the real re-list count** — the diagnostic counted by pattern-matching
firewall output and undercounted; it now reads the count the service itself records.

---

## What's new in v2.7.6 — Policy Routing survives a reboot, Warden never fails silently

*Built on RT-BE96U. This is the fleet cut that folds the v2.7.4–v2.7.6 field-fix work
(patches 0529–0535) into one release across all five 96813GW models.*

**Policy Routing comes up complete after a reboot — no Apply from the page needed.** A rule that
matches an address set could not load until that set existed, and at boot the set was sometimes a
moment late, leaving the routing mark chain short until someone re-applied by hand. The routing
apply script now builds its own object sets first, and the firewall re-applies the chain under the
firewall lock, so a fresh boot brings the whole chain up on its own.

**A 40-domain object saves in one paste.** The Firewall and Policy Routing list editor is now
paste-tolerant — whitespace and newlines are normalised, its buffers were widened, and it shows a
persistent error instead of silently dropping what it could not take, so a large domain object saves
in a single paste rather than a few entries at a time.

**The Warden page never fails silently.** Under load it now shows "Stats unavailable — retrying"
instead of dead placeholder numbers, and the stats collector waits less time for its lock. The
firewall-layer re-apply (Gatekeeper, Warden, the engine) runs under the firewall lock, and the
Policy Routing teardown deletes only the rules carrying Reaper's own mark — a co-installed add-on's
routing rules are left alone. On the About page, **"Patches applied" shows a number again**: the
build stamps that count and had been reading the series version from the last patch's filename,
which is empty on any rung whose tip is a feature patch rather than the version bump. The stamp now
takes the highest version across the whole series.

---

## What's new in v2.7.5 — one dedicated Addons section in the rail

*Built on RT-BE96U; folded into the v2.7.6 cut.*

**Merlin add-ons now live in one "Addons" section at the end of the nav rail**, instead of being
scattered into — and rearranging — the stock menus. Whether an add-on pushes its own menu, drops a
tab into an existing menu, or adds a whole menu of its own, its entries are lifted into a single
unfolding Addons group; the stock menus keep their own icons, order and tabs. An add-on page still
gets its siblings as its tab bar.

---

## What's new in v2.7.4 — the first-boot "Secure Your Router" flash

*Built on RT-BE96U; folded into the v2.7.6 cut.*

**Every nav item no longer flashes the "Secure Your Router" card on a box with no guest network.** A
first-run gate keyed on the SDN list being at its default treated any router that had never created
a guest or SDN profile as "Wi-Fi not configured", bouncing it back to the first-boot page on every
navigation. That gate is removed — the existing setting-state gate already covers a genuinely
unconfigured box, and a factory-reset unit still gets both wizard steps. (Surfaced in the field.)

---

## What's new in v2.7.3 — Gatekeeper learns AiMesh exists; the owner's guide, one click away

*Built on RT-BE96U; published full-fleet on the five 96813GW models, and folded into
the v2.7.6 cut.*

**AiMesh onboarding and mesh nodes are now exempt from Gatekeeper.** A full review of the
add-node/search path — prompted by contradictory field reports — proved the search and add chain
itself is byte-for-byte stock, but no Reaper enforcement layer knew AiMesh existed: with Gatekeeper
in default-deny mode a joining node got its DHCP lease and then every packet to the router's mesh
controller was dropped, so adding a node stalled right after association, and enabling default-deny
on an existing mesh silently cut the nodes' control traffic. Now the mesh's own pairing registry
exempts node MACs from every Gatekeeper surface — ahead of per-device rules, so a mis-filed entry can
never sever a live backhaul — the exemptions refresh as nodes join and leave, and while an add is
actually in progress the quarantine gate is held open for router-bound traffic only, time-boxed and
closed within seconds of the add finishing. The diagnostics report shows the registry and window
state.

**Firmware-update manifest signing — built, and shelved inert for now.** The full machinery exists:
the manifest can be signed (RSA-4096/SHA-256) with a key that lives only offline — deliberately not
in the repository and not in CI — and the router can verify that signature against a public key
baked into the firmware before honouring a single field. For this release the enforcement ships
**disabled**: verify code, embedded public key, signing tooling and CI checks are all present but
inert behind two explicit switches, so it can be turned on end-to-end later without rework. A
refused signature explains itself rather than saying "check failed" — that this is briefly expected
right after a release is published, and that a persistent failure can mean a compromised source.
Beside it sits an explicit **Override** for the operator who knows what they are doing: a danger
dialog whose confirm button only unlocks after typing `OVERRIDE`, arming a one-shot flag the next
check consumes. The overridden offer stays visibly branded *UNVERIFIED*, the override is loudly
logged, it can never happen by accident, and it never persists.

**The owner's guide is one click away everywhere:** a `?` in the shell and dashboard topbars opens
[`REAPER-GUIDE.md`](REAPER-GUIDE.md); the Firewall, Gatekeeper, Warden, Storage and USB pages
deep-link their own guide sections beside the page title; the About page carries an "Owner's Guide"
button; the first-boot page mentions it. External links only — the router never fetches anything.
Smaller items in the same rung: **USB format confirmation** and Safely Remove now use a Reaper-themed
dialog instead of the browser's stock popup, and formatting takes a deliberate click (Enter does not
confirm it); the full-backup card on the Administration page sits flush with the stock table under
it; and rwatch's self-heals for the routing and Warden chains now run under rc's real firewall lock,
so a heal that races a firewall rebuild serialises behind it instead of overlapping.

---

## What's new in v2.7.2 — Traffic Analyzer history made restore-proof; settings and Reaper data in one file

*Built on RT-BE96U.*

**Month-to-date no longer resets on a firmware update, and stale device rows no longer read as stuck
year totals.** Two root causes behind one field report. The collector cleared a history slot whenever
its ring index changed, so on any boot where the history store attached before NTP set the clock —
`/jffs` always, and USB whenever the stick mounts before the WAN comes up, which is typical right
after a flash — the 1970-to-now time step looked like a rollover and erased the month, day and hour
that had just been restored. Slot lifecycle now follows the absolute calendar period and the
database's own save timestamp: a restore from the same month or day keeps accumulating in place,
only periods that genuinely elapsed are cleared (downtime gaps included), and nothing is zeroed
while the clock is still pre-sync. Separately, a device first seen before its MAC resolved left an
IP-keyed row behind; when the MAC-keyed row took over, the old row's history was discarded and until
then the page showed the same device twice, the dead one frozen at its last total. The dedup now
folds the old row's rings into the surviving row, and the page merges rows that resolve to the same
MAC before ranking Top Devices. The history tabs also run 24 h → 14 d → Month → 1 Year now, Year
rightmost.

**One file backs up everything — settings and Reaper data together.** The stock Save-setting file is
only the nvram blob, and every Reaper list moved to `/jffs` in v2.6.3–v2.6.9, so a stock backup,
reset and restore silently lost the Gatekeeper device list, firewall lists, routing rules and Warden
cache. A new card on the familiar *Administration → Restore/Save/Upload Setting* page downloads one
`.rbk` archive carrying the stock settings file (unchanged format — still readable by stock and
Merlin), the Reaper settings, and the firewall's resolved domain-set cache. Restore checks that the
file matches this router model and that `/jffs` is healthy before touching anything, restores the
router settings through the stock path, and reboots; one click after logging back in completes the
Reaper half, with firewall and routing lists staged for review on their own pages rather than
applied blind. The lightweight Reaper-only export on the Storage page is unchanged. The diagnostics
report moved to v1.3.6 in the same rung: the wireless-churn rate no longer reads about 0/h when the
log's first lines carry pre-NTP boot timestamps, and a duplicated routing line in section 14d is
gone.

---

## What's new in v2.7.1 — security review, every page translatable, the master guide

*Built on RT-BE96U and running on the maintainer's router. Cut with v2.6.6–v2.7.0 as one rung.*

**Three independent adversarial reviews** went over everything changed since the 2026-07-31 audit,
plus a regression check of about forty earlier findings (none had come back). The one that matters:
the token Reaper's own controls checked on every request turned out to be **ASUS's factory constant,
identical on every router ever made** — so a web page you happened to visit while logged in could,
in principle, have switched Gatekeeper off, approved a device, torn down the firewall engine or
pushed a routing list. The token is now generated fresh on every boot, and every Reaper control also
refuses a request whose browser *Referer* names another site. Stock pages are untouched; scripts
that talk to the router without a Referer still work on the token. Also fixed: a firewall list saved
during the Keep countdown could become the confirmed config without ever having run (refused now);
an over-long rule field silently widened the rule instead of dropping it (the guard had gone dead);
and a LAN device named `HOST-` could hang the web server through the diagnostics sanitizer
(rewritten; any device could plant that name). Recorded for a decision rather than changed: the
update check verifies the download over TLS against the published hash, but the manifest carries no
author signature.

**Every Reaper page is now fully translatable** — 26 remaining English literals tokenized and 66
tokens moved out of quoted script strings, where a translation with an apostrophe would have broken
the page. **`docs/REAPER-GUIDE.md`** is the new master guide: what Reaper is, the rules for running
it properly (the `/jffs` store, the two backups, USB and filesystems, Apply and Keep, the sanitized
report), every feature page, good practice, troubleshooting, glossary.

---

## What's new in v2.7.0 — one backup file for everything Reaper keeps; /jffs health

*Built on RT-BE96U.*

Since v2.6.3–v2.6.9 the Reaper lists live on the router's internal `/jffs` partition, not in nvram,
so the stock settings backup no longer carries them. The Storage page now has **Reaper settings
backup**: one JSON file with Gatekeeper (switches + device list), Policy Routing (switch + rules), the
Firewall engine (switches + all eight lists) and Warden (countries, feeds, ban/allow). Import replays
it through each feature's own save path — Gatekeeper and Warden take effect at once; firewall and
routing lists land as drafts for you to Apply and Keep, so a restored rule that cuts off your own
access still reverts. The diagnostics report gains a `/jffs` health line (size, free, read-only
state, a write test, Reaper's usage) and warns when the partition is unmounted, read-only, nearly
full or unwritable. `/jffs` is always mounted (the "custom scripts" switch only controls whether
`/jffs/scripts` and `/jffs/configs` are honored); a factory reset or "Format JFFS on next boot"
erases the Reaper lists — export first.

---

## What's new in v2.6.9 — a field report becomes three fixes

*Built on RT-BE96U.*

A 40-domain object would not save: the Firewall's lists were the last ones still held in nvram,
where the kernel silently refuses any value over 1 KB — the same wall Gatekeeper hit at 45 devices.
They now live on `/jffs` like the routing rules, migrated once at the first boot. A pasted list of
IP addresses blanked the page: the rule editor took the value raw. A source rule now takes **a list
of addresses or CIDRs** (one per line or comma-separated, up to 64), each checked before it is kept.
And some routing mark rules were missing after a reboot (the address set they match was a moment
late): the routing script now records what it meant to load, and the watchdog re-applies it when the
live chain is short.

---

## What's new in v2.6.8 — USB: format as ext4, ext3 or ext2

*Built on RT-BE96U.*

The USB page can format a disk as **ext4, ext3 or ext2** next to FAT32 (and NTFS / HFS+), with a
one-line hint per choice — ext4 for a disk that stays on the router, FAT32 for one you carry between
devices. The formatter was already in the image; only the dispatch was missing. Found on the way:
NTFS and HFS+ formatting from the Reaper USB page had never worked (the page sent names the
formatter did not recognise; the disk came back untouched). Corrected.

---

## What's new in v2.6.7 — Policy Routing finished: WireGuard, IPv6, apply-and-confirm

*Built on RT-BE96U.*

**WireGuard clients are routing targets.** The hardware accelerator does not honour a routing rule
whose exit is a WireGuard tunnel, so Policy Routing now does what VPN Director does and tells the
accelerator to leave the affected flows alone: a source rule excludes just that address; a
destination-list or MAC rule has to exclude the whole LAN, which costs hardware acceleration for LAN
traffic while such a rule exists — the page says so on the rule. A WireGuard rule whose client is
off blocks the selected traffic until it comes up (fail-closed). **IPv6 is covered** on every
selector; if the tunnel carries no IPv6 the selected IPv6 traffic is blocked rather than leaked.
**Apply-and-confirm**: rules go live at once and the router reverts them itself unless you press Keep
within the timer — the same protection the Firewall page has. The routing rule list also moved off
nvram (it was capped at about 15 rules). Two field items in the same rung: the About page's "patches
applied" now shows the public series count with "series as of vX" on a local image, and Warden's
"prefixes loaded" figure moved to the count bar.

---

## What's new in v2.6.4 – v2.6.6 — the diagnostics report learns to find things itself

*Built on RT-BE96U.*

The one-shot sanitized report (v1.3.x) now opens with a **FINDINGS** block derived by the script —
WARN for a fault in the section named, INFO for worth-knowing — and adds: syslog history and
wireless-churn ranking, process health (stuck readers, D-state, top CPU), each Reaper service against
its switch, the firewall layer order, Gatekeeper / routing / VPN state, data-plane accelerator
counters, nvram hygiene (names and sizes near the 1 KB cap), and the network inventory per bridge.
Everything still passes the same sanitizer; the ledger at the top says what was withheld.

---

## What's new in v2.6.1 – v2.6.3 — the hang guard, one front chain, the 45-device wall

*Built on RT-BE96U. v2.6.2–v2.6.5 are cut into the patch series.*

**v2.6.1:** every Reaper-generated script reads nvram through a guard with a five-second ceiling —
the closed nvram library can wait forever on a netlink socket (the long-standing "stuck nvram" bug),
and a stuck reader used to take a cron tick or the firewall lock with it; the watchdog also reaps
readers stuck longer than two minutes. **v2.6.2:** one shared front chain in INPUT / FORWARD /
OUTPUT so the layer order is fixed and cannot be reshuffled by a rebuild — Warden first, then
Gatekeeper, then the rules engine — and Gatekeeper enforces on every network (guest/IoT/SDN), with a
per-network DNS carve-out. **v2.6.3:** a field report from an RT-BE88U: the 46th approved device
silently never saved. The kernel's nvram store refuses any value over 1 KB and the library reports
nothing; the Gatekeeper device list now lives on `/jffs` (cap raised to 512), migrated once.

---

## What's new in v2.6.0 — the QoS Classful IPv4 outage

*Built on RT-BE96U (pending). Not yet cut as a public CI release.*

A GT-BE98 on v2.5.7 with **Hardware QoS Classful** enabled lost all IPv4 while IPv6 kept working; the
diagnostic it sent settled it in one read: class queues 1–5 did not exist (`tmctl getqcfg` rc=108), and
the kernel was refusing every flow with `DS egress queue 1 is not configured`. The v2.5.4 priority fix
deletes and recreates those queues and never checked the recreate; on that port it was rejected. The
rebuild is now transactional with a layered fallback to the stock queue layout, logged, so the worst
case is the old priority order rather than a dead link. All models.

---

## What's new in v2.5.9 — a trusted tester's batch

*Built on RT-BE96U (pending). Not yet cut as a public CI release. One field report, from a reporter
whose reports have been right every time, became eight fixes.*

**Warden's country lists were empty after a reboot on v2.5.7** while the threat and allow lists
looked fine — and the page said "3 countries" the whole time. The feed cache was replayed with a
single `ipset restore`, which stops at the first error; v2.5.7 had changed the threat set's size
header, a pre-upgrade cache still carried the old one, and everything written after that point in the
file (every country) stayed empty. Worse, the next save could persist those empty sets over the good
cache, so it never healed. The cache is now replayed per set, members only, with errors logged; an
empty set never overwrites its cache entry; the country sets get the enlarged size limit; and the
"Countries blocked" tile shows prefixes actually loaded, amber when a list is empty.

**The wireless AiMesh node still read "Wired" on Devices.** The previous fix could never fire (it
queried the mesh table by the wrong address and then required the *wired* code). The backend now
reads the mesh client table by the node's LAN address and shows its real uplink — band, MLO or
Wired — plus an AiMesh Node chip; the phantom backhaul-radio "device" is folded away.

**The Addons menu had two variants.** Dashboard and shell each parsed the addon menu with their own
rules; they now share one parser, so detection, external links and the empty case agree.

**Policy Routing is now practical to live with.** Every rule and every Firewall list has Modify;
domain lists are created and edited on the Policy Routing page itself (same objects the Firewall
sees); the value box takes one domain per line or a pasted list; the selectors are relabelled and a
hint explains what a device rule adds over VPN Director (fail-closed, Block, MAC keying, precedence).
Under the hood: the sets are now built whether or not the Firewall engine is on (before, a
routing-only user's rules silently matched nothing), domain lists are saved to flash after every
10-minute refresh and restored at boot, and a long list is no longer silently truncated.

---

## What's new in v2.5.8 — the UPnP gaming fix and the rest of upstream 3006.102.8_4

*Built on RT-BE96U. Not yet cut as a public CI release. An upstream-alignment rung: **Eric "Merlin"
Sauvageau** released Asuswrt-Merlin 3006.102.8_4 on 20-Aug-2026, and every item in it was triaged
against this tree commit by commit — what applied was brought over (credited to him as author on each
cherry-picked commit), and what Reaper had already fixed on its own was verified covered and skipped.*

The headline is the **UPnP gaming fix**. The 3006.102.8 base carried an Asus patch that jumped *all*
traffic through the UPnP port-map chains, applying game-port DNAT redirects to packets they were never
meant to touch — upstream's symptom line is "cannot connect to gaming servers if a game forwards a port
through UPnP". Reaper had already reverted the NAT half of that patch independently; this rung removes
the remaining forwarding-chain half, completing the same revert upstream shipped. UPnP port maps are
reached only through the virtual-server chain again, as before 102.8.

Alongside it: **OpenVPN moves 2.7.5 → 2.7.6** (upstream's two new CVEs affect the Windows service and
mbedTLS builds, neither in this firmware; the maintenance fixes are taken to stay current — the
seven-CVE 2.7.5 batch was already carried). **miniupnpd moves 2.3.10 → 2.3.11 in both daemons** (the
standard one and the IGD:2 pinhole daemon), a small upstream hardening batch, with Reaper's own UPnP
diagnostics preserved on top. An OpenVPN server downgraded from **TLS Encrypt V2 to TLS Auth** now
regenerates its static key in the format tls-auth can use. The **Network Tools connection list** no
longer comes back empty when no display option is ticked. And the **`ddns-start` user script** now
receives the WAN IPv6 address as its second argument, matching Merlin 3004.388.

Deliberately *not* re-taken: upstream's httpd buffer-overrun fixes and its certificate-parser rewrite —
both spots were already hardened in Reaper's earlier audit rounds in equivalent or stronger form — and
the WANPPPConnection discovery fix, which Reaper took in v2.4.6.

---

## What's new in v2.5.7 — a quiet security-hardening batch from the audit sweep

*Built on RT-BE96U and verified in the built image. Not yet cut as a public CI release. Closes the
remaining low-severity findings from the 2026-07-31 security audit; the audit remainder now stands at
zero Critical and zero High.*

Five low-severity findings were fixed. None was reachable for real harm — they are post-authentication,
physically-gated, or defence-in-depth — but each is closed anyway. A three-byte over-read at the end of
the file-upload boundary scanner is now bounds-checked. The Gatekeeper "grandfather the currently-connected
devices" step now refuses to overwrite its authorised-device list if that list is ever too large to load
into its buffer, logging the skip instead of silently dropping the devices it could not read. The AI-Advisor
USB-key session file strips stray line breaks out of a volume name before writing it. The USB-eject helper
accepts only a numeric port or "all". And the password-change request now travels as a POST body rather than
defaulting to a URL query — so a changed password no longer lands in browser history, the server access log,
or a Referer header.

A re-verification pass over the entire audit remainder found several other items were already fixed in
earlier releases, and deliberately left two open: the access-restriction rule fails *open* when it has no
valid rules (failing closed would lock the administrator out of the router), and the block-feed ingest has
no cryptographic signature because the upstream threat feeds publish none — every lightweight mitigation
(HTTPS-only, redirect pinning, size and count bounds, private-range filtering, atomic swap) is already in
place. The bundled Samba remains on its EOL branch with the one flagged CVE backported and build-gated, as
documented under known limitations.

---

## What's new in v2.5.6 — a page to build VPN and WAN routing rules by site or device

*Built on RT-BE96U and confirmed working on hardware. Not yet cut as a public CI release. Adds the
graphical editor for the policy-routing engine introduced in v2.5.5.*

The policy-routing engine added in v2.5.5 could only be driven from the command line; it now has a proper
themed page, **Policy Routing**, in the VPN menu directly beside VPN Director. You build rules that match
traffic — by a Firewall address or domain **object** (a named list of sites/addresses), by a **source IP or
range**, or by a device's **MAC** — and send each match to an **OpenVPN client**, **out the WAN** (bypassing
a full-tunnel VPN), or to a **block**. The rule table, the add-rule form with its object picker, and the
master on/off switch read and write the router's own policy-routing configuration and apply it in place.
WireGuard targets are intentionally not offered yet (see v2.5.5). The page's labels ship in all twenty-five
language packs.

---

## What's new in v2.5.5 — route chosen traffic by rule, and a fix for PPPoE lines that go quiet after a reboot

*Built on RT-BE96U; the routing data path was validated directly on the router over the read-only lab link.
Not yet cut as a public CI release. Introduces the policy-routing engine (its editor page arrives in v2.5.6)
and a targeted fix for a PPPoE-after-reboot dead-line.*

### Policy routing by object or by device — the piece VPN Director was missing

Merlin's VPN Director can route traffic through a tunnel only by matching a source or destination address.
This adds rules keyed on a **Firewall address/domain object** — so "send everything in this named list of
sites" — or on a **source IP or MAC**, routed to a **VPN tunnel**, **out the WAN**, or to a **block**. It is
built entirely from mechanisms already in the firmware: a firewall packet mark plus a routing-policy rule,
carved into an unused mark field and a routing-priority band that sits *above* VPN Director's, so an explicit
rule here **overrides** the broad tunnel policy — for example, tunnel everything but send one site straight
out the WAN. A tunnel rule fails **closed**: if its tunnel is down the matched traffic is blocked, never
silently leaked to the WAN. This first cut covers OpenVPN clients, the WAN and block, on IPv4; WireGuard
targets are deferred because the router's hardware accelerator bypasses the routing rule for WireGuard and
needs separate handling. It is off by default, and the editor page lands in v2.5.6.

### A PPPoE line that went quiet after a reboot now recovers itself

On some carriers, after a cold router reboot the line trains up and PPPoE connects, but the provider's
equipment keeps the *previous* session and black-holes the new one — the WAN reads connected while nothing
passes, until the user manually power-cycles their ONT. The router now detects exactly that state (a PPPoE
WAN that is link-up but cannot reach the internet after boot) and forces a single, least-disruptive PPPoE
re-dial to clear the stale session, at most once per boot. It acts only when several public targets are all
unreachable, so one dead host cannot trigger it, and it only ever touches a PPPoE line. On by default and
can be turned off — it automates, in software, the ONT power-cycle those users were doing by hand.

---

## What's new in v2.5.4 — QoS priority, an honest QoS page, speed-test and channel-scan fixes, and more languages

*The batch after v2.5.3, led by a hardware-QoS fix root-caused and validated on the router's own
traffic manager over the read-only lab link. Built on RT-BE96U and running on metal (owner-confirmed);
not yet cut as a public CI release. The QoS priority fix is confirmed at the queue level on hardware; its
behaviour under sustained classified load still owes a load pass.*

### QoS now serves your top-priority class first

Under hardware QoS (type 11) the upload class queues were carrying their priority rank **inverted** —
class 1, the row meant to be served first, held the second-lowest rank, so the catch-all and bulk
classes outranked it. The more carefully traffic was classified, the worse it did under congestion.
The queues are now given the correct descending priority (class 1 highest), reassigned by deleting
and recreating each one because the traffic manager refuses to renumber a live priority in place.
Read back directly on hardware, the queues now sit in the intended order.

### The QoS page stops offering a weighting the hardware cannot honour

The per-class *Weighted (WRR)* option and its weight column are gone. On this platform's egress
scheduler every queue slot is strict-priority and a weighted queue cannot be created at all — the
same request fails in the stock code too — so the weights never scheduled anything. Classes are now
presented honestly as strict priority, top row first. The limitation is in a closed Broadcom driver
and is documented for ASUS/Broadcom in the Backlog.

### The speed test stops ending itself on a brief stall

The results page re-reads its whole buffer every fifth of a second and was counting the same trailing
error entry on each pass, so a short stall was tallied as fifty errors in ten seconds and the run was
failed. An error is now counted once, when a new one arrives, and the count resets on any progress —
so only a genuinely stuck run ends, on its own timeout.

### A channel scan reports, and no longer changes your channel

A completed Wireless scan was silently committing its winning channel — which also switched automatic
channel selection off for that radio — even when the scan was run only to look. A scan now ranks and
reports; committing a result is the explicit *Pin best* button, as the page always described.

### Two smaller hardening fixes

A large custom Warden blocklist could be silently truncated: the threat block set was created at
ipset's default 65,536-entry cap, so a user feed larger than that failed to load its overflow. The
threat sets now carry an explicit 524,288 cap. Separately, the SDN Wi-Fi-key privacy mask could be
defeated by a network name containing literal `<b>` markup — the wireless-settings hint now escapes
the name and key at the source, so a crafted name can no longer shift the element the mask relies on.

### The Firewall, About and Warden pages speak more languages

The **entire Firewall page (245 strings)** — the single largest untranslated surface in the interface —
plus the nine Warden custom-feed strings and the About page's field labels and section headings are now
translated across all twenty-four non-English packs. The About page's personal credits and the licence,
vendor and no-warranty text are intentionally kept in English.

---

## What's new in v2.5.3

*The rung that lands everything since v2.5.0. It folds two series that never got their own release —
the pre-public hardening batch (v2.5.1) and the metal-validated fixes (v2.5.2) — into one cut,
alongside its own code-review batch and one build-side resurrection that matters more than its size
suggests.*

### IPSec works again

IPSec Server, the IPSec client, and Instant Guard were dead on every Reaper image ever shipped — not
misconfigured, not disabled, but missing their engine. The strongSwan runtime they all depend on
(`/usr/lib/ipsec/starter`, `stroke`, `charon`, and `swanctl`) was never staged into the image,
lost to a stale-configure trap that left the daemons out while the rest of the package looked built.
Anyone who enabled any of the three was turning on a feature whose executables were not in the
firmware. This build stages them, and their presence is verified as part of the cut. It is a build
and packaging fix, not a change to any IPSec page — but it is the difference between a feature that
never ran and one that does. **It has not yet been exercised on hardware;** the binaries are present,
and a tunnel establishing is what remains to confirm.

### Devices stop reading as first seen years ago

A device the router discovered in the brief window after boot but before its clock was set from the
network was stamped with the build's fallback date (2024-01-01) and then frozen there — which is why
some devices read "first seen ~961 days ago". First- and last-seen stamping now waits for a real
clock and backfills the devices caught in that window. **Confirmed on metal:** the recorded
first-seen times are now correct.

### The QoS shaper leaves the rate you set intact

A 10% egress headroom was tried on the way to this release and removed: on this router's hardware QoS
it lowered every class ceiling by a tenth and pushed the lowest-priority queue into tail-drops under
load. The shaper runs the rates you configure, unmodified, and the earlier decimal-kbps handling and
the statistics-timer gate are corrected with it. **Confirmed on metal.**

### The firewall, Warden and analytics get more reliable

The firewall's admin-management exemption is now scoped to the INPUT chain only — it was also being
emitted on FORWARD and OUTPUT, which quietly exempted forwarded traffic to the admin address's
:443/:22 from the whole firewall. Port-forward entries now guard empty or malformed external and
internal ports, and the zone-matrix save cap was raised from 2048 to 8192 bytes so the interface
stops refusing a full matrix the engine accepts. The Gatekeeper's and Warden's generated `apply.sh`
are now written atomically (temp-then-rename), so a concurrent restart can never run a half-written
teardown. Warden's fold and stats passes share a lock, ending a one-tick backward dip in the block
count at the quarter-hour; a partial feed update no longer stamps itself a success; and the analytics
exporter skips the push when the collector's `health.json` is more than three minutes stale rather
than posting a frozen snapshot as live. The Internet Speed Test now shows an error state when its
engine fails to launch instead of hanging the GUI until timeout.

### The navigation is identical on every page

The left-nav rail's row height, icon size and active-marker inset had drifted between the Dashboard
and the framed pages, so switching pages nudged the rail and the brand logo. The framed rail is now
standardised to the Dashboard's, the dashboard logo no longer jumps, and the Firmware page's Mesh
Nodes card has moved to the bottom. An AiMesh node on a wireless backhaul is also no longer mislabeled
Wired.

### Hardening carried up from the pre-public review

An OpenVPN client-config field could emit a stray trailing newline and is now stripped; the firewall
engine drops-with-log on a zone-constraint violation, logs a failed NAT-rule build, caps each record
before `nvram_set`, and reports a build failure rather than applying a partial ruleset; the shared
text-escaping helper is used consistently across the Gatekeeper, Warden and Firewall pages; and the
eleven analytics-export nvram keys are now declared with defaults that apply on a factory reset only.
SNMP's `rwuser` policy was reviewed and kept.

**Validation:** built on RT-BE96U (MCP variant), green, with the IPSec runtime verified present in
the staged rootfs. The Gatekeeper first-seen fix and the QoS shaper are **confirmed on metal**
(carried from v2.5.2); the IPSec resurrection is **staged and verified present but not yet
metal-confirmed**.

---

## What's new in v2.5.0

*One new feature, one deliberate change to what an existing statistic means, and four fixes taken
off the backlog. Built on RT-BE96U so the changes could be exercised; the rung is not cut, so there
is no patch series and the four siblings have not taken it.*

### Warden: bring your own blocklists

Up to eight of your own IP or CIDR lists, each given a name and an HTTPS address. They are fetched
on the same schedule as the four built-in feeds and merged into the same block set, so a custom
entry enforces exactly like a built-in one and appears in the same counters — there is no separate
switch and no second set of rules to reason about.

**Private, loopback and reserved ranges are stripped from every list before it is loaded.** That is
the filter added after the July 2026 lockout, when a built-in feed turned out to ship bogon ranges
including the whole of 192.168/16; custom feeds sit behind the same guard, so a list cannot
blackhole your own network however badly chosen it is.

Lists are HTTPS-only, and the address is validated against a deliberately narrow set of characters
— narrower than the URL standard allows. A feed address is one of very few places where text you
type reaches something the router runs as root, so it is treated as a boundary rather than a form
field, and the same check runs again when the fetcher is generated rather than trusting what was
stored.

**That path was reviewed adversarially before release, and the review found four things worth
fixing.** A stored address was being read back into the page in a form a single apostrophe could
have broken out of. `curl` was following redirects from HTTPS to plain HTTP — so a list that
redirected could have been supplied by anyone positioned in the middle, and whatever came back would
have gone straight into a blocking set. There was no limit on how much a list could download, and
the router's scratch space is memory rather than disk, so one oversized list was a way to exhaust
it. And the eight-feed limit counted feeds *accepted* rather than entries *read*, so a malformed
setting was still walked from end to end. All four are fixed.

The checks were run rather than reasoned: the real code was driven with hostile settings and its
output inspected. An address carrying a quote, a command substitution, a backtick, or a plain-HTTP
address produces no fetch at all; one bad entry among good ones is dropped while its neighbours
still work; and twelve entries yield exactly eight.

### Country block counts are now real

Warden drops a packet if it matches a threat feed **or** a blocked country. Both jump to the same
place, so the order between them never decided whether anything was dropped — only which counter got
the credit. The feeds ran first, and the large open feeds overlap heavily with the countries people
block, so the feed rule absorbed nearly every hit: the country table sat near zero while the total
climbed. That is exactly the "block count with no matching country count" that was reported.

Countries are now evaluated first. The per-country numbers are real, and the feed number carries
only what no country rule already matched.

**Nothing about what gets blocked has changed** — but two numbers you may have been watching for
months have changed meaning. Expect country counts to climb much faster from here and the feed count
to flatten, with a visible kink in the history at this version. The breakdown strip from v2.4.5
shows both figures together, which is what makes that readable rather than alarming.

### The donate button goes through our own page

An image ships once and cannot be recalled, so a payment link baked into firmware is permanent:
changing provider, adding an option or retiring a dead link would otherwise need a release on every
installed router. The button now points at `unbounded-engineering.com/support/#give`, and the
redirect happens in the browser after the click — the router never fetches, parses or validates
anything.

The rejected alternative was having the router read the links from the update file. It worked, and
its validation held, but it turned a static page into one whose links a remote file controls. That
was not a trade worth making to swap a URL.

### A full code review, and what is being fixed because of it

Reaper's own code was reviewed end to end in three passes: what is wasteful or unreachable, whether
data actually arrives where it is supposed to, and — still to come — a dedicated security pass. The
first two passes are complete and produced 114 findings. This section tracks what has been fixed;
it will grow as the rest are worked.

**Be clear about the ceiling.** This review covers the code we can read and change. It does not
cover the closed wireless driver, the Broadcom dataplane, `cfg_server`, the end-of-life 4.19 kernel,
or the third-party packages (Samba, OpenVPN, dnsmasq, Tor) that carry their own advisories. "Only
someone with physical access could break in" is not a reachable claim on this hardware, and this
work does not make it one. What it does is narrower and real: reduce what *our* code contributes.

Fixed so far:

- **The scratch directory `/tmp` is now protected against one program interfering with another's
  files.** It holds live control state — generated firewall rules, block lists, the device table —
  and was world-writable without the usual safeguard. Not an attack on its own, since nearly
  everything on a router runs as the administrator; it matters as the second step of a chain. This
  one is inherited from the base firmware rather than introduced here.
- **A device the Gatekeeper had no rule for was displayed as having full access** — including
  devices that were actively being blocked — and the control could not be used to correct it,
  because it only reacts when the selection changes and the wrong value was already selected.
- **Every device was labelled wireless**, cabled ones included, because the flag could only ever
  hold one value. It is now derived from whether the device appears on any Wi-Fi radio. The same fix
  had to restore the hostname and band the device table was discarding on every restart.
- **Four responses were being written a byte at a time** — one network write, and one encrypted
  record under HTTPS, per character. On the 250 KB dropped-packet view that is a quarter of a
  million writes, and because the interface serves one request at a time it stalled the whole GUI.
- **Disabling the firewall engine left up to 256 address sets in memory** until reboot, while the
  comment beside the code claimed they had been cleaned up.

- **Blocking a device only worked on the main network.** The Gatekeeper discovered devices on every
  network - guest, IoT, anything separated off - and enforced on none of them but the primary LAN.
  Block was accepted, recorded and logged, and changed nothing, on exactly the networks people
  create because they distrust what is on them. Enforcement now follows discovery.
- **The firewall could not report a partial failure**, so a ruleset missing any number of block rules
  was recorded as applied - and became the saved configuration and the rollback target if kept.
- **Analytics kept posting a frozen snapshot** to your external service after collection was turned
  off, indefinitely, while reporting success.
- **Inbound connections were counted but attributed to nobody** - port forwards and UPnP mappings
  showed on the WAN graph with no device against them, and IPv6 disagreed with IPv4 on the page.
- **The live graph stuttered every five minutes** while all four history ranges were rewritten
  together. They now take turns.
- **An unconfirmed firewall change could survive the reboot meant to undo it** - the anti-lockout net
  had a hole, because any unrelated save elsewhere in the interface writes the whole settings store,
  pending rule included, while the countdown tracking it lived in memory a reboot clears. Boot now
  starts from the last ruleset you actually confirmed.
- **Warden's "Outbound only" never differed from "Both directions"** and has been removed. Nothing
  about what is filtered changes.
- **QoS priorities are still ranked the old (inverted) way — the fix was reverted.** The class you marked most
  important really is served last (confirmed on hardware), but the router's own queue tool refuses the in-place
  renumber the fix attempted, so the correction cannot be proven without the hardware. This release keeps the
  existing behaviour; the QoS follow-up is tracked in the Backlog.

**Correction resolved (2026-08-19).** The six flagged fixes have been worked. Five are now genuinely
corrected — Gatekeeper enforcement, the firewall's partial-failure reporting, analytics/Prometheus
staleness, inbound-flow attribution, and the unconfirmed-change-survives-reboot hole — and re-validated by
a full RT-BE96U build. The sixth, the QoS priority fix, was **reverted**: the router's own queue tool
confirms the priorities really are inverted, but it also rejects the in-place renumber the fix attempted,
and a correct fix cannot be validated without the hardware, so this release keeps the existing
(inverted-but-stable) behaviour and the QoS follow-up is tracked in the Backlog. The security pass (Phase
3) below has since run and been applied. Roughly 96
smaller code-quality findings from the earlier passes remain unworked.

### The security pass (Phase 3) — what it found and what is fixed

This is the pass the whole review was building toward: eight reviewers plus two specialists, each
given a different way into the router, and one more told to attack this session's own changes. Be
clear about the ceiling, unchanged from before: this covers the code we can read. It does not cover
the closed wireless driver, the Broadcom dataplane, the end-of-life kernel, or the third-party
packages, and "only physical access could break in" is not reachable on this hardware. The goal is
narrower — that our own code adds no way in.

Fixed and confirmed:

- **A saved firewall object could run a command as root.** An address-object's name was passed into
  the rule-builder unquoted, so a name carrying a semicolon and a command executed it with full
  privileges — and it persisted across reboots. Names are now restricted to safe characters at the
  point of use. Administrator-reachable, closed regardless.
- **Warden could run a planted script as root on a router where it was never enabled** — the script
  was executed on an existence check alone, from a directory a lesser process could create first. It
  now runs only when Warden is on and only from a genuinely root-owned, owner-only file.
- **A cluster of working files were world-writable** (the traffic collector, the analytics exporter
  and the health watchdog, including one holding your analytics token) — now owner-only. **Two heavy
  read-only pages could be triggered from another website**; they now require the anti-forgery token.
- **SNMP-over-WAN also exposed SNMP to guest and IoT networks** — now pinned to the WAN interface.
- **Two DHCP-reservation paths and the connection daemon could be fed router configuration or a crash
  through a device-supplied field** — all now validated.
- **UPnP could be used to hijack the router's own VPN or file-server ports** — when the router runs a PPTP VPN
  or an internet-facing FTP server, UPnP now refuses a device's request to map those external ports to itself.
- **Blocking an IP now cuts its live connection at once** — a manually banned host used to keep any already-open
  connection until it timed out; those are now severed when the ban is applied.
- **A flood of oversized requests could hang the whole web interface** — an unauthenticated request claiming a
  two-billion-byte body would pin the CPU; those reads are now capped (genuine large uploads are unaffected), and a
  companion off-by-one past a request-path buffer was fixed.
- **The advisor's arming second factor could be reset from an ordinary settings save** — its salt, hash, lockout
  counters and USB enrolment were in the general settings table; they are now written only by the arming screen.
- **The firmware update check trusted the published manifest blindly** — every field (URL, version, checksum, size)
  is now validated before it is stored or shown, and the firmware page renders them safely.
- **Ejecting a USB disk could be triggered from another website** — it now carries the anti-forgery token.
- **The first-boot password screen could be set by a cross-site request** while the password was still default — it
  now requires the anti-forgery token in exactly that window (post-setup changes are unchanged).
- **A firewall rule with an over-long field silently widened** — it is now dropped and logged instead.
- **SNMP now answers only on the main LAN address** (not on guest/IoT VLANs), plus smaller hardening — the analytics
  history log will not follow a symlink, the advisor reclaims a stale diagnostic lock on start-up, and the export
  screen caps its free-text fields.

Honestly stated: a systemic issue is deliberately held for the next pass — the router's scratch
directories are created without verifying they are owned by root, which on a box that runs almost everything
as root is the second half of several of the findings above. Two applied fixes carry a caveat: the QoS
priority correction was reverted (above) and needs a hardware session, and the first-boot password protection
should be checked on a real factory-reset flow before this is cut. A handful of smaller hardening items and
two architectural questions (the order the firewall layers run in, and how the device gate behaves across
separated networks) are open and tracked in the Backlog.



### A tagged WAN line can no longer undo the 1500-byte PPPoE fix

A field report on a GT-BE98 showed the symptom v2.4.9 was written to fix, on a line where the
provider requires VLAN tagging: the physical WAN port had been widened to 1508, but the tagged
interface sitting on top of it — the one the PPPoE session actually runs over — was still 1500, so
the session came up at 1492 and a full-size ping still failed. **v2.4.9 fixes that report.** Most
lines have no tagged interface at all and never showed this shape; on those, the port itself was the
thing that snapped back.

What the tagged case exposed is worth removing anyway. A tagged interface cannot be made wider than
the one underneath it — the kernel refuses rather than widening the one underneath for you. The
firmware widens both, in the right order, but it only *records* the width of the tagged one. The one
underneath held its width for the rest of the session purely because nothing else ever re-applied a
width to it. Nothing in the firmware lowers it today; the point is that the correctness of a tagged
PPPoE line rested on that continuing to be true, in two steps whose ordering was never written down
as mattering. A later change could have broken it silently, and only for people on tagged lines.

The width underneath is now re-established at the moment the recorded WAN width is applied, so the
two can no longer drift apart whatever order things happen in. It only ever widens, never narrows,
and only for the WAN interface — tagged interfaces elsewhere on the router are untouched. If the one
underneath ever cannot be widened, the log now says so and names it, rather than the connection
settling for 1492 without comment.

### Two smaller fixes

The dashboard's **Wi-Fi Encryption** row linked to the per-radio Wireless page, which on this build
cannot change the setting the row reports — the main network's security lives in the Network
profile. It now goes there, and falls back to the old destination on builds without that page.

Two **latent translation faults** on the firewall page, neither visible in English. The IPv6
protocol menu submitted its visible text as its value, so translating the labels would have sent a
translated word into the rule format and broken the feature in 24 languages; values and labels are
now separate. And the log table's column headings would have been cut short by any translation
containing an apostrophe — the same fault that broke several European packs in v1.8.6a.

---

## What's new in v2.4.9

*One field report about a PPPoE connection refusing to run at a 1500-byte MTU — and two further
defects found underneath it while working out why.*

### A PPPoE connection set to 1500 now keeps the size you asked for

Reported as a full-size ping test failing: `ping -f -l 1472` is exactly a 1500-byte packet that may
not be split up on the way, so it is the standard way to ask "does 1500 actually work end to end?"

PPPoE spends 8 bytes of every frame on its own headers, so the ordinary ceiling is 1492. A
long-standing extension — RFC 4638, usually called *baby jumbo* — asks the provider to carry 8 bytes
more per frame so the connection can run a clean 1500. Reaper is the only build in this lineage that
offers the setting at all; upstream caps both boxes at 1492, so the only way to ask for it there is
by hand at the command line.

**The cause was not in the PPPoE code.** Running at 1500 works by widening the physical WAN port to
1508 first, and the firmware did that correctly — but it widened the port without *recording* the
new width. The recorded width is what gets re-applied every time anything touches that port
afterwards, and for PPPoE the router asks the provider for an address on that same port moments
later, which touches it. The port therefore snapped back to its old width before the PPPoE session
was negotiated at all; the negotiation found no room for the extra 8 bytes and settled for 1492
without a word, and did so again at every address renewal.

The width is now recorded when it is set, so it survives — and it is cleared again if the connection
changes type or the MTU drops back below the threshold, so a stale 1508 cannot leak into a
connection that should not have one.

**Whether 1500 is actually available still depends on the provider supporting the extension.** That
is not something firmware can change; what has changed is that you now get what you asked for
wherever it is supported, and are told plainly when it is not.

**This is not the LAN "Jumbo Frame" setting.** That is a separate feature, on a different page, and
it has no bearing on a whole-path test like the one above — the two are easy to conflate and were.

### The MTU and MRU boxes are treated as the pair they are

They are the outgoing and incoming halves of a single negotiation, and the extension is only
*requested* when **both** exceed 1492 — the router asks for the smaller of the two. Setting one to
1500 and leaving the other at its 1492 default was a silent no-op: nothing was requested, nothing
was refused, and the page gave no hint that the two boxes were related.

Raising either one now raises the other to match — as you type, when you save, and on both variants
of the WAN page. Values at or below 1492 are left exactly as entered, and the defaults are unchanged
at 1492, so this stays opt-in and is invisible to anyone not looking for it.

### The log says what the connection actually got

When a PPPoE link comes up it now records the MTU it settled on, and where more than 1492 was asked
for and not granted, it says so explicitly — that is the provider declining the extension rather
than the router discarding the setting. That fallback was previously silent, which is the whole
reason the original report was hard to place: nothing on the router distinguished "your setting was
thrown away" from "your provider does not offer this."

### A second internet connection never had its MTU applied

Found while tracing the above. A loop meant to check each configured connection in turn was asking
about the first one every time — a variable was read before it had been given a value, and the
compiler settled it to zero, so every lookup answered for connection one regardless of what was
asked. It has been present for as long as the code has and can only show on a dual-WAN setup.

---

## What's new in v2.4.8

*Two field reports, two owner requests, and one regression from v2.4.6. Built on RT-BE96U in both
variants so the changes could be seen working. It was not cut on its own: patches 0455–0460 went out
inside the v2.4.9 series, which is also how the four siblings took it.*

### Your addons are listed in the menu on every page, not just the dashboard

Reported plainly: on the dashboard, ntpMerlin, spdMerlin, scMerlin and the rest each get their own
menu entry; open any other page and all of them are gone, replaced by a single **Addons** link.

Both menus read the same file, but different code draws them. Addons register themselves as *tabs*
underneath one parent entry — the right shape for every other section of the menu, and the wrong
one here, because the side menu draws one entry per section. The dashboard is the one top-level
page that builds its own menu, and it had already been taught to open that section out, so the two
menus disagreed and the dashboard was the one that was right. The side menu now expands it too:
a heading, then one entry per addon, framed by the same handler as everything else.

That file is the one third-party addons write themselves into, so nothing in it is trusted. Names
are escaped rather than rendered as written; a target that is not a plain page on the router itself
opens in a new tab instead of being drawn inside the interface — a third-party "Help & Support"
entry is a real case. A router with no addons installed emits nothing at all, not even a bare
heading, so its menu is byte-for-byte what it shipped with.

### The About mark stays on screen when the menu gets long

It is pinned to the bottom of the *menu*, which is where it belongs and is not the same thing as the
bottom of the *window*. The menu deliberately has no scrollbar of its own — it grows with the
document and scrolls with the page, which is what keeps one scrollbar on the right instead of two —
so with several addons installed the menu runs past the bottom of the window and takes the mark
with it: still at the bottom, just not a bottom anyone can see without scrolling to the end of the
page. Listing addons individually, above, made the menu grow by a row per addon rather than a row
in total, which made this worse on exactly the routers most likely to hit it.

The mark now holds its place at the foot of the window while the menu slides beneath it, and
releases back into its natural position at the true end of the list — so it is never detached from
the list it belongs to. On a menu that fits the window it costs nothing and renders identically to
before.

### The temperature and QoS diagnostics graphs fill left to right again

Reported as "they load right to left". **The axis was never inverted** — newest on the right, oldest
on the left, correctly, in both. What was backwards was the direction the trace *grew* while the
history was still short.

This is a v2.4.6 regression, from the change that made these graphs flow instead of stepping.
Placing each reading by *when it arrived* anchors the window to "now" at the right-hand edge, so
the first reading of a run is drawn at the right edge and the trace extends leftward as history
accumulates. The index-based code it replaced began at the left and grew rightward, simply because
a half-full history had fewer entries. Same picture once the window is full; completely different
first minute — which is the whole of what someone watching a page load actually sees.

Both graphs now scale across only the history they actually hold until a full window has elapsed,
so the oldest reading sits at the left edge and the newest advances rightward, reaching the right
edge exactly as the window fills. From that point the behaviour is identical to v2.4.6. The
vertical scaling — its rounding to sensible values and its hold before shrinking — is deliberately
left running on real time, so the smoothness v2.4.5 and v2.4.6 bought is kept intact.

### The Reaper settings explain themselves behind a "?" now

On **Tools → Other Settings**, the three Reaper rows printed their entire explanation as text beside
the control, so a one-word dropdown sat next to a full sentence — while the stock rows on the same
page put their help behind a marker you click. The page disagreed with itself halfway down.

The setting's name now carries a small **?**; clicking it discloses the same text in a panel under
the control. The wording is unchanged — this only moves where it renders. It is reachable by
keyboard and announces its state to a screen reader. It deliberately does not use the stock help
popup: that indexes numbered arrays in a shared stock file, which makes every entry added there a
merge conflict waiting for the next upstream drop, and these strings already exist in Reaper's own
dictionaries.

### You can choose which hour the scheduled firmware check runs in

On the **Firmware** page, a time picker appears when **Scheduled Check** is switched on, and saves
with it — there is no second Apply button, and no state where a time is set but the check is off.

There was nothing to expose before this, so it had to be built. The check has always fired at an
hour and minute drawn at random once per boot, landing somewhere between 02:00 and 05:59 and moving
every time the router restarts, with nothing user-visible and no setting behind it. The new setting
pins the **hour**; leaving it on **Automatic** is exactly the old behaviour.

**The minute stays random either way, and that is deliberate rather than an omission.** The check
pulls a manifest we host, so a time users could name to the minute would let a fleet converge on
one — and the default would concentrate hardest of all. Pinning the hour is what the request is
actually about: check overnight, not in the middle of the working day. A junk or out-of-range value
falls back to automatic rather than failing closed, so a bad setting can never stop the check
running.

---

## What's new in v2.4.7 — the save-fix switch says what it is

*A small rung: two things v2.4.6 left half-finished. No behaviour changes at all — one label and
one log line.*

### The "settings will not save" switch now says what it is

On **Tools → Other Settings** it read *"nvram netlink workaround"*. That is accurate about the
symptom and useless for finding it: the switch has existed since the previous rung and has been
**on by default** since the day it was added, but nothing on the page identified it as the socket
bind shim, and nothing said which way it was set out of the box. It was asked for twice as a
missing feature — which is the clearest possible evidence that a setting you cannot recognise is,
in practice, a setting you do not have.

It now reads **"Socket bind shim (nvram netlink)"**, and the description states that it is on by
default. Nothing about the behaviour changed.

### Enabling IPv6 pinholes no longer switches off the UPnP diagnostic

The router records which version of its gateway description it gave each device that asked, and
what that device calls itself. That single line is the most useful evidence there is for working
out why a games console will not open its ports.

There are two UPnP programs, and the router runs one or the other depending on whether IPv6
pinholes are switched on. The logging had only ever been added to one of them — so turning on
pinholes moved you to the program without it. That was exactly the wrong way round: the pinhole
program is the one that describes itself in the newer way consoles misread, so it is both the
configuration most likely to need diagnosing and the one that could not be. Both now log
identically.

---

## What's new in v2.4.6 — consoles can use UPnP again, and mesh nodes stop looping

*The rung is cut and the four siblings are ported. No image exists from it yet;
these notes are written while the reasoning is fresh.*

**Two field reports drive this rung**, and they are unrelated to each other except
that both had been resisting the obvious fixes for a while.

### A games console could not use UPnP

Reported repeatedly against Call of Duty — "Networking failed to start" — and it
survived every restart-UPnP-and-delete-the-leases suggestion, because **the console
was never getting as far as asking for a port.** Two separate causes, both fixed.

**The router advertised a service it does not have.** It answered discovery requests
for the old dial-up-era "PPP connection" service, which it has never implemented. A
console that asked for that one first was told "yes, over here", followed the
pointer, found nothing it recognised, and gave up — before requesting a single port
forward. A dead end during introductions, not a refusal, which is exactly why it
looked so unlike a port-forwarding problem and why clearing leases never helped.

**And the router now introduces itself as the older, more widely understood kind of
gateway again.** A newer description had been adopted to gain two conveniences,
chiefly *"this port is taken, give me any free one"*. But that newer description is
misread by real consoles, and the fix for that had already been to describe
ourselves the old way to every client — which is precisely what withdraws those two
conveniences. The build was paying the entire price and keeping the entire risk. The
router now says one consistent thing about itself, in discovery and in its own
description alike.

**IPv6 pinholes are unaffected.** They can only exist under the newer description, so
turning them on still switches the router to it — one coherent arrangement either
way, chosen by that single setting. The separate "advertise the newer description"
option has been removed: with this change there is nothing left for it to select, and
a setting that cannot take effect is worse than no setting.

**Being straight about what this does and does not prove:** both changes are
correct and both remove real dead ends, but neither has yet been confirmed against
the reporter's console. The router now logs which description it served and to
whom, which is the evidence needed to close the report properly.

### Flashing a mesh node left it showing a blank page

An AiMesh node deliberately restricts its own web interface to a short list of
pages. That is ASUS's design and it is right — a node is configured from the main
router. Reaper's theming redirects each page to its own interface, and the node's
interface is not on that list, so the node bounced the redirect back to where it came
from, which redirected again. Neither side was wrong alone; together they had no
exit. Because the redirect runs before the page draws, what you saw was a blank
window with a cycling address bar rather than anything resembling an error, and the
login page could never be reached. The node's own firmware-update page was caught the
same way, so a node in that state could not be recovered through its own interface.

Reaper's theming now stands aside completely on a node, which leaves the stock
AiMesh node page — what a node is meant to show.

**This is not the first-boot login loop fixed in v2.2.0.** Different cause entirely,
and this one only ever affected mesh nodes.

### Settings that only existed as hidden values now have controls

Three of them, on **Tools → Other Settings**. The **workaround for a Broadcom defect
that can leave settings unable to save until the router is restarted** is the
significant one, and it is now **on by default** — previously it had to be switched
on by hand, and almost nobody knew it was there. Alongside it, the **theme switch**
for anyone who wants the stock interface back without reflashing, and the
**schedule for Warden's threat-feed refresh**.

Two defects in that page were fixed at the same time: the Warden schedule could be
saved and would **never take effect** (the page restarted three services, none of
them Warden or the scheduler), and **every save restarted the web server** and
logged you out, including saves that changed only a connection timeout.

A **"Disable Asusnat tunnel" switch was removed** — the daemon it offered to disable
is not compiled into this firmware and no such program exists in the image, so it was
an offer to turn off something that was never on.

### Smoother graphs, a calmer flashing screen, and a diagnostic bundle that covers more

The **QoS diagnostics and system-information graphs** had the defect the Traffic
Analyzer shed in v2.4.5 — points placed by position in the list rather than by when
they arrived, so each reading shoved the whole trace sideways in one jump. The
temperature graph was the worst in the build. Both now place readings by time and
redraw continuously.

The **firmware flashing screen** no longer displays internal polling detail that had
reached the screen by accident, and no longer offers a Close button *while the router
is being written* — dismissing it cannot stop a flash, and it hands you a
normal-looking page over a router rewriting its own storage. It still appears at once
if something genuinely fails.

The **diagnostic report** now captures the firewall and the dataplane accelerator. A
connectivity report could not be answered from a bundle at all, because neither was
collected. It also **redacts e-mail addresses**, which it previously did not — the
redaction only examined settings whose name implied sensitivity, so an address in a
log line went through untouched — and the finished report is re-scanned and marked
either clean or "review before sharing".

### An About page that can prove what it claims

Reached from a small scythe mark at the **bottom of the menu**, on every page. Not
a menu entry — it costs nothing to anyone who is not looking for it.

It carries the credits this project owes: **RMerlin**, whose Asuswrt-Merlin every
line of Reaper is patched on top of, and the testers and bug reporters who have
shaped more releases than they probably realise. Alongside those, the project
links, the licence position, and a way to contribute for anyone who wants to.

**Above all of it, the page states its own provenance** — the number of patches
applied, the exact upstream commit they were applied to, the date the image was
built, and the three commands that rebuild that image from scratch. Most router
firmware asks to be trusted. This one can be checked, and the page hands you what
you need in order to check it.

Those figures are **written by the build**, not typed into the page. That is the
difference between a claim and a fact: they describe the image actually running,
not whatever was true when the file was last edited. A missing value renders as a
dash rather than a stale number.

---

## What's new in v2.4.5

**Six field reports, and one thing found while fixing them.** Nothing in this rung
changes how the router forwards, filters or shapes traffic — it is display, logging and
language work, plus one long-standing annoyance in the built-in speed test.

### The live graphs move smoothly now

The Traffic Analyzer's live graphs advanced in visible steps. **The update rate was not
the cause,** which is why turning it up would never have fixed it: each point was placed
by its *position in the list* rather than by *when it arrived*, so every new reading shoved
the whole trace sideways by one slot — a jump of just under 1% of the graph width, once per
update and never in between. Even polling as fast as the router can answer, the graph would
still only exist at ten positions a second.

Graphs are now drawn on the display's own refresh, with each reading placed by its arrival
time, so **how often data comes in and how often the picture is drawn are no longer the same
thing** — and a reading arriving slightly late becomes a smooth glide rather than a stutter.

The vertical scale was a second and independent source of jumpiness: recalculated from
scratch on every update, so the moment a peak scrolled off the left edge, *every* point on
screen moved. It now steps between round values and waits before shrinking. Coming back
from a history window no longer draws a long ramp across the gap that never happened.

### The dashboard stops pushing itself off the screen

On some screens the dashboard ran past the right edge and cut off the **Logout** button.
On smaller windows something worse and much quieter happened: **the "new firmware
available" notice disappeared entirely.**

One cause behind both. The row of small status pills across the top cannot wrap, so its
full width set a floor for the whole page; adding the firmware badge to that row pushed the
page wider than the window on screens in a particular band — a 1920 monitor at 110% display
scaling sits squarely in it. Below that band, the dashboard's own rule for dropping pills on
narrow windows counted the update badge as a pill, so on any window narrower than about
1700 pixels the update notice was simply hidden.

The page can now shrink as intended, so the pill row clips instead of pushing, and the
firmware notice has moved out of it into a **full-width banner at the top of the dashboard**
— visible at every window size.

### Your addons appear in the dashboard menu

If you run amtm, Diversion, scMerlin or similar, their menu entries appeared on every page
*except* the one you land on. Every other page is drawn inside the app frame, which builds
its menu from the same file addons add themselves to; the dashboard is the one page with a
menu of its own, and that menu was fixed at build time — it never had the mechanism.

It now reads the same file the rest of the interface does. That file belongs to third-party
software, so everything in it is treated as untrusted: only plain links to pages on the
router itself are accepted, anything else is **dropped rather than cleaned up**, and nothing
from the file is ever executed. If it cannot be read, or does not make sense, the menu stays
exactly as it ships.

### Warden: outbound blocks are now distinguishable, and the breakdown is readable

- **Outbound blocks could not be told apart from inbound ones in the system log.** Both
  directions ended at the same place, so every entry carried the same label — there was no
  way to answer *"is it blocking what my devices are reaching?"* from the log. Outbound now
  has its own label and its own counter, reported separately instead of folded into the
  inbound total.
- **The breakdown of what was blocked was crammed into a card too narrow to hold it.** The
  figures that let you reconcile the big "blocked hits" total — countries, threat feeds,
  manual blocks — sat under that number in a box about 150 pixels wide, wrapping across
  three lines and breaking mid-separator. They now sit on one line directly above the
  country table they explain, styled as readings rather than prose so they are not mistaken
  for the paragraph above them.
- **Those four labels were still in English in all 24 non-English languages.** Unnoticeable
  as small grey text; obvious once given a line of their own. Now translated.

### The speed test: one cause fixed, a second one named

The page tolerates a number of error lines from the speed-test program before it declares a
run failed. That tolerance was only ever reset when a run **finished** — never when one
**started** — so every test in a session inherited whatever the earlier ones had used up.
After enough tests a run began with none left and gave up on the first error line it saw.
Reloading the page cleared it, which is what made it look random rather than progressive.

**Be clear about what this does and does not fix.** It does not change *why* the speed-test
program reports errors, and it is not what fixed the page freezing mid-test — that was the
earlier change from synchronous to asynchronous result polling. It fixes exactly one thing:
later tests in a session failing sooner than earlier ones.

**Named but not fixed here — and it is probably the bigger one.** That same tolerance is
consumed once per *poll*, not once per *error*. The page re-reads the program's output every
200 ms and re-examines the same entry each time, so one error line sitting at the end of a
stalled output burns the allowance at **five per second** — a nominal fifty is gone in about
ten seconds. That fits a test dying mid-run on the *first* attempt of a session far better
than the counter leak does. Changing it alters how a run is bounded rather than resetting a
counter, so it is not being slipped into a rung that is already cut; it is recorded in
[`BACKLOG.md`](BACKLOG.md) with the fix shape and the reason the existing overall timeout
still bounds a genuinely stalled run.

### A few controls were stuck in English

The Drop/Accept/Both options on the firewall's logging selectors, the QoS diagnostics page
title, and two top-bar buttons were written as plain text rather than as translatable
entries, so they ignored the language setting. **Known and not fixed here:** the firewall
page's own vocabulary — 244 entries — has never had a translation pass, so that page reads
in English in the other 24 languages. Translating one option of a selector whose other
options are English would read worse than leaving the set consistent, so it is tracked as
one job rather than done piecemeal.

**Validation:** 439 patches, gapless, full-series replay verified against the pinned base.
The four siblings are ported. Per-item detail in [`CHANGELOG.md`](CHANGELOG.md).

---

## Hot fix — v2.4.4: IPv6 traffic is now counted per device in the Traffic Analyzer

**A field report on an RT-BE88U:** the WAN line showed **978 Mb/s** while the device
actually pulling that download showed **521 kb/s**. The totals were right; the device
list was not. The reporter's own reading was exactly correct.

**The Analyzer counted IPv4 only, per device.** The collector reads the kernel's
connection-tracking table to decide which device each byte belongs to, and it skipped
every IPv6 connection outright. Those bytes still reached the WAN figure and the
per-network figures — which is why the totals always looked right — but they were
credited to **no device at all**. On a router handing out IPv6 that is most of a modern
client's traffic, and it is worst for exactly the devices people notice: a phone pulling
from a service that prefers IPv6 barely registers against a saturated line.

### Why this needed real work rather than a one-line change

For IPv4 the router finds the device by looking the connection's local address up in its
ARP table. IPv6 has no equivalent file, and because IPv6 is not translated the way IPv4
is, **either end of a connection may be the local device** — a subnet test cannot tell
them apart. The collector now asks the kernel directly for its IPv6 neighbour table and
checks both ends against it, keeping only neighbours behind one of the router's own
bridges: a neighbour reached over the internet connection is your ISP's router, not a
device of yours, and giving it a row would be wrong.

Devices are matched on their **hardware address** — the same key the IPv4 side already
uses — so a device using both IPv4 and IPv6 appears as **one row**, not two. The router's
own IPv6 traffic goes to the "Router" row, and the per-network figures pick IPv6 up as
well, so the per-bridge numbers now reconcile with the WAN line too.

*Known edge:* a device with **no** IPv4 traffic at all shows a blank address until the
network map names it. The row still counts correctly — it is keyed on the hardware
address, not on either of the device's addresses.

### Two related corrections in the same release

- **The "By QoS class" chart now says "Upload only".** The hardware QoS engine shapes the
  upload direction only, so that chart can never show a streaming device's *download* —
  a fair source of confusion, since several devices streaming video barely register on
  it. The caveat existed but sat at the end of a FAQ answer; it is now a badge on the
  chart, with the reason on hover.
- **The FAQ answer about where the numbers come from was wrong twice over.** It still
  described the accelerator-table source that v2.3.3 replaced with connection tracking,
  *and* it told users IPv6 was "not yet split per-device" — now the opposite of what the
  router does. Rewritten. The non-English translations of the old text were discarded
  rather than left asserting the reverse of the truth, so that one answer reads in
  English in the other 24 languages until it is retranslated.

**Validation:** built on RT-BE96U, both variants (20 pass / 0 warn / 0 FAIL each), and
both images decomposed to confirm the payload from inside the filesystem rather than from
the build tree. The four siblings are ported and are for CI. Per-item detail in
[`CHANGELOG.md`](CHANGELOG.md).

---

## What's new in v2.4.3

**The v2.4.2 work, audited before it went anywhere.** This rung carries everything in
v2.4.2 — which published no images — plus the remediation of a security audit run
against it, so **nothing here is a fix to code any user has ever installed.**

The audit covered the shell scripts the router generates and runs as root, the lines
spliced into the DNS service's configuration, the JSON the web interface parses, the new
pages, and the traffic daemon's output. It came back **clean** on what would have mattered
most: no command injection into the generated scripts, no directive injection into the DNS
configuration, no cross-site scripting in the new pages, no new listening service, and
correct cross-site request protection on every control that changes a setting.

### Six defects found — all in code v2.4.2 introduced, all fixed

| | Defect | What it did |
|---|---|---|
| 1 | Malformed mesh-client file | Could **crash the web interface** — the wired/wireless check validated the file's shape at two of its three levels, and the web server runs with full privileges. Latent: it first requires the ability to write into the router's temporary directory. |
| 2 | Website-name block rule with many names | Could **stop DNS and DHCP for the whole network.** The code reading the generated DNS line used a smaller buffer than the code writing it, so a long list was cut in half — leaving either a rule that silently never matched, or a broken directive that makes the DNS service refuse to start. Both ends fixed: the writer logs any names it had to omit, the reader refuses a partial line outright. |
| 3 | Warden block breakdown | Could **read as zero with two browser tabs open** — the statistics script used one fixed working file and the web interface runs it every thirty seconds, so two sessions overwrote each other and banked zeros. Exactly the confusion the breakdown was added to solve. |
| 4 | Object limit applied in one place, not its match | Past that limit the router asked the DNS service to fill lists it had never created. |
| 5 | DNS configuration fragment | The one file the firewall engine wrote without setting permissions, so it landed **world-writable**. |
| 6 | Two networks sharing one bridge | The guest IoT network sits on the main bridge, which made the traffic graph label the main network with the **guest network's name**. |

### Hardening

- **The router-self filter could be silently disabled.** It exempts your DNS servers
  automatically and read those addresses straight from the resolver file — where an
  address written with a prefix (`0.0.0.0/0`) is *accepted* by the firewall as "allow
  everything" at the top of the chain, disabling the entire self-filter while every status
  indicator still reported it on. A silent-failure mode rather than a leak.

### Deliberately not fixed here

- **The router's temporary directory is writable by every account, with nothing stopping
  one account deleting another's files** — which is what makes defect 1 reachable at all.
  This is stock ASUS/Merlin behaviour affecting every part of the system, including the
  closed-source components. Recorded with two candidate approaches; it is owed its own
  release and its own hardware pass.

**Validation:** built on RT-BE96U, both variants. The four siblings are ported and are for CI.

Per-version detail is in [`CHANGELOG.md`](CHANGELOG.md); earlier releases are summarized in §3.

---

## 1. What Reaper is

Reaper narrows stock Asuswrt-Merlin to the ASUS RT-BE Series (primary model RT-BE96U,
plus the RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro / GT-BE19000 / ZenWiFi BQ16 /
ZenWiFi BQ16 Pro siblings), **hardens** the
open-source userspace against remote compromise, **removes** cloud-coupled and
AI-branded attack surface, **rebrands** the web UI, and adds a few genuinely-local
router features ASUS never shipped.

**Design goal / threat model:** harden the device so that **only physical access
can compromise it** — eliminate every remotely reachable code-execution, memory-
safety, and injection flaw in the auditable userspace, and cut the cloud/telemetry
surface that a de-cloud build shouldn't have. Closed-source WiFi drivers and
prebuilt ASUS/Broadcom/Trend Micro blobs are explicitly **out of scope** and
documented as residual risk (see §6).

---

## 2. Two build variants — with or without the AI Advisor

Starting with the v1.4 line, Reaper ships as **two images built from the same
source**, differing only by whether the optional AI Advisor (§3) is compiled in:

| Variant | Image | Contains the AI Advisor? |
|---|---|---|
| **Standard** | `RT-BE96U_…_Reaper_v2.3.7_noMCP_nand_squashfs.pkgtb` | **No — never compiled in** |
| **+ AI Advisor** | `RT-BE96U_…_Reaper_v2.3.7_nand_squashfs.pkgtb` | Yes (optional, off by default) |

The Standard image contains **zero** trace of the AI Advisor — no daemon, no page,
no menu entry, no settings, nothing hidden or merely disabled. Both are otherwise
identical. Pick whichever you prefer; the AI Advisor is opt-in even in the variant
that includes it.

> Naming note: the build artifacts are `…_Reaper_v<version>_nand_squashfs.pkgtb`
> (**with** the Advisor) and `…_Reaper_v<version>_noMCP_…` (**without**); the filenames
> above are illustrated with **v2.5.3**. §8 lists the exact filenames and
> their hashes per release.

---

## 3. New since v1.0

### Since v2.3.4 — a firewall of Reaper's own, UPnP consoles can use again, Wi-Fi pages that stop misleading you (v2.3.5 – v2.4.3)

Headlines — per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **v2.4.3 — the v2.4.2 work, audited before it went anywhere.** Six defects found and fixed, all in code v2.4.2 introduced, so none of them is a fix to code any user had installed; see the "What's new in v2.4.3" section above.
- **v2.4.2 — Warden's outbound direction actually blocks, and the firewall pages explain themselves.**
  - **"Outbound" and "both" were blocking nothing.** The whitelist was checked before the outbound rules, and every outgoing connection has one of your own devices as its source — so any whitelist entry covering that device, including the "whitelist your own network" entry this feature's own lockout guidance tells you to keep, skipped the destination checks entirely. Inbound blocking of the same addresses worked perfectly. Destination checks now run first, in a chain of their own, with the loopback / LAN / own-address exemptions the outbound side never had.
  - **Warden can now filter what the router itself sends** (opt-in, off by default) — a compromised router is where a threat feed earns its keep. It cannot lock you out (the web interface and SSH stay reachable from your network), DNS resolvers and time servers are exempted automatically, and every block here is logged whether or not general Warden logging is on. The ceiling: malware with full control of the router can remove these rules, so this is a speed bump and mainly a **detection signal**.
  - **"Total blocked" beside an empty country table is explained rather than fixed.** The total counts every block — manual, feeds and countries — while the table only ever counted countries, and the feed rules are checked first, so the feeds absorb most hits. The total now shows its breakdown.
  - **Every tab of the firewall page explains itself** — what it is for, how it is best used, a worked example you could type in, and a **?** button into the new [firewall guide](FIREWALL-GUIDE.md).
  - **Website-name objects fill themselves from the router's own DNS.** v2.4.1 deferred this on the stated grounds that the DNS service lacks the capability; that was wrong — it has had it all along, and the check had been run against a stock binary from a different model and architecture. The ten-minute timer stays as the floor, since this only sees lookups the router itself answers.
  - Traffic Analyzer per-network rows now carry **name and VLAN** (`Guests (VLAN 52, br54)`) instead of the bare `br54` nobody configures, and **Wi-Fi devices connected through an AiMesh node are no longer listed as Wired** — the router consults the mesh's own client list, so they report the band they are really using.
- **v2.4.1 — a native firewall, UPnP that consoles can talk to again, and mesh nodes you can update from one page.** Folds in the v2.3.8, v2.3.9 and v2.4.0 source rungs — the firewall spanned all three.
  - **UPnP stopped consoles connecting to games** (a PS5 could not reach Call of Duty at all, pinholes on or off) — two faults. v2.3.5 moved every build to describing itself as an **IGD:2** gateway; *discovery* stays backward-compatible but the **description** the client fetches next does not, so a console recognised none of the services, never got a control address, and could not create a mapping. The code already force-downgrades that description for Microsoft clients for exactly this reason; the console simply is not covered by the exception. It is now IGD:1 for everyone (`upnp_igd2_desc=1` restores IGD:2), and because the IGD:1 description omits the IPv6 firewall service entirely, enabling pinholes now implies IGD:2. The router also logs which description each client was served **and what that client called itself** — the fact that was missing when this took a build to diagnose rather than a log line.
  - **An upstream defect carried in the 3006.102.8 base** added an unqualified rule testing every packet crossing the router — outbound included — against every active UPnP mapping, so a mapping on some port rewrote a LAN device's own outgoing connection to a remote server on that port. Reverted.
  - **The native firewall is real, and switched on by choice** (off by default). Rules are written about named objects — a device, a network, a service, a country reusing the list Warden already downloads — across inbound, forwarded and outbound traffic on IPv4 and IPv6, with schedules, rate limits and per-rule logging, **adding** policy on top of the stock firewall rather than replacing it.
  - **You cannot lock yourself out:** every apply starts a countdown and the router restores the previous ruleset by itself unless you confirm, driven by a scheduled task running a pre-written script rather than by the web server, so it still fires if what you just broke is the web interface. A protective set is always applied first, including the IPv6 neighbour-discovery traffic a network stops working without — a rule that killed it would otherwise pass the countdown unnoticed, because the operator's IPv4 session stays up throughout.
  - Per-device internet defaults, source- and schedule-restricted port forwards, a compile preview generated by the same code that would apply it, and text backup/restore round it out. The firewall **Status** page reports posture in five groups instead of 40-odd raw netfilter chains refetched every ten seconds — including the one most people need, **what of yours is reachable from the internet right now** — and the engine's on/off switch reports a **measured** signal (the engine marks itself active as its last act, only when its rules really went on) rather than echoing back the flag just written.
  - Also: **mesh nodes** appear correctly and can be updated from the main router — the page had been filtering itself out of its own node list using a field the router never sends, so **the router listed itself as one of its own nodes**; the setup wizard no longer drops you onto an unthemed stock Wi-Fi page; the dashboard regains the internet switch and USB disk selector the retired Network Map carried; **Devices** exports the client inventory as CSV, JSON or HTML; every dashboard **Security Posture** row links to the page that owns the setting; and during a flash the page behind the header no longer shows through it.
  - **Known and not fixed:** the Professional Wi-Fi page still takes ~15 s on its first load after an upgrade (the mechanism is understood; the fix depends on whether the cost is the page or the driver settling), and the firewall rule tracer is deferred.
- **v2.3.7 — the Wi-Fi pages stop misleading you, mesh nodes show their firmware, and Professional opens quickly.** Five changes, all in the web interface and the small server behind it; nothing touches how traffic is forwarded.
  - **Professional** was asking the router for its wireless settings one at a time — 116 separate questions, none of the page drawable until the last answer arrived — and on a three-radio router 29 of them asked about a fourth radio that does not exist. It now asks once, about the radios the router actually has, and adapts by itself to any model.
  - **Auto Scan now assigns the channel it told you was best.** On 5 GHz it ranked individual narrow channels and then quietly applied the wider block *containing* the winner — so it could report channel 44 as best and set 36. It now measures at the width the radio will really run, takes the channels to sweep from what each radio itself reports rather than a fixed list (so a two-5 GHz-radio router sweeps each correctly and other regions work without a code change), and applies its winner instead of restoring the old channel and waiting for a button. Two consequences, now stated on the page: radar-detection (DFS) channels are deliberately not swept, because each needs a 60-second listening period with the radio off the air — up to ten minutes on some; and applying a channel takes that radio off automatic channel selection until you set its control channel back to Auto.
  - **The firmware page lists your AiMesh nodes** with the firmware each reports and whether it is online, and gives each online node a button that opens that node's own firmware page, where you choose an image and the node flashes itself — the image is never relayed through the main router.
  - **A failed "Search for node" now records why.** Two points discard a discovered node for incomplete information and neither said anything, so the search came back empty with no explanation; both now log the node and exactly what was missing.
  - A **Smart Connect** note claimed 6 GHz is left out by default "on this model", which is true only on some models while the page is shown on all of them; removed.
  - **Built and published on all five models** (2026-08-13, three assets each) through the public clean-room CI pipeline.
- **v2.3.6 — a workaround for a Broadcom bug that can permanently freeze saving settings.** A router can reach a state where saving a setting simply never completes, and the symptom is quiet: the router stays up, SSH and the web interface still respond, traffic still flows — but one process is stuck forever, a CPU core is consumed doing nothing useful, and the setting is never written. It becomes more likely the longer a router has been running.
  - **The cause is in a closed Broadcom library** (`libnvram.so`), found by catching it live on hardware and confirming it instruction-by-instruction in the shipped binary: the library identifies its kernel channel by the process's own ID, and also keeps a record of *"which process am I"* — and those are **the same piece of memory**. Whenever the two disagree it decides the process must have changed and starts over **without closing the channel it already opened**.
  - **Two things make them disagree, and both happen on ordinary routers.** Most background services read a setting before moving themselves into the background, which gives the running copy a new process ID while it inherits the channel opened under the old one — measured on a live router: six abandoned numbers, and four services each holding two channels, twenty-one minutes after a clean boot. Then, because process IDs wrap every 32,768 processes, a new process is eventually handed one of those numbers. *That* is when it retries — and each retry overwrites its own identity record, so a long-running service that keeps saving settings burns all ten slots and then retries a failing operation forever, holding a lock that blocks every further settings operation within that process. The rest of the router carries on regardless, which is much of why this is hard to notice.
  - **Reaper now ships a small shim beside the library** — it does **not** modify it — that asks the kernel to pick a free number after such a failure. This **prevents the freeze, not the abandonment**: the startup case never fails with "address in use", so those channels are still abandoned exactly as before. Fixing the leak itself is Broadcom's to do.
  - **It ships switched off**, since the mechanism applies to every program on the router: `nvram set wlcsm_bindfix=1`, commit and reboot to enable; `0` removes it on the next boot. Each rescue writes a line to the system log naming the process and number, so you can tell whether your router is affected — read it on the **System Log** page or as `/tmp/syslog.log`, not via `logread`, which returns nothing on this platform.
- **v2.3.5 — counters that survive a reboot, UPnP that keeps working, and a first-boot setup you cannot walk past.** Five field reports, all of the same shape: a feature that reported success while doing nothing.
  - **Warden's blocked-hit counts** reset on every reboot and firmware upgrade, and the per-country list never accumulated at all — the totals were only saved by a script that runs *after* the firewall rules are torn down, and the per-country table had no saved copy whatsoever, being read straight from live rules that are deleted and rebuilt whenever anything touches the firewall. That is why the downloaded blocklists survived a reboot while the numbers beside them did not. Both are now banked to flash from every path that would lose them, including a 15-minute checkpoint, and you choose how long they are kept (Never / 24 Hours / 7 Days / 1 Month / 3 Months).
  - **UPnP port mappings** stopped working after a while and nothing said so: any firewall rebuild wipes every mapping, and the router's recovery signal only announced a public-IP change — it re-added nothing, while the service kept telling programs "that port is already forwarded". Consoles losing their NAT type hours after boot, game hosting failing, downloads with no incoming connections: one bug, fixed by genuinely restarting the service so every mapping is reloaded with its remaining lease. UPnP also began presenting itself as an **IGD:2** gateway by default *(reverted to IGD:1 in v2.4.1 — see above)*, and it now **refuses mappings on the router's own** OpenVPN, WireGuard, IPSec, SSH and web-admin ports, closing a path by which a LAN device could quietly take over inbound VPN connections.
  - **DHCP Leases** showed a dash instead of the device name for devices the Devices page names perfectly well — it read from the live network-map rather than from where names are actually stored — and a name or self-reported hostname containing a quote could blank the whole table. Both fixed, which additionally closes a way for a LAN device to run script in an admin's browser by choosing a crafted hostname.
  - **Smart Connect Rules** explains its "- -" columns instead of looking broken. *(Investigating that report also confirmed the page's band mapping is correct — the reporting router simply had 2.4 GHz deliberately excluded.)*
  - **First-boot setup can no longer be skipped, and now actually asks for the Wi-Fi password.** The wizard previously sent you to the dashboard after setting admin credentials, and the dashboard is one of the pages that does not run the Wi-Fi check — so a router could finish setup with new admin credentials and the factory Wi-Fi password still in place — while the wizard itself could be bypassed entirely by typing almost any settings-page address directly. Enforcement now lives in the web server, so every page is covered, and the wizard will not release you until both the administrator credentials and the Wi-Fi password have been changed.

### Since v2.3.1 — the de-cloud finished, the frozen-browser cause found, QoS defaults that match their labels, and traffic accounting that can see offloaded flows (v2.3.2 – v2.3.4)

Headlines — per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **v2.3.4 — the Traffic Manager and Traffic Analyzer pages fit the screen again.** A regression from v2.3.3's own overlay fix: the FAQ panel that slides in from the right is parked just off the edge of the page while closed, and the change that made "please wait" overlays centre on your screen swept that parked panel into the same rule. Its parking then counted as real page width — the page claimed ~460 pixels it did not have, the frame stretched to match, and every panel stretched with it, putting the last column outside the window with no scrollbar to reach it. Only those two pages carry that panel. Fixed, and the content area can now scroll, so a future case pans rather than hiding content.
- **v2.3.3 — no page in the web interface contacts ASUS any more, and two injection paths are closed.** Earlier releases closed the **icon** callbacks; this one closes the remaining **data** surface (FAQ index, DNS-provider list, SDN scenarios, model-name and node-icon tables, timezones, ISP list, IPTV profiles, the Open NAT game database, VPN partner lists, 27 game-artwork URLs), each replaced by the copy already bundled in the firmware — one of them had been retrying ASUS **every five seconds forever** on failure. It is now enforced by the build rather than done once: the packaging gate **fails** if any ASUS-CDN reference reaches the shipped web root in a request-shaped position. Also in this release: the **post-upgrade frozen browser** is explained and fixed (a failed request fires two events, both wired to the same handler, so the flash page's poll chain doubled every round until the tab locked up — v2.3.2's Close button treated the symptom); a **stored XSS** that any device on the LAN could plant through its DHCP hostname and that fired in an administrator's session; the **Data Export** URL/token could inject directives into the download tool's config and write a file anywhere as root; the AI Advisor's **lab** build could return the Wi-Fi passphrase; hardware QoS now ships a **measured classful profile** and stops classifying by **bytes transferred** (which demoted long calls and game sessions into the bulk queue for simply lasting); the **Traffic Analyzer** counts from the kernel's connection table instead of the accelerator's flow list, so fast downloads stop going missing and guest / SDN clients are no longer dropped; **"Please wait" overlays and countdowns centre on your screen** instead of inside the framed page; the **Network Map** is retired and the dashboard takes its navigation slot; the AiMesh node's model name is centred over its MAC; and the Firmware, Data Export and USB/storage strings are translated into all **24** non-English languages, leaving no untranslated Reaper strings.
- **v2.3.2 — QoS finally classifies the way its labels say, and a flash screen you can always escape.** The classful engine's shipped defaults worked against their own labels: unmatched traffic (games included) shared a queue with bulk file transfers, the **DSCP-to-class map was inverted** so a correctly-marked game could never reach the queue named for it, committed minimum rates consumed **100% of the port**, and QoS with empty bandwidth fields armed classification with no shaper at all. All corrected, with the DSCP→WMM stamp made **opt-in**. The firmware page's overlay gained **Close / Esc** and an elapsed-time heartbeat, and the manual upload no longer declares a good image rejected while the router is still verifying it. Four smaller items cleared: the QoS diagnostic read the wrong shaper for the running engine, a VPN-provider path let an apostrophe escape shell quoting, the password check was made constant-time, and the health watchdog rate-limits incident dumps to flash. **First release built and published through the public clean-room CI pipeline** — which also gained the missing step that had left routers reporting "up to date" after a release: the pipeline now refreshes the on-router update manifest itself.

### Since v2.3.0 — a native Firmware page with a working update check and one-click verified install (v2.3.1)

Headlines — per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **v2.3.1 — the Firmware page is now Reaper-native, and the update check finally works.** Administration → Firmware Upgrade is a new Reaper page: installed model / variant / version at a glance, an on-demand **Check** against the Reaper release channel, **inline release notes**, an opt-in **scheduled daily check** (off by default), a **manual upload** with a real progress bar — and a capability the stock page never offered: **one-click download + install** of a published update, with a live download bar and an end-to-end verification chain before anything is flashed (downloads accepted only from the Reaper GitHub release channel; the image must match **this exact model and variant** — a noMCP router refuses an MCP image; the manifest's **SHA-256 and size** must match; the platform's own image check must pass). Under the hood this release also fixes why the update system appeared dead: on AiMesh-config-sync builds (all Reaper models) the stock page's Check silently routed through a closed ASUS helper to **ASUS's servers**, so the Reaper release-channel check (v2.1.6) never ran from the GUI and the dashboard "new firmware" badge never fired; the release-note fetcher also wrote its result where no page read it. Both are fixed on the native page *and* on the stock page, which stays on disk as a fallback. Nothing phones home by default — the scheduled check is opt-in and the only endpoint ever contacted is the Reaper release channel on GitHub. (New firmware-page strings are English in all 25 language packs for now; translation pass planned.)

### Since v2.2.5 — the speed-test freeze fix, a front-end cleanup, and the v2.3.0 feature batch (v2.2.6 – v2.3.0)

Headlines — per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **v2.3.0 — animated header, a standalone health-probe switch, a real "Store only" mode, and one row per device.** The **sign-in / set-password / logout** screens gain an **animated model header** that plays once and freezes on the logo — an **animated PNG** served through the normal image path, so it needs no change to how the login page is served (an earlier `.mp4` attempt never displayed, because a logged-out browser is only served a fixed set of image types on the pre-authentication login page; the dead `.mp4` handler was reverted, leaving that surface unchanged). The per-device **health probe** (round-trip latency / jitter / loss + TCP state) gets a **standalone on/off switch** on Administration → Data Export, **independent of export**, so you can collect and **Preview** the metrics without configuring any external destination (Preview now shows a helpful message instead of empty `{}`). The Long-Term Storage export control now offers **four modes — Off / Store only / Store + Export / Export only** — with the misleading "Off" label fixed ("Off" now genuinely keeps and sends nothing; "Store only" keeps history locally with no external push). A device that could appear **twice** in the metrics / export / Traffic Analyzer — once by MAC, once with its **IP in the MAC field** — is folded to **one row per device** (an unresolved-MAC flow used to seed a phantom IP-keyed entry; it's now merged into the real device and a once-a-second sweep clears any that slipped through). Plus: **Warden's total-blocked count truly persists** across reboots (a boot-time baseline wipe that survived the v2.2.1 fix is closed), the **apply/reboot overlay locks the header + side nav** while a framed page loads, the **update-check log lines are de-Merlin'd**, the **Traffic Analyzer hides its own "Router" self-traffic row**, and the **Roaming Assistant help reads just "0 = off"**. A four-agent **pre-distribution review** found no shipping blockers; its follow-ups were folded in — the Health-probe toggle now **refuses to turn off while an export mode is armed** (which would otherwise freeze the pushed feed), the Storage export note flags that non-off modes enable the probe, and a dead leftover `.mp4` httpd handler was removed. **Built + shipped on all five models, both variants each.**
- **v2.2.7 — internal front-end cleanup (no new features).** One shared device-name resolver (offline devices keep their names on Connections + QoS too, not just the Traffic Analyzer), one decimal-SI byte formatter shared by Traffic + Connections, and unified accent colors across the Reaper pages. A long-standing "spurious leading `<`" review note was verified not-a-bug and closed.
- **v2.2.6 — the Internet Speed Test no longer freezes the browser mid-run.** The live result polling changed from a blocking request repeated five times a second to a non-blocking chained poll, so the page stays responsive through the CPU-heavy download/upload phases and updates smoothly to the finish.

### Since v2.1.9 — connection-health metrics + analytics export, a de-cloud + field-fix batch, and a privacy/polish pass (v2.2.0 – v2.2.5)

v2.2.0, v2.2.1, and **v2.2.5** shipped on **all five models** (both variants); the intermediate v2.2.2 – v2.2.4 rungs were RT-BE96U-only. Headlines — per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **v2.2.0 — first-boot loop fixed for good, Gatekeeper internet-only behind a LAN DNS, USB tools rehomed, de-cloud console cleanup.** The first-boot setup no longer ends in an endlessly reloading login window (the web server re-decides its landing page on every request instead of once at startup, and the wizard exits straight to the dashboard); a power-cycle recovers an already-affected box, no reflash. **Gatekeeper "internet-only"** now works when your DHCP-assigned DNS is a LAN server (AdGuard / Pi-hole) — DNS to that server still resolves while other LAN access and the router's own services stay blocked. The USB disk utilities moved to their own tab. Three de-cloud leftovers were removed: the stock ASUS privacy-policy check (it logged an error on every page), the dashboard client-list's ASUS icon-CDN fetches, and three tooltip fields gained HTML encoding.
- **v2.2.1 — Warden count survives reboots, per-dataset "collecting since", USB scan result stays on screen, dead Security-Update panel gone.** Warden's **total-blocked counter persists across a reboot and a reflash** (banked in persistent storage, not a rule the restart rebuilds). Every enabled Long-Term Storage dataset stamps and shows its own start date. The USB Health Scanner result no longer flashes and vanishes. And the stock cloud **"Security Update"** (Trend Micro signature) panel was removed from the firmware page — Reaper's own GitHub update check is unchanged.
- **v2.2.2 — per-device connection-health metrics + export to an analytics engine.** The traffic collector can now measure, **per device, round-trip latency / jitter / loss** (a batched in-router ping, never one process per device) plus **TCP connection count and state**, alongside the throughput / online state it already tracked. A new **Administration → Data Export** page streams that to **Splunk (HEC), Datadog, Dynatrace, Elastic/Kibana, a generic HTTP/JSON collector, OpenTelemetry, or a TLS syslog target** — or exposes a token-gated **Prometheus** scrape endpoint — with **Test-connection** and **Preview-payload** buttons; the Long-Term Storage page gains **Off / Store+Export / Export-only** modes. Everything is **off by default**, TLS-verify is **on by default**, the API token never appears in the process list or logs, and an optional switch hashes device MACs before they leave. The per-device capacity was raised 64 → 192. Also in this build: the **USB Health Scanner now actually scans ext4** disks and reports a real pass/fail verdict.
- **v2.2.3 — live Traffic Analyzer graph smoothed on large networks.** Fixed a micro-stutter that appeared after the 64 → 192 device-cap bump: the per-connection device lookup on the five-second update was a linear scan; it is now constant-time. Independent of the health probe, so everyone benefits.
- **v2.2.4 — the connection-health probe made light enough to leave running.** The opt-in probe (still **off by default**) could stutter the live graph and dip a speed test once enabled on a busy 100+ device network; the work is now spread across many collector ticks (a bounded slice of the connection table per tick, ≤16 pings per tick), history is staged in RAM and flushed on the hourly save, and a saturated WAN defers a cycle so the probe never competes with a speed test. Default probe interval relaxed 30 → 60 s.
- **v2.2.5 — privacy and polish.** The **Wi-Fi key is masked** on the post-apply reconnect card; **three more ASUS-cloud icon callbacks are removed** (bundled icons used, so viewing those pages no longer tells ASUS which devices/apps you have); the **loading / reboot overlay now covers the whole screen** (the nav and header are no longer clickable mid-apply); **offline devices keep their names** in the Traffic Analyzer 24h / week / month history; and more of the UI is translated (the AI Advisor intro completed and a Warden note translated across all 24 non-English languages, and the Connections "Quick Look" labels localized). A **five-agent pre-release review** of the v2.2.4 + v2.2.5 changes found **no critical / high / medium** defect; the one low — a single self-healing file descriptor held if the opt-in probe is disabled mid-scan — was fixed.

> **Known limitation (GT-BE98, not fixable in Reaper).** Creating a Guest Network Pro network with AP isolation *while a manual WAN VLAN is in use* can stop the 2.5 Gbps-1 LAN port from passing untagged main-LAN traffic (an 802.1Q tag becomes required). Investigated on-metal in depth — the hardware VLAN programming is a closed Broadcom/ASUS component with **no software interface to read or correct it**, so it cannot be fixed in the Reaper firmware (and almost certainly affects stock ASUS the same way). Workarounds: keep Guest Pro off that port, move the device to another LAN port, or tag it VID-52.

### Since v2.1.0 — localization, an upstream carry-forward, feature adds, and field fixes (v2.1.1 – v2.1.9)

The rungs after v2.1.0 are RT-BE96U-first; since v2.1.4 the fleet ships every rung on all five models in parallel (RT-BE96U carried v2.1.3 alone, then the siblings were brought straight to v2.1.4). Headlines — per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **v2.1.1 — localization, defense-in-depth, and UI polish.** The last hardcoded-English error messages on the Devices and AI Advisor pages now localize into all 25 languages. The AI Advisor daemon's secret-redaction is now applied structurally at its single output point (so any future tool is covered), and oversized tool output always returns valid JSON with a truncation marker. Three pages gained extra output escaping (defense-in-depth). The Warden threat/geo block-lists load in one batched operation instead of one process per address. Three pages (Connections, QoS Diagnostics, all-bands Professional) that sat shifted right now fit the frame, and Channel Lock gained the same confirmation Unlock already had.
- **v2.1.2 — Asuswrt-Merlin 3006.102.8 carry-forward.** The upstream fixes Merlin landed between the pinned beta base and the final production release are folded in: **OpenVPN 2.7.5** (the 2.7 line — deprecated server options removed; test any server config), **dropbear 2026.94**, a strongswan build fix, a miniupnpd update, IPv6 prefix-length corrections, and web-UI fixes (incremental client-list redraw, iOS DHCP export). Pure upstream carry-forward; carried commits keep their original authorship. The base stays pinned to 3006.102.8-beta2 — the carry-forward is by cherry-pick, not a base rebase, so the corresponding-source recipe is unchanged.
- **v2.1.3 — Connections "Quick Look", baby-jumbo PPPoE, a stored-XSS fix, and UI polish.** The Connections page now opens on a simple at-a-glance list (device name, local IP, remote IP:port, an internal-vs-external badge, protocol, TCP state), with the live flow explorer retained as "Advanced" (now with a Pause option); a single slider switches modes. The WAN GUI now permits a 1500-byte **RFC 4638 baby-jumbo PPPoE MTU** for full-fibre lines (opt-in; defaults unchanged). A reachable **stored XSS** in the *stock* client list — a device name containing an apostrophe could break out of a single-quoted HTML attribute on a page the admin views — is closed by additionally apostrophe-encoding the name. Plus three touch-ups: the Wireless Professional page no longer prints raw nvram variable names, the AI Advisor intro sentence is completed, and dashboard SSIDs show in real mixed case.
- **v2.1.4 — factory-reset lockout, WireGuard peer-row, OpenVPN label.** A factory-fresh box could get stranded when the stock ASUS "Change router login password" page collided with Reaper's own first-boot credential page (the second attempt failed "Could not apply credentials"); Reaper now routes a default-password box straight to its single first-boot page. The WireGuard client peer list's three-dots edit toggle is centered and no longer clipped. And **OpenVPN now reports 2.7.5** — the 2.7.5 binary had displayed "2.7.4" because a stale generated build file froze the version label; regenerating it corrected the display (behavior was already 2.7.5).
- **v2.1.5 — three field-report fixes.** The **1500-byte PPPoE MTU is settable from the GUI** (the v2.1.3 raise had landed on a WAN page variant that doesn't ship; the shipped page still capped at 1492 and silently clamped a hand-entered 1500). The **first-boot credential page is self-recovering** (a stale or back-navigated copy can no longer reject every input when the password already applied). And **Traffic Analyzer history genuinely survives reboots on both stores** — USB had lost all history every reboot (the collector looked for its database before the stick mounted, then overwrote it); it now waits for the store, restores, never overwrites an unloaded database, and saves every 15 minutes on USB (JFFS stays hourly for flash wear).
- **v2.1.6 — update notifications, real IPv6 on the dashboard, Warden/watchdog fixes.** The router can now **notify you when a Reaper update exists** — opt-in and notify-only: the stock check compares only the shared Merlin base number so it could never see a Reaper release; the new check reads a Reaper-published GitHub manifest, knows your model *and* variant, and lights a crimson dashboard badge (off by default; talks only to the Reaper GitHub tree; never downloads or flashes by itself). The **dashboard shows your real WAN IPv6** — on native/DHCPv6-PD lines the global lands on the LAN bridge and the card had fallen back to the `fe80::` gateway/link-local; it now uses the bridge global, the same source as the stock IPv6 status page. **Warden's total-blocked counter survives firewall restarts** (banked into a running baseline instead of a rule the restart rebuilds), the **health watchdog** no longer flags a phantom `wan-gw` failure behind an ICMP-filtering first hop, the non-functional **"B/G Protection"** control is removed (stock driver force-resets it to Auto), and two menu labels (RU/TR) no longer show raw HTML entities.
- **v2.1.9 — unified device naming, flash-proof Traffic Analyzer history, a USB disk panel, the siblings' PPPoE-1500 catch-up, a WAN-MTU rollback, and a code-audit hardening pass.** Device names now come from **one master list on every page** and renames stick: three defects are fixed (removing an offline client could wipe every custom name after a reboot; a Devices-page rename appended a duplicate record so first-match pages kept the old name; the stock rename popup could roll back names changed elsewhere from its stale snapshot) — existing duplicates self-heal on reboot. **Gatekeeper is name-first** now (self-reported hostname only as fallback) and the **DHCP-leases log gains a unified Device Name column**. **Traffic Analyzer history survives firmware flashes** (phantom-mount guard + late store re-attach), the **Long-Term Storage tab gains a USB disk panel** (info, health scan, format, eject), the **sibling models finally accept PPPoE MTU 1500 in the GUI** (the v2.1.5 fix had shipped only on the RT-BE96U image due to a port-process gap, now closed permanently), and the **WAN-MTU field's 1508 allowance is rolled back to 1280–1500** (it only renders on automatic/static-IP WANs where 1508 is invalid; PPPoE keeps 1500 with the automatic PPPoE-only +8 on the physical interface). Finally, a **full code audit of the Reaper sources** (four parallel reviews + a deterministic cross-model parity check) found **no critical or high-severity defect** and its confirmed fixes were folded in: three self-themed pages no longer receive the stock CSS injection; the QoS-diagnostics page carries the shared anti-forgery token before its diagnostic subprocess; the QoS page pauses polling while hidden; DHCP reservations/pool edits store the canonicalised address; an uninitialised boot-normaliser read is fixed; and delete can no longer drop an over-long neighbouring record. First cut as v2.1.7, respun as v2.1.8 for the WAN-MTU rollback, then v2.1.9 for the audit fixes — neither v2.1.7 nor v2.1.8 was published.

### Since v2.0.0 — de-cloud completion, the Samba 4 file server, secure defaults, live diagnostics, and a pre-release hardening pass (v2.0.1 – v2.1.0)

The rungs from v2.0.1 to **v2.1.0** continued **RT-BE96U only, both variants**. Headlines
— per-version detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **De-cloud completion + the Samba 4 file server working (v2.0.1 – v2.0.2).** The ASUS **AWS-IoT**
  phone-home and **account-binding** surface — quietly re-added by a config generator after the earlier
  phone-home cleanup — is now removed from the build entirely. The **Samba 4** SMB3 file server, which
  shipped in v2.0.0 but never actually started (packaging bugs), now starts on boot and signs you in
  cleanly from a fresh boot, with tidier share names and a proper login prompt.
- **Router-generated Professional page + secure factory defaults (v2.0.3 – v2.0.4).** The all-bands
  Professional page now builds its columns from the router's real radio list (correct on quad-band
  models). Factory-reset defaults are hardened: **WPS is off** and the **UPnP master switch is off**
  out of the box (everything else unneeded was already off or compiled out).
- **Live hardware insight — QoS Diagnostics + a Connections flow explorer (v2.0.5 – v2.0.8).** A new
  **QoS Diagnostics** page shows the hardware traffic manager live (per-queue occupancy, drops,
  estimated delay, scheduler); the **Connections** page became a live per-flow explorer drawn from the
  Runner flow accelerator (hardware-vs-CPU split, DSCP, egress queue, live throughput, true connection
  age). Reliability and dropdown fixes followed, and the Wireless tab was renamed **Wireless Quality**.
- **Full localization of the newest pages.** The Connections, QoS Diagnostics, and all-bands
  Professional pages were tokenized and translated across all 25 languages (localization only).
- **Pre-release code-review hardening (v2.1.0).** A six-agent pre-release audit of every
  Reaper-authored component found **no critical or high-severity issue**; the confirmed items were
  fixed — consistent JSON escaping on several admin-page fields, a single-flighted read of the flow
  accelerator, an anti-forgery token on the Wireless status endpoint, a lock on the Gatekeeper
  enable-time snapshot, and the accelerator health probe made opt-in — and the remainder recorded in
  the backlog. No feature change.

### Since v1.8.0a — audit remediation, Warden hardening, a Devices manager, and a full security re-audit (v1.8.1 – v2.0.0)

The rungs from v1.8.1 to **v2.0.0** shipped **RT-BE96U only, both variants** (the sibling
fan-out reached v1.8.6c then; v1.8.7 → v2.1.0 were later fanned out to all five models). Headlines — per-version
detail is in [`CHANGELOG.md`](CHANGELOG.md):

- **The audit-remediation arc (v1.8.2 – v1.8.6).** A multi-agent adversarial audit of every
  non-blob component produced **73 verified findings** (each checked against the actual source
  before it was called a defect); v1.8.2 closed the three highest-impact (an IPsec profile-name
  root path, a port-forward firewall-rule splice, a bad-pointer free in the web server), v1.8.3–v1.8.5
  worked the latent and low-severity batches, and v1.8.6 was the independent clean-review sign-off
  plus five defense-in-depth tightenings. All catalogued in [`REAPER-FIXES.md`](REAPER-FIXES.md).
- **Reaper Warden grows up (v1.8.7 – v1.8.8).** IPv6 dual-stack (v6 threat/geo sets, chains,
  anti-lockout) and a **Top blocked countries** stats card (v1.8.7); then a field LAN-lockout was
  root-caused and fixed — private/bogon ranges are now filtered out of every ingested feed, the
  anti-lockout chain order is rebuilt, and blocklist persistence across reboot actually works. v1.8.8
  also added **`rwatch`**, an on-by-default health watchdog (5-min WAN/DNS/Warden-canary/accelerator-wedge
  probe with JFFS incident dumps).
- **WireGuard peer-list fixes (v1.8.9).** The per-peer edit/QR/trash controls render correctly again
  and the peer-edit dialog no longer runs off-screen.
- **Device Identity Manager — the new Devices page (v1.9.0 – v1.9.4).** A new **Devices** page (its
  own left-nav section) correlates every device's identity **per MAC** — custom name, DHCP reservation,
  Gatekeeper state, and live presence — into one view with inline rename, a pool-aware reservation
  ("Pin") dialog, an attention card, filter/search, and a 24-hour per-device traffic figure. v1.9.1
  added a **Storage** tab to choose where opt-in long-term history lives (RAM / JFFS / USB), unifying
  the writers behind one control. v1.9.2–v1.9.4 fixed Wi-Fi 7 classification: MLO links are folded into
  one device row, and wired-vs-wireless is now read from the LAN bridge instead of guessed (so 6 GHz /
  MLO stations are no longer mislabeled "Wired").
- **First-boot credential enforcement (v1.9.5).** A factory-fresh box can no longer reach the dashboard
  on default `admin/admin` — both enforcement paths now send it through the forced credential-change step.
- **Dashboard / Warden / SysInfo polish (v1.9.6).** Security Posture now covers Gatekeeper and Warden,
  the Warden country picker became a searchable checklist, USB tiles re-poll after boot, and the
  System Info feature list reflects Reaper's own packages.
- **Traffic Analyzer accuracy (v1.9.7).** By-Network totals now reconcile with the live WAN chart, and
  the router's own locally-terminated traffic (speed test, DNS, firmware checks, latency probe) appears
  under a new **"Router"** row instead of vanishing from every per-device/per-network view.
- **Security-hardening milestone — two full code audits (v2.0.0).** A comprehensive security review of
  inherited ASUS/Merlin open source Reaper ships — with every surfaced issue fixed and no critical or
  high-severity flaw left open. The web UI no longer trusts device-supplied names (hostname / Wi-Fi /
  VPN / USB / mesh names are HTML-encoded at every display point — dashboard and network-map client
  lists, the shared client picker, OpenVPN/WireGuard status, AiMesh topology, USB storage); a malicious
  USB volume label can no longer inject a root command at auto-mount; the on-device stats database and
  the VPN-profile page are hardened against injection and buffer overflow; the Diagnostics and Warden
  live-status tools now require the interface's anti-forgery token; the internal TLS helper verifies the
  server certificate against the shipped trust store instead of connecting blindly; and threat-blocking
  flushes the hardware flow cache so a newly blocked address drops immediately. The base firmware is
  unchanged — this release is correctness and safety, not features. Known limitations are stated plainly
  (§6): the bundled Samba is on an EOL branch (no reachable exploit found; a maintained-branch plan is
  tracked), and the AiMesh config-sync / network-discovery services ship as closed vendor binaries that
  could not be source-audited. Full finding-by-finding status is in the audit reports.

### Reaper Warden, a security-hardening pass, and a Samba CVE backport (v1.8.0a)
- **Reaper Warden — optional threat-feed / geo / manual-IP firewall.** A new **Warden** page adds a
  **default-OFF** blocking layer built on the kernel's `ipset` engine: auto-pull known
  malware/botnet/attacker IP lists (FireHOL, Feodo, Spamhaus DROP, DShield) on a schedule, block or
  allow whole countries by CIDR, and take your own manual block/allow lists. It has a strict
  **anti-lockout** design (your LAN, established connections, and an explicit allow-list always pass
  before any drop), fetches feeds over the router's own HTTPS with a JFFS cache that survives reboot,
  and **re-arms automatically** after a firewall restart or cold boot. Optional drop-logging for
  auditing. Off until you enable it.
- **Verified security-hardening pass.** A methodical audit found and closed a set of latent issues in
  the Reaper-owned and adjacent code (format-string, shell-injection guards on VPN Fusion / WireGuard
  / Wi-Fi-scan paths, an out-of-bounds path check, an open-redirect guard, and input-sanitizing of the
  generated Gatekeeper firewall script). None were remotely exploitable in normal use; each is now
  closed. Full technical detail in [`REAPER-FIXES.md`](REAPER-FIXES.md).
- **Samba 4.15.13a — backported CVE-2025-9640.** The SMB3 server (Samba 4.15.13, pinned to this
  router's toolchain and no longer receiving upstream updates) gets the **upstream fix for
  CVE-2025-9640** (uninitialized-memory disclosure in `streams_xattr`) backported as defense-in-depth;
  `smbd` now reports `4.15.13-Reaper-a`. Every other Samba advisory since 4.15.13 was audited and
  confirmed not applicable to this file-server-only, AD-DC-free build.

### VPN-page theming + Network-Map polish (v1.7.6 – v1.7.7)
- **VPN Client/Server pages render cleanly.** On **VPN &rsaquo; VPN Client** (PPTP/L2TP) and **VPN
  Server**, the settings panel no longer flashes the original ASUS blue before the Reaper theme
  loads (v1.7.7), and an earlier fault where the cards could stay stuck in stock colors while the
  page churned in the background — which some users read as "always loading" — is fixed (v1.7.6).
  The Internet Speed test (Adaptive QoS) now uses a single page scrollbar.
- **AURA/RGB lighting control.** On the RGB-capable models, the effect-scheme selector on the
  Network Map router panel no longer shows a stray horizontal scrollbar (v1.7.7). *(The RT-BE96U has
  no AURA hardware; this applies to the RGB-capable siblings.)*

### Gatekeeper — default-deny device access control (v1.7.0, hardened v1.7.3)
- **A new, fully-local device gate.** Gatekeeper lets you approve or block devices on your network:
  the devices the router already knows are grandfathered in when you enable it, anything new lands
  in a **"Pending approval"** list, and blocking is enforced in the firewall. It arms reliably after
  a cold power-cycle and always leaves the HTTPS admin page reachable, so it can never fence the
  administrator out of the control that turns it off. Off by default; entirely on-router, no cloud.

### Security remediation batch + PSIRT class-fix (v1.7.1, v1.7.5)
- **Another audit round (2026-07-21)** closed its findings in v1.7.1, and v1.7.5 class-fixed the last
  `openssl passwd` command-injection sink found while preparing the coordinated-disclosure material
  for **ASUS PSIRT (case 1006563)**. Exhaustive detail in [`REAPER-FIXES.md`](REAPER-FIXES.md).

### Hardening pass + full 24-language UI (v1.6.0)
- **The whole UI is now translated into all 24 non-English languages** it ships (previously the
  Reaper-authored pages fell back to English in every dictionary). Switch language from the
  left-rail selector and the QoS, Traffic Analyzer and AI Advisor pages — help prose included —
  follow, along with the dashboard and the rail clock's localized weekday/month names. Where a
  translated label runs longer than its space it truncates with an ellipsis and reveals the full
  text on hover, so the layout never stretches. *Machine-assisted translation; English stays
  selectable, and native review is recommended before relying on the non-English help text.*
- **Collector efficiency + robustness.** The traffic collector no longer re-reads settings from
  nvram on every 100 ms tick (cached, refreshed once a second), reads the WAN counters without
  reopening their files each tick, resolves each top-talker's MAC once, and throttles the Live
  tables to their real ~1 Hz data rate; every one of its allocations is now failure-checked, and
  the Advisor daemon closes a rare descriptor/child leak. No visible change — the page just costs
  less.
- **Defense-in-depth + fixes.** Input validation on the two spots that write a stored value into a
  session file / firewall command; an **AI Advisor "Save settings"** fix so a rejected save is
  reported instead of silently claimed (and its Refresh button moved next to the title); a
  **Reaper favicon** on the Login/Logout browser tab; and dead-code cleanups.

### Network Diagnostics — optional AI network probes (v1.5.0a)
- **No bundled packet capture.** An earlier internal build carried a `tcpdump`-based Packet
  Capture page; it is **not** shipped (a large legacy dependency for a niche need). Install
  `tcpdump` via Entware on a USB stick if you need capture.
- **AI Advisor diagnostics tier** (AI Advisor variant only): with **per-session, off-by-default**
  consent (a checkbox on the arming card, re-ticked each arm), the read-only Advisor may run
  bounded read-only probes — `ping` / `traceroute` / `DNS lookup` / `netstat` — to localize a
  problem to the **router, client, ISP, or WAN**. Each probe is fixed-argument (no shell),
  one-at-a-time, time-bounded, output-capped, audited to the system log, and target-scoped
  (private addresses that are not on this router's own LAN are refused, so it cannot be used to
  scan the internal network). It still cannot change any setting.

### AI Advisor — optional, read-only, LAN-only (v1.4.x)
An **optional** subsystem (present only in the AI Advisor variant &mdash; the image with no `noMCP` suffix &mdash; and **off by default**
there) that exposes the router as a read-only [Model Context Protocol](https://modelcontextprotocol.io)
server on the LAN. Your **own** AI client, using your **own** API key, connects and
can **read** the router's configuration and traffic to **audit and explain** it —
"is my firewall sane?", "why is my bufferbloat bad?", "what is this device doing?".
It is deliberately fenced to fit the threat model:

- **Read-only.** It exposes curated read tools only; there is no tool that can change
  a setting. The AI recommends; you apply.
- **Off by default and never boot-started.** Nothing listens until you explicitly
  arm it, and it never survives a reboot.
- **LAN-only.** Binds the router's LAN address; never reachable from the internet.
- **Second factor.** Arming needs the admin session **and** an out-of-band **arming
  code** (stored only as a salted hash — the code lives off the router). Optionally,
  a **USB physical key** (v1.4.2): when enrolled, arming also needs the stick, and
  pulling it locks the advisor within ~1 second.
- **Secrets never leave** and **no API key is stored on the router.** Wi-Fi
  passwords, admin credentials, and keys are redacted; the router itself sends
  nothing to any cloud. Network names are shown as your real SSIDs (from the SDN
  profiles), security mode only — never the PSK.
- **Encrypted with the router's own certificate (v1.4.2).** When the router has a web
  (httpd) certificate loaded, the advisor serves **HTTPS using that same certificate**
  — the one your router's web UI uses, **not** a separate cert — and the arming page
  hands you an `https://` URL. If the router has no certificate loaded, it serves plain
  HTTP. (A self-signed router certificate may need to be trusted by your AI client.)

The advisor self-terminates on a session timeout, on disable, or on repeated auth
failure.

### Traffic Analyzer (v1.3.x)
A native, Reaper-themed traffic monitor: **per-device, per-network, and
per-QoS-class** bandwidth with sub-daily history, a 1-second live view with live
top-talkers, an optional monthly-quota warning, and an opt-in WAN latency probe. You
choose where longer-than-a-day history lives (RAM / JFFS / USB). It reads the
Broadcom flow-accelerator's own flow table, so per-device numbers are correct **with
hardware acceleration on**.

### Hardware QoS v3 and v4 (v1.2.8 – v1.2.9)
Extends the Hardware QoS engines with an **aggregate rate cap, per-class guaranteed
minimums, DSCP trust, live per-class counters** (v3), and **per-class weighted
round-robin weights plus an experimental L4S low-latency flag** (v4) — all on a
native Traffic Manager page.

### De-cloud — attack-surface removal (v1.2)
Removed AI-branded and cloud-coupled features to shrink the attack surface, each
dropped with its hooks (closed blobs left unmodified): **Alexa / Google Assistant**,
the **Trend Micro DPI engine** (AiProtection / DPI-based Adaptive QoS / web history),
**AiCloud / WebDAV**, the **AiDisk** cloud-share wizard, the **AAE / AiHome cloud
tunnel**, and the first-boot **QIS EULA / privacy-consent** surface (v1.2.7). The
local Speedtest was restored.

---

## 4. Carried from v1.0

### Hardware QoS — two engines ASUS never shipped
`qos_type=10` runs hardware rate-shaping + PI2 AQM in the Broadcom Runner **with the
flow accelerator left on** (solving the stock accelerator-OR-software-QoS either/or);
`qos_type=11` **Classful** adds per-class priority queues. Both validated on live
hardware (at a 20 Mbit cap, upload loss 6.5% → 0% and loaded latency 71 ms → 30 ms,
all cores under 2%, acceleration still on). Upload-side; download-side aggregate AQM
is pointed at software CAKE, also compiled in. Two Classful properties to know:
classification is fixed when a connection starts (build rules on IP/MAC, port, or
protocol — not "transferred" ranges), and queues are capped individually with no
aggregate shaper (keep class ceilings summing to ~100% for a strict total limit).

### Reaper UI — full rebrand and redesign
Matte-black + crimson theme across the entire web UI: a live-wired landing
**dashboard** and an app-**shell** that loads stock settings pages unmodified in an
iframe (so all settings behavior is preserved). Applied at **serve time from a single
httpd filter**, with a runtime kill-switch: `nvram set reaper_inject=0; restart_httpd`
returns the pristine stock UI with no reflash.

### Scheduled firmware-availability check — fixed, opt-in, default off
The dead stock "scheduled check for new firmware" setting was fixed and set **default
off**: no scheduled check and no outbound update traffic unless you opt in;
notification only, never auto-upgrade.

### Retained Merlin/base capabilities
OpenVPN, WireGuard, IPsec/strongSwan, CAKE QoS, SNMP, IPv6, USB storage / Samba / FTP
/ media server, AiMesh, SDN/MLO, Smart Connect, VPN Director, DNS Director — all from
the 3006.102.8 base.

---

## 5. Security hardening (headline)

Four audit rounds plus a package-CVE backport, all landed in v1.0 and carried
forward. **The command-injection and buffer-overflow classes are cleared** across the
ASUS/Merlin-authored userspace; ~70+ issues fixed. Every fix is compiled into the
build and catalogued by ID in [`REAPER-FIXES.md`](REAPER-FIXES.md).

- **Rounds 1–3 — stock userspace audit** (httpd, rc, shared, libovpn, libcodb,
  libdisk, and the shipping daemons): 8 Critical, 12 High, 19 Medium, 5 Low plus
  internal IPsec-sink hardening.
- **Round 4 — self-review** of the Reaper-authored changes (UI + Hardware QoS) for
  regressions we introduced.
- **Package CVE backport — avahi 0.8 mDNS DoS** (`CVE-2023-38469/38470/38473`),
  ABI-preserving.
- **Latent buffer hardening** (T1–T4) and a **v1.0 pre-release multi-agent code
  audit** of the Reaper-authored C and web UI (no Critical/High found).
- **New-subsystem posture:** the QoS engines, Traffic Analyzer (`rtrafd`), and AI
  Advisor (`rmcpd`) were built to the same threat model — no new inbound listeners
  except the AI Advisor, which is the one deliberate, LAN-only, off-by-default,
  auth-gated exception (see §3).
- **v2.0.0 comprehensive re-audit.** Ahead of the 2.0.0 milestone, two fresh
  end-to-end audits were run — one over all Reaper-authored code and one over the
  inherited ASUS/Merlin open source Reaper ships — and every finding was fixed with
  no critical or high left open. Highlights: stored-XSS neutralization of
  device-supplied names across all admin display points, a USB volume-label root-
  command-injection fix at auto-mount, injection/overflow hardening of the on-device
  stats DB and the VPN-profile page, CSRF-token enforcement on the Diagnostics/Warden
  live tools, certificate verification on the internal TLS helper, and a
  flow-cache flush so threat blocks take effect immediately. Finding-by-finding status
  is in the audit reports.
- **v2.1.0 pre-release code review.** A six-agent audit of every Reaper-authored component ahead of
  the v2.1.0 build found **no critical or high**; confirmed items were fixed — JSON-escape parity on
  several admin-page fields, a single-flighted read of the flow accelerator, an anti-forgery token on
  the Wireless status endpoint, a lock on the Gatekeeper enable-time snapshot, and the accelerator
  health probe made opt-in — with the remainder tracked in [`BACKLOG.md`](BACKLOG.md).

Because most of the hardened userspace is shared with stock ASUS/Merlin firmware
across Broadcom-HND models, please practice **coordinated disclosure** for
base-firmware findings (see [`../SECURITY.md`](../SECURITY.md)).

---

## 6. Known issues & residual risk — READ BEFORE DEPLOYING

Hardening targets the **ASUS/Merlin-authored userspace**. The items below are **not
fixed** and are tracked in
[`REAPER-FIXES.md` → "Open security items"](REAPER-FIXES.md).

**Must be worked (active):**
- **Inherited components with known advisories.** OpenSSL is no longer one of them: 1.1.1w was
  replaced by OpenSSL 3.5 in v3.1.0 (3.5.10 from v4.1.0). The inherited components that still
  carry unfixed advisories, and what exposes each, are listed in [`SECURITY.md`](../SECURITY.md)
  under *Known limitations*. (zlib and curl are current; avahi is patched;
  **Samba was moved to 4.15.13a** with the CVE-2025-9640 backport, and **net-snmp to
  5.9.4** — both current or CVE-backported, no longer on the frozen-EOL list.) To be
  addressed by ABI-preserving CVE backports or an ASUS-led version bump.
- **IPSec.** The strongSwan runtime (`starter`, `stroke`, `charon`, `swanctl`) was absent from every image
  before v2.5.3; the IPSec server was confirmed working in v2.5.7.

**Cannot fix in this tree (monitor ASUS):**
- The **auth / token / session core** and the web input filter live in closed-source
  blobs (`web_hook.o`, `priv_webapi.o`) that cannot be source-verified; the WiFi
  drivers are likewise closed. This is the dominant residual risk versus the
  physical-access-only goal. Mitigation: keep remote web admin disabled; every
  downstream sink is hardened regardless. Watch for ASUS firmware/blob updates.

**Resolved since v1.0:**
- **AiCloud / WebDAV** (which had high-severity findings in v1.0 and was disabled
  there) is now **removed** as part of the v1.2 de-cloud work — the stack is gone, not
  merely inert. Do not attempt to re-add it.

**Design decisions:** default admin credentials (mitigated by the first-boot banner and setup box,
which stay until the login and the Wi-Fi leave their factory values) and lower-priority latent hardening are listed in `REAPER-FIXES.md`.

---

## 7. Install & recovery

1. Log in to the router web UI → **Administration → Firmware Upgrade**.
2. Upload the **`…_nand_squashfs.pkgtb`** firmware image for your chosen variant (§2).
   **Do not** flash the `…_loader.pkgtb` (that is recovery-only).
3. First non-stock flash may need `nvram set DOWNGRADE_CHECK_PASS=1` over SSH first.
   A factory reset is recommended when coming from much older or another third-party
   firmware; do **not** reload a saved settings backup after a reset.
4. On first boot, complete setup and **set a strong, non-default admin password**
   (this is the mitigation for the default-creds item).
5. **Recovery:** if a flash fails, use **ASUS Firmware Restoration** in rescue mode
   with the firmware image or a stock ASUS image (`_loader.pkgtb` images are not published).

You can return to stock anytime by flashing an official ASUS image.

---

## 8. Build & image verification

Built per model with the BCM4916 userspace toolchain (gcc-10.3, 32-bit ARM) via
`make <target>` (`rt-be96u` / `rt-be86u` / `rt-be88u` / `gt-be98` / `gt-be98_pro` / `gt-be19000` / `bq16` / `bq16_pro`), each
`MAKE_EXIT=0` with "Done! Image 96813GW has been built" and the noMCP staged filesystem
confirmed free of the AI Advisor.

**v2.5.3 flashable-image hashes (SHA-256)** — built and
shipped on all five models (both variants each) through the public clean-room CI pipeline.
*(This section records the v2.5.3 release; newer published releases
carry their own `SHA256SUMS-*.txt` on the [Releases](https://github.com/TheUnboundDeveloper/AM-Reaper/releases) page.)*
They were the values in the update manifest while v2.5.3 was the current release.

| Model | Variant | SHA-256 of `…_nand_squashfs.pkgtb` |
|---|---|---|
| RT-BE96U | + AI Advisor | `63a076499de1368edc47b058889f6cb76ceac87638c25bc2e4f4875d639f091a` |
| RT-BE96U | Standard (`noMCP`) | `e3feae07983c441c17fd93a605cebb797706c6553851e5b49bee3640fb41ae83` |
| RT-BE86U | + AI Advisor | `c2180a89192ae9d6eda49edf46e0b46ccfa90282ff97597e544a88a53bb4c587` |
| RT-BE86U | Standard (`noMCP`) | `d4a19b5d3f370138f05d1d8350159d749e2be6185482d4f58bbad6d74f9168c3` |
| RT-BE88U | + AI Advisor | `995bafc45d828a9bdd6b3c909c7908040f3ed6b764c27a70a889ff5abb591644` |
| RT-BE88U | Standard (`noMCP`) | `701bcca2bdd1294b675b6a2d5101fa07c520c5dc8b71a841eab231831f9bb2b1` |
| GT-BE98 | + AI Advisor | `050e0c928f9037ff5c4f42a49ceccec7240acf021b1d77cddc788d7c42cad4cb` |
| GT-BE98 | Standard (`noMCP`) | `7efb36fe04abe880df4bb5b0d4256ea298da029ba481e262e0c0d51c41d53161` |
| GT-BE98 Pro | + AI Advisor | `d6dbb4c7369242b01ca38549122d7d5f67a4ff00ed0559692e173dc1c9cdff4a` |
| GT-BE98 Pro | Standard (`noMCP`) | `dcbd292ec31501b9cfc26b1b1bbfa627db4db8cb887fdcd3fc75e5d17bde5ed7` |

Each model's `…_loader.pkgtb` recovery image is listed in its own
`SHA256SUMS-<MODEL>-Reaper_v2.5.3.txt` alongside the images under `releases/<Model>/`.

<details>
<summary><strong>Earlier releases — image hashes (v2.1.0 – v2.1.9, v1.7.7)</strong></summary>

**v2.1.9 flashable-image hashes (SHA-256)** — **built + shipped on all five models**
(both variants each, 19-check verify gate) by the parallel per-model fleet, 2026-08-05. The RT-BE96U
image hashes are shown below; each sibling has its own `SHA256SUMS-<MODEL>-Reaper_v2.1.9.txt`
alongside its images under `releases/<Model>/`. (v2.1.7 and v2.1.8 were both built but never
published — v2.1.7 was superseded pre-release by the WAN-MTU rollback → v2.1.8, and v2.1.8 by the
code-audit fixes → v2.1.9.)

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.9…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `690db20470dc68f1b58074fa722f380315c45101299904004442edda97f05bed` |
| `…_nand_squashfs_loader.pkgtb` (+ AI Advisor, recovery) | `0d55cb928bacf51132735c6e56c84285322599aaad009e044b74f8b3f0c09fca` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `134eef123586fee0e9d716b9502c94175652f8580b56e03e147160360f9dbfdd` |
| `…_noMCP_nand_squashfs_loader.pkgtb` (Standard, recovery) | `76adf939d0580ca811dc54fd7c06521facbfdf3dc76d3b5b3ba34204d84e6bff` |

**v2.1.6 flashable-image hashes (SHA-256)** — **built + shipped on all five models**
(both variants each) by the parallel per-model fleet, 2026-08-05. The RT-BE96U image hashes are shown
below; each sibling has its own `SHA256SUMS-<MODEL>-Reaper_v2.1.6.txt` alongside its images under
`releases/<Model>/`.

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.6…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `fd50d77121c70621741048f902ef51075cef127065f7abd0caaa5713a99e316d` |
| `…_nand_squashfs_loader.pkgtb` (+ AI Advisor, recovery) | `044fea003e48232146621bc82bc51fc0d05341f61f6cb66ffcecbfad1a0b1f6b` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `133cd2448bad23f163e0b2723dfd3c4f4222757cd7ca8ac65459117698e220f7` |
| `…_noMCP_nand_squashfs_loader.pkgtb` (Standard, recovery) | `69027c1be3f61ce0308736b2423420e74d67ea714ae11dbf37416ec428bb9c88` |

**v2.1.5 flashable-image hashes (SHA-256)** — **built + shipped on all five models** (both variants
each), the first release produced by the parallel per-model build fleet. Each sibling has its own
`SHA256SUMS-<MODEL>-Reaper_v2.1.5.txt` alongside its images under `releases/<Model>/`.

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.5…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `53f9cf62f05bd1cb041e6f2a96e7d4c445b799f633ba5bb56b5f14118343388e` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `78d162bcd11fafbf4d2f41a679b424ef19aae1c7d6d9b0401556fb1e72ea31bf` |

**v2.1.4 flashable-image hashes (SHA-256)** — **built + shipped on all five models**
(both variants each). The RT-BE96U four-file set (both variants' `…_nand_squashfs.pkgtb` **and** their
`…_loader.pkgtb` recovery images) is shown below; each sibling has its own
`SHA256SUMS-<MODEL>-Reaper_v2.1.4.txt` on the `reaper-firmware/` ladder (RT-BE86U / RT-BE88U / GT-BE98 /
GT-BE98_PRO).

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.4…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `910bba678e5d27a43196ea339b0b630a1b1d4c1a05163a17e673aefdfb3cb111` |
| `…_nand_squashfs_loader.pkgtb` (+ AI Advisor, recovery) | `e722a78b441b454bf785072c700962614a6582783732c86ca60e462b32194028` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `45cbcd42fd2bd25fed30ecdd00aefa87df7c634313282965227ebd578efd7f70` |
| `…_noMCP_nand_squashfs_loader.pkgtb` (Standard, recovery) | `68e591c6beb666b4e92c961dfbe48277fc69b103a2c54541ef73c4cb494642de` |

**v2.1.3 flashable-image hashes (SHA-256)** — **RT-BE96U only** (RT-BE96U-first rung; the siblings
went straight from v2.1.2 to the v2.1.4 fan-out). `SHA256SUMS-RT-BE96U-Reaper_v2.1.3.txt` on the ladder.

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.3…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `9f8f16f39f2a7e2704dfb3962b2ae388d201a3776ef546eeabaef0e814b29cf5` |
| `…_nand_squashfs_loader.pkgtb` (+ AI Advisor, recovery) | `cd6ccc0d98337c99b493452c816cbe8db546966eaaadf75c70970bf5eb97f303` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `815b8a166114d4d52063102365af5c8581a4079086750867ee6523df17b3661a` |
| `…_noMCP_nand_squashfs_loader.pkgtb` (Standard, recovery) | `1432c0a20d0e61b7210ff7c364fa40c3ddd0c212e7524cbc0e59b842edb4d1ae` |

**v2.1.2 flashable-image hashes (SHA-256)** — **RT-BE96U** (the last rung shipped across the full
five-model fleet before the v2.1.4 fan-out). The four-file set (both variants'
`…_nand_squashfs.pkgtb` **and** their `…_loader.pkgtb` recovery images) is on the `reaper-firmware/`
ladder as `SHA256SUMS-RT-BE96U-Reaper_v2.1.2.txt`.

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.2…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `eab8bdd393cf435ccfae8f71bb631511bd5594cda0d44b54f0d9bebcf0489419` |
| `…_nand_squashfs_loader.pkgtb` (+ AI Advisor, recovery) | `1d8a734ca297cc2b8aeed3325410630c6e63888959401c47f53423cdac386876` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `88398251688c78cae7d428ba515ce40bfef3594eaeb9f725b9abf94bb2ba1dc0` |
| `…_noMCP_nand_squashfs_loader.pkgtb` (Standard, recovery) | `71fd3c65409c80fff6ed82975182046d374475ed6b6a6526d593c0f86d187397` |

> Source provenance: this image was built from `release/src/router` tree
> `b2c357fa4a340d51a1cd6ef8777693781db92c56`, reproducible from patches `0001`–`0310`
> onto base `a7ebfa133a`. See [`BUILD-PROVENANCE.md`](BUILD-PROVENANCE.md).

**v2.1.0 flashable-image hashes (SHA-256)** — the **four siblings** (RT-BE86U / RT-BE88U / GT-BE98 /
GT-BE98 Pro) remain at v2.1.0, and RT-BE96U's v2.1.0 set is retained below for reference. Each model's
four-file set (both variants' `…_nand_squashfs.pkgtb` **and** their `…_loader.pkgtb` recovery images)
has its own `SHA256SUMS-<MODEL>-Reaper_v2.1.0.txt` on the `reaper-firmware/` ladder; the **RT-BE96U**
set is tabulated below. *(The primary model builds as the **RT-BE96U**; this document refers to it
generically as "RT-BE96U" elsewhere.)*

| Image (`RT-BE96U_3006_102.8_Reaper_v2.1.0…`) | SHA-256 |
|---|---|
| `…_nand_squashfs.pkgtb` (+ AI Advisor) | `a87d38538b3e2f907a0023a7f663f042d5e3ef088752336f63e461d22f2ea736` |
| `…_nand_squashfs_loader.pkgtb` (+ AI Advisor, recovery) | `37314dfc73515f94e1f5dff8c7778d2d0ce2bbf611efea471016ec4e8f1322ba` |
| `…_noMCP_nand_squashfs.pkgtb` (Standard) | `6b7eee81ca382e38db52307e1cbd1b692c93980c6223572402ad172791d084ea` |
| `…_noMCP_nand_squashfs_loader.pkgtb` (Standard, recovery) | `399b841499807952f2d88789d3663e4cb05a221882f6e3f4ef10c501534d62b4` |

The **v1.7.7** table below remains the last full five-model, both-variant fan-out for reference.

**v1.7.7 flashable-image hashes (SHA-256)** — the `…_nand_squashfs.pkgtb` you flash. The full
20-file set (both variants + the `…_loader.pkgtb` recovery images) is in `SHA256SUMS-v1.7.7.txt`
on the `reaper-firmware/` ladder.

| Image (`3006_102.8_Reaper_v1.7.7…`) | SHA-256 |
|---|---|
| `RT-BE96U_…_nand_squashfs.pkgtb` (+ AI Advisor) | `eb0391c9da30f82ca03a13ee6fdcc56f888f62fe68824430b65bb8314d61f76e` |
| `RT-BE96U_…_noMCP_nand_squashfs.pkgtb` (Standard) | `1338b4e1ed1862b895a2f130dc202f842055d7a9881879a146e49b8630e78ef0` |
| `RT-BE86U_…_nand_squashfs.pkgtb` (+ AI Advisor) | `12b96e1b1535d9b1d3d9733dc418072a85dbfe3e9400842a112e04dc5b74a9ea` |
| `RT-BE86U_…_noMCP_nand_squashfs.pkgtb` (Standard) | `c6dc3094a1a4025c7b40839c9f50d45bad9ba3de52c502eb2b6105b70806da5b` |
| `RT-BE88U_…_nand_squashfs.pkgtb` (+ AI Advisor) | `a5bfeb1621b30da4ae26d8a0910c42dfbac7a0d67ebeb95329df93a2d7df25f0` |
| `RT-BE88U_…_noMCP_nand_squashfs.pkgtb` (Standard) | `3ad3d6bd5ce99d500c5c3908c03df40d564e5cb293734c96704efb51aa6db26f` |
| `GT-BE98_…_nand_squashfs.pkgtb` (+ AI Advisor) | `69823f8c7788051f907a7cca736edbdae7c626477c1fb414f856deba9879c2d0` |
| `GT-BE98_…_noMCP_nand_squashfs.pkgtb` (Standard) | `10a7bcfb811c2cd4fbbeb13d8a3d77f2479dd921a773b1d10c14855d041923b5` |
| `GT-BE98_PRO_…_nand_squashfs.pkgtb` (+ AI Advisor) | `c2ed0f388699bcc5643947a50c5ebd8db7f795f3a333cbdc61a3a70a23759cb8` |
| `GT-BE98_PRO_…_noMCP_nand_squashfs.pkgtb` (Standard) | `c7c216fe7070e704fa30e492d4f493d47b1f4af2efb853f11e91b38f49ab2189` |

> All five models built + shipped 2026-07-24 (both variants, staged-fs verified) on the
> `reaper-firmware/` ladder alongside `SHA256SUMS-v1.7.7.txt` (which also lists the ten
> `…_loader.pkgtb` recovery images).

</details>

### Validation status

| Line | Status |
|---|---|
| **through v1.3.3** | Validated on the physical RT-BE96U: hardening rounds 1–4 + latent T1–T4, the avahi CVE backport, all Hardware QoS engines (v1 global, Classful, v3, v4) end-to-end, the Traffic Analyzer, the de-cloud removals, and the Reaper UI at all page depths. |
| **v1.4.x – v1.5.0a** | The **AI Advisor** — arming, LAN-only bind, token auth, secret redaction, USB third-factor, network-diagnostics tier — metal-validated on the RT-BE96U. |
| **v1.5.x** | Newest fully metal-validated build in the line: **v1.5.6**. |
| **v2.0.0** | Upgrade-path first boot verified on the physical RT-BE96U (clean boot + healthy diagnostics). |
| **v2.1.4 – v2.2.1** | Five-model, both-variant fan-out — all five built + shipped, each passing the staged-image verify gate (17 checks through v2.1.6, **19 from v2.1.7** once the shared-parity and patch-marker checks were added). GT-BE98 Pro was converted to Samba 4 during this line. |
| **v2.2.2 – v2.2.4** | RT-BE96U only. |
| **v2.2.5, v2.2.6, v2.3.0, v2.3.1** | Each built + shipped on all five models, both variants — every build as itself, per-model banner / base / BUILD_NAME verified by the 19-check staged-image gate, noMCP images confirmed Advisor-free. |
| **v2.3.2, v2.3.4, v2.3.7** | Shipped on all five models. |
| **v2.4.1, v2.4.2** | Built on RT-BE96U, both variants, and run on hardware. |
| **v2.4.3** | Built on RT-BE96U, both variants (20 pass / 0 warn / 0 FAIL each). Siblings ported, for CI. |
| **v2.4.4 – v2.4.9** | RT-BE96U builds; **v2.4.9 published full-fleet** (all five models, both variants). |
| **v2.5.0 – v2.5.3** | RT-BE96U builds; **v2.5.3 was the cut published full-fleet on all five models**, folding v2.5.1 / v2.5.2. |
| **v2.5.4 – v2.5.7** | RT-BE96U builds; **v2.5.7 published full-fleet** (QoS priority, IPSec confirmed working, ipset Policy Routing, the audit-remainder batch). |
| **v2.5.8 – v2.7.3** | RT-BE96U builds; **v2.6.0, v2.7.1 and v2.7.3 published full-fleet** (v2.7.3 = Gatekeeper learns AiMesh, the owner's guide everywhere, themed dialogs). Siblings ported per rung. |
| **v2.7.4 – v2.7.6** | RT-BE96U builds (patches 0529–0535), folded into one cut; **v2.7.6 published full-fleet** on the five 96813GW models. |
| **v2.7.7** | RT-BE96U build, both variants; patches 0536–0541, series total 541 (AdGuard removed, the update-check exec-bit fix, the Policy Routing field batch, the completed translation pass). |

---

## 9. Distribution & license

Reaper distributes its **GPL userspace modifications** (source + patches in this
repo) under **GPL v2** — see [`../LICENSE`](../LICENSE) and the Reaper-specific notice
[`../LICENSE.reaper`](../LICENSE.reaper). The image additionally bundles **GPL v3**
components (Samba 4, GNU wget / nano) and **LGPL v2.1** libraries; their full license
texts are in [`../LICENSES/`](../LICENSES/), and the complete corresponding source +
terms (incl. GPL v3 § 6 Installation Information) are in
[`SOURCE-AVAILABILITY.md`](SOURCE-AVAILABILITY.md). The proprietary Broadcom/ASUS/Trend
Micro binary blobs are **not redistributable**, are not published, and are licensed for
genuine ASUS hardware only (`README.proprietary`). Reaper is provided **as-is, with
no warranty**; run it understanding the residual risks in §6.
