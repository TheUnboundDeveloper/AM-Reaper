# RT-BE Series "Reaper" — Changelog

> **Doc status:** current as of **v4.5.1** · 2027-01-01 <!--@stamp-->

High-level history of the Reaper build. One entry per version, big changes only —
the exhaustive security detail is in [`REAPER-FIXES.md`](REAPER-FIXES.md) and the
per-release summary in [`RELEASE-NOTES.md`](RELEASE-NOTES.md).

From v4.0.0 there is one firmware line: every model is built from the same source tree on the Asuswrt-Merlin
3006.102.10 base and its image is named `3006.102.10_Reaper_v<X>`; the GT-BE98, GT-BE19000, ZenWiFi BQ16 and BQ16 Pro
keep the closed objects of their own ASUS GPL release.
From v3.6.0 to v3.9.0 there were two firmware lines with the same Reaper version: `3006.102.10_Reaper_v<X>`
on the Asuswrt-Merlin 3006.102.10 base (ASUS GPL 102_40585) for the RT-BE96U, RT-BE86U, RT-BE88U
and GT-BE98 Pro, and `3006.102.8_Reaper_v<X>` on the 3006.102.8 base for the GT-BE98, GT-BE19000,
ZenWiFi BQ16 and BQ16 Pro; v1.0 - v3.5.0 are the 3006.102.8 line for every model. All are for the
ASUS RT-BE Series (BCM4916 platform).
The RT-BE96U is the primary model; the **RT-BE86U**,
**RT-BE88U**, **GT-BE98**, **GT-BE98 Pro**, from v3.1.4 the **GT-BE19000** and from v3.3.2
the **ZenWiFi BQ16** (BE25000) and from v3.3.4 the **ZenWiFi BQ16 Pro** (BE30000) are built from that tree with a per-model overlay (from per-model branches of their line's tree up to v3.9.0). See `RELEASE-NOTES.md` for each release's summary.

Throughout this document, you will see references to AI and MCP functionality. Reaper is 
distributed in two distinct build variants. The MCP-enabled build includes a custom Model 
Context Protocol implementation that allows authorized AI agents on the local LAN to connect 
to the router, perform basic diagnostics, and provide the user with recommendations for 
improving performance or remediating identified issues. Any firmware image with noMCP in 
its name is compiled without MCP or AI functionality. This is not a disabled feature or 
a runtime setting; the relevant components are excluded from the build entirely.

AiMesh has been retained because no suitable open-source replacement is currently known. 
Replacing AiMesh would also require a compatible replacement implementation on every mesh 
node, not only on the primary router.

---

> **Note — 2026-09-09 08:49 EDT · the patch count reads one higher than `patches/` holds.**
> Since v3.1.0 the count stamped into the build (and shown on the About page) is
> legitimately **one more** than the number of `.patch` files in the published series:
> v3.1.0 stamped 621 against a 620-file series, v3.1.1 stamps 637 against 636. The figure
> is derived from the source tree's commits, and the OpenSSL 3.5 source drop is a real
> commit that is far too large to publish as a patch — it ships as the hash-pinned archive
> `overlays/openssl-3.5-source.tar.gz`, which CI unpacks and commits before applying the
> series, so it produces no `.patch` file. Nothing is missing from either count.
>
> Because two unexplained numbers invite the same question every release, the tooling now
> explains itself rather than leaving it to be re-derived: `build-scripts/patch_count.sh`
> gained an `--exported` mode (the tree count minus commits that ship as `overlays/`
> archives, i.e. exactly what a cut writes), and the build's `provenance-stamp` line spells
> out the arithmetic — `637 patches, version v3.1.1 (636 in the published series + 1
> shipping as an overlays/ archive)`. Note that `patch_count.sh --verify <dir>` compares the
> **tree** count against `patches/`, so on a post-v3.1.0 tree it reports a mismatch by
> design; compare `--exported` instead.

---

## v4.5.1 — Firewall restarts without a gap, six kernel fixes, a stronger IPsec key exchange, safer OpenVPN imports, contrast levels for the interface

Everything in v4.5.0 is included.

**New**

- **Contrast** (Administration › System › Accessibility, `reaper_hcmode`): *Standard*, *Stronger borders* (clearer
  edges, lighter greys, the same colours) or *High contrast mode* (white on black, strong outlines, a visible focus
  frame). It works alone or together with colour-blind mode, on every page, the sign-in page included.
- **System Log, Firewall view:** **Find** searches the whole firewall log on the router, not only the newest 400
  lines on the page. Up to 8 words; with more, the page searches the lines it has and says so.
- **VPN Server, IPsec, 1024-bit key exchange for older clients** (`ipsec_dh_legacy`): a switch for the weak key
  exchange group, with a count of the connections that still needed it. Off on a new setup; on where IPsec was
  already in use, so no client is cut off by the update. The guide shows how to move a Windows client off it.
- **Alerts, keep these devices out of the firewall log** (`rnotify_wo_nolog`, off): the devices left out of the
  Warden alert write no firewall log lines either. Warden blocks and counts them as before.
- **Diagnostics v1.3.69:** Wi-Fi crash dumps of a radio in an MLO network are counted, and so are disconnects after a
  failed group key change.

**Security**

- **Kernel:** six published flaws fixed: an IPv6 fragment behind an extension header could pass the router's own
  firewall (CVE-2026-157642); Packet Too Big messages to the router itself (CVE-2026-146023, the upstream fix beside
  the limit of v4.5.0); the connection helpers' chain of expected connections has a depth limit (CVE-2026-146101);
  two in IPsec state handling (CVE-2026-146117, CVE-2026-146029); a locked path MTU is not used while forwarding
  (CVE-2026-157638).
- **OpenVPN client, profile import** (CVE-2024-0401): lines that would run a program, load code, write a file, or
  send a file of the router to a host the profile names are not imported. The page names what was left out. A line you
  trust can be typed under Custom Configuration; what is typed there is not filtered.
- **IPsec server:** the strongest key exchange group comes first. Before, a 1024-bit group was listed first and a
  client that offered it got it. ML-KEM as an additional key exchange is on by default for the two servers.
- **IPsec server, switched off:** UDP 500 and 4500 on the WAN, and the DNS listener there, close at once. They stayed
  open until the next firewall restart.
- **Gatekeeper, guest DNS, rules engine:** their rules stay in force while the firewall restarts, and while
  Gatekeeper itself restarts or a device is approved or blocked. Before, Gatekeeper's rules were missing for a few
  seconds each time.
- **Gatekeeper:** one run of its rule script at a time; with *allow by default* the waiting page's rule is not put
  back every 30 seconds.
- **curl 8.24.0** (was 8.17.0) and **libxml2 2.13.9** (was 2.10.4).

**Fixes**

- **HaGeZi lists** (Wallguard, Encrypted DNS): GitHub suspended the author's account and the lists answered "not
  found". They come from the author's own mirror now, and from the author's GitLab copy when the mirror fails. On
  v4.5.0 and older they no longer update. A list download gives up after 20 seconds on a server that does not answer.
- **Wallguard:** the servers of the built-in lists in use are never blocked by a list. A server you block under My
  rules stays blocked.
- **Security Review:** one check at a time; two at once could list thousands of empty changes and drop settings from
  the accepted state. No check runs before the router's clock is set; one right after a restart could list every
  watched file as changed.
- **DDNS behind another router:** with *Outside address lookup* off it restarted every 30 seconds. It says once why no
  update is sent, and starts by itself when the lookup is switched on or the WAN address becomes public.
- **ZenWiFi BQ16 and BQ16 Pro, channel picker:** the older picker used since v4.2.0c could stop after a radar
  detection, and its restart moved all four radios to new channels. The picker of the models' own ASUS release is back.
- **ZenWiFi BQ16 and BQ16 Pro, AiMesh:** the smart-haul helper crashed when a node reported no MLO link.
- **Pages:** the client count in the top bar leaves the AiMesh nodes out on every page; the Firewall page's On / Off
  pill is filled on every tab; the Dashboard's Internet switch is green while it is on; dark buttons have a more
  visible edge; the explanation on the Wireless Log is a section of its own.
- **Aura RGB:** the stock light-effect page is no longer in the firmware; the Aura tab does not depend on it. The
  ASUS Router app's own Aura entry may be missing: use the tab.

## v4.5.0 — Gatekeeper limits what an Internet-only device may use of the router, Policy Routing takes IPv6, Warden statistics that last, outside checks behind switches, the ZenWiFi BQ16 test releases folded in

Everything in v4.2.0 is included, and so are the ZenWiFi BQ16 / BQ16 Pro test releases v4.2.0a, v4.2.0b and v4.2.0c.

**New**

- **Gatekeeper, router services** (Gatekeeper): an *Internet only* or *Guest pass* device gets only the basics from
  the router itself: an address (DHCP), name lookups (DNS, and encrypted DNS while the router serves it), ping, IPTV
  channel requests, time while the router's time server is on, mDNS while *mDNS across networks* is on, and the
  sign-in page. USB shares, the media server, SSH, UPnP and everything else are refused. Before, such a device could
  use all of them. **Allow router services** in the device's list gives one device the rest back; the row then shows
  *router services*. A TV that plays from the router's USB disk, or a console that opens its own ports, needs it.
- **Policy Routing, IPv6 of a source rule:** a source rule moved IPv4 only; with IPv6 on, the device's IPv6 traffic
  used the WAN past the tunnel, also with the Killswitch on. Now the IPv6 traffic of an address with a DHCP
  reservation follows the rule, whatever the target, and a rule on the whole main network takes all IPv6 from it.
  Any other address or subnet stays IPv4 only: its row says so, and the log has `reaper_pbr: IPv4 only: ...`. A
  device whose tunnel carries no IPv6 has no IPv6 internet while that client's Killswitch is on.
- **Policy Routing, encrypted DNS:** the router's own encrypted DNS server no longer answers a device whose lookups
  belong to a tunnel's DNS server (a source or MAC rule, or a VPN Director source rule, to an OpenVPN client in
  *Exclusive* mode or a WireGuard client with a DNS server). The device is refused on ports 853 and 443, goes back
  to plain DNS, and that is redirected into the tunnel. Encrypted DNS to an outside provider is not touched.
- **Warden, DNS resolver on the network** (`rwarden_dns_resolver`, empty): the IPv4 address of a resolver on the
  main network that asks name servers itself, such as Unbound behind Pi-hole. Its DNS queries pass the outbound
  country rules, so a name served from a blocked country still resolves. The ban list, the allow list and the
  threat feeds still apply to it.
- **Warden, statistics:** the counts no longer set the firewall's rule counters back to zero every 15 minutes, last
  through a firewall rebuild, and the page shows *Counting since*. A copy goes to flash at most once an hour and
  only when something changed. `iptables -nvL` now shows counts since the last firewall rebuild.
- **Warden, traffic from before its rules:** once per start, a device that opened a connection to a blocked address
  before the rules stood is written to the System Log (`before Warden was in place: ...`), and the connection is
  then closed.
- **Alerts, devices left out of the Warden alert** (Firewall › Alerts): up to 16 devices, by MAC address, that do not
  raise *a device tried to reach a blocked address*. Warden blocks, logs and counts them as before.
- **Alerts, an AiMesh node's address in use while the node is offline:** a High alert; it follows the switch of
  *New AiMesh node joined the mesh*.
- **Other names of this router** (Administration › System, `reaper_host_names`): up to 8 host names of your own
  that the web server does not note as foreign names in the System Log.
- **Clients that sign in as the app** (the AsusRouter integration for Home Assistant, for one): while *Allow the
  app* is on, four read-only data addresses answer again for such a request, from the main network only:
  `ajax_onboarding.asp`, `detect_firmware.asp`, `ajax_openvpn_client_status.xml` and `update.cgi?output=netdev`
  (byte counters only; the stock handler that ran any page hook is not back). With the switch off nothing changes.
- **Diagnostics v1.3.66:** findings for a device that keeps asking for an address, fails the group key change or
  disconnects often; no missing-jump warning for Policy Routing while it is on without any rule; the stuck-process
  re-check samples all candidates together.

**Security**

- **AiMesh, the exemption follows the node:** a node's addresses are exempt from Gatekeeper, the rules engine,
  Policy Routing and the DoT / DoH block only while the mesh service reports the node online, and for 15 minutes
  after its last report. Before, they stayed exempt for as long as the node was in the pairing list, also when it was
  unplugged. An offline node's addresses may still reach the mesh service on the router (port 7788), so the node
  can report again.
- **WireGuard client, DNS address:** a DNS address in the client's settings sent everything the router itself sends
  to that address through the tunnel, with no VPN Director rule set; with the same address as WAN DNS, the router's
  own DNS-over-TLS ran through the VPN. The rule by destination address is gone. A network bound to the client asks
  through the tunnel as before.
- **IPsec server:** the security fixes of strongSwan 6.2.0, taken into the shipped version.
- **USB file sharing:** the Windows service control interface (`svcctl`) is off, and its memory leak is fixed
  (CVE-2026-125632). File sharing does not use it.
- **SQLite:** built without full-text search (FTS5), which nothing in the firmware uses (CVE-2026-152923,
  CVE-2026-154739 to CVE-2026-154742). A script that creates an `fts5` table with the firmware's `sqlite3` gets
  `no such module: fts5`; Entware's own SQLite is not changed.
- **Media Server (FFmpeg 4.4.2):** a crafted MPEG-TS or AVI file no longer crashes or exhausts it (CVE-2026-154756,
  CVE-2026-154746).
- **SSH file copy (scp):** a copied-in file loses its setuid / setgid bits (CVE-2026-151151).
- **IPv6, Packet Too Big messages to the router itself:** one a second after a first 20, in the chain `REAPER_PTB6`
  of the IPv6 mangle table; a flood of them could stall the router (kernel CVE-2026-146023). Messages for the
  devices behind the router are forwarded as before.
- **Saved tokens:** Alerts, the block-list updater and the Let's Encrypt helper never pass a saved token as a
  program argument; `echo`, `printf` and `test` are shell built-ins. curl keeps no record of its command lines on
  flash, and the old record is removed at boot.
- **Web interface certificate:** it is no longer joined with its private half into a file other local accounts can
  read.
- **Web server:** many short stalls from one address before login are counted to the millisecond, and that address
  is refused. On the GT-BE19000, ZenWiFi BQ16 and BQ16 Pro a second signed-in browser is read with the right
  session record layout. A request for a firmware rollback this build does not have is refused.
- **Web pages and updates:** a page's name is taken from the path only; the page shell loads only the frames on
  its list; the firmware note, update check and upgrade downloads have a size limit.
- **Factory-values service:** local connections are served for root only.
- **Full backup:** a restore reads the archive's own headers, refuses a member placed under a link, and replaces
  the whole settings storage, hidden folders such as `.ssh` included.
- **Firewall:** Reaper's address-translation rules (guest DNS, Gatekeeper, rules engine) keep one fixed order,
  whatever event ran last, also when the WAN-down redirect rules load. A firewall or guest rule load that ends
  incomplete is found, retried and logged. A port forward's source address with a leading zero is refused instead
  of read as another address.
- **AiMesh node / access point:** a unit that does not route switches reverse-path filtering on.
- **Password rule:** 10 to 32 printable ASCII characters with a letter, a digit and a symbol, on every page that
  sets the login password and on every model. A password already in use keeps working.
- **Wallguard and Dreadwatch:** an allow entry that names one of about 60 more hosting, storage, tunnel or
  dynamic-DNS services (`s3.amazonaws.com`, `trycloudflare.com`, `ngrok.app`) allows that name only.

**Outside hosts**

- **DDNS, Outside address lookup** (`reaper_realip`, off): stock asked public STUN servers for the router's outside
  address at every Internet connect, with no switch. Off, the router contacts no such server and DDNS publishes
  the WAN interface's address.
- **Connection checks** (WAN page): *Confirm the PPPoE re-dial with a ping* (`reaper_wanbounce_ping`, off) and
  *Check IPv6 internet with a ping* (`reaper_v6probe`, off). Off, the re-dial works from the link's own counters and
  the IPv6 check reads the default IPv6 route; no outside host is contacted.
- **VPN Status:** a tunnel's public address is looked up only on **Refresh**, over HTTPS, at most once a minute
  per client.

**Fixes**

- **DHCP:** an address offer goes to the device itself again. From v3.7.6 every offer was sent as a broadcast, and a
  Wi-Fi device that misses broadcasts could not get an address.
- **Self-monitor on AiMesh nodes:** it no longer starts the channel-fit watcher every 5 minutes on a node, where
  the watcher has no work and stops at once; each start wrote a System Log line.
- **System Log on USB:** no repeated log after a restart, no lines lost when the log rotates.
- **System Log presets:** a copy keeps what the shipped preset knows, patterns that could take for ever on one line
  are refused, and a pattern that stalls the page can be reached again.
- **Mesh channel fit:** a router with two 5 GHz radios (ZenWiFi BQ16, GT-BE98) compares its lower radio with the
  nodes' lower radio. Compared with the upper one, no channel ever fitted and the lower radio got no plan.
- **AP Isolation (Wi-Fi and LAN ports):** up to 256 registered AiMesh node addresses are read (was 64).
- **DHCP Leases:** IPv6 addresses are shown for the network they belong to.
- **Self-monitor:** notices list every change; failed-login records are cleared after an hour; its folder stays
  private.
- **Rule Status:** a port forward that a custom rule limits to an address set is tested from an address in the set.
- **Pages:** the Gatekeeper and Devices rows and the speed test server menu keep their width; password managers no
  longer fill in the setup wizard's boxes; WPS lists the 2.4 GHz radio of a four-radio model; the AiMesh page names
  a link that is down; the QoS *Trust DSCP marking* text names the right class for low-priority (CS1) traffic;
  *Redirect the login page* (Tweaks) says it needs HTTPS with a certificate the browser trusts.
- **Logs:** Samba no longer logs a harmless line about a NULL IP address every five minutes; the AI Advisor and the
  channel monitor name their program once in each line; the SSH host key line says what was done; the web server
  names the port of a request under a foreign host name.
- **Alerts:** held important events are sent and logged; nothing is queued in access-point or node mode; device
  names carry no markup.
- **Tor:** its saved data is copied as plain files only; no wait when Tor is not running.

**Less work in the background**

- The self-monitor and Alerts start far fewer programs each minute; the first block alert comes within five
  minutes. Rule Status skips its five-minute walk while nothing it reads has changed, and walks at least once an hour.
- The Traffic Analyzer runs at a slower pace while no page is open and bounds its work with very many connections;
  the bandwidth floor, puncturing, firewall log and DNS monitors start fewer programs and wake less often.
- The firewall build runs the front-chain script once; the idle-backhaul helper starts only when parking is on; the
  IPv6 name mapper only when IPv6 is on; Warden keeps no IPv6 rules, sets or downloads while IPv6 is off.
- The web server keeps page tags, leases and port status for a few seconds; the Alerts **Test** button answers at
  once. Gatekeeper's self-check does less work at the same pace.

**Models**

- **ZenWiFi BQ16 and BQ16 Pro:** the changes of v4.2.0a to v4.2.0c are part of the shared source now. An MLO network
  for devices keeps a band set without 2.4 GHz, and the Network page offers a 5 + 6 GHz choice; the MLO page has
  **Backhaul bands** and, on the BQ16, a switch for the helper that changes 5 GHz-2 between 80 and 160 MHz
  (`reaper_adtbw`); an AiMesh node keeps its uplink band marked connected. Both models keep the channel picker of
  ASUS GPL 102_39256.
- **RT-BE88U:** the unused stock firmware-rollback feature is off.
- **Release pipeline:** the overlay gate pairs each removed line with its added line and pins the banner images; the
  RT-BE88U and GT-BE98 Pro overlays carry no build output; `overlays/closed-object-drops.tsv` lists the
  closed-object level per model.

## v4.2.0 — System Log levels and presets, open ports and programs in the Security Review, guest isolation repaired by the watchdog, block and mesh alerts

Everything in v4.1.0 is included.

**New**

- **System Log, presets** (System Log › General Log): a row of buttons above the log; each shows one kind of line and
  says whether it is there. Three types: *Filter* (how many lines match), *Watch for* (*Found* with the number of
  lines, or *Clear*) and *Did it run* (*Ran* or *Not seen*). Twelve come with the firmware: crashes, internet
  connection lost, web sign-ins locked out, failed SSH sign-ins, USB drive errors, features the watchdog restarted,
  Security Review changes, router restarts, Wi-Fi disconnections, VPN connections, Warden blocks, and whether the clock
  was set since the router started. *Switch off* hides one, *Copy* makes one of your own from it, and **Save this
  search as a preset** takes what is in Find and Exclude. Up to 24 of your own, kept in `/jffs/reaper/logpresets` and
  carried by the Reaper settings file. A preset looks only while the page is open; Alerts are for being told.
- **Security Review, open ports and programs** (Firewall › Alerts, the Security review card): two more kinds of row.
  *Open port* (`tcp LAN:8443 httpds`: protocol, where it listens, port, program; ports only the router itself can
  reach are left out) and *Program* (a running program outside the firmware's own folders, or one whose file was
  deleted after it started). A new port is listed once it has been open for more than three minutes, in practice at
  the second check, and so is a program on a USB disk or in `/jffs/addons`; any other program, such as one in `/tmp`,
  at the first check that sees it. A port or program that stops is not a change. After the update the ports and
  add-on programs that are there are taken into an accepted baseline once, about 15 minutes after the router started,
  with one log line; a program in `/tmp` or `/var`, or with a deleted file, and a port it opened, are not. An open
  port is not a port reachable from the internet: the firewall decides that. **Ignored** rules with `listen:` and
  `prog:` stop watching one.
- **Security Review, a setting of your own choice:** a watch rule in **Full content** mode with `nvram:` and a
  setting's exact name (`nvram:wl1_closed`) adds that setting; it joins the baseline as it stands, with one log line.
  Only a checksum of the value is stored and shown. At most 32, no `*` or `?`; a setting that holds a password or a
  key is never watched, and the page says so beside the rule. A name the router does not know is listed as *not set*.
- **Security Review, Wi-Fi security mode:** one row per radio (`wifi_wl0` to `wifi_wl3`) lists the mode in force on
  every network switched on for it, for example `wl0=psk2sae wl0.1=psk2`. A network switched to `open` or a weaker
  mode, added, switched on or off, or removed is reported as a change. Only the mode word is read; the passphrase and
  the network name never are. After the update the four rows join an accepted baseline as they stand, with one log
  line.
- **Dashboard, Security Posture:** two more rows (eighteen). **Port forwards**: green *None* or *Limited* (every
  forward names a source), amber *Open* with the number, names and ports of the forwards any internet address can
  use, also while the DMZ is on. It counts the Port Forwarding list, Open NAT's list and the rules engine's forwards,
  each only while it is switched on; UPnP keeps its own row. **VPN servers**: the router's own servers that are on
  (WireGuard, OpenVPN 1 and 2, IPsec, Instant Guard, PPTP), amber *Weak* while PPTP is on.
- **Wallguard, your own sources:** each has the tick the built-in lists have. Unticked, a source keeps its row,
  settings and key, is not downloaded or used, and leaves the profile pickers until it is ticked again. Firmware older
  than this version uses an unticked source as if it were ticked.
- **Network page:** a **VPN** mark beside *Secured* on a network that has its own VPN client, or **VPN Server** on one
  reached through a VPN server (hover for the profile name), as the stock page showed. It says that a VPN is chosen
  for the network, not that it is connected.

**Security**

- **OpenVPN server:** a UDP datagram from an unspecified source address (0.0.0.0, sent to the broadcast address, or
  `::`) stopped the server before any sign-in (CVE-2026-142094). The upstream fix of OpenVPN 2.7.10 is taken; the
  version stays 2.7.9. tls-auth and tls-crypt did not prevent it. Only a host on the same network segment, or a client
  of a TAP server through its tunnel, could send one. The server is off by default.
- **Port forwarding:** a forward whose source field the firewall cannot read (not an IPv4 address, a network, a range
  or a MAC address) was built without a source, so open to every address. It is now left out: the System Log names it
  (`port forward '<name>' dropped: its source ...`, error level), the Security Posture card lists it as *Not in use,
  the source is not understood*, and Rule Status shows a note in its place. The Port Forwarding page does not save
  such a text; it can come from an imported settings file, a script or an older firmware. A forward that worked only
  because it was open to everyone stops: correct or empty its source.
- **Guest isolation:** the self-monitor compares the live guest isolation rules with what the last load left. When
  they are missing or incomplete (a script flushed them, a rule was refused, a load did not finish) and still are at
  the next check, they are loaded again and the *Watchdog critical finding* alert goes out (on at first). At most
  two repairs, 10 minutes apart; after that the log says repairing has stopped. With the default 5-minute check a loss
  is repaired within about 10 minutes.
- **Every Reaper page with a password box:** the password box and the text box before it cannot be filled by a
  browser's password manager until you click in it. The login page is not changed, so a password manager still signs
  you in; to have it fill such a box elsewhere, click in the box first.
- **DNS:** names under `localhost`, `invalid` and `onion` are answered by the router itself and never forwarded:
  `localhost` and every name under it is `127.0.0.1` / `::1`, the other two do not exist. This holds for the main
  network and every network with a DNS server of its own, whatever *Forward local domain queries to upstream DNS*
  says. Lines added for `localhost` to `dnsmasq.conf.add` can stay or go.
- **Web server:** a request addressed to a host name that is none of the router's own (its address, its host name,
  the ASUS router names, the DDNS name) is noted in the System Log once per name per hour: `a request named the host
  "..." from ... - not one of this router's names (noted only, nothing was refused)`. Nothing is refused, and every
  page still needs the login. A later version is to refuse such requests; if the name is one you set up for the
  router yourself, report it to the project.
- **Web server, slow clients:** a request that carries a valid session of the same address (a signed-in page's style
  sheets, fonts and images, which have no login check of their own) no longer counts toward the slow-client limit.

**System Log**

- **Levels:** each Reaper log line is written at the level of what it says: *error* when something you switched on is
  not working and the router did not put it right, *warning* when it is degraded, retried, left out or put right by
  the router itself, *info* for routine counts and progress. A change that took effect follows *Level of the router's
  own messages*, as the firmware's own lines do. *Log only messages more urgent than* set to *info* now drops Reaper's
  routine lines and keeps the rest; set to *notice* it keeps errors and warnings only. The log file does not show a
  line's level; a remote log server receives it with each line.
- **DNS server:** a reload that changes nothing writes one line, `dnsmasq: name servers unchanged (N in use)`, not
  the whole status block again. The full block is written at each start and whenever it changes; every reload still
  happens.
- **AiMesh:** a node that joins the mesh, by cable or Wi-Fi, is logged (`reaper_aimesh: a new AiMesh node joined the
  mesh: <MAC> ...`, warning), and one that has been gone for 10 minutes is logged as having left. The known nodes are
  kept in `/jffs`, so a reboot does not hide a join.
- **New devices with Gatekeeper off:** the self-monitor reads the firmware's own event list and writes
  `rwatch: new device on the network: <name> (<MAC>), by Wi-Fi` (or `cable`), at most five lines per check and then a
  count, in router mode. With Gatekeeper on, Gatekeeper's own line says it, as before.

**Alerts**

- **Three block events:** *Warden stopped the router itself from reaching a blocked address* (High, on at first;
  needs **Also filter the router itself**), *Warden stopped a device from reaching a blocked address* (Normal, off at
  first; needs a Warden direction that includes outbound) and *Dreadwatch blocked a lookup* (Normal, off at first; up
  to 15 minutes late). They are counted: the first block is reported at once, then at most one alert an hour per
  kind, with the number since the last one. With *Detailed messages* on, the alert names the address tried most or
  the device with the most blocks; a Warden alert names the device only with **Log dropped packets** on, and a
  Dreadwatch alert never contains the name that was looked up. The router-itself event is one of the most serious
  events (room and hourly allowance of its own).
- **New AiMesh node joined the mesh** (High, on at first): by cable or Wi-Fi, from the self-monitor's check of the
  AiMesh pairing list. Every Reaper protection trusts a mesh node.
- A router whose Alerts tab was saved before this version keeps its own choice of events: switch the two new events
  that are on at first (the router itself reaching a blocked address, a new AiMesh node) on yourself.
- **New device on the network** also comes with Gatekeeper off, from the firmware's own event list (System Log, above).
- **Password managers:** a browser's password manager took a destination's boxes for a login form and filled them,
  again after each refresh of the tab: **Test** then kept asking for a save, and **Save** stored what the browser put
  in. Each destination now has an **Edit** switch beside its name. While it is off, the section's boxes, its minimum
  severity and its **Generate**, **Find chat ID**, **Clear** and **Clear all** buttons are locked; **Test** and the
  destination's on/off switch never are. The switch is not a setting: it is off each time the tab opens and after
  every Save. **Save** sends only what you typed and what the page filled in itself; a value a password manager put
  in is put back, never saved. On v4.1.0 such a value was saved and sent to the service as its token or password:
  after the update, turn **Edit** on, press **Clear all** in each section you use, enter the values again and Save.
- **Email:** the password box is named *App password / SMTP key*, because most mail services no longer take the
  password you sign in with. The guide lists server, port and where the app password is made for Gmail, iCloud Mail,
  Yahoo Mail, AOL Mail, Fastmail, Zoho Mail and GMX; Outlook.com and Hotmail cannot be used.

**Fixes**

- **Dreadwatch:** while a source of your own was set up, the last name of the never-block list ran into the first
  source's host name, and neither was exempt.
- **Warden:** the address sets of a country no longer selected are removed at once (`rwarden: countries no longer
  selected: N address set(s) removed`), not at the next restart.
- **Traffic Analyzer:** in Top talkers, *This router* marks a connection the router opened itself, with the address it
  used under it. A line under the window buttons says that every window except Live ends now (none starts at
  midnight) and, while no storage is chosen, that the history is in RAM and a restart clears it.
- **AI Advisor:** `get_traffic` says that the Traffic Analyzer is switched off (it answered *unavailable*); the Wi-Fi
  answer gives the hidden flag per network, and a fourth radio on a model that has one.
- **Diagnostics v1.3.64:** the NTP line prints the resolver the router's own lookups use (`system-resolver=`) in place
  of the retired `dns_local_cache` setting, which was always empty; an empty *LAN ports too* value of a guest network
  reads `(empty = 0, Wi-Fi only)`; the log flood count (section 3c) looks for the line syslogd writes today (it always
  read 0).

**Models**

- **GT-BE98, GT-BE98 Pro, GT-BE19000, 2.5G WAN port:** the port's name, `vlan4094`, was cut to `vlan409` in three
  places: the LAN start, the WAN port detection and the WireGuard client's route to its endpoint (with a DHCP or
  static WAN on that port, the route named a port that does not exist). All three keep the full name.

## v4.1.0 — Alerts to your phone or mailbox, post-quantum key exchange, security review fixes, every firewall layer re-applied in one step

Everything in v4.0.0 is included.

**New**

- **Alerts** (Firewall › Alerts): security and change events sent to your phone or mailbox through ntfy, a Telegram
  bot, email or a webhook, each channel with its own minimum severity. Off until you switch it on. Destinations are
  kept in a file only the router's admin account can read, are not passed on command lines, and are kept out of the
  system log and the diagnostics; changing a destination sends a notice to the old one. The Security Review card
  moved to this tab.
- **Aura RGB** (Administration › System) on the GT-BE98, GT-BE98 Pro and GT-BE19000: effect, colour and Night Mode,
  as the stock lighting page sets them. The GT-BE98 gets its lighting build flags back.
- **Wallguard, Dreadwatch:** one of your own sources can be an Allow list (List type on the source form, Deny by
  default).

**Post-quantum**

- **Web interface (HTTPS):** the hybrid key exchange X25519MLKEM768 is offered first (it was pinned to P-256); older
  browsers still connect with the classical groups.
- **IPsec server:** an optional ML-KEM additional key exchange for IKEv2 (a switch on the VPN server page, off by
  default).
- **WireGuard:** a new server starts with the pre-shared key on; both VPN pages say the pre-shared key is the quantum
  protection.
- **Diagnostics** section 14i reports the post-quantum readiness of the router's own services.

**Security**

- **Web interface:** what a device sends about itself (the model name of a device found by an AiMesh search, a
  node's location and model name, client names) is shown as text everywhere, and the IPsec / VPN server log boxes
  are served as plain text. The stock setup wizard no longer starts an AiMesh search by its address. Stock pages
  the image keeps for the ASUS app and the AiMesh flows open only from the router's own pages: a link from another
  site lands on the dashboard. A browser that asks for the stock Network, MLO or speed-test page gets the Reaper
  page (the app, with its opt-in, still gets the stock one).
- **Stock addresses retired:** thirteen addresses left over from the stock web interface that exported or restored
  the router's settings, or changed something, on a signed-in session alone, and that no page uses: `*.CFG`,
  `save_all_profile.cgi`, `backup_cfg_cntrl.cgi`, `upload_cfg_cntrl.cgi`, `upload_config_sync.cgi`,
  `upload_blacklist_config.cgi`, `start_config_sync.cgi`, `uploadIconFile.tar`, `modemlog.txt`, `change_lang.cgi`,
  `change_location.cgi`, `get_ipsec_profile.cgi`, `clean_offline_clientlist.cgi`. The setup wizard's settings
  upload works only on a router that is not set up yet. Reaper's own Backup page (settings export, full backup,
  restore) is unchanged.
- **dnsmasq:** CVE-2026-149676 (with DNSSEC support on), and sixteen later fixes from upstream dnsmasq.
- **dropbear (SSH):** CVE-2026-146431. On a router that has an ECDSA host key, that key is replaced once at the
  first boot of this version: an SSH client warns once that the router's host key changed. The old key is
  deleted, with SSH switched off too. Security Review takes the new key into its baseline by itself, once;
  it is not reported as a change. Any later change to a host key is reported as before.
- **Kernel:** SIP connection tracking reads past a short header (CVE-2026-143265; with SIP passthrough on).
- **net-snmp (SNMP):** CVE-2026-138295, from upstream net-snmp (needs SNMP write access, which the firmware never
  grants).
- **OpenSSL 3.5.10** (was 3.5.9, taken from upstream Asuswrt-Merlin): the fixes of the OpenSSL release of
  2026-12-01, all rated Low. They are in QUIC, DTLS, CMS encryption, AES-GCM-SIV and other parts of the library
  that the firmware's network services do not use.
- **SQLite 3.55.0** (was 3.42.0): the fixes since 3.42, among them fifteen Low-rated ones that need a crafted
  database file, such as a media library on a USB disk. The firmware writes every query itself.
- **Wi-Fi setup page:** the factory login password is no longer written into the page; the new password is compared
  with it by its MD5. The page also loads the MD5 code it needs to send the current login password, which it lacked
  on a router whose login was already changed.
- **Firewall:** each protection layer (Gatekeeper, Warden, the rules engine, guest isolation) is put in front of the
  stock rules in one step, so no layer is missing while another is re-applied; a guest's connection to the router
  is judged on every packet. Warden, the rules engine and the guest networks' redirects are also rebuilt without
  taking their chains away first; Gatekeeper's own rules are still built from empty when Gatekeeper is re-applied.
  Warden's rules are applied under the firewall's lock, like every other layer's, so its start at boot cannot
  overlap the firewall being built. The AiMesh exemption of the main-network layers (rules engine, Gatekeeper,
  Policy Routing, the DoT / DoH block) holds on the main LAN only.
- **Web server:** one slow client can no longer hold the web interface for everyone. An address whose requests hold
  it without signing in is refused for 30 seconds, up to 10 minutes, with one system-log line; an address that
  signed in during the last week is never refused, and that memory is kept when the web server restarts. On the
  LAN each IPv6 device is counted on its own.
- **Login page:** "Redirect the login page to the router domain name" (Tweaks) moves the browser to an https address
  only, and the check that decides it loads nothing that can run.
- **Policy Routing, Exclusive DNS:** a device that a source or MAC rule sends through a VPN client uses that client's
  Exclusive DNS (it used the router's resolver). Its lookups to the router are refused over IPv6 always, and over
  IPv4 while that client's Kill switch is on and its tunnel is down or its DNS rules are being rebuilt - they do not
  go out by the WAN. With the Kill switch off, IPv4 lookups fall back to the router. The rules follow a change of
  the client's DNS setting at once (Accept DNS configuration, or a WireGuard client's DNS server). An OpenVPN client
  whose server sends no DNS server has nothing to send lookups to: its devices use the router's resolver while the
  tunnel is up, and the system log says so.
- **WireGuard:** server and peer keys are made without passing over a command line.

**Alerts**

- **Telegram:** Find chat ID shows a one-time code; send it to your bot and press Find chat ID again. Only the chat
  that sent the code is taken, and its name is shown.
- The most serious events (Security Review, the firewall's automatic revert, the watcher's critical findings, a
  change of the alert settings) have room and an hourly allowance of their own, so a flood of other events cannot
  hold them back. More than five new devices in one sweep are one alert.
- A message that ntfy, Telegram, a webhook or a mail server refuses for good is given up after one more try instead
  of holding the channel for a day. A refused mail sign-in, sender or recipient is a setting to correct: the
  waiting alerts leave once it is fixed.
- Alerts are sent in router mode; in access-point, repeater and AiMesh-node mode nothing is queued.
- **Test** and **Find chat ID** run in the background: the web interface keeps answering while a slow service is
  waited for (up to 30 seconds), and the button stays busy until there is an answer.
- A change of the alert settings made anywhere else than the Alerts tab (a settings import, a restored backup, a
  shell) is announced to the previous destinations, as a change on the tab is.
- A saved secret (token, password, webhook header) must be typed again when the server it is sent to changes. A
  webhook address may not hold `[ ] { }`.
- **ntfy:** on `ntfy.sh` without an access token a topic needs at least 16 characters, because anyone who knows the
  topic can read the alerts; the tab says so under the topic. **Generate** makes 32.
- **Email:** the mail server is greeted with the domain of the From address.
- **New login address:** a device on one of the router's networks counts once, whatever address it uses (its
  changing temporary IPv6 addresses included).
- **The tab:** a Save refusal about one destination is shown in that destination's section, beside its Test button.
  **Clear all** empties a destination when that alert method is removed (nothing changes before Save). Save, Test
  and Find chat ID messages clear after 15 seconds; a destination's *Last error* line stays while it fails. The
  first time alerts are switched on with the Security Review on, a note under Save says the review will list the
  change.

**Fixes**

- **Dual WAN (fail-over):** the Internet card and the header no longer flip to Disconnected while the line is up.
- **Firmware install:** a failed mesh-wide download no longer leaves a unit with its services stopped.
- **AiMesh page:** opening it no longer starts a firmware check on every unit; Check for Update asks the nodes. A
  percent sign in a node's settings is shown once, not twice.
- **Update check:** the offered version names the offered image's own base (it read `3006_102_8` on every model). A
  published version is taken only in the form N.N.N.
- **Firmware update, beta to stable:** a router running the beta of a version is offered the stable release of the
  same version. The check compared numbers only, so it read "up to date" and the stable had to be installed by hand.
  The Firmware page marks an installed beta with the **Beta** label, as the header and the AiMesh page do. A router
  already on such a beta needs one manual install to get this fix.
- **Gatekeeper, Devices:** devices on an AiMesh node (iPhones dozing above all) no longer read Wired; the band comes
  from the node's own report. Gatekeeper's DNS and waiting-room redirects come back right after a firewall restart;
  the rule that keeps the admin page reachable was in each chain twice and is there once.
- **Dashboard:** AiMesh nodes are no longer counted as clients, and the band card says it covers the whole mesh; the
  Security Posture Wi-Fi row reads the networks on the air (name, bands, mode, PMF), not the hidden radio-level one.
- **Wireless Log:** Rx retries no longer read 100% on a quiet link (`-`, with a legend line); AiMesh node cards show
  what the node reports (name, address, MAC, signal).
- **Wireless Log, IPv6 log:** a device on a network with a subnet of its own (Guest Network Pro, IoT, VLAN) shows its
  IPv6 addresses too; they were read from the main network only. The router reads them without starting a program,
  up to 1024 IPv6 neighbours (was 512), once for a page, not once for each radio. Its name is shown as well.
- **DHCP leases:** a device's IPv6 addresses are listed under its IPv4 address, one per line, as on the Wireless Log.
- **Network, Manually Assigned IP list:** each reservation names its device again (the Name you gave it, else its
  Hostname), as the stock list did.
- **Devices, Pin IP:** offered only for devices on the main LAN subnet. A device on a Guest Network Pro network with a
  subnet of its own was offered Pin IP and then refused ("not inside the LAN subnet"), and its IPv6 pin had no effect;
  its address is reserved on the Network page, in that network's own list. Networks that share the main subnet are
  unchanged.
- **MLO page:** after the MLO switch's restart the page returns by itself (the wait screen stayed up).
- **Diagnostics:** no false "guest networks are not isolated" warning when no network is isolated; a process counts
  as stuck in D-state only when it is D in every re-sample.
- **Security Review:** WireGuard server peers (the peer table is hashed, no keys are read), Access Intranet and PSK,
  and Tor are watched; only the firmware's own one-time list entries are adopted without a review.
- **Firewall:** Apply / Keep writes a `reaper-audit:` line naming the lists that changed; Revert, the engine switch
  and the timer do too. Apply refuses (Policy Routing rolls back) when the confirm deadline cannot be written.
- **Firewall, Rule Status:** "LAN host reaches the WAN over IPv6" read Unsuccessful with the encrypted-DNS block
  on (Encrypted DNS tab) while IPv6 worked. The check used a fixed resolver address that the block refuses on
  port 443; it now picks an address no block list holds, as the IPv4 rows do. With a second WAN as the primary
  one, the IPv6 rows are checked on the first WAN, where IPv6 runs.
- **Policy Routing:** its rules are applied once per firewall start, and sooner with QoS off; a WAN start puts back
  the routing rules alone.
- **Intercept NTP client requests** covers every network: a network with a subnet of its own (Guest Network Pro, IoT,
  VLAN) is answered by the router's time server too, not only the main network. A Guest Portal network is left as it
  is. NTP over IPv6 is refused on the way out while the switch is on, so a device falls back to IPv4 and gets the
  router's answer. Needs the firewall on (and the IPv6 firewall while IPv6 is on); otherwise the main network alone
  is covered, as before. Devices still look up their time servers' names: the request is answered by the router, the
  name lookup is not changed.
- **Warden and firewall country lists:** a country's widest address ranges are used again. Since v3.8.9 ranges wider
  than /8 were left out of country lists (the United States list holds six of them). A country list that adds up to
  more than any country holds is not loaded, and a threat feed's IPv6 entries wider than /29 are left out. A
  country list that is left out because it is too wide is not also logged as a failed download.
- **Rules engine, rate limit:** a per-source rate is held to what the firewall accepts: at most 10000/sec, 600000/min
  or 1000000/hour. A higher rate is refused when the rule is saved. A rule saved earlier with a higher rate was never
  loaded by the firewall; it is now left out with a system-log line that names the limit.
- **Watcher:** Gatekeeper's daemon, the firewall log, the Connections names, the traffic daemon, the channel monitor,
  the IPv6 names and AiMesh backhaul parking are started again when they stop with their feature on (at most three
  times an hour, one log line each).
- **Wallguard, Dreadwatch own sources:** a source that changes type (Deny / Allow) or address uses no earlier download
  until its next good one; an entry of an Allow source or an `@@` line that is a public suffix (`co.uk`, `github.io`)
  allows that name only, not every name under it. Your own never-block entries are unchanged.
- **System Info, Capabilities:** also lists Hardware QoS, the rules engine, Policy Routing, Wallguard, Dreadwatch,
  Alerts and Encrypted DNS, and AURA RGB on the models with Aura lighting.
- **System Log, one line for one thing:** a Wi-Fi device leaving is logged once; the DNS server writes its status
  lines (the servers in use, the names it answers itself) once per start and once per reload, and reads the hosts
  file once; rpunctd, rtrafd and rednsd name themselves once per line. With QoS and Policy Routing on, every firewall
  start logged "Error locking /var/lock/firewall.lock" and "Error unlocking -1"; the two lines are gone (the firewall
  asked for its own lock a second time; nothing ran unlocked).
- **System Log:** says when Wi-Fi is switched off (or on) on all radios by the Wi-Fi button or the radio switch
  command, and, once per connection, when the internet does not see the router's WAN address (double NAT,
  carrier-grade NAT or a mobile connection), the usual reason port forwards and the VPN servers cannot be reached.
- **Failover, Router DNS cache:** the help text names both switch positions, in every language.
- **IPv6 device names, Time Machine, the update download:** small input checks.
- **Checks no input can reach today, tightened anyway:** the firewall log daemon, the DHCP lease store, the DNS name
  map, Policy Routing MAC selectors, the USB page's disk buttons, the web server's hook answers, the stock setup
  wizard's network list and the iperf3 server. The Network page reads the router's texts in its messages the way the
  AiMesh page does, in a document where nothing can run.

**Models**

- **GT-BE98, GT-BE98 Pro:** the firmware-upload board-id and downgrade checks are back on, as stock builds them: the
  web upload and the rescue page refuse an image without the unit's board id.
- **RT-BE86U:** 64 MB reserved for driver buffers at boot, as stock 3006.102.39444 (was 48 MB).

**Build and release**

- Every built image is tested against the board-id window of stock firmware's upload check.
- The overlay gate pins closed objects, bootloader files and build flags (`overlays/identity-pins.txt`).
- The cut records the platform tree in the provenance record; the build image is pinned by digest, and the toolchain
  check is an error.
- The maintainer's model branches for the RT-BE86U, RT-BE88U and GT-BE98 Pro are rebuilt from the published inputs
  (the series plus the model's overlay); the published overlays are unchanged apart from the GT-BE98 Pro board-id
  flag.
- The patch gates read a patch the way git applies it: quoted file names, a diff with no `diff --git` line and an
  encoded mail body are refused. One patch reader serves all three gates; a renamed file in an overlay is compared
  by its new name.
- Every archive (the platform archives, the OpenSSL source, the rtl8372 and vendor library archives) is checked file
  by file against its committed list before it is unpacked; the release run checks them all before the builds start.
- Patch check results are kept per patch for the length of a run.
- The cut records, for every model, the source tree CI compiles; CI compares its own and reports a difference (the
  build goes on).
- The provenance check unpacks the OpenSSL source archive when a release's record needs it.
- A release re-published by hand takes only a build of the tagged commit whose build jobs for that model all
  succeeded.
- A version's tags must name the commit that is being released: a run on another commit stops before it tags or
  publishes anything.

## v4.0.0 — one source tree for all eight models; `Dev-Uni` is the beta branch, `Uni-Main` the stable branch

Everything in v3.9.0 is included. This version changes how the firmware is built and published; the one change to
what a router does is for the BQ16 and BQ16 Pro (below).

- **One tree.** The RT-BE96U, RT-BE86U, RT-BE88U, GT-BE98 Pro, GT-BE98, GT-BE19000, ZenWiFi BQ16 and ZenWiFi BQ16 Pro
  are built from the same source, on Asuswrt-Merlin 3006.102.10. Up to v3.9.0 the GT-BE98, GT-BE19000, BQ16 and
  BQ16 Pro were built from a separate 3006.102.8 source; their image names now read `_3006_102.10_`. Each of the four
  keeps the closed vendor parts of its own ASUS GPL release.
- **GT-BE98, GT-BE19000, BQ16, BQ16 Pro: going back.** The v3.9.0 images of the earlier source stay published. To go
  back, flash the v3.9.0 beta (or the v3.8.3 release) for your model from the Releases page. Restore a settings
  backup on the kind of image it was made on: restoring a v4.0.0 backup onto v3.9.0 or older is not verified.
- **BQ16, BQ16 Pro: two closed parts built for pre-link again.** The test builds of this tree gave both models the
  RT-BE96U's copy of the Ethernet onboarding part and of the `nvram` tool, which are built without the ZenWiFi
  pre-link feature these two models use. They now carry their own copies, from their ASUS GPL 102_39442 release. The
  v3.9.0 beta of these models was not affected.
- **Two branches, two channels.** `Dev-Uni` carries development and publishes the betas; `Uni-Main` publishes the
  stable releases. `Dev`, `Dev-102.8` and `main-102.8` are kept read-only as they were at v3.9.0. The update manifest
  stays where every router reads it, so the update check of a router on an earlier version works unchanged.
- **Test (alpha) builds end.** An image stamped `_ALPHA` was a test build of this tree and does not look for
  updates: install v4.0.0 on it by hand once, from the Releases page. From v4.0.0 the update check, the Beta Channel
  switch and the release notes work as on any other image, and the test-build notice is gone from the Firmware page.
- **Help links** on every page open the guide of the stable branch.

## v3.9.0 — WPS off: the router's PIN is accepted on no network; MLO off: no device reads MLO on the AiMesh tab

Everything in v3.8.9 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **WPS off: the router's own WPS PIN is accepted on no network.** With the WPS switch off, the network AiMesh uses to
  add a node still carried WPS and the router's PIN in the generated Wi-Fi configuration, so a WPS PIN exchange from
  outside was answered there (hostapd's limit on wrong tries applied). hostapd now gives that exchange the PIN only
  while the WPS switch is on; with the switch off the attempt is refused before anything is derived from the PIN. The
  push button, adding an AiMesh node and the WPS page's own methods are unchanged.
- **MLO off: no device reads MLO on the AiMesh tab.** With the MLO switch off, a Wi-Fi 7 device could show *MLO* in
  the client list where its band belongs (reported on a GT-BE19000 for its 6 GHz devices). The client list the tab
  reads now carries no MLO mark while MLO is off, and the tab also checks the MLO switch itself. The Devices page and
  the Gatekeeper list were not affected.
- **Guide:** sections 4.25.2 (WPS) and 4.31.1 (AiMesh) are updated.
- **Test line (alpha) only.** The same changes as above on the unify tree, where the GT-BE98, GT-BE19000, BQ16 and
  BQ16 Pro build on ASUS's newer components. Nothing on this line changes beyond the list above; reports from
  testers of these four models are welcome.

## v3.8.9 — Security review fixes: guest isolation without the AiMesh exception, no firewall gap on restart, nine CVE backports

Everything in v3.8.8 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

**Behaviour changes**

- **Firewall rules on a MAC object now cover IPv6 as well.** A MAC object resolves to one `hash:mac` set for both
  address families; before, the IPv6 rule was left out with a log line. A block written that way now also stops the
  device's IPv6 traffic.
- **Backup & Restore: a restore asks for the admin password**, as an export already did. The router checks it on the
  restore request itself; wrong answers count towards the same lock as exports.
- **The root certificate (`cert.crt`) downloads only after sign-in.** The login page no longer offers it; *Export root
  certificate* under Administration › System works as before.
- **Guest networks: no exception for AiMesh node MAC addresses.** Guest isolation let through any packet whose source
  MAC was a node's, so a guest device using a node's MAC reached the router's services. The exception is gone from
  both guest chains, IPv4 and IPv6; the main network keeps its AiMesh exemption. Before each guest DROP a counter and a
  log line (`REAPER-GUEST-NODEMAC:`, at most one a minute) record what the exception used to pass: if guests on a
  network carried by a node lose a service after this update, report it with those lines.

**Firewall and guest networks**

- **Firewall restart: the Reaper layers stay in force while the table is rebuilt.** The live front, guest, Gatekeeper,
  Warden and rules-engine chains are carried into the interim and stock tables as they load; before, they were absent
  for several seconds (Warden about 8 s) on every firewall restart. A file that does not load falls back to the plain
  file, as before.
- **Rules engine: redirects and intercepts return at once after the nat table is rebuilt.** When another service
  replaces the nat table, the live rules script is applied again under the firewall lock as soon as its nat hook is
  found missing.
- **Guest networks: connections the router redirected are limited to what a guest needs**: DNS (53, and Gatekeeper's
  5300) and, outside a portal, the port 80 waiting room when port 80 was the port asked for. Remote access on the WAN
  address cannot be reached from a guest through a redirect.
- **Guest Portal: before sign-in, every form of DNS query gets the stand-in answer**; a query without a question, a
  reply or another opcode is dropped.
- **Warden: a feed whose ranges are too wide for a threat list is refused.** A threat feed covering more than 2^28 IPv4
  addresses (or 2^56 IPv6 /64s) is not loaded and the last good copy stays; the private-range filter also removes
  ranges that overlap those ranges.
- **Firewall log: the collector accepts netlink messages from the kernel only.**

**Web interface and pages**

- **Idle connections can no longer fill the web server.** Connections that send nothing expire on every pass; one
  address holds at most 24 (an IPv6 /64 counts as one address); with the pool full, the oldest connection of the
  biggest holder is closed. At most one log line a minute.
- **AiMesh pages: text a node reports is handled as plain text.** The AiMesh page reads node names through an inert
  parser before formatting them, and the router escapes the node fields of the client list (model names, firmware
  versions) before sending them.
- **The release-note page and the Wireless Log's driver dump are sent as plain text**, after sign-in.
- **DHCP Leases: a lease line whose MAC field is not a MAC address is skipped.**
- **Devices: add-on reservations are read the way dnsmasq reads them**: every MAC of a line, `dhcp-hostsdir` folders,
  a folder named by `dhcp-hostsfile`, and `dhcp-host` lines added to the main configuration (`dnsmasq.conf.add`, for
  example).

**DNS and storage**

- **Encrypted DNS for devices: a malformed query is refused** instead of being passed on with stray bytes, which made
  dnsmasq lose the device it came from.
- **DNS health check: a reply that does not match the probe is ignored** (id, question, reply flag); the check waits its
  whole timeout for the right one.
- **Wallguard and Dreadwatch read dnsmasq's run-time files without following a link**: a link, a FIFO or a file with a
  second hard link is refused, and the size is capped.
- **Time Machine: the disk setting must be one folder name**, checked where it is saved and where it is used; any other
  value starts nothing and logs why.
- **USB: opt-in *No setuid on USB disks*** (Administration › System, USB; `reaper_usb_nosuid`, off by default). On, a
  program on a USB disk cannot gain root rights through its setuid bit; Entware programs that rely on it, such as
  sudo, stop working. In force the next time a disk is mounted.

**Wireless**

- **Wireless Settings: puncturing can always be switched off.** The router holds the minimum width while a puncturing
  setting is stored, whatever the box says; the page now follows the same rule. A row that cannot be used with the
  current settings but holds a stored setting offers that setting and *Disable*; the *Minimum width* box shows on,
  greyed, while puncturing is set; Apply lists a change that a later change locked and asks before sending. The
  puncturing pattern is kept across a bandwidth change, and a changed *Minimum width* box is saved.
- **Wireless Log: dropped frames.** From 0.1 %, a second line in the cell shows the share of frames to a device that the
  router gave up on after every retry failed; a retried frame still arrives, a dropped one does not.
- **Wireless Log: the devices on each AiMesh node**, one card per node after the radios, by band, with name, address,
  RSSI and rates. The node does not send link rate or connected time (*-*); the device count includes these devices.
- **AiMesh page: the router's row is graded by its Internet connection**: green with *Connected* while online, red with
  *Disconnected* when not (green in access point, repeater and media bridge modes). The selected row is outlined in
  grey, so red always means a connection is down.

**CVE backports** (from the 2026-12-01 package check; every fix has a published upstream patch)

- **Kernel:** CVE-2026-139281 (IPv6 conntrack reassembly), CVE-2026-99283 (TCP conntrack state after a RST),
  CVE-2026-99859 (PPP CCP), CVE-2026-99860 (IP fragment reassembly, ported to 4.19) and CVE-2026-100015 (L2TP, ported
  to 4.19).
- **netatalk (Time Machine):** CVE-2026-103933 (extended attributes) and CVE-2026-62320 (DSI frame length). Write data
  is bounded by the negotiated quantum with the request block on top, so full-size Time Machine writes still pass.
- **FFmpeg** CVE-2026-125221 (FLAC parser, used by the media server) and **lldpd** CVE-2026-132049 (LLDP-MED).

**Release pipeline**

- **The patch gates judge the file a patch changes** (the path `git apply` uses), not the name on its first line.
- **The personal-data gate also reads large and binary-looking files** (deny-list entries as bytes, inside gzip / xz
  too).
- **Release job:** tag and run id reach the scripts through the environment; the model part of a tag and a hand-typed
  run id are checked; an image committed in the tagged tree is refused unless the repository allows it.
- **Overlay gate, provenance, build inputs:** the any-content list of the overlay gate is down to `target.mak`;
  `release/src-rt` is compared with the provenance record and the platform tree goes into the evidence; the cached
  toolchain is compared with its commit (a warning for now) and the build tools' versions go into the evidence.
- **Guide:** Wi-Fi settings, Wireless Log, AiMesh, Backup & Restore, firewall rules (MAC objects), Warden, guest
  isolation, System › USB, Settings defaults and add-on reservations are updated.

**Test line (alpha) only**

- **The same changes on the unify tree**, where the GT-BE98, GT-BE19000, BQ16 and BQ16 Pro build on ASUS's newer
  components. Reports from testers of these four models are welcome.
- **ZenWiFi BQ16: closed components from its own ASUS GPL 102_39442** (Wi-Fi drivers, radio firmware, AiMesh and
  router objects), the generation the BQ16 Pro already runs. What the BQ16 kept from its older 102_39256 firmware
  ends with it: the LAN ports are power-cycled at switch start-up as on the other models, the config-upload page is
  served as on the other models, and the image carries the licence files of the 102_39442 stock firmware.

## v3.8.8 — YazDHCP: its DHCP page saves again; reservations it keeps show on the Devices page

Everything in v3.8.7 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Add-ons that replace the DHCP page (YazDHCP): changes are saved again.** The add-on's page is a copy of the stock
  DHCP page and asks a stock AiMesh prompt script before it saves. Reaper had stopped shipping that script, so pressing
  *Apply* stopped before anything was sent. The script and the arrow image of the page's device picker are back.
- **Reservations kept by an add-on show on the Devices page.** YazDHCP moves the manual assignments out of the
  router's own list into its own file for the DHCP server, so every device read as not pinned. Reaper now also reads
  the reservation files the DHCP server is given: such a device shows as pinned, keeps the name given with its
  reservation, and can still be one of the devices a guest network is allowed to reach (Wallguard rules that name it
  find it too). These reservations are changed where they are kept: their *Unpin* button is greyed out, and while an
  add-on's DHCP page is in place *Pin IP* is greyed out as well, with a note above the table that links to the add-on's
  page.
- **Guide:** sections 4.8.2 (pinning an address) and 9.6 (add-on pages) are updated.
- **Test line (alpha) only.** The same changes as above on the unify tree, where the GT-BE98, GT-BE19000, BQ16 and
  BQ16 Pro build on ASUS's newer components. Nothing on this line changes beyond the list above; reports from
  testers of these four models are welcome.

## v3.8.7 — Security fixes from Asuswrt-Merlin 3006.102.10 beta1; DDNS waits for the clock; add-on DHCP pages work

Everything in v3.8.6 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Security fixes from Asuswrt-Merlin 3006.102.10 beta1** (Eric "Merlin" Sauvageau). Kernel CVE-2026-99288;
  Tor 0.4.9.17; OpenVPN 2.7.9 (on the 3006.102.8 line, the OpenVPN fixes of 2.7.9 on its 2.7.7); an updated CA
  certificate bundle. On the UPnP page every field of an IPv6 pinhole is now escaped before it is shown (Reaper had
  escaped the description only; Andrew Fader).
- **Router services no longer crash when two IPv6 DNS servers are set by hand** (RT-BE96U, RT-BE86U, RT-BE88U,
  GT-BE98 Pro; the other four models do not have that code).
- **Web interface no longer stalls in Chrome** on the router's self-signed certificate: an idle secure connection no
  longer holds the web server.
- **Dual WAN load balance:** when one WAN goes down, the VPN Director rules are put back as well, not only the kill
  switch.
- **Settings restore** brings back the SSH settings. The web server no longer crashes on an AiMesh data file that is
  not valid (chrisfu).
- **DDNS waits for the clock.** At boot the update could start before the first time sync, while the router's clock
  still read its factory date; the provider's certificate then looked "not yet valid" and the update went ahead
  anyway. It now starts once the clock is set, and the log says once that it is waiting. Namecheap: correct address
  and full host name (Alex Iordanescu); no endless retry when the host name is empty.
- **Add-ons that replace the DHCP page (YazDHCP).** Such an add-on puts its page in place of the stock DHCP page,
  which Reaper no longer shipped, so the add-on had nothing to replace: no page and no Add-ons entry. The address now
  keeps a one-line stand-in for that purpose; without an add-on it still opens LAN > DHCP Server. The add-on's page
  is listed under **Add-ons** as *DHCP Server*, and LAN > DHCP Server says above *Manually Assigned IP* that an
  add-on's page is in place, with a link to it: the add-on may keep the assignments in its own files.
- **Option 162 log line** says why the offer stays when only a DNS Director rule changed, instead of reporting the
  offer as changed.
- **Traffic Analyzer:** the chart, legend, history and arrows use the same download and upload colours as the tiles,
  also in the colour-blind mode.
- **AiMesh and Network pages:** section headings are larger than the text under them, with a red accent bar.
- **Memory leaks** fixed across the router services (upstream sweep; Prashant and others).
- **Guide:** section 9.6 (add-on pages) is updated.
- **Test line (alpha) only.** The same changes as above on the unify tree, where the GT-BE98, GT-BE19000, BQ16 and
  BQ16 Pro build on ASUS's newer components. Nothing on this line changes beyond the list above; reports from
  testers of these four models are welcome.

## v3.8.6 — Guest portal look restored; add-on pages in the Reaper frame; device pictures back; dialogs fit the screen; ASUS Router app opt-in

Everything in v3.8.5 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Guest portal look restored.** The Network page asked for a portal's saved look by the wrong name, showed the
  built-in look instead, and a save then wrote that over the stored background, title and terms. The saved look loads
  again and a save keeps it; a look that was already overwritten by a save in v3.8.5 has to be set again. The editor
  and the wizard show a live phone preview of the portal page.
- **Add-on pages.** Pages add-ons install (Skynet, scMerlin, YazDHCP's DHCP page and others) showed the stock banner,
  menu and tabs inside the Reaper frame. They now get a sheet that hides those, uses the full width and the Reaper
  colours. Nine removed page values add-ons still read (`cpu_core_num`, `usb_is_exist`, `get_label_mac` and six lists)
  print an empty value instead of nothing, with one log line per value per boot.
- **Network page.** The Wi-Fi key, RADIUS secret and portal passcode are masked, with Show / Hide. The MAC filter
  lists each device as *Name (MAC)* and offers the wireless devices online to pick from. Cards name the kind of
  network and show Secured / Open. Final restyle.
- **Device pictures and types are back.** Devices: an icon per device, and a dialog to upload or remove a picture
  (PNG, JPEG or WebP) and to pick the device type. Pictures set on stock firmware show as they are. The same icons
  are on the dashboard and AiMesh client lists. The old picture upload addresses are closed.
- **AiMesh page.** Final restyle. The backhaul card shows **Maximum**, the rate the link has negotiated (the Ethernet
  port speed, or the Wi-Fi link rate each way), and Current / Average / Maximum are each on their own line.
- **Dialogs fit the screen.** A dialog taller than the window no longer hangs off it with its buttons out of reach:
  it stays in place and the page scrollbar or mouse wheel reaches the rest. No dialog has a scrollbar of its own
  except a long MAC filter list. The Devices picture dialog uses the window width.
- **Quieter page frame.** The band around a page's sections is neutral with a thin accent line, on every page.
- **ASUS Router app: opt-in.** Administration > System > Login and access > **Allow the app (home network only)**,
  off by default. With it on, a request from the app on the main network skips the cross-site, Referer, page-token
  and POST-only checks; signing in is still required, and it never applies from the internet, a guest network or a
  VPN client. Any device on the main network can claim to be the app. Reaper does not test or support the app and
  parts of it do not work. The switch is in the full backup only and is watched by the Security Review.
- **Wireless Log:** a Rx / Tx retries column.
- **Guide:** the sections for the pages above are updated.
- **Test line (alpha) only.** The same changes as above on the unify tree, where the GT-BE98, GT-BE19000, BQ16 and
  BQ16 Pro build on ASUS's newer components. Nothing on this line changes beyond the list above; reports from
  testers of these four models are welcome.

## v3.8.5 — The stock web interface is gone; colour-blind mode; web login lock per device; 77 unused web handlers removed

Everything in v3.8.4 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Every page is a Reaper page.** The last stock pages are replaced: **Printer Server**, **Time Machine**, **Speed**,
  **Operation Mode**, **AiMesh** (Add node is now a dialog of the AiMesh page) and **Network** (guest, IoT and VLAN
  profiles, schedules, portal). The sign-in, password, error, block and status pages no longer load any stock script.
  The stock skin and the switch that served the stock interface again are removed, the dashboard is the start page
  for "/", and the old addresses of the replaced pages open the Reaper page that does the job. 391 stock files no
  longer ship; the RT-BE96U image is about 1.5 MB smaller than v3.8.4. Kept on purpose: the setup wizard (Repeater,
  Express Way and AiMesh node modes), the two stock pages an AiMesh node serves, the pages closed ASUS code names, and
  the small scripts add-on pages load.
- **AiMesh: Add node switches WPS back off.** When adding a node over Wi-Fi switches WPS on (as stock does), the
  router switches it off again once the node has joined, or after 10 minutes if it never does.
- **Colour-blind mode.** Administration > System > **Accessibility**: one switch swaps the interface's red, green,
  teal and amber for a colour-blind-safe blue, cyan, light cyan, gold and orange, on every page, chart and dialog,
  the sign-in and status pages included. Saved on the router, off by default.
- **Web login lock per device.** After 20 failed logins on one side (LAN or WAN) within 5 minutes, that side takes no
  new login for 5 minutes, but an admin who is already signed in keeps working and a device that signed in correctly
  before (and has not failed since) can still sign in. An IPv6 device on the LAN is counted on its own address, no
  longer together with every device on the same /64. The lock of one device after 5 failures is unchanged.
- **Unused web handlers removed.** 77 request addresses, file rows and page hooks that no shipped page calls since the
  stock pages left are gone from the web server, among them `update.cgi`, which ran any page hook named in the
  request, and hooks that could switch the WAN, install USB apps or change share rights. A request for `update.cgi`
  or `rog_first_qos.cgi` is logged once per boot.
- **Requests from the phone app get no exemptions.** The ASUS Router app is not supported; a request that identifies
  as the app now passes the same cross-site, Referer and page-token checks as a browser, and an apply by GET is
  refused for every client.
- **Language packs:** the strings only the removed pages used no longer ship (about 430 KB over the 25 languages);
  the build checks that every label a shipped page shows has text in all 25 languages.
- **Login redirect:** the address you type counts as the router's own name only while the redirect to your own
  address is on.
- **DNS:** a query that carries two OPT records is answered FORMERR (RFC 6891) instead of being forwarded.
- **AiMesh channel fit** plans for up to 16 nodes (was 7). The Encrypted DNS page notes that devices on the router's
  VPN server are answered inside the tunnel, as plain DNS.
- **Smaller image:** `chilli_radconfig` (unused, 236 KB) and ten more stock pages nothing reached no longer ship.
- **Guide:** section 9 says which stock files remain and why.
- **Test line (alpha) only.** The same changes as above on the unify tree. **BQ16, BQ16 Pro and GT-BE19000 as AiMesh router:**
  the AiMesh diagnostics service (conn_diag) no longer restarts about every 94 seconds. On this line these three models
  paired a newer diagnostics component with their own older one, and the two disagreed on a record layout; each model
  now keeps its own matching pair. Reports from BQ16, BQ16 Pro and GT-BE19000 owners are wanted.

## v3.8.4 — Policy Routing by ASN and by country; encrypted DNS falls back to plain DNS; Network page changes with one Wi-Fi restart; Security Review seal; unused web handlers removed

Everything in v3.8.3 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Policy Routing by ASN and by country.** Two new object types on the Policy Routing page, **ASN lists** (one or
  more AS numbers, for example AS2906) and **Country lists**, usable in any rule. The router downloads their address
  ranges itself: ASN from ipverse, then RIPEstat, then HackerTarget; a country from Warden's own list when Warden
  already blocks it with both its IPv4 and IPv6 ranges, then ipdeny, then ipverse. Lists refresh daily at 05:17 and on
  **Update now**; a new list is fetched right after Apply, asked for again as soon as the WAN connects if that fails,
  then every 15 minutes until it arrives. A set is only ever replaced whole, and a failed or refused download leaves
  the list in use as it was, each address family on its own. Nothing is taken on trust: no private or reserved range,
  nothing wider than /8 (IPv4) or /16 (IPv6), and a reply covering more than half of the Internet is refused. Lists are
  saved on `/jffs` and restored at boot before any download, and removed with the last rule that uses them. The list
  sources are added once, on first use, to Warden's Whitelist and Dreadwatch's Never block names so the router's own
  filters cannot stop the downloads; an entry you delete is never put back.
- **Encrypted DNS falls back to plain DNS.** When the DNS-over-TLS upstreams stop answering, the router switches to
  plain upstream DNS so names keep resolving, says so on the Encrypted DNS page and in the log, and returns to
  DNS-over-TLS once it answers again. The Strict profile never falls back.
- **iPhones and DNS Director.** DHCP option 162 (automatic encrypted DNS for devices) is now offered only to devices
  the router's encrypted DNS server serves. A device with an unfiltered or outside-resolver DNS Director rule is left
  out, so it no longer adopts a resolver that refuses it; iPhones with such a rule stopped dropping off Wi-Fi.
- **Network page: several changes, one Wi-Fi restart** (optional, off by default). A network you create, edit or
  switch on is saved at once and waits for **Apply now**; a bar lists the waiting networks and the dashboard says so.
  Switching a network off, deleting one, or any save that must run at once still runs at once and takes the waiting
  changes with it. If something else restarts Wi-Fi meanwhile, the router finishes the waiting networks' setup by
  itself; with AiMesh nodes they stay waiting until the nodes have them.
- **Network page fixes.** Delete works on a main-network card again. The guest network's **Device discovery with the
  main network** switch is no longer held by the AP Isolation note while AP Isolation is off.
- **Wallguard: a tab for the lists.** View and edit the allow and block lists, including names allowed for 24 hours:
  remove, extend or make permanent.
- **Dreadwatch: devices that skip the threat lists.** Up to 16 devices, by MAC address, counted per device.
- **RADIUS in one place.** The main network's RADIUS server is shown read-only on the RADIUS tab from the Network
  page, where it is set.
- **Tweaks: login redirect to your own address.** The login page can send you to a name (and port) you type, not only
  www.asusrouter.com.
- **mDNS across networks:** chosen service types can be limited on the main reflector too.
- **Wireless > Settings:** the auto-channel option switches save and show their state.
- **MLO restart warning.** With MLO on, a soft restart can leave Wi-Fi accepting no devices until the router is
  power-cycled; the router now detects that its radios' PCIe link did not come back and says so on the dashboard and
  the MLO page. The cause stays open.
- **Security Review: a sealed baseline and a wider watch.** The accepted baseline carries a seal kept outside `/jffs`,
  so a baseline or watch rule changed outside the page shows every item as unreviewed; the review can be switched off
  only with the page's switch. It also watches about 40 more settings and Warden's list files, adopts newly watched
  items once on upgrade without an alarm, and recognises every form of Reaper's own scheduled jobs, matching each
  line exactly. On the first boot after the upgrade the review reports the baseline as unsealed once; accept the list
  to seal it.
- **Unused web handlers removed.** 51 request addresses and 36 page hooks no shipped page uses are gone from the web
  server; a request for one is logged once per address. The stock pages that only served them no longer ship, and
  their old addresses go to the Reaper page that does the job.
- **Data export:** a stale health snapshot is no longer pushed to Splunk or Datadog when the collector has stopped.
- **GT-BE98 Pro:** the pressure sensor driver ships; `/bin/ceventd` is linked for the programs that look for it there.
- **Diagnostics v1.3.62:** the features of v3.4.9 to v3.8.3 are in the report; the login redirect address and the
  review seal are masked.
- **Guide:** every menu covered again, including the Security Review, Operation Mode, the WAN verdict, the login lock
  and the log cap.
- **Test line (alpha) only.** The same changes as above on the unify tree, where the GT-BE98, GT-BE19000, BQ16 and
  BQ16 Pro build on ASUS's newer components. Nothing on this line changes beyond the list above; reports from
  testers of these four models are welcome.

## v3.8.3 — Guest networks can reach chosen main-network devices; AP Isolation keeps wired devices reachable; guest VPN routing after a WAN reconnect

Everything in v3.8.2 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8. Most of this rung answers field reports about
guest networks and about devices that could no longer reach each other on the main network.

- **Guest networks: paths you open on purpose.** Guest isolation stays the default; three new controls, all off at
  factory, open narrow paths to the main network. None of them ever opens the router's own pages, SSH or services,
  another guest network, or the WAN while a network's VPN is down, and none is offered on a Guest Portal network.
  - **Reach these main-network devices** (Network page, a network's General settings): tick up to 16 main-network
    devices that have a DHCP reservation; devices on the guest network can open connections to them, and those
    devices can only answer. AiMesh nodes and the router are never listed. A changed reservation is followed at once.
  - **Device discovery with the main network**: casting, AirPlay, printer and HomeKit discovery between the main
    network and that network only, never between two guest networks, limited to the service types you pick
    (Printing, AirPlay, Google Cast, HomeKit / Matter, Spotify / Sonos, or your own). The router's own name is not
    announced there, and a guest device cannot take over the name of a main-network device or hide its services.
  - **Firewall > Zones: Zone policies may open one-way paths from the main network into isolated guest networks**:
    an Accept zone policy from the main network (or a network linked to it) into a guest network now opens that
    path; the guest network only answers. Never guest to guest.
- **AP Isolation: Wi-Fi only, or Wi-Fi and LAN ports.** On the 3006.102.10 line, turning AP Isolation on for the main
  network also kept its wired devices apart, so a TV could no longer find a NAS on another port. AP Isolation is now a
  choice on every network: **Wi-Fi only** (the default; Wi-Fi devices cannot reach each other, wired devices stay
  reachable) or **Wi-Fi and LAN ports** (the router's LAN ports are kept apart too). The WAN ports, VLAN trunk ports and
  a port with an AiMesh node behind it are never isolated; a network whose VLAN profile sets port isolation keeps it.
  Both lines behave the same. On an AiMesh node the node keeps the firmware's own behaviour.
- **Guest networks bound to a VPN client** keep their routing through a WAN reconnect: the router puts the network's VPN
  routing rules back as soon as the WAN routes are rebuilt (before, the network left by the WAN until the VPN client
  restarted, unless its Kill Switch held it). Unbinding a network removes its IPv6 rule into the tunnel.
- **IPv6 for guest and VLAN networks**: a delegated prefix of /57 to /63 is now divided too (a /60 has room for 15
  networks; before, anything smaller than /56 left them without public IPv6). New or reset routers ask the provider
  for a /56; an upgraded router keeps its setting. With Static IPv6 the page fills in 64 on such a router.
- **Rule Status 1.16**: a zone policy that guest isolation holds back reads **Held** (amber) with a note naming the
  network, not a failure; new rows check the devices you picked, discovery, and that an opened path stays one way.
- **Guest Portal web server**: its unused file-sharing library is replaced by a 5 KB stand-in; about 0.9 MB of flash
  comes back.
- **AiMesh tab**: devices connected with MLO show the MLO icon, on the router and on nodes; a node's MLO backhaul list
  reads 2.4 GHz.
- **Phones**: a menu's tab bar keeps its size when a page is wider than the screen (Administration > System on an
  iPhone); long values on that page wrap.
- **Test line (alpha) only.** The same changes as above on the unify tree. The AP Isolation change matters most for
  the GT-BE98 here: from v3.8.1 its newer components kept wired devices apart while AP Isolation was on (a TV could
  not find a NAS behind the 10G port); with **Wi-Fi only**, the default, they reach each other again. Reports from
  GT-BE98 and BQ16 Pro owners are still wanted.

## v3.8.2 — Security review fixes (kernel, Guest Portal, USB, web server); faster firewall loads; QoS queue fix; a smaller image; ASUS's nvram line-break guard

Everything in v3.8.1 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8. Most of this rung comes from a full code review of
v3.8.1 and from ASUS's releases of 2026-11-17.

- **Kernel.** A board-driver message handler freed each message it received, and the kernel freed it again. It no
  longer does, and only a privileged process may send to it. The skb-free tunables under `/proc` are root-only.
- **Guest Portal.** The portal's DNS answers before sign-in check every length against the packet and the buffer.
  After sign-in the phone goes on to the page it first asked for. A portal whose process has died is started again
  by the watchdog (after two missed checks a minute apart, at most three times per boot).
- **USB drives.** A damaged or crafted FAT or HFS+ drive could crash the drive check, and the watchdog with it, by
  dividing by zero or reading past a buffer. Such a volume is refused; a partition whose check crashes or hangs is
  logged once and not checked again.
- **Firewall rules engine, Policy Routing and guest isolation** load their rules in one step per table instead of
  one command per rule: restarts are faster and no chain is ever half filled. Guest connections are cut only when the
  guest rules really changed. If a batch is refused, the old rule-by-rule path runs and names the rule it refused.
- **Domain lists.** Addresses saved to `/jffs` were replayed at every firewall restart and each got a fresh hour; they
  are now replayed only into an empty list. The resolver's comparison copy lives in RAM, so `/jffs` is written only
  when a list changes.
- **Classful hardware QoS.** After QoS settings were applied, traffic could stay in the default queue until the
  connections were made again. The flow cache is now cleared after the class rules and queues are in place, and the
  first packet of a connection goes to its class (this also applies to Traditional QoS).
- **Firewall Auto refresh** (Status and Rule Status) is now a router setting: it survives a reboot, a firmware update
  and another browser. Clicking the words beside the switch works too.
- **Devices page.** A device given a new static address shows the address it answers on now, not its old lease.
- **Wallguard safe search.** When the search engines' enforcement addresses could not all be looked up (for example
  before the WAN was up at boot), Wallguard now logs which engine is missing and retries until every one is in place.
  Nothing changes on a router where no profile uses safe search.
- **SNMP.** The agent's configuration file is readable by root only. System name, location and contact can be set
  over SNMP; a value set that way lasts until the agent next starts, when the page's values apply again.
- **AI Advisor.** Name lookups are limited to 20 per session. A result that was cut short says so. Client lists and
  log excerpts are fenced with a marker that changes at each start, so text in a log or a device name cannot pass
  itself off as an instruction.
- **Diagnostics v1.3.61.** The admin login name is never printed (the process listings showed it). Passwords on
  command lines, user names and passwords in URLs, bearer tokens, WAN domains, the remote log server, VPN client
  endpoints and a typed NTP server are masked. Crash dumps stay readable (the zero halves of registers were masked).
  New lines: the radio software of each radio, AP isolation per network, and the Wallguard state.
- **Web server.** The cross-site check covers every signed-in download, not only addresses ending in `.cgi`; two
  unused addresses that renewed the IKEv2 certificate when opened are gone. The iperf3 request checks its port and
  lengths, and the login state and the self-block guards no longer start a shell.
- **Settings with line breaks.** From ASUS GPL 102_39448: a setting that holds a line break is read as empty and
  logged, apart from the multi-line settings ASUS allows (VPN custom configurations, SSH keys); a stored line break
  can then no longer add lines to a generated configuration file. The device-discovery service bounds the fields of
  its reply (ASUS GPL 102_39442).
- **Services.** Two restarts that the router asked for from inside its own service handler were silently dropped:
  the UPnP reload after a firewall rebuild (mappings the rebuild removed were not put back) and the DNS restart after
  a guest network was added or removed (reverse lookups for the new network were missing). Both now run. A DHCP
  reservation with a malformed MAC address is skipped whole; a per-device DNS setting now also applies when the MAC
  was typed in lower case. The UPnP deny list covers every WireGuard server.
- **Lighter on the router.** The DNS name mapper listens on the LAN bridges only. The traffic daemon rewrites its
  live file ten times a second only while a page shows it. The dashboard and other live pages stop polling while
  their browser tab is hidden. System Information reads the connection table without copying it.
- **More free space in the image** (about 7 MB on the RT-BE96U): stock pages and libraries nothing uses are removed,
  the logo, header and pictures are WebP, and the portal background photos are rescaled to 1280 by 720 where that
  makes the file smaller. Old addresses of the stock Captive Portal pages open the Network page.
- **Radio firmware.** The BCM6717 radio firmware is no longer installed on the GT-BE98, GT-BE98 Pro, GT-BE19000, BQ16
  and BQ16 Pro: every board file of these models names BCM6726 radios only. The RT-BE96U keeps both files (its early
  units carry BCM6717 radios), and its BCM6717 file is ASUS's from firmware 3006.102.39435.
- **3006.102.8 line.** The web server takes the 3006.102.10 hardening it lacked (format strings, the certificate file
  name check, the iperf3 service list, bounds in four diagnostic handlers), the DHCP range is copied with bounds, and
  the Wi-Fi start scripts of all four models match the 3006.102.10 line.
- **BQ16 Pro and GT-BE98, this test line only.** The BQ16 Pro's Wi-Fi driver, data-plane and router components and
  its radio firmware are now those of its own newer ASUS GPL drop, 102_39442; the workarounds the older components
  needed stay for the BQ16 only. The GT-BE98 takes 20 router components from ASUS GPL 102_39448, which carry ASUS's
  line-break guard; its Wi-Fi driver set stays at 102_40585. Reports from BQ16 Pro and GT-BE98 owners are wanted.

## v3.8.1 — Device names reach every page; names keep their spaces; Wi-Fi restarts no longer stall the 5 and 6 GHz radios; guest network links, SNMP and VPN fixes

Everything in v3.8.0 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Device names on every page.** The Name / Hostname list introduced in v3.8.0 never reached the pages: the request
  for it was cut short by the web server. Pages showed only the names set on the Devices page, and the dashboard
  Clients card showed MAC addresses. The request is fixed, and the dashboard card uses the same name helper as every
  other page.
- **Names with spaces.** A setting saved from some pages was stored with a plus sign for each space: a network name
  set as MLO Fronthaul became `My+Wifi+Network`. Spaces are kept now. A name already stored with plus signs is not
  rewritten: enter it again.
- **Wi-Fi restarts and the 5 / 6 GHz radios.** Several Network-page saves in quick succession could leave the 5 GHz
  and 6 GHz radios down until a reboot. The pause the router takes before a Wi-Fi restart could end early; it now
  always runs its full time.
- **Guest networks linked by Access Intranet.** Two guest networks linked to each other were also let onto the main
  network: the router's pages, the main network's device names and mDNS. A link between two guest networks now joins
  only those two; only a link with the main network gives main-network access. **What changes for you:** guest
  networks you linked to each other lose the router's pages and main-network names, and a Guest Portal linked only to
  another guest network loses main-network access.
- **SNMP.** The SNMP user could change everything the agent exposes. It can now set only the contact, name and
  location, and nothing at all while **Allow access from WAN** is on. That switch now works (the agent did not listen
  on the WAN address before). SNMP and its WAN access stay off unless you turn them on.
- **OpenVPN Killswitch.** With **Redirect Internet traffic** set to **No**, or on a TAP client, a Killswitch stored
  earlier still closed the traffic of Policy Routing devices, although the page hides the switch there. It now applies
  only when the client carries all traffic or is in VPN Director mode. VPN Director and Policy Routing show the real
  state of a client (off, not in VPN Director mode, pushed routes only, TAP), and the warnings no longer say that a
  switched-off client blocks traffic: that traffic uses the WAN.
- **WireGuard server.** A new peer gets an address in both families, and an IPv6 default route only when it has an
  IPv6 address. A port that another VPN server on the router already uses is refused. A server that could not start
  is logged.
- **OpenVPN server page.** The live status of both servers updates again (only the first value was being read).
- **Wake on LAN.** The wake packet was sent on the main network only; a device on a guest or VLAN network is now
  woken on its own network.
- **IPv6.** The WAN Prefix Length for Native with prefix delegation is checked (empty, 0 or 48 to 64), and the page
  says that guest networks need a /56 or larger from the provider.
- **Access Restrictions.** The page says that IPv6 access to the web interface and SSH is blocked while the list is
  on, and asks first when you are connected over IPv6.
- **MLO.** Switching MLO off keeps every band of the main network.
- **Auto refresh.** The Auto refresh switches on Firewall Status and Rule Status, and the box on the System Log, keep
  your choice per browser.
- **Tweaks.** The connection limit help says that its default is the maximum.
- **GT-BE98, this test line only.** The GT-BE98's Wi-Fi driver, data-plane and router components are now the ASUS
  GPL 102_40585 set, the level this tree is built on (thanks to gnuton, whose Asuswrt-Merlin tree published them),
  so the model no longer needs the compatibility layer for older components. Its boot loader is unchanged: flash
  the normal image, not the loader one. Reports from GT-BE98 owners are wanted: WAN on the 10G and the 2.5G port,
  AiMesh nodes, 6 GHz and MLO clients.

## v3.8.0 — VPN-routed guest networks reach the internet; the portal passcode on every subnet; DHCP leases kept across a restart; one rule for device names; Wallguard finds the culprit

Everything in v3.7.9 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Guest networks routed into a VPN.** A guest network that VPN Director (or an OpenVPN client set to redirect all
  traffic) sent into a VPN tunnel had no internet: guest isolation only allowed the WAN or the network's own bound
  client. It now follows those rules. Not on a Guest Portal network, and not with the network's Kill Switch on.
  Changing VPN Director's rules re-applies it straight away.
- **Guest Portal passcode on a short subnet.** On some portal subnets the router checked the passcode against the
  wrong key, so a correct passcode and the terms page were refused. The portal network is now matched properly.
- **Apple devices on an isolated guest network keep DNS.** An isolated guest network was offered the router's
  encrypted DNS, which it cannot reach; iPhones take that offer by themselves and then lost DNS. The offer is now
  made only where it works.
- **Login name.** The first-setup page no longer forces the login name to lower case; it follows the stock rule.
- **Network page.** Editing the Default IoT Network no longer resets its LAN ports to All (Default).
- **Warden custom feeds with an API key.** A feed address may contain `$APIkey`. The key goes in its own box, stays
  private on the router (not in the list, the page or a settings export) and is used only when the feed is fetched.
- **DHCP leases survive a restart.** The router keeps its lease lists in flash and puts them back when it starts, so
  every device that still holds a lease is listed (and named) right after a reboot, not only once it renews.
- **Device names.** One rule on every page: Name is the name you gave the device on the Devices page; Hostname is
  what the device sends, else the maker of its network card, else `Private-Address` for a randomized address. A
  page with one label shows Name, else Hostname. DHCP Leases shows both columns and lists devices whose address is
  set on the device; its Refresh button shows it was pressed. A DHCP reservation's name is the device's DNS name and
  is labelled so.
- **Wallguard finds the culprit.** A streaming app that broke under Wallguard (a Paramount+ report) showed nothing
  useful on the page. Every block now records the device it came from, so Unbreak finds a device by name; it keeps
  an hour of history and leaves out names you have allowed. A name hidden behind a CNAME alias is shown as
  "asked name (blocked via listed name)", and allowing the asked name now lifts the block. Lists kept on a USB
  store are kept current (they were rejected after a reboot), and a skipped list rebuild is reported on the page.
- **Wallguard page in tabs.** Overview (Fix a device, Pause with a 10-minute choice, Why?), Lists, Rules, Devices
  (one row per device with its profile, blocked lookups in the last 15 minutes, Fix and Pause) and Activity.
- **QoS defaults.** On a new or factory-reset router QoS is off (as before), and the HW QoS Classful profile now
  starts Web/VoIP at a 90% ceiling instead of 100%. Routers that already have QoS rates keep their own.

## v3.7.9 — DNS Director works on guest networks again; VPN-bound guest networks keep DNS and IPv6 in the tunnel; AiMesh wired devices stay wired

Everything in v3.7.8 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **DNS Director on a guest network.** Since v3.7.7, a guest network whose DNS Director rule sent it to a resolver
  on the main network (a Pi-hole, AdGuard Home) had no DNS: guest isolation dropped the redirected queries. Those
  queries pass again on port 53, as before v3.7.7. The resolver's web page and every other device on the main
  network stay closed to the guests. A Guest Portal network keeps its own resolver, and a network with its Kill
  Switch on keeps its DNS in the tunnel.
- **Guest networks bound to a WireGuard client keep DNS after a drop.** When a tunnel dropped and came back by
  itself, its DNS servers were not put back, so a network bound to it could not resolve names until the client was
  restarted. They are now rebuilt with the route. (3006.102.10 models; the 3006.102.8 base has no such recovery path.)
- **IPv6 on a VPN-bound network goes into the tunnel.** The rule that sends a bound network's IPv6 into its VPN client
  was never added, so IPv6 left by the WAN. It is added now, for WireGuard and OpenVPN clients alike, and for the main
  network with a default VPN client.
- **Devices cabled to an AiMesh node.** When the mesh's wireless client list was missing, devices plugged into a node
  lost their wired mark and could show as Wi-Fi clients; a Wi-Fi band remembered from earlier no longer sticks to a
  device known to be wired; the dashboard tiles and the AiMesh map (access point mode) check wired first.

## v3.7.8 — mDNS across networks; the Guest Portal passcode is back; VPN profiles that reconnect by themselves; VPN server clients reach isolated networks again

Everything in v3.7.7 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **mDNS across networks.** Devices on the main network and on every network with Access Intranet on can find each
  other (casting, printers, AirPlay). A Guest Portal network and a network with Set AP Isolated on never take part,
  and the router no longer answers mDNS on an isolated guest network. A switch on the Tweaks page, on by default.
- **Guest Portal: the passcode is back.** A Free Wi-Fi portal can ask for a passcode again (Network page, wizard and
  Portal tab); on v3.7.7 the field was gone and a portal that still had one refused every entry. After sign-in a
  phone shows one success page instead of two.
- **VPN profiles bound to a network connect by themselves.** A WireGuard client whose server name could not be looked
  up when it started stayed down until it was switched off and on by hand. It is now restarted when the name
  resolves, and after five minutes without a handshake. Choosing a VPN profile for a network switches the profile
  on, and a network's profile is started when the network is applied.
- **VPN server clients reach isolated guest networks again.** The guest isolation of v3.7.7 also shut out clients of
  the router's own WireGuard / OpenVPN server. They can open connections into an isolated guest network again (the
  server's own Access Intranet setting still decides); devices on that network can answer them, not start
  connections to them. Not into a Guest Portal network, and not while the network's Kill Switch is on.
- **Guest DNS stays in place.** The rule that keeps portal guests on their network's own resolver was lost whenever
  a portal started or the Internet connection came back; it is put back each time.
- **Rule Status.** Three "Guest network: DNS at its gateway" rows read inconclusive on v3.7.7 with nothing wrong on
  the router; the checker now reads the rule they depend on.
- **Smaller fixes.** System Log > IPv6 names devices the way the Devices page does (a device with a static address
  showed as unknown); the Wi-Fi quick connect sheet stays open until it is printed.

## v3.7.7 — Guest Portal: create, sign-in, isolation and guest DNS that hold; a quicker finish after sign-in; the system log capped; the WAN status follows the internet check

Everything in v3.7.6 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Guest Portal networks are built when you create them.** On a router with AiMesh, creating a Guest Network Pro
  network from the Network page saved the settings and built nothing (no Wi-Fi restart, no bridge, no portal) until
  a reboot, and one switched off stayed on. The router now applies a guest-network change itself when the request
  does not arrive, and the portal starts and stops with its network.
- **Guests are kept to the Internet.** A guest or Guest Portal device reaches only the Internet (or its network's VPN
  client) and the router only for DHCP, DNS and the sign-in page; no main-network device, no other guest network,
  no router service. Access Intranet on a portal network opens the main network only. A VPN binding starts with its
  Kill Switch on.
- **Sign-in works on current phones and finishes quickly.** The "Sign in to network" sheet opens even when the
  network's DNS has no upstream; the success page waits until the Internet answers; after sign-in a phone no longer
  waits about 30 seconds on the address it was given before sign-in. A Free Wi-Fi portal is terms-only (no
  passcode), and each router makes its own portal secret.
- **Guest DNS.** Guests' lookups always go to their network's own resolver (a DNS server set by hand on the device,
  or DNS-over-TLS, does not bypass it), and guests without intranet access cannot look up main-network names. The
  network's DNS Server setting picks the guests' provider; left empty, guests use Cloudflare for Families over
  DNS-over-TLS. A network bound to a VPN keeps the tunnel's DNS.
- **Traffic Analyzer.** A Guest Portal panel on the Live tab lists each guest with their speed and session time; a
  removed network leaves the live view; a chosen timeframe lists only devices that moved traffic; a bar is the row's
  share of the total; a guest network's accelerated uploads are no longer also counted as the router's own.
- **The system log cannot be flooded.** One kind of message repeating fast (a device looping on DHCP, a driver
  printing per packet) is written at most 300 times at once and 10 times a second after that, with a line saying
  how many were left out, so the log on flash keeps its history. Critical messages and the remote log server are
  not limited.
- **WAN status.** The header and dashboard say Connected only while the router's own Internet check passes on the
  line, and IPv6 counts as up only with a working route. Native IPv6 that did not come back after an ISP outage is
  asked for again.
- **DNS Health Check.** When no new name resolves, it names the upstreams dnsmasq really uses, and says when a
  leftover custom dnsmasq.conf replaces the router's own configuration or the silent upstream is on the router
  itself (an add-on that was removed).
- **Pages.** Buttons that start something show Working..., then Done or Failed; Wallguard's state column is green
  for ok and amber for a fault; the About page credits the people who made Reaper possible.
- **Smaller fixes.** The ASUS DDNS client code is deleted (the service itself was already refused); the Rule
  Status Re-check stamp is no longer writable by every user. On the 3006.102.8 line: haveged 1.9.27 and two build
  changes from Asuswrt-Merlin (Eric Sauvageau), already on the 3006.102.10 line.

## v3.7.6 — Encrypted DNS for devices over HTTPS; DHCP keeps answering through a stalled radio; a security review's fixes; Guest Portal and VPN fixes

Everything in v3.7.5 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **DNS-over-HTTPS for your devices.** The router's encrypted DNS server now also answers DNS-over-HTTPS (port 443
  on the LAN side) beside DNS-over-TLS (port 853), each with its own switch on the Encrypted DNS page. Devices that
  support it find it on their own: the router offers it by DHCP (option 162) while its certificate is valid for its
  name. The page shows both legs of a lookup - device to router, router to upstream - in red when a leg fails, lists
  the devices still on plain DNS, and gives the DNS-over-HTTPS address for devices you set up by hand.
- **The Encrypted DNS block is two switches**, port 853 (DNS-over-TLS and DNS-over-QUIC) and the DNS-over-HTTPS
  resolvers; a router that had the block on keeps both on. Saving the block no longer drops every open encrypted
  DNS connection.
- **The router's own lookups follow DNS-over-TLS.** With DNS-over-TLS on, the router's own lookups still went to the
  WAN DNS servers in plain text; they now go through the encrypted forwarder. The DNS Health Check asks over
  DNS-over-TLS too and sends no plain probe.
- **DHCP keeps answering while a radio stalls.** dnsmasq no longer waits on the kernel's network lock for every
  DHCP packet, so a Wi-Fi radio that stops answering no longer stops DHCP and DNS with it. Replies to a device that
  has no address yet go out as broadcast.
- **Wireless stability switches** (Administration > Tweaks), all off: a shorter wait for a radio call, keeping
  devices an AiMesh node reports, and ASUS's background-DFS rule. They are meant for routers that see Wi-Fi stalls
  or whole-network disconnects; the help text gives the recommended setting for each.
- **Guest Portal.** A Guest Portal network is exempt from Gatekeeper (its own sign-in is the gate), and its passcode
  can be set when the portal is created. Each router now gets its own portal secret instead of the stock one every
  router shared; Administration > Tweaks > Guest Portal takes your own if you prefer. The Wireless Log no longer
  shows a portal network as the main network, and its network chips are coloured: main green, guest blue,
  customized amber.
- **Web interface.** A connection has 15 seconds to finish logging in, so a slow or stalled client can no longer
  hold the interface for everybody. Session tokens come from the kernel's random generator. The cross-site guard
  also covers the USB share and WAN action pages and treats another port on the router as another site. With
  Gatekeeper's waiting page on, approved devices are recognised again (they got "Awaiting approval" on plain HTTP).
  The Network page's setup panels are no longer cut off at the bottom.
- **VPN.** A WireGuard or OpenVPN client kept from the stock firmware's provider list was switched off at every
  boot, which looked like a lost key; it is not any more, and the VPN Client page says whether a key is saved.
  IPsec profiles are checked before the VPN configuration is written.
- **Security review fixes.** From a full debug and security review: only administrator processes may talk to three
  netlink interfaces of the prebuilt Wi-Fi and IGMP-snooping drivers or listen to settings changes; /tmp, /var and
  /jffs are mounted nosuid,nodev; restart requests rc sent to itself are no longer lost; AiMesh sync files are
  private; Time Machine and portal folders are root's own; Wallguard regular expressions that could stall DNS are
  refused; the encrypted DNS server shares its connection slots fairly between devices; an unused second admin
  password setting is kept empty; and smaller fixes.
- **Firewall log.** The remote log server's sent and unsent lines are counted on the Firewall page; a collector
  that runs but stops reporting is replaced.
- **Diagnostics v1.3.59.** A radio call stalls section, the DNS Health Check under DNS-over-TLS, the firewall log
  forward, and the names on the router's own certificates masked.

## v3.7.5 — The firewall log leaves the system log; a failed web login locks one address, not the whole LAN; Custom DDNS with Let's Encrypt; WireGuard client fixes; Encrypted DNS trusted after a reboot

Everything in v3.7.4 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Firewall logging no longer floods the system log.** With "Logged packets type" on Accepted or Both, every new
  connection went to the flash system log and could starve the CPU and DNS. Every firewall log rule - the stock
  chains, Warden, the anti-botnet chains and the rules engine - now hands its lines to a small collector,
  `rflogd`, up to 10000 lines a second per rule. If the collector is not running, the rules fall back on their own
  to a plain log of at most 10 lines a second. The Firewall page shows the collector's state (lines, lost, held
  back), the System Log has a **Firewall** view, the remote log server still receives the lines, and on a USB
  long-term store the Storage page offers **Firewall log**: one file a day, up to 30 days or 256 MB. New installs
  keep it there by default; on an existing router tick it on the Storage page.
- **A failed web login locks one address, not the whole LAN.** Five wrong passwords locked every browser on that
  side of the router for 5 minutes, logged-in admins included, and any IPv6 address counted as the LAN. Now the
  address that failed is refused (the login page says other addresses can still log in); 20 failures on one side
  within 5 minutes still lock that side. A connection on the remote-access listener counts as the WAN side.
- **Custom DDNS with Let's Encrypt.** With DDNS on Custom, the built-in Let's Encrypt never asked for a certificate;
  it does now. The DDNS page says when `/jffs/scripts/ddns-start` is missing (and names a file to rename, such as
  `ddns-start.sh`) or not executable, and that browsers are not served the certificate while the web interface is
  HTTP only. The diagnostic (v1.3.55) says the same and no longer tells log or helper files in /jffs/scripts to
  be made executable.
- **WireGuard client.** A client's old DNS rule stayed after its DNS was changed or removed and came back after a
  reboot; every restart now clears that client's rules first. A `.conf` without its keys is refused, saying which
  key is missing, and nothing is changed (it used to reset the client and import half of it).
- **Encrypted DNS is trusted after a reboot.** The certificate was judged once, at start - often before the
  router's clock was set - so a Let's Encrypt certificate read "Not publicly trusted" until its next renewal. The
  chain is now checked without the clock (expiry is still shown). An untrusted Let's Encrypt certificate is told to
  be issued again, not to "use Let's Encrypt".
- **Firewall > Objects: Address groups.** An Add on Objects, Zones, Egress or Forwards reported on the hidden Rules
  tab, so it looked as if nothing happened; each add row now shows its own message, and a group member that is not
  an address object is named.
- **Security review: a long-term store on FAT, exFAT or NTFS** is one note on the dashboard and the Firewall page
  (those volumes keep no file permissions), not a red list of every file; the text names the store beside /jffs.
- **Rule Status walker 1.14.** The log chains' counter rule had made 35 rows Inconclusive; a rule with no target
  now counts and walks on. A port forward covering a WAN test port is recognised, and the shared fixture masks
  every WAN-side address.
- **Pages.** Dreadwatch's **Test now** card explains the test instead of opening with "No list is loaded yet";
  Wallguard's settings and live tables say they are empty rather than "Nothing blocked yet"; a page that gets
  shorter no longer leaves empty scroll below it (the frame shrinks too); ticking **Firewall log** no longer
  reflows the Storage page.
- **Hardening and image.** The web API library is built with full RELRO and FORTIFY, and a check in front of its
  input checks refuses line breaks and other control characters in single-line settings, the same on every model.
  About 45 programs and scripts nothing on any supported model uses (test tools, flash tools for other flash types,
  a DNS query daemon whose switches no page sets) left the image. The AiMesh exemption table holds 256 entries
  (64 had been filled by 16 tri-band nodes).

## v3.7.4 — Wallguard blocks within seconds of the clock after a reboot; a per-list Update; AdGuard DNS's Popup Hosts and allow-only sources; USB disks past 2 TB; the Wireless Log names AiMesh nodes

Everything in v3.7.3 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Wallguard after a reboot.** The boot-time download ran before the WAN and the clock were up and failed, and a
  failed list waited for the 05:15 run: a router rebooting at 03:00 showed ads until then. Nothing is fetched now
  until a default route exists and the clock is set; the lists kept on a USB volume are used as soon as the store
  attaches; the first NTP sync fetches what is owed, and the self-monitor retries every 5 minutes, fetching only
  the missing lists (10 minutes doubling to 6 hours for a list that keeps failing).
- **Per-list Update.** Each subscribed row has an **Update** button that downloads that list alone, and a save that
  adds a list downloads only that list; **Update lists now** and the daily run still fetch everything.
- **AdGuard DNS's Popup Hosts filter and allow-only sources load.** `||name^$dnsrewrite=<sinkhole>` rules
  (`ad-block.dns.adguard.com`, `0.0.0.0`, `::`, `NXDOMAIN`, `REFUSED`) are blocks, `|name^` is an exact entry, and a
  source made only of `@@` exception lines is taken (its Names column reads *N allowed*); both had stayed
  "not downloaded yet, 0 names" since the v3.7.0 download check.
- **USB disks past 2 TB** read as 0 B on the USB Disks tab and "not mounted" on the dashboard (a 32-bit size in
  `get_usb_info`); the sizes are 64-bit now. The dashboard draws one USB tile for a one-port model (ZenWiFi BQ16),
  and the USB Application table's number headers line up with their cells.
- **The Wireless Log names AiMesh nodes.** A node's backhaul station row read "-": it has no lease and no name of its
  own. The row now carries its node, is named as the Devices page names the node, and its address cell reads
  *AiMesh Node*.
- **Security review: the first check after a boot runs 5 minutes in**, whatever the self-monitor's tick alignment
  (it was 5 to 10 minutes).
- **Dreadwatch's "List updated" survives a reboot.** The stamp lived in /tmp and the tile read "-" until the next
  feed run; the boot rebuild restores it from the saved copy's time.
- **The `command` shell builtin is in busybox** (`CONFIG_ASH_CMDCMD`): scripts that look for a tool with
  `command -v` now work on the router (acme.sh does).

## v3.7.3 — Wallguard takes AdGuard Home rule lists; Chrome's Secure DNS no longer slips past the Encrypted DNS block; kernel CVE fixes; port trigger keeps live sessions

Everything in v3.7.2 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Advanced rules in Wallguard.** A new box on the Wallguard page takes an AdGuard Home rule list as it is, up to
  40,000 characters: `||name^` blocks a name and its subdomains, `|name|` that name only, `@@` allows, and
  `$important`, `$client=` (an address, a MAC or a device's name), `$ctag=` (a Wallguard profile), `$dnstype=`,
  `$dnsrewrite=`, wildcards and `/regex/` all work. A rule for some devices applies to those devices only, and a
  block is never put on a name the router itself needs. After Save the page shows how many rules are in use and lists
  every line it could not use, with the reason. Invisible characters pasted with a list (zero-width spaces, byte-order
  marks) are removed and counted; a device's name in `$client=` can also be its DHCP reservation name.
- **Chrome's Secure DNS no longer gets past the Encrypted DNS block.** With the router's own DNS Privacy set to a
  Cloudflare family or security name, the block left all of `cloudflare-dns.com` open, so Chrome's "Secure DNS:
  Cloudflare" still worked. The provider name now stays blocked and only the router's own DoT name answers, and the
  built-in address list adds Chrome's Cloudflare endpoint and the missing IPv6 addresses of Firefox's.
- **Kernel CVE fixes.** CVE-2024-26921 (IP fragment reassembly kept a socket reference, ported to this 4.19 kernel),
  CVE-2023-4207 (the fw packet classifier) and CVE-2023-4623 (the HFSC scheduler), both use-after-free.
- **Port trigger keeps live sessions.** Any firewall change, such as Warden or Gatekeeper updating its rules, used to
  close every open trigger port, which dropped game and VoIP sessions. Each trigger rule now keeps its own ports; a
  rule you remove still closes its ports at once.
- **Security Review watches /tmp and /var folders** that any user could write. The router made six of them that way
  at every start (Samba's and Encrypted DNS's working folders); they are now created writable by root only, so the
  review no longer reports them after a flash.
- **The lighttpd web server is built position-independent with FORTIFY checks**, and its debug log is created
  readable by root only.
- **Eight stock pages that nothing reached are gone** (old access-point list and scan pages, the WAN auto-detect page,
  three AiProtection mobile pages and the old device list). Their addresses open the matching Reaper page.
- **Rule Status:** with the Encrypted DNS block on, the "reaches the Internet" rows no longer all read red; the
  checker now finds a test address that no block list holds.
- **AiMesh** shows a node location such as "First Floor" as typed, and the **clocks** on the dashboard and the top bar
  no longer jitter as the seconds change.

## v3.7.2 — 279 kernel fixes and a High in the Wi-Fi 7 frame parser; CVE fixes in dnsmasq, netatalk and more; Let's Encrypt without DDNS; DNS rewrites in Wallguard; FTP passthrough off by default

Everything in v3.7.1 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **A High in the Wi-Fi 7 multi-link parser is closed.** The access-point daemon's parser for Wi-Fi 7 multi-link
  elements trusted the frame: a malformed element that reached it could make it write past a three-entry table or
  follow a missing pointer. It now checks every length and caps the link count. No CVE is assigned; the same code
  ships in the stock firmware.
- **279 kernel fixes.** The router's 4.19 kernel gets no upstream updates after the version it is built on, so Reaper
  carries them: 104 fixes from 4.19 stable, 160 small mainline fixes each checked against 4.19, and 15 more from the
  CVE audit, among them the H.323 and SIP connection-tracking flaws and a route-cache flaw on CISA's list of exploited
  vulnerabilities (CVE-2024-36971). Two behaviour changes come with them: a packet with an IP source-route option
  needs root on the router, and an interface's transmit queue length is capped at 32767.
- **Less kernel code to attack.** nf_tables, which nothing in Reaper or the amtm add-ons uses, is no longer built;
  that closes CVE-2024-1086 (also on CISA's exploited list) and 28 more. SCTP sockets, VXLAN, the IPv6 routing-header
  match and five unused firewall matches are gone too. SCTP traffic passing through the router is still handled, and
  SMB mounts (cifs) stay for backup add-ons.
- **CVE fixes in the router's services.** dnsmasq (four, including the DNSSEC name buffer and the DHCPv6 name), wget
  (four), iperf3 (three), the media server's TiVo support, the L2TP client, libevent's DNS and avahi. AFP / Time
  Machine (netatalk) closes twelve, including a flaw in the DHX2 login reachable before login, and no longer crashes
  on an account with a locked password; the old DHX1 login is no longer offered (macOS uses DHX2). avahi's wide-area
  DNS and Samba's Spotlight search are off, which closes five more.
- **Let's Encrypt without DDNS.** The DDNS page has a new choice, Let's Encrypt via DNS: give it a name in a domain
  you hold at Cloudflare, deSEC or Duck DNS and an API token, and the router gets a trusted certificate by writing a
  temporary DNS record. No DDNS, no open port 80, and the name does not have to point at your router; it renews on
  its own. The web interface and Encrypted DNS use it, so an iPhone's DNS profile no longer needs a certificate
  installed. The web server switches to a new certificate once nobody is logged in. The plain Let's Encrypt option
  is now always listed, greyed until DDNS is on.
- **DNS rewrites in Wallguard**, as in AdGuard Home and Pi-hole: point a name at an address or at another name for
  every device that uses the router's DNS. A rewritten name is never blocked by Wallguard's lists.
- **FTP passthrough is off by default.** The FTP and PPTP connection helpers now attach only where they are needed,
  not to every connection on their port: a malicious FTP server could use the FTP helper to open ports towards a LAN
  device. If a device on your network uses active-mode FTP to a server on the Internet, turn on FTP Passthrough on the
  NAT page. The router's own FTP server, a port forward to an FTP server and PPTP passthrough work as before.
- **Security audit fixes.** Three web endpoints now require the page token, an endpoint that stored a setting before
  login is no longer served, a request with a false length can no longer stall the web server before login,
  WireGuard's temporary files moved to root's private directory, and the Security Review also watches a USB long-term
  store and fixes files that closed programs leave writable by everyone. Gone: a socket-leak workaround that every
  model's vendor libraries no longer need, and two LLTD programs that never ran.
- **Devices no longer lists a phone or laptop twice.** With MLO off, a device can still connect on extra randomized
  addresses; those rows ("no lease", "private address") now fold into the device they belong to.
- **System Info names its capabilities** instead of showing internal tokens, and hides the ones that mean nothing on
  this firmware. The NordVPN and Surfshark hooks, which no Reaper page offered, are no longer built.
- **Faster firewall rebuilds and Connections page.** Gatekeeper loads its rules in batches, Warden and Gatekeeper tear
  their rules down once instead of twice, and the Connections page sorts the connection table once instead of
  scanning it for every flow.
- **Wireless Log** refreshes every 10 seconds, pauses while its tab is hidden, and reads its data as JSON.
- **Rule Status C3:** a port forwarded to another of the router's own addresses, such as a WireGuard server, is no
  longer reported as blocked.
- **GT-BE98, GT-BE19000, BQ16 and BQ16 Pro:** the built-in CA list matches the other models (emSign ECC Root CA - G3
  removed, as Merlin did).

## v3.7.1 — kernel, WireGuard and DHCP-client CVE fixes; USB Application, Media Server, Samba and FTP on Reaper pages; no blank page after login; refused SMB logins logged

Everything in v3.7.0 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **CVE-2026-98432: the kernel's IPv4 TCP handshake could read memory it had already freed.** A connection attempt
  carrying IP options, raced against a resent one, let the kernel build its reply from options the new connection
  had already freed: a crash or kernel memory corruption, from anyone who can reach a TCP port on the router. The
  options are now freed only once nothing can still read them, as upstream does. The 4.19 kernel gets no upstream
  fix, so it is carried here.
- **Four more fixes from a check of every CVE published in the last 90 days.** The WAN DHCP client no longer crashes
  on a reply shorter than its own headers, which anyone on your ISP's network segment could send (CVE-2026-88833).
  WireGuard checks the handshake key when it accepts a response, so one handshake can no longer give two sessions
  (CVE-2026-99059). The kernel sets a socket's timestamp flag only under the socket's lock (CVE-2026-98276). On
  GT-BE98, GT-BE19000, BQ16 and BQ16 Pro the configuration-upload address is no longer served: ASUS fixed it
  (CVE-2026-19386) in firmware newer than the components those models are built from, and nothing in Reaper uses it.
- **USB Application, Media Server, Network Place (Samba) Share and FTP Share are Reaper pages.** The USB Application
  page shows one card per USB service with its state, and the disks with their size and use. The Samba and FTP pages
  hold the server settings, guest or anonymous access, the accounts and each folder's rights in one place; turning on
  FTP access from the Internet asks first, and FTP over TLS cannot be combined with anonymous login. The Media Server
  page sets the DLNA and iTunes servers and their media folders, picked from the disks, and shows the scan status.
  Deleting a folder asks you to type DELETE, because it removes every file in it. The stock pages no longer ship;
  their old addresses open the new pages.
- **No more blank page after login.** When a page's background request was the last one refused before you logged
  in, login opened that request's address as a page - often the security banner's text, which shows as a white
  screen. Login now returns only to a page your browser opened, or to the dashboard.
- **A refused SMB login is in the system log**, with the user, the client's address and the reason (a wrong password
  reads `NT_STATUS_WRONG_PASSWORD`). Successful logins are not logged.

## v3.7.0 — security review: kernel privilege checks, root-only files and keys, a page token on every save, hardened binaries; USB 3 write levers; list addresses on the Dreadwatch and Wallguard rows

Everything in v3.6.5 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **A full code review of the firmware, its kernel and a surface pass over the closed programs.** The fixes below are
  its outcome; the items it did not change are listed with their reasons in the review record. Highest priorities fixed 
  first, more to come.
- **Kernel: privileged interfaces answer only privileged callers.** The kernel's nvram channel, the multicast-snooping
  control, the packet-flow device and the `/proc` command consoles refuse a process without administrator rights, and
  the lengths they read are bounded by what was sent. Five stable fixes for the 4.19 kernel: CVE-2023-42752,
  CVE-2024-36904, CVE-2024-56631, CVE-2024-41012 and CVE-2024-47685. Port trigger, the URL / keyword filter and the
  repeater-mode DNS redirect get locking, bounds and copy fixes.
- **Files, keys and folders are no longer open to every process on the router.** The kernel nvram file, device nodes,
  lock and mount folders, the Wi-Fi and AiMesh configuration files, certificates and keys (also after a restore),
  PPPoE / PPTP / L2TP and WireGuard credentials, SSH keys, the USB share-permission files and several working folders
  are root-only or read-only for others. The kernel log and kernel addresses are readable by root only. A new file
  that names no mode is created 0644, not 0666.
- **Every settings save carries the page's token.** A save from the web pages now carries the per-boot request token
  that every Reaper page already used, and a browser request without it is refused; the ASUS app and scripts are not
  affected. If a page ever saves nothing, the system log says `apply without the page token refused`.
- **Secrets stay out of page source.** RADIUS shared secrets, the WPS PIN and the MLO network's password are no longer
  written into the pages; the PIN and the password are read when you press Show.
- **Hardened builds.** httpd, rc, infosvr and dnsmasq are position-independent with full RELRO; httpd, infosvr and
  dnsmasq are also built with FORTIFY.
- **Web interface fixes.** The browser cross-site refusal also covers the HTTPS port and the WAN-detection and scan
  pages; the IPsec certificate upload sets only its own setting; byte-range downloads are answered as ranges; the
  firmware download is checked in a private folder before it is used; the password change no longer writes the new
  password to a temporary file.
- **Gatekeeper's waiting page with an HTTPS-only web interface.** A held device's web check reached a closed port, so
  the waiting page never showed. The router now runs a plain-HTTP instance for that page only; every other request to
  it is sent to HTTPS.
- **Wallguard keeps a good list when a provider answers with an error page.** A download is parsed before it replaces
  the list in use; one with no names, or mostly lines that are not a list, is refused and the previous copy kept.
- **Encrypted DNS: one host can no longer hold every connection slot** with connections that never finish the TLS
  handshake.
- **The Windows Network Map no longer lists the router.** Its responder (LLTD) is not started.
- **The kernel banner names no build machine** (`/proc/version` reads `reaper@reaper`).
- **USB 3 write-speed levers, off by default.** Five module parameters set from the `reaper_usb3_*` settings, for
  A/B tests of the write speed on BCM4912 / BCM4916 models; nothing changes unless one is set.
- **Dreadwatch and Wallguard show each built-in list's address on its row**, so a list can be read before it is
  ticked. Save downloads a list ticked for the first time. The DNS-bypass banner also recognises VPN Director's
  Exclusive DNS. Warden exempts the IPv6 prefix of every LAN network, Encrypted DNS exempts AiMesh nodes, and the
  Dreadwatch device counters list the 100 busiest devices.

## v3.6.5 — seven more Reaper settings pages, AiMesh and Network on their own stylesheet, AiMesh nodes exempt everywhere, WireGuard through Warden

Everything in v3.6.4 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Seven more settings pages on the Reaper kit, and the stock ones gone.** Wireless > WPS, WDS, Wireless MAC Filter,
  RADIUS Setting, Roaming Block List and MLO, and LAN > VLAN (Switch and Profiles), are Reaper pages that keep the
  stock settings and apply them the way stock does. The stock pages they replace no longer ship; their old addresses
  open the new pages. The Roaming Block List is read from all three radios (stock read one and wrote three, so a list
  that had drifted apart lost entries on the next save); MLO's "Add a Network" opens the Network page's own MLO
  wizard; VLAN keeps a trunk that carries several VLANs as it is; RADIUS Setting shows which bands use the server.
- **AiMesh and Network: their own stylesheet.** Both pages keep the stock layout and now link a Reaper stylesheet of
  their own, with the same look (compared element by element); the router no longer injects one into them, and the
  stock white / ROG / TUF themes of those pages are gone.
- **AiMesh nodes are exempt everywhere, from one list.** Gatekeeper exempted AiMesh nodes; the firewall rules engine
  (Service Intercept) and Policy Routing did not, so one broad rule could cut a node off. One shared list
  (`reaper_aimesh`), refreshed from the router's AiMesh registry, is now honoured by Gatekeeper, the rules engine,
  Policy Routing and the watchdog.
- **Warden: the WireGuard server is reachable with country blocking or feeds on.** Field report (GT-BE98, v3.6.2): a
  phone on mobile data could not reach the router's WireGuard server. Warden now lets UDP through to the listen ports
  of the enabled WireGuard servers (WireGuard answers only peers it holds keys for) and re-applies when a server is
  switched on or off or its port changes. OpenVPN and IPsec are not exempted.
- **Header on a phone: Reboot and Logout hold still.** The ? / Reboot / Logout buttons are one group that fits beside
  the logo or wraps whole; a live tile spilling past a phone screen no longer shrinks them and lets them spring back.
- **Reaper pages fit a phone.** Under 680 px a settings row is one column and a data table scrolls sideways in its
  own box with its headers whole; every kit page is the width of the screen at 402, 375 and 320 px. The dashboard's
  phone strip matches the one on every other page.
- **Pop-up panels open where you are looking.** Inside the Reaper frame a stock pop-up (the AiMesh client card, for
  example) opened near the top of the page however far down it was scrolled; it now opens centred in the part of the
  page on screen.
- **DNS Director: device names on per-device rules.** The rule list shows the device's name beside its MAC.
- **One MAC-vendor table in the image (3006.102.10).** The web pages' vendor table was a second copy of the
  networkmap one (about 352 KB of flash, its accented names stripped); the web path now points at the networkmap
  table. The 3006.102.8 GPL ships no networkmap table, so those models keep the web copy.

## v3.6.4 — Guest Network Pro through an OpenVPN client has Internet, Rule Status reads VPN routing, device pickers on VPN Director and DHCP reservations

Everything in v3.6.3 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **Guest Network Pro: a network sent through an OpenVPN client has Internet.** Field report (RT-BE86U, v3.6.3): a
  Guest Network Pro network bound to an OpenVPN client from the Network page had no Internet, while a VPN Director
  rule for the same subnet worked. Routing, firewall and NAT were right; the network's DNS was not. Its dnsmasq asks
  the VPN's resolvers from the router itself, and nothing sent those queries into the tunnel (only the WireGuard path
  installs that rule), so they left by the WAN, or down another tunnel whose resolver had the same address. Each
  resolver is now bound to the client's tunnel in the network's servers file (`server=10.9.0.1@tun13`), and dnsmasq
  keeps the capability that binding needs when it reads a servers file.
- **Rule Status: a guest network sent through a VPN is a note, not a red G2.** Same report: the check went red at the
  FORWARD tail for that network although its forwarding was right - its Internet path is the routing table its
  `ip rule` selects, which the check does not read. The walker (v1.11) now reads each rule's input interface: a bridge
  an unconditional rule sends to a table of its own is reported as policy-routed, with the rule, the table and its Kill
  Switch partner named, and is not judged against the WAN path.
- **VPN Director: picking a device fills the Description with its name.** Only while the field is empty or still
  holds the last name filled in, never over typed text; characters the description refuses are dropped.
- **LAN > DHCP: a device list when adding a reservation.** The MAC field offers this LAN's connected devices that
  hold no reservation yet, name and address, sorted by address; picking one fills the address and shows the device's
  name as the host-name placeholder. The stock add row had such a list; the Reaper page did not.
- **Diagnostics v1.3.53: two address-shaped names stay readable.** The report's sanitizer masked the speed-test
  engine's four-part version and a WDS link's interface name (`wds1.1.1.0`) as external addresses; the version
  prints as "v3.8.0 build 235" and WDS names are kept.

## v3.6.3 — Wireless Log names and network types, hardware QoS behind an ISP profile, unsaved-changes cue, the speed test on 3006.102.8

Everything in v3.6.2 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8. Two are for the 3006.102.8 models only: the speed
test setup (the 3006.102.10 models have had it since v3.6.0) and the Wi-Fi start-up script.

- **Wireless Log: your device names, and each network for what it is.** Field report (GT-BE98, v3.6.2): names were
  missing and a main + guest + IoT router read as two guest networks. The page printed only the DHCP lease hostname
  (`*` when a device sends none); it now shows your name for the device first (Devices page, then the client list),
  the lease hostname after. Each box other than the main network carries its Guest Network Pro type (Guest, IoT,
  Kids, VPN ...). On a router whose main network is still on the primary interface (no MAINFH profile) the main
  network is found there instead of being filed under the AiMesh backhaul.
- **Hardware QoS shapes the port under an ISP / IPTV profile.** With `switch_wantag` and an STB port or a WAN VLAN
  tag, `wan0_ifname` is the profile's `vlanNNN` / `brvNNN` device, which the traffic manager refuses, so hardware QoS
  shaped nothing. `hwqos_tm_ifname()` now takes the physical port there (`wan_if_eth()`, as Asuswrt-Merlin's HW AQM
  does since Eric "Merlin" Sauvageau's f5334a33d23); a port that also carries the LAN is still refused.
  `reaper_diag` v1.3.52 section 10 names the same port. The QoS page's "LAN trunk" note shows only for the GT-BE98
  family's vlan4094 jack, not for every VLAN WAN.
- **Internet Connection names the WAN port in use.** Field report (RT-BE88U, v3.6.1): with the cable on the 2.5G port
  the page said "10G WAN/LAN"; it named the model's default port. It resolves the port the way WAN Ports does.
- **WAN Ports tab in router mode.** Same report: the tab was missing because `wlc_band` held `-1`; any value hid it. In
  router mode the dual-WAN flag alone decides; WISP, repeater, media bridge and AP keep the stock rule.
- **System Info: an off radio reads "off".** Field report (GT-BE98, v3.6.1): it showed the markup `<i>off</i>` as text.
- **"Unsaved changes" on the pages that keep edits until Apply or Save.** QoS, Policy Routing, WAN Ports, Wallguard and
  Dreadwatch show "Unsaved changes: N" and a Discard button, as the other Reaper pages do: a QoS rule's × had edited
  only the page with nothing saying Apply was still needed.
- **DNS Director: pick the device from a list.** A picker of connected devices sits beside the MAC box and fills it;
  typing a MAC still works. Offline devices and devices that already have a rule are left out.
- **Dreadwatch names itself.** Its apply message and how-it-works card said Warden; they now say Dreadwatch, in all 25
  languages.
- **Speed test (3006.102.8 models): ASUS's 102_40585 setup.** ASUS retired the Ookla key this line used on 2026-10-01.
  GT-BE98, GT-BE19000, BQ16 and BQ16 Pro get the files the 3006.102.10 models have had since v3.6.0 (Asuswrt-Merlin,
  Eric "Merlin" Sauvageau, 0c5d53820c7): the key chosen by platform, ASUS's quota (100 free tests, then 3 per 24
  hours, once setup is complete; the page says when it is used up) and the engine build 40585 pairs with it.
- **Wi-Fi start-up script (3006.102.8 models): the defaults volume is mounted once.** `hndnvram.sh` mounted it again on
  every call, stacking mounts. The models' platform trees predate the fix (Asuswrt-Merlin, Eric "Merlin" Sauvageau,
  d7c6a53e440, from GPL 102_40585); the build now swaps in that script, and only over the known older copy.
- **Smaller fixes:** VPN Director's client list gives each client a card with its tags on their own line; Wireless
  Settings' band dot is the radio's state, green on and grey off, as on the dashboard; Wallguard and Dreadwatch "Add
  a source" folds Request and the key header away for a plain list and styles the API key field; LAN > VLAN reads
  "In use by Ethernet WAN"; three images are recompressed losslessly (71 KB); the release workflow retries a failed
  artifact download and refuses to publish a partial one.

## v3.6.2 — RT-BE86U keeps 5 GHz after a Guest Network Pro save, API keys inside a source address, review fixes

Everything in v3.6.1 is included. Both lines carry the same changes: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8. Two have an effect on one side only: the
Surfshark handlers exist only on 3006.102.10, and the Wi-Fi driver gate is compiled only for the models in ASUS's own
list (RT-BE86U in this fleet).

- **RT-BE86U: the 5 GHz radio survives a Guest Network Pro save.** Field report (RT-BE86U, v3.6.0): saving a Guest
  Network Pro network left the 5 GHz radio down about half the time - LED off, `wl1` "wl driver adapter not found" -
  until a power cycle. On this model a wireless restart re-runs `init_nvram()`, and ASUS's closed
  `reload_wl_check()` then reloads both Wi-Fi drivers live whenever `ed_thresh_reload` is set: on any difference in
  the stored energy-detect values, not only on a change of ED mode. The drivers now stay loaded unless the ED mode
  (`no_dy_ed_thresh_ctrl`) changed; either outcome is one log line.
- **Wallguard and Dreadwatch: an API key inside the source address.** For suppliers that take the key in the URL,
  type `$APIkey` where it goes (for example `https://threatfox-api.abuse.ch/v2/files/exports/$APIkey/hostfile.txt`)
  and save the key as before. The fetch inserts it %-encoded through the root-only curl config, never on a command
  line. `$APIkey` is the only `$` a source address may carry, and never in the host; keys stay write-only.
- **Wallguard: no abuse.ch templates in "Add a source".** ThreatFox and URLhaus are threat feeds and stay in
  Dreadwatch's templates; Wallguard's form loses its Template row.
- **A source with its API key in a header no longer follows redirects.** curl sends custom headers on every request
  it follows, to any host, so these fetches run with `max-redirs = 0`. A redirect fails with curl error 47, named in
  the Wallguard and Dreadwatch logs. A key inside the address still follows redirects (it rides the first request).
- **MAC address check: a separator out of place is refused.** `isValidMacAddress()` passed 12 hex digits followed by
  a separator and anything after it (the stock loop stopped there unread). It now returns false. On 3006.102.10 the
  AiMesh admin actions that take a node MAC rely on it alone (signed-in admin only); on 3006.102.8 Reaper's own
  check stands there as well.
- **Surfshark sign-in handlers off (3006.102.10).** `surfshark_login.cgi` and `surfshark_2fa.cgi`, new with GPL
  102_40585, sign in to a third-party VPN service, and no shipped page calls them. They are compiled out, as the
  Instant Guard handler was.

## v3.6.1 — no doubled menu after a language switch, English header labels whole, DHCP reservation names, Wireless Log width

Everything in v3.6.0 is included. Both lines carry every change: RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro on
3006.102.10; GT-BE98, GT-BE19000, BQ16 and BQ16 Pro on 3006.102.8.

- **The dashboard never opens inside the settings frame.** Field report (GT-BE98, v3.4.9): after switching the
  language from English to Russian the page showed two menus and two top bars - the dashboard had loaded inside the
  settings shell's content frame, and the shell remembered it in its address, so a reload repeated it. The dashboard
  now takes the whole window when it finds itself in that frame, and the shell opens the dashboard as the whole
  window rather than in the frame.
- **Header labels: English is never cut.** WAN, Mode, Uptime, Firmware, Clients and Mesh Nodes ended in "..." in
  English at 1920 px. Each label now keeps at least its English width; only a translation longer than the English is
  shortened (whole word on hover), and on a narrow window the last labels are hidden whole instead. The Firmware
  label shows the Reaper version (`Reaper_v3.6.1`); the full firmware string is on hover.
- **DHCP manual assignment shows device names again.** Since v3.4.9 the Host Name column of LAN > DHCP Server >
  Manual Assignment read empty for most reservations. Nothing was deleted: the stock page v3.4.9 replaced showed each
  device's name from the client list beside its MAC, and the Reaper page showed only the reservation's own host name
  (field 4 of `dhcp_staticlist`), which most reservations leave empty. A reservation without a host name now shows the
  device's name there in grey (your name for it, else the detected one). Display only: the saved list and the CSV
  export are unchanged.
- **Wireless Log stays inside the page.** Field report (v3.5.0): client rows ran past the page edge. A client's IPv6
  addresses printed as one unbroken line; they now print one per line, the Name column keeps a readable width, and
  long values wrap at spaces.

## v3.6.0 — Asuswrt-Merlin 3006.102.10 (ASUS GPL 102_40585) for four models, custom-script output kept, your own Wallguard and Dreadwatch sources, Bastion

Everything in v3.5.0 is included.

- **New base for the RT-BE96U, RT-BE86U, RT-BE88U and GT-BE98 Pro: Asuswrt-Merlin 3006.102.10 (ASUS GPL 102_40585).**
  The Reaper series was rebased from
  `3006.102.8-beta2` (`a7ebfa133a`) onto Merlin `main` at `ca72a61f8bc` (untagged upstream). The firmware line is
  now `3006.102.10_Reaper_v<X>`; image names carry `3006_102.10`. Every Reaper change was replayed; where upstream
  had fixed the same defect its fix was kept - the `asus_openssl_crypt` injection (C6), IPsec profile parsing
  (H6/M2) and the miniupnpd 2.3.10 carry now come from upstream. A file-by-file audit of the result against the
  pre-rebase tree found the Reaper fixes the replay had undone (four shipped stock pages, the multi-WAN DNS check)
  and restored them, and seven stock pages Reaper deletes (app installer, AiCloud / WebDAV, the AiDisk wizard,
  AiProtection groups, Alexa / IFTTT) stay deleted - the rebase had re-created them. The AiMesh MAC checks are
  upstream's `isValidMacAddress()` now, hardened to refuse any character but hex digits and separators. The patch series is regenerated from the new base: 855 patches, numbered from `0001`.
- **GT-BE98, GT-BE19000, ZenWiFi BQ16 and ZenWiFi BQ16 Pro stay on 3006.102.8.** ASUS has not published a 102_40585-era GPL for them, and the
  40585 source calls closed components their 102_39274 / 102_39256 releases do not have (the clean-room build
  stopped at `MISC_INFO_WIFI_GEN`). Their v3.6.0 is built from the 3006.102.8 base, image names `3006_102.8`,
  from the `Dev-102.8` branch, and carries every Reaper change below; what they do not get is the new base and
  the items marked for the 3006.102.10 models. `isValidMacAddress()` is hardened the same way on both bases.
  They move to the new base when ASUS publishes one.
- **libnvram / libwlcsm: ASUS's 40585 pair.** Same netlink socket-leak fix as the 42015 pair Reaper carried since
  v3.1.8, plus ASUS's caller check in `nvram_set()` for `sshd_enable`, `sshd_port`, `sshd_pass`, `sshd_authkeys`
  and `ookla_quota`. On the RT-BE96U a root shell's `nvram set` of those keys still works (tested on the router);
  every Reaper writer of them is httpd or rc either way. GT-BE98, GT-BE19000, BQ16 and BQ16 Pro keep the 42015
  pair: their platform trees predate the caller check.
- **OpenVPN server certificates on Easy-RSA 3 (3006.102.10 models).** On OpenSSL 3 builds 40585 stages `easyrsa` and no `pkitool`. The
  server-certificate repair imports the CA the router already holds into a fresh PKI and issues the server leaf
  with easyrsa; `reaper_verify` (ovpn-pki) runs the first-time and the repair chains on the image's own openssl.
- **Custom scripts keep their output and say when they fail.** rc runs `/jffs/scripts/*` as before, but under a
  watcher: the first 64 KB of a script's output is kept in `/tmp/reaper/script-<name>.log` (last run) and one
  syslog line reports a non-zero exit with the last thing it printed. A script with Windows line endings is named
  as such. `reaper_diag` v1.3.51 section 13 reports each script (executable, CRLF, last outcome).
- **Wallguard and Dreadwatch: removable built-in lists, your own sources, API sources.** Every list can be removed,
  including the ones the router sets up; your own lists are a text list at an `https://` address or a supplier's
  API (GET or POST, a JSON field, one header). API keys are write-only (`/jffs/wallguard/keys`,
  `/jffs/rwarden/dnskeys`, root 0600) and reach curl only through a root-only config file. Dreadwatch fetches
  through Wallguard's code path.
- **Bastion.** The menu that holds Warden, Dreadwatch, Wallguard and Encrypted DNS is named Bastion; the Warden tab
  keeps its name. The four tools no longer gate each other: Dreadwatch runs without Warden.
- **WAN 802.1Q only where the firmware can tag the WAN.** GT-BE98, GT-BE19000, BQ16 and BQ16 Pro build without
  Multi-Service WAN, so the switch was dropped on save, the router rebooted and came back with no connection. The
  page now shows the switch only with `mswan` support and points the others to LAN > IPTV (Internet VID / PRIO).
- **Backups carry every option and keep the DDNS hostname.** The settings file now includes Wallguard and
  Dreadwatch's sources; a restore no longer brings Wallguard back on with no lists. The hostname is no longer
  blanked (Reaper has no ASUS DDNS, so every hostname is the operator's own).
- **Browsers see a new page after a flash or a setting change.** Every ETag carries the build, stylesheets and
  Reaper scripts answer `Cache-Control: no-cache`, and a page with server-side values gets no ETag.
- **Settings written into page scripts are escaped** (`nvram_get_js`): a value holding `'` or `\` can no longer end
  a script string early on Reaper pages.
- **Translated labels fit.** A label too long for its space is shortened with "..." and shows the whole word on
  hover; only shortened labels get the tooltip.
- **Wireless Log:** one box per network inside each radio (main, guests, the AiMesh backhaul), named.
- **Fixes:** the Internet Speed Test tab opens at once under the Reaper shell (it waited ~5 s for a stock menu
  height; 3006.102.10 models); rwatch stands down during a firmware upgrade (a tick in the upgrade's teardown reported the missing
  firewall chains as a failure and restarted rpunctd); USB start no longer logs a failed `tfs_linux` modprobe on
  4.19-kernel models (3006.102.10 models); httpd bounds the model name it lower-cases for the product image; the Feedback page's
  Inner Version follows the running image instead of the image the router was first set up on; the About page
  reads the base version from the firmware.

## v3.5.0 — Wallguard fixed and explains itself, System Log filters, Security Review rules list, VLAN tab back, fixes from Asuswrt-Merlin

Everything in v3.4.9 is included.

- **Wallguard builds its block table again.** The router's BusyBox `flock` has no wait option, so in
  v3.4.9 every table build and fold failed at once: no list was ever blocked and the page kept saying
  the lists were downloading. The locks now poll; Warden's counter locks, which had the same flaw, poll
  too. The **HaGeZi Threat Intelligence** preset now fetches the *Medium* list - the full list (about
  2.1 million names, 43 MB) is larger than one list or the table may be, so it could never load; a
  profile that had it keeps it.
- **Wallguard says why it cannot work.** A list whose server Warden's router-traffic filter drops (a
  picked country, the ban list or a threat feed) reads *blocked by Warden (FR)* on the page, with the
  address and the three ways out on hover, and the log line names the same. When a firewall rule sends
  devices' DNS straight to another server (a Service Intercept rule, DNS Director), an amber banner says
  so: those lookups never reach the router, so Wallguard and Dreadwatch cannot see them. The build log
  reports the table's total instead of the last list's count.
- **System Log: Find and Exclude take comma-separated lists, and Saved exclusions keep yours.** Find
  shows a line holding any of its words and Exclude hides a line holding any of its words (case is
  ignored). *Saved exclusions* is your own version of the stock `logFilter.json`, which is part of the
  read-only image: one entry per line, kept in `/jffs/reaper/logfilter` (64 entries of up to 128
  characters, editable over SSH too) and carried by the Reaper settings file; *Add the Exclude words*
  moves the Exclude box into it. Only the view changes - the log file, Save and a remote syslog server
  still get every line. Guide 2.12.
- **Security Review: one bar for the rows you tick, and the watch rules as a list.** Accept, ignore, or
  watch size and date only for every ticked row at once; the rules list has Delete, Delete selected,
  Delete all and an Add form (a new rule goes first; the first matching rule wins), with the raw text
  behind *Edit as text*. A JFFS-backed setting that ASUS's prebuilt device discovery rewrites as
  writable by everyone is put right on each watchdog tick, so the review and the dashboard no longer
  flag it for good.
- **LAN › VLAN is back on every model with guest/VLAN networks.** A v3.4.9 menu change had inverted
  stock's test and hid the tab; the VLAN Switch and VLAN Profile pages (per-port access and trunk) ship
  again.
- **AiMesh backhaul parking: no park/hold loop, schedules respected, the card works again.** With a
  radio's primary parked its client networks read as down, so the hold fired over and over (RT-BE88U
  field report); it now acts only on radios whose primary is up, and a radio with a Wi-Fi schedule is
  never parked. The parking card on Wireless › Wireless Quality showed only a dash when the reason text
  held an apostrophe; it reads the text safely now.
- **Diagnostics report v1.3.50:** the "store in RAM" warning no longer counts the platform's own
  defaults volume.
- **From Asuswrt-Merlin (Eric "Merlin" Sauvageau),** carried unchanged after checking that none was
  already fixed another way: the **CA bundle** (Mozilla data of 2026-10-21 - Entrust Root CA, ePKI,
  Atos TrustedRoot 2011 and SecureSign Root CA12 out); **DNS over TCP from guest/VLAN networks to the
  router** (by dave14305 - truncated and large DNSSEC answers failed there; Reaper adds the same rule
  for IPv6); **wanduck's listening sockets close when it starts another program** (by Jacopo Labardi);
  miniupnpd treating **`MX: 0` as invalid** (CVE-2026-107159, by Thomas Bernard - compiled out in this
  build's configuration, carried to match upstream); **urlfilterd bounding the packet data it searches**
  (from ASUS GPL 102_40585 - the daemon is not started in this image); and OpenSSL 3.5's build dropping a
  deprecated option.

---

## v3.4.9 — Wallguard ad blocker, Encrypted DNS for devices, Reaper-native settings pages, Dreadwatch on free lists

Everything in v3.4.8 is included.

- **Wallguard: an ad and tracker blocker in the router's resolver (Warden › Wallguard).** Block lists
  (HaGeZi, OISD and up to 8 of your own; hosts, plain-domain and `||name^` formats) compile with
  `wallguardc` into one table every dnsmasq instance maps and shares - a million names in about 12 MB
  once, swapped in place without a DNS restart. A listed name, and its subdomains where the list says
  so, is answered `0.0.0.0`/`::` or NXDOMAIN; every name of an answer's CNAME chain is checked, so a
  tracker hidden behind a site's own name is caught. **Profiles** per device (by MAC) or per guest/VLAN
  network: *Bypass*, stricter lists, **blocked services** (about 45, by name), **schedules** for them
  and **safe search** (Google, Bing, DuckDuckGo, YouTube Restricted Mode). *My rules*, **Unbreak** (the
  names a device was refused in the last 15 minutes, allowed for 24 hours or always), **Why?**, **Pause**
  and an opt-in live view of all lookups (RAM only, off by itself after an hour). Only blocked lookups
  are recorded, under the list entry that matched. The router's own answers (local names, `address=`,
  Dreadwatch) win. Off by default. Guide 4.3.3.
- **Encrypted DNS for devices (Warden › Encrypted DNS).** `rednsd`, a DNS-over-TLS server on port 853
  of the LAN networks with the router's certificate, so a device encrypts its lookups to the router and
  Dreadwatch, Wallguard and DNS Director still apply: Android Private DNS, an Apple configuration profile
  limited to your Wi-Fi names, systemd-resolved. Each device is judged by its real address. **Block
  encrypted DNS that goes around the router** (a second switch) rejects DNS-over-TLS and DNS-over-QUIC
  (TCP and UDP 853) to any other server and HTTPS to the known public DoH resolvers (a shipped seed plus a
  maintained list, refreshed nightly), and answers their names NXDOMAIN; browsers on automatic DNS fall
  back to the router. A device set to one named outside provider has no DNS while the block is on (the
  page says so). Both off by default. Guide 4.3.4.
- **Reaper-native settings pages: System, LAN, WAN, VPN, Parental Controls, the logs and tools.** Pages
  on Reaper's component kit (`www/reaper/rp.js`, `rp.css`, one menu model in `menu.js`) replace the stock
  ones for System (with SNMP and Tweaks), the System Log group (log, wireless log, leases, routes, port
  forwards, IPv6, analysis, netstat, wake on LAN), LAN (DHCP, switch), WAN (Internet, NAT, DDNS, IPv6
  setup, IPTV, DNS, Smart Connect), VPN (status, VPN Director, server, client, Tor) and Parental Controls
  time scheduling. Each was compared field by field with the page it replaces (posted names and values,
  the stock validations); a stored password, key or pre-shared key is never placed in the page source -
  it shows as `********` and posts only when retyped. **Behaviour change:** the 66 stock pages these
  replace no longer ship; their URLs (bookmarks, add-ons) bounce to the Reaper page.
- **Dreadwatch: free lists after abuse.ch closed its keyless feeds (HTTP 410).** Reaper's Basics (one
  built-in row: the URLhaus mirror, phishing and C2 lists plus a frozen snapshot of the last keyless
  ThreatFox list, 21 October 2026) and optional crypto-mining, ransomware, CERT Polska and Threatview
  lists. The name limit is filled in priority order, Basics first, up to 1,000,000 names with a
  free-memory guard; each list is checked by dnsmasq before it is installed, over-long and
  parent-covered names are dropped, and the page names any list left out. The built-in never-block
  names are now one-time entries in the *Never block* box that you can remove. Guide 4.3.2.
- **Dreadwatch: the list is held once, however many networks the router runs.** Every dnsmasq instance
  (the main one and each guest or VLAN network's own) loaded the threat list for itself, about 54 bytes
  a name in each plus the 21 MB text include in RAM; on an RT-BE96U with four instances that was the
  largest user-space consumer, and the RT-BE86U has 1 GB. The list is now compiled with Wallguard's
  compiler (`wallguardc build --subtree`, one list per feed) into one table, `/tmp/reaper_nx/threat.db`,
  12 bytes a name, which every instance maps read-only from the same file (`dnsmasq --reaper-nx-db`);
  the include shrinks to two lines. The answers are unchanged: NXDOMAIN for a listed name and its
  subdomains, the router's own `address=` or `local=` entry winning where it covers a longer name,
  Dreadwatch ahead of Wallguard. Each hit record now names the feed, so the per-feed counters no longer
  read the text list. The compiler checks each new table before it is installed; a missing or damaged
  table blocks nothing and is logged once. The `/jffs` copy is `dns.k.gz`, rebuilt into the table at
  boot; `dns.nx.gz` is still written so a downgrade keeps blocking. Guide 4.3.2.
- **Port Trigger and the URL filter work again; Port Trigger on no longer costs the LAN its internet.**
  The `TRIGGER` and `webstr` iptables extensions had been dropped from the build in 2026-07 while the
  kernel and rc kept using them. With Port Trigger on, rc's `-j TRIGGER` line made the whole nat restore
  fail, so after a reboot there was no masquerading; the URL filter's `-m webstr` rules failed the same
  way. Both extensions are back.
- **ASUS DDNS (asuscomm.com) is removed.** **Behaviour change:** a saved ASUS DDNS setting is switched
  off once at boot, with a log line; the DDNS page offers the other providers. Separately, with Warden's
  router-traffic filter on and the United States blocked, the DDNS and Let's Encrypt hosts (both US) were
  dropped, so the certificate stayed *Unknown or processing*; they are now whitelisted once while a DDNS
  certificate is in use.
- **Security Review: Reaper's own protections are watched.** Besides the exposure settings, the
  review now lists Warden (switch, feeds, country list, self-filter, direction), Dreadwatch (switch,
  feeds), Gatekeeper (switch, default, captive page), Wallguard, the rules engine, policy routing and the
  Encrypted DNS server — a protection turned off is a change like any other. A setting that an accepted
  baseline predates (this update, or a later one that widens the list) is adopted into the baseline as
  it stands, with one log line naming it, and a setting the firmware stops watching (renamed or dropped)
  is retired from it the same way, so an upgrade never alarms by itself. A file or cron entry that
  disappears is still a change. Guide 4.1.1b.
- **Security Review: select several rows and act once.** Owner request: a checkbox on every row and a
  select-all, with one bar of actions for the selection - Accept, Existence only, Ignore and Ignore
  folder, each offered only when it fits every selected row (a greyed one says why on hover). Accepting
  a selection is one request, one audit record and one accept-log line naming the items, instead of one
  of each per row; an item that is no longer listed refuses the whole selection and nothing is written.
  The rules for Existence only / Ignore are saved once, ahead of the existing rules, without duplicates,
  and a save that would pass 100 rules or 8 KB is refused before it is sent. At most 100 rows at a time.
- **Long-Term Storage: new rows, and every write on the USB volume through one no-follow writer.** Rows
  for Wallguard's lists (USB only: kept on the volume and rebuilt from it after a reboot, no download),
  Wallguard's and Dreadwatch's blocked lookups and Encrypted DNS activity. A USB store is a volume other
  people can write (guest shares map to the admin account), so a root write by path could follow a
  planted link: device, channel and syslog history, incident dumps, the audit log and the traffic
  database now go through `rstore` / `reaper_store_io` (each level opened without following links,
  temp file and rename), same rings and rotation.
- **Field and owner fixes.**
  - **Test images that could not be flashed said nothing.** Stray backup files in `www/` grew the
    RT-BE96U rootfs past its flash slot; the flasher refused the image and the router rebooted on the
    old firmware while the Firmware page reported success. The build now fails on stray `www/` files and
    on an oversized rootfs, and httpd and the Firmware page report a refused upload.
  - **Roaming Assistant could not be switched off** (GT-BE98): *Disabled* hid the input carrying the 0
    and Apply skips hidden inputs. A Time Scheduling edit could also drop out of Apply; both fixed.
  - **Warden threat domains on/off took effect only at the next dnsmasq restart** - the restart was
    requested from inside the running service and dropped; dnsmasq is now restarted directly.
  - **IPsec:** `/jffs/ca_files` and strongSwan's `private/` are root's alone (0700), enforced at boot and
    every IPsec start; the scripts there were rewritten world-writable and run as root on every start.
  - **Parental Controls:** a device with no time window listed after an *Internet only inside* device was
    blocked all day (a rule type carried over between devices).
  - **VPN:** `bcrelay` no longer starts for the default PPTP broadcast setting; the PPTP/L2TP client with
    MPPE-128 refuses PAP, CHAP and MS-CHAPv1; a WireGuard server peer switched off loses its policy rule
    at once instead of at reboot.
  - **DNS Director's DNS-over-TLS block covers UDP 853** (DNS-over-QUIC went around it).
  - **UPnP:** a port-mapping description a LAN client writes is escaped for the page's script, so a
    `</script>` in it can no longer end the element.
  - **Samba:** no `use spnego` / `auth methods` lines (removed in Samba 4), no quota lookups
    (`sys_path_to_bdev() failed`), no "smbpasswd did not exist" line at each start.
  - **Devices and Gatekeeper lists sort** by any column (a second click reverses; remembered per
    browser), one sorter in the kit. **Gatekeeper's connection type** comes from the Devices page's data,
    in its order (MLO, wired, band).
  - **Connections:** the flow detail panel keeps its width on long names (title and destination cut with
    an ellipsis, shown whole on hover; the ACCELERATED badge always fits).
  - **USB Applications:** USB Application is the first tab and USB Disks the last; a page opened from the
    application list highlights its tab.
  - **AiMesh:** the "feedback" link after a failed node join opens the Diagnostics page (it pointed at a
    stock page Merlin's build removes).
- **Wireless Scheduler with AiMesh backhaul parking: networks come back on schedule.** Field report
  (RT-BE88U): the scheduler turned the networks back on at the end of their off window and logged it,
  but no SSID was broadcast until a reboot. Backhaul parking (off by default) keeps each radio's
  backhaul carrier down while no node is paired, and the scheduler's turn-on was never proven to work
  under a parked carrier. Parking now holds every carrier up while a network that is switched on in the
  settings is down on the air - a schedule's off window - so the turn-on runs as on stock firmware, and
  parks again a minute after every network is back. One log line each way (`amaspark`).
- **Review 2026-10-24: one high and three medium findings fixed.** An adversarial review of every
  pending line (resolver, daemons, rc, httpd, build, the new pages). (1) **An apply is a POST.** The apply
  pages (`start_apply.htm` and its kin) and `apply.cgi` refuse `action_mode=apply` on a GET; the form
  pages had read a GET's query the same as a posted form, and the Reaper shell framed any `.htm` page with
  any query same-origin, so one link opened by a logged-in admin could write the configuration. The shell
  now frames `.asp` pages only, a query allowed for Reaper pages alone; the firmware check and upgrade
  GETs and the ASUS app are untouched. (2) **Wallguard records the list entry, not the name asked.** A
  blocked-lookup record carries the entry that matched (`doubleclick.net`, not `x7f3.doubleclick.net`),
  and the 15-minute fold keeps the 200 busiest names and devices, so a device inventing names can no
  longer grow `/jffs/wallguard/counters` without bound. *Most-blocked names* and Unbreak show the entries
  that block, and Allow in Unbreak allows that entry; the Live view still shows names as asked. (3) **The
  cross-site guard over plain HTTP.** Browsers send neither Referer nor Sec-Fetch-Site on a cross-site
  navigation to a private address over plain HTTP, which the shipped default serves beside HTTPS; a
  header-less browser request on the HTTP listener is now cross-site (curl and scripts still pass, HTTPS
  unchanged). (4) The guard's AiMesh onboarding exception reads its query decoded the way the CGI parser
  does, so an encoded key name no longer slips past it. Guide 4.3.3.
- **Review 2026-10-24: the thirteen low findings, five correctness slips and the performance items.**
  The Encrypted DNS server asks for an oversized answer over TCP without stalling other devices, counts
  its per-device connection cap by the device rather than by address, makes room for a new connection
  when its table is full, and stops rather than keep root if the unprivileged account were missing. The
  DoH address list is validated the way the kernel reads it, and one rejected entry no longer stops the
  rest from loading. The Security Review reports a cron line hidden under a Reaper job name (it compares
  the command, not just the name). Wallguard's fold, the Dreadwatch collector and the watchdog refuse a
  directory, link or pipe planted where they read. The Wallguard save checks read each line whole, the
  Encrypted DNS status can no longer be overridden by its own status file, a 253-character Network Tools
  target runs whole, the Wallguard page keeps the Pause and Assign targets across its refresh, and a Save
  on the Encrypted DNS page that changes nothing no longer restarts the server. Performance: the nightly
  threat-list update does its parsing, filtering and counting in one pass each and no longer sorts the
  whole list or re-parses the bundled ThreatFox snapshot every night; the threat table is rebuilt at
  boot in the background, so DNS comes up 15 to 20 seconds earlier and the list takes effect once the
  table lands; a history ring is trimmed once per tenth of its length rather than rewritten on every
  append (about 2 GB a day of flash or USB writes less); the Security Review reads its settings in one
  call instead of 37; the settings shell no longer loads jQuery and the stock state script (about 320 KB
  per visit); and the Wallguard, Encrypted DNS, Log, VPN, IPv6 and Internet pages poll less often, only
  the open tab, and not at all while the tab is hidden.
- **Review 2026-10-24: the remaining quality items; a smaller image.** The image no longer carries
  Reaper's script and style comments (a build step strips them from the staged pages only; about 300 KB,
  40% of the settings shell), and 82 dictionary entries nothing used are gone from every pack. Helpers
  that up to 20 pages each carried byte for byte now live once in the kit script, and 33 style rules
  repeated across 3 to 26 pages once in the kit stylesheet (about 38 KB of page source, served once and
  cached). Files no supported model uses leave the image after the build (ADSL and unused PHY firmware,
  headers, kmod's binary indexes, unlinked libraries; about 2 MB - the RT-BE96U rootfs had come within
  1 MB of its flash slot). Dead code, unused styles and a second support-table request on the dashboard
  are gone; Wallguard and Encrypted DNS leave an unchanged config file alone; httpd keeps one page table
  for removed and superseded pages. Every page was compared before and after in a browser engine with
  the router's own settings: same document, same posted fields, same styles.
- **Wallguard and Encrypted DNS: hardened before release.** A failure-mode review of both features:
  - **Lists after a reboot.** When every list download failed (a router that boots before its
    internet connection is up), Wallguard built a table holding My rules alone, and every retry only
    looked for a missing table, so nothing on the lists was blocked until the 05:15 update. Such an
    update now leaves a mark, and the lists are fetched again when the WAN comes up and every
    10 minutes until they arrive.
  - **Memory.** The lists held in RAM stay under 96 MB together, and none is downloaded while less
    than 160 MB of memory is available. A list that would pass either limit is not taken, the copy
    already held stays, and the log says why. Long-Term Storage can keep the lists on USB instead.
  - **Hung USB disk.** The page's statistics no longer wait on the USB volume: blocked-lookup history
    is queued and written by one background writer, so a slow or hung disk cannot freeze the web
    interface. Two folds of the counters can no longer run at once and lose records.
  - **Encrypted DNS address list.** Every entry becomes an HTTPS refusal for the whole network, so a
    range wider than IPv4 /24 or IPv6 /48 is refused, and the IPv6 part stops at its set's size, so a
    long list cannot slow a firewall restart.
- **Diagnostics report v1.3.46 to v1.3.49.** v1.3.46 reads Dreadwatch's compiled table: the name count,
  the gzip copies, the table's size and how many dnsmasq instances map it, with a finding when names are
  counted but the table is missing; v1.3.47 reads that copy's time with `date -r` (this busybox has no
  `stat`); v1.3.48 reads the settings once instead of seven times and counts the log in one pass (about
  15 s instead of 17 to 18 s); v1.3.49 says in section 5 when `/jffs/configs/dnsmasq.conf` replaces the
  generated DNS and DHCP config (an add-on removed without its cleanup leaves one, and it survives every
  flash) and when a local upstream in the live config has nothing listening, each with a finding.
- **Dictionaries.** Against v3.4.8: 1,425 tokens added and 2 reworded in all 25 packs, translated, and
  78 removed (lockstep 8850).

---

## v3.4.8 — Dreadwatch, Security Review watch rules, the latency and loss chart, security-review fixes

Everything in v3.4.7 is included.

- **Dreadwatch: threat domains on their own page, with counts.** Reviewer feedback: name blocking
  (dnsmasq NXDOMAIN) and address blocking (`ipset` drops) are different enforcement points, and a block
  whose effect cannot be measured cannot be trusted. The v3.4.7 card left the Warden page for a new tab,
  **Warden › Dreadwatch**, with its own feeds table, status and counters. dnsmasq gained two Reaper
  options: `reaper-nx=/name/` (answered like an answer-less `address=`, but flagged as Dreadwatch's)
  and `reaper-hitlog=PATH`, which records each NXDOMAIN answered from the list as time, asking client
  and the listed name — at most 50 records a second and 256 KB between collections, the excess counted
  as *Not recorded*; ordinary lookups are never recorded and nothing goes to syslog per lookup. Warden's
  15-minute job (and each page refresh) folds the records into `/jffs/rwarden/dns.counters`: total since
  reset, per feed, the top 100 names and devices; the newest 500 lookups stay in RAM. The page adds a
  self-test (one query to the router's resolver, NXDOMAIN expected), a reset, and a coverage card (DNS
  Director forcing, the Firefox DoH canary). **Needs Warden on**, as before. **Behaviour change:** the
  list's `/jffs` copy is now `dns.nx`; the v3.4.7 `dns.cache` is replayed only when no `dns.nx` exists
  and is removed once one is written, so a downgrade rebuilds its list at its first update. Guide 4.3.2.
- **Security Review: watch rules, per-item accept, an acceptance log.** Reviewer feedback: expected
  `/jffs` churn turned every run into the same list. Rules in `/jffs/reaper/review/rules` (`hash`,
  `meta`, `exist`, `ignore` and a glob, or `cron:` / `nvram:` patterns; first match wins, 100 at most)
  are applied by one awk engine to both the live inventory and the baseline, so an ignored path is
  never reported as removed and a changed mode is a grey *rule changed* row, not a change. Each row
  gets Accept, Existence only, Ignore and Ignore folder; Accept all stays. Every acceptance and rules
  save is audited, logged with counts and up to 20 items (`reaper-audit: review …`) and appended to
  `/jffs/reaper/review/accept.log` (200 kept; the card shows 10). The rules survive updates and ride
  the settings export (`rwatch_rules`, validated on import). Guide 4.1.1b.
- **Traffic Analyzer: latency and loss get their own chart, with a real right axis.** Reviewer
  feedback: latency showed only on the history windows, under a *Latency (right axis)* legend with no
  right axis. A **Latency & loss** card under WAN throughput now draws round-trip time (left, ms) and
  the one-minute loss (right, %) on every window; live it samples on each poll and holds the last reply
  until the next 5-second probe, so the line is continuous, and on history a period with no reply is a
  gap. `rtrafd` publishes each probe's sequence number and result (`seq`, `last_us`) for this. The WAN
  throughput chart is back to its two traces. Guide 4.7.1.
- **Warden: the abuse.ch feed hosts are whitelisted once.** `urlhaus`, `threatfox` and
  `feodotracker.abuse.ch` are Fastly anycast names answered from `151.101.2.49`, `.66.49`, `.130.49`
  and `.194.49`, inside the United States country list — the v3.4.7 ipdeny failure with US in place of
  FR. The four addresses are added like the ipdeny entry: only those missing (bare or `/32`), appended,
  logged, under their own one-time marker, so a deleted entry is never put back. Guide 4.3.1.7.
- **Security review 2026-10-20: one medium and five low findings fixed.** IPv6 device names now honour
  dnsmasq's hosts-clash rule, so a LAN device can no longer have its IPv6 address served for the
  router's or another device's name (F-1; it was opt-in). The Connections page's name table ignores
  DNS replies from LAN hosts that are not a resolver the router knows (DHCP-advertised, or one it
  forwards to), and its backfill only accepts the answer to the question it asked (F-2, F-3). The
  session cookie carries `SameSite=Lax` (F-4). The public-build workflows pin every GitHub Action to
  a commit SHA (F-5). **Behaviour change:** a device held by Gatekeeper now gets every name answered
  with the router's own address by a resolver of its own on port 5300 (run under its own name, so a
  dnsmasq restart leaves it alone), so the sign-in sheet still appears but nothing can be looked up
  or tunnelled (F-6). Detail in REAPER-FIXES; guide 4.2.6, 4.2.8, 4.14b.
- **No file or folder under /jffs stays writable by every user.** Field (RT-BE88U): the v3.3.8
  umask fix only shaped new files; anything created earlier kept 0666 through every rewrite, and a
  full-backup restore brings old modes back - 250+ entries on the reporting box, among them
  `/jffs/nvram/sshd_authkeys` (dropbear's authorized keys), the VPN and HTTPS private keys, the ACME
  account and the rule lists. dnsmasq, avahi and lldpd run as `nobody`, so one compromised daemon
  could plant an SSH key and become root. At every boot, right after /jffs is mounted and before
  anything runs from it, the "other" write bit is removed from every regular file and folder on it
  (symlinks never followed, FIFOs and sticky shared folders left alone, one log line with the count;
  `reaper_jffs_perm_sweep`, `rc/ubifs.c` / `jffs2.c`). The Security Review lists any entry that has
  it again (the card and the dashboard, one log line per change of the count). **Behaviour change:**
  an add-on that relied on a world-writable file or folder under /jffs needs its own owner instead.
- **Diagnostics report v1.3.42 to v1.3.45.** Section 14b gains the Gatekeeper sinkhole (pid, port,
  redirect rule counts); section 14 a Dreadwatch line: blocked lookups in total and per feed, not
  recorded, devices, pending hits and each feed's last result — counts only. A finding notes a list
  that predates counting. v1.3.44 reads a missing hits file as 0 instead of printing a shell error;
  v1.3.45 counts files and folders under /jffs any user can write (section 3, a finding when not 0).
- **Dictionaries.** 71 tokens added and 2 reworded in all 25 packs, translated (lockstep 7503).

---

## v3.4.7 — security review and threat domains, login watch, the pinned USB store, device presence

Everything in v3.4.6 is included.

- **Security review (new, off by default).** The self-monitor can now watch for drift: `/jffs/scripts`,
  `/jffs/configs` and `authorized_keys` by content hash, the other `/jffs/.ssh` files and `/jffs/addons`
  by size/date, every cron entry that is not Reaper's own, and the exposure settings (NAT, forwards, DMZ,
  UPnP, remote web, SSH, Telnet, custom scripts, WAN DNS, remote syslog, cloud sync). Nothing is reported
  until **Accept current state as baseline** on Firewall › Status; afterwards each change set is listed on
  that card, logged once (`rwatch: security review:`) and shown as an amber dashboard bar until accepted.
  Advisory end to end: nothing is undone and no failure is declared. Baseline at
  `/jffs/reaper/review/baseline` (carried by the full backup); switch `rwatch_review`; report served by
  `reaper_watch.cgi`. Section 2.9 of the guide.
- **Security Review on the Security Posture card.** A sixteenth posture row, paired with Warden:
  amber *Disabled*, amber *No baseline* while the switch is on but nothing has been accepted, green
  *Baseline* (accepted, nothing unreviewed, last check time), red *Review* with the counts of changes
  and login notices. Painted from the same cached report the dashboard bar reads; the row opens the
  Status tab. After a boot, while no report exists yet, the row shows *Baseline* in amber and both
  pages say that the first check can take up to 10 minutes (the boot grace plus the next tick).
  The diagnostics report (v1.3.41) gains the review's state and the threat-domain list
  state in section 12 and 14, with a finding when changes or login bursts are unreviewed or a list is
  switched on but not loaded (counts only, never the sources). Backups: the switches and the exemption
  list ride the settings export; the accepted baseline and the domain cache ride the full backup.
- **Security review: failed-login notices.** Ten or more failed SSH (dropbear) or web-interface
  (httpd) logins from one source inside one 5-minute check become a notice on the review card and
  one log line per source per hour; Accept clears them. The self-monitor reads the system log from a
  byte cursor and reads the rotated file's tail first when the log shrinks. Advisory only.
- **SSH over IPv6 from the internet is rate-limited.** The stock brute-force guard is IPv4-only and
  the IPv6 rule for a WAN-open SSH port was a plain accept, at two sites in `rc/firewall.c`. One
  helper now writes two `-m recent` rules ahead of that accept at both: the sixth new connection
  from one /64 inside 60 s is dropped (`--update`, so a flood keeps its own block fresh). `xt_recent`
  is built into this kernel. WAN only (`sshd_enable` 1 with the IPv6 firewall on); no switch.
- **Warden threat domains (new, off by default).** URLhaus and ThreatFox host names, from abuse.ch's
  public hostfiles, become `address=/host/` lines in `/tmp/rwarden/dns.conf`, included by every dnsmasq
  instance (main and each guest/VLAN network) — a lookup of a listed name or anything under it is
  answered NXDOMAIN. Downloads with the nightly feed update (or Update now), keeps each list's previous
  download on a failed fetch, caps at 100,000 names, never blocks the feed hosts, your NTP, DDNS and
  DNS-over-TLS names, the LAN domain or the names you list; restarts dnsmasq once only when the list
  changed; `/jffs/rwarden/dns.cache` replays at boot. Only devices resolving through the router are
  covered (DoH, own-DNS and VPN clients are not). Keys `rwarden_dns`, `rwarden_dns_feeds`; list
  `dnsallow`. Guide 4.3.2. Also: the country-list fetch is now redirect-pinned to https like the
  threat feeds, and the self-monitor's loopback-DNS check retries once before declaring a failure.
- **Warden: the country-list host is whitelisted once.** `www.ipdeny.com` (51.15.12.186) is hosted in
  France; with FR selected and the router-self filter on, Warden dropped its own list downloads, the
  15-minute update budget ran out and countries added after that never loaded (27 of 79 on the reporting
  box, shown as blocked). The address is added to the whitelist once, visibly and removably; the update
  now logs a country that has **no** data as *NOT blocked* and names every such country in one closing line.
- **Devices page: presence behind an AiMesh node.** A client the node left out of its client list read
  *Wired* and stayed *connected* for the bridge's 5-minute ageing after it left. A radio-port or backhaul
  sighting older than 90 s is no longer presence; an unlisted client behind a wireless backhaul reads
  *Wi-Fi via that node*. Cabled devices on the router's own ports keep the full ageing. The page also
  refreshes on its own now, every 15 seconds while it is visible and never under an open dialog or a rename
  in progress; it used to fetch once.
- **AiMesh channel fit: the node's backhaul stayed off; unknown DFS status counts as DFS.** Owner (RT-AX92U
  node, v3.4.6): the node drops channels 116–128 on its 30-minute radar lock-out and, being 160 MHz wide,
  cannot hold 100/160 then; the fit rated 100/160 usable under the 80 MHz cap and read the router's own
  cleared DFS block as non-DFS. A node that does the width now needs the whole channel, flag 4 in the
  controller's list is DFS, and a channel a node stops listing is held for six hours (confirmed on the
  owner's mesh: the 5 GHz backhaul up on 149/80 from boot). Region-neutral: when the router's own entry is
  missing from the mesh channel lists an undetermined channel is no longer treated as radar-free, so the fit
  cannot re-allow or move onto a DFS channel on a guess; it holds and says why.
- **Front-chain watchdog names the rule.** A `front-chain-drift` now logs the offending rule text (for
  example `-A FORWARD -i tailscale0 -j ACCEPT`) and the fix; built-in targets listed in
  `/jffs/reaper/front_exempt` are ignored and logged (listing `ACCEPT` there exempted every blanket accept).
  Guide 2.9 shows how a script inserts after Reaper's hook instead of at position 1.
- **Long-term storage: one pinned USB volume.** Field (RT-BE86U, one SSD with two partitions): both
  partitions grew Reaper's history folders and the traffic history was split between them, because each
  writer took "the first mounted volume" and the mount order changes from boot to boot. The store is now a
  pinned volume: a box already set to USB adopts the volume that holds its history (the most recently
  written one when both do) once it has settled after boot; the Storage page lists the mounted volumes and
  the pin with its state; a missing pinned volume is waited for (history stays in RAM meanwhile), never
  replaced by another. Keys `reaper_store_vid`, `reaper_store_vname`.
- **Traffic Analyzer: the Latency and Loss tiles no longer vanish.** The live figure was the running average
  of the open 5-minute bucket, so it read 0 right after every boundary and for as long as the target was
  unreachable, and the page dropped both tiles on a 0; it now comes from the last 60 seconds of probes. With
  the collector switched off the page says so once, with the switch, instead of drawing empty charts under
  a green *Live* pill (field, BQ16); its status chips use the two standing colours.
- **Firmware page: mesh nodes are no longer all badged "Different version".** The node's version string was
  compared with the display form of the router's own, which can never match; version keys are compared now
  (the MCP/noMCP variant and a test build's suffix are not differences; a stock node still reads different).
- **Traffic Manager: the Guaranteed-minimums alert and its help now say 85%,** the engine's intended budget,
  instead of 100%.
- **Dictionaries.** 104 tokens added and 5 reworded in all 25 packs, translated (lockstep 7432).

---

## v3.4.6 — the channel picker follows the AiMesh nodes, portal passcodes, WAN link reset, Merlin 3006.102.10 carries

Everything in v3.4.5 is included.

- **AiMesh: the 5 GHz channel picker stays on channels every node can use.** Field (owner RT-BE96U with an
  RT-AX92U node, MLO on): after a failed DFS check the radio's own fall-back parked it on a channel the node
  could not follow, inside the mesh controller's exclusion list, for two hours. The main router now reads the
  per-node channel lists the AiMesh controller already collects, fits each radio to the block every node can
  use, and hands those exclusions to the picker. When the exclusions in force leave the nodes nothing but DFS
  channels, the stock Auto-width exclusions every node can use (149–161 at 80 MHz, in the US) are allowed
  again and written through to the running picker; a radio found outside the plan for a minute is moved to a
  channel the nodes can use, and the controller holds still while a node is joining. On by default and inert
  until a node is registered; switch on the Wireless page, status in Diagnostics (`node fit:`). Logged as
  `reaper_bwfloor: wlN: channels fitted to N AiMesh node(s) ...`. Host test `test_mesh_chanfit.py`.
- **Guest network portal: a passcode of 16 or more characters failed every sign-in.** The portal only uses the
  first 16 characters of what the visitor types, and the stored passcode is compared whole. The passcode field
  now stops at 15 characters, a longer value is refused on save, and a profile that already holds a longer one
  shows a hint; the stored value is left untouched.
- **10G fibre ONTs that drop packets (Nokia ONTs reported):** the ONT does not complete the Energy-Efficient
  Ethernet handshake. EEE was already switched off on every port at boot; the WAN port is now also power-
  cycled at switch init on every model, so the link renegotiates before EEE goes off. The fix is ASUS's own
  (GPL 102_40585) as merged by Eric "Merlin" Sauvageau in Asuswrt-Merlin 3006.102.10; the LAN-port bounce
  and the external-PHY reset that come with it are not taken. Verified on the owner's 10G WAN; the ONT case
  itself needs a reporter with that ONT.
- **Hardening carried from Eric "Merlin" Sauvageau's Asuswrt-Merlin 3006.102.10:** wanduck's socket cleanup,
  `Host:` parsing and resolver error text; a WPS PIN must be digits only (a PIN such as `0;reboot` passed the
  checksum and reached the hostapd command line); eight httpd upload handlers no longer walk past a missing
  header boundary; `nvram_check()` and `validate_apply()` guard their NULLs; the unused Main_AdmStatus
  system-command route is gone; the IPsec ICMP rule uses the real LAN netmask; LLMNR bounds its loop entry;
  the USB mount check reads labels of any length (a stack overflow on escaped labels) and no longer leaks a
  file handle; Time Machine, libdisk and minidlna take the upstream fixes verbatim. Two refinements were
  deliberately not taken (see the commit message).
- **Repository: the public history was rewritten on 2026-10-17** — test fixtures, docs and patch text now use
  documentation addresses (RFC 3849/5737/7042) instead of real network values, and two vendored packages
  no longer carry their upstream test trees. Anyone with a clone or fork needs to re-clone; the published
  images and provenance records are unchanged. **Build gates:** the repo's personal-data scan runs on every
  push and in the cut, and every image is checked for private-key material before it ships (the only
  allowed blocks are GnuTLS's six public self-test vectors, pinned by hash).

## v3.4.5 — a factory Reaper router joins AiMesh as a node, mode changes stay in Reaper

Everything in v3.4.4 is included.

- **AiMesh: a factory-fresh Reaper router could not be added as a node** (field: a ZenWiFi BQ16 under a
  GT-BE98 main router with MLO on stopped at "Unable to add" near 24%; the same unit on stock firmware
  joined). Reaper ships the WPS setting off, and the rule that turns WPS on for a radio kept the AiMesh
  join inside that setting, so the box came up with WPS disabled on the band the join uses. On a box that
  has never been set up, while it joins a mesh, that band now gets WPS for the join only; the WPS setting
  itself is never changed, and the reboot that ends the join closes the window. Logged as
  `aimesh: wlN: WPS on for the AiMesh join of this factory box`. Host test `test_aimesh_wps_enrollee.py`.
- **Operation mode: Access Point, Media Bridge and the return to Router stay in Reaper.** They used to
  leave the shell for ASUS's setup wizard. A Reaper step page writes the same settings the wizard writes
  (checked against the wizard's own source), picks the Media Bridge parent from the Site Survey scan and
  restarts the router. The MLO page's "Get started" opens the Wireless console. Repeater and AiMesh Node
  still use the stock wizard. 85 new strings in all 25 languages. Host test `test_mode_setup.py`.
- **QoS page: two colours only.** Every chip on the engine cards is green (something the engine does) or
  amber (something it lacks or costs); Hardware QoS's "Upload only" and "No classes" are amber.
- **Build gate:** a release marker quoted a dictionary token, which the web install turns into a number,
  so it could never match; markers now pin token-free text.

## v3.4.4 — AiMesh with a Reaper main router, the hostapd "-30" errors, quieter logs

Everything in v3.4.3 is included.

- **AiMesh: a Reaper main router could not upgrade its nodes, and nodes misreported the version.**
  Reaper's firmware scripts now follow the stock ones in the GPL tree. Stock `ssl_webs_upgrade.sh` treats
  `start_webs_upgrade 1` as "download and verify only" - the step AiMesh runs on every unit before it
  flashes them; `reaper_webs_upgrade.sh` ignored the argument and flashed and rebooted the main router
  mid-upgrade. It now downloads, verifies and waits for AiMesh's flash step. `webs_state_info` uses the
  stock firmware-version layout (`3006_102_8_Reaper_v<ver>`) that the update notice reads; nodes showed
  `3.0.0.6.Reaper_v...`. The firmware page takes the mesh path whenever nodes are registered (it was
  forced off). The AiMesh page says AiMesh starts once the router setup is done and links the setup box.
  The `aimesh:` onboarding log lines are throttled. Host test `test_aimesh_interop.py`.
- **`WLC_SCB_DEAUTHORIZE error (-30)` after a client left.** The kernel log showed this pair after Wi-Fi
  clients disconnected, most often when the router itself disconnected one (a Roaming Assistant kick,
  for example). -30 is Broadcom's "not found": hostapd was asking the driver to de-authorize a client the
  driver had already removed. When the driver reports a disconnect, hostapd no longer sends that request,
  at the three places in hostapd that did; Broadcom's hostapd already skipped removing the station in
  that case. Owner box: 9 such errors per boot window down to 1; a disconnected client reconnects with a
  fresh key handshake and no error. Host test `test_hostapd_driver_ind.py`.
- **"RADIUS: starting accounting session" on every connection, with no RADIUS configured.** hostapd logged
  it before checking for an accounting server; nothing was ever sent. It is logged only when an accounting
  server exists. Host test `test_hostapd_accounting_log.py`.
- **USB: every NAS app restarted once per partition.** A disk with two mountable partitions, or two disks
  at boot, stopped and started Samba, FTP, the media server and UPnP twice. Each mount or unmount now
  starts a 3 s settle window and only the last one restarts the apps. Host test `test_nasapps_settle.py`.
- **Samba restarted on every WAN event - twice with the WireGuard server on.** Open SMB sessions dropped
  on each lease change or PPPoE reconnect. Samba now restarts only when SMB over the WAN is on or br0's
  IPv6 addresses changed; the WireGuard hook, which regenerated an identical config, no longer restarts
  it. Host test `test_samba_wan_restart.py`.
- **QoS page: the engine cards.** Plain chips are readable instead of looking switched off; every card
  names the accelerator first (the Bandwidth Limiter turns it off and now says so); Classful shows its
  optional download cap; Traditional shows that it shapes both directions with classes. Colors will be updated in v3.4.5 to communicate functionality better. Host test `test_qos_card_chips.py`.
- **Header tooltip: "Details: System Log"** pointed at a log that holds nothing while the LAN name check
  works; it now says failures and recoveries are recorded there, translated in all 25 languages (it was
  English everywhere). Host test `test_landns_tooltip_text.py`.
- **Diagnostics v1.3.39.** Section 4c reads DNS Director per network and says which networks the global
  mode does not reach; section 10 reads hardware QoS on the port it really shapes (and says when there is
  none); section 16 probes every gateway of a multipath route; section 5 names resolvers by kind. Host
  test `test_diag_sanitizer.py`.
- **CI:** the build container shares the runner's network, so it resolves names the way the runner does
  (one job of 18 lost its DNS and failed in seconds).

## v3.4.3 — packets dropped at the Runner on IPv6 DNS-over-TLS, radios lost on a network restart

- **A packet with more than four fragments was dropped at the Runner (field, GT-BE98).** The Runner's CPU
  transmit path takes at most four page fragments per non-GSO packet (`RUNNER_MAX_SG_FRAGS`); the closed
  `bdmf` refuses the rest and the prebuilt `enet` driver drops the packet, logging `skb->nr_frags N exceed
  max_sg_array 4`, and the retransmit carries the same fragments and is dropped again. stubby writes small TLS
  records to several upstreams from one thread, so once the upstream round trip is long - IPv6 DNS-over-TLS
  through a 6in4 tunnel, any broker - a packet collects 5-10 fragments. The kernel now linearizes a non-GSO
  packet with more than `net.core.reaper_tx_sg_max` (4; 0 = stock) fragments before the driver sees it;
  `net.core.reaper_tx_sg_linearized` counts how often. On an older image `net.core.max_skb_frags=4` is a
  no-build workaround. Host test `test_kernel_runner_sg_cap.py`; `reaper_verify` section 28 checks the kernel
  that was built.
- **5 GHz and 6 GHz radios dead after a network restart with Dynamic puncturing on.**
  `restart_net` (an IPv6 or LAN change), `allnet`, `net_and_phy` and `wps_enr` tore the radios down without
  stopping the radio readers - rpunctd arms a 4 s measurement window on every Dynamic radio each tick,
  reaper_bwfloor and rchqd read every 15 s and 10 s - and never dropped `wlready`, so rpunctd's own guard was
  blind; the wl1 and wl2 dongle firmware trapped seven seconds in and stayed down until a power cycle while
  every client sat on 2.4 GHz. The readers now stop beside `stop_acsd()` in every teardown branch and in
  `restart_wireless`, an armed window is waited out, and each reader also pauses on its own while `rc_service`
  names a radio-stopping service. Confirmed on the owner box: two `restart_net`, radios up, no trap. A trapped
  dongle cannot be revived from userspace (`dhd devreset` re-downloads the firmware and it traps again), so
  prevention is the whole fix. Host test `test_wl_readers_quiesce.py`.
- **Diagnostics v1.3.38.** Section 15 reports the Runner cap, `max_skb_frags`, the refused-packet lines (the
  syslog count anchored on the kernel's own line) and `tx_dropped` per port; section 5 counts DNS-over-TLS
  upstreams by family; section 7 names a radio that is on but whose driver has no adapter; 19b counts dongle
  traps, lists the crash dumps by name and prints the restart that preceded each; the dmesg summary no longer
  masks "exceed" as "N". Host test `test_diag_sanitizer.py`.

## v3.4.2 — the TCP-load hang fixed, a fixed WAN port at factory, the stock wizard closed, lldpd and OpenVPN security fixes

Replaces the withdrawn v3.4.0 beta; everything in v3.4.0 and v3.3.9 is included.

- **v3.4.0 hung or rebooted under TCP load (field, two boxes).** The v3.4.0 hunk for CVE-2024-50154 dropped
  `timer_pending()` from `reqsk_queue_unlink()` without upstream's `from_timer` guard, so the request-socket
  timer's drop path called `del_timer_sync()` on the timer it was running from: a self-deadlock, a hang or a
  reboot under `PANIC_ON_OOPS`. `__inet_csk_reqsk_queue_drop()` carries the guard now, as 4.19.y does; the
  exported API is unchanged. Host test `test_kernel_cve_onehunk_set.py`.
- **A fixed WAN port is the factory default.** Stock Auto-detect (`autowan_enable=1`) can only find the WAN by
  bridging every candidate port into the LAN, so a new or factory-reset router joined its ISP port to the LAN
  once. The factory default is now the port labelled WAN with Auto off; Auto stays a choice on the WAN Ports
  page, and on the fixed-port path lldpd no longer binds a WAN interface. An upgrade keeps the stored choice.
  Host test `test_factory_defaults_off.py`.
- **Three DNS Failover switches start off at factory.** Device names across networks, IPv6 device names and
  the LAN name resolution check start off, like the other three switches on that row; each is a click away,
  and an upgrade keeps the stored values. Host tests `test_factory_defaults_off.py`, `test_rev_server.py`.
- **The stock setup wizard is reachable from AiMesh add-node only.** Four live paths still led into it on a
  box that has no wizard: the default CGI, wanduck's first-use captive redirect (and the first-use "direct
  rule" that held a connected box's NAT), the LAN-subnet landing pages and a dead menu entry. All closed; a
  factory box is usable at once and stays discoverable as an AiMesh node. The one wizard flow Reaper keeps -
  AiMesh add-node / node mode - runs in the Reaper palette, with a centred title, progressive wording and a
  prerequisites box in all 25 languages. Host tests `test_qis_default_retired.py`, `test_wanduck_firstuse.py`,
  `test_qis_theme_append.py`, `test_amas_pages_i18n.py`.
- **A first boot in a DST zone kept the stock DST rule (field, US clock an hour behind).** Nothing had replaced
  the stock default `time_zone_dstoff` since the wizard was retired. The setup page writes the chosen zone's
  rule from the bundled zone table, and Apply waits for the table (the reply, a failed fetch, or 8 s). Host
  test `test_firstboot_dstoff.py`.
- **lldpd CVE-2026-46433.** The VLAN tag strip moved `s - 12` bytes from offset 16, four past the receive
  buffer: a heap over-read any L2-adjacent host triggers with a tagged frame of MTU size. Both vendored trees
  carry upstream's fix. Host test `test_lldpd_vlan_strip.py`.
- **OpenVPN 2.7.8 security fixes backported** onto the 2.7.7 tree: CVE-2026-88964 (unsigned underflow when a
  pushed `domain_search_list` is cleared), CVE-2026-84790 (certificate subjects with embedded NUL bytes
  accepted) and two hardening commits. The reported version stays 2.7.7; the full 2.7.8 import is for the
  next component rung.
- **Samba's private directory is 0700.** The runtime directories created before enrollment (v3.4.0) came from
  `mkdir_if_none`, which makes them 0777; `/var/lib/samba/private` (secrets.tdb, the messaging sockets) is
  0700 on every start. Host test `test_samba_enroll_dirs.py`.
- **IPv6 device names no longer empty the DNS cache.** `rv6names` signalled every dnsmasq instance whenever any
  names file changed, and dnsmasq's SIGHUP drops every cached answer; one instance per names file now, a
  15 min hold on a changed set and 5 min pacing. Host test `test_rv6names.py`.
- **Diagnostics v1.3.37.** The sanitizer runs as a pipeline of targeted stages, each with its own ledger line
  and no report when a stage fails; a routed IPv6 prefix, reverse-zone nibbles and a DHCPv6 DUID are redacted;
  a client's DHCP domain and name are masked wherever dnsmasq or Gatekeeper prints them; a generic device/OS
  word used as a client name is masked at its template position only. Host test `test_diag_sanitizer.py`.
- **rwatch on a pre-NTP boot.** A no-WAN boot runs at the 2023 clock while the last bundle's stamp holds real
  time, so the incident dump was "suppressed" for the one boot that needed it, and the recovery line counted
  years of outage. A stamp ahead of the clock throttles nothing, the outage timer runs on uptime, and the
  FAILURE line follows the dump. Host test `test_rwatch_clockstep.py`.
- **Also:** the LAN name check asks every upstream at once instead of one wait per server (host test
  `test_landns_check.py`); the DNS Failover status poll parses its reply once. Docs: the guide gained a full
  factory-defaults section (8) and a review of every feature page.

## v3.4.0 — SMB login works on the first start, the LAN name check, the header tooltip on every page, five kernel CVE fixes

- **SMB login was refused after the first Samba start of a boot (field, RT-BE96U).** `start_samba()` enrolled the
  accounts with `smbpasswd` before the block that creates `/var/lib/samba/private`. Samba 4.15's `smbpasswd`, run
  as root, opens `secrets.tdb` there before it touches the password file and exits 1 without a message when the
  directory is missing; `/var` is tmpfs, so the first Samba start of every boot left `/etc/samba/smbpasswd` empty
  (smbd logs "did not exist. File successfully created.") and every login was refused until something restarted
  Samba. Reaper defaults Samba off, so for most users the first start is the GUI switch-on. The directories are
  created first now, and an enrollment that fails is logged by account name. Host test `test_samba_enroll_dirs.py`.
- **LAN name resolution is checked, and the Dashboard says so.** The Internet status read "Connected" whenever the
  WAN held an address, even when LAN devices could not resolve a single name. `rdnshc` now asks the path LAN
  devices use once a minute - the router's DNS for `localhost` and for a random name under a configurable domain,
  or the servers DHCP hands out - and publishes `reaper_landns_state`. While it fails the Dashboard's Internet dot
  and word turn amber and a tooltip on the WAN pill and the Internet card names the state, how long, and the
  silent servers. Status only: nothing is moved or reloaded. Switch, domain and live state on the DNS Failover
  page (`reaper_landns_enable=1`); Diagnostics v1.3.34 reports it. Host test `test_landns_check.py`.
- **The header's Internet tooltip on every page.** It lived on the Dashboard only; every other page is framed in the
  shell, whose header had the pill but not the tooltip. The shell carries the same box, readings and colours, and
  its pill now matches the Dashboard: Connected if IPv4 or IPv6 is up, the danger colour when down, the mode name
  in AP / repeater / bridge mode. Host tests `test_landns_check.py` (the shared functions diffed verbatim),
  `test_shell_nettip.py` (the header code run under node for five states).
- **Five kernel one-hunk CVE fixes** from the 2026-08-30 check: CVE-2023-52881, CVE-2024-47684, CVE-2024-50154,
  CVE-2023-6932, CVE-2024-50299 - the 4.19.y stable hunks, no ABI change; all LOW on this platform, three of
  them reboot-class under `PANIC_ON_OOPS`. Host test `test_kernel_cve_onehunk_set.py`.
- **Firewall and Policy Routing list saves are POSTed.** A hosts list the CGI accepts became a 10.7 KB GET line for
  CIDRs against httpd's 10 KB request-line buffer: a 400, and the page kept rows the router never stored (field,
  RT-BE88U). The list travels in the request body, a failed save resyncs the page, and the whole list is
  pre-checked before the save. Host test `test_fw_list_post.py`.
- **cru adopts a crontab orphaned by a login rename.** crond ignores a crontab whose name is not in `/etc/passwd`,
  and a login rename without a reboot rebuilds the file under the new name - every boot-registered job (rwatch,
  Warden, the PBR deadline watcher) was dead until the next reboot (field, GT-BE98 v3.0.0). Host test
  `test_cru_adopt.py`.
- **Navigation rail icons unified** between the Dashboard and the shell: the Reaper menus (Gatekeeper, Warden,
  Advisor, System Info, IPv6) no longer fall to the default glyph on framed pages. Host test `test_nav_icons.py`.

## v3.3.9 — hardware QoS never shapes a shared LAN trunk, the ZenWiFi client list fills, one networkmap build on every model

- **GT-BE98 / GT-BE98 Pro main routers were unusable on v3.3.8 (field, three GT-BE98 Pro units).** v3.3.7 made
  hardware QoS resolve an 802.1Q WAN device to its parent port so a PPPoE line is shaped on its physical port. On
  the boards with the external 2.5G switch (GT-BE98, GT-BE98 Pro, GT-BE96, GT-BE19000) the "2.5G WAN/LAN-1" jack is
  `vlan4094` on `eth1`, and `eth1` is also LAN-2..4 and a wired AiMesh backhaul - so the whole shaper (queues
  rebuilt, PI2, the port shaper at the upload rate) landed on the LAN trunk: load 17, `ksoftirqd` and `bcmsw_rx`
  burning, 45 of 2400 flows accelerated, eight daemons stuck on `rtnl_lock`, a wired node unable to rejoin. v3.3.6
  had pointed `tmctl` at `vlan4094` itself, which it refuses, so hardware QoS on that jack was silently inert. A
  resolved parent that is a bridge member or in `lan_ifnames` is now never shaped: both engines refuse to arm with
  one syslog line, and the QoS page says so next to the engine choice. A PPPoE session over an ISP VLAN on a
  dedicated WAN port still shapes its parent. Confirmed by the reporter on test images. Host tests
  `test_hwqos_lan_trunk.py`, `test_hwqos_pppoe.py`.
- **ZenWiFi BQ16 / BQ16 Pro: the client list was empty from the first build.** Every page fed by
  `get_clientlist()` - the Dashboard counts, the stock client list, the AiMesh topology's per-node counts - read
  networkmap's shared-memory client table through a struct with one member gated on `RTCONFIG_CAPTIVE_PORTAL`.
  The prebuilt networkmap (the same ASUS build on every BCM4916 model) writes that member; the BQ16 and BQ16 Pro
  are the only models built without Captive Portal, so their httpd read the entry counters 256 bytes early: a
  zero count. The member is now unconditional (an ABI pin, like the bwdpi block next to it). Host test
  `test_networkmap_abi_pin.py` compiles the table under both flag sets and requires one size.
- **GT-BE19000: the clean room ships the same networkmap build as every other model.** Its platform archive
  carried the GPL 39274 networkmap, whose client table predates `mlo_links`/`is_re` - the defect that emptied the
  GT-BE98 list at v1.5.9. `ci/container_build.sh` now copies canon's hash-pinned reference binary over the model's
  prebuild dir after the archive is unpacked and proves it by hash (`test_networkmap_prebuilt_parity.py`). Not yet
  seen on hardware; the model has no router-mode tester.

## v3.3.8 — a kernel TCP race fixed, no world-writable files from rc, Traffic Analyzer tables to 50 rows, the sibling builds link again

- **First image with the v3.3.7 changes.** v3.3.7 produced no fleet images: v3.3.7 removed the `rc/Makefile`
  line that compiles `reaper_chanlist_shim.c`, so the GT-BE98, GT-BE19000, BQ16 and BQ16 Pro failed to link `rc`
  (their closed rc objects lack `wl_scb`, `backup_eth_ob_log` and `is_wan_port_ext_switch`, which the shim stubs).
  Separately, every noMCP image failed `reaper_verify` on markers for MCP-only files. The line is restored;
  `verify_markers.txt` takes an optional variant field (`|MCP` / `|noMCP`). Host tests
  `test_sibling_rc_units.py`, `test_verify_markers_variant.py`.
- **Kernel: CVE-2026-43198 (audit V8).** An IPv4 client connecting to a dual-stack listener gets a v6-mapped
  child socket, which was published in the established hash while its `pinet6` still pointed at the listener's
  `ipv6_pinfo`; another CPU could use it in that window. Port of upstream 858d2a4f67ff (5.10.y aef4a9ae):
  `__tcp_v4_syn_recv_sock()` runs a child-init hook before the child is hashed. The exported
  `tcp_v4_syn_recv_sock()` and the af_ops signature are unchanged. Host test `test_kernel_tcp6_mapped_race.py`.
- **rc runs with umask 022 (field, GT-BE98).** rc ran with umask 0, so a file any rc-started process created
  without an explicit mode was 0666 - writable by the non-root services (dnsmasq and tftpd as `nobody`,
  Entware daemons). ASUS's own commented-out `umask(022)` is switched on after sysinit's directory block, so the
  directories ASUS creates 0777 keep their mode; vsftpd, Samba and tftpd set their own. **Behaviour change:** such
  files are now 0644; an add-on that wrote into one as a non-root user must set its own mode. Host test
  `test_rc_umask.py`.
- **Traffic Analyzer: Top Devices and Top Talkers show 10, 20, 30 or 50 rows.** A selector per table (remembered
  in the browser), fixed column layout and padded rows so the table does not jump; `rtrafd` keeps 64 top-talker
  slots (was 20).

## v3.3.7 — IPv6 across the firmware, names across networks, a private /tmp, the app installer removed

- **IPv6 coverage review (2026-10-07) and remediation.** Twelve Reaper surfaces that were IPv4-only now
  handle IPv6: Gatekeeper's captive check, Service Intercept (redirects for both families, a DNAT twin
  with an IPv6 target), the watchdog (`wan6-gw` / `wan6-internet`), SNMP (`udp6` agent address), DHCPv6
  names, Flow Explorer (every IPv6 conntrack entry is a row, LAN ends named through the neighbour cache),
  the passive name map (16-byte keys, AAAA records), Devices (IPv6 addresses, DHCPv6 leases bridged to
  their devices, DHCPv6 reservations kept as host suffixes), the Traffic Analyzer (IPv6 labels and
  ICMPv6 probes), the Advisor (a listener on the router's own LAN IPv6 address), Warden (an "IPv4 only"
  chip) and the diag. Shared helpers: `reaper_nd` (neighbour cache), `reaper_dhcp6`. Host tests
  `test_reaper_nd.py`, `test_devices_ipv6.py`, `test_ipv6_twins.py`, `test_ipv6_daemons.py`.
- **A 6in4 tunnel day on the maintainer's box (2026-10-08) found five defects, all fixed.** Stock
  `stop_ddns()` re-restored the whole IPv4 filter table from a snapshot taken before the guest rows,
  Gatekeeper, Warden and the rules engine were added, so every DDNS stop deleted them; it now deletes only
  its own rule (`test_filter_restore_sites.py`). The watchdog's rules-engine heal was refused by
  `reaper_lockrun` (not allowlisted) - now listed (`test_lockrun_allowlist.py`). Rule Status modelled the
  IPv6 egress as the IPv4 WAN device - walker v1.9 follows the tunnel. The watchdog's tunnel note names
  the cause. The Network editor's IPv6 switch stays on screen for wired-only VLANs.
- **DNS health check, dual-stack.** Both faces of a LAN resolver named by an IPv4 and an IPv6 address
  are probed every tick; the IPv6 line sits directly behind the IPv4 line; a face that stops answering
  is moved behind the other servers on its own; the intercept gate closes per address family; nothing
  touches the IPv6 side while IPv6 is off (`reaper_resolv_order`, `test_rdnshc_order.py`). DNS Failover
  shows an IPv6 status line.
- **Names across networks.** The main LAN's resolver forwards each VLAN's reverse zone to that VLAN's
  resolver and back (`rev-server`), never VLAN to VLAN, never guest or portal networks
  (`test_rev_server.py`). **IPv6 device names:** `rv6names` maps each LAN device's current IPv6 addresses
  to its DHCPv4 name every minute and gives each network's resolver its own addn-hosts file, reloaded
  once on change (`test_rv6names.py`; `test_dnsmasq_start.py` starts the shipped dnsmasq with every
  directive Reaper writes, after a `hostsdir=` build stopped dnsmasq). Both are switches on DNS Failover,
  on by default.
- **Dashboard and client lists show IPv6 without a reload.** The Internet card's IPv6 half is re-read
  on every poll (it was painted once at load) and polls fast while IPv6 is configured but not yet up;
  `get_clientlist` fills a missing global IPv6 address of an online client from the neighbour cache.
- **Connections:** IPv6 endpoints in canonical form, each LAN end named by MAC, Internal/External from
  the LAN flag; IPv6 entries of the accelerator flow table are skipped (they were parsed as IPv4 and
  showed as "2001").
- **Security.** DDNS request logs redact the provider credential and the client config is owner-only
  (CVE-2026-16528 class). Review 2026-10-07: two pre-login rows for a removed cloud feature compiled out,
  stock proxy rows and links removed, archive wildcards and three retired-flow pages behind a login, the
  offline page's WAN poll trimmed, dead code removed. **/tmp hardening (audit F1/V3):** the four
  `fs.protected_*` protections on at boot, every Reaper directory created root-only at boot and checked
  at each use, about 45 loose Reaper files moved into `/tmp/reaper`, fixed-path files created fresh and
  never through a link, a script run only when it is a root-owned private file, the firmware download
  created under `umask 022` and checked before the flash (`test_tmp_hardening.py`). **The app network
  installer is removed (V11):** it ran plain-HTTP packages as root and the vendor host's HTTPS serves an
  incomplete certificate chain; the USB Application page, the USB mount chain and the disk check stay.
  Site Survey CSV export guards against spreadsheet formulas (V10); five dangling `/tmp` links gone (V5).
- **Hardware QoS shapes on a PPPoE line (field, GT-BE98).** Both hardware engines took their port from
  stock `get_wan_ifname()`, which returns `ppp0` on PPPoE / PPTP / L2TP; the Runner traffic manager has
  queues only on physical ports, so every `tmctl` call failed (rc=108) and nothing was shaped -
  classification marked packets and nothing acted on the marks. The engines now program the port the
  session rides on (`wanX_ifname`, an 802.1Q VLAN resolved to its parent) and log which port they shape.
  The shaper then counts PPPoE's 8-byte header, so set the upload a little under the line. Host test
  `test_hwqos_pppoe.py`.
- **Rule Status walker v1.10:** a stand-in host is never an address a device holds (ARP, leases,
  reservations).
- **Firewall page:** Apply, Keep and Revert dim at once and poll until the router reports the state, so
  the first click is no longer refused as a double apply.
- **Devices page:** the table card sizes to its rows instead of clipping the last column.
- **Diagnostics v1.3.31-v1.3.33:** per-network IPv6, the health check per family, the tunnel, reverse
  DNS and IPv6 names, the /tmp hardening, and the dynamic-puncturing gain and interval actually applied.
- **Language packs:** a full-firmware sweep of cross-pack copies, homoglyphs and borrowed tokens; new
  tokens in all 25 packs.

## v3.3.6 — the WAN port stays out of the LAN, WAN Ports replaces the Dual WAN tab, a quieter Traffic Analyzer, real Site Survey security names

- **Auto WAN port detection no longer bridges the internet port into the LAN at every boot and link
  drop (owner).** Stock detection finds the port by adding every candidate to `br0` and running a DHCP
  client on the bridge; the closed `restore_auto_wanport()` redid that at each boot and each WAN link
  loss, so the ISP port carried LAN traffic for ~35-45 s every time (only DHCP and RS/RA were
  filtered). Now the first port that carries the WAN is pinned (`reaper_wanport`): the restore calls
  are skipped, wanduck stops relaunching the search, and `_eval` refuses a `brctl addif` of that port
  while Auto is on and Dual WAN is off. A fixed port clears the pin; **Detect again** (or
  `service start_reaper_wanredetect`) runs one search. Dual WAN, AP mode, IPTV, bonding, static WAN and
  MAC clone are untouched (stock `is_auto_wanport_enabled()` gate); a new or reset router still
  starts on Auto. Host test `test_wan_pin.py`.
- **WAN > WAN Ports replaces the Dual WAN tab.** The only place to pick the WAN port was the Dual WAN
  tab, and nothing said Auto searches several ports even with Dual WAN off. The native page shows the
  ports (Auto with its explainer and the pinned port), Dual WAN, monitoring, Load Balance rules and the
  ISP profile; the stock page redirects to it and is unchanged. Its apply is a port of the stock
  `applyRule()`: a mock parity harness drives both pages through 28 scenarios (incl. three refusals)
  and finds the same nvram changes. One deliberate difference: a legacy single-WAN `lan` on the combo
  port shows that port instead of silently selecting Auto. `RWAN_1..22` in all 25 packs.
- **Traffic Analyzer stays quiet on a busy conntrack table (field, RT-BE88U: rtrafd at about one core
  with ~10.7k entries from a LAN DHT crawler).** The conntrack pass is paced by its own measured cost
  (near 3% of one core, 2 s floor, 30 s ceiling, one log line per change), every rate and staleness
  figure uses the measured interval, and the connection health probe counts inside the same pass
  instead of a second full read. Host test `test_rtrafd_pacing.py`.
- **Site Survey shows real security names (field: WPA2/WPA3 networks read "WEP").** This platform's
  `wl` prints the privacy bit as `WEP` on every protected network and the RSN header as
  `RSN (WPA2):`; the parser matched only `RSN:`. Both forms are read now and the AKM suites fold into
  one name: WPA2-Personal, WPA2/WPA3-Personal, WPA3-Personal, WPA/WPA2-Personal, WPA2-Enterprise, OWE.
  An empty band (6 GHz with no network in range) reads as empty, not as a refused scan, and the list's
  heading row stays in view while it scrolls.
- **Audit 2026-10-06 fixes.** The stock download row for the WireGuard client configuration image
  (`wgs_client.png`) needs a login (it carried a client's private key); rdnsmapd accepts DNS replies
  from LAN bridges only, so nothing on the WAN side can plant Flow Explorer names; strongSwan carries
  the 6.0.6 security set. See `REAPER-FIXES.md`.
- **Flow Explorer:** the Advanced detail panel glides to the reader with one measurement per frame
  instead of jumping on every scroll event.

## v3.3.5 — an update keeps the DTIM Interval you set

- **A firmware update no longer changes the DTIM Interval (field: 3 → 1 after flashing v3.3.4).**
  v3.3.4 set `wlN_dtim=1` on the first boot that found no `/jffs/reaper/.dtim1` marker. The marker
  was new in v3.3.4, so every flash over an earlier Reaper replaced the value the user had chosen.
  `reaper_dtim_default()` and its call before `start_lan()` are removed. 1 stays the compiled
  default, which only a router with no value set receives (a new box or a factory reset). The
  build gate now requires the old log line to be ABSENT from `sbin/rc`.
- **The v3.3.4 prereleases are withdrawn.** v3.3.5 is v3.3.4 plus this fix and nothing else. A
  router that already ran v3.3.4 keeps whatever DTIM it has now; one that was reset to 1 shows
  "DTIM interval set to 1 ... (was N)" in the system log - set it again under Wireless > Wireless
  Settings.

## v3.3.4 — a real Site Survey, destination names in the Flow Explorer, Policy Routing rebuilds without a gap, the ZenWiFi BQ16 Pro joins

- **A real Site Survey replaces the stock one (field, RT-BE86U: "nothing beyond channel 44").** The
  stock Network Tools page ran a prebuilt scan core whose fixed event buffer kept only the first
  networks in channel order. `Reaper_Survey.asp` reads `wl escanresults` per radio through a
  detached worker (`httpd/reaper_survey.c`, a libc parser; 512-network cap; never runs beside a
  capture or Auto Scan) and shows each radio's own outcome - networks and time, a passive or
  own-block fallback, radio off, or the driver's own error text and exit code. Channel occupancy is
  drawn as one card per channel with this router's channel marked. A 5 GHz radio under radar
  monitoring refuses every scan request on this platform; a plain Scan never moves a radio and says
  so. **Scan with channel move** (two-step confirm) does what the stock core did silently: it moves a
  5 GHz radio that heard nothing to 36/80 or 149/80 with the `chanspec` and `acs_update` iovars - a
  bare `wl chanspec` changes only the configured value of a running radio - scans once the radio
  really operates there, and returns through `dfs_ap_move` when the driver has background radar
  checks, so the radio keeps serving through the minute-long check. A move cut short is undone at the
  next start. The worker resets `SIGCHLD`: it inherited httpd's reaper, and every exit status had read
  -1.
- **The Flow Explorer names the destination.** `rdnsmapd` learns names at DNS time instead of looking
  anything up: an `AF_PACKET` socket with a 16-instruction classic BPF filter (UDP replies from port
  53) blocks in `recv`, and every A record in a reply's answer section is stored under the question's
  name, which follows the CNAME chain for free. The table is a 131,136-byte tmpfs file that the daemon
  and httpd both map (`shared/reaper_dnsmap.h`: 2048 slots, earliest-expiry replacement, TTL clamped
  to 1-24 h), so there is no publish or parse step and no idle CPU. A **Names** switch on the page
  (default on) stops the daemon and deletes the table; switching it back on sends one reverse query
  per listed remote address to the local resolver (about 50 per second, capped at 512) and shows those
  names muted until a forward reply replaces them. The page keeps a name while its address is listed,
  labels the router's own bridge addresses "This router", treats every live bridge subnet as LAN (not
  only `br0` - guest and VLAN sources showed the WAN address), and its detail panel now follows the
  reader down the list.
- **Policy Routing rebuilds without a rules-free window.** An Apply used to tear the chain down and
  build it again. `rc/reaper_pbr.c` now builds the new rules under a second chain name, replaces the
  `PREROUTING` jump in place (`-R`), drops the old chain and renames the new one; routing rules are
  kept or added first and only stale ones are deleted afterwards. A full teardown happens only when
  the feature is switched off.
- **The DNS health check holds its verdict while the uplink is down (owner RT-BE96U).** Each WAN blip
  cost a resolver failover, a re-apply, a restore and two extra dnsmasq reloads, because a
  LAN-side resolver failed the real-query probe whenever the uplink was gone. `rc/rdnshc.c` no longer
  counts a miss while the WAN is known down; boxes without the WAN state keys are never held.
- **A clock that is already right counts as synced (field, RT-BE86U).** busybox `ntpd` slews a clock
  that is within a second, and amtm's RouterDate pre-sets it, so the sync hook - which honoured only
  `step` - never set `ntp_ready`, and WireGuard, OpenVPN, cron and add-ons waited 23 minutes or more.
  A stratum or periodic event with a valid stratum now counts as the first sync.
- **The firewall chains are signed and watched.** `apply.sh` writes an md5 of each Reaper filter chain
  and the nat chain; `rwatch` recomputes it, and two ticks of drift re-apply the committed rules under
  the firewall lock (600 s apart, at most twice, never while a change is armed). rwatch's incident
  bundle now takes the kernel log and a 300-line syslog tail first, before its own accelerator dumps
  push the trigger out, and the syslog mirror rotates before appending, not after.
- **rpunctd no longer resets on one odd read.** A single differing chanspec read was taken as a
  channel change (six false resets on wl1 in two days, each discarding the puncturing baseline); a
  second read must now agree.
- **Diagnostics v1.3.29.** Reads a boot that rotated into `syslog.log-1`; adds findings for an unset
  `ntp_ready` after 300 s, for every probe lost and for a log that starts after the boot; prints the
  lease time remaining (udhcpc stores boot uptime plus lease); labels mounts hidden by a later mount;
  lists each log file once when `/tmp` names are symlinks to `/jffs`; adds the name map's counters.
- **Image and build hygiene.** A stock Makefile line copied the toolchain's own x86-64 `libexpat.so`
  into `/lib` of every image (197 KB no ARM process could load); it is gone, and `reaper_verify`
  gained a `host-arch` check that fails on any non-ARM binary in the staged filesystem. Quagga
  (zebra, ripd) is no longer built: it shipped inert, with a default vty password.
- **Rule Status witnesses the WAN masquerade.** A new witness row (A1b) checks that a LAN-to-WAN
  flow leaves source-translated, judged on `POSTROUTING` like the existing F6 row; its expectation
  comes from the primary WAN's NAT setting and reads n/a when NAT is off. A per-egress-interface
  audit is not built.
- **Quieter, truer logs.** The `stop_lan` trace logged "wl radio off" for `eth1`-`eth4` because its
  marker sat in the loop over every LAN interface; it now fires for `wl*` names only, and the stock
  `wlconf`/`wl` calls are untouched. A hand-set `wlcsm_bindfix=1` (v3.2.8 dropped only the default)
  logged "retired ... ignored" on every boot; it now logs once more, then removes the key from
  nvram. The Wireless Quality card's neighbour list is labelled as the puncturing confirmation scan
  of the radio's own block, not a site survey (`RWIF_117`, 25 packs).
- **DTIM Interval defaults to 1 on every radio.** The stock explainer said 3, and a box kept the 3 its
  nvram carried from stock. The first boot on v3.3.4 sets `wlN_dtim=1` once per radio before the
  radios come up (marker `/jffs/reaper/.dtim1`, one log line); a user may raise it afterwards, and
  the explainer now says 1 and why.
  **Known issue:** the marker is new, so the first boot after a flash over ANY earlier Reaper also
  replaces a DTIM the user chose (for example 3, Apple's recommendation); the log line names the old
  value. Re-set it under Wireless > Wireless Settings; it is not changed again. Removed in v3.3.5;
  the v3.3.4 prereleases were withdrawn.
- **Every Reaper overlay opens where you are looking.** Inside the shell frame a fixed-position box
  centres on the middle of the whole page, not the screen. The Wireless Settings scheduler grid, the
  last overlay that did, now opens over the row you clicked; the Flow Explorer's detail panel (above)
  uses the same visible-slice values. The 24 stock `confirm()` dialogs on nine pages are unchanged.
- **The firmware page has no dead buttons.** During a download from the update server the overlay
  shows no button (the 25 s timed reveal of a Cancel that could not cancel is gone), and the
  manual-upload veil's Cancel hatch is removed; Close still appears on a failure.
- **Smart Connect's band mask loses an unreachable fallback.** `Advanced_Wireless_Content.asp` built
  the mask behind two identical guards with a `return 7` (slots 0-2, no 6 GHz) behind the second; it
  could not run, but it would have dropped 6 GHz on a tri-band box the moment either guard was edited.
  Removed; no behaviour change.
- **Wording and languages.** The System Log page's two dropdowns now say what each one does (the
  filter excludes the level it names); the About page's ASUS and Broadcom credits are reworded to
  describe the hardware, the GPL source drops and the closed components left unmodified; 94 of the
  113 strings that were still English in every language pack are translated (19 brand and acronym
  tokens stay English; a native-speaker review is owed). The BQ16 now appears on the GT-BE98
  branch of the Wireless status page, where Reaper's own quad-band branch had never listed it.
- **The ZenWiFi BQ16 Pro joins (BE30000, quad-band 2.4/5/6/6 GHz).** Same GPL drop as the BQ16, the
  GT-BE98 Pro's radio layout, its own radio driver and dongle firmware from the stock Pro image. It
  builds and passes verification and publishes as a prerelease; it carries the BQ16's header art
  until its own is drawn. No tester has run it yet.
- **Tooling.** New host suites `test_site_survey.py` and `test_dnsmap.py` (the DNS parser, the BPF
  program run through an interpreter, the backfill), `test_pbr_apply_script.py` drives the swap-in
  against a stateful fake `iptables`, and `test_reaper_diag_counters.py` covers the rotated boot. The
  stale-configure guard (`build-scripts/reaper_stale_configure.sh`) now also clears a package's
  `stamp-h1`: 76 packages in the router Makefile re-run configure only when that sentinel is missing, so
  clearing the Makefile alone left the package unbuildable (hit by this rung's cut build on expat).

## v3.3.3 — USB volumes survive the boot order and a reboot, dnsmasq rides out a WAN re-home, client lists fill in Access Point mode, less background churn

- **A USB volume that is late or missing no longer takes the LAN resolver down (field, RT-BE86U,
  Entware).** The stock boot order loads the USB storage drivers after `services-start`, so a
  dnsmasq whose postconf put its log, a `conf-file` or a `conf-dir` on `/opt` exited on every boot
  and the LAN had no DNS or DHCP until the volume mounted - or for good when it did not.
  `start_dnsmasq` now drops such a line whose path is not there yet, logs it, and the watchdog
  restarts dnsmasq once the path exists. Beside it: the `pre-mount` cap (now 300 s) stops the
  script together with anything it started - an orphaned `e2fsck` used to hold the device and the
  mount then failed for good; a busy device is waited for up to 120 s instead of abandoned; and a
  new mount watchdog (`rc/reaper_usbmon.c`) re-sends a lost mount event for a partition never
  mounted since boot (three tries, 30 min window), gives the volumes back after a flash that never
  took, and once re-enumerates a storage device that produced no disk - RT-BE96U and RT-BE86U have
  no USB power control, and that last path is logged as untested.
- **A reboot releases the USB volumes before it unmounts them (field, RT-BE86U).** v3.3.2 fixed the
  flash path; a GUI reboot had the same race - `init` started `services-stop` in the background and
  unmounted seconds later with Entware still up (35 busy retries, a lazy detach, a dirty volume).
  The reboot and halt paths now run `reaper_usb_release reboot` first: `services-stop` to
  completion, the holder sweep, then `swapoff` of every swap under `/tmp/mnt` - a swap file is the
  one holder a process sweep cannot clear, and it kept a detached volume mounted through the final
  kill. The flash path gets the swapoff too. On the RT-BE96U the volume unmounted 12 s after the
  release with no busy line and the next boot mounted a clean journal.
- **The soft-lockup panic is held off through boot and USB mounts.** This kernel is built with
  `BOOTPARAM_SOFTLOCKUP_PANIC=y`, so a CPU stalled for 20 s - swap I/O to a USB disk through the
  post-mount storm on a 1 GB box - panics and reboots with nothing kept. `init` writes
  `softlockup_panic=0` at boot and `rc/usb.c` around every mount; the watchdog arms it again once
  the box has been up 600 s and no mount has been active for 300 s (logged; seen at 624 s on the
  RT-BE96U). A truly hung box is still reset by the hardware watchdog.
- **LAN DNS and DHCP no longer drop for ~20 s at boot or when the WAN re-homes (RT-BE96U).**
  dnsmasq exited on a transient "Network is unreachable" while auto-WAN-port briefly held the WAN
  address on `br0`, and came back only when the watchdog respawned it. The `exit(0)` in
  `send_from()` is an ASUS addition: for `ENETUNREACH` and `EHOSTUNREACH` it now logs (at most once
  per 10 s) and drops the one reply, as upstream dnsmasq does; every other send failure keeps the
  exit. The conf is `bind-dynamic`, so the address is re-tracked without a restart.
- **Every client list fills on a box that is not routing (GT-BE19000 tester, Access Point mode).**
  The Network page's cards and Clients tab, Parental Controls and the QoS pickers all read
  networkmap's `get_clientlist` hook, which never marks a client present without DHCP leases and
  conntrack. httpd now merges Reaper's own presence scan into that hook on a non-routing box, once,
  for all of them (the dashboard tiles and the AiMesh node card had each grown their own overlay);
  a row networkmap produced is kept and marked present, a device it does not know is added. Each
  present device is also given its network - cfg_mnt's answer, the VIF map, or the bridge the cable
  was learned on; the FDB scan now walks every SDN bridge, so a guest VLAN's wired clients land on
  their own card.
- **The Diagnostics report no longer freezes the web interface while it is collected.** The
  collector ran inside httpd's single thread, so every page and the login page waited for it. It
  now runs as a detached worker; the page starts it, polls every 2 s and fetches the report when it
  is ready (cap 5 min). Same tokens, no dictionary change.
- **Less background churn (from the 2026-08-28 efficiency audit).** The Warden page's 30 s poll ran
  one `ipset` and one `sed` per country set inside httpd (~360 processes); it now reads one
  `ipset -t list` listing (7). Firewall rebuilds re-fed every Warden block list from the on-disk
  cache - up to 800,000 entries into sets that were already full, on each WAN bounce or Apply;
  populated sets are now skipped and the count logged (a boot still restores them). rtrafd's seven
  per-queue `tmctl` reads every 4 s and its `ping` each cost four processes through a shell
  wrapper; each is now one process with a `poll()` deadline, and a queue that answers nothing keeps
  its last reading instead of banking a zero. The firewall's fqdn set cache is rewritten to `/jffs`
  only when the members changed, the bonding state is published only when it changes, and the
  client-list refresh flag is no longer re-written on every poll.
- **Boot no longer dumps ~230 lines of memory statistics into syslog.** Stock `rc` called a closed
  Broadcom debug routine after the services started, which logged `/proc/meminfo`, `free`, the
  whole `/proc/slabinfo` and the buffer-pool status under the tag `dbg` on every boot. It now runs
  only with the stock `dbg` nvram flag set to `1`.
- **Layout: the Security Posture card, the shell on phones, the Warden list boxes, the setup box.**
  The dashboard's Security Posture card cut off its right column below ~1500 px (reported on
  Safari, reproduced in Chromium): `1fr` tracks cannot shrink below a row's longest unbroken label,
  and the card's overflow clip hid the second column's status pills. The tracks are now
  `minmax(0,1fr)`; a long label truncates and shows its full text on hover. The shell laid every
  phone out at 481 px (the topbar's minimum width) and clipped the right edge of every page; the
  topbar now wraps. Warden's Manual block list and Whitelist boxes stack into one full-width column
  whenever they would be narrower than 400 px side by side. The first-boot box's login rows regained
  their label column and row gap, lost when v3.3.2 wrapped them in a form.
- **Tooling: sibling ports carry canon's added and deleted files.** `git diff --name-only` paired a
  canon add with a stale branch file by rename detection, so only the branch path showed and the
  add was never ported; a `.bin` suffix alone protected the OpenSSL test vectors; canon's deletes
  were never replayed. The port now diffs `--no-renames`, syncs those files and removes what canon
  removed (`build-scripts/_port_protect.sh`). Three new host suites cover the rung
  (`test_dnsmasq_send_exit.py`, `test_usb_boot_mount.py`, `test_usb_late_mount.py`) beside the
  extended `test_usb_flash_release.py` and `test_apmode_surfaces.py`.

## v3.3.2 — a flash releases the USB volumes first, the setup box ends in the reboot screen, the ZenWiFi BQ16 joins

- **A firmware flash releases the USB volumes before it ejects them (field, RT-BE86U).** Every
  flash path - the GUI upload handlers, the `upgrade` service and the update-check script - ran
  `ejusb -1 0` before anything else was stopped. Stock's unmount stops only the NAS services and
  the ASUS apps, so Entware's daemons (they stop from the user's `services-stop`, which only the
  normal reboot path runs), a dnsmasq writing its log under `/opt` and rtrafd's history store
  kept the volume busy: the eject failed for forty seconds, fell back to a lazy detach, and the
  router flashed with a filesystem that was never cleanly unmounted. The next boot mounted it
  only after dnsmasq had already failed to start. A new step, `reaper_usb_release`
  (`rc/reaper_usbrel.c`), runs just before each of those ejects (and before the factory reset's)
  and does what a reboot would have done first: the user's `services-stop` (once per flash),
  rtrafd (it saves on SIGTERM), then every process still holding a file, its working directory,
  its executable or a mapped library under `/tmp/mnt` - SIGTERM, five seconds, SIGKILL, names
  logged. It does nothing while no USB volume is mounted, and the GUI's own Eject does not use
  it. The watchdog leaves dnsmasq alone while it runs, so it cannot restart one that would
  reopen a log on the volume. Behaviour change: a dnsmasq holding a file on the USB volume is
  stopped for the length of the flash. Test `test_usb_flash_release.py` runs the sweep against
  real holder processes.
- **A boot clears a service request that survived the flash.** The new image refused every
  `notify_rc` with "rc could not be informed (rc_last:restart_upgrade)" because `rc_service` still
  named a service from the previous image; nothing on a boot ever cleared it. `init.c` now unsets
  `rc_service`, `rc_service_pid` and `last_rc_service` beside the `ASUS_STOP_COMMIT` unset -
  nothing can be mid-service that early. (The same report's reboot loop is not explained by
  either fix and is still open.)
- **The first-boot setup box (field, GT-BE98).** Chrome's saved-login autofill could put the
  router password into the Wi-Fi password field, because both sat in one form and a browser
  pairs a saved login with the first visible password field there. The Wi-Fi fields now live
  outside the credential form, and the Wi-Fi key and the new login password are marked as new
  passwords. Nothing is prepopulated any more, the router login name is lowercase only (folded
  as you type), and the button reads **Apply & Reboot**. The form used to send a wait of zero,
  so the hidden frame's reply sent the page back to itself within seconds while the router went
  down; it now sends the model's reboot time, and the page shows the same REBOOTING screen the
  GUI's Reboot shows - countdown, then it waits for the router to answer and goes to the login
  page.
- **ZenWiFi BQ16 (BE25000) joins the roster.** Quad-band 2.4/5/5/6 GHz on the BCM4916, built
  from the ASUS 102_39256 GPL drop for every closed object and the stock 102_39256 image for the
  radio firmware (BCM6717 + BCM6726, both stamped for the BQ16). networkmap is pinned to the
  fleet's binary, so the client list does not hit the shared-memory mismatch the GT-BE98 once
  had. No Realtek switch on this board (Broadcom PHYs and a BCM53134), so no switch blob. Both
  variants build and pass verification; the System Information page maps its four radios like
  the GT-BE98's. It publishes only as a prerelease until a unit has booted an image.

## v3.3.1 — a minimum channel width on Auto, one factory state on every model, the setup box finishes the main network

- **Minimum width on Auto (Wireless › Settings, 5 and 6 GHz).** With Channel bandwidth on Auto the
  closed channel picker (acsd2) chooses the width as well as the channel, and it narrows to 40 or
  20 MHz when it judges part of a wide channel busy; preamble puncturing exists only at 80 MHz and
  wider, so each such narrowing removed the one state puncturing could have handled. A per-radio
  switch keeps the picker at 80 MHz or wider: **80/160 MHz** on 5 GHz and **80/160/320 MHz** on
  6 GHz name the widths it may still choose, and each client uses what it supports within the width
  the radio is on (160 MHz on 5 GHz still needs Enable 160 MHz). `rc/reaper_bwfloor.c` appends the
  radio's 20 and 40 MHz chanspecs (`wl chanspecs`) to `wlN_acs_excl_chans` at the end of
  `set_acs_ifnames()`, the list stock rebuilds at boot and every wireless restart; records them
  under `/jffs/reaper_bwfloor/` (the list lives on /jffs and survives a reboot); strips exactly
  those entries before stock reads the list; and adds nothing when no channel at 80 MHz or wider
  would remain, because acsd2 discards an all-excluded list, DFS exclusions included. No closed
  code touched. Needs Auto channel; inactive on a fixed channel or width, an AiMesh node and
  2.4 GHz. Off by default (`wlN_bwfloor`). With the floor on, the puncturing rows unlock on Auto
  bandwidth (Follow channel lists the slices of the width the radio is on, taken from the
  watcher's report; Dynamic follows the radio); without it they stay locked there, and the
  hover reason says which of the two would open them.
- **The floor lifts itself after radar.** A radar hit vacates the channel, and with the floor armed
  the picker may have no wide channel to return to for the non-occupancy period. A watcher
  (`/sbin/reaper_bwfloor`, every 15 s) lifts a radio's floor when it has run narrower than 80 MHz
  for 120 s, or has been off the air for 180 s outside a DFS availability check (up to 11 minutes)
  and outside a Wi-Fi schedule: it removes its own entries and restarts acsd2, for 30 minutes,
  doubling on a repeat within two hours (four hours at most), then re-arms. One `reaper_bwfloor`
  log line per lift and re-arm; the Settings cell reads Holding, Lifted, Not active or Not applied;
  the diagnostics report (v1.3.25, section 7) adds a `min width:` line and flags a lifted floor or
  a stopped watcher. The rwatch tick restarts the watcher if it dies. A wireless restart stops the
  watcher with the radios and starts it again once they are back (`wlready=1`), so the teardown
  never counts towards a lift; `service restart_reaper_bwfloor` restarts it by hand.
- **Dynamic puncturing: the confirmation scan reads more than busy time.** The passive scan that
  resolves a candidate already returns, per 20 MHz channel, the neighbouring networks heard there
  (channel, width and signal; names and addresses are not kept) and the PHY figures (noise floor,
  carrier-sense glitches, bad PLCP headers). Both count now: a neighbour's home channels (its 20 or
  40, or the 80 MHz block holding its control channel) take their counter group's persistent busy
  as a prior, weighted by signal, so a 110 ms snapshot that caught a gap no longer hides where the
  interference lives; a noise floor above the scan's quietest channel or a stream of PHY errors
  counts as busy on that channel even when carrier sense reads low. Neither ever lowers a reading.
  On a scan source a slice is put back only after a fresh scan (150 s) of its channels agrees,
  taken at most once per scan cooldown; the counters alone no longer restore there (Passive is
  unchanged). The Wireless Quality card lists the scanned channels (carrier sense / PHY impairment
  / neighbour signal) and the networks heard; the `rpunctd` scan line in the log carries the same.
  Decision core host-tested (`test_punct_dyn.py`, 38 checks).
- **Dynamic puncturing: two passive inputs, and no scan may cost a client.** (1) Every tick the
  controller reads the radio's own PHY figures (`wl chanim_stats`: glitches and bad PLCP headers
  per second, background noise in dBm) - the energy below carrier sense that never reads busy. The
  noise term is the rise above the radio's own quiet baseline on its channel (it follows a quieter
  reading at once and a louder one over about an hour): the whole-channel figure grows with the
  width, and a 320 MHz channel at rest reads about -79 dBm where a 160 MHz one reads -93. A
  second trigger (Conservative 35 %, Balanced 25 %, Aggressive 20 % on the scan's impairment scale,
  held like the busy trigger) may only request a confirmation scan of the puncturable channels,
  under the same cooldown and idle gate; a slice is chosen only where that scan reads it at trigger
  level. Its edges are logged with the raw figures for calibration. (2) Every 30 s (every tick
  while a change is being judged) it reads the station table (`wl bs_data -noreset`: a plain read
  clears the counters). Another reader resets that table every few seconds, so each read is taken
  as its own short window and the windows are summed; the per-packet width (txbw / acked) gives
  each client's operating width.
  Clients narrower than the radio break ties between qualifying slices (the slice outside their
  block wins), and 120 s after each change every client's rate and retries are compared with the
  interval before it: when at least two and at least half of the compared clients got worse
  (rate down a quarter and retries up five points), the slice comes off and is not retried on that
  channel; after a restore the same finding only lengthens the next restore hold. A confirmation
  scan that loses a client now stops scanning on that radio (Passive from then). The scan's
  impairment figure takes glitch and bad-PLCP counts as the per-second counts the vendor header
  documents; the r4 image scaled them by 9. The status line repeats only when its verdict
  changes, not when a busy figure moves a point. Host-tested (`test_punct_dyn.py`, 76 checks,
  including the station parser and noise baseline run on the router's real output; five
  mutants caught).
- **One factory state on every model (field, GT-BE98).** Units with a printed Wi-Fi key reset to
  that key with the Wi-Fi setup flagged done, so the first-boot banner showed only the password row
  and the setup box - and the main-network reconcile it runs - never ran; the Network page then
  showed an unclickable main card until an unrelated apply. `restore_defaults_wifi()` no longer
  applies the label key, label SSID or the done flag: every reset is admin/admin with open template
  Wi-Fi, secured through the setup box. The banner also treats a key equal to the printed key as
  factory, and the RSEC_5/9/13 texts say the factory Wi-Fi is open.
- **The setup box reboots into a working main network.** The main network's SDN rows are created
  only at boot (`init_apg`, gated on setup being complete), so the v3.2.9 in-place reconcile could
  never create them. The box now marks setup complete, saves and reboots (the page waits about
  three minutes); the result is one all-band main card. The Network page shows a notice pointing
  to the box while no main rows exist on a router or access point.
- **The WAN pill follows the primary WAN.** The shell's WAN pill, shown on every page but the
  dashboard, read the first WAN only and said Disconnected after a Dual WAN fail-over. It follows
  `wan_primary` now (either line up in load balance), as the dashboard's Internet card has since
  v3.2.8.
- **AiMesh node cards count clients on a box that is not routing (field, GT-BE19000).** In Access
  Point, repeater or media-bridge mode every node card on the AiMesh page read 0. The card is stock:
  it counts `get_clientlist()` rows whose `isOnline` is set and whose parent-node MAC is the node,
  and networkmap (a closed binary) derives that flag from DHCP leases and conntrack, which a
  bridging box does not have. Same cause as the v3.1.6 dashboard tiles. `reaper_dev.cgi` now names
  the node each device hangs off (`via`, from cfg_mnt's per-node wireless and wired client lists,
  this router otherwise), and on a non-routing box the topology page overlays that store after
  every client-list rebuild, read asynchronously and cached 30 s. Rows networkmap already placed are
  kept; MLO links and nodes are folded as on the dashboard. A routing box does not take the path.
  Tripwire: `test_apmode_surfaces.py` section 5.
- **IPv6 Stateful also offers SLAAC (field, GT-BE98).** In Stateful mode dnsmasq's `dhcp-range`
  carried no `slaac` flag, so the router advertisement had no autonomous prefix: hosts with a
  DHCPv6 client got an address, SLAAC-only hosts (most Linux VMs and containers, Android) got
  none. `rc/services.c` now adds `slaac` to the Stateful range (and its `constructor:` form) when
  the prefix is a /64, so the advertisement sets the A flag while DHCPv6 still hands out leases.
  Behaviour change: on Stateful, DHCPv6-capable hosts may now hold a SLAAC address beside their
  lease. Stateless and SLAAC-only modes are unchanged. Diagnostics section 6 now prints the
  autoconfiguration type, the dnsmasq range mode, the DHCPv6 lease count, `ipv6_fw_enable` and
  the ip6tables policies, with a finding when the LAN is DHCPv6-only.
- **A DNS server on one of the router's VLAN networks is no longer routed out the WAN.** On every
  WAN-up stock `wan_up()` adds a /32 host route via the WAN gateway for each WAN DNS server unless
  it is in the WAN subnet, the main LAN subnet or `lan_route`. Guest Network Pro / VLAN subnets were
  not checked, so a resolver on such a network (AdGuard Home on a VLAN, set as the WAN DNS server)
  got `<dns> via <WAN gateway>`, which beats the bridge's own route: the router's queries to it and
  the replies to its upstream lookups left through the WAN and timed out. `rc/wan.c`
  `dns_in_sdn_subnet()` reads the saved VLAN subnets (`get_mtsubnet()`, so it is right even when
  the WAN comes up before the bridges) and skips the route for any address inside one.
- **Interference mitigation (Wireless › Settings, per radio).** A new row sets the radio driver's
  own interference mitigation: **Driver default** (Reaper writes nothing) or **+ HW ACI**, which
  adds the hardware adjacent-channel mitigation bit (16) to the driver's mask (default 75 on this
  dongle). `/sbin/reaper_punct` applies it at start-up, after every wireless restart and on save
  without a radio restart; it records the value it found, undoes only its own write, and reports
  applied / driver / refused / waiting in `/tmp/reaper_wlmit.state`, shown as the row's status.
  The rwatch tick re-runs the applier while the row is set. A change resets dynamic puncturing's
  noise baseline and PHY-impairment state, since the mitigation moves those figures by design.
  In a 2.4 GHz microwave A/B on the RT-BE96U, + HW ACI did not improve client throughput and at
  times reduced it; the help text says so and recommends Driver default. Off by default
  (`wlN_rmit`). The diagnostics report (section 7) adds an `interference:` line per radio. Of the
  other driver functions trialled, dynamic BSS width (`obss_dyn_bw`) was dropped (it switches the
  whole BSS width by channel-switch announcement and cost clients), spatial reuse stays with
  stock's watchdog, and the energy-detect thresholds are regulatory and left alone.
- **The floor's re-arm no longer moves the channel.** When a lifted floor re-armed while the radio
  was already 80 MHz or wider, the watcher still restarted acsd2, which could pick a new channel
  and drop clients. The re-arm now only restores the exclusions and marks the radio
  `picker-pending`; acsd2 picks them up at its next restart, and is restarted by the watcher only
  if the radio later runs below the floor.
- **Dynamic puncturing: a ceiling on the Active scan source.** The Active source scanned whatever
  the radio's own airtime; it now scans only while the radio's own traffic is at or below 30 % of
  airtime (the idle-scan tier keeps its preset level), so a confirmation scan does not land in
  the middle of a busy client's stream. The status line says `own airtime above the scan
  ceiling` while it waits. `test_punct_dyn.py` 78 checks; `test_wlmit.py` covers the mitigation
  applier and the re-arm.

## v3.3.0 — pppd, strongSwan and Tor security fixes, Gatekeeper no longer races a firewall restart

- **pppd: CVE-2026-85495.** `lcp_reqci()` wrote one Configure-NAK entry per repeated option into a
  fixed 1500-byte buffer with no bound, so a PPPoE peer (the ISP's access concentrator or a rogue one
  on the WAN segment) could overrun it before authentication by repeating an option a few hundred
  times. Ported from ppp 2.5.4: each option type is processed once and duplicates are ignored with
  one warning, and a NAK that would outgrow the buffer becomes a Configure-Reject. Exposed mainly
  with PPPoE authentication set to CHAP.
- **pppd: GHSA-j686-vmph-4m7c.** An MS-CHAP challenge shorter than the protocol requires was read
  past its end, leaking up to 15 bytes into the response; it now gets an empty response. The
  `ascii2unicode` length clamp from 2.5.4 is also taken.
- **strongSwan: seven CVEs from 2026-09-07.** The official patches, applied as-is:
  CVE-2026-78123 and -78124 (PKCS#7 in the openssl plugin), -78129 (PKCS#5 parameters), -78130,
  -78131 and -78132 (x509 attribute certificates), -78134 (EAP inner-authentication identity
  binding). IPsec is off by default.
- **Tor 0.4.9.13.** Ten fixes rated High upstream, among them a use-after-free on a failed TLS
  handshake, a reverse-DNS double free and a stream-isolation bypass; geoip and fallback
  directories refreshed. Taken from the signature-verified release tarball. Tor is off by default.
- **Gatekeeper no longer races a firewall restart (field, RT-BE96U).** After a System-page Apply,
  the firewall rebuild re-applied Gatekeeper while `gkd`'s self-heal applied it a second time.
  iptables here has no lock between writers, so the two lost each other's updates: Gatekeeper's
  per-device rules came out in the wrong order, and a VLAN network lost its WAN accept rule, so new
  connections from that VLAN were dropped until the network was restarted. Every Gatekeeper apply now
  runs under the lock the firewall rebuild holds, and the self-heal skips the apply when the rebuild
  has already restored the chains. Rule Status showed it as D3b and G2 rows turning Unsuccessful.
- **Rule Status:** VPN-server and port-forward rows on a box blocking many countries (field,
  RT-BE86U).** The WAN test address is chosen from a list so that one the threat feed blocks is
  skipped, but only the first 32 block lists were checked. Warden adds one list per blocked country
  ahead of the threat feed's, so with about 30 countries blocked the feed was never checked and the
  rows were tested from an address it drops. Every list is checked now (`reaper_fwsim` 1.8). Report
  only; no rule changes.

## v3.2.9 — OpenSSL 3.5.9, the first-boot box finishes setup, Dual WAN backup shown, USB format works

- **OpenSSL 3.5.9: CVE-2026-84782 (High).** The DTLS retransmission logic resumed a suspended
  handshake write from a stale buffer offset, so a retransmission could disclose heap memory to the
  peer or crash. Also fixed, all Low: CVE-2026-35189 (relative CRLDP memory growth), CVE-2026-35191
  (QUIC amplification credit), CVE-2026-42772 (QUIC O(n²) reassembly), CVE-2026-54872 (non-NIST EC
  scalar-multiplication timing), CVE-2026-54873 (QUIC STREAM fragment memory). Taken from the release
  tarball (signature verified) with the two carried differences of the 3.5.8 import (RSDNTWK): the
  Broadcom build targets in `Configurations/10-main.conf` and no empty submodule directories. Same
  library SONAME; the closed components still reach it through the 1.1 shim.
- **IPv6: CVE-2023-52340.** Forged ICMPv6 Packet Too Big messages, accepted from the WAN, each add
  a route-cache exception; past the 4,096 `net.ipv6.route.max_size` default, `dst_alloc()` fails
  and neighbour discovery stops, taking IPv6 down. rc now sets `max_size` to `INT_MAX` at boot, the
  same change as mainline `af6d10345ca7`; the GC and exception expiry still bound the cache. Only
  boxes with IPv6 enabled were exposed.
- **e2fsprogs 1.45.6: CVE-2022-1304.** An extent-tree leaf with zero entries sent libext2fs out of
  bounds; the disk check (`e2fsck`, run on a USB app-folder disk at mount, from the USB page and on schedule)
  could be attacked with a crafted disk. Upstream `ab51d587bb9b` (1.46.6) applied.
- **First-boot setup box: the main network is usable on the Network page.** The banner's box wrote
  the radios and Smart Connect but never ran the SDN reconcile, so a factory box kept its single
  default profile row until some later SDN apply, and the Network page's main card could not be
  opened (adding a guest network was the workaround, because that apply is the reconcile). The box's
  CGI now calls `sync_apgx_to_wlunit()` before it commits and the page's apply ends in `restart_sdn`,
  the order every stock SDN writer uses.
- **USB Format and Scan reach the right disk (field, RT-BE86U).** The page posted `diskmon_usbport`
  through `start_apply`, which rewrites every `diskmon_*` key, so the port never reached rc: Format
  did nothing and `disk_monitor` then crashed on a missing disk. The page now sets the port through
  `change_diskmon_unit` and reads it back before scanning or formatting (which also stops a two-disk
  box acting on the wrong disk); `start_diskformat` returns cleanly when the disk is gone and reports
  a failed format; the scan says when a FAT/exFAT volume cannot be checked.
- **Dynamic puncturing survives a wireless restart (field, GT-BE98).** `restart_wireless` never
  stopped `rpunctd`, so the controller kept arming measurement windows through the radio teardown and
  a dongle radio could die until reboot. It is now stopped before the radios go down and started after
  they are ready, and it touches no radio while they are not.
- **Dual WAN: the backup line is shown and lit.** The Dashboard read unit 0 only; it now follows
  `wan_primary`, so a fail-over shows the backup line as connected with its address. The WAN LED
  logic is in a closed ASUS object that lights white only for the WAN port; a connected backup line
  now lights the LED red and white together, red alone while it is down, and the stock logic repaints
  it on fail-back.
- **Rules engine.** A group, zone or zone-policy list longer than the engine takes used to drop the
  rest silently; each cap now logs once per ruleset and the page refuses it at save. The confirmed
  snapshot on `/jffs` is written in full before any file is replaced, a boot that finds snapshot files
  without their completion marker re-adopts them instead of saving empty lists over them, and a save
  that fails (a full `/jffs`) keeps the draft and says so.
- **Warden applies in one batch.** Its rules are restored with one `iptables-restore --noflush` per
  stack instead of one command per rule, with a per-rule fallback.
- **Rule Status tests a rule from its own zone.** A rules-engine witness entered from the LAN bridge
  whatever zone the rule named, so a VLAN-only drop was judged by the stock LAN accept and a VLAN-only
  accept could read OK without being tested. It now enters on the rule's source zone from that
  subnet and aims at the router's address there, or at the destination zone for a forward rule; a zone
  with no live interface gives no row (`reaper_fwsim` 1.7). Report only; no rule changes.
- **AiMesh: "Ethernet Backhaul Mode" is now "Ethernet-Only Backhaul".** The setting forbids the
  wireless fallback; wired backhaul already works with it off.
- **Diagnostics v1.3.24** adds roaming, scheduler, DFS and auth/PMF settings, roamast and radar event
  counts, and a warning when the log store is in RAM while a USB disk is attached.
- **Dictionaries.** 4 tokens added and 4 relabelled in all 25 packs.

## v3.2.8 — preamble puncturing: a static slice per radio, and a dynamic controller that picks one

- **Static preamble puncturing (Wireless › Settings, RT-BE96U-measured).** A Wi-Fi 7 radio can
  switch off one slice of a wide channel and keep the rest, instead of narrowing the whole channel.
  The driver has had the control (`wl eht dissubchan`) all along; nothing in the firmware called it.
  A new per-radio row offers the legal slices: one 20 MHz at 80 MHz (not the primary), one 40 or
  80 MHz at 320 MHz outside the primary 80 (160 MHz is driver-judged), as **Fixed channel** (tied to
  one chanspec) or **Follow channel** (tied to the width, so it survives acsd and DFS moves). The
  pattern applies live, without a radio restart; the beacon's EHT Operation element advertises it
  and the driver narrows the HE Operation width for Wi-Fi 6 clients by itself. A wireless restart
  clears it, so a one-shot applier (`rc/reaper_punct.c`) re-applies it at boot, after every
  wireless start, on the page's apply and on the rwatch tick, and clears only what it set. State in
  `/tmp/reaper_punct.state`; diag section 7 reports setting, live pattern and result. Off by default.
- **Dynamic preamble puncturing (`rpunctd`).** Broadcom's own dynamic puncturing is compiled out of
  this SDK, so this is a policy layer over the static control: *dynamic selection, static
  application*. Every 10 s the controller asks the driver for one timed `chanim_stats` window,
  which is the only form that fills the per-sub-band carrier-sense counters (pri20, sec20, sec40,
  sec80 - measured; the accumulators never do), keeps rolling averages, and evaluates slowly: a
  slice must stay above the trigger for the hold time, the candidate must be legal and score a
  minimum expected-capacity gain (kept width × free airtime; a cleaner 240 loses to a slightly
  noisy 320), and a minimum interval must have passed since the last change. Restoration needs the
  long clean hold and a meaningful gain too, with a backoff when a restore did not hold. Presets
  Conservative (default: 80 % trigger, 60 s hold, 20 % gain, 300 s interval), Balanced and
  Aggressive; minimum gain and hold are overridable. At 320 MHz the counters resolve only the
  secondary 80 of the primary 160; the far 160 is a remainder. **Passive telemetry** acts on what
  the counters resolve; the **idle** and **active confirmation scan** sources let the radio listen
  passively on a candidate's own 20 MHz channels for about a second (measured, clients stay) and
  read the per-channel figures back from `chanim_stats all`. Every decision is one syslog line that
  says why (`rpunctd`); the applier stays the one writer. A refused bitmap is blacklisted for the
  channel, three refusals or two disruptive applies (a channel-switch announcement, a moved
  chanspec, lost clients) fall back to no puncturing with slowed timers, telemetry loss holds the
  current pattern, and the daemon never restarts wireless. It runs only while a radio is set to
  Dynamic, exits when none is, and is restarted by the rwatch tick if it dies. Wireless › Wireless
  Quality gains a read-only card (state, excluded slice, busy per slice, candidate, last change and
  why); Settings shows a one-line status. Setting: `wlN_punct = dyn|<preset>|<source>|<gain>|<hold>`.
  Not gated on routing mode. Decision core host-tested (`test_punct_dyn.py`, 30 checks).
- **Dynamic puncturing: the controller's file always says what it believes is on the radio (crawl
  2026-09-26).** A refused or failed apply used to leave its bitmap in `/tmp/reaper_punct.dyn`, so
  the rwatch tick sent a refused slice to the driver every five minutes, or applied a failed one
  while the controller and the card said none - and nothing cleared it. The file now mirrors the
  controller's belief and carries the channel the choice was made on: a restarted controller
  resumes a slice only on that channel and takes a stale one off, and every tick the applier's
  record is reconciled against the belief (a slice that fell off the radio is forgotten, one the
  controller did not choose is taken off). The controller also waits for an idle applier before
  running it, gates interface names before they reach a shell (the applier too), reads the raw
  chanspec without a fork and parses the printed form only on a change, and no longer logs "below
  80 MHz" every tick on a narrow channel.
- **Front chains: what may sit ahead of them, decided once.** The narrowness patterns hook.sh and
  rwatch 3d judge a rule by come from one header (`rc/reaper_hook.h`). In FORWARD only a
  destination now counts as narrow: a port-only or interface-only ACCEPT there passed every device
  to every host on that port past Warden, Gatekeeper and the rules engine, and stayed there. INPUT
  and OUTPUT keep port-or-destination. A RETURN inside a user chain no longer counts as a bypass
  (it resumes the base chain), so a whitelist chain ahead is tolerated instead of fought; a negated
  match narrows nothing. Pinned by `test_front_narrow.py` on the shell lifted from both emitters.
- **Rule Status re-walk off the request path.** "Re-check now" ran reaper_fwsim inside httpd,
  which serves one request at a time, so every admin page stalled for the walk (up to 12 s). It is
  a detached worker now; the page shows the current report and polls until its timestamp moves.
- **Wireless Quality: the puncturing card polls once a minute with no Dynamic radio, and not at
  all in a hidden tab.**
- **strongSwan 6.0.4: CVE-2026-78127** (payload enumerator leaked on a truncated log line,
  pre-authentication), **CVE-2026-78135** (CREATE_CHILD_SA accepted on an unestablished IKE_SA before
  EAP completed), **CVE-2026-78133** (use-after-free after a failed passive multi-KE rekeying
  collision) - the upstream 6.1.0 fixes applied to the vendored source. The IPsec server ships off.
- **Kernel: CVE-2026-90110.** The inetpeer tree was ordered by raw address, so a remote sender could
  shape it; mainline's SipHash ordering backported to 4.19.294.
- **`wlcsm_bindfix` default removed** - the shim was retired in v3.1.8 and the leftover default
  made every box log "retired" on every boot. The Reaper daemons' build outputs are git-ignored.
- **Add-on installers find their menu anchor again (field: Skynet, MerlinAU, YazFi).** Third-party
  installers register their page by appending a line to the menu tree after the stock line of the
  page they extend; Skynet appends after the stock firewall page, MerlinAU after the firmware page.
  Reaper had retired that line and the others it replaced with native pages (firewall, wireless,
  firmware, backup, Sysinfo, QoS, traffic statistics, connections), so those seds matched nothing
  and the add-on had no tab. The retired lines are back as hidden entries, which the shell and the
  dashboard skip; a `user<N>.asp` inserted beside one is lifted into the Addons section like every
  other add-on page. YazFi anchors on a plain `Guest_network.asp` line that 3006 only names inside a
  ternary (stock Merlin included); a hidden line for it is added too. FlexQoS gets no anchor: it
  refuses to install without Adaptive QoS (`qos_type=1`), which Reaper retired with the DPI stack.
- **Dual WAN: no line-switch ping-pong at boot (stock ASUS `wanduck`, every model; field,
  GT-BE98).** A line switch restarts the line it leaves, and the grace before the next switch was
  `wandog_maxfail` x interval (~6 s), while a LAN-port WAN takes 15-20 s to come back. From boot the
  two lines kept failing each other over until they happened to be up together. After a switch
  the next one now waits up to 30 s, and the hold ends as soon as the new line connects; a line
  that is really down still switches when the hold ends,
  and an unplugged USB modem is not held. The hold logs once per switch under `wanduck`.
- **Nine stock `wanduck` defects (every model; review of the whole file).** The backup-line DNS probe's
  child could return out of its fork into a second main loop with an armed alarm, and a short read
  returned the parent's uninitialized status; the backup ping probe leaked its `getaddrinfo` result on
  every scan of an outage; the IPv6 exemption in the ping probe let any `wandog_target` reach `popen`
  unvalidated (it now requires an IPv6 literal); the redirect web server lost its terminator on a
  full-size request and on the URL/host cap paths, indexed before the buffer on a request under four
  bytes, cut a five-digit HTTPS LAN port to four, and never closed an idle client, so 100 of them
  wedged it (idle clients are now swept after 30 s).
- **Diagnostics v1.3.22.** Section 7 reports the puncturing setting, live pattern, applier result
  and the controller's state (WARN when `rpunctd` should run and does not). Section 5 gains a Dual
  WAN block - `wans_mode`, `wan_primary`, the watchdog and DNS-probe settings, both units' state,
  address and gateway presence, and the live default route (WARN when there is none) - and prints
  `message_loglevel` / `log_level` with an INFO finding when `rc` and `wanduck` lines are being
  dropped (field, GT-BE98 dual-WAN report).
- **Diagnostics v1.3.23: the hardware, stated.** Section 1 gains a hardware block: the SoC name and
  revision as the chip-ID register reports them (`/proc/socinfo` - a BCM6813 and a BCM4916 both
  run the 96813 platform), CPU and DDR clocks and DDR size, the boot loader's board ID (the device
  tree the unit booted), the LAN switch actually running (Realtek RTL8372, MaxLinear, or Broadcom
  only) and each radio's chip and revision. One model name covers several boards - the GT-BE98
  ships as `GT-BE98` (RTL8372 switch), `GT-BE98_BCM` (Broadcom PHYs) and `GT-BE98_ICP`, the RT-BE96U
  has a B0 board - and rc switches its port handling on that ID, so a variant board now raises an
  INFO finding instead of having to be inferred from the process list (field, GT-BE98).
- **Dictionaries.** 39 tokens added in all 25 packs, translated; two help texts extended.

## v3.2.7 — Dual WAN fail-back no longer restarts the primary WAN in a loop

- **Fail-back loop fixed (stock ASUS `wanduck`, every model).** In fail-back mode the primary line's
  disconnect counter doubles as the fail-back counter while the backup line is active, and reaches
  `wandog_fb_count` (default 4). Returning to the primary never reset it, so the primary became the
  active line already at or above `wandog_maxfail` (default 2). One disconnected check just after
  fail-back, while the default route still pointed at the backup, switched back to the backup and
  issued `restart_wan_if` for the primary, dropping a PPPoE session that had just come up. The primary
  recovered, failed back and the cycle repeated; unplugging the backup stopped it only because a
  disconnected primary is not counted while the other line has no link. The counter is now reset on
  fail-back. Reported on a GT-BE98 with PPPoE on the WAN port and a LAN-port WAN as backup.

## v3.2.6 — Asuswrt-Merlin 3006.102.9 carry: OpenVPN 2.7.7, tzdata 2026c, a 2048-bit DH floor

- **Carried from Asuswrt-Merlin 3006.102.9** (Eric Sauvageau unless noted; cherry-picked with
  authorship kept): OpenVPN 2.7.7; IANA tzdata 2026c; Wireless Log fixes for Repeater and Media
  Bridge modes, with the follow-up DFS fix; the System Log page stops querying the router while
  auto-refresh is off; two MultiWAN help-popup fixes; a parallel libimobiledevice build; amtm 7.0
  (Decoderman). The rest of 3006.102.9 was already in the tree (OpenSSL 3.5, Tor 0.4.9.11 with
  IPv6, the Brahma-B53 mitigation backport) or is not carried: the hardware AQM QoS mode (Reaper's
  Hardware QoS engines cover it), EasyRSA 3 (the existing certificate path is fixed for OpenSSL 3.5
  and checked on every build), the FTP TLS upgrade change, and the OpenVPN/Tor switch restyle.
- **Time zones.** The zoneinfo tree dated from a 2017 ASUS GPL merge. About 28 zone names gave the
  wrong offset under current rules (Mexico, Egypt, Greenland, Kazakhstan, Mongolia, Paraguay, Sudan,
  North Korea and others); US zones were already correct. New names include `Europe/Kyiv`,
  `America/Nuuk` and `Pacific/Kanton`. The router's own clock follows the POSIX rule the GUI writes to
  `TZ`; the database feeds `/etc/localtime` and anything that names a region/city zone.
- **OpenVPN server DH is at least 2048 bits.** Upstream raised the weak-DH warning from 1024 to 2048
  bits but left the replacement test at 1024, so a 1024–2047-bit DH was warned about and still used,
  and OpenSSL 3.x rejects it at the security level OpenVPN requests. Any DH under 2048 bits is now
  replaced with the built-in RFC 3526 2048-bit group.

## v3.2.5 — Samba and the Traffic Analyzer ship off

- **Optional features ship off.** A factory-reset or new router no longer starts an SMB file
  server when a disk is plugged in: `enable_samba` and `smbd_enable` default to `0` (stock ships
  `1`). Turn sharing on under USB Application › Network Place. The Traffic Analyzer collector
  (`rtraf_enable`) also defaults to `0`; the Traffic page's own switch turns it on. Defaults only
  apply after a factory reset or on clean NVRAM; an upgraded router keeps its current values.
  Unchanged on purpose: the self-monitor (`rwatch_enable`), and the PPPoE re-dial and stock
  Traffic Monitor history, which have no switch in the GUI. The Reaper theme is untouched. Same
  change on all six models.

## v3.2.4 — a policy-routing rule to a WireGuard client brings the replies home

- **A source rule to a WireGuard client now works.** The rule marked the flow's first packet and
  saved the mark on the connection, as intended, but the `REAPER_PBR` jump has no input
  interface, so the reply arriving from the tunnel had the same mark restored and was routed by
  the client's table. That table holds only the two half-default routes into the tunnel, with no
  LAN route, so the reply went back into the tunnel and the LAN host never saw it. OpenVPN
  targets were unaffected (their tables carry the LAN route), as was VPN Director. The chain now
  opens with `-m conntrack --ctdir REPLY -j RETURN` in both families, ahead of the restores, so
  replies route by `main`. The rule walker models it. Found from a tester capture on an
  RT-BE86U; reproduced and verified in a network-namespace model. **Metal confirmation owed.**

## v3.2.3 — locked Settings cells say why, four-radio fixes, Warden and boot efficiency

- **A locked Settings cell says why on hover.** Every greyed control on the Wireless › Settings tab
  carries its reason in the cell's tooltip: MLO holds the radio on, Legacy mode parks it, WMM is a
  choice in Legacy only, MU-MIMO follows the OFDMA choice, a fixed channel parks the auto-channel
  options, AMPDU RTS off parks the RTS threshold, and so on. Greyed stays the only visible signal.
  Sixteen reason texts, translated in all 25 packs.
- **Settings tab fixes from a four-radio tester.** Numeric boxes are as wide as the selects around
  them: the unit sits inside the box. An nvram key shown in two columns on a box with two 5 GHz
  radios (the DFS and U-NII-4 auto-channel options) is mirrored on change, counted once and posted
  once; before, each copy counted and the untouched second column silently won at apply. The row's
  help says what the boxes are and that a fixed DFS channel still moves when radar is detected.
  Extension Channel offers only the sidebands the driver lists for the chosen channel (13 is Below
  only, 1 is Above only); the composer already corrected an impossible pick, the page showed the
  other one. Fragmentation Threshold's help says it is editable in Legacy mode only. **Behaviour
  change:** *Set AP Isolated* leaves the tab. On this build isolation is a per-network setting on
  the Network menu, and the per-radio key here reached only the primary BSS.
- **Warden no longer applies inside the boot sequence.** The synchronous apply in `start_services`
  was about 6 s of pid 1 on the path to the WAN (the cache split, the per-set ipset restore, the
  counter snapshot and 317 iptables calls), and the WAN-up firewall build then deleted those chains
  and re-ran the same script about 15 s later, so the boot-time run protected nothing. Warden now
  arms at the first firewall build after boot, keyed on a marker that build writes; on a normal
  router that is WAN-up. Enabling it from the page later still arms at once, and a router that never
  gets a WAN is armed by the watchdog's heal, which says so in the log instead of reporting a fault.
  AP, repeater and media-bridge modes are unchanged.
- **The idle CPU burn in init is fixed at both sources.** Every wake of init cost four full `/proc`
  scans, and an idle RT-BE96U woke it about 1.4 times a second: the stock WAN watcher re-requested
  the autowan port prober on every 5 s scan while the WAN was connected (now once a minute while
  connected, every 5 s in any other state, so a moved cable is re-detected as before; dual WAN never
  reaches that code), and the traffic collector's bounded-command wrapper stranded one `sleep` on
  pid 1 for every QoS class query (the watcher now reaps its own sleep). Measured before the change:
  init at 4.5 % of a core on an idle router.
- **Boot waits that guarded an observable condition now poll it.** The two 3-second sleeps around
  the `/data` mount and the kernel nvram module, the one-second sleep after `hotplug2` starts and
  the 300 ms wait before `debug_monitor` (which only served a previous instance) each become a
  bounded poll: the mount point, the netlink family the module registers, the uevent socket, an
  existing instance. About 7 s on every boot. Sibling-model boots are the beta soak.
- **Three daemons stay.** The review had `netool`, `sysstate` and `dns_dpi_check` as consumer-less;
  re-checked at the moment of change, each has one on this build (the Network Analysis and Netstat
  pages, the feedback report, the Bandwidth Monitor's dnsqd). Nothing dropped.
- **Dictionaries.** 17 tokens added in all 25 packs, translated (lockstep 7036). The 33
  English-seeded Settings and Warden texts from v3.2.2 stay English this release.

## v3.2.2 — one Wireless Settings tab replaces General and Professional, Warden's counters add up

- **One Wireless › Settings tab replaces the General and Professional tabs.** Every radio setting a
  user can change is on one page, a column per band, applied once with one wireless restart. Network
  name, security, Wi-Fi 6 and 7 mode and Smart Connect stay on the Network menu, where the SDN
  profile owns them. The channel and bandwidth rows offer what the driver reports for each band (new
  httpd hook `wlpro_chanspecs`) and fold into `wl<unit>_chanspec` exactly as the General tab did;
  the wireless scheduler edits a 7×24 grid and writes the V2 off-time rules the watchdog reads on
  this build. The stock General and Professional pages and the retired Reaper page redirect here. A
  value a rule forces (WMM on outside Legacy, MU-MIMO from OFDMA, TX bursting off under pre-emptive
  Bluetooth, beamforming under MU-MIMO, scheduler off under MLO) is written at apply as a derived
  heal when nvram disagrees, as the Wi-Fi 6 heal already was. Long option lists no longer close when
  their scrollbar is used. The v3.2.1 Wireless Mode row and its Wi-Fi 6 coupling carry over
  unchanged.
- **The seven rows removed in v3.2.0 are back, locked only where stock locks them.** WMM, MU-MIMO,
  explicit and universal beamforming, modulation scheme, AMPDU aggregation and Bluetooth coexistence
  are on the Settings tab per band; Legacy mode parks what stock parks, WMM is a choice in Legacy
  only, MU-MIMO follows the OFDMA choice, Fragmentation Threshold is editable in Legacy only. Greyed
  is the only signal. **Behaviour change:** this supersedes the v3.2.0 removal note.
- **The radio toggle is linked to the tabs that also drive it.** A radio cannot be switched off
  while MLO is enabled, and the scheduler is greyed while MLO holds every radio on; the MLO tab
  forces every radio on, and stock refuses the same way. Applying a radio-off in router or AP mode
  confirms first, because the setting reaches AiMesh nodes. AMPDU RTS set to Disable greys and parks
  that radio's RTS threshold.
- **Warden's counters add up.** The checkpoint and statistics scripts read the total and the
  country, threat and manual buckets from separate `iptables` listings, so a packet arriving between
  the reads was banked in a bucket but not in the total and then zeroed: the durable store drifted a
  few packets per 15-minute checkpoint, forever, with Unclassified clamped at zero. Both now take
  one whole-table listing per stack and parse every figure from it. The stat reads **Blocked
  packets**, and a card under "How Warden works" says what the number is: packets, not attempts, and
  never equal to the 400-line log view, which is gated on logging.
- **Traffic, QoS and QoS Diag say Download and Upload in every language.** The three pages reused
  the stock file-upload button token as a legend label, and in Russian that verb is the same word as
  the stock "Download" label, so the legend read one word twice (field report). New noun tokens,
  seeded from the speed-test labels, with the Russian corrected.
- **Dictionaries.** 35 tokens added and two retired in all 25 packs (lockstep 7019); 33 of the new
  ones (the Settings row texts and the Warden card) are English-seeded in the 24 non-English packs,
  owed to the next translation pass.

## v3.2.1 — Wireless Mode returns with its Wi-Fi 6 coupling, the Professional page keeps only settings a user can change, Rule Status walker fixes

- **Wireless Mode is back on the WiFi Professional page, with the coupling it never had.** Per
  radio, stock's own option sets: 2.4 GHz Auto / N only / Legacy; 5 GHz Auto / AX only /
  N-AC-AX mixed / Legacy; 6 GHz Auto / AX only. Every mode except Auto, N/AC/AX mixed and AX only
  makes bringup write `wl<unit>_11ax=0`, which removes Wi-Fi 6 and, because Wi-Fi 7 rides on it,
  Wi-Fi 7 too, and nothing in the firmware ever wrote it back: `rc/init.c` seeds the key only when
  unset and stock hides both selects on Wi-Fi 7 platforms. Apply now writes `wl<unit>_11ax=1`
  whenever the mode being applied allows Wi-Fi 6 and the stored value is not 1, so a radio once set
  to N only recovers. OFDMA is greyed under a mode without Wi-Fi 6, AMPDU RTS and RTS Threshold
  under Legacy, Disable 802.11b unless Auto; a mode that drops Wi-Fi 6 asks first, AX only asks with
  stock's note. **Behaviour change:** this supersedes the v3.2.0 note that Wireless Mode is no
  longer exposed; the `nvram set` recovery is no longer needed, and on its own it was incomplete.
- **Seven Professional rows removed.** WMM, MU-MIMO, explicit and universal beamforming, modulation
  scheme, AMPDU aggregation and Bluetooth coexistence are gone; stock hides all of them on Wi-Fi 7
  platforms. Bringup consumes several (`txbf` into the beamforming caps, `turbo_qam` into
  `vht_features`, `mumimo` into `mu_features`) and forces WMM on in Auto, the only mode most
  radios run, so a free control could only mislead or degrade. MU-MIMO now follows the OFDMA choice
  at apply, as stock derives it. Roaming assistant validates to stock's range, -90 to -40 dBm with
  0 meaning off.
- **The radio toggle is linked to the tabs that also drive it.** A radio that is on cannot be
  switched off while MLO is enabled; the MLO tab forces every radio on, and stock refuses the same
  way. A radio the wireless scheduler owns wears a chip, since the schedule decides when it is
  actually up. Applying a radio-off in router or AP mode confirms first, because the setting
  reaches AiMesh nodes. AMPDU RTS set to Disable greys and parks that radio's RTS and Fragmentation
  thresholds.
- **Rule Status: a policy-routing rule behind ipset rules is witnessed again.** The walker capped
  the policy-routing rows at eight and counted the set-keyed notes against the cap, so a
  source-address rule behind eight ipset rules never produced a row (field, v3.1.9). Cap raised to
  32. The out-of-scope note reaches the page whole in both columns; its buffers were 120 and 100
  bytes against a 267-byte text. The VPN group reads "VPN", since it holds the policy-routing and
  Killswitch rows too. Walker v1.6.
- **Dictionaries.** One token added and two retired in all 25 packs.

## v3.2.0 — the Professional page keeps to its own settings, and a bridging box says why Traffic is empty

- **WiFi Professional drops the WiFi 7 Mode and Wireless Mode rows.** Both wrote a per-radio key
  (`wl<unit>_11be`, `wl<unit>_nmode_x`) through the page's generic apply with none of the SAE and
  Smart Connect coupling the stock surfaces enforce, so 11be could be raised on a band whose crypto
  cannot advertise EHT, and "N only" set `11ax=0` at bringup, which drops HE and with it EHT. A
  GT-BE98 report on 2026-09-18 was exactly that: 2.4 GHz beaconing HT only, so the phone correctly
  showed no Wi-Fi 6 or 7 badge on that band. Wi-Fi 7 is chosen per network on the Network menu.
  **Behaviour change:** Wireless Mode is no longer exposed anywhere in the Reaper interface. A band
  left on "N only" recovers with `nvram set wl<unit>_nmode_x=0; nvram commit; service
  restart_wireless`, where the 2.4 GHz unit is `wl0` on every model except the quad-band GT-BE98
  and GT-BE98 Pro, where it is `wl3` (`nvram get wl<unit>_nband` answers `2` for 2.4 GHz). Four
  dictionary tokens retired from all 25 packs.
- **Traffic Analyzer says why it is empty in a bridging mode.** `rtrafd` accounts from the
  connection tracking table, which an Access Point, repeater or media bridge never populates, so the
  collector is deliberately idle there and the page was blank. It now shows a note naming the
  operation mode; routing mode is unchanged.
- **Two help buttons reach the guide again.** The Storage and Analytics `?` buttons linked a guide
  heading renamed on 2026-08-29, and the Failover button on v3.1.1 images links one renamed in
  v3.1.2; GitHub opens the top of the page for an unknown anchor. The two page links now name the
  live heading, and the guide carries anchors for both old slugs so images already in the field
  resolve too.
- **Reminder from v3.1.9: Policy Routing is first-match-wins.** The first rule to match a packet
  decides and nothing below it can overturn that. A list tuned to the old last-match order routes
  differently; put specific rules above broad ones.

## v3.1.9 — policy routing rule order, firewall rebuild contention, unchecked rule adds

- **Policy Routing is first-match-wins.** Selector rules in the `REAPER_PBR` mangle chain now carry
  `-m mark --mark 0x0/$MASK`, so the first rule to match a packet is the only one that writes a
  verdict. Previously `MARK` did not terminate the chain and `--set-xmark` overwrote the masked
  nibble, so every matching rule ran and the last in the list won: a broad source rule sitting below
  a specific ipset or domain rule silently overrode it. VPN Director was unaffected, its source rule
  being an `ip rule` at pref 10210 against the marks at 9002 — which is why the same device followed
  its destination rules when routed one way and not the other. **Behaviour change:** a list built
  around the old order will route differently. Put specific rules above broad ones.
- **Firewall rebuild no longer contends with itself.** One QoS apply rebuilt the firewall, after
  which three Reaper layer applies, `hook.sh`, the rwatch watchdog and an out-of-tree DNS carve-out
  watcher competed for FORWARD position 1 for 50 s, costing access-restricted devices DNS each round.
  Four changes: Gatekeeper RETURNs router-redirected DNS (`--ctstate DNAT --ctorigdstport 53`);
  `hook.sh` computes its position with the rwatch classifier instead of `-I 1`; Warden builds and
  refills its sets before teardown and replays the cache in one pass, cutting chain absence from 17 s
  to milliseconds; rwatch confirms a missing chain over two ticks and re-checks under the firewall
  lock before acting.
- **Rule additions are retried and counted.** This platform's `iptables` has no lock, so a concurrent
  writer can make an add fail, and Gatekeeper and Warden each issued a few hundred adds without
  checking any. On one box 2 rules of 126 were missing at boot, one of them an internet-only device's
  pass rule. Every add now retries once, failures are counted in `/tmp/gk/failcount` and
  `/tmp/rwarden/failcount` and named in the log, and `gkd` re-applies while the count is non-zero.
- **A DNS intercept fails open.** A Service Intercept aimed at the resolver the DNS Health Check
  watches is closed while that resolver is down and reopened when it answers, with the port's
  conntrack entries flushed at each switch.
- **QoS: L4S marking and the WMM downstream stamp removed.** L4S was never accepted by the traffic
  manager on this port, and its rejection abandoned the whole priority correction, leaving the stock
  inverted queue layout in place while the toggle stayed on. The WMM lift was measured to halve
  wireless throughput in both directions by defeating frame aggregation. Both are gone from the page,
  the engine and the defaults. The download policer stays, opt-in.
- **DoS protection reports its armed state, not its setting.** The guard is hooked only while
  `fw_enable_x` is on and the box is routing, so a DoS toggle under a switched-off firewall saved
  and armed nothing. The toggle is now dimmed with the reason, the status strip reports armed state,
  and Rule Status gains row H1b, which asks the live table whether the WAN actually jumps to
  `SECURITY`.
- **Rule Status names its stand-in addresses.** The tab walks using generated addresses that are
  never sent anywhere, one of which resembles an ordinary LAN client. They are now listed as
  stand-ins rather than printed bare in every row that uses one.
- **The Dashboard rail marks its own page.** `Main_ReaperDash.asp` draws its own rail and never
  marked the Dashboard entry as current.

## v3.1.8 — vendor WLCSM libraries, Rule Status false reds, System Information

- **The nvram wedge is fixed with the vendor's own libraries.** The settings store could hang: pages
  stall, `nvram` calls never return, Warden goes down, and only a reboot clears it. The cause sits
  inside two closed Broadcom libraries. ASUS stock 9.0.0.6.102_42015, on the same platform release as
  this build, passes the forced-collision test 10 times out of 10 where the base wedges:
  `libnvram.so` and `libwlcsm.so` close their channels on re-init, stop aliasing the saved process ID
  in the port candidate, clean up the error path, and bound the settings-dump retry with backoff.
  Both files now ship unmodified in every model's image, with the source image, its hash and the
  disassembly deltas recorded. Reaper's preload shim is retired and its Tools → Other Settings toggle
  removed, a leftover preload file is cleaned up once, and the watchdog's hung-nvram reaper stays as
  the safety net. Sibling branches carry the pair on their own platform trees; the clean-room build
  takes it from a hash-pinned archive.
- **Rule Status: false reds removed, and the tab is advisory by design.** Two field reports shared one
  cause — the walker's synthetic witness addresses could fall inside a live source set, so the row
  tested the address rather than the feature. Witness addresses are now probed against every
  source-side set and the first unclaimed candidate is used; a fully claimed set is reported as such
  rather than guessed. A model review over every connection class fixed the remaining false reds:
  multicast, negated ICMP type names, dual-WAN units, DHCP's source port, the admin allowlist on
  WAN-side admin rows, DMZ and linked SDNs, unmodelled protocol names, and inert targets such as
  TCPMSS. Three rows that had been wrongly green were added: a router-address high port that must not
  be translated, and INVALID-state traffic toward the LAN and toward the router. A set-keyed routing
  row now reports that its members resolve at run time instead of turning red, and three rows that
  read a key nothing ever wrote now read Warden's real ban list. Advisory means rwatch never raises a
  failure on a red row, the diagnostics bundle files it as information, the sidebar badge is gone, and
  the tab states it.
- **System Information rebuilt as a native page.** It reads the same three status endpoints as the
  stock page but parses them instead of executing the response as script — stock pulls
  `/ajax_sysinfo.asp` with jQuery `dataType:'script'`. Data is grouped by the question being asked
  rather than by the daemon that produced it, and band labels come from the radios rather than a
  hardcoded `based_modelid` switch that mislabels any model not in its list. Costs 42 new `RSYS_*`
  tokens across all 25 packs. The stock page is retired behind a redirect and left byte-pristine.
- **The WireGuard policy-routing guide is corrected.** It said a rule that would overflow the
  accelerator-bypass table, or that named an absent interface, was refused. That has not been true
  since v3.1.2: the rule always goes in, a missing bypass is a named partial failure, and since
  v3.1.7 a bypass for a tunnel that is not up is recorded as pending and installed when the client
  starts.

## v3.1.7 — the Rule Status walker, a firewall restore race, Gatekeeper and VLAN apply fixes

- **New Rule Status tab: does the loaded table do what the pages claim?** Each feature owns a handful
  of witness packets — ingress interface, addresses, protocol and port, connection state, and the
  verdict the feature promises. After every firewall change the router walks each one through the
  live tables in kernel order and reports the verdict together with the rule that decided it. Red
  names the rule that caught the packet; *depends* marks a row sitting behind a match the walker does
  not model (string, time, policy, u32); *n/a* means the router has no such network. The walker only
  reads. It covers 944 rules in under a second on the RT-BE96U.
- **The verdict reaches you without opening the tab.** The dashboard's Security card gains a Rule
  Status row and the Firewall page's Status tab a one-line summary, both reading the cached report so
  neither can trigger a walk. The count of failing checks sits beside **Firewall** in the sidebar
  until cleared, and shows nothing while everything holds.
- **The walker reads the routing policy database too.** A VPN kill switch is an `ip rule`, not a
  firewall rule, so a walk of the tables could never see it, and one that failed to install looked
  identical to one that worked. Catalog coverage went from 33 checks to 45, including a
  source-restricted port forward tested from a source it should refuse, a Gatekeeper-blocked device
  checked to still reach the router's admin page, and a redirected service checked that its target
  can still reach the real thing.
- **A firewall restore that loses a race no longer loses the table.** This platform's `iptables` has
  no lock, so when two processes touch a table at once the kernel refuses the second commit — and the
  firmware forks `nat-start` before it loads the filter table, so a user script that touches iptables
  there races every boot. The failure was indistinguishable from a bad rule. A commit that fails this
  way is now retried with the identical file up to five times with a widening pause, before any of
  v3.1.6's line-stripping logic is considered. The same guard covers the nat restore.
- **Removing a device from Gatekeeper makes it stay removed.** `gkd` deliberately retains a device in
  `seen.tsv` for 24 h after its last sighting so the approved list can still show name, band and
  first-seen, but the pending list read that retention as presence. Pending now also requires the
  device to be online in the current sweep or seen within 15 minutes. Retention is not presence.
- **"Applying settings" no longer hangs on a VLAN or guest-network change.** These applies restart
  networking, which destroys the reply to the request that asked for it, and the stock idiom starts
  its progress bar only from the ajax success path — so a lost reply left an indefinite dialogue. The
  error path now polls `httpd_check.xml` until httpd answers and reloads; the async path gained a 45 s
  timeout. The caller contract is unchanged, since about 75 call sites are written against
  success-only semantics.
- **WireGuard policy routing stops sending a redirected flow out of the WAN.** Two field-reported
  gaps. A connection kept its old verdict after the rule behind it changed — retarget, disable or
  toggle the master switch and existing flows carried a decision pointing nowhere, falling back to the
  WAN for the life of the connection; only a live verdict is reused now. Separately the flow-cache
  bypass a WireGuard-targeted rule needs could not be installed while the tunnel interface did not
  exist, which is the normal state at boot; starting a client re-runs that step once the interface
  appears.
- **The Security Posture card refreshes when the clock is set.** Every row was a snapshot taken as the
  page was built, so a dashboard opened during boot repeated stale answers until reloaded by hand, and
  the Rule Status row could show a "last checked" time from before the router knew the time. On a
  router already running this costs nothing.
- **Top talkers counts conversations, not connections.** Every open admin page holds several
  connections to the router, so having the traffic page open manufactured the traffic it reported.
  Flows between the same two ends fold into one row and the router itself is excluded, which is the
  rule the per-network view already used.
- **A build gate for the Diagnostics page version.** The page carries a second copy of the diag
  version, re-pinned rather than derived, so a `VER` bump could silently desync it again — which is
  what v3.1.6 had just corrected. `reaper_verify` check 27 (`diag-version`) compares the literal in
  the staged `www/Reaper_Diag.asp` against `VER` in the staged `usr/sbin/reaper_diag` and fails the
  build when they disagree, and `build-scripts/tests/test_diag_version.py` catches it at commit time,
  including a page carrying more than one version literal.
- **Theme and layout.** Plain links took the browser's default blue, and purple once visited, on a
  panel whose theme has no blue in it; they now take the theme colour everywhere, including stock
  pages, without disturbing pages that style their own. The beta badge is on every page rather than
  the dashboard alone. The Rule Status table uses the width it has, keeps its columns steady between
  groups, and stops breaking words mid-syllable.

## v3.1.6 — a refused filter line is survivable, and Access Point mode is a first-class mode

- **A filter table the kernel refuses is now loud and survivable.** `iptables-restore` is atomic, so
  one line the kernel will not take costs the whole table, and the firmware sent the restore's output
  to `/dev/null`, so nothing on the box could say which line. Field data from the RT-BE88U report:
  both copies of `/tmp/filter_rules` passed `iptables-restore --test`, yet every `restart_firewall`
  still left `start_default_filter()`'s boot skeleton loaded — no port forwards, no VPN server chains,
  no SECURITY chain, no TCPMSS clamp — for two weeks, with a working nat table, so forwarded flows
  were translated and then dropped. `reaper_restore_rules()` replaces all four filter restores, keeps
  the restore's own words under `/tmp/err_rules/<file>.err`, names the refused line in the system log,
  and reapplies without that line up to eight times. Chain declarations, the table line and `COMMIT`
  are never stripped; a refusal naming no line is logged and left alone. rwatch check `3f` recognises
  the skeleton by two chains only the full ruleset declares; diag `14f` reports which table is running.
- **Access Point, repeater and media-bridge modes are first-class.** The GT-BE19000 report turned out
  to be four Reaper surfaces assuming a routing box, in code every model shares, so the fixes are
  scoped to the operation mode and a routing box is unchanged.
  - **Socket-buffer ceilings load in every mode.** `start_firewall()` returns early when the box is
    not routing, before the block raising `net.core.rmem_max`/`wmem_max` to 16 MB and
    `netdev_max_backlog` to 4096 — so an AP ran on the stock ceiling however often the firewall was
    restarted, capping any tool that calls `setsockopt(SO_RCVBUF)`, the Ookla engine included. Those
    writes are not firewall state and no longer sit behind that guard.
  - **The dashboard counts the clients that are present.** The tiles polled `get_clientlist()` and
    dropped every row whose `isOnline` was not `1`; that flag derives from DHCP leases and conntrack,
    which a bridging box has neither of, so the dashboard showed zero while 16 stations were
    associated. In a non-routing mode the tiles read Reaper's own device store, which builds presence
    from the radio association lists, the bridge FDB and the ARP table.
  - **The Internet card names the mode.** Its verdict came from `wan0_state_t`, structurally zero
    without a WAN, so a healthy router painted its own Internet state red. It now names the operation
    mode in a neutral colour, and the live WAN poll does not start in those modes.
  - **The diagnostics report stops calling a designed idle state a fault.** `rtrafd`, `gkd` and
    `rchqd` start only when the box routes, and `rtrafd` accounts off conntrack, so "rtrafd is enabled
    but not running" was a false warning. Section `12c` now says which it is.
  The fifth item, duplicate menu entries after opening the UPnP Media Server page, is unreproduced and
  still wants a screenshot and the tester's add-on list.
- **Warden's outbound total survives its own statistics window.** The first capture of rwatch's
  outbound line found two instrumentation defects rather than a blocking defect. "Blocked so far" read
  the live counter that `fold.sh` banks and zeroes every 15 minutes, so a healthy box reported `0`
  most of the time — the figure an operator would quote to conclude outbound blocking was dead. Drops
  are now banked under their own durable key and both readers quote banked plus live. Separately an
  nvram read that timed out returned empty and took the same branch as a real `0`, advising the
  operator to enable logging that was already on; "could not be read this tick" is now its own state.
- **Policy Routing greys a Status cell that is not a live verdict.** The column stays
  configuration-derived, but the cell is dimmed while the rule or the master switch is off, so
  `Inactive · WAN` on a rule that is not installed no longer reads as something the router is doing.
- **Inherited components, third pass.** Each of the five `SECURITY.md` entries was judged in code
  rather than by version string.
  - **netatalk 3.0.5** (Time Machine): the rest of the 2022 set is closed. CVE-2022-23125
    (`copyapplfile()`) and CVE-2022-45188 (`afp_getappl()`) each read an attacker-controlled 16-bit
    length from the Desktop DB appl file into a fixed buffer with no bounds check, stack and heap
    respectively; CVE-2022-23121 (`parse_entries()`) let the entry bounds test integer-overflow and
    let a rejected entry be skipped while the caller carried on with a header it believed had parsed.
  - **Quagga 0.99.24** (zebra): CVE-2016-1245, a stack overflow in the IPv6 router-advertisement read
    path — `rtadv_recv_packet()` was handed `BUFSIZ` as the size of a 4096-byte buffer.
  - **wpa_supplicant 0.6.10** and **lighttpd 1.4.39** were retired from the list on what they
    compile. The era's headline wpa_supplicant advisories need the 4-way handshake, the TLS-based EAP
    methods or the P2P/WPS code, none of which this build contains; three commonly cited lighttpd
    advisories do not apply to this configuration. A version match is not a finding, and a version is
    not a clean bill of health.
- **Two small ones.** `shared/defaults.c` carried `log_level` twice, so the second entry was dead; and
  the Diagnostics page's hardcoded version literal had drifted from the script it fronts, so the page
  and its own report contradicted each other on screen.

---

## v3.1.5 — the Policy Routing target column, and a sixteen-item security review

- **Policy Routing: the Target column names the interface and nothing else.** The WAN row read "Out
  the WAN (VPN bypass)" while every VPN row read its interface; it now reads `WAN`, the add-rule list
  matches, the explanation is a hint on selection, and the per-row `LAN` badge is gone. What a target
  is *doing* is a state, so it moved to a **Status** column: `Active`, `Active · Killswitch` or
  `Inactive · WAN`. Anything true of every rule to an interface — the WireGuard acceleration bypass,
  what a WAN target means — is one note under the table, shown while such a rule exists.
- **The Killswitch counts only for an enabled client, as in VPN Director.** Since v3.1.3 a rule's
  `prohibit` followed its client's Killswitch; VPN Director additionally requires the client to be
  enabled before installing its own, and Reaper now applies the same test. A rule to a switched-off
  client uses the WAN rather than blocking, and enabling the client restores the prohibit through the
  same `vpnrouting` restart. Guide 4.4.7 shows the `ip rule` pair beside VPN Director's. A stale IPv6
  hint claiming a tunnel with no IPv6 always blocks is corrected — since v3.1.3 that is the
  Killswitch's decision. Language packs: 5 keys added, 3 reworded, 4 retired in place, lockstep 6921.
- **Security review remediation (2026-09-12): inherited components.** An independent adversarial
  review of the v3.1.5 tree — source, CVE delta and read-only observation of a live v3.1.3 router —
  produced sixteen items. Each was re-verified against source before anything changed, and four of the
  proposed fixes were replaced with different ones.
  - **netatalk 3.0.5** (Time Machine): CVE-2022-43634 IS present, correcting the 2026-08-30 component
    check. `dsi_writeinit()` ignored the size of the buffer it copied into. Fixed with the vendor fix
    adapted to the 3.0.5 buffering model, so an over-long write's remainder is kept and delivered on
    the next read rather than dropped. Off by default, unauthenticated when on; recorded in
    `SECURITY.md`.
  - **strongSwan 6.0.4**: CVE-2026-47895, the identity-clone double free reachable from an IKEv2 EAP
    peer. Vendor patch, verbatim.
  - **Tor 0.4.9.12**: the 2026-09-08 security release. Reaper's Tor configuration sets
    `AutomapHostsOnResolve`, the exact precondition of the use-after-free (TROVE-2026-036).
  - **avahi**: the CNAME lookup crash trio (CVE-2025-68468, CVE-2025-68471, CVE-2026-24401)
    backported; avahi is on by default and LAN-reachable.
  - **lighttpd 1.4.39** (captive portal): CVE-2018-25103, the folded-header use-after-free, fixed at
    the append site. **net-snmp**: CVE-2022-44792 and -44793, a SET carrying a NULL varbind is
    rejected before dispatch (write community only).
- **Policy Routing engine: four findings on the failure paths.** A client's Killswitch or enable
  toggled *inside* the commit-confirm window was lost, because the pending candidate and its recovery
  script were both generated before the toggle and Keep promoted the stale one; both are regenerated
  and the candidate re-run, with the window and the Keep/Revert meaning unchanged. A WireGuard bypass
  that cannot be installed because the eight-entry table is full was a log line and a clean apply; it
  is now a counted failure the page reports. `ip rule add` was the one thing the generated script never
  checked, and the count the watchdog healed against came from the live table, so a rule that failed to
  install matched its own absence; both families are now counted and healed. A rule naming a geo or MAC
  object matched nothing while reading Active: the page no longer offers them, the engine drops such a
  rule with the reason in syslog, and a group expands into its usable members. Three of the reviewer's
  proposed fixes were not taken — one would have torn down all policy routing whenever the bypass
  table was full, and two changed what a partial load means to Keep.
- **Reaper Advisor: the request clock covers the TLS handshake.** A peer dripping a partial TLS record
  could hold the single-threaded daemon in the handshake indefinitely, and with it the session-expiry
  and USB-key-removal checks that run between connections.
- **The release pruner fails closed.** Given an empty or comment-only manifest it would have planned to
  delete every release. Every invariant the retention rule rests on is asserted before a plan is
  printed, with a suite covering six unusable inputs.
- **OpenVPN server certificates, the second cause.** After the v3.1.4 fix a regeneration still failed
  at the signing stage: OpenSSL 3.x exits non-zero when it cannot write its RANDFILE, and the easy-rsa
  config points that at `$HOME/.rnd` while rc runs with `HOME=/`, which is read-only. The generated
  scripts now give openssl the key directory as HOME.
- **Two build gates for the class of bug a compile cannot see, and one diagnostic.** Both certificate
  breaks were protocol failures between pieces that each linked cleanly. Release check 23 runs the
  firmware's own PKI chain — staged pkitool, config and ARM openssl under qemu — and requires a CA,
  server and client certificate that verify. Check 24 executes the real port-forward emitter from
  `rc/firewall.c` against known rule lists including the reporter's, which passes. The harness caught a
  separate defect: a space-stripped port such as `80-jACCEPT` passed the charset gate and would have
  been handed to `iptables-restore`, which rejects the whole nat table, MASQUERADE included, for one
  malformed line; a real port gate now drops such a rule and names it in syslog. `reaper_diag` 1.3.15
  gained section 14f, the port-forwarding truth in one place: switches, the VSERVER hook, the chain and
  every saved rule checked against the live table.

## v3.1.4 — OpenVPN server certificates, a DDNS restart loop, and the GT-BE19000 joins the fleet

- **OpenVPN server certificates can be generated again.** From the OpenSSL 3.5 move in v3.1.0 onward,
  every server certificate came out as a key with no certificate, in first-time setup and in the
  v3.1.1 repair path alike. `pkitool --server` put `-extensions server` on the certificate *request*
  as well as the signing call, and that section carries an `authorityKeyIdentifier`, which cannot be
  computed for a request because there is no issuer yet. OpenSSL 1.x ignored it; 3.x refuses the whole
  request, stopping pkitool before it reached `openssl ca`. The extensions now go only on the signing
  call. Dropping them from the request costs nothing, since `openssl ca` never copied request
  extensions. The repair path's diagnostics were rebuilt with it: it used to discard the tools' output
  and blame the signature for every failure, including one where the certificate had never been
  created, and now keeps the log and names the stage that failed.
- **DDNS stops restarting itself every 30 seconds on a dual-WAN box whose IPv6 is on the other WAN.**
  Three stock behaviours lined up: the DDNS start tests its own WAN's interface for an IPv6 address
  while the enable check is global; failing that test cleared the "IPv6 updated" flag; and the
  watchdog's "already updated, stop retrying" exit requires that flag whenever IPv6 DDNS is on, which
  is the default. The retry machinery is built for an address that has not arrived yet, and this
  configuration made "yet" never come, so DDNS was stopped and restarted for the life of the boot. It
  now reports the missing address once on state change, records that this WAN has no IPv6, and stands
  the watchdog down, resuming when any interface gains IPv6. The per-run `current ipv6_service` line
  prints only on an actual change.
- **The EDNS Client Subnet option is removed** — page, emitter, default and all 25 language packs.
  Removed at the root so a router that had it enabled is not left sending client addresses with no way
  to stop.
- **The GT-BE19000 joins the fleet.** Same BCM4916 silicon and NAND layout as the RT-BE96U. Onboarding
  had imported 4 of the 50 per-model directories the tree carries; the other 46 are each copied by a
  rule that fails silently, so the first builds died one missing file at a time — `lzop`,
  `libptcsrv.so`, `libbcm.so`, then three symlinks a directory-only audit had skipped — all of it
  available from the model's own GPL drop. Its radio firmware was not: both chips' firmware (`6717a0`
  and `6726b0`) comes from the vendor's GT-BE19000 image, the non-AI SKU this build targets, and each
  matches the host driver's Broadcom version exactly. Because the wrong radio firmware locks a router
  out rather than degrading it, recoverable only by recovery tool or manual reflash, identity is proven
  three times by one script (`reaper_dongle_id.sh`): Broadcom stamps the model name into every
  `rtecdc.bin`, and a blob naming any other model stops the local engine and the clean room before a
  make, and fails `reaper_verify` (`dongle-model`) after it. The model carries its own u-boot rtl8372
  archive, a platform archive for the closed layer the pinned upstream lacks, and a first identity
  overlay of twelve files derived rather than hand-listed — which is why it includes the first-boot
  Wi-Fi page every earlier overlay missed. On the CI roster, publishing as a prerelease.
- **The fleet cut can delete a language-pack key.** The dictionary guard tolerates keys canon removed
  since a sibling last synced, but measured "last synced" with `merge-base`, which for branches ported
  by file copy and never merged sat frozen at July's v1.5.0d, before any of this rung's removed keys
  existed. The reference is now canon's previous version commit. A key canon never had still blocks.

## v3.1.3 — the Killswitch decides, and the chain watchdog tolerates a deliberate carve-out *(built RT-BE96U)*

- **Policy Routing follows each VPN client's Killswitch instead of overriding it.** Every rule
  targeting a VPN client added a `prohibit` beneath it, so a dropped tunnel stopped the traffic
  whatever the client's own Killswitch said — Reaper overriding a decision already made on the VPN
  page, and disagreeing with VPN Director on the same router. A rule now chooses the path only;
  whether a down tunnel blocks or falls back to the WAN is that client's Killswitch, effective as
  soon as it is changed there. **Behaviour change on upgrade:** a rule targeting a client whose
  Killswitch is off now falls back to the WAN while the tunnel is down, where it used to block. Turn
  that client's Killswitch on to keep the old protection. The rules table states which applies while
  a client is off.
- **The Policy Routing table names the interface, not the consequences.** The Target column carried a
  running commentary on every WireGuard row. It now shows the target; a small **LAN** badge marks a
  destination or device rule that costs the whole LAN its hardware acceleration, and one note beneath
  the table explains the bypass once. Apply now dims the button on press and keeps the overlay up
  until the Keep/Revert bar appears, instead of vanishing while the rules go live.
- **The Administration tab is renamed DNS Failover.** "Failover" alone reads as Dual-WAN failover; the
  tab holds the DNS resolver health check and the dnsmasq switches.
- **The first-boot Wi-Fi page shows its header on every sibling model.** Since v3.1.0 the page
  greeting a new RT-BE86U, RT-BE88U, GT-BE98 or GT-BE98 Pro owner requested the RT-BE96U's animated
  header, which those models deliberately do not carry, so the top of the page was a broken image.
  It slipped through because the page arrived after the three places tracking which pages show the
  header were written, and none was told; every build check they fed was green. They no longer keep a
  list — they ask the source tree — and the build refuses any image whose pages name a header file it
  does not contain. The RT-BE96U was never affected.
- **The chain watchdog no longer fights a deliberate carve-out.** v3.1.2's watchdog re-pinned Reaper's
  front chains to the head of the base chains every ten minutes, correct for an add-on that had shoved
  them aside and wrong for a narrow carve-out that has to sit in front, such as a DNS rule that must
  beat Gatekeeper so restricted devices keep resolving. The two traded places indefinitely, costing
  restricted devices DNS for a couple of seconds each round and leaving the watchdog permanently red.
  It now inspects what is ahead of it: a rule affecting only a narrowed class of traffic, or a chain
  named in `/jffs/reaper/front_exempt`, is tolerated and logged once; a rule that could pass anything
  is still repaired. A repair undone twice logs what is happening, names the file that ends it, and
  stops.
- **The diagnostic report stops overstating what it found.** Six figures read high. The conntrack
  section re-read the live table per line, so the total and the per-protocol breakdown came from
  different instants and did not add up (405 against 510); every figure now comes from one snapshot.
  The syslog section counted the USB mirror and the log it mirrors as two logs, inflating the section
  about 2.2x (12,360 lines where the router had 5,634 distinct), and counted the lab assistant's echo
  of typed commands, which alone reported two kernel panics on a router that had none. "Boots in span"
  counted syslogd restarts, which any service cascade produces without a reboot — 13 boots on a router
  up for minutes — and now reports uptime, the only boot marker this hardware has. The panic pattern
  matched the ordinary word "oops". "Kernel tainted" printed a bitmask as a count (4097 is two flags)
  and now names them. `RW_FDROP`, a chain that by design never exists because forward-direction drops
  share `RW_DROP`, stopped being reported missing on every healthy router.
- **Two silent behaviours now log.** Policy Routing treats its confirmed snapshot as authoritative,
  correctly, but did so without a word: a rule list left in nvram was discarded, and an nvram flag
  saying policy routing was on was overruled by a snapshot saying off, so a staged configuration could
  vanish with nothing in the log. Each is now logged, and only when the two genuinely disagree.
  Separately the watchdog's generated script now ends with an explicit success; it had been returning
  the result of whatever ran last, a log-rotation test false on any mirror under 8 MB, so a healthy
  router reported failure to anything that asked.
- **For maintainers: the build's test suites run in CI.** They existed and nothing ran them, which is
  how an unbound shell variable killed all six v3.1.2 publish jobs after a green build. Every suite
  under `build-scripts/tests/` is discovered by glob; one needing the router source tree, absent from
  this repo, reports skipped rather than failing. A run in which nothing executed is refused.

---

## v3.1.2 — a WireGuard policy rule that panicked the kernel, and builds that name their channel *(built RT-BE96U)*

- **The RT-BE92U leaves the fleet.** Development stops here: upstream Asuswrt-Merlin has taken that
  model on, and a second, less-tested build helps nobody. It is off the build roster from this
  version, so **v3.1.2 is the last Reaper release for it** — that beta was the final image and stays
  downloadable. Nothing changes on a running one: its update check keeps pointing at that last build
  rather than going quiet or offering something that no longer exists. The source, branch and identity
  overlay are kept rather than deleted, so the decision is reversible. The GT-BE19000 takes its slot.
- **Routing a device through WireGuard no longer panics the kernel.** Policy routing to an OpenVPN
  client, the WAN or a block worked; a WireGuard client restarted the router seconds after Apply and
  Confirm, every time. It was not a reboot but a kernel panic, which is why nothing in the
  policy-routing code could have caused it and none was found there. WireGuard is the one target
  needing the accelerator told to leave those flows alone, and the accelerator's list lives in a file
  the kernel publishes. Reading that file back — which the router does so it only ever removes entries
  it added, never one belonging to the WireGuard server or a VPN Director rule — hit a fault in the
  kernel's own handler, and this kernel is built to reboot rather than continue after such a fault.
  The handler is fixed. Nothing else in the system had ever read that file, which is why it sat
  untouched. The two neighbouring handlers had a related flaw that could corrupt kernel memory from a
  malformed write; those are fixed too, and a build-time check refuses to let any of it return. The
  fault is in code shared by all six models, so each one's source carries the fix and the build
  refuses any model without it — it sits outside the part of the tree a model port normally copies.
- **A pre-release says so, in its filename and in the GUI.** Every build is marked `_BETA` unless
  explicitly built as a release, and the dashboard shows a **Beta** tag beside the version. That
  direction on purpose: an image only becomes stable when Dev is merged, so a pre-release is what a
  build normally is, and forgetting the marker can only ever label something too cautiously. Uppercase
  so it is spottable in a directory listing. Two builds could previously share one filename; the
  staging step compounded it by seeing a name in use and silently skipping, leaving the older image
  under that name and the checksum list describing the wrong file. It now compares contents — identical
  is left alone, different is staged under its own name and said out loud — and always rewrites the
  checksum list to match what is there.
- **Warden's outbound block logging is held in place by a test.** This had been fixed and regressed
  more than once, a sign the guard was in the wrong place: the existing check confirmed the log lines
  were accepted, but nothing required the outbound ones to be produced, so removing them still looked
  healthy. The check now covers the whole path — a distinct outbound label, logged before the block,
  on the same switch as inbound, on a reachable rule, counted correctly, and distinguished on the
  Logging page — and ships with a suite that reintroduces eleven past and plausible versions of the
  fault to confirm each is caught.
- **The router watches its own firewall chains.** With add-on scripts writing rules on the same box,
  nothing had checked that Reaper's rules were still where they were put. Two checks run every few
  minutes: that each of Warden's block chains still ends in the block itself with nothing slipped in
  front, and that Reaper's entry points are still first. A disarmed chain is reported critical; entry
  points pushed down the list are re-pinned and the displacement logged, so it is visible rather than
  merely repaired.
- **Warden says why you are not seeing outbound blocks.** Silence meant four things — outbound
  filtering off, chain missing, logging off, or nothing having matched — and they were
  indistinguishable. The last is the ordinary case, since something on your network has to reach *for*
  a flagged address. The state is logged once whenever it changes, with the count so far. In Firewall
  → Logging, outbound and router-originated blocks had been folded back into one **WARDEN** label
  despite having separate log prefixes, and the table headings had the first two columns the wrong way
  round; both corrected. The **Addons** menu now opens a page like every other menu item.
- **The resolver health check prefers IPv6 and falls back to IPv4.** Whether the router has IPv6 at
  all, and whether the ISP has given it an address, are checked locally before any query, so a router
  without IPv6 spends nothing on it. A server counts as down only when every address it has has
  failed, so a broken IPv6 path can no longer push aside a server answering on IPv4. On failover both
  of a server's addresses move down together, and the log says when it is running on the fallback.
- **DNS-over-TLS servers can be used in order instead of at random.** With DNS Privacy on the router
  rotates between the DoT servers listed, so none is a standby and there is no failover order. A
  switch on the Failover tab uses them in the order given: the first until it stops answering, the
  rest in reserve. Off by default. Note that with DNS Privacy on these servers replace the router's
  WAN DNS list, so a filter on your own network is out of the path unless it is one of them.
- **Auto-logout is an inactivity timeout everywhere, including monitoring pages.** Outside the
  dashboard the timer was never an idle timer: it counted from page load and nothing reset it, so it
  could log you out mid-form while someone clicking between pages restarted it constantly. Fourteen
  pages — traffic monitors, system log, bandwidth monitor, captive portal — switched it off while
  updating live and never back on, so a session parked on one never closed. The counter is replaced
  with a timer that restarts from the last click, keystroke, scroll or touch and applies on those
  pages too. Framed pages run no timer of their own; they tell the owning page you are still there.
  Set it to 0 and nothing arms.
- **Auto-logout on the dashboard obeys the configured value.** The dashboard was not reading the
  Administration > System "Logout after" box. It had its own timer fixed at 15 minutes since v1.4.7,
  so the shipped default of 30 logged you out at half that, and a router with auto-logout switched off
  (0) logged you out every 15 minutes anyway. It now reads the value: 0 means off, any other value is
  honoured to the minute, and a missing or unreadable setting falls back to 15 rather than leaving an
  unattended session open. The build refuses an image whose dashboard has gone back to a fixed number.
- **AiMesh backhaul parking cannot park a carrier out from under a joining node.** Parking (opt-in,
  off by default) takes the hidden 2.4/5 GHz backhaul networks off air while no node is paired. It
  read the router's own paired-node registry, which the closed AiMesh daemon writes, so there is no
  way to know from outside whether it updates the instant a node finishes joining or a moment later —
  and if later, the carrier came down within five seconds of a node arriving on it. Two guards close
  that without needing the answer: a carrier with anything associated to it is never parked, whatever
  the registry says, since only a node associates to a hidden backhaul network; and parking waits two
  minutes after a search or onboarding ends. Both log on transition only. Turning a radio off beneath
  a parked carrier now logs too. The guards can only make the feature park less, never more.

---

## v3.1.1 — a DNS resolver health check, and an OpenVPN certificate that survives a save *(built RT-BE96U)*

- **A health check for the LAN resolver, and a strict-order switch.** dnsmasq keeps no memory of an
  upstream that stopped answering: in strict order every new name is tried against the first server
  again and only a client retransmission moves it along, so an outage of a LAN resolver such as
  AdGuard costs a client timeout per new name, and a client that lists the router second can need
  three attempts before the router's second server answers. The **Reaper resolver health check**, on
  its own **Failover** tab under Administration, queries one named DNS server every few seconds; after
  a run of misses it moves that server to the end of the router's upstream list and reloads dnsmasq,
  and after a run of hits it restores it. Interval, timeout, both thresholds, the name queried and
  whether a refusal counts as alive are configurable; the page carries a live Watch / Fail over /
  Restore strip and every switch is logged. Beside it, two dnsmasq switches that previously needed a
  config-add file: **Upstream order** (strict order) and **Router DNS cache** off, so the router only
  forwards and a per-client decision is never served from its cache to another client. Together they
  let the DHCP DNS be the router alone, which makes failover complete. The watched server may be IPv4
  or, while IPv6 is enabled, IPv6: the probe uses the matching family and the server is matched in the
  router's list by value whatever spelling the list uses. An IPv6 server is refused by the page while
  IPv6 is off, and a daemon that meets one that way idles with one log line rather than pretending to
  watch.
- **Gatekeeper no longer calls a Wi-Fi 6 device "Wired", and a multi-link client is one row.** The
  live client list records a multi-link client under the address of the individual radio link in use
  and names the device's real address in a separate field. Everything else — DHCP lease, address
  table, device name, access rule — is filed under the real address, and nothing read the field
  connecting the two, so the device was effectively absent: Gatekeeper kept its first-sight guess,
  which for such a client is "wired with no band", and showed a 6 GHz PC as Wired. The Devices page
  mostly escaped because it also classifies from the bridge FDB. The same gap stopped per-band links
  folding into one device. All of it now reads the linking field, and the wired list still wins over a
  stale wireless entry so a device moved onto a cable is not dragged back. A stale cached band is
  corrected too: Gatekeeper recorded the band at first sight and never revised it, so a client moving
  from 5 GHz to 6 GHz read 5 GHz for good. The live list is consulted for those as well, but only its
  entry for this router's own radios, so a mesh node's second-hand view cannot overrule what the
  router saw itself.
- **A device is no longer "Unknown" because dnsmasq gave its name to another lease.** dnsmasq lets one
  lease hold a hostname at a time: when several iPhones announce "iPhone", the newest keeps the name
  and the others drop to `*`. Every Reaper name reader took the self-reported name from that file, so
  those devices sat as "Unknown device" and stayed so after approval. The lease-change script now
  records the announced name per MAC in a small tmpfs store that Gatekeeper's watcher and both pages
  read when the lease file has nothing. A device announcing no name falls back to the vendor label the
  stock network map already shows, and the Devices page marks that source as *vendor* rather than
  *lease*. Names still come from the client and are still escaped on output; the store keeps 32
  printable characters per device.
- **An empty box on the VPN page no longer deletes a certificate, and a stripped server is
  repairable.** Saving the OpenVPN server page sent every certificate field to the router, and the
  router read an empty field as an instruction to delete the key it held. One save with one empty box
  destroyed a working server certificate with nothing in the log, and nothing could restore it: the
  firmware only generates a new set when the authority, server key and certificate are *all* missing,
  so losing exactly one left a server that would not start and no button that helped. The only way out
  was wiping the VPN server, which makes a new CA and invalidates every client profile issued. An
  empty field is now ignored and the stored key kept, with a log line; deleting a key must be asked
  for by name, which is what a server reset does. A router in the broken state — authority present,
  certificate gone — rebuilds only the server certificate from the authority it still has, verifies it
  against that authority before installing, and never touches the authority, so existing client
  profiles keep working. A missing required key is now named in the log along with whether the server
  can start. The OpenSSL 3.5 upgrade was suspected and tested clean; this is an old fault.
- **The Cancel button on the firmware page cancels.** While an image uploads or downloads the page
  covers itself so a half-finished flash cannot be clicked into. That cover's escape button said
  *Close* and only hid the cover while the transfer continued underneath. During an upload it now says
  **Cancel** and stops the upload, so the router receives an incomplete image that cannot pass its own
  check and nothing is written. It appears immediately rather than after 25 seconds — that delay
  protects a *write*, and during an upload there is no write yet — and is withdrawn once the last byte
  has gone, since from then the router may be verifying or writing. During a download from the update
  server it still says *Close* and still only hides the cover: that download runs on the router, in one
  piece with the verify and flash, with nothing to interrupt.
- **The dashboard clock shows its seconds in red again.** A v3.0.9 tidy-up removed the rule colouring
  them, after a check that looked for the class inside the page and did not find it — the element
  carrying it is created at run time by the shared clock script, so it appears nowhere in the page
  source. The dashboard and the shell each draw their own copy of that bar and only the dashboard's was
  swept, which is why the fault appeared in exactly one place. The rule is back and the build refuses an
  image whose clock is missing it.

## v3.1.0 — OpenSSL 3.5, second attempt *(built RT-BE96U)*

- **OpenSSL 1.1.1w (end of life since September 2023) is replaced by OpenSSL 3.5.8.** Every
  source-built consumer — hostapd and wpa_supplicant, httpd, curl and wget, OpenVPN, strongSwan,
  inadyn, Tor, vsftpd, lighttpd, net-snmp, the Reaper Advisor daemon and 110 more — links the real 3.5
  library directly. The closed ASUS binaries that cannot be rebuilt (AiMesh's cfg_server and friends,
  the Let's Encrypt helper, the lighttpd modules) keep their OpenSSL 1.1 ABI through a forwarding shim
  that hands every call to 3.5. The port is Asuswrt-Merlin upstream work by **RSDNTWK** (the shim and
  the 3.5 integration) and **Eric "Merlin" Sauvageau** (the parallel-compile fix), carried as
  cherry-picks with authorship intact.
- **Why the first attempt (v3.0.3) broke Wi-Fi and this one does not.** hostapd is compiled in the
  wireless SDK tree, whose link rule never sees a library change, so the September 1 image shipped a
  hostapd still bound to the 1.1 name — which resolved to the shim, which does not carry the
  elliptic-curve functions WPA3-SAE needs. This rung purges every object compiled against the old
  headers before the swap, including the git-ignored ones the first purge could not see, and adds
  release check 22, which names the only binaries allowed to depend on the 1.1 name in a 3.5 image and
  fails on any other. hostapd is required by that gate to link `libcrypto.so.3` outright, verified with
  `readelf` rather than inferred from a green build.
- **Validated on the RT-BE96U before write-up:** 31 minutes on the test image with hostapd never
  restarting, five stations through WPA3-SAE on 6 GHz at 320 MHz, HTTPS UI and outbound TLS working,
  the router's certificate unchanged across the flash. A pre-flash kit loader-traces every consumer of
  a new image from `/tmp` on the running router before anything is flashed.
- **Licensing.** OpenSSL 3.x is Apache-2.0; its text is added under `LICENSES/` and the notices no
  longer misdescribe OpenSSL as BSD/MIT. This resolves a conflict rather than creating one: 1.1.1's
  OpenSSL/SSLeay advertising clause was never GPL-compatible.
- **Packaging.** The 3.5 source (5,767 files) is too large to publish as a patch; it ships as the
  hash-pinned `overlays/openssl-3.5-source.tar.gz`, unpacked by the public build after the patch
  series, with only the integration diff and the shim in `patches/`.
- **First boot is one page.** The security banner's Wi-Fi step opened the stock Wireless page, which
  shows the primary radios — on this build those become the hidden AiMesh backhaul, while the network
  people join lives on the fronthaul VIFs the mesh daemon rebuilds afterwards. A factory box now gets
  one Reaper page: network name, Wi-Fi password, router login password. It writes what the stock apply
  writes on every band (one name, WPA2/WPA3 on 2.4 and 5 GHz, WPA3 on 6 GHz, Smart Connect on) and
  fires the same restart, so the mesh daemon's split is unchanged; the login change follows the same
  committed path as the password page. Keys under 8 characters are refused in the page and in the
  router, the rule that saved v2.9.1. The stock Wireless page is untouched for engineers, and a release
  check locks the chain — page, gate, banner target, 25 language packs. The banner is down to one row
  and one button.
- **Factory reset takes the short road.** Three waits came out of the reset chain, none doing work:
  httpd no longer waits up to two minutes for a USB application to stop when none is mounted; the reset
  request is handed to the service manager in the form that waits for it rather than the one that gives
  up after 15 seconds; and the reset routine takes the reboot lock first, as a plain reboot does, so
  shutdown cannot spin on a lock left by a daemon that died mid-write. Each step is timestamped in the
  log. The Backup page now states that the router returns on its open factory network at its default
  address and links to it, instead of polling in silence; it no longer mistakes the few seconds httpd is
  busy for the reboot; and if the router has not gone down within three minutes it says so and hands the
  page back.
- **The update check learns a beta channel.** A **Beta Channel** switch on the Firmware page, off by
  default, lets the check also read the Dev branch's beta line in the update manifest. A beta is offered
  only to a router already running the newest stable release, and only when the beta's number is higher;
  when the stable release carries the same number, only the stable one is offered. A beta offer is
  labelled on the page and on the dashboard badge, its release note opens with the beta warning, and the
  previous firmware stays in the standby partition. A Dev publish writes a separate `MODEL#VARIANT-beta#`
  line and leaves the stable line untouched; firmware older than v3.1.0 cannot match that line and keeps
  seeing stable releases only.
- **AiMesh backhaul parking stays in sync with wireless restarts.** Any apply that restarts the radios
  re-creates the parked carriers, and the parking service kept believing they were down. It now checks
  live state on every pass, logs that the carrier returned, and parks it again within five seconds.
- **Phones get the full width.** Below 680px the shell collapses its rail into a sticky icon strip under
  the header, as the dashboard already did, and the page takes the whole screen; stock pages framed in
  the shell pan sideways until each is replaced by a native one.
- **Two label corrections.** The Connections page no longer calls a weighted class "WRR" — every port
  has run strict priority since v2.5.4 — and the QoS page's "Priority vs Weighted" explainer, which
  described a scheduler mode removed in v2.5.4 and unselectable since, is gone; the hint now says only
  that classes are served strictly top to bottom, in all 25 language packs. The Advisor's client-pin
  hint no longer clips inside its box.

## v3.0.9 — Low-hanging fruit *(built RT-BE96U)*

Six backlog items that needed no field data, plus one carry-over:

- **Wireless Quality: the page refreshes when the router is back.** Lock and Unlock restart the
  radio the admin is usually connected through, and the old single fetch landed mid-outage, so a
  lock that worked looked like it did nothing. The page now polls until the router answers again
  and repaints; if it never does within two minutes it says so.
- **Gatekeeper no longer calls a wireless client "Wired"** because of a snapshot taken before the
  station table caught up. The status action now reads the live mesh client lists the Devices page
  already uses and lets a live wireless signal win over the cached flag. Display only.
- **rwatch heals a missing Warden chain.** It healed a poisoned one; an absent one, the end state
  of the stuck-nvram path that fits the add-on-box field report, had no healer. Once per ten minutes,
  under the firewall lock, with a log line.
- **Dashboard device list caps at four rows** and scrolls the rest, as asked; the old bound was
  whatever the neighbouring card's height happened to be.
- **AiMesh backhaul parking sees four radios**, so the GT-BE98 family's fourth carrier is handled
  in the MLO link set too.
- **The speed test's notice box grows with its text.** Stock fixes it at 200 px for its own three
  lines; the failure reason added in v3.0.5 is a fifth line and the engine's own error wraps past the
  box, so a 10 Gbit/s user saw "Cannot read:" and nothing after it. Desktop layout only; the stock
  stylesheet is untouched.
- Housekeeping: the metrics-export MAC masking rewrites its file once instead of once per device;
  five orphaned dashboard style blocks removed after a cross-page usage check; the developer setup
  guide's first section is no longer numbered zero.
- **The cut refuses code a person cannot read.** Before a rung's patches are installed, their added
  lines are scanned for bidirectional overrides, zero-width and control characters, invalid UTF-8 and
  look-alike letters inside identifiers; the regenerated overlays get the same scan, and CI repeats
  it over the whole series on every push. Vendored third-party paths are downgraded to warnings by an
  allowlist; a hit in Reaper code is fixed in the source, never in the allowlist.

## v3.0.8 — The backup file is no longer the softest way in *(built RT-BE96U)*

A backup is the whole router in one file: Wi-Fi passwords, the admin password, VPN keys, the HTTPS
and SSH private keys, and the traffic and web-history databases. Until now the file was plain gzip,
and pulling it needed only a logged-in session. Five guards, each for a different way that file can
be turned against its owner:

- **Sealed backups.** Both exports — the full backup and the settings file — can be sealed with a
  passphrase (AES-256-GCM, key from scrypt). A sealed file is unreadable without the passphrase and
  refuses to open if a single byte was altered, so a "fixed" backup from a stranger fails before the
  router parses any of it. The passphrase is never stored. Leave it blank and the file is the plain
  one it always was. The format is documented in the guide so a sealed file can be opened off-router
  with standard tools.
- **The admin password, again, to export.** Every download asks for it and the router checks it on
  the request itself, on top of the session and the anti-cross-site token. Five wrong answers lock
  exports for a minute.
- **Who pulled it.** Every export, import and refusal line in the syslog now carries the client
  address.
- **Named credentials.** Each backup card says plainly what its file contains.
- **Restore refuses a write-through.** A crafted `/jffs` archive can no longer place a file through a
  symlink it planted earlier, the one path out of `/jffs` that busybox does not already strip. Links
  that nothing is written through — addon boxes have them — restore as before.

The restore of a sealed settings file happens on the router rather than in the browser: on the same
model it restores the router settings and reboots, on another model it imports the Reaper half without
a reboot, exactly as the plain file does. Older backups restore unchanged.

**AiMesh backhaul parking** (Wireless page, off by default). With no mesh node paired, the hidden AiMesh
backhaul network is still on the air on every band: a full beacon stream on 2.4 and 5 GHz (a third of
the beacon load there, about two percent of 2.4 GHz airtime) and a WPA network accepting connections
with a key you never chose. Parking takes the 2.4 and 5 GHz carriers off the air while no node is
paired and no search is running, releases them the moment you search for or add a node, and parks
them again if the search ends without one. The daemon never parks 6 GHz by hand; with MLO enabled the
three carriers form one link set and drop and return together, which the daemon detects, logs and
handles on release. Every park and release is a syslog line with the interface, the band and the
reason. Measured on the RT-BE96U with MLO on: every network on every band kept its clients while
all three carriers were down.

## v3.0.7 — The 3.0.x window on every model *(built RT-BE96U)*

The fleet rung. It consolidates every rung since v3.0.0 — v3.0.1 through v3.0.6, each built and
verified on the RT-BE96U as it landed — into one cut, so the RT-BE86U, RT-BE88U, GT-BE98 and GT-BE98 Pro
take the whole window from the patch series (0594–0602, bringing the series to 602). The
per-version sections below carry the detail; in brief:

- **Policy Routing keeps its word.** It no longer fails open on every boot and WAN re-dial, its
  self-heal actually runs, and Apply, Keep and Revert report what really happened (v3.0.1, v3.0.5).
- **The speed test says why it failed.** The engine's output is kept per run, a failed run's output is
  kept aside, the page names the failure, and it says when the Hardware QoS shaper is the ceiling
  (v3.0.3, v3.0.5).
- **The self-heals wait for the box to finish booting**, and the OpenSSL 3.5 migration is withdrawn —
  the release gate gained a symbol-resolution check so a library swap that strands a consumer can
  never ship again (v3.0.4).
- **Diagnostics v1.3.13**, Warden's resolver carve-out, and the diagnostics report reading the
  dnsmasq servers file in its real format (v3.0.5).
- **One backup that really is everything:** the `.rbk` carries `/jffs`, the settings export embeds
  the router `.CFG`, and the Backup & Restore page is two panels instead of four (v3.0.6).
- Housekeeping: the `reaper_diag` header comment names the version the script actually is; the
  build engine's new gate pieces (`check_symbols.sh`, the `pbr-fwmark-regex` static check, the
  v3.0.5/v3.0.6 patch markers) ride in this commit so the clean-room build enforces them too.

## v3.0.6 — One backup that really is everything, and a settings file that carries the router settings too *(built RT-BE96U)*

Owner request against the Backup & Restore page: the full backup was still leaving `/jffs`
behind, the settings file still needed the stock `.CFG` beside it, and the page carried four
panels for what are two jobs.

- **The full backup now carries the whole `/jffs` partition.** The `.rbk` gains a fourth part: a
  gzip tar of `/jffs` in the shape the stock JFFS backup used (addon scripts, certificates, every
  Reaper data store). A restore that has that part checks the archive lists cleanly before it
  touches anything, then replaces `/jffs` exactly as the stock JFFS restore did (wipe, extract),
  stages the router settings and reboots. Because every Reaper store comes back as a file, no
  pending half is parked and there is nothing to click after the reboot — step 03 on the page
  only arms for an archive made without `/jffs`. If the extraction ever fails after the wipe,
  the restore falls back to the pending path so the Reaper half is replayed from the archive's
  JSON after the reboot. The archive magic is unchanged, so an older `.rbk` restores as before
  and an older firmware reads a new one (it ignores the part it does not know). The `/jffs` part
  is capped at 96 MB and the page accepts archives up to 128 MB.

- **The settings file now includes the router settings.** The JSON export embeds the stock
  `.CFG` (base64, `cfg_b64`) — the same file the `.rbk` carries, from the same generator.
  Importing it on the same model rebuilds a `.rbk` in the browser (CFG + JSON) and sends it
  through the full-restore path: router settings restore, reboot, Complete restore. On any other
  model, or for an export made before v3.0.6, the router settings are skipped and the Reaper
  half is imported without a reboot, exactly as before. Nothing new on the server's upload side —
  only the export writer changed.

- **Two panels instead of four.** The stock *Router settings (.CFG)* and *JFFS Partition* cards
  are gone from the page; each remaining card now lists what its file carries. With the `.CFG`
  card went its two save options, "remove password from file" and "transfer DDNS": the embedded
  `.CFG` keeps passwords and does not transfer DDNS, which is what the `.rbk` already did.

- Housekeeping: 9 page strings reworded and 4 added, translated into all 24 languages
  (lockstep 6824); the `jffsupload.cgi` verify marker retired in favour of `cfg_b64` and the new
  `/jffs restored from the archive` syslog line; the stray untracked `www/temp.dict` removed
  again.

## v3.0.5 — Policy Routing's Apply, Keep and Revert tell the truth, the speed test says why it failed, and the diagnostics stop misleading you *(built RT-BE96U)*

Five owner field reports against Policy Routing and one against the speed test, all traced to
source, plus the diagnostics gaps the v3.0.4 field report exposed. Confirmed working on the RT-BE96U.

- **Apply and Confirm works on the first click, and Keep and Revert acknowledge themselves.** The
  page polled for the armed state for only 8.4 s while the apply built its ipsets twice and ran a
  48-step teardown, so on a box with more than a few rules the poll gave up before the work finished:
  the Keep button never appeared, the deadline fired, and the second click was refused with "a change
  is already awaiting confirmation" — the "first attempt only flickers" report. The page now polls
  for the whole commit-confirm window, the duplicate ipset rebuild is gone, and Keep and Revert (on
  both the Policy Routing and Firewall pages) check the router's answer instead of assuming it.

- **The revert can no longer log success while it failed, and confirm and revert can no longer
  race.** Three "the log lies" defects: the rules script exited 0 with failures, the revert discarded
  the script's exit status and logged success unconditionally, and a present-but-unreadable last-good
  snapshot was treated as valid — reverting to an empty ruleset while reporting success. The revert
  now runs under the firewall lock, checks its result and reports REVERT FAILED; the arm token is
  taken first on both paths, so a confirm and a timer revert cannot interleave; the deadline is
  stamped after the work rather than before it (the 60 s window was really about 54); and a confirm
  whose save did not complete says so and keeps the draft.

- **Errors are codes the page translates, and an old error no longer haunts every page load.** The
  five error strings were raw English written by rc into a value nothing cleared except the next
  apply, so one failed apply painted the same red line on every open of the page for the rest of the
  uptime. The router now sets a code, the page maps it to a translated line, a clean poll clears it,
  confirm and rollback unset it, and a load failure says it is a load failure instead of "that could
  not be saved".

- **The speed test names its failure and keeps the evidence.** Four different failures collapsed
  into one sentence, and the engine's own error output was discarded, so a failing run on a 10 Gbit/s
  link (a GT-BE98 field report) left nothing to read. Every engine run now goes through a small
  launcher that keeps its error output per run and runs it at a higher priority; the page says which
  of timeout, engine error (with the engine's message), launch failure or WAN-down it was; a run that
  ends without a result is kept aside so the next successful run cannot overwrite it; and the page
  states the Hardware QoS ceiling where the number is read, because a 2.2 Gbit/s port shaper is a
  ceiling no socket tuning lifts.

- **The Warden self-filter now exempts the upstream resolvers it was written to exempt, and the
  diagnostics stop saying dnsmasq is not forwarding.** The file both read is dnsmasq's servers-file
  (`server=` lines), not a resolv.conf; both looked for `nameserver` lines and matched nothing. The
  Warden half had been inert since v2.6.2; the diag half misled every report. Both fixed and pinned
  by negative markers.

- **Diagnostics report v1.3.13.** Prints the socket ceilings (so the v3.0.3 change is verifiable in
  the field), reports the QoS shaper ceiling as a finding, shows the Advisor daemon as arm-gated
  rather than as a dead service, lists the resolvers correctly, and gains section 10b for the speed
  test: host-TCP offload state, RT throttling count, and the last run's messages including a kept
  failed run.

- **Long translations clip.** Every new message surface clips to one line with a hover tooltip, so a
  long translation cannot break a layout. Seventeen new dictionary tokens across all 25 language
  packs, lockstep 6820.

- **Regression pins.** An eighth static check pins the fwmark regex shared by rc and the watchdog
  (proven to go red on a drifted literal and on a moved mask), plus new markers for the revert path,
  the launcher, the diag section and the two negative parses.

Two reports closed without a code change, because the router was right:

- **"The QoS class-1 mark knocks flows off the hardware accelerator."** It does not: classful QoS
  uses CONNMARK, and the kernel's skip-acceleration check reads only the low bits of the packet MARK.
  Reaper's netfilter layers do not take flows off the offload.
- **"Commit-confirm logged a revert but the rules were still live minutes later."** The revert is a
  full rebuild from the last confirmed snapshot, not a teardown — the rules seen afterwards were the
  previously confirmed generation, so the revert did take. The operator had no way to tell which
  generation was live; the acknowledgements above are the answer to that.

## v3.0.4 — The self-heals wait for the box to finish booting, and an OpenSSL migration is withdrawn *(built RT-BE96U)*

- **The revived self-heals hold off for the first five minutes of uptime.** v3.0.1 made the
  watchdog's runner dispatchable, which revived three self-heals that had been silent since v2.7.3.
  Two of them ran before the boot grace by design, and each took the firewall lock and ran a
  chain-rebuilding script — in the same window the new WAN-up re-assert wants that lock. All three
  are now gated behind the 300 s boot grace. The Policy Routing boot heal is defence-in-depth anyway:
  v3.0.1 fixes the fail-open at its source. `rwatch_enable=0` remains the full kill switch.

- **OpenSSL 3.5 is withdrawn from this line.** The v3.0.2 and v3.0.3 test images carried a migration
  to OpenSSL 3.5 with a compatibility shim in place of the 1.1 library. The shim exported 95 symbols;
  hostapd — which authenticates every Wi-Fi client on this platform and is launched by the Broadcom
  radio monitor rather than by rc — needs 338. Lazy binding let it start, so 2.4 and 5 GHz came up on
  WPA2 paths; then 6 GHz initialised WPA3-SAE, called a missing elliptic-curve function and died, 47
  restarts in one boot. The field symptom was a flash that appeared to freeze, then no WAN and no
  Wi-Fi. The line was rebuilt on v3.0.0 without the migration; the work is preserved on a tag for a
  retry. *(Correction, 2026-09-05: this entry originally said hostapd was "not compiled in this tree".
  It always was — in the wireless SDK tree, not the router tree — and its link rule never sees a library
  change, so it was simply never relinked after the swap. The retry fixed the purge, not the build.)*
  Confirmed on the RT-BE96U: hostapd alive, 6 GHz serving a 320 MHz client, no restarts.

- **The release gate now checks symbols, not just libraries.** The link check had only ever asked
  whether each binary's needed libraries resolve, never whether the symbols in them do — the gap
  v3.0.3 shipped through. A new check resolves every OpenSSL symbol of every consumer in the image
  (142 of them) against the shipped libraries, and was proven to fail on a deliberately gutted
  library before it was accepted.

## v3.0.3 — Speed test: the half-enabled feature, the socket ceiling, and saying when the accelerator is off *(built RT-BE96U; withdrawn, see v3.0.4)*

Its content is carried forward unchanged in v3.0.4 and later; the image itself is the one the
OpenSSL shim broke.

- **The speed test's capability flag now matches the shipped contents.** The engine, page and CGI
  handlers all shipped, but the build flag that announces the capability to the UI was unset, so the
  feature was only ever half-declared.
- **Socket-buffer ceilings raised.** The stock 212992-byte ceiling caps a single stream over a 20 ms
  path near 85 Mbit/s; raised to 16 MB (ceilings, not allocations) plus a larger device backlog. TCP
  autotuning is deliberately left alone — ASUS's own commented-out "NAT performance" block would pin
  it far below the kernel default.
- **The diagnostics say when forwarded traffic is off the hardware fast path.** Traditional QoS
  takes the accelerator down and caps a wired client at CPU forwarding speed; nothing surfaced that.
  New findings cover the accelerator switches, that trap, and the WireGuard skip list. Diagnostics
  v1.3.12.
- **Not the speed test:** the `sched: RT throttling activated` line in the field reports is the
  kernel throttling Broadcom's real-time packet threads while moving packets, and is left alone on
  purpose.

## v3.0.1 — Policy Routing was failing open on every boot and WAN re-dial, and its self-heal had never run *(built RT-BE96U)*

Four owner field reports traced to source; the headline finding was in none of them.

- **Policy Routing no longer fails open.** A closed ASUS routine that runs on every WAN-up opens with
  an unconditional flush of the IPv4 rule table, nineteen lines after the firewall installed the
  policy-routing rules. The marks kept being set with no rule left to select on, and there is no
  iptables backstop — so IPv4 traffic pinned to a tunnel left through the WAN in the clear, and a
  BLOCK rule stopped blocking, on every boot and every re-dial. Upstream re-asserts its own VPN
  killswitch on the very next line; Reaper re-asserted nothing. The rules are now re-asserted after
  every call site of that routine. This is also the "does not come up at boot" report: the v2.7.6
  boot fix was intact and the rules applied, then vanished.

- **The watchdog's self-heal runner had been dead code since v2.7.3.** It invoked its applet through
  a form rc silently ignores, so every "re-applying" line in the log re-applied nothing — the Policy
  Routing heal and the Warden CRITICAL self-heal alike. It is now installed and called by name, and
  the ip-rule heal owns its own counters, so the five-strike give-up can actually fire instead of
  looping every five minutes forever.

- **Warden's outbound blocks are visible in the drops viewer again.** The firewall never stopped
  logging them; the viewer's server-side filter required the inbound prefix with a trailing space,
  which cannot match the outbound or self-filter prefixes. Dates to v2.3.3, exposed when v2.4.2 gave
  outbound its own prefix.

- **Both WireGuard accelerator-bypass writes are now correctly terminated** for a kernel handler that
  never NUL-terminates its buffer. Userspace only.

- **Regression pins:** seven new markers and two new static checks (the re-assert call sites, and
  the log-prefix contract shared by rc, httpd and the diag), both proven to go red against the
  pre-fix tree. Diagnostics v1.3.11 adds findings for the same three faults.

## v3.0.0 — Backup & Restore you can trust, a finished first-boot story, and the whole window locked behind a regression gate

The first 3.x release. It rolls up everything staged since v2.9.4 (v2.9.6 through v2.9.9a)
and closes the release gate on all of it. Four things stand out.

- **Backup & Restore is one page you can actually trust.** The stock Administration
  "Restore/Save/Upload Setting" page is gone. In its place is a single Reaper-native
  Backup & Restore panel that also owns factory reset and the JFFS save/restore, so every
  way to save or recover a configuration lives in one themed place. The one-file `.rbk`
  full backup/restore — "Complete restore" — is reachable straight from the landing banner,
  and the defect that made restores fail on real hardware (the upload's last, TLS-buffered
  chunk was silently dropped, a problem present since v2.7.2) is fixed. Both restore modes
  were confirmed working on hardware. Every label on the new page was translated across all
  24 languages and the English was proofread in the same pass.

- **First boot is finished, and it is not a wizard.** The old setup wizard / EULA gate is
  retired for good. A new box shows an un-dismissable banner until you have changed the
  admin login off its factory value — nothing is blocked behind a multi-step flow, you just
  can't ignore the one thing that matters. Factory Wi-Fi ships open again (an owner call),
  and the path that actually changes the admin password on a factory-clean box — which a
  regression had quietly broken — works again.

- **Upstream security, pulled forward from Asuswrt-Merlin 3006.102.9.** With thanks to
  Eric "Merlin" Sauvageau: two OpenSSL 1.1.1 CVE backports, the kernel's Brahma-B53
  Spectre/Meltdown mitigation whitelists, Tor updated to 0.4.9.11 (with IPv6 LAN clients now
  routed through Tor as well), and four further pull-forwards from the 3006.102.9 alpha.

- **Nothing in this window can quietly regress.** A fresh adversarial security review of the
  whole window was run and its four actionable findings fixed — among them the inherited DNS
  Traffic Analyzer query handlers, which passed four request fields unchecked into a prebuilt SQL
  sink and now validate them the way the neighbouring status handler always did. A new build-time regression
  framework (`reaper_static_checks.py` — dictionary lockstep, ASCII/control-byte scanning,
  brace-parity, macro-continuity — plus a hardened CSRF checker) is wired into the release
  gate, so a later change that drops any of these fixes stops the image from shipping.

- **Field fixes carried along the way:** AiMesh node search and a restore-time LAN lockout,
  Apply-button correctness, Firewall Status now reporting port forwards and service intercepts,
  the Service Intercept feature itself, Traffic Analyzer cadence and the header rail-clock, a
  DNS resolver that was feeding its own address back to itself, and the DNS-over-TLS
  (stubby) crash-restart watchdog.

## v2.9.4 — Firewall Status reports everything that is enforcing, and five small things the field asked for

Five owner-picked items from a week of hands-on use, plus six new regression markers in the build
gate so that none of them can quietly regress: a later change that drops any of these fixes now
stops the image from shipping.

- **Firewall Status now reports Port forwards and Service intercepts.** The posture page counted
  rules, objects, groups, services, zones and zone policies and stopped there — the NAT store that
  holds both port forwards and Service Intercepts had no row, so an operator who had just redirected
  all LAN NTP to an internal server could read the page top to bottom and see no trace of it. Two
  new rows, one for each, from the same store the rules engine reads.

- **The Smart Connect switch no longer pretends to work after the network migration.** Once the
  main Wi-Fi network is owned by the Network page's profiles, the classic Smart Connect toggle
  writes settings nothing reads any more, and the Rule page's hint pointed at a control that no
  longer exists. The page now detects that state: the button becomes a pointer to the Network page
  (where band merging actually happens), the inert post is blocked, and both stale hints are
  reworded. Un-migrated routers keep the working classic toggle.

- **The Devices export keeps the address of an offline device that holds a reservation or a pin.**
  The export used to carry only the current lease, so a reserved device that happened to be offline
  exported with a blank address. The live lease stays as it was; two new columns carry the reserved
  address and its state — reserved, reserved outside the DHCP pool, orphaned or duplicated — in the
  CSV, JSON and HTML exports alike, so a broken reservation can never be copied elsewhere as fact.

- **The QoS class table explains its drop counters.** A short note under the class explainer states
  the rule of thumb: drops are cumulative since the last QoS restart and normally grow only while
  the link is saturated, such as during a speed test; counters that climb while the link is idle,
  or while a class sits well below its ceiling, are the signal of a real problem.

- **The diagnostic report counts a Wi-Fi network name's length correctly.** Every guest network line
  read one character too long because the trailing newline was counted; the primary radios were
  right, so a single report disagreed with itself. REAPER-DIAG v1.3.10.

Two reports from the same week closed without a code change, because the router was right:

- **"The QoS class breakdown reads almost entirely Default and Streaming while games and browsing
  are live."** That is the design: Reaper does no deep packet inspection, so beyond DSCP marks and
  the preset rules there is no classifier, and unmarked game and web traffic lands in the catch-all.
  The panel is also upload-only, which it says on its badge. Classification rules are a feature
  request, not a defect, and are tracked as one.
- **"The Traffic Analyzer resets visually every so often."** This router has no battery-backed
  clock, so its time steps forward when NTP first corrects it after a boot — a four-hour step was
  observed in the system log the same day. The live view redraws across a step; the stored history
  is written by wrapped index specifically to survive one, and no data is lost.

---

## v2.9.3 — Ten field fixes: mesh node search, restore lockout, and every Apply button acknowledges itself

The first day of v2.9.2 on hardware produced this list. Nothing here changes a default.

- **AiMesh "Add Node" finds nodes again.** The search discarded any candidate the router had heard
  only on 2.4 GHz, because it required signal readings on every band before it would consider one —
  and the mesh controller only reports the bands it actually heard. The existing 2.4 GHz fallback
  was unreachable behind that gate; it now runs.

- **A settings restore can no longer lock out the person performing it.** Gatekeeper's on/off switch
  comes back with the router settings in the first half of a restore, but its device list lives in
  flash and only returns in the second half, after the reboot — so the router came back armed with
  an empty list and default-denied everyone, including the operator. Gatekeeper now holds
  enforcement off while a restore is pending and re-arms once the list has landed, and the operator's
  own device is stamped approved before the reboot and again after the import.

- **The restore card's messages can no longer be dropped without a trace.** Its message function
  silently returned when its target element was missing; it now falls back to a browser alert and
  the console, and every failure carries a bracketed cause code.

- **Wireless Apply shows that it worked.** Its "applying" overlay lived inside the success callback of
  the very request that restarts the radio and disconnects the browser, so the page sat inert while
  the router applied the change perfectly. The overlay now appears before the request, and a change
  to the Wi-Fi security shows a notice that you will need to reconnect.

- **The firewall's sub-editor Apply buttons acknowledge the click.** Seven of them posted into a
  hidden frame and reloaded the page seven seconds later with nothing in between; each now shows a
  brief "applying" notice first. The Rules tab's own Apply already did this and is unchanged.

- **The Firewall Status refresh button confirms it ran.** A successful refresh on an unchanged
  posture was pixel-identical to no refresh at all; it now acknowledges instantly and shows the
  time of the last update, hung off the one completion point that always fires — a failed poll can
  never wedge the button.

- **Guest passes say "h".** Gatekeeper's guest-pass length offered 4 / 8 / 24 / 48 with no unit; the
  unit now appears on the selector and on the per-device grant button, through a translatable token
  rather than the hardcoded English abbreviation the button had been using.

- **The diagnostic report's two preamble blocks lose their "0." and "0b." numbers** — the body's
  numbering, which everything cites, is untouched. REAPER-DIAG v1.3.9.

- **A wireless helper stops returning an empty network name** on one code path that lacked its
  fallback.

- Also riding this image: the v2.8.7 diagnostic counter fixes and the v2.7.8 Warden feed ceilings.

---

## v2.9.2 — A factory-fresh router can set its password again, and Wi-Fi comes back

Two faults found the first time v2.9.1 met a factory reset, both confirmed fixed on hardware the
same day.

- **The admin password can be changed on a factory-default router.** The web server refuses a
  password change from the factory default unless the request carries the session token, and the
  only page that supplied it was the setup wizard v2.9.1 removed. Neither the password page nor the
  stock setup path could change the password, and the failure was silent. The token now travels with
  every password change centrally, so no page can forget it again. The stock password page also
  stopped hopping to the removed wizard, which is what the brief flash of ASUS setup pages was.

- **Wi-Fi comes back after a factory reset.** v2.9.1 shipped a five-character factory Wi-Fi key;
  the access-point daemon requires eight to sixty-three, treated the key as empty, refused the
  configuration and exited — and one daemon serves every radio, so no band came up. By owner
  decision the factory Wi-Fi is **open again**, as stock ships it, so a reset router is reachable
  over Wi-Fi without a cable; the "Secure Your Router" banner reports an open factory network as
  unsecured until a key is set.

- A per-radio defaults block that v2.9.1 edited turned out never to compile for this model; the
  edit was a no-op and is reverted.

---

## v2.9.1 — First boot rebuilt: no wizard, no gates, one banner

An owner-directed redesign of what a factory-reset router does.

- **The setup wizard and all six first-boot gates are gone.** Nothing blocks a page any more. The
  router boots usable on the factory login.
- **One un-dismissable banner** on every top-level admin page until both the login password and the
  Wi-Fi key are off their factory values. It reads live state, not a latch: setting either back to
  the factory value later brings it back. It is deliberately absent from the login page.
- Twelve new banner strings in all 25 languages.

*(The factory Wi-Fi key this release introduced did not survive contact with hardware — see v2.9.2.)*

---

## v2.9.0 — Service Intercept, one Backup & Restore panel, and the performance audit's first tier

*v2.8.9 was built with most of this and superseded before it was applied in the field; its content
is folded in here.*

- **Service Intercept (Firewall → NAT).** Redirect a service from every device on a network to a
  host of your choosing — the owner's case is LAN NTP to an internal time server — without breaking
  the target itself: the target is automatically exempted as a source, so it still reaches its own
  upstream, and the return path is masqueraded only when the target sits on the same subnet as its
  clients, the two things a naive redirect gets wrong. Rules go through the same apply-and-keep
  confirmation as the rest of the firewall; the pending-changes banner now shows on every firewall
  tab, and an empty exemption reads "None". All strings in 25 languages.

- **Backup & Restore is one panel.** The Reaper settings export/import moved off the Storage page
  into the card on Administration → Restore/Save/Upload, beside the one-file full backup, so a single
  place owns every backup surface and the pending-restore prompt cannot drift between two copies.

- **Traffic Analyzer: Top Devices, Top Talkers and By Network update every 2 s** instead of 5, and
  By Network shows download and upload separately.

- **From the 2026-08-28 performance audit, first tier:** the firewall's domain-name sets are no
  longer poisoned with the router's own DNS address; the header's WAN indicator survives a request
  that fails; the traffic collector's cadence thresholds are stated in seconds rather than poll
  counts; the DNS-over-TLS resolver is restarted if it crashes (inherited dead code); a leftover
  factory-test hook that could run a script from a USB stick every 30 s is removed; the firmware
  check and its notification fire once, not twice; Warden's "Update now" no longer blocks the
  router's service manager; the Policy Routing self-heal gives up after five attempts instead of
  retrying forever; list writes tighten permissions before content is written.

---

## v2.8.8 — The Traffic Analyzer's live view unfreezes

One fix, found in the field the night v2.8.6 first ran and confirmed on hardware the next
morning. Nothing else changes.

- **The Traffic Analyzer's live metrics froze and lurched; now they flow again.** A protection
  added in the recent security hardening — a time limit around the small helper programs the
  traffic collector runs, so a hung helper could not stall it forever — had a flaw in its plumbing:
  the watchdog it set up held the collector's data pipe open until the time limit expired, even
  when the helper had already answered. Every reading that should have taken milliseconds took the
  full three seconds, and with hardware QoS enabled the collector spent roughly 27 seconds blocked
  out of every pass. On the page that looked like charts flatlining, then jumping forward every
  20–30 seconds. The watchdog now stands aside from the data pipe; it still cuts off a genuinely
  hung helper at the same deadline. Verified on the router itself: the live feed updates every
  second again, and a deliberately hung helper is still killed on time. History totals were never
  affected — only the live view was degraded, and no data was lost.

---

## v2.8.7 — The diagnostic report stops misleading you, and every page can reach the manual

No change to how the router runs. Nothing in this release touches the firewall, the daemons or the
kernel — it fixes a diagnostic tool that was quietly reporting the wrong thing, finishes the
translation of one control, and connects the interface to the manual.

- **The diagnostic report can now tell working QoS from QoS that is doing nothing.** Section 10
  listed each traffic-shaping queue but cut the report off after three lines — before the one line
  that says what rate the queue is actually shaping at. Those first three lines are written
  whether or not the shaping ever took effect, so a router whose QoS had silently failed to apply
  produced a report identical to a healthy one. Anyone reading it, including us, could not tell the
  two apart. Each queue is now one line carrying every field, which is *shorter* than what it
  replaces, and a queue that fails to report at all is now flagged instead of silently omitted.

- **Wi-Fi churn was over-reported roughly sevenfold.** The report ranks devices by how often they
  drop off the Wi-Fi, and it was counting log lines rather than actual events. The access point
  writes the same disconnection several times over — commonly twice, and in bursts of up to ten
  within a single second. Measured over two days on a live router: 2,810 log lines for 411 real
  events. One device was reported as having dropped 1,057 times, about 21 an hour, when the true
  figure was 218, about four and a half an hour. Both the table and the warning it feeds now count
  events. If you have looked at one of these reports before and concluded a device was misbehaving
  badly, it is worth looking again — the number was inflated, though a device at the top of that
  list is still worth attention.

- **Every page now has a "?" that opens its section of the owner's guide.** Twelve pages gained one:
  Traffic Manager and its diagnostics, Traffic Analyzer, Devices, Connections, both wireless pages,
  Diagnostics, Firmware, Analytics, Policy Routing and the AI Advisor. Five pages already had one,
  so the whole interface is now covered. The guide itself has grown considerably — it now documents
  the factory defaults and what a reset does and does not clear, the stock pages that remain in the
  firmware but are switched off and what replaces them, and full per-page sections for the firewall,
  Warden, Gatekeeper, Policy Routing, Traffic Manager, Traffic Analyzer and Devices. The links open
  in a new tab and are not required for the router to work.

- **The IPv6 firewall's protocol list is now translated.** Its "Both" and "Other" options were
  English in every language. They now read correctly in all 25, joining the rest of that page.

Also, a stale note in the wireless scan was removed: it described the channel picker substituting a
wider channel block, which it stopped doing some time ago — precisely because that substitution was
what made the scan's chosen channel disagree with the channel it applied.

---

## v2.8.6 — The Connections page fills in again, and Let's Encrypt stops crying wolf

Five fixes and one diagnostic improvement. Three of the fixes came from the field; two were found
by new checks that now run before a build starts. One of those two had been quietly wrong since
long before this release, on any home network that is not a standard size.

- **Connections — Flow Explorer shows your traffic again.** Since v2.8.3 the page had reported
  *"No active flows in the accelerator cache"* however busy the router was. A security check
  added to that page's data feed in v2.8.3 was right to be there, but the page itself was never
  taught to present the credential the feed had begun asking for — so every request was politely
  refused, once a second, and the page drew an empty list. It now sends it. Separately, a refusal
  no longer *looks* like an idle router: if the page cannot read the accelerator for any reason
  it now says so, rather than showing an empty table. That ambiguity is why this took a field
  report instead of a glance.

- **Let's Encrypt stops announcing renewals that did not happen.** On the first login after a
  restart, the router could announce that your certificate had been renewed and that you were
  about to be signed out — with a certificate that had renewed days earlier and was still
  perfectly valid. Then it did not sign you out. Two separate faults: the flag the message reads
  is set every time the router starts, not only when a certificate is actually renewed; and
  nothing in the firmware ever performed the sign-out the message promised. That sign-out was not
  cosmetic — the web server only swaps in a new certificate once no one is signed in, so the
  missing step was the one that finishes the job. The message now appears only when a certificate
  swap is genuinely pending, and it now really does sign you out, which completes the swap. A
  renewal that arrives on its own in the background also now arms that swap; previously such a
  renewal left the new certificate sitting on disk while the old one stayed in use.

- **The lockout protection now covers your whole network.** The router keeps a standing rule that
  stops its own protection features from cutting you off from it. On the usual home network that
  rule was correct, but on a larger one — a /22 or /23, where the network spans more addresses
  than the common size — it only covered a quarter or a half of it, and devices outside that
  portion had no such protection at all. The rule is now calculated from your actual network and
  mask rather than matched against a short list of common shapes. The same fault was found and
  fixed in the threat-blocking feature in v2.8.3; this is the same repair applied to the rules
  engine, which had been missed.

- **Gatekeeper stops reporting a delay that did not happen.** On startup Gatekeeper could log that
  device controls had been deferred because the network was not ready, while they were in fact
  fully applied. Harmless in itself, but it made the message meaningless — a genuine deferral
  looked identical to the false one. Fixed.

- **Devices left on the removed AdGuard DNS filter are now told.** AdGuard was removed as a DNS
  filtering choice a few releases ago. Nothing broke — those devices simply resolved names
  normally — but any device you had set to it had quietly stopped being filtered while still
  appearing to be configured for it, and the setting showed as blank. Such devices are now moved
  to *Unfiltered*, which is what they had actually been all along, and each one is named in the
  system log so you can choose a replacement. No device's DNS is silently redirected to a
  different provider.

- **The diagnostic report answers two more questions on its own.** Prompted by a throughput report
  that could not be investigated without shell access to someone's router, the report now states
  whether the hardware traffic accelerator is actually switched on — previously it described the
  accelerator's settings but never said whether it was running, which is the first thing anyone
  needs to know when a fast connection is running slowly. It also now reports the automatic PPPoE
  redial setting and whether that redial has already happened since the last restart. That setting
  is **on unless you turn it off**, and a blank field previously made it look switched off.

---

## v2.8.4 — The Warden page can save again

A single fault, reported from the field within hours of v2.8.3: on the Warden page, changing a
block list or pressing **Update now** answered *"invalid request token"*, and it kept answering
that after logging out and back in. It was reported from Firefox, but the browser was never
involved and neither was the login — every browser behaved the same way.

- **Saving on the Warden page works again.** When the block and allow lists moved out of nvram
  into flash storage, the page began sending them to the router in a packaging format its web
  server does not read. The request therefore arrived carrying nothing at all — including the
  token that proves it came from you — so it was refused as untrusted. The page now sends them
  the same way every other settings page does. Worth knowing if you hit this: the refusal
  stopped the *whole* save, not just the lists, so the master switch, country selection, feed
  selection and logging could not be changed either, on both buttons. The live statistics on
  that page kept updating the entire time, which is why it looked healthy while nothing you
  changed would stick. Nothing was lost — the settings were never written, so they are exactly
  as you left them.
- **A refused request now says which kind of refusal it was.** One message covered three
  different problems: a request that never arrived intact, a genuinely stale security token, and
  a request sent from another website. That is why this fault read as an expired session and sent
  people through pointless logouts. The three now read differently, so the next report of this
  kind identifies itself. What the router *allows* has not changed at all — every request that
  was accepted before is still accepted, and every one that was refused is still refused.

---

## v2.8.3 — Warden lists survive the move to flash, and the LAN shield is whole again

The remainder of the same review that produced v2.7.9 — thirty-one smaller findings — plus two
faults that only appeared once the earlier fixes were exercised on real hardware. Both of those
are the reason this release exists, and both share a trait worth naming: nothing reported an
error. Every layer said it had succeeded.

- **Your Warden block and allow lists are no longer destroyed when they move to flash storage.**
  These lists moved out of nvram so they would stop being capped at about 63 entries. The one-time
  copy read the old list through a path that silently returns *nothing* for values past roughly
  250 characters, wrote an empty file, and then cleared the original — so a longer list was not
  shortened, it was gone, and the page reported a successful migration. The copy now reads through
  a path proven to return the list in full, and the nvram original is deliberately kept, so the
  worst case is a list that did not move rather than one that no longer exists. Verified on
  hardware with a 60-entry list: copied byte for byte, every entry active in the filter, and the
  original still in place afterwards.
- **The LAN shield is built correctly again.** The rule that stops your own devices from being
  caught by a threat or country feed was assembled from a text pattern that lost a character, so
  it was written with no network to protect. It is rebuilt and checked against every common home
  network size. This is the rule that makes a bad feed entry survivable, so it should never have
  been able to go missing quietly.
- **A Warden list update is now all-or-nothing.** Updates, folds and statistics are published
  atomically, so an interrupted refresh can no longer leave a half-written list in force.
- **One slow feed can no longer eat the whole update window.** A custom feed that stalls is given
  a deadline instead of being allowed to consume the time budget the other feeds need.
- **Gatekeeper is steadier.** It no longer grants a time-based allowance before the router knows
  the correct time, it evicts its oldest tracked devices instead of growing without limit, and it
  says so in the log when a device list is too long to load rather than truncating in silence.
- **The Warden log no longer cries wolf at every start.** With a block list in use, the router
  reported "protection deferred" on every start of the service while protection was in fact fully
  active — because the last cleanup step in its own setup script reports "nothing to do" as a
  failure. The message was harmless in itself, but it made the *real* version of that warning —
  the one that means protection genuinely has not come up yet — impossible to pick out.
- **Also:** the router watches for the condition behind the long-standing "stuck settings" fault
  and reports it rather than acting on it; the rules engine loads its saved configuration as soon
  as it is switched on; a firewall list that exists but cannot be read is no longer treated as an
  empty one; and every generated maintenance script now reads settings through the guarded path,
  so none of them can hang waiting on the router's settings store.

- **Sibling models: the System Information temperature chart caught up with the primary.** On
  RT-BE86U, RT-BE88U, GT-BE98 and GT-BE98 Pro the page had been excluded from the port on the
  mistaken belief that it differed per model; it selects its radio layout at run time, so one copy
  serves every model. Those four had shipped half of one two-file rewrite - the QoS diagnostics
  chart on the new time axis, the temperature chart on the old one. The page (and the wireless
  status page, same story) is now identical to the primary on every model, and the port rule that
  hid the lag is gone.

## v2.7.9 — Turning the firewall off actually turns it off, and Gatekeeper stops locking you out

A review of everything Reaper adds to the firmware turned up two faults that could each leave a
router unusable, and eight more that mattered. All ten are fixed here. A theme runs through the
worst of them: the safeguard already existed and stopped one step short of covering the case it
was written for.

- **The firewall master switch works.** Turning the engine off ran the *previous* build script
  instead of the teardown it had just generated, so every chain was torn down and then rebuilt and
  re-hooked — and the one script that could have removed them was deleted on the way out. The
  result was a firewall still enforcing, a page reporting it switched off, and no way back until a
  reboot. If the rule you were trying to escape was the reason you reached for the switch, there
  was no escape. Present since v2.5.1.
- **Blocking a device can no longer lock you out of your own router.** Nothing checked whether the
  device you were blocking was the one you were sitting at, and the admin escape hatch was
  installed *after* the block rule rather than before it — so it never applied. Because the
  Gatekeeper rules sit at the very top of the input chain, blocking yourself took the web UI, SSH
  and the LAN at once, and the captive page with them. The router now refuses to block the device
  making the request, and the escape hatch is installed ahead of every device rule in all modes.
- **Changing a QoS setting no longer switches Policy Routing off.** Rebuilding QoS rules cleared
  the whole packet-marking table, which took Policy Routing's rules with it. The routing entries
  survived, so everything still looked configured — but nothing was being marked, and traffic you
  had directed down a VPN quietly went out over the plain WAN instead. Bandwidth changes made from
  the mobile app were the likely trigger. Policy Routing is now re-applied whenever QoS rebuilds.
- **Firewall objects and rules can be saved before the engine is switched on.** Building your
  objects and rules first and enabling afterwards — the obvious order — failed every save with a
  storage error, because the folder they are written to only existed once the engine had run. The
  same fault silently dropped the firewall half of a settings restore while reporting success.
- **Warden block and allow lists are no longer capped at about 63 entries.** They were stored in
  nvram, which discards anything past a hidden 1 KB limit without an error, so beyond roughly 63
  addresses a save appeared to succeed and changed nothing. They now live in flash storage
  alongside the Gatekeeper and firewall lists, and existing lists migrate automatically on first
  boot.
- **The analytics "Test" button can no longer hang the web interface.** With a syslog destination
  configured, the test could wait forever on the far end and take every page — including the login
  — down with it until the router was rebooted.
- **AiMesh onboarding no longer opens the gate wider than intended.** Searching for a node (not
  even adding one) briefly restored full router access to every held *and* explicitly blocked
  device. The window is now limited to an actual join and closes itself if onboarding stalls.
- **Also:** the Advisor can no longer be held open past its own timeout or a USB-key removal by a
  slow client; the Gatekeeper self-repair no longer restarts in a loop when a network can never be
  reconciled; and traffic accounting no longer degrades — and under-reports — on a busy router with
  many connections.

---

## v2.7.8 — UPnP stops half-working, and the QoS page shows its numbers again

- **UPnP is gated by one switch again, not two that could disagree.** The daemon read the
  per-WAN-unit `wan<N>_upnp_enable`; the firewall rules that actually forward the traffic read the
  generic `upnp_enable`. Nothing kept the two in sync, so either half could be on while the other
  was off — and every status surface still reported UPnP healthy. Confirmed on two boxes in both
  directions: one with the daemon up, real console mappings listed, and no rule to DNAT them (the
  console reported NAT type Moderate); one with the rule installed and passing traffic but the
  daemon never started. Both halves now derive from shared helpers, so they cannot disagree by
  construction, and the WAN page's Apply writes both keys in lockstep — the page only ever posted
  the unindexed name, so the generic key had had no writer on that path at all.
- **The QoS page shows live per-class figures again.** On the Traffic Manager page the rate and
  drop columns stayed blank on every class row, on routers where the engine was demonstrably
  working. The page's stats request was missing the anti-CSRF token that the endpoint began
  requiring in v2.5.0, so the router refused it before reading a single queue counter and the page
  silently rendered nothing. The request now carries the token, the way the QoS Diagnostics page
  already did. The diagnostics page was unaffected throughout, which is why the same numbers were
  visible there.
- **The Gatekeeper device list no longer shuts the access-level menu under you.** Opening a
  device's Full / Internet only / Guest / Blocked menu and taking a moment to choose meant the
  five-second status refresh rebuilt the table underneath — the row was replaced, and the open menu
  went with it. The refresh now holds the repaint back while a menu is open and paints as soon as
  you have chosen or clicked away, so nothing is lost and the list is still current. The same
  applies to the default-policy and guest-hours selectors lower down the page.
- **The dashboard names the processor your router actually has.** The System card's heading read
  "4-core · BCM4916" on every model, because it was written when every supported model was a
  BCM4916 — so on a model with a different SoC it confidently named the wrong chip. The little
  per-core activity bars underneath were four fixed bars for the same reason: a router with fewer
  cores left one permanently dark, and one with more simply did not show them. Both now come from
  the router itself — the chip and core count from the same place the System Information page reads
  them, and one bar per core the system actually reports. The CPU percentage was always correct on
  any core count and is unchanged.
- **Warden shows how full the threat set is, and a dead custom feed can no longer eat the update
  window.** The threat set has a hard ceiling past which `ipset` silently drops entries, and
  nothing on the page reported occupancy — the "prefixes loaded" figure counts the geo set, not
  this one. The status page now reads "Threat entries: N / 524,288" beside it, from the same
  constant the sets are built with, so the two cannot drift. Separately, custom feeds now get a
  shorter retry and timeout than the curated and geo fetches, which are known-good hosts worth
  waiting on: eight unreachable custom feeds cost about four minutes of an update window instead
  of sixteen. A timeout still keeps the previous set and logs the failure, so a slow feed degrades
  to "no refresh", never to "no data".
- **The About tile no longer strands a strip of empty rail.** The tile is sticky with a 14px
  offset, but the rail reserved 56px of bottom padding — and a sticky element is held inside its
  container's content box, so at the end of a long page the tile settled 42px above where it had
  been riding, revealing bare rail underneath. The padding now matches the offset on both chrome
  pages.
- **Build-side: the "Patches applied" figure comes from the tree, and the sibling images stop
  shipping half a rewrite.** The stamp had been derived by scraping the published `patches/`
  directory, which produced three wrong or empty counts across earlier releases; a new
  `patch_count.sh` counts what the series would actually emit from the tree, and the verify gate
  now fails a build whose stamp is empty, non-numeric, stale, or disagrees with the tree. The
  port-protection list, which holds certain files back from the per-model sync, had been holding
  back two pages that gate at runtime on the model rather than per branch — freezing four sibling
  models on a pre-2026-08-17 system-information chart while the other half of the same rewrite
  synced. Both are released from the list, so the siblings carry the whole rewrite.

## v2.7.7 — AdGuard removed, and the update check runs again *(built RT-BE96U)*

- **AdGuard has been removed from the firmware entirely.** Users asked for it gone whether or not
  it was ever configured — an unused third-party DNS service is still a third-party data collector
  sitting in the GUI, and the feature's own privacy text said your information would be collected.
  All three places it appeared are gone: the **AdGuard tab under Parental Controls** and its page,
  the **AdGuard entries in the DNS Director and DNS-over-TLS provider lists**, and the two
  **AdGuard cards in AiBoard**. The per-network AdGuard switch in SDN profiles goes with them.
  Nothing else changes — every other DNS provider, SDN setting and AiBoard card is untouched.
- **“Check for update” works again — and now says something useful when it does not.** The button
  could report a failed check and point at a log file that did not exist, which made it impossible
  to diagnose. The cause was not the check itself: the script was being installed into the firmware
  without its execute bit, so the router's service manager could not run it and gave up silently.
  Run by hand it had always worked. The build now forces the executable bit on all three update
  scripts, so the check runs — and a genuine failure leaves a genuine log behind.
- **Policy Routing: the six problems reported from the field.** A WireGuard target could reboot the
  router; the apply now logs, by name, a hardware-acceleration bypass entry it could not install
  because the bypass table is full or the tunnel interface is down (the rule itself still goes in;
  v3.1.5 counts the missing bypass as a partial failure and v3.1.7 installs a pending one when the
  client starts), and the entry is written exactly the way the vendor's own code writes it.
  Apply reliably reaches the Confirm step, a confirmed change survives a reboot without leaving a
  phantom “awaiting confirmation”, and the armed card now says plainly that Keep is what makes a
  change outlive the timer and a reboot. The target list hides tunnels you have not configured and
  flags ones that are configured but currently down. `firewall-start` add-on scripts run last, so
  their rules are no longer reordered underneath them. Lost routing rules now repair themselves the
  way a lost firewall chain already did.
- **“Whole LAN” is now just “LAN”.** On the Policy Routing page the acceleration-bypass note read as
  a warning about something larger than it is. Reworded in all 25 languages.
- **The translation pass is complete.** The remaining functional interface text is translated across
  all 24 non-English languages; the credits and their jokes stay in English by choice.
- **Gatekeeper diagnostics report the real re-list count.** The diagnostic counted by pattern-matching
  firewall output and undercounted; it now reads the count the service itself records.

## v2.7.6 — Policy Routing survives a reboot, Warden never fails silently *(built RT-BE96U; fleet cut)*

*This rung folds the v2.7.4–v2.7.6 field-fix work (patches 0529–0535) into one fleet cut across
all five 96813GW models.*

- **Policy Routing comes up complete after a reboot — no UI Apply needed.** A rule that matches an
  address set could not load until that set existed, and at boot the set was sometimes a moment
  late, leaving the `REAPER_PBR` mark chain short until someone re-applied from the page. The
  routing apply script now materialises its own object sets first, and the firewall re-applies the
  chain under the firewall lock, so a fresh boot brings the whole chain up on its own.
- **A 40-domain object saves in one paste.** The Firewall/Policy-Routing list editor is now
  paste-tolerant (whitespace- and newline-normalised), shows a persistent error instead of a
  silent drop, and its buffers were widened — a large domain object saves in a single paste rather
  than a few entries at a time.
- **The Warden page never fails silently.** Under load it now shows “Stats unavailable — retrying”
  instead of dead placeholder numbers, and the stats collector’s lock wait was shortened. The
  firewall-layer re-apply (Gatekeeper / Warden / engine) now runs under the firewall lock, and the
  Policy-Routing teardown deletes only the rules carrying Reaper’s own fwmark, so a co-installed
  add-on’s routing rules are left alone.
- **About page “Patches applied” shows a number again (build-side fix).** The count is stamped by
  the build, which read the series version from the *last* patch’s filename — empty on any rung
  whose tip is a feature patch rather than the version bump (as this one’s is), so the page showed
  a dash. The stamp now takes the highest `reaper_v` version across the whole series, so it reads
  “535 — series as of v2.7.6” on a local image and the plain count on a matching CI image. Fixes
  both local and CI builds.

## v2.7.5 — one dedicated Addons section in the rail *(built RT-BE96U; folded into the v2.7.6 cut)*

- **Merlin add-ons now live in one “Addons” section at the end of the nav rail**, instead of being
  scattered into (and rearranging) the stock menus. Whether an add-on pushes its own menu, drops a
  tab into an existing menu, or adds a whole menu of its own, its entries are lifted into a single
  unfolding Addons group; the stock menus keep their own icons, order and tabs. An add-on page
  still gets its siblings as its tab bar.

## v2.7.4 — first-boot “Secure Your Router” flash fixed *(built RT-BE96U; folded into the v2.7.6 cut)*

- **Every nav item no longer flashes the “Secure Your Router” card on a box with no guest network.**
  A first-run gate keyed on `sdn_rl` being at its default treated any router that had never created
  a guest/SDN profile as “Wi-Fi not configured”, bouncing it back to the first-boot page on every
  navigation. That gate is removed — the `w_Setting` gate already covers a genuinely unconfigured
  box, and a factory-reset unit still gets both wizard steps. (Surfaced in the field.)

## v2.7.3 — polish pass + Gatekeeper learns AiMesh exists *(built RT-BE96U; folded into the v2.7.6 cut)*

**Firmware-update manifest signing — built, and shelved inert for now (owner decision).** The
full machinery exists: the manifest can be signed (RSA-4096/SHA-256) with a key that exists only
offline — deliberately not in the repository and not in CI — and the router can verify the
signature against a public key baked into the firmware before honouring a single field, refusing a
missing or invalid signature outright. For this release the enforcement ships **disabled**: the
verify code, embedded public key, signing tooling and CI checks are all present but inert behind
two explicit switches (`REAPER_SIG_ENFORCE` in the check script — a rebuild, deliberately — and
`build-scripts/signing.conf` for the tooling/CI side), so it can be turned on end-to-end later
without rework.
(Key note: the shipped OpenSSL 1.1.1 CLI has no one-shot Ed25519, so RSA via `dgst` is the
primitive; if the tree later moves to Merlin's OpenSSL 3.x-with-shim arrangement, the documented
rotation path can move the key to Ed25519.)

A refused signature **explains itself**: instead of the generic "check failed", the Firmware page
says the update list failed authentication, that this is briefly expected right after a release is
published, and that a persistent failure can mean a compromised source. Beside it, an explicit
**Override** exists for the operator who knows what they are doing: a danger dialog whose confirm
button only unlocks after typing `OVERRIDE`, arming a one-shot flag the next check consumes — the
overridden offer then stays visibly branded *UNVERIFIED*, and the override is loudly logged. It can
never happen by accident, and it never persists.

**rwatch's self-heals now run under the firewall lock.** The policy-routing and Warden chain
re-asserts used to run the (idempotent) apply scripts outside rc's firewall lock — at worst a
transient inconsistency, but shell `flock` can't take rc's POSIX fcntl lock, so a small rc applet
now takes the real lock and runs the (allow-listed) heal script; a heal that races a firewall
rebuild serializes behind it.


**AiMesh onboarding and mesh nodes are now exempt from Gatekeeper.** A full review of the
add-node/search path (prompted by contradictory field reports) proved the search/add chain itself
is byte-for-byte stock — but no Reaper enforcement layer knew AiMesh existed: with Gatekeeper in
default-deny mode, a joining node got its DHCP lease and then every packet to the router's mesh
controller was dropped, so adding a node stalled right after association — and enabling
default-deny on an existing mesh silently cut the nodes' control traffic. Now the mesh's own
pairing registry exempts node MACs from every Gatekeeper surface (ahead of per-device rules, so a
mis-filed entry can never sever a live backhaul), the exemptions refresh automatically when a node
joins or leaves, and while an add is actually in progress the quarantine gate is held open for
router-bound traffic only — time-boxed, and closed within seconds of the add finishing. The
diagnostic's Gatekeeper section now shows the registry and window state.



- **Full-backup card alignment:** the new card on the Administration page now sits flush with the
  stock table under it instead of floating centered.
- **USB format confirmation** (and Safely Remove) now use a Reaper-themed dialog instead of the
  browser's stock popup. Formatting requires a deliberate click — Enter does not confirm it. The
  themed dialog is a shared helper other pages will adopt over time.
- **The owner's guide is one click away everywhere:** a `?` in the shell and dashboard topbars opens
  `docs/REAPER-GUIDE.md`; the Firewall, Gatekeeper, Warden, Storage and USB pages deep-link their own
  guide sections beside the page title; the About page carries an "Owner's Guide" button; the
  first-boot page mentions it. External links only — the router never fetches anything.
- **Flash page "Cancel leaves the buttons dead":** a harness executing the page's real script shows
  every Cancel path in current firmware leaves the page fully usable — the report matches the
  pre-v2.3.4 polling bug that was fixed then. One residual wedge (an error thrown between arming
  and the overlay painting) is now cleared automatically. If it recurs on v2.7.x, exact steps
  would pin it.

---

## v2.7.2 — Traffic Analyzer history made restore-proof *(built)*

**Traffic Analyzer: month-to-date no longer resets on a firmware update, and stale device rows no
longer read as "stuck" year totals** (field report: some IPv6 devices' 1-year totals frozen; the
Month tab reset across a flash). Root causes and fixes:

- **The clock jump after a restore wiped the restored history.** The collector cleared a history
  slot whenever its ring index changed — so on any boot where the history store attached before NTP
  set the clock (jffs always; USB whenever the stick mounts before the WAN comes up, which is
  typical right after a firmware flash), the 1970→now time step looked like a rollover and erased
  the just-restored current month, day and hour. Slot lifecycle is now driven by the absolute
  calendar period and by the database's own save timestamp: a restore from the same month/day keeps
  accumulating in place, only periods that genuinely elapsed are cleared (downtime gaps included),
  and nothing is zeroed while the clock is still pre-sync.
- **A device's history could strand in a dead row.** A device first seen before its MAC resolved
  left an IP-keyed row; when the MAC-keyed row took over, the old row's history was discarded on
  dedup, and until then the page showed the same device twice — the dead row frozen at its last
  total (the "stuck at 186 MB" report). The dedup now folds the old row's rings into the surviving
  row, and the page merges rows that resolve to the same MAC before ranking Top Devices.
- The history-window tabs now run 24 h → 14 d → Month → 1 Year (Year rightmost, owner request).

**One-file full backup and restore (settings + Reaper data).** The stock Save-setting file is only
the nvram blob, and every Reaper list moved to `/jffs` in v2.6.3–v2.6.9 — so a stock backup, reset
and restore silently lost the Gatekeeper device list, firewall lists, routing rules and Warden
cache. A new card on the familiar *Administration → Restore/Save/Upload Setting* page downloads one
`.rbk` archive carrying the stock settings file (unchanged format — still readable by stock and
Merlin), the Reaper settings, and the firewall's resolved domain-set cache. Restore checks the file
matches this router model and that `/jffs` is healthy before touching anything, restores the router
settings through the stock path, and reboots; one click after logging back in completes the Reaper
half — firewall and routing lists are staged for review on their pages, never applied blind. The
lightweight Reaper-only export on the Storage page is unchanged.

**Diagnostic v1.3.6:** the wireless-churn rate no longer reads ~0/h when the log's first lines carry
pre-NTP boot timestamps (the span now starts at the first credible timestamp, and a slow loop is
shown per-day instead of rounding to zero); the duplicated `mangle REAPER_PBR` line in section 14d
is gone.

---

## v2.7.1 — security review, every page translatable, the master guide
*Built on RT-BE96U. Cut with v2.6.6–v2.7.1 as one rung (patches 0502–0517).*

**Security review (three independent adversarial passes over everything changed since 2026-07-31,
plus a regression check of ~40 earlier findings — none regressed).** Fixed in this release:

- **Cross-site requests against Reaper's own pages (HIGH).** The token Reaper's controls check on
  every request turned out to be ASUS's factory constant — identical on every router ever made — so
  a web page you happened to visit while logged in could, in principle, switch Gatekeeper off,
  approve a device, tear down the firewall engine or push a routing list. Two layers now: the token
  is generated fresh on every boot, and every Reaper control also refuses a request whose browser
  Referer names another site. Stock pages are untouched. (Tools that drive the router from scripts
  keep working: a request without a Referer passes on the token alone.)
- **Firewall: editing during the confirm countdown (MEDIUM).** A list saved while a change was
  awaiting Keep would have been written as the confirmed config without ever having been compiled or
  run. Saves and settings imports are refused until you Keep or Revert — the routing page already did
  this.
- **Firewall: an over-long rule field silently widened the rule (MEDIUM, admin-only data).** The guard
  meant to drop such a rule had become dead code on 2026-08-21; restored.
- **Diagnostics report: a device named `HOST-` hung the router's web server (MEDIUM).** The
  sanitizer's hostname pass could match its own replacement and loop forever; any LAN device could
  plant the name. Rewritten so no literal can match inside a token. Also: hostnames are now masked
  when they appear only in the syslog tail or are cut to 32 characters by Gatekeeper's log line,
  and the lease dump prints fields only.
- Smaller hardening: the generated firewall / routing scripts, the Gatekeeper teardown and the
  watchdog's heal snippet no longer call bare `nvram get` (the v2.6.1 hang guard); a routing
  candidate that fails to run is rolled back at once; a draft staged before the very first confirm
  can no longer be promoted to "confirmed" by the migration; settings import accepts Warden's CIDR
  and feed lists again and snapshots the Gatekeeper baseline when it turns Gatekeeper on.
- **Recorded, not changed:** the firmware update check verifies the download over TLS against the
  published hash but carries no author signature (a compromised repository could offer an image —
  nothing flashes without your click); see BACKLOG. The watchdog's routing self-heal runs the
  idempotent script without the firewall lock (transient at worst).

**Translations.** Every Reaper page is now fully tokenized for the language packs: 26 remaining
English literals tokenized and 66 tokens moved out of quoted script strings, where a translation
containing an apostrophe would have broken the page. Two stale texts corrected (the Storage note that
said policy "lives in nvram"; the Wireless Auto Scan text that said it pins the channel — it reports,
*Pin best* commits).

**Documentation.** `docs/REAPER-GUIDE.md` — the master guide: what Reaper is, the requirements and
rules for running it properly (the `/jffs` store, the two backups, USB and filesystems, Apply and Keep,
the sanitized report), every feature page, good practice, troubleshooting and a glossary.
`docs/VPN-ROUTING-GUIDE.md` brought up to v2.6.7+ (WireGuard, IPv6, apply-and-keep, address lists).

---

## v2.7.0 — one backup file for everything Reaper keeps; `/jffs` health in the report
*Built on RT-BE96U. Cut with v2.6.6–v2.7.1 as one rung (patches 0502–0517).*

- **Reaper settings backup (Storage page).** Since v2.6.3–v2.6.9 the Reaper lists live on the
  internal `/jffs` partition, not in nvram, so the stock settings backup no longer carries them.
  Export writes one JSON file with Gatekeeper (switches + device list), Policy Routing (switch +
  rules), the Firewall engine (switches + all eight lists) and Warden (countries, feeds, ban/allow).
  Import replays it through each feature's own save path: Gatekeeper and Warden take effect at
  once; firewall and routing lists are loaded as drafts for you to Apply and Keep, so a restored
  rule that cuts off your own access still reverts. Nothing is written to `/jffs/configs`.
- **Why this matters / what to know about `/jffs`:** it is the router's internal flash partition
  (always mounted; the "custom scripts" switch on the Administration page only controls whether
  `/jffs/scripts` and `/jffs/configs` are honored). Reaper uses well under 4 MB of it. A factory
  reset or "Format JFFS on next boot" erases the Reaper lists — export first.
- Diagnostics report v1.3.4 reports `/jffs` size, free space, read-only state, a write test and
  the space Reaper's stores use, and warns when the partition is unmounted, read-only, nearly full
  or unwritable — the cases where Reaper changes would stop persisting.

---

## v2.6.9 — field feedback: big domain lists, lists of addresses, rules that survive a reboot
*Built on RT-BE96U. Cut with v2.6.6–v2.7.1 as one rung (patches 0502–0517).*

- **A 40-domain object now saves.** The Firewall's lists (objects, groups, services, zones, zone
  policies, rules, egress defaults, forwards) were the last ones still held in nvram, where the
  kernel silently refuses any value over 1 KB — the same wall Gatekeeper hit at 45 devices. They now
  live on `/jffs` like the routing rules, migrated once at the first boot; the page's own limits
  (8 KB per list) are now the real ones.
- **A routing rule can name a list of addresses.** Source rules take one or more IPv4/IPv6
  addresses or CIDRs (one per line or comma-separated, up to 64), each checked before it is kept.
  This also closes the report that pasting a list blanked the page: the editor took the value raw,
  and the newlines broke the page script on every load.
- **Mark rules that were missing after a reboot come back on their own.** A rule that matches an
  address set cannot load until that set exists, and at boot the set is sometimes a moment late.
  The routing script now records how many rules it meant to load; the watchdog compares that with
  the live chain and re-applies when short (logged, at most every two minutes).
- By design and unchanged: a long `ipset=` directive is split across lines on purpose (dnsmasq reads
  ~1 KB per line and would silently drop names past it; several lines naming one set is normal).
- Diagnostics report v1.3.3: list counts read from the files, the store in use, any staged draft,
  and expected / live / failed routing mark rules.

---

## v2.6.8 — USB: format as ext4, ext3 or ext2
*Built on RT-BE96U. Cut with v2.6.6–v2.7.1 as one rung (patches 0502–0517).*

- **Format a USB disk as ext4, ext3 or ext2** from the USB page, next to FAT32 (and NTFS / HFS+).
  The formatter was already in the image; only the dispatch was missing. A one-line hint under the
  selector says what each choice is for — ext4 for a disk that stays on the router, FAT32 for one
  you carry between devices.
- **Field fix in the same change:** NTFS and HFS+ formatting from the Reaper USB page had never
  worked — the page sent names the formatter did not recognise, the log said "w/o tool" and the
  disk came back untouched. Corrected.

---

## v2.6.7 — Policy Routing finished: WireGuard, IPv6, apply-and-confirm
*Built on RT-BE96U 2026-08-22. Closes the three pieces the v2.5.x MVP deferred. Cut with v2.6.6–v2.7.1 as one rung (patches 0502–0517).*

- **WireGuard clients are now routing targets.** On this hardware the traffic accelerator does not
  honour a routing rule whose exit is a WireGuard tunnel, so Policy Routing now does what VPN
  Director does: it tells the accelerator to leave the affected flows alone. A rule keyed on a
  source address excludes just that address; a rule keyed on a destination list or a MAC has to
  exclude the whole LAN — the same thing VPN Director does for a WireGuard rule with no source —
  and that costs hardware acceleration for LAN traffic while such a rule exists. The page says so
  on the rule, and the log says so on every apply. Entries VPN Director or the WireGuard server
  already placed are never removed. A WireGuard rule whose client is switched off is marked on the
  page: the rule is fail-closed, so it blocks the selected traffic until that client comes up.
- **IPv6 is covered.** A destination list matches its IPv6 addresses, a MAC rule follows the device
  on both families, and a source rule may name an IPv6 prefix. If the chosen tunnel carries no
  IPv6, the selected IPv6 traffic is blocked rather than leaked around the tunnel.
- **Apply-and-confirm, like the Firewall page.** Rules go live at once and the router reverts them
  itself unless you press Keep within the auto-revert timer (the one on the Firewall page). The
  revert is owned by the router — closing the tab does not cancel it — and a change still waiting
  at a reboot boots the last confirmed rules instead. Keep is the only thing that writes flash.
- **About page (field report):** "Patches applied" read a dash on every image you actually
  flashed, because the count was only stamped once a version had been cut to the public patch
  series — and a local image is always built before its cut. It now shows the public series count
  with "series as of vX" when the image is ahead of its cut, and the plain count once it is not.
- **Warden (field report):** the "prefixes loaded" figure moved from the Countries Blocked tile to
  the Countries / Threat feeds / Unclassified count bar. The amber "N empty" warning stays on the tile.
- **The routing rule list no longer lives in nvram.** The kernel's 1 KB per-value cap silently
  capped it at about 15 rules (the same wall Gatekeeper hit at 45 devices in v2.6.3). It now lives
  on `/jffs` — the confirmed list is the same snapshot Keep writes — and an existing list is migrated
  once at the first boot. Twenty rules and more save and survive a reboot.
- Diagnostics report v1.3.2: a VPN-routing block (mark rules on both families, the rule band, the
  accelerator bypass list, confirm state) and a finding when Policy Routing is on but not hooked.

---

## v2.6.6 — diagnostics report v1.3.1
*Built on RT-BE96U 2026-08-22. Cut with v2.6.6–v2.7.1 as one rung (patches 0502–0517).*

- Report tuning from the first v1.3.0 run on metal: the nvram-size warning fires only for
  Reaper-owned values (ASUS's own long values are whitelisted or already saving — now
  informational); upstream resolvers fall back to the WAN-assigned servers when dnsmasq is not
  forwarding; the OpenVPN client line no longer reads a key that does not exist; the SDN profile
  count sits beside a live bridge count; the client-churn finding carries a rate, the band and
  the remedy.

---

## v2.6.5 — Gatekeeper multi-network, finished
*Built on RT-BE96U 2026-08-22. Closes the three pieces v2.6.2 deliberately left open. Cut into the patch series.*

- **A new guest/IoT network is protected the moment you create it.** Until now a network created while Gatekeeper was on was not hooked until the next Gatekeeper restart or reboot — nothing told you. Creating, editing or deleting an SDN now re-applies Gatekeeper on every bridge immediately (logged), and the watcher also checks every 30 s for a bridge that carries an address but is not hooked and re-applies if it finds one.
- **The "awaiting approval" page now works on an isolated guest network.** The page is served from the main LAN address, which an SDN with *Access Intranet* off drops by design, so an unknown device there got a hung connection instead of the page — and kept re-trying. Gatekeeper now admits exactly one thing through that isolation: the captive-redirected request of an *unknown* device. A device you have already approved on that network still cannot reach the router's pages, and the admin escape hatch remains main-LAN only — that is what the Access Intranet switch means, so it is kept. ASUS rebuilds that chain on every network change; the watcher puts the rule back.
- **Internet-only now also covers IPv6 global addresses.** The v2.6.2 block covered private IPv6 (ULA) only, because delegated prefixes change on WAN reconnect. They are now read live from each bridge when the rules are built, and rebuilt automatically when the prefix changes.
- Gatekeeper's generated scripts now use the v2.6.1 `nvram` hang guard (missed in that release).

---

## v2.6.4 — the diagnostics report learns to find things itself
*Built on RT-BE96U 2026-08-22. Diagnostics-only rung; no behaviour change. Cut into the patch series.*

- **Diagnostics report v1.3.0.** Every one of the last three field investigations needed something the report did not print, and each had to be gathered by hand. It now carries: a **FINDINGS** block at the top — one-line verdicts the script derives itself (an nvram value near the kernel's 1 KB cap, a Gatekeeper list not yet migrated, a stuck `nvram`/`iptables` reader, a process in D-state, a daemon enabled but not running, a missing cron line, an old direct firewall hook left over or the shared front chain missing, rules that failed to load, a conntrack table over 80 %, a WAN link stuck at 10/100 Mb/s, a Wi-Fi station with hundreds of disassociations); **syslog history** over the live log *and* the rwatch mirror (days, not hours) — top stations by connect/disconnect churn, deauth errors, top DHCP discover sources, Reaper event counters, a noise profile by source, boot count, panic/OOM/link-down counts; **process health** (stuck readers with age and wait channel, D-state, zombies, top CPU); the **Reaper layers** added since the report was written — firewall front-chain order and any legacy jumps, rules-engine counts and set sizes, Policy Routing rule band, VPN client/server state with WireGuard *peer counts only*; **data plane** (conntrack by protocol, unreplied, timeouts, WAN link speed/session detail, flow-cache eviction); **nvram hygiene** (names and sizes of values near the cap); and a **network inventory** (every bridge, SDN links, advertised DNS per network). All of it is counts, names and states — MACs, hostnames and public addresses go through the same sanitizer and tripwire as before; guest-network lease hostnames were added to the redaction list. The report ends with its own run time.

---

## v2.6.3 — Gatekeeper could not hold more than 45 devices
*Built on RT-BE96U (pending). One field-report fix (RT-BE88U, v2.6.0). Not yet cut as a public CI release.*

- **Fixed: the 46th device you approved in Gatekeeper — and every one after it — was never saved.** The WebUI and the audit log both said it succeeded, the device stayed "pending" forever, and on the reporter's box the first attempts also hung the router. The approved-device list was kept in an nvram variable, and on this platform the kernel's nvram store silently refuses any value that would push the entry past 1 KB — no error reaches the caller. At 22 bytes per device that is exactly 45. (The mechanism Asuswrt-Merlin uses to keep big lists like the client names out of that limit is a fixed whitelist inside a closed library; a Reaper variable cannot be added to it.) The list now lives in a plain file on `/jffs` (`/jffs/gatekeeper/rl`, same format, written atomically), so the ceiling is gone — tested to 300 devices; the device tables in the Gatekeeper daemon and the Devices backend were raised to 512 to match. Existing lists migrate automatically on the first boot with this firmware (logged), and any later write failure is now logged instead of swallowed. Approving or removing a device no longer forces a full nvram commit per click. Two side effects to know: a settings backup (which is an nvram export) no longer includes the Gatekeeper list, and a factory reset clears it — which is the correct default-deny outcome. The diagnostics report gains a Gatekeeper section (store location and size, counts per state, enforcement state — never a MAC).

---

## v2.6.2 — the firewall layers get a fixed order; "Internet only" now means it on every network
*Built on RT-BE96U (pending). Two architectural fixes from the backlog plus the code-review tail. Not yet cut as a public CI release.*

- **Fixed: a Firewall allow rule could silently switch off Warden and Gatekeeper.** The three Reaper firewall layers each inserted their own chain at the top of INPUT/FORWARD/OUTPUT, so whichever layer applied *last* sat first — and after a cold boot or any `restart_firewall` that was the rules engine. The rules engine is the only layer whose rules end with an *accept* (an allow rule, a zone policy, a per-device egress default, a published forward); Warden and Gatekeeper only *drop* or *pass*. An accept ends the firewall's evaluation of that packet, so one allow rule let every threat-feed or geo-blocked source, and every quarantined device, straight past the other two layers. The order also changed every time Gatekeeper or Warden restarted, or Gatekeeper's self-heal ran. Now every Reaper layer registers into one shared front chain per base chain, in a fixed order — **Warden → Gatekeeper → rules engine** (every deny-only layer before the one that can allow) — rebuilt by a single script that each layer calls after applying, so the order converges whichever service restarted. Same fix for router-originated traffic (Warden's self filter vs the rules engine on OUTPUT). Also found and fixed along the way: Warden's teardown used a single delete, so a raced apply could leave a duplicate hook behind for good; and Gatekeeper's "enforcement active" check tested that its chains *existed*, not that they were *reachable* — a lost hook with a live chain read as armed forever. Upgrading from a running box cleans up the old direct hooks on the first apply. Shared code, all models.
- **Fixed: a Gatekeeper "Internet only" or guest device could reach another network's LAN.** Internet-only was enforced purely at the bridge layer, which never sees traffic *routed* between networks (a guest/IoT SDN to the main LAN). If two networks were linked in Guest Network Pro's access list, an internet-only device had full access to the other LAN — file shares, printers, desktops; unlinked networks were safe only by a stock rule the GUI can lift without warning. Internet-only and guest devices now also get an explicit block to every LAN subnet on the router (the main LAN and each enabled SDN — enumerated, not a blanket private-range block that would also cut legitimate routed private destinations), with DNS to any DHCP-advertised LAN resolver still allowed. The DNS carve-out that keeps an internet-only device's LAN resolver reachable is now per network (an SDN's advertised resolver is tested against *its own* subnet — previously only the main LAN's was), and Gatekeeper's device list reads every network's lease file, so devices on guest/IoT networks get their hostnames instead of "unknown". Not yet done, deliberately: the captive "waiting" page still targets the main LAN address (an isolated SDN drops it — separate fix), and a newly created SDN is hooked on the next Gatekeeper restart or reboot, not instantly.
- **Code-review tail, batch A** (from the 2026-08-18 review, each re-verified): three nvram reads ran on *every* HTTP request before the cheap "is this even a page?" tests — reordered; the query string was stripped twice; a dead config field and a redundant variable in the rules engine; an unreachable clamp in the exporter; two write-only fields in the traffic collector; the Advisor's memory figures read in-process instead of forking `grep`; the Policy Routing page uses the shared escaper (last local copy); an unused chart parameter and a shadowed helper on two pages. No behaviour change intended. The review's own tally was stale: all five HIGH findings and most of the MEDIUMs had already shipped in v2.5.x; the true Phase-2 count is 38 findings / 11 high, not 44 / 10.

---

## v2.6.1 — a hung `nvram` reader can no longer pin a cron script; small field-report follow-ups
*Built on RT-BE96U (pending). From a live sweep of a v2.6.0 router. Not yet cut as a public CI release.*

- **Fixed: a stuck `nvram get` in a Warden/rwatch cron script stayed stuck until reboot.** The nvram library can block forever inside a netlink read (the long-known "stuck nvram" bug, only partly contained by the v2.3.6 shim). On a v2.6.0 box a `nvram get` spawned by Warden's 15-minute statistics job sat asleep for five hours, holding the job's lock, so every later run waited out the lock timeout and proceeded unlocked. Every generated Reaper script (Warden apply/fold/stats/update, rwatch) now reads nvram through a guard that gives the reader five seconds, then kills it and logs one `reaper-nv` line — the script sees an empty value, which every one of them already treats as "unset". rwatch's 5-minute tick additionally reaps *any* `nvram` process older than two minutes (a commit takes seconds), so a hang from a stock job or an ad-hoc shell is cleared and logged too. Each logged kill is field evidence for the underlying bug.
- **Fixed: the diagnostics report misreported the self-monitor store.** Section 17 only looked at `/jffs/rwatch`, which is the *incident-dump* directory and is created on the first incident — so a healthy box printed "none", and that was read (twice) as "rwatch is broken, no log history" while two days of syslog mirror sat on the USB store. The section now resolves the durable store the same way rwatch does and reports the mirror's path, size and time span, the history logs, and the incident directory with an explicit "absence is healthy".
- **Fixed: Warden's nightly feed update logged a failed IPv6 fetch for North Korea forever.** The upstream source publishes no IPv6 zone for it; the fetch is a permanent 404, not a transient failure. The v6 fetch is skipped for countries with no v6 zone (the empty set is still created so the rules stay valid) and the misleading "keeping last-good" line is gone.
- **Policy Routing now says so when a rule targets WireGuard.** WireGuard (`WGC*`) targets are accepted by the editor but the engine does not support them yet — it logged "not supported yet" and skipped the rule, so a rule looked armed while doing nothing. Such rules now show an amber dashed target chip with "not supported yet — rule inactive". New dictionary key in all 25 language packs.

---

## v2.6.0 — QoS Classful could take a router's IPv4 off the air (GT-BE98 field report)
*Built on RT-BE96U (pending). One fix, high severity, all models. Not yet cut as a public CI release.*

- **Fixed: with Hardware QoS Classful enabled, some routers lost all IPv4 (IPv6 kept working) on v2.5.4–v2.5.9.** The v2.5.4 priority-order correction rebuilds the five class queues by deleting and recreating them. The recreate calls were never checked. On the reporter's GT-BE98 the traffic manager rejected every recreate, so class queues 1–5 simply ceased to exist — the diagnostic showed `tmctl getqcfg` failing for qid 1–5 and the kernel logging `DS egress queue 1 is not configured` / `Cannot rdpa_ucast_flow_add` on every flow. Every IPv4 connection is classified into one of those queues (unmatched traffic lands in the default class), so the hardware refused all of it; IPv6 is not classified and rode the untouched queue 0, which is exactly the "only IPv6 works" symptom. The rebuild is now transactional: all five queue sizes are read first or nothing is touched; each recreate is checked; on any rejection all five queues are put back at the stock layout — trying the full argument set, then without the L4S flag, then the bare minimum — and a syslog line says the priority correction was not applied on this port. Worst case is now "the old priority order", never "no internet". The idempotence guard also checks all five queues instead of just the first, so a partial loss can no longer persist until reboot. The RT-BE96U, where the recreate succeeds, is unaffected in behaviour; it simply gains the safety net. Shared code — all five models.

---

## v2.5.9 — a trusted tester's batch: Policy Routing usability, Warden's empty country lists, the wireless mesh node, the Addons menu
*Built on RT-BE96U (pending). Every item here comes from one field report, from a reporter whose reports have been right every time. Not yet cut as a public CI release.*

- **Fixed: Warden's country lists came up empty after a reboot (v2.5.7), while the threat and allow lists restored fine.** Two faults, both in the feed cache. (1) The cache was replayed with a single `ipset restore`, which **stops at the first error and silently skips everything after it**. v2.5.7 gave the threat set a larger size header; a cache written before the upgrade still carried the old header, the restore died right there, and every country set — written after the threat set in the file — stayed created-but-empty. The cache is now replayed **per set, members only** (the live set is already created with the current header), so a header change can never matter and one bad set cannot take the rest with it; a failure is logged instead of swallowed. (2) The save step could **overwrite a good cache entry with an empty set** — after fault 1, or on the first enable — after which every later boot restored empty and every later save re-saved empty. An empty live set now keeps its previous cache entry. Also: the country sets get the same enlarged size limit the threat set got in v2.5.7 (the biggest national zones exceed the default), and the Warden page's "Countries blocked" tile now shows the number of prefixes actually loaded — and turns amber when a selected country's list is empty — instead of just counting the countries you ticked, which read as healthy while every list was empty.
- **Fixed: a wireless-backhaul AiMesh node was still listed as "Wired" on the Devices page.** The 2026-08-19 fix was dead code: it asked the mesh table about the node's LAN address, but that helper only knows nodes by their *backhaul radio* addresses, and it additionally insisted on the code that means "wired" — so it could never fire. The Devices backend now reads the mesh client table directly, matches the node by the address the page actually lists, and takes the node's real uplink type from it: a node on a 2.4 / 5 / 6 GHz or MLO backhaul shows that band, a cabled node shows Wired. Each node also gets an **AiMesh Node** chip, and the phantom lease-less "device" that a node's backhaul radio used to add to the list is folded away (unless you had named, reserved or gated that address yourself).
- **Fixed: the Addons menu still had two variants — one on the dashboard, the Merlin one everywhere else.** The dashboard parsed the menu file with its own text matcher and the shell used its own rules over the live menu module; they disagreed on detection (the dashboard also recognised the `user<N>.asp` page convention, the shell only the exact `menu_Addons` index), on external entries (a "Help & Support" link was dropped on the dashboard, opened in a new tab in the shell), and on what to show when nothing survived. Both rails now go through one shared parser in `reaper_util.js`; only the markup is each rail's own.
- **New: Policy Routing gets an Edit button, a Domain lists card, and a straight answer about its device rules.** Rules (and every list on the Firewall page — objects, groups, services, zones, zone policies, rules, egress defaults, forwards) now have **Modify**: the record loads back into the add-row, Add becomes Save, and saving replaces it in place. The Firewall object value is a multi-line box that takes one domain per line or a pasted comma/space-separated list. And Policy Routing now carries its own **Domain lists** card — create, edit and delete the domain objects right where the rules are (they are the same objects the Firewall page sees), ending the scroll → Firewall → Objects → create → scroll → VPN → Policy Routing trip. The selector labels are now *Domain list / object (destination)*, *Device by IP / CIDR (source)* and *Device by MAC (source)*, with a hint explaining what a device rule adds over VPN Director's source rule (fail-closed, a Block target, MAC keying, and precedence) — and that if you need none of that, VPN Director alone is fine.
- **Fixed: the Policy Routing object dropdown was always empty — nothing could be selected.** The page asked the firewall CGI for the object list without the request token every Reaper CGI requires, so the request was refused and the dropdown only ever held its placeholder (the Firewall page sent the token, which is why objects looked fine there). The page now uses the same token-carrying helper as the Firewall page — the same path the new Domain lists card uses.
- **Fixed: Policy Routing silently matched nothing unless the Firewall engine was also enabled.** The domain/address sets it matches were only ever built by the firewall engine. The object layer is now shared: Policy Routing materialises the sets it references (plus the dnsmasq directives and the 10-minute resolver) on every apply, engine on or off, and the firewall's own teardown no longer destroys sets the router is still using.
- **New: domain lists survive a reboot.** Sets live in the kernel and used to come back empty until the first resolver pass or DNS answer; for a deny rule that was a fail-open window, for a routing rule a blind one. The resolver now saves each domain list's members to flash after every pass (an empty pass keeps the last good file) and they are replayed the moment the set is re-created at boot. The refresh schedule the reporter asked for already existed (every 10 minutes, plus live DNS answers); it is now written down on the page and in the guide.
- **Fixed: a domain list longer than about 760 characters was silently cut, and one longer than a single dnsmasq directive lost its tail.** A "does not fit" result from the record parser was being treated as success; it is now refused and logged, the value buffer grew to the record limit, and the dnsmasq emitter continues onto a second directive instead of omitting names.
- 24 new interface strings, translated into all 24 other languages (machine-assisted; native review owed as always).

---

## v2.5.8 — the UPnP gaming fix and the rest of upstream 3006.102.8_4
*Built on RT-BE96U. An upstream-alignment rung: every applicable item from Asuswrt-Merlin 3006.102.8_4 (20-Aug-2026), triaged against this tree commit by commit. All upstream fixes in this rung are the work of **Eric "Merlin" Sauvageau** (Asuswrt-Merlin, RMerl/asuswrt-merlin.ng); each cherry-picked commit credits him as author and names its upstream commit. Not yet cut as a public CI release.*

- **Fixed (the big one): games that forward a port through UPnP can accept connections again.** The 3006.102.8 base carried an Asus patch that jumped *all* traffic through the UPnP port-map chains, applying game-port DNAT redirects to packets they were never meant to touch — upstream's changelog entry is "cannot connect to gaming servers if a game forwards a port through UPnP". Reaper had already reverted the NAT half of that patch on its own in v2.5.x ("all traffic gets DNAT"); this rung removes the remaining forwarding-chain half, matching upstream's full revert. UPnP port maps are once again reached only through the virtual-server chain, as before 102.8.
- **Updated: OpenVPN 2.7.5 → 2.7.6.** Upstream's security-and-maintenance release. The two CVEs it closes are in the Windows service and mbedTLS builds — neither applies to this firmware — so for Reaper this is the maintenance fixes and staying current. (The seven-CVE 2.7.5 batch, including the control-channel use-after-free, was already carried.)
- **Updated: miniupnpd 2.3.10 → 2.3.11, in both daemons.** The standard daemon and the IGD:2 pinhole daemon both take upstream's small hardening batch — buffer bounds checks, filtering control characters out of lease-file descriptions, stricter HTTP body handling. Reaper's own UPnP diagnostics (the "IGD desc" served-version log line) are preserved on top.
- **Fixed: downgrading an OpenVPN server from "TLS Encrypt V2" to "TLS Auth" left it with a key it could not use.** The stored static key stayed in V2 format; the server now detects that and generates a proper V1 key for tls-auth mode.
- **Fixed: the Network Tools connection list came back empty unless a display option was ticked.** With no option selected the page ran `netstat-nat` with a bare `-`, which prints only headers; it now runs it with no option at all.
- **Changed: the `ddns-start` user script now receives the WAN IPv6 address as its second argument**, matching Merlin's 3004.388 behaviour, for custom DDNS scripts that update AAAA records.
- Two one-line hardening residues from the same upstream batch: a safer final copy in the shared list-deduplicator, and a missing include in httpd. **Checked and *not* needed:** upstream's httpd buffer-overrun fixes and its certificate-parser rewrite — both spots were already hardened in Reaper's earlier audit rounds (in equivalent or stronger form), and the UPnP WANPPPConnection discovery fix was already taken in v2.4.6.

---

## v2.5.7 — a round of quiet security hardening from the audit sweep
*Built on RT-BE96U and verified in the image. A focused batch that closes the remaining low-severity findings from the 2026-07-31 security audit; no user-visible behaviour change beyond the password-change form. Not yet cut as a public CI release. The audit remainder now stands at zero Critical and zero High.*

- **Hardened: five low-severity audit findings closed; the rest verified already-fixed or deliberate.** A three-byte over-read in the file-upload boundary scanner is now bounds-checked. The Gatekeeper "grandfather the currently-connected devices" step now refuses to overwrite its authorised-device list if that list is ever too large to load into its buffer — rather than silently dropping the devices it couldn't read — and logs it instead. The AI-Advisor USB-key session file now strips stray line breaks out of a volume name before writing it. The USB-eject helper now accepts only a numeric port or "all". And the password-change request now travels as a POST body instead of defaulting to a URL query, so a changed password no longer lands in browser history, the server access log, or a Referer header. A re-verification pass over the whole audit remainder found several other items were already fixed in earlier releases, and left two open on purpose — most notably the access-restriction rule, which fails *open* when it has no valid rules because failing closed would lock the administrator out of the router.

---

## v2.5.6 — a page to build VPN and WAN routing rules by site or device
*Built on RT-BE96U and confirmed working on hardware. Adds the graphical editor for the policy-routing engine that landed in v2.5.5. Not yet cut as a public CI release.*

- **New: a Policy Routing page, in the VPN menu next to VPN Director.** The engine added in v2.5.5 could only be driven from the command line; it now has a proper themed page. You add rules that match traffic — by a Firewall address/domain object, by a source IP or range, or by a device's MAC — and send each match to an OpenVPN client, out the WAN (bypassing a full-tunnel VPN), or to a block. The rule table, the add-rule form with the object picker, and the master on/off switch all read and write the router's own policy-routing configuration and apply it in place. WireGuard targets are intentionally not offered yet (see v2.5.5). The page's labels are added to all twenty-five language packs.

---

## v2.5.5 — route chosen traffic through a VPN or the WAN by rule, and a fix for PPPoE lines that go quiet after a reboot
*Built on RT-BE96U; the policy-routing data path was validated directly on the router over the lab link. Introduces the routing engine (its GUI arrives in v2.5.6) and a targeted fix for a PPPoE-after-reboot dead-line. Not yet cut as a public CI release.*

- **New: policy routing by ipset/object or by device — a companion to VPN Director.** Merlin's VPN Director can only send traffic through a tunnel by matching a source or destination address. This adds the piece it was missing: rules keyed on a **Firewall address/domain object** (so "everything in this named list of sites") or on a **source IP/MAC**, routed to a **VPN tunnel**, **out the WAN**, or to a **block**. It is built entirely from mechanisms already in the firmware — a firewall mark plus a routing-policy rule — carved into an unused mark field and a routing-priority band that sits *above* VPN Director, so an explicit rule here overrides the broad tunnel policy (for example: tunnel everything, but send one site's traffic straight out the WAN). A tunnel rule fails **closed** — if its tunnel is down the traffic is blocked, not leaked to the WAN. This first cut covers OpenVPN clients, the WAN, and block, on IPv4; WireGuard targets are deferred because the router's hardware accelerator bypasses the routing rule for WireGuard and needs separate handling. Off by default; the editor page arrives in v2.5.6.
- **Fixed: some PPPoE lines had no internet after a router reboot until the ONT was power-cycled.** On certain carriers, after a cold router reboot the line trains up and PPPoE connects, but the provider's equipment holds the *previous* session and black-holes the new one — the link shows connected while nothing actually passes, until the user manually restarts their ONT. The router now detects exactly that state — a PPPoE WAN that is link-up but cannot reach the internet after boot — and forces a single, least-disruptive PPPoE re-dial to clear the stale session, at most once per boot. It only acts when all of several public targets are unreachable, so a single dead host can't trigger it, and it only ever touches a PPPoE line. On by default; it can be turned off. (This automates, in software, the ONT power-cycle those users were doing by hand.)

---

## v2.5.4 — QoS serves your priority traffic in the right order, the speed test stops giving up early, a channel scan stops changing your channel, and the About and Warden pages speak more languages
*The batch after v2.5.3. Its headline is a hardware-QoS fix root-caused and validated directly on RT-BE96U's traffic manager. Built on RT-BE96U and running on metal (owner-confirmed). Not yet cut as a public CI release. The QoS priority fix is confirmed at the queue-configuration level on metal; its behaviour under real classified congestion still owes a sustained-load pass.*

- **Fixed (the big one): classful QoS was draining your most important traffic last.** Under hardware QoS (type 11) the upload class queues were programmed with their priority rank inverted — class 1, the row meant to be served first, was given the second-lowest rank, so the catch-all and bulk classes outranked it and the more carefully you classified traffic the worse it behaved under congestion. The class queues are now assigned the correct descending priority (class 1 highest, class 5 lowest), which required deleting and recreating each queue because the traffic manager refuses to renumber a priority in place. **Verified directly on the router's traffic manager** — the queues now read back in the intended order; the drain behaviour under sustained classified load is still owed an on-hardware pass.
- **Changed: the QoS page no longer offers a weighting control the hardware ignores.** The per-class "Weighted (WRR)" scheduler option and its weight column have been removed. On this platform's egress scheduler every queue slot is strict-priority, and a weighted queue cannot be created at all — confirmed on hardware, where the same request fails in the stock code too — so the weights never took effect. Classes are now shown as what they actually are: strict priority, with the top row served first. The underlying limitation lives in a closed Broadcom driver and is written up for ASUS/Broadcom in the Backlog.
- **Fixed: the Internet Speed Test could declare failure ten seconds into a slow patch.** The results page re-reads the whole buffer every fifth of a second and was counting the same trailing "error" entry on every pass, so a brief stall was tallied as fifty errors in ten seconds and the run was ended. An error is now counted once, when a new one actually arrives, and the count resets on any progress — so only a genuinely stuck run ends, on its own timeout. Still owed a multi-run session on hardware to confirm against the original report.
- **Fixed: running a Wireless channel scan no longer changes your channel.** A completed scan was silently committing its winning channel — which also switched automatic channel selection off for that radio — even when the scan was run only to look. A scan now ranks and reports only; committing a result is the explicit "Pin best" button, exactly as the page always described it.
- **Fixed: a large custom Warden blocklist could be silently truncated.** The threat block set was created at ipset's default cap (65,536 entries); a user-supplied feed big enough to exceed it made the load fail and quietly drop the overflow. The threat sets are now created with an explicit cap of 524,288, so realistic large lists load in full.
- **Hardened: a crafted network name could no longer defeat the SDN Wi-Fi-key privacy mask.** The wireless-settings hint injected the network name into the page without escaping, so a name containing literal `<b>` markup could shift the element the key-mask relies on and leave a key visible. The name and key are now escaped at the source.
- **Changed: the whole Firewall page, the About page labels, and the Warden custom-feed labels now appear in your language.** The **entire Firewall page (245 strings)**, the nine Warden custom-feed strings, and the About page's field labels and section headings are translated across all twenty-four non-English packs — the firewall page was the single largest untranslated surface in the interface. The About page's personal credits and the licence / vendor / no-warranty text are intentionally kept in English.

---

## v2.5.3 — IPSec works again, devices stop reading as first seen years ago, and the firewall, Warden and navigation get quietly more reliable
*The cut that lands everything since v2.5.0. It folds two rungs that never got their own release — the pre-public hardening batch carried as v2.5.1, and the metal-validated fixes carried as v2.5.2 — into one series alongside its own code-review batch. Cut from RT-BE96U as `3006.102.8_Reaper_v2.5.3` — `patches 0466-0471`, 471 total, replay-verified, provenance stamped. **Built on RT-BE96U** (MCP variant, `sha256 4c45ea36…`) and green, with the IPSec binaries confirmed present in the staged rootfs. v2.5.2's Gatekeeper and QoS fixes are confirmed on metal; v2.5.3's IPSec resurrection is built and staged but **not yet metal-confirmed**.*

> **Validation status (2026-08-19).** The Gatekeeper first-seen fix and the QoS shaper behaviour below were **confirmed on RT-BE96U** hardware. The IPSec resurrection is **built and verified present in the staged image but not yet exercised on metal** — the owner is flashing it now. IPSec Server, IPSec client and Instant Guard should function for the first time on this lineage; treat that as pending on-hardware confirmation until it is reported back.

- **Fixed (build-side, the big one): IPSec Server, IPSec client and Instant Guard were dead on every prior image, and now build.** The strongSwan components the whole IPSec stack depends on — `/usr/lib/ipsec/starter`, `/usr/lib/ipsec/stroke`, `/usr/lib/ipsec/charon` and `swanctl` — were **absent from every Reaper image ever shipped**, lost to a stale-configure trap in the strongSwan build that left the daemons un-staged while the rest of the package looked built. Anyone who turned on IPSec Server, configured an IPSec client, or tried Instant Guard was enabling a feature whose engine was not in the firmware at all. This build finally stages them, and their presence in the rootfs is verified as part of the cut. **This is a build/packaging fix, not a code change** — nothing about the IPSec configuration pages changed — but it is the difference between a feature that never ran and one that does. It still needs an on-metal pass to confirm a tunnel actually establishes.
- **Fixed: devices could show as first seen hundreds of days ago — some read "first seen ~961 days ago".** A device discovered in the short window after boot but before the router's clock had been set from the network was stamped with the build's own fallback date (2024-01-01), and that wrong first-seen time was then frozen. First- and last-seen stamping now waits until the clock is real (`ntp_ready`) and backfills the devices caught in that window, so the "first seen" column reflects when the router actually first saw the device. **Confirmed on metal** — the recorded first-seen times are now correct.
- **Changed: the QoS shaper leaves the rate you set intact.** On the way to this release a 10% egress headroom was tried and then removed: on this router's hardware QoS (type 11) it lowered every class ceiling by a tenth and pushed the lowest-priority queue into tail-drops under load. It nets to no change from v2.5.0 — the shaper runs the rates you configure, unmodified — and the earlier decimal-kbps unit handling and the statistics-timer gate are corrected alongside it. **Confirmed on metal.**

- **Fixed: the firewall's admin-management exemption was far broader than intended.** The rule that keeps the admin address reachable was being emitted on the FORWARD and OUTPUT chains as well as INPUT, which quietly exempted forwarded traffic to the admin address's :443 and :22 from the entire firewall. It is now scoped to INPUT only, where it belongs.
- **Fixed: a partly-typed port-forward could produce a broken rule.** Empty or comma-malformed external ports, and empty internal ports, are now guarded rather than written straight into the ruleset; port-forward ranges also render with a hyphen rather than a colon. Combined with a save-cap raise (below), the zone editor and forwards no longer refuse or mangle valid input the engine would have accepted.
- **Fixed: the UI could refuse a full firewall zone matrix the engine was happy to accept.** The save cap on the zone-matrix keys (`reaper_fw_zone` / `reaper_fw_zpol`) was 2048 bytes, smaller than a fully-populated matrix, so the interface rejected configurations the firewall engine would run. The cap is now 8192.
- **Fixed: a restart during a firewall or Warden reconfigure could run a half-written teardown.** The generated `apply.sh` for the Gatekeeper and for Warden is now written to a temporary file and renamed into place atomically — the same guarantee the firewall engine already had — so a concurrent `restart_firewall` can never exec a script that is still being written.

- **Fixed: Warden's block counter could dip backwards for one tick at the quarter-hour.** The fold and stats passes now share a single lock, so the 15-minute checkpoint can no longer read a half-updated count and report a momentary backward step. Alongside it, a partial feed update no longer stamps the run as a success (the "last updated" time is written only when the update actually completed), the retention/prune step runs in the correct order, and each update run takes its own lock so a scheduled refresh and a manual "update now" cannot collide.
- **Fixed: analytics could keep posting a frozen snapshot as though it were live.** If the metrics collector crashes, its `health.json` stops advancing; the exporter now skips the push when that file is more than three minutes stale rather than POSTing the last good snapshot on every cycle and reporting success. This extends the v2.5.0 fix that stopped stale data being sent after collection was deliberately switched off.
- **Fixed: the Internet Speed Test could hang the GUI when its engine failed to launch.** If the speedtest binary cannot start, the page now moves to an explicit error state instead of leaving the interface waiting until it times out.
- **Fixed: an AiMesh node on a wireless backhaul was listed as Wired.** A mesh node whose backhaul is neither an `eth*` nor a `wl*` interface fell through to the "Wired" default; it is now recognised as a node and shown accordingly. (Still owed a look on a real mesh — see the Backlog.)

- **Changed: the left navigation is identical on every page.** The rail's item geometry — row height, icon size and the active-marker inset — had drifted between the Dashboard and the framed pages, so switching pages nudged the nav and the brand logo. The framed pages' rail is now standardised to the Dashboard's, and the dashboard logo header no longer jumps when you move to or from it. On the Firmware page, the Mesh Nodes card has moved to the bottom so it is the last section.

- **Security / Hardened: a batch of correctness and boundary fixes carried up from the pre-public review.** An OpenVPN client-config field could emit a stray trailing newline; it is now stripped, so it cannot run on into the directive that follows it. The firewall engine now drops-with-log on a zone-constraint violation, logs when a NAT rule fails to build, caps each record's length before it reaches `nvram_set`, and reports a build failure rather than applying a partial ruleset. The store-resolver adds USB device and mount guards, the Gatekeeper status now emits a live "now" timestamp, and the shared text-escaping helper (`esc()`) is used consistently across the Gatekeeper, Warden and Firewall pages. SNMP's `rwuser` policy was reviewed and deliberately kept (SNMPv3-USM authenticated; `rouser` would remove a real feature).
- **Internal: eleven analytics-export nvram keys are now declared with a length class and a factory default.** The `reaper_export_*` keys were previously undeclared; they now have proper defaults that apply on a factory reset only, so a reset lands them at known values rather than empty.

---

## v2.5.0 — Bring your own blocklists, honest per-country block counts, and a donate link that can outlive the image
*Committed on `be96u-only` as v2.5.0 (HEAD `8be2150520`) and **cut into the lean repo** — `patches/0463-0465`, 465 total, replay-verified, provenance stamped. **Built on RT-BE96U** (MCP variant, `sha256 31e02104…`) with every change confirmed present in the staged rootfs. Beyond the new Warden feature and the block-count change, this rung carries a full three-phase security review (below): five defective fixes from the 2026-08-18 re-review corrected, the QoS priority remap reverted pending a hardware test, and a batch of new hardening fixes.*

> **✅ Correction resolved (2026-08-19).** The six entries flagged on 2026-08-18 have been worked: five are now corrected (Gatekeeper enforcement, the firewall's partial-failure reporting, analytics/Prometheus staleness, inbound-flow attribution, and the unconfirmed-change-survives-reboot hole) and re-validated by a full RT-BE96U build; the sixth — the QoS priority fix — was **reverted** to the safe baseline because the correct fix needs a hardware validation pass (the router's own tool both confirms the defect and rejects the in-place fix). The QoS follow-up is tracked in the Backlog.

- **New: Warden can use your own blocklists, not just the four built in.** Add up to eight of your own IP or CIDR lists by name and HTTPS address. Each is fetched on the same schedule as the built-in feeds and merged into the same block set, so its entries enforce identically and show up in the same counters — no separate switch, no second set of rules to reason about. **Private, loopback and reserved ranges are stripped from every list before it is loaded**, exactly as they are for the built-in feeds, so a careless or hostile list cannot blackhole your own network; that filter is the guard added after the July 2026 lockout and custom feeds sit behind it too. Lists are HTTPS-only and the address is checked against a deliberately narrow character set — a list is fetched by the router and loaded straight into a blocking set, so this is one of the few places where user-entered text reaches something that runs as root, and it is treated that way. **An adversarial review of that path before release found four defects and all four are fixed:** a stored address was being read back into the page in a form that a single apostrophe could have broken out of; `curl` was following redirects from HTTPS to plain HTTP, so a list that redirected could have been served by anyone in the middle and loaded straight into a blocking set; there was no limit on how much a list could download, and the router's scratch space is memory, so one oversized list was a way to exhaust it; and the eight-feed limit counted feeds accepted rather than entries read, so a malformed setting was still walked from end to end.
- **Changed: the Top Blocked Countries table now reports what it always should have — and your running totals will visibly change shape.** Warden drops a packet if it matches a threat feed *or* a blocked country, and both jump to the same place, so the order between them never decided whether anything was blocked — only which counter got the credit. The feeds ran first, and because the big open feeds overlap heavily with the countries people tend to block, the feed rule absorbed nearly every hit while the country table sat near zero and the overall total climbed. That is the "block count with no matching country count" report. Countries are now evaluated first, so the per-country numbers are real and the feed number carries only what no country rule already matched. **Nothing about what gets blocked has changed.** What has changed is the meaning of two numbers you may have been watching for months: expect country counts to start climbing much faster and the feed count to flatten, with a visible kink in the history at this version. The breakdown strip added in v2.4.5 shows both figures side by side, which is what makes the change readable rather than mysterious.
- **Changed: the donate button on the About page now goes to our own page rather than straight to a payment provider.** A firmware image ships once and cannot be recalled, so a payment link baked into it is permanent: changing provider, adding an option, or retiring a dead link would need a new release on every installed router. The button now points at `unbounded-engineering.com/support/#give` and the redirect happens in your browser after you click — the router never fetches, parses or validates anything, so this buys the ability to change the destination at no runtime cost. The alternative that was tried and rejected was having the router read the links from an update file: it worked, but it made a static page's links depend on a remote file, and that trade was not worth making for the sake of swapping a URL.
- **Fixed: the dashboard's Wi-Fi Encryption row sent you to a page that cannot change what the row reports.** It linked to the per-radio Wireless page, but on this build the main network's name and security live in the Network profile, so you arrived somewhere that showed you related settings and none of the one you clicked for. It now goes to the right page where that profile exists, and keeps the old destination on builds that do not have it, so no model can end up pointed at a page it does not ship.
- **Fixed: two ways the firewall page could have broken in other languages.** Neither was visible in English, and neither had bitten yet. The IPv6 rule list's protocol menu submitted the *visible* text as its value, so the ordinary way to make a page translatable would have sent a translated word into the rule format and broken the feature in 24 languages — the values are now pinned separately from the labels, so that can no longer happen. Separately, the log table's column headings were built in a way that a translation containing an apostrophe would have cut short, breaking the page for that language alone; that is the same fault that broke several European packs in v1.8.6a, and both headings now use the form that is immune to it.

- **Hardened: the v2.4.9 PPPoE fix can no longer come undone on a line that carries a provider VLAN tag.** A field report on a GT-BE98 showed the physical WAN port widened to 1508 but the tagged interface riding on top of it still at 1500, and the connection running at 1492 — the v2.4.9 defect exactly, on a provider that requires VLAN tagging (common outside the US, and the reason the tagged interface exists at all; most lines have no such interface). **v2.4.9 already fixes that report** — this is about the one remaining way it could unravel. Widening a tagged interface only succeeds if the interface beneath it is widened first, and the firmware does widen both; but only the tagged one's width is recorded, and the one underneath kept its width purely because nothing ever re-applied a width to it. That made the order of two steps load-bearing by accident rather than by design — nothing lowers it today, but nothing stops a future change from doing so either, and the failure would have been silent and specific to tagged lines. The width underneath is now re-established whenever the recorded WAN width is applied, so the two cannot drift apart in any order; it only ever widens, never narrows, and only for the WAN. If it ever cannot be widened the log now names the interface instead of the connection quietly settling for 1492 — and the two existing failure messages now report the size actually attempted (1508) rather than the size requested (1500), which previously made a failed widening read as though some other value had been tried.

- **Security: the router's scratch directory no longer lets one program tamper with another's files.** `/tmp` holds live control state — the firewall's generated rules, Warden's block lists, the Gatekeeper's device table — and it was world-writable *without* the standard protection (the "sticky bit") that stops one account deleting or replacing a file belonging to another. On a router nearly everything runs as the administrator, so this is not an attack by itself; it matters as the second half of a chain, turning a foothold by any lesser-privileged program into the ability to swap out a file the administrator is about to run. The protection is now set. **This is inherited behaviour from the base firmware, not something Reaper introduced.**
- **Fixed: a device the Gatekeeper had never been given a rule for was shown as having full access.** The access dropdown on the Devices page had no entry meaning "no decision yet", so the browser fell back to displaying the *first* entry — "Full access" — for every device not yet enrolled, **including devices that were actively being blocked**. The two pages contradicted each other: Gatekeeper called the device pending, Devices called it fully allowed. Worse, the control only acts when the value *changes*, so choosing the value already displayed did nothing and the page could not be used to correct itself. Un-enrolled devices now read "Pending", and any real choice takes effect.
- **Fixed: every device was labelled as wireless, including everything connected by cable.** The wired/wireless flag was set to "not wired" when a device was found on Wi-Fi and was never set to anything else — so it could only ever hold one value, and the Gatekeeper listed Ethernet clients as wireless. It is now worked out properly: a device present on the network but on none of the Wi-Fi radios is wired. Alongside it, the device table was dropping each device's hostname and radio band every time the service restarted — the two faults compounded, because the band is what the new wired test reads.
- **Fixed: four places where the web interface sent a response one byte at a time.** Each character was pushed to the browser as its own network write, and under HTTPS as its own encrypted record. The firewall's dropped-packet view is about 250 KB, so opening it meant roughly a quarter of a million separate writes. The interface serves one request at a time, so this stalled *everything else* in the GUI for the duration — and made a cheap way for anyone who can reach the login page to keep the web server busy. The review found three of these; a fourth, in the QoS diagnostic capture, turned up while fixing them.
- **Fixed: turning the firewall engine off left its address sets behind.** The teardown returned before the cleanup step, so up to 256 sets stayed in memory until the next reboot — while the code comment beside it claimed the cleanup had run. Disable and rollback now clean up after themselves.

- **Fixed: blocking a device only worked on your main network.** The Gatekeeper found devices on every network the router runs - guest, IoT, and any you have separated off - and offered to approve, block or restrict each one. It only ever *enforced* on the main LAN. So on exactly the networks people create because they do not trust what is on them, Block was accepted, recorded, logged, and did nothing; and the "nothing gets in until you say so" mode never held anything back. Nothing surfaced it, because the self-check only asked whether the rules existed, not whether they covered anything. Enforcement now follows discovery onto every network. Note this also extends the captive "waiting" page to held devices on those networks, which is what that mode was always meant to do.
- **Fixed: the firewall could not tell you when part of its ruleset failed to load.** The script that installs the rules had no error checking and ended with an unrelated command, so the router only ever saw that last step succeed. Any number of block rules could fail and the firewall would still report itself as applied - and if you then pressed Keep, that incomplete set became both the saved configuration and the thing a future rollback would return to. Failures are now counted and reported, and a partial load is distinguishable from the separate "LAN not ready yet, will retry" case.
- **Fixed: analytics kept sending the same frozen snapshot after collection was switched off.** Stopping the traffic collector left its last readings in memory, and nothing that reads them checks their age - so the router carried on posting identical per-device figures to your analytics service on every cycle, indefinitely, while the page reported success. Prometheus users had the same problem in reverse: those readings carry no timestamps of their own, so a frozen file gets stamped on collection and looks live. The readings are now removed when collection stops, and the metrics endpoint refuses a snapshot older than the collector's own update interval — and the collector keeps the file marked fresh during a deliberate speed-test back-off, so a busy connection is never mistaken for a dead collector.
- **Fixed: inbound connections showed up on the WAN graph but against no device.** Anything opened *from* the internet - a port forward or a UPnP mapping, so a NAS, media server or game console - was counted in the totals and then discarded before it could be attributed, because the code only recognised a device as the side that *started* the connection. You saw a busy line with nothing to blame, and IPv6 disagreed with IPv4 on the same page, since the IPv6 path already handled this. They now agree.
- **Fixed: the traffic graph stuttered every five minutes.** All four history ranges were rewritten together on a five-minute timer - about 212,000 write operations inside a loop meant to finish in a tenth of a second - so the live graph paused long enough to lose several readings, every five minutes, in order to rebuild ranges nobody had open. The 5-minute range is still written every time; the hour, day and month ranges now take turns, each refreshed at least every fifteen minutes, which is well inside a single step of their own scale.

- **Fixed: a firewall change you never confirmed could survive the reboot meant to undo it.** The firewall asks you to confirm a change, and rolls it back on its own if you cannot - which is what protects you from locking yourself out with your own rule. That safety net had a hole. The pending change is meant to stay in memory until you confirm it, but the router's setting store cannot save one setting at a time: any *unrelated* save elsewhere in the interface - applying a setting on another page, a Gatekeeper action, a storage or analytics save, even an automatic one from a guest pass expiring with nobody at the keyboard - writes *everything* currently in memory, the unconfirmed rule included. The countdown and the marker that tracks it both live in memory that a reboot clears, so after a restart nothing knew a confirmation was ever pending, and the router applied the rule as though you had approved it. It now starts from the last set of rules you actually confirmed.
- **Changed: Warden's "Outbound only" option has been removed, because it never did anything different.** It produced exactly the same rules as "Both directions" - the inbound filtering was always applied regardless. Anyone who chose it to avoid inbound filtering was not getting that, and the status card confirmed the wrong belief. **Nothing about what is filtered changes**; the option that was never achievable is gone, and a saved setting now reads as "Both directions", which is what it has always done.
- **Reverted (deferred to a hardware-test session): QoS priorities are still ranked the old way.** The classes on the QoS page are listed most-important first, and on this hardware a higher rank number wins — but the router was passing each class's slot number as its rank, so the top class got rank 1 (nearly the lowest) and the catch-all got rank 5 and beat it. That inversion is real (the router's own queue tool documents the direction and the live queues read back inverted). The attempted correction, however, does **not** work: the same tool refuses to renumber the queues in place (“priority already in use”), so it fails on the first queue and leaves the old ranks. A correct fix has to clear all the queues first and cannot be validated without the hardware, so this release **reverts to the existing (inverted-but-stable) behaviour** rather than ship an unproven QoS change. Tracked in the Backlog for a metal-test session.
- **Security: closed a way an administrator's saved firewall object could run a command as root.** A firewall address-object is referenced by name; that name was built into an internal set name and passed to the system unquoted, so a name containing a semicolon and a command would run that command with full privileges when the rules were applied — and, because the rules are re-applied on every boot, it persisted. Object names are now restricted to letters, digits and underscores at the single point they are used, and a rule that references anything else is dropped and logged. (Requires an administrator session to reach; it is closed regardless.)
- **Security: Warden could be tricked into running a planted script as root on a router where Warden was never enabled.** A helper script was executed on nothing more than "does this file exist", from a directory that does not exist until Warden is first turned on — leaving a window for a lesser-privileged process to create that directory and plant the script. The router now runs it only when Warden is enabled and only when the file is genuinely a root-owned, owner-only file.
- **Security: several internal working files were being created world-writable, and two web endpoints could be triggered from another site.** The traffic collector, the analytics exporter and the health watchdog created files anyone on the router could rewrite (including one holding your analytics service's token); those are now owner-only. Two heavy read-only pages that spawn helper programs per request (device status, QoS statistics) now require the same anti-forgery token every other page does. The metrics token is compared in constant time.
- **Security: SNMP-over-WAN no longer also opens SNMP to your guest and IoT networks.** The rule that exposes SNMP on the internet side carried no interface restriction, so turning it on quietly exposed it to every separated network too. It is now pinned to the WAN interface.
- **Security: two DHCP-reservation paths could inject router configuration through a device name field.** A reservation's MAC and hostname were written into the DNS service's configuration without checking, so a newline in the value could add arbitrary directives run as root. Both paths now validate the address and name the way the main reservation path already did. (Administrator-reachable only.)
- **Security: UPnP no longer lets a device hijack the router's own VPN or file-server ports.** When the router runs a PPTP VPN or an internet-facing FTP server, UPnP now refuses a device's request to map those exact external ports to itself.
- **Security: blocking an IP now cuts its live connection immediately.** Warden stopped *new* connections to a banned address, but an already-open one kept flowing until it timed out (an anti-lockout rule lets established traffic through). A manually banned single host now has its live connections severed at once.
- **Security: a flood of oversized requests can no longer hang the web interface.** A request could claim a body of up to two billion bytes and the server would try to read every one before rejecting it, pinning the CPU and freezing the GUI for everyone. Unauthenticated requests are now capped; genuine large uploads (firmware, settings restore, certificates) are unaffected. A separate off-by-one that could read past a request-path buffer was also fixed.
- **Security: the second factor that arms the read-only advisor can no longer be reset from an ordinary settings save.** Six internal keys (the arming code's salt and hash, its lockout counters, and the USB-key enrolment) sat in the general settings table, so an admin-session request to the generic save endpoint could overwrite them. They are now written only by the arming screen itself.
- **Security: the firmware update check no longer trusts the published manifest blindly.** Every field it reads (the download URL, version, checksum, size) is validated before it is stored or shown, and the firmware page renders them safely, so a tampered or spoofed manifest cannot run script in your browser.
- **Security: ejecting a USB disk now requires the anti-forgery token.** The “safely remove disk” action could be triggered from another website you were viewing, unmounting your drives and bouncing the file/media services. It now carries the same token every other action does.
- **Security: SNMP now answers only on your main LAN address, not on every network the router runs.** (Note: if you monitor SNMP from a guest or IoT VLAN, it will no longer respond there.)
- **Security: a firewall rule with an over-long field is dropped instead of silently widening.** A zone or object name longer than its internal limit used to be truncated to nothing and read as “applies to everything”; such a rule is now rejected and logged rather than applied more broadly than written. (Reachable only by hand-editing the stored rules.)
- **Security: the first-boot password screen is protected against a cross-site request.** While the password is still the factory default the change screen has no credential gate (by design, so you can set the first one); it now requires the anti-forgery token in exactly that window, so another website cannot set your admin password before you do. Password changes after setup are unchanged.
- **Hardening: smaller items** — the analytics history log is opened without following a symlink, the advisor daemon reclaims a stale diagnostic lock on start-up, and the export screen caps the length of its free-text fields.


- **Internal: the routine that makes text safe to display now exists once instead of eight times.** Every Reaper page has to neutralise characters that would otherwise be read as page markup when it shows you a device name, an SSID or a log line. Each page carried its own copy of that routine, and the copies had drifted: four of them printed the word "null" where a value was simply absent, and one encoded characters differently from the rest. Nothing here was exploitable - every copy handled the same characters - but there is now one implementation for all pages, which is both one thing to maintain and one thing to review rather than eight. You may notice blank cells where a stray "null" used to appear.
---

## v2.4.9 — A PPPoE connection set to 1500 now keeps the size you asked for
*Cut from RT-BE96U — 462 patches, replay-verified. All four sibling models are ported and take this rung from the patch series; the overlays were regenerated and passed the identity gate, which is expected here because the rung also carries v2.4.8's menu work and that touches per-model files. Built on RT-BE96U as a compile check. Nothing is published; images come from the clean-room CI build. One field report, and two further defects found underneath it.*

- **Fixed: a PPPoE connection set to a 1500-byte MTU accepted the setting and quietly ran at 1492 instead.** Reported as a full-size ping test failing — `ping -f -l 1472`, which is precisely a 1500-byte packet that is not allowed to be split up on the way. PPPoE spends 8 bytes of every frame on its own headers, so the ordinary ceiling is 1492; a long-standing extension (RFC 4638, usually called *baby jumbo*) asks your provider to carry 8 bytes more per frame so the connection can run a clean 1500. Reaper is the only build in this lineage that offers that setting at all — upstream caps the box at 1492 — and it was being accepted and then thrown away. **The cause was not in the PPPoE code.** Running at 1500 works by widening the physical WAN port to 1508 first, and the firmware did that correctly — but it widened the port without *recording* the new width anywhere. The recorded width is what gets re-applied every time anything touches that port afterwards, and for PPPoE the router asks your provider for an address on that same port moments later, which touches it. So the port snapped back to its old width before the PPPoE session was negotiated at all, the negotiation found no room for the extra 8 bytes, and it settled for 1492 without a word — then did the same again at every address renewal. The width is now recorded when it is set, so it survives; and it is cleared again if that connection changes type or the MTU drops back down, so a stale 1508 can never leak into a connection that should not have one. **Whether 1500 is actually available still depends on your provider supporting the extension** — that part is not ours to fix, but you will now get what you asked for wherever it is supported, and the log will tell you plainly when it is not. **This is not the LAN "Jumbo Frame" setting**, which is a separate feature and has no bearing on a test like this.
- **Changed: the PPPoE MTU and MRU boxes now move together.** They are the outgoing and incoming halves of one negotiation, and the extension is only *requested* when **both** are above 1492 — the router asks for the smaller of the two. Setting one to 1500 and leaving the other at its 1492 default was therefore a silent no-op, which is an easy mistake to make on a page that shows two independent boxes with nothing to say they are a pair. Raising either one now raises the other to match — as you type, when you save, and on both variants of the WAN page. Anything at or below 1492 is left exactly as you entered it and the defaults are unchanged, so this remains something you opt into and nobody who has not gone looking for it sees any difference.
- **New: the log now records the size a PPPoE connection actually settled on.** When the link comes up it writes the MTU it got, and when you asked for more than 1492 and did not get it, it says so in as many words — that is your provider declining the extension, not the router ignoring you. That fallback used to be completely silent, which is the single reason the original report was hard to place: there was no way to separate "the router discarded my setting" from "my provider does not offer this" without capturing packets.
- **Fixed: on a router with two internet connections configured, the second one's MTU setting was never applied.** A loop meant to check each connection in turn was asking about the first one every time, because of a variable used before it had been given a value — the compiler settled it to zero, so every lookup answered for connection one no matter which was asked about. Found while tracing the fault above. It has been there for as long as the code has, and it can only show on a dual-WAN setup.

---

## v2.4.8 — The menu lists your addons everywhere, the graphs fill the right way round again, and you can choose when the router looks for updates
*Cut as part of the v2.4.9 series (patches 0455–0460) and taken by all four sibling models; built on RT-BE96U in both variants as a test image. Nothing is published. Five changes: two field reports, two owner requests, and one regression from v2.4.6.*

- **Fixed: your installed addons were listed one by one in the menu on the dashboard, and collapsed into a single "Addons" entry everywhere else.** Reported plainly: the dashboard shows ntpMerlin, spdMerlin, scMerlin and the rest as their own entries; open any other page and they are gone, replaced by one link. Both menus were built from the same file, but by different code. Addons register themselves as *tabs* underneath a single parent entry, which is the right shape for every other section of the menu and the wrong one for this section — so the side menu, which draws one entry per section, drew one entry for all of them. The dashboard is the only page that builds its own menu, and it had already been taught to open that section out. The two now agree, and the addon entries look and behave identically wherever you are. Because the file the entries come from belongs to third-party software, nothing in it is trusted: names are escaped rather than rendered as written, anything that is not a plain page on the router itself opens in a new tab instead of being drawn inside the interface, and a router with no addons installed sees no change at all — not even an empty heading.
- **Fixed: the About mark at the foot of the menu could sit below the bottom of the window once you had a few addons installed.** It was pinned to the bottom of the *menu*, which is the correct place for it and is not the same thing as the bottom of the *screen*: the menu has no scrollbar of its own by design — it grows with the page and scrolls with it, which is what keeps a single scrollbar on the right rather than two — so a long enough menu carried the mark past the fold, still at the bottom of a list you had to scroll to the end of to see. Listing addons individually, in the change above, made a list that grows by one row per addon rather than one row in total, which made this materially worse on exactly the routers most likely to notice. The mark now stays put at the foot of the window while the menu scrolls beneath it, and settles back into its natural position at the true end of the list. On a menu that already fits the window, nothing changes: it renders precisely as it did before.
- **Fixed: the temperature graph and the QoS diagnostics trends filled from the right instead of from the left.** Reported as "loading right to left". The axis was never inverted — newest on the right, oldest on the left, correctly, in both. What was wrong was the direction the trace *grew* while it was still filling up. v2.4.5 and v2.4.6 changed these graphs to place each reading by the time it arrived rather than by its position in a list, which is what made them flow smoothly; but placing by time anchors the window to *now* at the right-hand edge, so the very first reading of a run was drawn at the right edge and the trace crept leftward as history accumulated. The code it replaced started at the left and grew rightward, purely because a half-filled list simply had fewer entries. Once the window was full both looked the same — but the first minute, which is all anyone watching a fresh page ever sees, looked backwards. Both graphs now stretch across only as much history as they actually hold, so the oldest reading sits at the left edge and the newest advances rightward, arriving at the right-hand edge exactly as the window fills; from that moment they behave as they did in v2.4.6. The vertical scaling and its deliberate delay before shrinking are untouched, so the smoothness gained in v2.4.6 is kept.
- **Changed: on Tools → Other Settings, the explanations for the three Reaper settings now sit behind a "?" beside the setting's name.** Each of them printed its full explanation as a line of text next to the control, so a one-word dropdown sat beside a sentence — and the stock settings on the same page already put their help behind a marker you click, so the page contradicted itself halfway down. Clicking the "?" opens the same text in a panel underneath the control. The wording has not changed; only where it appears. It works with a keyboard as well as a mouse, and it deliberately does not use the stock help mechanism, which stores its text in a numbered list in a shared file — every entry added there is a collision waiting for the next upstream merge, and this needed no new text at all.
- **New: you can choose which hour of the night the router checks for a new firmware version,** on the Firmware page, appearing when the scheduled check is switched on and saved by the same button. Before this there was nothing to choose: the check has always fired at a time picked at random between 2 am and 6 am, redrawn on every restart, with no setting behind it and nothing on screen to tell you when it would happen. **The minute within your chosen hour stays random, and that is deliberate.** The check fetches a file we host, so a time everybody could name to the minute would have every router that installed the default arriving together in the same few seconds. Choosing the hour is what the request is actually about — check overnight, not in the middle of my working day — while the minute inside it is noise to you and load-spreading to us. Leaving it on **Automatic** keeps exactly the old behaviour, and a value that makes no sense falls back to automatic rather than stopping the check from running at all.

---

## v2.4.7 — The save-fix switch says what it is, and the diagnostic no longer disappears when you enable pinholes
*A small rung: two corrections to things v2.4.6 left half-finished. Cut from RT-BE96U; the four sibling models are ported and take this rung from the patch series, and it reached users folded into the next published cut.*

- **Changed: the switch on Tools → Other Settings for the "settings will not save" fix now says what it is, and says that it is already on.** It read *"nvram netlink workaround"* — accurate about the symptom, but it never named the thing it switches, so anyone looking for the socket bind shim could stare straight at it without recognising it. It now reads **"Socket bind shim (nvram netlink)"**, and the description states that it is **on by default**, which was the other half of the question and was not answered anywhere on the page. Nothing about the behaviour changed: the switch has existed since the previous rung and has been on by default since the day it was added. This is purely about being able to find it and know where it stands — a setting you cannot identify is, in practice, a setting you do not have.
- **Fixed: switching on IPv6 pinholes silently switched off the UPnP diagnostic logging.** The router records which version of its gateway description it handed to each device that asked, along with what that device calls itself — the single most useful line for working out why a games console will not open its ports. There are two UPnP programs, and the router runs one or the other depending on whether IPv6 pinholes are enabled; the logging had only ever been added to one of them. So enabling pinholes moved you to the program without it. That was exactly backwards: the pinhole program is the one that describes itself in the newer way that consoles misread, so it is the configuration most likely to need diagnosing and the one that could not be. Both programs now log identically. No behaviour changes — this is a diagnostic gaining a blind spot it should never have had.

---

## v2.4.6 — Consoles can use UPnP again, mesh nodes stop looping, and an About page that can prove what it claims
*Cut from RT-BE96U; the four sibling models are ported and take this rung from the patch series, and it reached users folded into the next published cut. Images come from the clean-room CI build.*

- **Fixed: a games console could fail to start networking whenever UPnP was switched on.** Reported repeatedly against Call of Duty, and it survived every restart-UPnP-and-clear-the-leases suggestion — because the console was never getting as far as asking for a port. Two separate causes, both fixed. **First, the router advertised a service it does not have.** It answered discovery requests for the old dial-up-era "PPP connection" service, which it has never implemented, so a console that asked for that one first was told "yes, over here", followed the pointer, found nothing it recognised, and gave up before requesting a single port forward. A dead end during introductions, not a refusal — which is exactly why it looked so unlike a port-forwarding problem. **Second, the router went back to introducing itself as the older, more widely understood kind of gateway.** A newer description had been adopted to gain two conveniences, chiefly "this port is taken, give me any free one"; but that same description is misread by real consoles, and the fix for *that* had already been to describe ourselves the old way to everyone — which is what withdraws the two conveniences in the first place. So the build was paying the whole price and keeping the whole risk. The two are now consistent: the router says one thing about itself everywhere. **IPv6 pinholes are unaffected** and still switch the router to the newer description when you turn them on, because they can only exist there. The separate "advertise the newer gateway description" setting is gone — with this change there is nothing for it to select, and a setting that cannot take effect is worse than no setting at all.
- **Fixed: flashing a mesh node left its web page blank, with the address bar cycling and no way to reach the login screen.** An AiMesh node deliberately restricts its own web interface to a short list of pages — that part is ASUS's design and is correct, since a node is configured from the main router. Reaper's theming redirects each page to its own interface, and the node's interface is not on that list, so the node bounced the redirect straight back to the page it came from, which redirected again. Neither side was wrong on its own; together they had no exit, and because the redirect runs before the page draws, the result was a blank window rather than anything that looked like an error. The node's own firmware-update page was caught in the same loop, so a node in that state could not be recovered through its own interface either. Reaper's theming now stands aside entirely on a node, which is what a node is meant to show. **This is not the first-boot loop fixed in v2.2.0** — different cause, and this one only ever affected mesh nodes.
- **New: three settings that previously existed only as hidden values now have proper controls,** on the Tools → Other Settings page. The **workaround for a Broadcom defect that can leave settings unable to save until the router is restarted** — now **on by default**, where before it had to be switched on by hand and almost nobody knew it existed. The **theme switch**, for anyone who wants the stock interface back without reflashing. And the **schedule for Warden's threat-feed refresh**.
- **Fixed: that Warden refresh schedule could be saved and would never actually take effect** — the page was restarting three services, none of which were Warden or the scheduler, so the setting looked accepted and quietly did nothing until the next reboot.
- **Fixed: saving anything on that page logged you out.** It restarted the web server every time, including for a save that changed only a connection timeout. Now only the settings that need a restart ask for one.
- **Removed: a "Disable Asusnat tunnel" switch that could not do anything.** The daemon it offered to disable is not compiled into this firmware and no such program exists anywhere in the image, so the control was an offer to turn off something that was never on. The neighbouring "Redirect webui access" option was checked at the same time and **deliberately kept** — it is a working, router-local convenience, not telemetry.
- **Fixed: the QoS diagnostics and system-information graphs moved in visible steps instead of flowing,** the same defect the Traffic Analyzer graphs shed in v2.4.5 and for the same reason: each point was placed by its position in the list rather than by when it arrived, so every reading shoved the whole trace sideways in one jump. The temperature graph was the worst in the build, moving by about a twentieth of its width every three seconds. Both now place readings by time and redraw continuously, so a late reading glides instead of stuttering, and the drops graph no longer rescales vertically the instant a peak scrolls off the edge.
- **Changed: the firmware flashing screen no longer shows internal polling detail, and no longer offers a Close button while the router is being written.** The progress overlay had been displaying the literal name of an internal function and a poll counter — debug output that reached the screen by accident. More importantly, the Close button was appearing on a timer *during the flash itself*, where dismissing it cannot stop anything and simply hands you a normal-looking page over a router that is rewriting its own storage. It still appears immediately if anything actually goes wrong, and still appears during download and upload.
- **Improved: the diagnostic report now covers the firewall and the dataplane accelerator, and it checks its own redaction before you send it.** A connectivity report could not be answered from a bundle at all, because the collector captured neither, so the commands that separate "Warden blocked it" from "the accelerator wedged" from "the problem is upstream" could only be run by hand, live, during the outage. It now captures Warden's counters and list sizes, the accelerator's status, bounded connectivity probes, and the watchdog's state. Separately, **e-mail addresses were not being redacted** — the redaction only looked at settings whose *name* implied sensitivity, so an address appearing in a log line or an addon's output went through untouched. That is fixed, and the finished report is now re-scanned for anything that still looks like a public address, a hardware address or an e-mail, and marked either clean or "review before sharing". Counts only — printing what it found would put the leak into the file being audited.
- **New: an About page, reached from a small scythe mark at the bottom of the menu.** It carries the credits this project owes — RMerlin, whose Asuswrt-Merlin every line of Reaper is patched on top of, and the testers and bug reporters who have shaped more releases than they probably realise — along with the project links, the licence position, and a way to contribute for anyone who wants to. It opens from the same place on every page and is not a menu entry, so it costs nothing to anyone who is not looking for it.
- **The page states its own provenance, and the build fills it in.** Above everything else it shows the number of patches applied, the exact upstream commit they were applied to, and the date the image was built — followed by the three commands that rebuild that image from scratch. Most router firmware asks to be trusted; this one can be checked, and the page hands you what you need to check it. **Those figures are written by the build itself**, not typed into the page, so they describe the image you are actually running rather than whatever was true when somebody last edited the file.

---

## v2.4.5 — Smooth live graphs, an update notice that stops pushing the dashboard off screen, and your addons in the dashboard menu
*Six field reports and one thing found while fixing them. Cut from RT-BE96U; the four sibling models are ported and take this rung from the patch series. Images come from the clean-room CI build.*

- **Fixed: the Traffic Analyzer's live graphs moved in visible steps rather than flowing.** The cause was not the update rate, which is why turning it up would never have helped. Each point was placed by its *position in the list* rather than by *when it arrived*, so every new reading shoved the whole trace sideways by exactly one slot — a jump of just under 1% of the graph width, once per poll and never in between. Even polling as fast as the router can answer, the graph would still only exist at ten positions a second. The graphs are now drawn on the display's own refresh, with each reading placed by the time it arrived, so how often the data comes in and how often the picture is drawn are no longer the same thing — and an update arriving slightly late becomes a smooth glide instead of a stutter. The vertical scale was a second, independent source of jumpiness: it was recalculated from scratch every poll, so the instant a peak scrolled off the left edge, every point on screen moved. It now steps between sensible round values and waits before shrinking. Returning from a history window no longer draws a long ramp across the gap that never happened.
- **Fixed: on some screens the dashboard ran off the right edge and cut off the Logout button — and on smaller windows the "new firmware" notice vanished entirely.** Both came from the same place: the row of small status pills across the top of the dashboard cannot wrap, so its full width set a floor for the whole page. Adding the firmware-update badge to that row pushed the page wider than the window on screens in a particular band — a 1920 monitor at 110% scaling lands squarely in it. Below that band the outcome was worse and much harder to notice: the dashboard's own rule for dropping pills on narrow windows counted the update badge as a pill, so **the notice that a new version was available quietly disappeared on any window narrower than about 1700 pixels**. The page can now shrink properly, so the pill row clips as it was always meant to, and the firmware notice has moved out of it into a full-width banner at the top of the dashboard — where it wraps instead of pushing, and is visible at every window size.
- **New: installed addons now appear in the dashboard's menu.** If you run amtm, Diversion, scMerlin or similar, their entries showed up on every page except the one you land on. Every other page is drawn inside the app frame, which builds its menu from the same file addons add themselves to; the dashboard is the one page with its own menu, and that menu was fixed at build time. It now reads the same file the rest of the interface does. Because that file belongs to third-party software, everything it offers is treated as untrusted: only plain links to pages on the router itself are accepted, anything else is dropped rather than cleaned up, and nothing from the file is ever executed. If it cannot be read or makes no sense, the menu stays exactly as it ships.
- **Fixed: Warden's outbound blocks could not be told apart from inbound ones in the system log.** Both directions ended at the same place, so every entry carried the same label and there was no way to answer "is it blocking what my devices are *reaching*?" from the log. Outbound blocks now have their own label, their own counter, and are reported separately rather than folded into the inbound total.
- **Fixed: Warden's breakdown of what it blocked was crammed into a card too narrow to hold it.** The figures that let you reconcile the big "blocked hits" total — countries, threat feeds, manual blocks — were tucked under that number in a box about 150 pixels wide, where they wrapped across three lines and broke mid-way through a separator. They now sit on one line directly above the country table they explain, styled as readings rather than prose so they are not mistaken for the paragraph above them. **Those four labels were also still in English in all 24 non-English languages** — unnoticed as small grey text, obvious once given a line of their own. They are now translated.
- **Fixed: a speed test could give up partway through, and the more tests you ran without reloading the page, the sooner it happened.** The page tolerates a number of error lines from the speed-test program before it declares a run failed. That tolerance was only ever reset when a run *finished* — never when one *started* — so every test in a session inherited whatever the earlier ones had used up, and after enough tests a run began with none left and gave up on the first error line it saw. Reloading the page cleared it, which is what made it look random rather than progressive. **This is a narrower fix than it sounds, and it is worth being plain about the limits:** it does not change *why* the speed-test program reports errors, and it is not what fixed the page freezing mid-test — that was the earlier change from synchronous to asynchronous polling. **Deliberately not fixed here:** that same tolerance is consumed once per *poll*, not once per error. The page re-reads the program's output every 200 ms and re-examines the same entry, so a single error sitting at the end of a stalled output burns the allowance at five per second and exhausts a nominal fifty in about ten seconds. That is the more likely explanation for a test that dies mid-run on the *first* attempt in a session, and it is a real change to how the run is bounded rather than a counter reset, so it is not being slipped into a release that is already cut.
- **Fixed: a handful of buttons and menu options were stuck in English regardless of your language setting.** The Drop/Accept/Both options on the firewall's logging selectors, the QoS diagnostics page title, and two buttons in the top bar were written as plain text rather than as translatable entries.

---

## v2.4.4 — hot fix: IPv6 traffic is now counted per device in the Traffic Analyzer
*A field report on an RT-BE88U: the WAN line showed 978 Mb/s while the device actually pulling that download showed 521 kb/s. The totals were right; the device list was not.*

**The Traffic Analyzer counted IPv4 only, per device.** The collector reads the kernel's connection-tracking table to work out which device each byte belongs to, and it skipped every IPv6 connection outright. Those bytes still reached the WAN figure and the per-network figures — which is why the totals always looked correct — but they were credited to no device at all. On a router handing out IPv6, that is most of a modern client's traffic: an iPhone downloading from a service that prefers IPv6 could show a few hundred kb/s against a saturated internet connection. The reporter's own reading of it was exactly right — the total was correct, the device listing was not.

**Why IPv6 needed new work rather than a one-line change.** For IPv4 the router finds the device by looking the connection's local address up in its ARP table. IPv6 has no equivalent file, and because IPv6 is not translated the way IPv4 is, either end of a connection may be the local device — a subnet test cannot tell them apart. The collector now asks the kernel directly for its IPv6 neighbour table and checks both ends against it, keeping only neighbours that sit behind one of the router's own bridges: a neighbour reached over the internet connection is your ISP's router, not a device of yours, and giving it a row would be wrong. Devices are matched on their **hardware address**, the same key the IPv4 side uses, so a device using both IPv4 and IPv6 appears as **one row** rather than two. The router's own IPv6 traffic goes to the "Router" row. Per-network figures pick IPv6 up as well, so the per-bridge numbers now reconcile with the WAN line too.

A device with no IPv4 traffic at all will show a blank address until the network map names it — the row counts correctly regardless, because it is keyed on the hardware address.

**Two related corrections in the same release:**

- **The "By QoS class" chart now says "Upload only".** The hardware QoS engine shapes the upload direction only, so that chart can never show a streaming device's download — a genuine and reasonable source of confusion, since several devices streaming video will barely register. The caveat existed but was buried at the end of a FAQ answer; it is now a badge on the chart itself, with the reason on hover.
- **The Analyzer's FAQ answer about where the numbers come from was wrong on two counts.** It still described the accelerator-table source that v2.3.3 replaced with connection tracking, and it told users IPv6 was "not yet split per-device" — now the opposite of what the router does. Rewritten. The non-English translations of the old text were discarded rather than left saying the reverse of the truth, so that answer reads in English in the other 24 languages until it is retranslated.

*Built on RT-BE96U, both variants. The four sibling models are ported and are for CI.*

---

## v2.4.3 — the v2.4.2 work, audited before it went anywhere
*This release carries everything in the v2.4.2 section below, which published no images, plus the remediation of a security audit run against it. Nothing here is a fix to code any user has ever installed.*

Before publishing the v2.4.2 rung, everything it added was audited: the shell scripts the router generates and runs as root, the new lines spliced into the DNS service's configuration, the JSON the web interface parses, the new pages, and the traffic daemon's output. That audit found six defects, all of them in code v2.4.2 introduced, and all six are fixed here. It also came back clean on the things that would have mattered most — no way found to inject a command into the generated scripts or a directive into the DNS configuration, no cross-site scripting in the new pages, no new listening service, and the cross-site request protections correct on every control that changes settings.

Three of the six could have been felt by someone running v2.4.2:

- **The web interface could be crashed by a malformed mesh-client file.** The code that decides whether a device is wired reads a file the mesh service writes, and checked the shape of that file at two of its three levels. A file that was valid but the wrong shape at the top would have crashed the web server — which runs with full privileges — rather than being rejected. Reaching it requires the ability to write into the router's temporary directory first, which nothing on a default system grants; it is a latent flaw rather than a live one, and it is now checked at both the entry point and the caller.
- **A website-name block rule with many names could have stopped DNS and DHCP for the whole network.** The new feature that turns a list of website names into a live block list writes a line into the DNS service's configuration, and the code reading that line back used a smaller buffer than the code writing it. A long enough list would have been cut in half — leaving either a rule that silently never matched, or a broken directive that makes the DNS service refuse to start, which on this router takes DHCP with it. Both ends are fixed: the writer now measures the line and says in the log if it had to leave names out, and the reader refuses a partial line outright rather than passing on half of one.
- **Warden's new block breakdown could read as zero with two browser tabs open.** The statistics are gathered by a script the web interface runs every thirty seconds, and it used one fixed working file, so two tabs — or two people signed in — overwrote each other's work and banked zeros. That is exactly the "the numbers don't add up" confusion the breakdown was added to solve. Each run now uses its own working file.

The other three are smaller: a limit on the number of block objects was applied in one place and not the matching one, so past that limit the router asked the DNS service to fill lists it had never created; the DNS configuration fragment was the one file the firewall engine wrote without setting its permissions, so it landed readable and writable by anyone; and two networks sharing one bridge (the guest IoT network sits on the main bridge) made the traffic graph label the main network with the guest network's name.

Two further hardening changes were taken at the same time. The most interesting one is not a leak but a silent-failure mode: the router-self filter exempts your DNS servers automatically, and it read those addresses straight out of the resolver file. An address written there with a prefix — `0.0.0.0/0` — is *accepted* by the firewall as "allow everything", at the top of the chain, which would have quietly turned the entire self-filter off while every status indicator continued to report it as on. Those values are now checked before use.

**Deliberately not fixed here:** the router's temporary directory is writable by every account with no restriction on deleting other accounts' files, which is what makes the first defect above reachable at all. That is stock ASUS/Merlin behaviour, it affects every part of the system including the closed-source components, and changing it is not something to do in a release whose purpose is to fix six specific things. It is recorded, with two candidate approaches, and gets its own release and its own round of hardware testing.

---

## v2.4.2 — Warden's outbound direction actually blocks, the firewall pages explain themselves, and two field reports about numbers that did not add up
*Built on RT-BE96U (MCP), 20/20 on the staged-image gate, and **run on hardware**. Everything below is additionally verified by construction (generated scripts parsed, emitters compiled against stubs, ipset commands run against a real ipset, page helpers executed in a browser engine). The four sibling models are ported and take this rung from the patch series.*

- **Fixed: Warden's "outbound" and "both" directions were blocking nothing.** If you had told Warden to stop devices *reaching* flagged addresses, it did not — while inbound blocking of the very same addresses worked perfectly, which is what made this so hard to believe. The whitelist was checked before the outbound rules, and every outgoing connection has one of your own devices as its source, so **any whitelist entry covering that device skipped the outbound checks entirely** — including the "whitelist your own network" entry that this feature's own lockout guidance tells you to keep. The destination checks now run first, in a chain of their own. Two things fall out of that: a whitelisted **remote** address is still exempt in both directions, but a whitelisted **local** device no longer gets a free pass to a flagged destination — that pass was the bug — and the destination side gained the loopback/LAN/own-address exemptions it never had, which were the other half of the 2026-07-29 lockout waiting to happen on the way out.
- **New: Warden can filter what the router itself sends (off by default).** A compromised router is exactly the case where a threat feed earns its keep, and until now Warden only ever inspected traffic passing *through* the box, never traffic it originated. The new switch is deliberately opt-in and carries its caveats on the page rather than in a manual, because the trade is real: **it cannot lock you out** — the web interface and SSH stay reachable from your network, so you can always switch it back off — but it *can* stop the router reaching things it needs, and a broad country block makes that easy to do by accident. Your DNS resolvers and time servers are exempted automatically, since a blocked resolver or a stopped clock would present as a whole-network outage rather than a router-only one. Be clear-eyed about the ceiling, too: malware with full control of the router can remove these rules, so this is a speed bump and — mainly — a **detection signal**. Blocks here are always written to the system log, whether or not general Warden logging is on, and the health watchdog reports them so a router that has quietly lost its own internet access says so instead of being discovered weeks later.
- **Fixed: Warden showed a large "total blocked" beside a country table that was empty or nowhere near it.** Not a counting error — a missing explanation. The total counts *every* block: manual bans, threat feeds and countries. The country table only ever counted the country rules. And because the feed rules are checked before the country rules — both simply drop the packet, so this only decides which counter moves — the big feeds absorb most of the hits and the country counters barely move. That is why it looked broken **sometimes**: it depends entirely on how much your feeds and your chosen countries overlap. The total now shows its own breakdown — countries, threat feeds, manual blocks — so the numbers add up. Anything a store written before this change cannot account for is shown as "unclassified" rather than being quietly folded into one of the named figures.
- **New: every tab of the firewall page explains itself.** Eleven tabs of object models, zones, egress defaults and forwards is a lot to meet cold. Each tab now opens with a plain description of what it is for, how it is best used, and a worked example — a real rule you could type in, not a placeholder — and carries a **?** button linking to the matching section of a new [firewall guide](FIREWALL-GUIDE.md). The guide covers the things only the code knew: that rate-limited rules are *skipped* rather than silently unlimited when the kernel module is missing, that MAC-address objects only work as a source, that port forwards bypass your zone policy by design, and that the URL and Keyword filters cannot see encrypted sites — with what to use instead.
- **Website-name (FQDN) objects now fill themselves from the router's own DNS.** The previous release deferred this on the grounds that this router's DNS service is compiled without the necessary support. **That was wrong** — it has had it all along; the check that said otherwise had been run against a stock binary from a different model, of a different processor architecture. No rebuild of anything was needed. The router now hands matching answers straight into the object as it resolves them, so a name behind a large rotating content network is tracked as it rotates instead of lagging a ten-minute timer. **The timer stays**, because this only sees lookups the router itself answers: a device using its own DNS server, or encrypted DNS, is invisible to it — as is any network where another machine on the LAN does the resolving. Entries now expire after an hour so a rotating pool cannot grow the list without bound.
- **Fixed: the Traffic Analyzer's per-network view named bridges, which nobody configures.** It showed `br54`, `br55`, `br56` — internal names that do not match the VLAN numbers you actually set up, and on the reporting router differed from them by two. Each network is now labelled with its name and VLAN alongside the bridge, so `br54` reads as `Guests (VLAN 52, br54)`. Renaming a network in the GUI relabels the chart with no loss of history. *(The bridge remains the stored identity behind the scenes — relabelling that would have orphaned every saved history series.)*
- **Fixed: Wi-Fi devices connected through an AiMesh node were listed as Wired.** The router classifies a device by which of its own radios saw it, or failing that by the port its traffic arrives on — and for a device on a mesh node, the answer to both is the cable or backhaul link to that node. It now consults the mesh's own client list, so a device on a node is reported as Wi-Fi, on the band it is really using. *(A wireless backhaul had the same fault wearing a disguise: the device was labelled Wi-Fi, but on the backhaul's band rather than its own.)* Deliberately narrow: it only corrects devices the router's own radios did not see, so a directly-connected client's first-hand information is never overridden, and a device that has since moved onto a cable is reported as wired.

## v2.4.1 — A firewall of Reaper's own, UPnP that consoles can talk to again, and mesh nodes you can update from one page
*This release folds in the v2.3.8, v2.3.9 and v2.4.0 source rungs. None of those published images — the firewall work spanned all three, and shipping a half-built rules engine was not worth doing.*

- **Fixed: UPnP stopped consoles connecting to games — a PS5 could not reach Call of Duty at all, with IPv6 pinholes on or off.** Two separate faults were doing this, and both are fixed here.
  - **The router was describing itself in a dialect many clients do not speak.** When a console asks the router "what are you and what can you do", the answer can be written to either the 2001 revision of the standard (IGD:1) or the newer one (IGD:2). v2.3.5 moved every build to IGD:2 — and while *discovery* stays backward-compatible, the description fetched immediately afterwards does not. A PS5 reading an IGD:2 description recognised none of the services in it, never got a control address, and so could not create a port mapping at all. This is well-known enough that the code already force-downgrades the description for Microsoft clients for exactly this reason; the console simply is not covered by that exception. The description is now IGD:1 again for everyone. **Nothing is lost in practice:** the router still *implements* the newer actions, it just no longer advertises the two extras (ask-for-any-free-port, and list-all-mappings) that broke the clients. If you want IGD:2 back, `nvram set upnp_igd2_desc=1`. *Upstream engineers, consulted while this was being traced, independently reached the same conclusion: stick with V1 unless you need IPv6 pinholes.*
  - **And turning on IPv6 pinholes now switches the newer description back on by itself.** The first fix, on its own, introduced a second silent no-op: the IGD:1 description omits the IPv6 firewall service entirely, so switching pinholes on gave you a daemon that supported them and a description that hid them. Enabling pinholes is an explicit request for a service that only exists in IGD:2, so it now implies that description. Pinholes off — the default — still gives you IGD:1 and the console fix.
  - **The router now records which description each device was served, and what that device called itself.** UPnP never logged this, which is why the report above took a build to diagnose rather than a log line. One line per discovery now names the version, the client, and its User-Agent — so the next report of this shape is answerable from the log alone, and a future release can downgrade one misbehaving device instead of everyone.
- **Fixed: an upstream defect that sent *all* traffic through the UPnP redirect table.** A patch carried in the 3006.102.8 base adds an unqualified rule that tests every packet crossing the router against every active UPnP mapping — outbound traffic included. The effect is that a mapping on some port rewrites a *LAN device's own outgoing connection* to a remote server on that same port. The field symptom is a console that cannot reach a game server at all while UPnP is on. Reverted. *(This is a different bug from the description problem above; the upstream engineers who reported it were explicit that the two are unrelated. ASUS has resolved it internally and Merlin is reverting it for 102.8_4.)*
- **New: a native firewall, built into Reaper rather than bolted onto the stock pages.** This is the large piece of work in this release, and it is **off by default** — nothing changes until you switch it on.
  - **You write rules about *things*, not addresses.** Define a device, a network, a service or a country once as a named object, then use that name everywhere. Groups combine them. A country object reuses the list Warden already downloads, so the two features share one copy of the data instead of disagreeing.
  - **Rules cover inbound, forwarded and outbound traffic**, on IPv4 and IPv6, and can carry a schedule, a rate limit and their own logging. The engine adds policy **on top of** the stock firewall rather than replacing it, so Gatekeeper, Warden, SDN and the base rules all keep working underneath.
  - **You cannot lock yourself out.** Every apply starts a countdown: if you do not confirm from the browser, the router puts the previous ruleset back by itself. The rollback is armed *before* the new rules go on, is driven by a scheduled task rather than the web server, and runs from a pre-written script — so it still fires if the thing you just broke is the web interface. As a last resort it removes Reaper's own rules and leaves the stock firewall in charge. A protective set of rules is always applied first, including the IPv6 neighbour-discovery traffic a network stops working without — a rule that killed it would otherwise pass the countdown unnoticed, because your IPv4 session would stay up the whole time.
  - **Per-device internet defaults.** Zone rules can say "this network may not reach that one", but every LAN device shares one interface, so they cannot say "this laptop gets no internet unless a rule allows it". That is now its own list — and it is anchored to the internet-facing side only, so a device denied the internet can still reach your printer and NAS. Cutting a device off the internet and cutting it off the network are very different requests.
  - **Port forwards that can be restricted by source and by schedule**, including "only from this country". Each forward installs its translation *and* the matching permission together, since a forward that translates a packet and then drops it is the failure this whole design exists to avoid.
  - **A compile preview** shows you the exact ruleset a change would produce, generated by the same code that would apply it — not an approximation of it.
  - **Backup and restore** for the whole configuration as text. Restoring replays the same save path an interactive edit uses, so an imported file faces exactly the same validation, and it lands in the draft — the countdown still gates it going live.
- **The firewall Status page answers "what is switched on", instead of printing the raw rule tables.** It used to render every netfilter chain in full — on a live router that is 40-odd chains and several hundred rows of counters, re-fetched every ten seconds, and unreadable without prior `iptables` knowledge. It now reports posture in five groups: core switches, the rules engine, Gatekeeper and Warden, content filters, and — the one most people actually want — **exposure**: what of yours is reachable from the internet right now, including NAT, forwards, triggering, DMZ, UPnP with its advertised version, the remote-admin port and SSH from the WAN. That was all technically present in the chain dump before, and functionally unreachable. The page no longer runs `iptables` at all, so the auto-refresh is cheap. Raw chains are still there over SSH for anyone who wants them.
- **The firewall's master switch now tells you what it is doing — and reports what is actually true, not what was asked for.** Turning the engine on or off used to give no feedback whatsoever, so a working switch and a dead one looked identical. It now shows a live "Working…" while the change is in flight and states the outcome when the router confirms it. That confirmation is **measured**, not assumed: the engine sets a marker as its final act, and only when its rules really went on — so the case where the network is not ready yet at boot reports as inactive instead of quietly claiming success. If it has not settled in about fifteen seconds, it says so and stays on screen rather than disappearing. Believing a firewall is live when it is not is worse than knowing something went wrong.
- **Fixed, from the same page: the backup box was blinding white on a dark page, and empty with no explanation.** The styling rule beside it only ever matched single-line inputs, so the box fell through to the browser default. It now matches the fields next to it, and both the note above it and the box itself tell you to press Export first.
- **You can see your mesh nodes and update them from the main router.** Two things were wrong. The page filtered itself out of its own node list using a field the router does not actually send — so **the router listed itself as one of its own mesh nodes**. And when the list came back empty, a failed request and a genuinely empty node table produced the same generic message, though they mean completely different things. Both fixed, and there is now an Update button that hands the firmware to every connected node the same way the stock AiMesh upgrade does. *(Not fixed: the existing per-node "open" button builds its address without the capability check stock performs, so for a node that does not advertise local access it can produce the wrong address. Confirming that needs a live multi-node mesh.)*
- **The setup wizard no longer drops you onto an unthemed stock page.** One step after the Reaper-styled credential screen, the Wi-Fi step appeared in full stock ASUS styling. That page could not be brought inside the Reaper shell — doing so re-triggers the first-boot check from within and recreates the v1.6.6b setup loop — so it had been excluded entirely, which also excluded the stylesheet. It now gets the stylesheet without the redirect: themed, still top-level, loop still fixed.
- **The dashboard gets the two controls the old Network Map had.** An internet on/off switch on the Internet card — persistent across a reboot, not a session-only disconnect, and it asks before turning the internet *off* — and, on the Storage card, a disk selector that appears once two or more USB disks are attached, replacing the old "+N more disk attached" line. *(This also fixed a pre-existing fault in the Internet card's own refresh: a single failed request stopped it updating for the rest of the session — and a WAN restart is exactly what causes one.)*
- **New: export your device list.** The Devices page can now save every device's name, MAC and IP as CSV, JSON or HTML. It exports the **whole** inventory rather than whatever the filter currently shows, and the names are the ones you gave them, so the file matches what is on screen. Note that this file is deliberately unsanitised — unlike the diagnostic bundle, which strips personal data on purpose — so it is not something to attach to a bug report or post in a forum.
- **The Security Posture panel on the dashboard is now clickable.** Every row told you the state of a setting and left you to work out which page changes it. All fourteen now take you there, and the two firewall rows land on the tab that owns the setting rather than the page's front door.
- **Fixed: during a firmware flash, the page behind the header showed through it.** With the black curtain up, the version chips and labels appeared superimposed over the Reaper logo. The header was not moving and was not being covered — it was being *dimmed with transparency*, and transparency does not just fade something, it makes it see-through, so content sliding underneath showed straight through it. It is now dimmed in a way that leaves it solid. The shell also holds still during a flash and brings the curtain's own message into view, rather than leaving you parked halfway down a page that has stopped responding.

**Known and not fixed in this release:** the Professional Wi-Fi page still takes around 15 seconds on its first load after an upgrade — the mechanism is now understood, but the fix differs completely depending on whether the cost is the page or the wireless driver settling after a reboot, and that needs one measurement on real hardware rather than a guess. Two firewall items are also deliberately deferred: a rule tracer, and using DNS to keep website-name objects up to date — the latter because this router's DNS service is compiled without that capability, and rebuilding the most critical service on the box deserves its own release and its own hardware validation. Website-name objects keep refreshing on a ten-minute timer meanwhile. *(**Correction, 2026-08-14:** the DNS reason given here was wrong — the service has had that capability all along, and the check that concluded otherwise had been run against a stock binary from a different model and processor architecture. No rebuild was required and the feature is implemented in the unreleased rung above. The rule tracer remains deferred.)*

## v2.3.7 — The Wi-Fi pages stop misleading you, mesh nodes show their firmware, and Professional opens quickly
- **The Professional Wi-Fi page opens much faster.** It was asking the router for its wireless settings **one at a time — 116 separate questions** — and none of the page could be drawn until the last answer came back. On a three-radio router, 29 of those questions were about a fourth radio that does not exist. It now asks once, and only about the radios the router actually has, so the page adapts by itself to any model. Nothing you can see has changed; the page simply stops making the router work for it. *(If the page still feels slow after this, the cause is elsewhere and worth reporting — this removed a large amount of work, but it has not yet been timed on hardware.)*
- **Auto Scan now assigns the channel it told you was best.** On 5 GHz it used to rank individual narrow channels and then quietly apply the *wider block containing* the winner instead — so it could report channel 44 as best and set 36, which read as the tool ignoring its own results. It now measures at the width the radio will actually run, so the entry it ranks and the channel it sets are the same thing.
- **Auto Scan covers each radio's full range and locks in the winner.** The channels to sweep are taken from what each radio itself reports rather than a fixed list, so a router with two 5 GHz radios (or two 6 GHz radios) sweeps each one across only the channels that radio supports, and regions outside the US work without a code change. When a sweep finishes it now applies its winner instead of putting the old channel back and waiting for you to press a button. **Two things worth knowing:** radar-detection (DFS) channels are deliberately not swept, because each one requires a 60-second listening period with the radio off the air — up to ten minutes on some — which would turn a scan into a long outage; and applying a channel takes that radio off automatic channel selection until you set its control channel back to Auto. Both are now stated on the page.
- **You can see your mesh nodes' firmware from the main router, and update them from there.** The firmware page lists every AiMesh node paired with this router — name, address, the firmware version it reports, and whether it is online — and gives each online node an Update button that opens that node's own firmware page, where you pick an image and the node flashes itself. The image is never relayed through the main router. Update one node at a time and let it come back before starting the next.
- **When adding a mesh node finds nothing, the router now records why.** "Search for node" could come back empty with no explanation anywhere. There are two points where a discovered node is discarded for having incomplete information, and neither said anything. Both now write a line to the system log naming the node and exactly what was missing, so the next failed search explains itself instead of needing to be reproduced while someone watches. This changes no behaviour — it only makes an existing silence audible.
- **Smart Connect wording.** The note explaining the "- -" columns claimed 6 GHz is left out of Smart Connect by default "on this model". That is only true on some models and configurations, and the page is shown on all of them — and it was redundant anyway, since which radios take part is visible directly above it. Removed; the rest of the note stands.

## v2.3.6 — A workaround for a Broadcom bug that can permanently freeze saving settings
- **Fixed (worked around): a router can reach a state where saving a setting never completes, while everything else keeps working.** The symptom is unhelpfully quiet — the router stays up, SSH and the web interface still respond, traffic still flows — but one process is stuck forever, a CPU core is being consumed doing nothing, logs quietly fill, and whatever setting was being written is never actually saved. It gets more likely the longer a router has been up.
  - **The cause is in a closed Broadcom library** (`libnvram.so`), found by catching it live and then confirming it instruction-by-instruction in the shipped binary. Every process that touches settings opens a small kernel channel identified by a number, and this library uses **the process's own ID as that number**. It also keeps a record of *"which process am I"* — and the defect is that the number being used and that identity record are **the same piece of memory**. Whenever the two disagree, the library decides the process must have changed and starts over **without closing the channel it already opened**. There are two different ways to make them disagree, and both happen on ordinary routers.
  - **One channel is abandoned on every startup, on every router — no coincidence required.** Most background services read a setting *before* moving themselves into the background, and moving into the background gives the running copy a different process ID while it inherits the channel opened under the old one. The identity record and the real ID now genuinely differ, so the library starts over, opens a second channel under the new ID, and abandons the first. That abandoned number stays occupied while belonging to no running process. Confirmed on a live RT-BE96U: **six abandoned numbers, and four services each holding two channels, twenty-one minutes after a clean boot** — with nothing malfunctioning and nothing yet stuck.
  - **Those abandoned numbers are what eventually freezes something.** Process IDs are handed out in sequence and wrap around — every 32,768 processes on this hardware — so sooner or later a new process is handed a number one of those abandoned channels is sitting on. Now the conflict is real: the library cannot use its own ID and tries the next nine along, and *this* time each attempt overwrites the identity record. One such collision is survivable by itself — it finds a free number, and the mess disappears when that process exits. The damage comes when the affected process **stays running and goes on saving settings**: its record of its own identity is now permanently wrong, so every later call starts over and abandons another channel, until all ten are gone. After that it retries a failing send **forever**, with no pause, holding a lock that blocks every further settings operation *within that process* — roughly sixteen system calls per attempt, as fast as the processor allows. That process is finished; the rest of the router carries on, which is a large part of why this is so hard to notice.
  - **Why it keeps recurring, and why it is still hard to catch.** The abandoned numbers are produced by healthy services during a normal startup, not by anything already broken, so every router carries a handful from the moment it finishes booting — and the ID counter sweeps past every one of them on each wrap, which on a live RT-BE96U took between one and two hours. But a sweep on its own is harmless: measured on that hardware, tens of thousands of short-lived processes passed over all six abandoned numbers without producing a single freeze. What it takes is one of the *long-running* services to restart onto one of those numbers and then carry on saving settings. That is uncommon, unpredictable, and grows likelier the longer a router runs — which is exactly the shape of a complaint that has followed this platform for years without ever being pinned down.
  - **The workaround, and what it does not do.** The freeze depends entirely on an attempt failing with "address in use". Reaper now ships a small piece of its own code that sits beside the Broadcom library (it does **not** modify it) and, *only* after such a failure, asks the kernel to pick a free number instead. Everything else is passed through untouched. **This prevents the freeze, not the abandonment:** the startup case above never fails with "address in use" — the new ID is free — so those channels are still abandoned exactly as before, whether this is switched on or off. What changes is the outcome when something later lands on one: a rescued conflict and a line in the log, instead of a process stuck for good. Only Broadcom can fix the underlying leak.
  - **It is switched off by default.** The mechanism it uses applies to every program on the router, and while the defect itself has now been observed on real hardware, this workaround has not yet run there — so it ships inert and changes nothing until you deliberately enable it with `nvram set wlcsm_bindfix=1`, then commit and reboot. Setting it back to `0` removes it on the next boot (`/etc` is rebuilt from scratch each time, so nothing lingers). When it is on, every rescue writes a line to the system log naming the process and number involved, so you can see whether the problem exists on your router at all. Read that log on the **System Log** page, or as the file `/tmp/syslog.log` over SSH — **not** with `logread`, which returns nothing on this platform because the log is written to a file rather than to the in-memory buffer `logread` reads.
  - *Also worth recording, for anyone chasing this elsewhere: the Broadcom code prints its failures to standard error rather than the system log — even though it already links the routine that would log properly. On a router that means these failures normally reach nowhere at all, which is a large part of why the problem has gone unexplained for so long.*

## v2.3.5 — Counters that survive a reboot, UPnP that keeps working, and a first-boot setup you cannot walk past
- **Fixed: Warden's blocked-hit counts reset on every reboot and firmware upgrade, and the per-country list never accumulated at all.** Three separate faults were stacked here. The running counts were only ever saved to flash by a script that runs *after* the firewall rules are torn down — but on a reboot, a shutdown, or a Save & Apply, the teardown happens first, so by the time anything went looking the counters were already gone. The per-country table was worse: it had no saved copy whatsoever and was read straight from the live firewall rules, which are deleted and rebuilt every time anything touches the firewall. That is exactly why the downloaded blocklists survived a reboot while the numbers next to them did not. And nothing saved on a timer, so an unclean shutdown lost everything since the router last armed. Warden now banks both the total and the per-country counts to internal flash, zeroing what it saves so it can run from every path that would otherwise lose them — including a 15-minute checkpoint — and it writes to flash only when something actually changed, so an idle router costs no wear.
- **New: you can choose how long Warden's statistics are kept.** A *Reset interval* setting on the Warden page offers Never (the default, unchanged behaviour), 24 Hours, 7 Days, 1 Month or 3 Months, and a *Save block statistics* switch turns persistence off entirely if you would rather the numbers only cover the current session. The Blocked-hits tile now says what period it is counting, and the Long-Term Storage page shows the Warden row's real start date and size instead of a dash — which is what the "no date next to it" report was looking at.
- **Fixed: UPnP port mappings stopped working after a while, and nothing said so.** Anything that rebuilds the firewall — reconnecting the WAN, a DDNS update, toggling a VPN, saving any firewall or port-forwarding setting — wipes every active UPnP, NAT-PMP and PCP mapping. The router was supposed to put them back, but the signal it sent only told the service "your public IP changed"; it re-added nothing. The service still had the mappings in memory, so it kept telling programs "that port is already forwarded" — the program stopped asking, the router's own page still listed it, and no traffic was forwarded. Every layer reported success. Consoles losing their NAT type hours after boot, game hosting failing, downloads with no incoming connections, cameras losing remote access: all one bug. The service is now genuinely restarted, which reloads every mapping with its remaining lease time.
- **UPnP now presents itself as an IGD:2 gateway by default.** Before, the newer standard was only enabled if you also turned on IPv6 pinholes — a setting most people sensibly leave off — so IPv4 clients silently fell back to the 2001 revision and lost the ability to say "I want this port, but give me any free one if it's taken". That is the difference between two consoles (or two of the same game) both working and one of them failing. The two things are now separated: the newer standard is always on, and the IPv6 pinhole switch does only what its name says. The label was corrected to match.
- **Closed a way for a device on your network to hijack the router's own inbound connections.** A LAN device could ask UPnP for the port your VPN server listens on and be given it, silently taking inbound VPN connections away from the router. The "secure mode" setting does not help, because pointing the port at yourself *is* the attack. The router now refuses UPnP requests for its own OpenVPN, WireGuard, IPSec, SSH and web-admin ports (a new *Protect router service ports* switch, on by default), and the default range no longer hands out privileged ports below 1024 — the code already promised that, but the check could never run.
- **Fixed: the DHCP Leases page showed a dash instead of the device name, for devices the Devices page names perfectly well.** The column was being filled from the router's live network-map, which only lists devices it currently knows about — so anything that had aged out of it, or was never catalogued, came up blank even though you had given it a name. The name now comes from the same place the Devices page reads, so the two agree. A device name or a self-reported hostname containing a quote also used to break the whole table and leave the page blank; both are now escaped properly, which additionally closes a way for a device on your network to run script in your browser by choosing a crafted hostname.
- **The Smart Connect Rules page explains its "- -" columns instead of looking broken.** A band shows dashes when it is simply not part of the Smart Connect group — its settings still exist and come straight back when you add it. The page now says so, on the cell and above the table, and mentions that 6 GHz is left out by default on this model. *(Investigating a report of this also confirmed no fault in the page's band mapping: the reporting router had 2.4 GHz deliberately excluded, and every value on screen matched its saved configuration.)* A genuine markup bug behind those cells — a table cell that was opened and never closed, so the following cells nested inside it — is fixed at the same time.
- **First-boot setup can no longer be skipped, and it now actually asks for the Wi-Fi password.** Two problems. The Wi-Fi step was never reached: after you set the administrator username and password, the router sent you to the dashboard, and the dashboard is one of the pages that does not run the check that would have asked for a Wi-Fi password — so a router could finish setup with new admin credentials and the factory Wi-Fi password still in place. And the whole wizard could be bypassed by typing the address of almost any settings page directly, because the enforcement lived only in a script that fewer than half the pages load. Setup is now enforced by the web server itself, so every page is covered, and the wizard owns both steps in one place: it will not release you to the rest of the interface until the administrator credentials *and* the Wi-Fi password have been changed. This follows the no-default-credentials guidance that consumer router security baselines are converging on.
- Safety, because a setup gate that misfires would be worse than the bug: it only ever triggers on a router that is genuinely unconfigured, so upgrading an existing router never sees it; it does not apply to repeater or media-bridge modes, which legitimately have no wireless settings of their own; AiMesh node onboarding is unaffected; and a single setting, `reaper_fbdone=1`, releases the interface over SSH if anyone ever does get stuck.

## v2.3.4 — Traffic Manager and Traffic Analyzer fit the screen again
- **Fixed: the QoS and Traffic Analyzer pages rendered oversized and ran off the right edge of the screen, with no scrollbar to reach the rest.** Both pages carry a "FAQ" panel that slides in from the right, and while closed it is parked just off the edge of the page. A change in v2.3.3 — the one that made "please wait" overlays centre on your screen instead of inside the framed page — swept that parked panel into the same rule, which changed how it is positioned. As a side effect its off-screen parking started counting as *real page width*: the page reported itself about 460 pixels wider than it was, the shell stretched the frame to match, and every panel on the page stretched with it. The last column then sat outside the window. Only these two pages were affected, because they are the only two with that panel. The panel is now excluded from that rule and behaves exactly as before.
- **And the reason there was no scrollbar: the content area could not scroll.** The container holding the page is a grid cell, and a grid cell will not shrink below its contents unless told to — so instead of scrolling, it grew, pushing the page past the edge of the window. It is now allowed to shrink, which means any future case like this pans on a scrollbar rather than hiding content. The failure mode becomes visible instead of invisible.
- Nothing else changed in this release. v2.3.3 was built and flashed before this was found, so the fix ships as its own version rather than altering what v2.3.3 means — two different images should never share a version string.

## v2.3.3 — The browser stops talking to ASUS entirely, the post-flash freeze finally explained, QoS ships a validated profile, and traffic accounting that can see offloaded flows
- **The de-cloud is finished: no page in the web interface contacts ASUS any more.** Earlier releases closed the device/app **icon** callbacks (v2.2.0, v2.2.5); this one closes the wider **data** surface that was still live — the FAQ index, the DNS-provider list, the SDN scenario list, the model-name table, the AiMesh node-icon table, the timezone table, the ISP list, the IPTV profile list, the Open NAT game database, the VPN partner server lists, and 27 hardcoded game-artwork URLs. Each now uses the copy already bundled in the firmware, so opening a settings page no longer tells ASUS which pages you visit, which devices you own, or when your router is in use. The worst of them was on the Open NAT page: it fetched a game database from ASUS and, **if that request failed, retried every five seconds forever** — a router with no route to ASUS would keep trying for as long as the page stayed open. Verified against the actual staged filesystem rather than the source tree, which matters: several call sites the source appears to contain are already inert, and one that looked dead was live.
- **The per-game artwork on the Open NAT page is gone rather than re-hosted.** Those images were publisher-owned game art (Call of Duty, Destiny, Diablo, FIFA, League of Legends, Overwatch, Minecraft, Fortnite and the rest) that ASUS served from its own CDN. Dropping the remote fetch is one thing; copying that art into a redistributed firmware image is not something this project can do, so the per-game look is retired. In practice nothing was lost visually — once the CDN URLs were removed, all 104 per-game style rules pointed at the same bundled placeholder anyway. Those 414 lines are deleted and the placeholder now comes from the two base classes, so a game card still renders.
- **The AdGuard DNS page stopped fetching its banner from ASUS.** It loaded a promotional image from the ASUS CDN and used the copy already bundled in the firmware *only as an error fallback* — so simply opening that page announced the visit before falling back. It now uses the bundled image directly. (Caught by checking the built filesystem rather than the source tree: an earlier pass had wrongly concluded this page didn't ship, because the build copies overlay *contents* into the web root and the overlay directory never appears in the image.)
- **Fixed: opening the AiMesh page could throw a script error and leave the client list half-built.** When one of the page's data requests didn't come back (the router closes idle connections after five seconds, so this happens on a busy box), the client-list builder tried to read a field off an empty reply and aborted partway through — leaving the device list incompletely populated and stopping the page's refresh cycle. The same guard the neighbouring code path already used is now applied, so a failed request simply skips that refresh and the next one recovers.
- **The AiMesh node panel is tidier.** The ASUS product image (and its hidden "change model icon" control, which was the only consumer of one of the removed ASUS callbacks) is gone, and the node's name and MAC address moved from the lower-left of the banner to the upper right.
- **Hardware QoS no longer stands up the download-side redirect it can't use.** With either hardware QoS engine selected, the firewall still installed an ingress redirect that hands every incoming packet to a software queue — but only the *software* QoS engine ever attaches a queue to it, so under hardware QoS it did nothing except route traffic through an extra hop. It was switched on by a setting that ships non-zero by default, so it applied on essentially every hardware-QoS router. Now gated to the engine that actually uses it. *(This also corrects the earlier diagnosis of this bug, which named the wrong setting and the wrong location; clearing the download-bandwidth field, the previously reported workaround, was never what disabled it.)*
- **Closed an injection path in the Data Export settings.** The analytics export builds a configuration file for the download tool it uses; the destination URL and API token were written into that file inside quotes, and neither was checked when saved. A quote inside either value closed the string early and let the rest be read as **additional tool directives** — including one that writes a downloaded file to any path on the router, as root. The values are now rejected at save time if they contain a quote, backslash, or control character, and the generated script refuses to run if one reaches it another way. *(An audit item asked whether these settings could be injected into a shell command — they can't; the generated script is a fixed template and every setting is read into a quoted variable. The exposure was one layer over.)*
- **The AI Advisor's lab build no longer returns your Wi-Fi password.** Its output passes through a filter that redacts secrets, but the filter only recognised `key: value` shapes — and ASUS stores Wi-Fi credentials as a `>`-separated record, so a passphrase read straight from the settings store went out unredacted. The filter now understands that record format too. Affects only the lab/diagnostic build, which is not part of either shipped image.
- **Internal cleanup.** Roughly 390 lines of unreachable code removed — a disabled VPN-advertising block, an icon helper left as an empty stub by an earlier fix along with the call that guarded it, three upstream commented-out blocks that still carried ASUS URLs, and a file no shipping page had included in years. Each removal was checked for reachability *and* for anything still referring to it before being cut. The health watchdog's start-up log line also stopped naming a fixed path for its diagnostic dumps, which is wrong whenever they've been relocated to USB or JFFS — it sent a live investigation to the wrong directory.
- **The browser really does freeze after a firmware upgrade — and now we know why.** v2.3.2 gave the flashing overlay an escape hatch, on the theory that the page only *looked* frozen because a dead veil had no dismiss path. That was a genuine defect, but it was not this one: the tab was actually locking up. Every poll round scheduled **two** successors instead of one, because a failed request fires both a state-change event and an error event and each was wired to the same handler. While the router is rebooting, every request fails — so the chain doubled each round, and within a couple of minutes the page was running thousands of overlapping timers and the browser stopped responding to anything. That is why End Task and relaunch was the only way out. Every completion path is now one-shot: whichever event arrives first wins and the rest are ignored, so a round can schedule exactly one successor. *(This supersedes the v2.3.2 note's account of the same field report — the escape hatch treated a symptom.)*
- **"Please wait", countdowns and progress bars now appear in the middle of your screen.** Reaper pages render inside the shell, and an overlay pinned to the *page* is pinned to the frame's viewport, not the window's — so on a tall page or a scrolled one, the waiting message could sit well below the fold or off to one side, exactly when you most need to see it. Overlays now anchor to the shell's visible slice, so they land where you're looking regardless of how far the inner page has scrolled.
- **Closed a stored cross-site-scripting hole reachable from any device on the LAN.** The client-picker dropdown — used by the QoS, firewall, port-forward and parental-control pages — built its entries by pasting the device name into an HTML attribute that is itself JavaScript. Two parsers read that text in sequence, so HTML-encoding it (which the code did) was the wrong escape: the browser decoded the entities *before* the JavaScript ran, and an apostrophe in the decoded text ended the string and let what followed execute with the administrator's session. A device name is not trustworthy input — it comes from whatever hostname a machine announces over DHCP, so any device on the network, without logging in, could plant one and wait for an admin to open a page. Names are now escaped for both layers, and long names are shortened without breaking the encoding. The last remaining ASUS URL in a shipped script went at the same time.
- **Hardware QoS ships a working classful profile instead of a placeholder.** The defaults now carry rates, per-class scheduling, class names and starter rules that were set up and measured on a live router rather than left as an even five-way split: **Web/VoIP** and **Gaming** run as strict priority (latency first), while **Streaming**, **Downloads** and **Default** share the remaining capacity by weight, so a large download can use the whole link when nothing else wants it but can never starve a video call. Because that reordering moved Gaming and Streaming between queues, the codepoint map that feeds them was reordered to match — the queue index is what both actually key on, and the two lists have to move together. Starter rules for conferencing, SIP, game consoles, Steam, BitTorrent and web traffic ship enabled. *(v2.3.2 corrected an inversion in the same map; this is a re-alignment to the new class order, not a repeat of that fix.)*
- **QoS preset rules no longer sort traffic by how much it has transferred.** Several shipped rules matched on bytes-transferred, which sounds like a way to catch bulk transfers but classifies by *duration* rather than *kind*: a long video call or a long game session eventually crosses the same threshold a file download does, and gets demoted into the bulk queue for exactly as long as it keeps going. Rules now classify on what the traffic is, not how long it has been running.
- **The Traffic Analyzer was blind to the fastest transfers on the network.** It read its byte counts from the hardware accelerator's flow table, which lists only flows the accelerator has taken over — and those are disproportionately the big, steady ones. The result was backwards from what you'd expect: a device pulling a large fast download was the *most* likely to be missing from the list, and the bridge total under-reported. Counts now come from the kernel's connection table, which the accelerator folds its own statistics back into, so both offloaded and CPU-handled traffic are counted once and only once. Per-bridge attribution is derived from each interface's real subnet rather than assumed — previously only the main LAN's subnet was tested, so **every guest / SDN client was dropped from the totals entirely**. The router's own LAN address also stops appearing as if it were a client: it now goes to the same hidden "Router" bucket the Traffic Analyzer already used, which closes the last "IP in the MAC slot" row left after the v2.3.0 one-row-per-device work.
- **The Network Map page is retired and the dashboard takes its place in the navigation.** It was stock ASUS scaffolding that Reaper had progressively hollowed out, and the pieces people actually used — device list, connection status, per-device detail — now live on the dashboard and the Devices page. The dashboard button moves out of the header into the navigation slot the Network Map occupied, so the header stops carrying a control that duplicates a menu entry.
- **Translations extended.** The Firmware Upgrade page's strings — English-only in all 25 packs when the page shipped in v2.3.1 — plus the Data Export and USB/storage strings are now translated across all 24 non-English languages. On the AiMesh page, a node's model name is centred over its MAC address instead of sitting off to one side.
- **The de-cloud is now enforced by the build, not just done once.** Removing the callbacks is only as durable as the next edit that adds one back, so the packaging gate now **fails the build** if any ASUS-CDN reference reaches the *staged* web root in a request-shaped position — `fetch`/XHR/`ajax`/`getJSON`/`new Image`/`.src=`/`script|img src=`/`link href=`. It checks the filesystem that actually ships rather than the source tree, which is the only way to get a true answer here: several call sites the source appears to contain are already inert, one that looked dead was live, and the per-model UI overlays (ROG/TUF/GS/UI4) hold ~133 more references that no Reaper model ever builds. Ordinary `href` links to ASUS support pages are deliberately *not* gated — user-initiated navigation is not a silent callback.
- **Project housekeeping, both of which reach users indirectly.** The publish pipeline now refreshes the on-router update manifest itself: a release could previously be published while `updates/manifest_3006.txt` still advertised the previous version, so routers kept reporting "up to date" — which is exactly what happened to v2.3.2. And the firmware images are no longer committed into the source repository; they were only ever there for file-tree visibility, nothing consumed them (the router reads the manifest, and the release workflow attaches assets built in the clean room), and they accounted for ~830 MB of the ~835 MB repository. Published releases and their downloads are unaffected.
- Built on the **RT-BE96U** first (both variants), with the sibling fan-out following. The changes in the second half of this list were cut as a source rung on 2026-08-11.

## v2.3.2 — QoS finally classifies the way its labels say, a firmware-flash screen you can always escape, and a small security sweep
- **The firmware page's flashing overlay can no longer trap you.** (Field report 2026-08-10: mid-flash, the page appeared completely frozen — no click did anything — and the only way out was killing the browser.) The full-screen "please wait" veil had no dismiss path, so if its status polling ever died the page was inert by construction. It now shows a **Close button (and accepts Esc)** immediately on any terminal state and, on any long-running one, after 25 seconds; a live **elapsed-time / phase heartbeat** renders inside the overlay so a stalled operation looks visibly different from a working one; and an unexpected page error reveals the escape instead of stranding the overlay silently. Dismissing only clears the overlay — it cannot stop a flash already running on the router, which is why it isn't offered in the first seconds. Also fixed: the manual-upload flow could declare a good image "rejected" after ~2 minutes while the router was in fact still verifying it; the window is now ~5 minutes.
- **Hardware QoS (classful mode) classification corrected end-to-end.** A review of the classful engine found the defaults working against their own labels, all fixed: **unmatched traffic now lands in the class actually named "Default"** (an off-by-one sent it — games included — into "Downloads", the same queue as bulk file transfers); the **DSCP-to-class map was inverted** (gaming codepoints went to the Streaming queue and vice versa — a game that marked its traffic correctly could never reach the queue named for it); **committed minimum rates are now budgeted** (the shipped template committed exactly 100% of the port, leaving unclassified and LAN traffic no guarantee and the scheduler no slack — anything over 85% is now scaled down proportionally, preserving your ratios); and **QoS with empty bandwidth fields now behaves as QoS-off** instead of silently reclassifying everything with no shaper at all (all of the cost, none of the benefit). The downstream **DSCP→WMM stamp is now opt-in**: defaulting it on promoted ordinary web browsing to the Voice class on the air, where it preempts genuinely latency-sensitive traffic. Robustness alongside: queue configuration is no longer destructively rewritten on every WAN event when nothing changed, apply errors are logged instead of discarded, and saved schedules/rates are grammar-checked on save. *(These were found while investigating a high-idle-latency field report and do **not** explain it — that investigation remains open.)*
- **Four small confirmed items cleared from the consolidated backlog.** The QoS diagnostic read the port shaper that only the classful engine uses, so a healthy classless box always looked uncapped (this false reading sent an earlier investigation down a blind alley) — it now names the running engine and reads the shaper that engine actually uses. A VPN-provider setup path quoted two profile values into a root shell command such that a single apostrophe escaped the quoting (admin-authenticated, but a real injection) — the values are now accepted only against a strict grammar. The password check compared hashes in a way that took measurably longer the more of the hash matched (not practically exploitable — the attacker can't choose the hash and logins are rate-limited — but a password check should leak nothing); it is now constant-time. And the rwatch health watchdog now writes at most one incident dump to flash per 30 minutes under a flapping condition (every failure is still logged; only the repeated flash writes are suppressed).
- **This is the first version built and released through the public clean-room CI pipeline** (GitHub Actions builds every model from the published patch series and publishes the release assets directly — see `docs/CI-PUBLIC-BUILD.md`). Source rung cut 2026-08-10; on-device validation to come.

## v2.3.1 — A native Firmware page: working update check, one-click verified install, manual upload
- **New native page: Administration → Firmware Upgrade is now a Reaper page (`Reaper_Firmware.asp`).** It shows the installed model, variant (Standard / AI Advisor), and Reaper version; checks the Reaper release channel on demand; shows the release notes inline; and — new capability the stock page never offered — **downloads and installs a published update in one click**, with a live download bar, then verifies and flashes and returns you to the sign-in page when the router is back. A **manual upload** section (with a real upload progress bar) replaces the stock file-upload flow, and the **scheduled daily check** opt-in lives on the same page. The stock page remains on disk as a fallback.
- **Fixed: the update check finally works from the GUI — it was silently asking ASUS instead.** On builds with AiMesh config-sync compiled in (all Reaper models), the stock page's "Check" button routed through the closed cfg_mnt helper to **ASUS's own firmware servers**, so the Reaper release-channel check added in v2.1.6 never actually ran when you clicked Check — and since the dashboard "new firmware" badge is driven by that check's result, the badge never fired either. Both the new native page and the stock fallback page now drive the Reaper manifest check directly. Also fixed: the release-note fetcher wrote its result where no page read it (and failed outright when invoked without arguments); notes now appear both on the new page and in the stock viewer.
- **One-click install is verified end-to-end before anything is flashed.** The published manifest now carries each image's **SHA-256 and size**; the on-router installer accepts download URLs only from the Reaper GitHub release channel, re-checks that the image is for **this exact model** (a GT-BE98 can never fetch a GT-BE98 Pro image) and **this exact variant** (a noMCP router refuses an MCP image and vice versa), requires the checksum to match after download, runs the platform's own firmware image check, and only then flashes using the same sequence as a manual upload. If any step fails, the download is discarded and nothing is written. Older manifests without checksums downgrade the page to notify-only — it will tell you about the update but won't offer the one-click install.
- Nothing about the update system phones home by default: the scheduled check remains **opt-in** (off after a factory reset), the manual Check is user-initiated, and both only ever contact the Reaper release channel on GitHub — never ASUS.
- New firmware-page strings are currently English in all 25 language packs (translation pass planned).

## v2.3.0 — Animated header, a standalone health-probe switch, a real "Store only" mode, and one row per device
- **The sign-in, set-password, and logout screens now show an animated model header.** It plays once when the page finishes loading and freezes on the finished "RT-BE96U REAPER" wordmark; the static logo is unchanged everywhere else (dashboard / shell header). It is delivered as an **animated PNG (APNG)** through the existing image path, so it needs no change to how the login page is served. (An earlier attempt using an `.mp4` never displayed: the login page is shown *before* you authenticate, and a logged-out browser is only served a fixed set of image types — video isn't one of them, but an animated PNG is, so it simply works. The dead `.mp4` handler was reverted, leaving the pre-authentication surface exactly as it was.)
- **New: a standalone "Health probe" switch on Administration → Data Export.** The per-device connection-health probe (round-trip latency, jitter, loss, TCP connection count/state) can now be turned on or off **independently of export**, so you can collect and watch the metrics — and use **Preview payload** — without configuring any external destination. The probe used to come on only as a side effect of enabling export, which is why Preview showed empty braces `{}` when export was off; Preview now shows a clear message ("enable the probe", or "collecting — no samples yet") instead.
- **New: a real "Store only" retain/send mode.** The Long-Term Storage export control now has **four** modes — **Off** / **Store only** / **Store + Export** / **Export only** — and the misleading "Off" label is fixed. "Store only" keeps the connection-health history on the router with no external push; "Off" now genuinely retains and sends nothing (it previously kept a local copy whenever a durable location was set, which is exactly what made the old "Off — history kept locally" label wrong). Stored history lands in the RAM / JFFS / USB location already selected at the top of that page.
- **Fixed: a device could appear twice** in the health metrics, the analytics export, and the Traffic Analyzer — once by its MAC and once with its **IP address in the MAC field**. When a traffic flow's source MAC couldn't be resolved at that moment (an offline device whose ARP entry had aged out), the collector created a second, IP-keyed entry for a device it already tracked by MAC. It now reuses the real MAC-keyed entry for that IP, and a lightweight once-a-second sweep folds away any phantom created before the MAC was known (or restored from a pre-fix history database), so **each device shows exactly once**. Existing duplicates clear on the next reboot.
- **Warden's total-blocked count truly persists now.** A boot-time cleanup was wiping Warden's persistent baseline on every start (it had survived the earlier v2.2.1 persistence fix), so the total could still reset. That cleanup is now gated so the baseline is only removed when Warden itself is turned off.
- **The apply / reboot overlay also locks the header and side navigation while a framed page finishes loading.** Building on the full-screen overlay from v2.2.5, the shell now disables the top header and side rail during a framed page's own load spinner, so you can't navigate away at a critical moment.
- **The firmware update-check log messages now say "Reaper", not "Merlin".** Two informational log lines still carried the upstream name; rebranded (behavior unchanged).
- **The Traffic Analyzer's "By network" view no longer shows a "Router" row.** That bucket was the router's own self-traffic (NTP, update checks, the latency probe), not a real network; it's hidden from the per-network breakdown (still collected internally).
- **The Roaming Assistant help text is simplified to just "0 = off"** on the all-bands WiFi Professional page (owner request).
- **Pre-distribution review hardening.** A four-agent audit of the v2.3.0 changes (daemon, httpd/CGI + pre-auth surface, UI, cross-component coherence) found **no shipping blockers**; the follow-ups it surfaced were folded in: the standalone Health-probe toggle now **refuses to turn off while an export mode is armed** — doing so would freeze the pushed feed while the exporter kept sending the last snapshot, so the probe stays required until you set the retain/send mode to Off (turning the probe *on* is always allowed); the Long-Term Storage export note now states that any non-off mode enables the probe; and a dead leftover `.mp4` handler was removed from the httpd source (it was in an unlinked table — cosmetic slop from the mp4→APNG work). Two rtrafd data-quality caveats were reviewed and kept as documented tradeoffs (a device-name mis-attribution only under DHCP-lease reuse of an offline device's IP; a negligible byte undercount when a duplicate row is folded away).
- Built + shipped on **all five models** (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), **both variants each** (with and without the AI Advisor) — each model built as itself with its own banner + animated header, verified by the port guards (correct BUILD_NAME/base/SAMBA4, one per-model APNG with no cross-model clobber, dictionaries in lockstep).

## v2.2.7 — Internal cleanup: one shared device-name resolver, one byte formatter, consistent theme colors
- **One shared device-name resolver instead of three.** The Connections, Traffic Analyzer, and QoS pages each carried their own copy of the "look up a device's friendly name" logic, keyed three different ways, which is why a renamed or offline device could show its name on one page but a bare IP/MAC on another. There is now a single resolver (`reaper_util.js`) that indexes devices by **both** MAC and IP and merges your saved names with the live client list — so **offline devices now keep their names on the Connections and QoS pages too** (the Traffic Analyzer already did this since v2.2.5). No visible change beyond that consistency. (The stock Network Map and DHCP pages keep their own built-in name field.)
- **One byte-size formatter.** The Traffic and Connections pages had slightly drifted copies of the "format bytes as KB/MB/GB" helper; they now share one **decimal (1000-based, KB/MB/GB)** formatter. The only visible effect is that the Connections page now shows one or two decimals on large byte totals (e.g. `5 GB` → `5.00 GB`), matching the Traffic Analyzer. Bandwidth-limit **caps** on the QoS page are a bitrate, not a byte count, and keep their own formatting.
- **Consistent accent colors across the Reaper pages.** A few theme colors had drifted between pages (the same role defined with two slightly different values). These are unified: the amber accent, the "danger" red on the first-boot screen, and a font-name quoting inconsistency (which rendered identically). Purely cosmetic consistency; no layout changes.
- **Not a bug (closed):** a long-standing review note about a "spurious leading `<`" when saving a device name or DHCP reservation was verified to be a **non-issue** — that leading `<` is the correct, required format for those lists, and every parser depends on it. No change made.
- Built on the **RT-BE96U** first (both variants) for on-device validation; the fan-out to the other four models follows after the name-display and theme checks pass on hardware.

## v2.2.6 — The Internet Speed Test no longer freezes the browser during a run
- **Fixed the speed-test page locking up (“page unresponsive”) partway through a test.** The Internet Speed Test (Adaptive QoS → Internet Speed) reads its live results from the router while the test runs. It was doing that with a **blocking** request repeated every fifth of a second for the whole test. During the download/upload phases the speed-test engine pushes the router’s CPU to the limit, so each of those blocking requests took longer and longer to answer — and because they blocked the browser’s single UI thread, the page eventually froze, showing the browser’s “page unresponsive” prompt. The test itself kept running in the background and finished normally, which is why refreshing the page a moment later showed the completed numbers. The result polling is now **non-blocking** (each poll is chained from the previous one’s reply, with a guard so requests can never pile up), so the page stays responsive and updates smoothly from start to finish. The 120-second overall timeout and the existing one-shot silent retry are unchanged.
- Built + shipped on **all five models** (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), **both variants each** (with and without the AI Advisor), 2026-08-07 — each model built as itself (own banner, base, and BUILD_NAME verified by the port guards; dictionaries confirmed in lockstep). On-device validation is still to come.

## v2.2.5 — Privacy and polish: masked Wi-Fi keys, fewer ASUS callbacks, full-screen loading, named offline devices, more translations
- **The Wi-Fi password is no longer shown in the clear on the post-apply reconnect card.** When you edit a Wi-Fi network from a browser that is itself on Wi-Fi, the router shows a reconnect hint listing each band's SSID; it used to print the **network key in plaintext** alongside it. The key is now masked (dots); the SSID reconnect hint is kept.
- **Three more ASUS-cloud icon callbacks removed (de-cloud).** Building on v2.2.0, the admin browser no longer fetches device/model or per-app icons from `nw-dlcdnet.asus.com` on the dashboard client detail, the AiMesh node/model icon helper, or the QoS bandwidth monitor. Each now uses the bundled local icon, so simply viewing those pages no longer tells ASUS which devices and apps you have.
- **The loading / progress / rebooting overlay now covers the whole screen.** It previously left the top header and side navigation clickable while an apply or reboot was in progress (you could start another action mid-reboot). The overlay now sits above all interface chrome and blocks interaction until the operation finishes.
- **Offline devices keep their names in the Traffic Analyzer history.** In the 24-hour / week / month views, a device that is currently offline used to fall back to a bare IP or MAC address, because names were only resolved from the live client list. History now also resolves names from your saved device list, so a device you've named still reads by name even while it's off.
- **More of the interface is translated.** The AI Advisor intro line was completed across all 24 non-English languages (it had been truncated), the Warden feed-deduplication note was translated (it had shipped in English everywhere), and the Connections page "Quick Look" view labels (Device, Scope, State, Internal, External, Quick Look, Advanced, Pause) were tokenized and localized across all 25 dictionaries.
- Built + shipped on **all five models** (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), **both variants each** (with and without the AI Advisor), 2026-08-07 — each model built as itself (own banner, base, and BUILD_NAME verified; noMCP images confirmed free of the Advisor). On-device validation is still to come.
- **Known limitation (GT-BE98, not fixable in Reaper).** On the GT-BE98, creating a Guest Network Pro network with AP isolation *while a manual WAN VLAN is in use* can stop the 2.5 Gbps-1 LAN port from passing normal (untagged) main-LAN traffic — the port effectively requires an 802.1Q VLAN tag afterward. This was investigated on-metal in depth: the guest network is a tagged VLAN trunk applied to the LAN ports and handled by the hardware switch/accelerator, and this firmware exposes **no interface to read or correct that hardware VLAN programming from software**, so it cannot be fixed in the Reaper firmware (it is a closed Broadcom/ASUS component, and almost certainly affects stock ASUS firmware the same way). **Workarounds:** don't extend the Guest Pro network to the 2.5 Gbps-1 port (bind it to other ports/bands), use a different LAN port for that device, or tag the device with the guest VLAN — or avoid combining a manual WAN VLAN with Guest Pro on that port.

## v2.2.4 — The connection-health probe is now light enough to leave running
- The optional per-device connection-health probe added in v2.2.2 (still **off by default**) could, once enabled on a busy 100+ device network, cause brief stutters in the live Traffic Analyzer graph and a momentary dip during an internet speed test. The cause was too much work landing on a single one-tenth-of-a-second collector tick: it parsed the entire connection-tracking table at once, pinged every device in one burst, and appended history to flash inline. v2.2.4 spreads all of it across many ticks — a bounded slice of the connection table per tick, at most 16 pings per tick, and history staged in RAM then written to flash only on the existing hourly save — and it **skips a probe cycle entirely while the internet link is saturated**, so it never competes with a speed test. The default probe interval is relaxed from 30 to 60 seconds. Net result: no single collector tick carries a spike, so the probe is safe to leave enabled.
- Built and compile-verified on the RT-BE96U (MCP variant). The noMCP variant, the fan-out to the other four models, and on-device validation are still to come.

## v2.2.3 — Live Traffic Analyzer graph smoothed on large networks
- Fixed an occasional micro-stutter in the live Traffic Analyzer that appeared after v2.2.2 raised the per-device capacity from 64 to 192 devices. For every network connection on the busy five-second update, the collector was doing a linear walk of the device table to find the owning device; tripling the device cap tripled that cost and pushed the update over its time budget on 100+ device networks. It is now a constant-time lookup. This was independent of the health probe — it occurred with the probe off — so it is fixed for everyone, not just those using the new feature. Built, shipped, and confirmed smooth on the RT-BE96U (MCP variant).

## v2.2.2 — Connection-health metrics and export to an analytics engine (Splunk, Datadog, Prometheus, and more)
- **New: per-device connection-health metrics.** The traffic collector can now measure, per device, the round-trip latency, jitter and packet loss (via a lightweight in-router ping that probes all your devices in one batch, never one process per device), the number of active TCP connections and how many are established, alongside the throughput and online/offline state it already tracked. It is **off by default** and turns on when you enable export or pick the metrics on the new page. The per-device capacity was raised from 64 to 192 to cover large networks.
- **New: send that data to an analytics engine (Administration → Data Export).** A new page configures streaming the health metrics to Splunk (HEC), Datadog, Dynatrace, Elastic/Kibana, a generic HTTP/JSON collector, OpenTelemetry, or a TLS syslog target — all **push** — or exposing a **Prometheus** scrape endpoint (OpenMetrics) that Prometheus pulls. Pick an engine, enter the endpoint and token, choose which metrics to send and how often; there is a **Test connection** button and a **Preview payload** button that shows exactly what will leave the router before you turn it on.
- **Retain, send, or both.** The Long-Term Storage page gains a **Data export** control with three modes: **Off** (history kept locally only, the default), **Store + Export** (keep a local copy *and* stream it out), and **Export only** (stream out without keeping a local copy, to save space). This pairs with the storage-location choice (RAM / JFFS / USB) already on that page.
- **Security posture (this is a de-clouded, hardened build).** Export is off by default and only ever talks to the endpoint you configure. TLS certificate verification is **on by default** (checked against the system CA bundle); turning it off for a self-signed collector shows a warning. The API token is stored so it never appears in the process list or any log line, and is shown masked in the interface. An optional switch hashes device MAC addresses before they leave the router. The Prometheus scrape endpoint requires a bearer token you generate; without it, it serves nothing.
- **Not included by deliberate choice:** wireless signal/PHY metrics (can be added later), and TCP retransmit counts — the latter cannot be measured reliably once traffic is hardware-accelerated, and a wrong number is worse than none.
- **Also in this build: the USB Health Scanner now actually scans ext4 disks and reports a real result.** v2.2.1 kept the scan result on screen, which exposed that on an ext4 stick the scan had never really run — the stock disk monitor skipped every ext4 partition, the `fsck.ext4` tool wasn't linked in, and the page fell back to dumping a raw internal XML blob. The on-demand scan path now runs `e2fsck` on ext4 and the page shows a proper pass/fail verdict plus the real check log (never raw XML), and won't report "done" instantly off a previous run's stale status. (The mount-time auto-check keeps its skip, as before.)
- Built and compile-verified on the RT-BE96U (MCP variant). The second variant, the fan-out to the other four models, and on-device validation are still to come.

## v2.2.1 — Warden's block count survives reboots, "collecting since" fills in for every dataset, the USB health-scan result stays on screen, and a dead Security-Update panel is gone
- **Warden's "total blocked" count now survives a reboot and a firmware flash.** v2.1.6 stopped the count resetting on every routine firewall restart, but it still started over at zero after a reboot or a re-flash — the running baseline was kept in temporary storage that clears on boot. It now lives alongside Warden's block-list cache in persistent storage, so the total carries across reboots and firmware updates. Turning Warden off still resets it to zero (as does a factory reset). Writes are kept minimal — the stored total is only updated when the count has actually grown.
- **The Long-Term Storage "Collecting since" column shows a date for every enabled dataset, not just Devices.** Each dataset now stamps its own start date the first time it writes to durable storage, and the page shows it per row. (Datasets stored in RAM stay blank — RAM history is volatile by design; a row only shows a date once it's collecting to JFFS or USB.)
- **The USB Health Scanner result stays on screen.** After a scan finished, the disk panel refreshed itself and wiped the just-shown scan output almost instantly (it flashed for a fraction of a second). The result is now preserved across that refresh and remains visible until you run another scan or format the disk.
- **The stock "Security Update" panel is removed from the firmware page.** It was ASUS-cloud TrendMicro signature-update machinery that does nothing on the de-clouded build. Reaper's own update check is unchanged and already correct: the "Scheduled check" toggle and the "Check" button both drive the Reaper GitHub release check, never an ASUS/Merlin endpoint.
- Built + shipped on all five models (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), both variants each, all passing the 19-check verify gate (two new patch markers prove the Warden-persistence and Security-Update-removal fixes are inside every image), 2026-08-06.

## v2.2.0 — First-boot loop fixed for good, Gatekeeper internet-only works with a LAN DNS, USB tools find their home, and a de-cloud console cleanup
- **A quieter, cleaner console — three de-cloud leftovers removed.** The stock ASUS
  privacy-policy check no longer runs at all (it logged "Error fetching ASUS privacy policy"
  on every page — the policy is pre-signed and its endpoints are part of the removed cloud
  surface); the dashboard client list no longer makes *any* requests to the ASUS icon CDN
  (neither the per-device product-icon fetch, which leaked the presence and model of ASUS
  devices on your LAN, nor the icon-catalog refresh — the bundled icons are used, as for
  every other vendor); and three client-popup tooltip fields gained full HTML encoding
  including apostrophes (defense-in-depth from the August audit; the values involved come
  from the vendor database, not from attacker-controlled input).
- **The first-boot setup no longer ends in an endlessly reloading login window.** (Field
  reports on v2.1.6; the flaw was present in every build with the first-boot wizard and was
  still in v2.1.9.) On a factory-fresh or factory-reset box, the web server decided its
  landing page once at startup — while the password was still the default — and never
  reconsidered. After you set your custom credentials, the address `/` therefore kept
  serving the (already-completed) credential wizard, which correctly noticed it was done
  and went back to `/` — an infinite reload loop that made the interface unusable and drove
  users to reflash stock firmware. The landing decision is now made fresh on every request,
  and the wizard's exit goes straight to the dashboard, which is immune to the loop by
  construction. Existing affected boxes can escape the loop today by simply power-cycling
  the router and logging in with the new credentials — no reflash needed. Upgrading to this
  release also recovers a looping box on its own.
- **Gatekeeper "Internet only" now works on networks with a LAN-hosted DNS server.** (Owner
  field report 2026-08-06: a work laptop set to internet-only had no usable internet while
  every other device was fine.) Root cause: internet-only seals the device off from the whole
  LAN — including, on AdGuard/Pi-hole-style networks, the very DNS server the router's DHCP
  told it to use; with no resolver, "internet only" was internet in name only. The firewall
  rules now carve out exactly port-53 (and ARP) from restricted devices to the DHCP-advertised
  DNS server, and only when that server actually lives on the LAN — router-provided or public
  DNS setups already worked and are untouched, so the change is a structural no-op there.
  Everything else on the LAN stays sealed; blocked and quarantined devices are unaffected.
  One prerequisite worth knowing: the DNS server device itself must be an approved (full)
  device in Gatekeeper. Also fixed while in there: the teardown command buffer was 44 bytes
  too small, silently skipping the final chain cleanup and accelerator flush on every
  disable — found by compile-checking the rule generator, now sized with headroom. A build
  gate marker (`gk_same_net`) proves the fix is compiled into every shipped image.
- **The 2.4 GHz Preamble control now follows "Disable 802.11b."** Preamble is an 802.11b-era
  concept, so on the all-bands WiFi Professional page the Disable-802.11b control is now the
  master: setting it to *disable* forces the Preamble selector to its "Disable 802.11b" state
  and locks it (dimmed, not editable) — the same consistent pair the stock page always wrote —
  and switching back to *allow* unlocks it and restores your previous preamble choice (a queued
  preamble change is parked while locked, not lost). A box whose stored settings already held
  the disabled state with a leftover preamble value no longer shows a phantom pending change
  when the page opens. (Owner request 2026-08-05.)
- **USB disk tools get their own tab under USB Application.** The disk panel (drive info and
  usage, health scan, format, safely remove, and the badge marking which partition holds the
  long-term store) moved from the Long-Term Storage page to a new **USB Disks** tab — the first
  tab of the USB Application menu, next to the other USB services where it belongs. It had only
  landed on the storage page in v2.1.7 as the interim home when the Network-Map side menu was
  retired. The Long-Term Storage page (System Log) keeps just the store selection. Same proven
  backends; no translation changes needed. (Owner request 2026-08-05.)
- Built + shipped on all five models (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro),
  both variants each, all passing the 19-check verify gate — including new patch markers
  proving the first-boot and Gatekeeper fixes are inside every image — 2026-08-06.

## v2.1.9 — Device names unified (renames finally stick everywhere), flash-proof Traffic history, a USB disk panel, the siblings' PPPoE-1500 catch-up, a WAN-MTU rollback, and a code-audit hardening pass

> Version note: this rung went through two unpublished pre-release iterations
> before it settled. It was first cut as **v2.1.7**; an owner field report caught
> the WAN-MTU regression below, so it was respun as **v2.1.8** with the rollback.
> A full code audit of the Reaper sources then produced the hardening fixes in
> the last bullet, respun once more as **v2.1.9**. Neither v2.1.7 nor v2.1.8 was
> published — v2.1.9 is the release and carries everything below.

- **The WAN-MTU field no longer accepts 1508 (rollback of a v2.1.3/v2.1.5 over-reach).** The visible WAN MTU box only appears on automatic-IP / static-IP connections, where 1508 is not a valid MTU on a standard Ethernet WAN — yet the earlier PPPoE fixes had raised its limit to 1508, and it would accept and apply that value (field-reported on a DHCP line). The field is back to 1280–1500. Nothing is lost for PPPoE users: the PPPoE MTU/MRU fields still accept 1500, and the firmware raises the physical interface to 1508 **automatically and only for PPPoE** — a code sweep confirmed the PPPoE bring-up is the single place in the firmware that ever adds those 8 bytes, and every other connection type applies exactly the MTU you typed.
- **One master device-name list, everywhere.** Every page that shows a device — the Client List, the Network (Guest Network Pro) client views, the Devices page, Gatekeeper, Traffic's Top Talkers/Top Devices, Connections, the Wireless Log, and now the DHCP-leases log — resolves names from the same master store, with the same priority: your custom name first, the device's self-reported hostname only as a fallback. Renaming a device anywhere propagates to every other view on its next refresh.
- **The "my device names keep reverting" family of bugs is fixed — three root causes.** (1) On every boot the firmware pads the name records to a newer, longer format, but several maintenance paths — most notably *removing an offline client* — only understood the short format and silently **discarded every padded record when rewriting the list**: delete one offline device, lose all your custom names. These paths now understand both formats and pass through untouched records byte-identical. (2) A rename made on the **Devices page appended a duplicate record instead of replacing the old one** — pages that read the list front-to-back (Devices itself, Gatekeeper) kept showing the *old* name while others showed the new one, which is exactly the "rename doesn't propagate, then reverts" field report. It now replaces the record properly, keeps the device's group/icon data, and existing duplicates from the old bug self-heal on the first reboot. (3) The **stock rename popup saved the entire list from a snapshot taken at page load**, silently rolling back any rename made elsewhere (another tab, the Devices page, the app) since the page opened; it now re-reads the live list at save time.
- **Gatekeeper shows your names.** The Gatekeeper device lists used to prefer the hostname the device reports about itself over the name you assigned — the inverse of every other page. Your custom name now wins there too.
- **The DHCP-leases log gains a "Device Name" column.** The System Log → DHCP leases table showed only the raw hostname from the lease (whatever the device calls itself); it now also shows the unified device name beside it, so the leases view finally matches the rest of the UI while keeping the raw lease data visible.
- **Traffic Analyzer history now survives firmware flashes too.** v2.1.5 made history survive reboots; a firmware *flash* could still lose it — the flash process detaches storage mid-flight and the collector could write to a phantom mount point. The collector now verifies the store is genuinely mounted before writing, parks itself when the store vanishes, and re-attaches when it returns.
- **A USB disk panel on the Long-Term Storage tab.** Disk info, a health scan, format, and eject — the functions that previously lived only in the stock network-map side menu — are now on the Reaper storage page where the USB store is actually selected.
- **Sibling models: PPPoE MTU 1500 now accepted in the GUI.** The v2.1.5 GUI fix had only reached the RT-BE96U image: the WAN page variant these models actually ship lives under a build path the sibling port deliberately skipped, so BE86U/BE88U/GT-BE98/GT-BE98 Pro images through v2.1.6 still enforced the old 1492 cap (the backend accepted 1500 all along). The page is synced on all four siblings and the port process now syncs every shared page regardless of where it lives, so this class of gap can't recur. All five models also carry identical, fully in-step translation dictionaries as of this release.
- **The build gate now proves patches are inside every image.** Two new automatic checks run on every model and variant before an image can ship: a shared-code parity check against the primary branch (model-specific overlays respected — nothing is blind-copied between models), and a patch-marker check that greps the staged filesystem for each field-critical fix (and for forbidden leftovers like the old 1492 cap or the 1508 allowance). The gap class that shipped v2.1.5/v2.1.6 sibling images without the MTU fix is now structurally impossible to ship silently. (These checks promptly proved themselves: they caught that the GT-BE98 legitimately uses a different WAN page variant than the other four models — documented, not a defect — and they enforce the WAN-MTU rollback above.)
- **A full code audit of the Reaper sources, with the findings fixed.** Four parallel reviews (security, correctness, performance, code quality) plus a deterministic cross-model parity check. **No critical or high-severity defect was found**, and parity was perfect — every shared fix is present on every model, every model-specific difference is legitimate. The confirmed items were fixed and fanned out to all five models: three self-themed pages no longer get the stock page's CSS injected into them; the QoS-diagnostics page now carries the same anti-forgery token as the rest of the UI before running its diagnostic subprocess; the QoS page stops its background polling while its tab is hidden; DHCP reservations and pool edits now store the exact address that was validated (not a lenient variant); an uninitialised read in the boot-time client-list normaliser is fixed; deleting a client can no longer drop an over-long neighbouring record; plus small consistency/cleanup items. Two cosmetic/latent items and three cross-page refactors were deliberately deferred. Full detail in `CODE-AUDIT-2026-08-05.md`, which is **not published in this repo** — it lives in the private working tree.
- Built + shipped on all five models (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), both variants each, all passing the 19-check verify gate, 2026-08-05.

## v2.1.6 — Firmware-update notifications, the dashboard shows your real IPv6, and Warden/watchdog field fixes
- **The router can now tell you when a Reaper update exists (opt-in, notify-only).** Every Reaper release shares the same Merlin base number (3006.102.8), so the stock update check — which compares only that number — could never see a Reaper update. The check now reads a Reaper-published manifest on GitHub instead: it knows your model *and* your variant (Standard vs AI Advisor, so it never offers the wrong image), compares real Reaper versions, and on a match shows a crimson "New firmware available" badge on the dashboard plus the release note on the firmware page. It is **off by default** (`firmware_check_enable` stays 0, in keeping with the de-cloud posture — the only endpoint it ever talks to is the Reaper GitHub tree, and only when you enable it or press Check). It never downloads or flashes anything by itself.
- **The dashboard shows your real WAN IPv6 address instead of a `fe80::` link-local.** On the most common IPv6 setups (native / DHCPv6 with prefix delegation) the ISP delegates a prefix and the router's global address lands on the LAN bridge — the WAN interface itself carries only a link-local `fe80::` address. The dashboard's Internet card fell back to displaying the gateway/link-local in that case; it now falls back to the LAN-bridge global — the same source the stock IPv6 status page uses — and never presents a `fe80::` address as the WAN address (the gateway keeps its own line, where `fe80::` is normal and correct).
- **Warden's "total blocked" counter no longer resets behind your back.** The counter was read from a live firewall rule that gets rebuilt on every routine firewall restart (any WAN event, VPN change, etc.), so the UI total kept snapping back to zero. The count about to be flushed is now banked into a running baseline first; the total accumulates across firewall restarts and resets only when you deliberately reconfigure/disable Warden or reboot. The feed checkboxes also gained a note explaining that overlapping feeds are merged and de-duplicated into one block set — enabling several feeds never double-blocks or bloats matching.
- **"B/G Protection" is removed from the all-bands Professional page.** The control never worked: the Broadcom driver bring-up force-resets it to Auto on every wireless restart whenever the 2.4 GHz mode is Auto (the default, and effectively the only sane choice on Wi-Fi 7) — a stock firmware behavior, not something Reaper broke. Rather than ship a knob that silently ignores you, the row is gone.
- **No more phantom "wan-gw FAILURE" from the health watchdog.** If your ISP's first hop filters ping (many ONTs and PPPoE gateways do), the `rwatch` watchdog flagged a WAN-gateway failure on every probe while the connection was actually fine. A failed ping is now corroborated against the router's own WAN state: if the WAN is up, it logs a one-time informational note instead; a real outage still alarms.
- **Two menu labels render correctly again (Russian, Turkish).** The Russian "Administration" menu entry showed a literal `&shy;` on stock pages (the stock menu renderer emits labels as plain text, so HTML entities appear raw); it and a Turkish label with the same latent issue now use plain characters.
- Built + shipped on all five models (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), both variants each, 2026-08-05.

## v2.1.5 — Field-report fixes: PPPoE 1500 works from the GUI, first-boot page self-recovers, Traffic Analyzer history survives reboots
- **The 1500-byte PPPoE MTU (RFC 4638) can now actually be set from the GUI.** The v2.1.3 change raised the limits on a WAN page variant that does not ship on these models — the page the firmware actually installs still enforced the old 1492 cap and even silently knocked a hand-entered 1500 back down to 1492 on apply. The shipped page now accepts PPPoE MTU/MRU up to 1500 (WAN MTU up to 1508) and only steps in when you have deliberately lowered the WAN MTU below 1500. This explains the field pattern exactly: boxes flashed over from stock/Merlin kept their saved 1500 (applied at the service level, where it always worked), while factory-reset boxes had to re-enter it through the GUI and were blocked.
- **The first-boot credential page can no longer reject everything you type.** Field reports described a factory-reset box whose initial setup "would not accept anything" for the new username and password. Root cause: if that page is ever shown when the admin password is *already* set — a stale or back-navigated copy of the page, or an earlier submit whose success confirmation never reached the browser — every further attempt was doomed to the same generic error, with no way out short of restoring stock firmware. The page is now self-recovering: it leaves on load if the credential step is already done, and if a submit is rejected it re-checks the router's live state — when the password did in fact apply, it simply continues to the Wi-Fi step instead of looping the error.
- **Traffic Analyzer history now genuinely survives reboots on both storage options.** With storage on **USB**, history was lost on *every* reboot: the collector looked for its database once at startup — before the USB stick had mounted — silently fell back to RAM, and an hour later overwrote the previously saved history with an empty file. It now waits for the store to appear (retrying for up to 15 minutes), restores the saved history when it does, and will never overwrite a database it did not first load (an at-risk file is preserved as `rtraf.db.prev`). With storage on **JFFS**, the boot-time restore always worked, but saves were hourly — an unclean reboot (power pull, watchdog) could drop up to an hour of recent history, which read as "not persistent." USB now saves every 15 minutes (no flash-wear concern there); JFFS stays hourly to protect the router's NAND.

Built + shipped on all five models, both variants each, all passing the 17-check verify gate — the first release produced by the new parallel per-model build fleet.

## v2.1.4 — Factory-reset lockout fixed, WireGuard peer-row polish, OpenVPN version label corrected
- **Factory reset no longer strands you at the credential step.** On a factory-fresh box, logging in with the default admin/admin could land you on the stock ASUS "Change the router login password" page, which then collided with Reaper's own first-boot credential page — the second attempt failed with "Could not apply credentials" and left you unable to continue (recoverable only by restoring the stock firmware). Reaper now routes a default-password box straight to its single themed first-boot page, so the credential change happens once and applies cleanly. Reported on the GT-BE98; the fix is shared code and applies to every model.
- **WireGuard peer list — the edit control is reachable and centered.** On the VPN client peer list, the three-dots edit toggle was cramped against the delete/export buttons and could clip off the right edge of the view; it is now centered in its circle with room to spare, and the action buttons no longer run off-screen. (This also brings the siblings up to the earlier WireGuard peer-list icon fixes, which had not reached them.)
- **OpenVPN now reports its real version (2.7.5).** The 2.7.5 update shipped in v2.1.2, but the version string the router displayed stayed "2.7.4": a stale generated build file left the label frozen at the old value even though the running binary was already 2.7.5. The label is now regenerated correctly and reads 2.7.5 — a display correction only, the code behavior was unchanged.
- Built + shipped on all five models (RT-BE96U + RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro), both variants each, 2026-08-04.

## v2.1.3 — Connections "Quick Look", baby-jumbo PPPoE, a stored-XSS fix, and UI polish
- **A stored cross-site-scripting hole in the stock client list is closed.** A device whose name or DHCP-hostname contained an apostrophe rendered broken on the stock Network Map client list — and the same flaw was a reachable stored XSS: the stock renderer placed the name in a single-quoted HTML attribute and encoded `& < > "` but not `'`, so a crafted name could break out of the attribute on a page the authenticated admin views. The name is now additionally apostrophe-encoded at the single point it is prepared, fixing both the display garble and the injection at once. Reaper's own Devices page was already safe.
- **Connections page — a "Quick Look" default view.** The Connections page now opens on a simple at-a-glance list — device name, local IP, remote IP:port, an internal-vs-external badge, protocol and TCP state — resolving device names from the client list rather than showing bare IP addresses. The existing live flow explorer is retained as "Advanced" (now with a Pause option, and the device name + connection state in its detail panel); a single slider switches modes and your choice is remembered.
- **Baby-jumbo PPPoE MTU (RFC 4638).** The WAN GUI now allows a 1500-byte PPPoE MTU/MRU (with the parent interface raised to 1508) for full-fibre lines that support it, instead of the usual 1492. It is opt-in — the nvram defaults are unchanged, so existing PPPoE users are unaffected.
- **Three UI touch-ups.** The all-bands Wireless Professional page no longer prints the raw nvram variable name beneath each setting; the AI Advisor's intro sentence is no longer truncated ("…read this router's **status and configuration.**"); and the dashboard radio tiles show the SSID in its real mixed case instead of all-caps.
- Built + shipped, both variants, 2026-08-03.

## v2.1.2 — Asuswrt-Merlin 3006.102.8 carry-forward
- **The fixes from the final Merlin 3006.102.8 release are folded in.** Reaper's base is pinned to the 3006.102.8 beta; this release carries forward the fixes Merlin landed between that beta and the final 3006.102.8 / 3006.102.8_2 production releases. There are no Reaper feature changes in this rung — it is purely an upstream carry-forward.
- **OpenVPN updated to 2.7.5.** This is the 2.7 line, which removes some long-deprecated server options. If you run an OpenVPN *server* with an older configuration, confirm it still connects after updating.
- **Security and package updates.** Dropbear (SSH) updated to 2026.94, a strongswan build fix (a missing executable), and a miniupnpd update; the default UPnP SSDP advertisement interval is now 900 s.
- **IPv6 address handling corrected.** The router now reports the correct IPv6 prefix length for the LAN address and clamps a delegated prefix to /64 where appropriate (mostly affects non-SDN / non-multilan setups; largely inert on this model). A custom DDNS update now also sets the IPv6 record on success.
- **Web-UI fixes carried over.** The client list now redraws incrementally instead of rebuilding the whole table, DHCP-reservation export works on iOS devices, the Traffic Analyzer no longer depends on the (removed) DPI engine to be available, and an obsolete USB-modem tweak was dropped.
- Carried as upstream commits with their original authorship preserved. Not carried: changes that don't apply to this model (a UI4-only popup, an OpenSSL bump for a different SoC, a sibling build-profile fix, and minor stock-page chart cosmetics).
- Built, both variants, 2026-08-03.

## v2.1.1 — Localized error messages, defense-in-depth hardening, and three UI fixes
- **The last hardcoded English is gone.** About three dozen error messages on the Devices and AI Advisor pages (e.g. "invalid MAC address", "the reservation store is full", "incorrect code") were shown in English regardless of your language; they now resolve through the translation dictionary in all 25 languages, with the English text kept as a safe fallback.
- **Two AI Advisor internals made structurally safe.** The Advisor daemon's secret-redaction — which strips passwords and keys from anything it returns — is now applied at the single point where every tool's output leaves the daemon, instead of tool-by-tool, so any future tool is covered automatically. And when a tool's output is too large to fit and gets truncated, the daemon now always returns valid JSON with a truncation marker rather than a cut-off response.
- **Extra escaping on three pages.** The Connections, QoS Diagnostics and QoS pages now pass system-supplied strings (port names, flow addresses, class names) through the same escape helper the other pages use — defense-in-depth; there was no reachable issue.
- **The Warden threat/geo block-lists load much faster.** Large feeds were added one address at a time — one process per entry — on every refresh; they now load in a single batched operation, with the old per-entry path kept as an automatic fallback if a malformed entry appears.
- **Three pages fit the window properly.** The Connections, QoS Diagnostics and all-bands Professional pages sat shifted to the right and could run off the edge of the frame; they now fill and left-align like every other Reaper page. The Connections page also gained a clearer **"QoS Class"** column header (was just "Q") and larger page and flow-detail titles.
- **Channel Lock now warns first.** On the Wireless Quality page, locking a channel restarts that radio (about a 20-second client drop on the band) exactly as unlocking does; Lock now shows the same Continue / Cancel confirmation that Unlock already had.
- Built + shipped, both variants, 2026-08-02.

## v2.1.0 — Pre-release code review, a hardening pass, and three more fully-translated pages
- **A full pre-release code review of every Reaper-authored component — no critical or high-severity issue found.** Six independent reviewers swept the web-server handlers, the background daemons, and the pages across six dimensions (security, memory/handle leaks, dead code, bloat, correctness, and privacy). The code came back clean of any reachable exploit or leak; the review's confirmed items are fixed in this release and the remainder is recorded in the backlog.
- **Hardening fixes applied.** Several admin-page JSON fields (a QoS-diagnostics value, the Advisor's saved client address, a couple of device band labels) are now escaped consistently, so an unusual stored value can never malform a status response. The live Connections feed's read of the flow accelerator is now single-flighted, so two open tabs can't pile concurrent reads onto that kernel surface. The Wireless status endpoint now carries the same anti-forgery token as the rest of the interface (it launches a short-lived helper per radio, which a background page should not be able to trigger). The Gatekeeper enable-time device snapshot now takes the same lock its sibling writer uses, and some dead code was removed. One developer device address left in a source comment was scrubbed.
- **The accelerator health probe is now opt-in.** The watchdog's check of the hardware forwarding pool — which reads a kernel accelerator file every few minutes — is now off by default and enabled with a single setting. The everyday probes (gateway reachability, loopback DNS, and the Warden self-lockout canary) stay on by default.
- **Three more pages fully localized.** The Connections, QoS Diagnostics, and all-bands Professional pages still carried hardcoded English; 132 strings across them are now translated into all 25 languages, and fourteen previously English-seeded interface labels were given real translations. No behavior change — localization only.
- Validation build (both variants) 2026-08-02.

## v2.0.8 — QoS Diagnostics dropdown fix + wording and localization touch-ups
- **The QoS Diagnostics port selector stays open now.** The port dropdown was being rebuilt on every refresh tick, which snapped it shut before you could pick a port; it is now rebuilt only when the port list actually changes (and never while you have it open), with the current selection kept in place.
- **"Wireless Diagnostics" is now "Wireless Quality," and a Devices label is corrected.** The Wireless tab was renamed to Wireless Quality across all 25 languages, and a Devices-page label that read "Network legible" is corrected to "Network Ledger" (each language had faithfully translated the typo's apparent meaning).
- Built + shipped, both variants, 2026-08-02.

## v2.0.7 — QoS Diagnostics reliability
- **The QoS Diagnostics page now reads the hardware traffic manager reliably.** It previously reached the accelerator through a shell alias that existed only by way of an untracked helper a rebuild could silently drop, so on some builds the page came up empty; it now calls the accelerator shell directly using the session id the router writes at boot. The page's live rate and drop figures are also now aware of the hardware's 32-bit byte counters wrapping (observed about every 15 seconds at ~2 Gbps), which had caused periodic zero-rate ticks; a counter reset is discarded rather than shown as a spike.
- Built + shipped, both variants, 2026-08-02.

## v2.0.6 — Connections: a live flow explorer with hardware-acceleration insight
- **The Connections page is now a live flow explorer.** It replaces the old list (source / destination / port / state only) with a per-flow view drawn from the router's Runner flow accelerator. For every active connection it shows source and destination, protocol, whether the flow is forwarded in hardware (the Runner) or by the CPU — with a real per-flow hardware-vs-CPU percentage split — plus the egress queue, DSCP, live throughput, total bytes, and true connection age. Summary cards show how many flows are hardware-accelerated and the overall hardware-vs-CPU forwarding split; filters narrow to accelerated or CPU-path flows, and a detail panel expands any flow.
- Live polling (500 ms – 4 s) runs only while the page is open. Connection age is tracked continuously by the resident traffic collector, so it stays accurate even for flows that started before you opened the page.
- The stock connection page is retained unchanged as a fallback.
- Built + shipped, both variants, 2026-08-01.

## v2.0.5 — Hardware QoS Diagnostics
- **New "QoS Diagnostics" page** under Traffic Manager (right of the QoS tab) — a live view of the router's hardware traffic manager (the Runner/XRDP egress scheduler). Per queue it shows live occupancy, drop rate, an estimated delay, the scheduling discipline (strict-priority / weighted round-robin) and weight, the AQM algorithm and the shaper rate, plus per-queue occupancy and drops graphs and a selected-queue detail card. It reads the accelerator directly (the on-box bdmf shell) — including occupancy, which the vendor CLI can't report — and adapts to your QoS mode: a single shaped queue under Hardware PI2, or the full weighted scheduler under HW Classful. A port selector exposes the per-port (WAN upload / LAN download) schedulers.
- Fast polling (250–500 ms) runs only while the page is open; the background collector stays at its normal cadence. Estimated delay is derived (backlog ÷ shaper rate); drops are the combined tail+AQM counter.
- Built + shipped, both variants, 2026-08-01.

## v2.0.4 — Safer out of the box: Wi-Fi Protected Setup off by default
- **WPS is now off by default.** On a fresh install or factory reset, Wi-Fi Protected Setup (the push-button / PIN pairing feature) no longer starts enabled. WPS — especially its PIN method — is a long-standing proximity attack surface, and Reaper's goal is that only physical access should be able to compromise the router; you add devices with the Wi-Fi password or a QR code instead. It remains a one-click toggle in the GUI for anyone who wants it.
- **UPnP master switch off by default.** The global UPnP flag now matches the per-WAN setting (which was already off), so automatic port-opening stays fully closed out of the box — belt-and-suspenders, with no change for anyone who wasn't already using UPnP.
- A full factory-default audit confirmed everything else unneeded is already off or not built: remote web admin, SSH, Telnet, WAN ping, FTP, media server (DLNA), DDNS, guest network, SNMP, custom-script execution, remote logging and IPv6 all default off, and TrendMicro DPI / AiProtection, LLTD, AiCloud/WebDAV, IFTTT and Alexa are compiled out entirely. USB-drive auto-sharing and the roaming assistant were deliberately kept at their defaults.
- Built + shipped, both variants, 2026-08-01.

## v2.0.3 — One Wi-Fi "Professional" page that fits every router
- **The all-bands Professional page now builds itself from your router's actual radios.** It previously assumed exactly three bands (2.4 / 5 / 6 GHz), so on a four-radio router like the GT-BE98 the fourth radio simply didn't appear. The page now reads the real radio list from the router and generates one column per radio, labeled by its frequency band — and a router with two same-band radios is labeled clearly (e.g. "5 GHz-1" / "5 GHz-2"). Per-band settings and their options follow each radio's band, so every control lands on the right radios automatically.
- **Tidier, easier-to-read layout.** The setting fields were far larger than the values they held; they're now compact with values centered, the table centered in the window, and the dropdown lists centered too — easier to track across bands and leaving room for four-radio models.
- Built + shipped, both variants, 2026-08-01.

## v2.0.2 — File sharing signs in properly, cleaner share names, faster updates
- **SMB file sharing now signs you in from a clean boot.** After the file server itself was fixed in v2.0.1, account-mode shares still refused *every* login: the password database came up empty on each boot, so Windows quietly fell back to a guest session and returned a cryptic "Encryption is not supported for guest access" error. The cause was that the boot-time step which registers each share account was calling the Samba password tool by a path that doesn't exist on this build (the tool moved location between Samba versions), so no account was ever written. It now calls the correct path, and your username and password work on the first try after any reboot.
- **A login prompt instead of a cryptic error.** When a computer connects without stored credentials, an account-mode share now asks for a username and password like any normal network drive, instead of silently dropping to a guest session and failing.
- **Cleaner share names.** A share is now named for its folder (e.g. `reaper`) instead of the old `folder (at DISK)` form — the spaces and parentheses in that name broke command-line access. The disambiguating "(at DISK)" suffix is kept automatically only when two disks hold a folder of the same name. (A per-router toggle still lets you choose the old form.)
- **~11 seconds off every firmware update.** A shutdown step that briefly power-cycles the LAN ports (to nudge clients into renewing their address) was already skipped on a normal reboot, but not on a firmware update — so every flash sat idle for ~11 seconds. It's now skipped on updates too.
- **Channel-quality alert threshold is tunable.** The passive channel monitor's "degraded" trigger — previously fixed at 20% undecodable airtime — can now be adjusted live via the `rchq_degraded` setting, with no rebuild and no restart needed.
- Built 2026-08-01, both variants.

## v2.0.1 — De-clouded, the file server starts again, quieter logs
- **The ASUS cloud connector is removed.** The ASUS AWS-IoT client — which carried off-network ("remote") ASUS-app access, ASUS-account binding, and ASUS-cloud push — was still compiled in and respawned at boot even after the earlier phone-home cleanup (a build config-generator quietly re-added it). It and the paired account-binding surface are now excluded from the build entirely. AiMesh and local-network app access are unaffected; only ASUS-cloud remote features are lost.
- **File sharing starts again (Samba 4).** v2.0.0's move to Samba 4 shipped a file server that never actually started — the daemon exited on every boot because its private libraries weren't on the loader search path and two runtime directories were missing, so Windows reported "can't find the path." The packaging is fixed and `smbd`/`nmbd` now start on boot. The Samba protocol dropdown was also relabeled to match Samba 4 (SMB2 only / SMB2 + SMB3 / SMB3 encrypted), and the obsolete SMB1 option removed.
- **A benign kernel debug flood is silenced.** A stock Broadcom flow-accelerator debug line (`blog_get_dstentry_by_id: match fails`) could flood the system log in bursts on this build, because its logger can't filter by severity. The harmless message is now gated off at the source. *(Flip the source define to re-enable it for debugging.)*
- Built + shipped, both variants, 2026-08-01.

## v2.0.0 — Security-hardening milestone: two full code audits, fixes applied
- **What 2.0.0 is.** This release marks a comprehensive security review of the whole firmware. Two end-to-end audits were run — one over all Reaper-authored code, and a second over the inherited ASUS/Merlin open-source code that Reaper ships — and the issues they surfaced were fixed. No critical or high-severity flaw was left open. The firmware base is unchanged (still Asuswrt-Merlin 3006.102.8); this release is about correctness and safety, not new features.
- **The web interface no longer trusts device-supplied names.** A device on your network can set its own hostname, and several admin pages displayed those names (and Wi-Fi/VPN/USB/mesh names) without neutralizing them first — so a malicious name could, in principle, run script in your browser when you opened the client list or a related page. Every one of those display points now encodes the text so it is shown, never executed — covering the dashboard and network-map client lists, the client picker used across many pages, the OpenVPN/WireGuard status pages, the AiMesh topology view, and the USB storage pages.
- **A malicious USB stick can no longer run commands as root.** The auto-mount path built a system command from a disk's volume label but allowed characters a label should never contain; a specially crafted label could have executed arbitrary commands when the stick was inserted. Labels are now restricted to safe characters.
- **Hardened the internal config database and the VPN pages against injection and overflow.** Values stored in the on-device statistics database are now escaped correctly; the VPN-profile page's fixed-size buffers are bounded to their real size; and the OpenVPN config-upload endpoint accepts only its own settings instead of any value.
- **Stronger request protection and safer defaults.** The Diagnostics and Warden "live status" tools now require the same anti-forgery token the rest of the interface uses, so another web page can't trigger them in the background. Outbound TLS made through the internal helper now verifies the server certificate against the shipped trust store and refuses rather than connect blindly. Threat-blocking now flushes the hardware flow cache so a newly blocked address is dropped immediately instead of after existing connections age out. JSON responses are served and encoded correctly.
- **Known limitations, stated plainly.** The bundled Samba is on an end-of-life branch (no reachable exploit found; a maintained-branch plan is tracked). The AiMesh config-sync and network-discovery services ship as closed vendor binaries and could not be source-audited. A full finding-by-finding status list is in the audit reports.
- Built + shipped on the RT-BE96U, both variants, 2026-07-31.

## v1.9.9b–c — Set every Wi-Fi band on one page, apply once
- **The Professional wireless page now shows all three radios at once.** Where the stock page let you configure one band at a time — each change forcing its own Wi-Fi restart — the Professional tab is now a single page laying 2.4, 5, and 6 GHz side by side. Set anything across all three bands and press **Apply all** once: only the settings you actually changed are written, and every radio restarts together a single time instead of once per band. Settings that don't apply to a given band are shown but disabled, so the full shape of each radio stays visible. *(The classic per-band page is retained unchanged — Region and the wireless scheduler still live there. New on-page text is English for now, with translations to follow.)*
- **SSID visibility and client isolation were kept off this page.** On this hardware the main network is served through a software-defined-network profile, so the radio-level "Hide SSID" and "AP isolation" switches only ever affected an internal interface — never the network you actually join, so toggling Hide SSID here didn't hide the SSID. Those controls stay on the General Wireless and Network pages, where they act on the real SSID.
- Built + shipped on the RT-BE96U, both variants, 2026-07-31.

## v1.9.9a — Wireless Diagnostics: clearer Unlock, and scanning the band you're on
- **Unlocking a channel now warns first.** Locking or unlocking a channel restarts that radio, dropping every client on it for about 20 seconds — which can look like the router has frozen. The **Unlock** button now asks for confirmation and explains the brief drop before proceeding. (Per-frequency restart isn't possible on this platform, so the radio restart is unavoidable.)
- **Auto Scan no longer stops after a single channel when you scan your own band.** Every channel the scan tests briefly restarts the radio; if your browser was on the band being scanned, that restart dropped your connection and the scan gave up after the first channel. The scan now tolerates those short reconnection gaps and works through the whole band. It is still cleanest to run a scan from a wired client or a different band.
- Built + shipped on the RT-BE96U, both variants, 2026-07-31.

## v1.9.9 — Wireless Diagnostics: Auto Scan & Capture made reliable
- **A stalled job no longer blocks the tools for minutes.** If a previous scan or capture ended abnormally — for example, interrupted by a Wi-Fi restart — a leftover marker could make every new Auto Scan and Targeted Capture report "busy" and leave their Start buttons disabled for up to ten minutes. The page now checks whether the earlier job is genuinely still running and clears a stale marker automatically, and a capture that can't start now shows the reason instead of silently doing nothing.
- **"Apply Best Channel" names the band you scanned.** The confirmation now shows the actual band and channel being pinned instead of always reading "6 GHz." The channel was already applied to the correct radio; the wording just made it look as though only 6 GHz was ever targeted.
- **Quad-band clarity.** On models with two 5 GHz radios, the band selectors now tell them apart instead of listing two identical "5 GHz" entries.
- Built + shipped on the RT-BE96U, both variants, 2026-07-31.

## v1.9.8 — Add-on menu fix, Warden persistence disclosure, change auditing, full localization pass
- **Third-party add-on menu links open correctly.** When an add-on such as scMerlin adds a "Help & Support" entry that points to an external site, the settings shell now opens it in a new browser tab instead of silently redirecting the frame to the Network Map. The same-origin iframe protection is unchanged — only genuine off-site menu links are affected.
- **Warden tells you when protection won't survive a reboot.** If Reaper Warden is enabled but `/jffs` is disabled or read-only, its threat/geo feed cache can't be saved: enforcement still runs from RAM, but there's no cross-reboot or no-internet-boot protection. The Warden page now shows a clear banner when this is the case, so the gap is visible instead of silent. (Disclosure only — by design the cache stays on internal flash, which must restore before the firewall arms.)
- **Change auditing.** Turning a Reaper feature on or off, or changing its settings, now writes a structured entry to the System Log — covering Gatekeeper (device-access changes, enable/disable, config), the Wireless channel monitor, and the Devices/Storage actions. These flow to remote syslog and the optional syslog storage dataset, giving an at-a-glance record of what changed and when.
- **Full 24-language localization pass.** The Devices, Long-Term Storage, and Warden pages — plus a handful of dashboard and QoS strings — were English-only in every language. All 219 remaining strings are now translated into the 24 supported languages; English remains selectable. (Machine-assisted; native review is still pending before public release.)
- Built + shipped on the RT-BE96U, both variants, 2026-07-30.

## v1.9.7 — Traffic Analyzer accuracy (per-network + the router's own traffic) + dashboard client-list
- **The By-Network panel now reconciles with the live WAN chart.** With the flow accelerator on, the Traffic Analyzer only credited bytes to a network or a device when it could pair the upload and download halves of a connection — so **traffic the router itself generates** (the built-in speed test, DNS, firmware checks, the latency probe) was counted on the WAN line but dropped from every per-device and per-network view, and the By-Network total (br0) never matched the WAN chart. The collector now attributes each flow straight from its own LAN-side interface, and locally-terminated router traffic appears under a new **"Router"** row — so By-Network + Router + clients add up to the WAN line, and a client's download always lands on its network even when the return path isn't paired. Per-device client accounting is unchanged. *(This is the IPv4 path; the separate per-client IPv6 limitation is unchanged and only affects IPv6-enabled lines.)*
- **Dashboard "Clients" card.** The **View List** button now takes you to the full **Devices** page instead of a small in-place popup, and the client list grows to fill the lower part of its card instead of leaving an empty gap.
- Built + shipped on the RT-BE96U, both variants, 2026-07-30.

## v1.9.6 — Dashboard readability, Warden country picker, status at a glance
- **Security Posture now covers Gatekeeper and Warden.** The dashboard's Security Posture card gained rows for **Gatekeeper** (device access control) and **Reaper Warden** (threat/geo firewall), each showing enabled/off at a glance alongside the existing posture checks.
- **Warden country blocking is now a searchable checklist.** Choosing which countries to block moved from a fiddly multi-select list box to a **searchable checkbox grid** — type to filter, tick the countries you want, save. Any country codes the firmware doesn't recognize are still preserved on save.
- **USB storage shows up right after a boot.** The dashboard's USB tiles render once when the page loads, but USB drives don't mount until ~40–50 s into boot — so a freshly rebooted router showed no USB until you reloaded. The dashboard now re-polls USB status for the first ~90 s after load, so the drives and the storage ring fill in on their own.
- **Client list is easier to read.** The per-client detail text on the dashboard was small and grey; it's now larger and brighter with more card contrast.
- **System Info "Features" row reflects the real build.** The feature list now advertises Reaper's own packages — Gatekeeper, Warden, the Devices manager, unified storage, and the health watchdog — alongside the ones already listed.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.9.5 — First-boot: default credentials can no longer slip through
- **A factory-fresh router always forces you to set an admin username and password.** After the Reaper dashboard became the post-login landing page, a factory box could reach the interface on the default `admin`/`admin` without being sent through the forced credential-change step — the dashboard carried neither of the two enforcement paths the stock and Reaper first-boot flows rely on. Both the server-side post-login redirect and an early dashboard guard now send a default-credentials box to the first-boot setup page before anything else renders. The check only fires while the credentials are still default, so a configured or upgraded router never sees it.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.9.4 — Devices page: Wi-Fi clients no longer mislabeled "Wired"
- **Wired vs wireless is now decided by the bridge, not a guess.** The Devices page had been calling a client "Wired" whenever it wasn't in the Wi-Fi association list — but that list intermittently omits Wi-Fi 7 / 6 GHz / MLO stations, so real Wi-Fi clients were shown as Wired. The page now reads the LAN bridge's forwarding table to see which port (and which radio's band) a device was actually learned on, so wired and wireless — and the band — are classified correctly. It never downgrades a confirmed Wi-Fi client on a stale entry.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.9.3 — Devices page: Wi-Fi 7 multi-link devices shown as one
- **An MLO client is now a single device, not several.** With Wi-Fi 7 Multi-Link Operation, the driver reports each of a device's per-band links as its own address-randomized, lease-less entry, so a single laptop or phone could appear as several "Private address / No lease" rows. The Devices page now uses the driver's link-to-device mapping to fold those links into one device row showing its combined bands (e.g. "MLO · 5+6 GHz"). No effect when MLO is off.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.9.2 — Devices page: MLO awareness + an offline-device display fix
- **Multi-Link (Wi-Fi 7) links are labeled, not flagged as problems.** Before the full row-merge (v1.9.3), MLO clients' extra per-link addresses surfaced as alarming "Private address / No lease" rows. The page now detects when MLO is active and labels those links "MLO · <band>" with an explanatory tooltip, and stops counting them as unnamed / randomized / needs-attention.
- **Offline devices show a clean connection cell.** A never-seen or offline device printed a literal dash artifact in the Connection column (an escaping slip); it now renders correctly.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.9.1 — Device Identity Manager (Rung B): choose where long-term history lives
- **A Storage tab to pick where opt-in history is kept.** A new **Storage** page (under System Log) lets you select a durable location — **RAM**, **JFFS**, or a **USB** dot-directory — for the opt-in history datasets (devices, traffic, health-watch, channel-quality, syslog mirror), with per-dataset toggles and a health line. No new data store and no new background service are introduced; it simply directs the existing writers. The Traffic Analyzer's own storage selector becomes a read-only pointer to this one page, so there is a single place that controls where data is written.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.9.0 — Device Identity Manager (Rung A): one place for every device
- **A new "Devices" page that unifies what ASUS scatters.** ASUS keeps a device's identity across several separate places — its custom name, its DHCP reservation, its Gatekeeper access state, and its live presence (DHCP leases + address table + Wi-Fi association). The new **Devices** page (its own left-nav section, between USB Application and System Info) correlates all of them **per MAC** into one rounded view: inline rename, a pool-aware reservation ("Pin") dialog that warns when your DHCP pool is tight, a Gatekeeper state per row, an attention card for orphaned / duplicate reservations and pool exhaustion, filter chips and search, and a 24-hour traffic figure per device with a deep link to the Traffic page. Every change is a careful read-modify-write that preserves the other fields of each record — no sixth store is created — and presence is always computed from leases + address table + Wi-Fi, so it works even with Gatekeeper off. *(New page text is English-seeded across all 25 languages; translations to follow.)*
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.8.9 — WireGuard peer list: usable buttons, unclipped dialog
- **The peer-row buttons are visible again.** On **VPN Server › WireGuard**, the per-peer edit / QR / trash controls rendered as solid red rectangles — a Reaper button-recolor rule had overwritten the sprite-based icons. They are back to white glyphs on a crimson tile.
- **The peer-edit dialog no longer runs off-screen.** Expanding "More Settings for Site to Site Usage" grew the popup past its frame with no way to scroll to the rest; the dialog now refits when a section expands or collapses. *(That section's title, previously hard-coded English, is now translated.)* *(Metal-validated on hardware; the VPN pages can't be exercised in the mock.)*
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.8.8 — Warden: LAN-lockout fixes, persistence that actually works, and a new health watchdog
- **A Warden feed update can no longer lock your LAN off the internet.** A field incident traced to the scheduled threat-feed refresh: one feed (FireHOL level-1) includes private/bogon ranges (192.168/16, 127/8, …), which Warden ingested and then dropped, cutting all new LAN traffic until a power cycle. The updater now filters reserved/private ranges (IPv4 and IPv6) from every list it ingests, and the firewall chain order is rebuilt so the structural anti-lockout rules (loopback, DHCP, established connections, your allow-list, the LAN return path) always come **before** any feed or geo drop.
- **Warden's blocklist now survives a reboot.** The cache-save step had been calling `ipset save` in a way that silently wrote an empty file, so restoring on boot never actually worked; saves are now per-set and only non-empty caches are kept — so protection persists across reboots as intended. Entry validation was also tightened (bad country codes / CIDRs are rejected and logged instead of silently mangled).
- **New: `rwatch` health watchdog (on by default).** A lightweight probe runs every 5 minutes — a first-hop WAN ping (no external hosts), a loopback DNS check, a Warden "canary" that verifies your own LAN IP never matches a block set (re-applying the rules and logging a CRITICAL event if it ever does), and a check for the silent accelerator-wedge signature the stock firmware has no watchdog for. State transitions are written to the system log, and the first failure dumps bounded diagnostics to JFFS for later inspection.
- **Hardware QoS re-apply is now idempotent** — it skips a live-queue rewrite when the configuration hasn't changed, avoiding needless disruption.
- Built + shipped on the RT-BE96U, both variants, 2026-07-29.

## v1.8.7 — Reaper Warden: IPv6 dual-stack + per-country block stats
- **Warden now protects IPv6 as well as IPv4.** The threat/geo firewall gained a parallel IPv6 stack — v6 threat-feed and country sets, v6 firewall chains, v6 CIDR validation, Spamhaus DROPv6 and per-country IPv6 ranges, and v6 anti-lockout for link-local / ULA / your delegated prefix. Manual block/allow entries are routed to the right family automatically.
- **New: Top blocked countries.** Each blocked country now has its own firewall rule and packet counter, so the Warden page shows a live **Blocked-hits** tile and a **Top blocked countries** card (refreshed every 30 s) — you can see which countries are actually hitting your router. The page wording was tightened, with an explicit "not a sole defense" caveat you can dismiss.
- **Full translation.** The complete Warden string set is now translated across all 24 non-English languages (was English-seeded).
- Built + shipped on the RT-BE96U, both variants, 2026-07-28.

## v1.8.6 — Independent review of the audit remediation: clean, plus five hardening tightenings
- **Two independent adversarial code reviews — one of the v1.8.4/v1.8.5 audit fixes, one a fresh sweep of the Reaper-authored subsystems — found no live bugs, no security holes, and no performance regressions.** That is the sign-off on the whole audit-remediation arc below: the fixes landed cleanly. Each review verified every candidate against the source before reporting it, and the five low-risk, defense-in-depth items that survived are all closed here: a portability guard on the captive-portal cleanup path (so it compiles identically on every model), a belt-and-suspenders guard against a double-free on an out-of-memory error path in the traffic-history reader, a character-set gate on the LAN interface name used in the Gatekeeper teardown script (matching the guard its apply-path twin already carried), hard MAC-address validation before a device address reaches the Gatekeeper page's action buttons, and numeric emission of two Advisor status fields so a blank value can never malform the response. None was exploitable in normal use.

## v1.8.5 — Audit remediation: the low-severity batch
- **The remaining low-severity findings from the audit — 18 in all — are fixed.** These are the small robustness and hygiene items across the Reaper daemons and pages: an SNMPv3 config now refuses to emit a user with an empty passphrase (which the monitoring stack would silently reject anyway); the ping helper on the connection-diagnostics path now rejects anything but a valid host/IP before it runs; several file handles and buffers that could leak only on rare error paths are cleaned up; the captive-portal service frees all of its working memory on every exit path; the channel-quality monitor now logs its first event even in the first 15 minutes after boot; and a set of dead variables and duplicated render code in the dashboard and Traffic pages was removed. Three findings were deliberately left as-is with the reasons recorded (a duplicate default with no runtime effect, a kernel-accounting write that turned out to be load-bearing, and a no-behavior-change refactor).

## v1.8.4 — Audit remediation: the latent-issue batch
- **Twelve latent issues found by the audit are fixed** — real defects that the normal configuration doesn't trigger, closed defensively. Among them: the captive-portal config generator no longer treats a Wi-Fi network name as a text-format template; the threat/geo firewall (Warden) now keeps any stored country codes it doesn't recognize instead of dropping them when you save; the dashboard's by-band and history views guard against a malformed data response instead of blanking the page; the WAN firewall's SNMP allowance is narrowed to the single port the service actually uses; and the Advisor daemon's command runner, session-expiry check, and log redaction were tightened. None was reachable in normal use; each is now closed.

## v1.8.3 — Dashboard render fix + audit batches (Warden, redirects, i18n, build integrity)
- **Dashboard render fix.** A regression introduced with v1.8.2's new IPv6 logic (a scoping mistake) could leave the dashboard partly unrendered; the logic is moved to the correct scope and the dashboard renders fully again. The **IPv6 status icon** now also lights when the router has a working IPv6 gateway, not only a global address.
- **Warden anti-lockout + fail-safe corrections.** The threat/geo firewall's LAN anti-lockout rule was computing the wrong subnet, and its country-block updater could wipe its cached blocklist if a feed fetch failed mid-refresh. Both fixed — the updater now builds into a temporary set and only swaps it in on success (matching the threat-feed path), so a transient outage can't leave you unprotected, and the anti-lockout scope is corrected.
- **Login-redirect hardening.** Several standalone "no internet / redirecting" pages could be bounced to the admin login by the Reaper theme injector during a WAN outage — the exact moment those pages exist for. They are now excluded from injection.
- **Translation + build integrity.** A download-cap help string that gave inverted guidance in German and French was corrected; the new Warden page strings were seeded across all 24 non-English languages; and the Samba build stamp is now keyed to the patch contents, so an incremental rebuild can never ship a stale (unpatched) file server.

## v1.8.2 — Security batch: three high-impact fixes (start of the audit-remediation arc)
- **A large adversarial audit of the whole codebase drove this release and the four that follow.** An automated multi-agent audit swept every non-closed-source component — the Reaper-authored code, the shared ASUS/Merlin userspace, and the bundled third-party packages — and produced **73 verified findings**, each checked against the actual source, build config, and makefiles before it was called a defect. This release closes the three highest-impact: an IPsec configuration path where a profile name could reach a root shell, a port-forwarding field that could splice an extra rule into the firewall, and a file-read error path that freed the wrong pointer and could crash the web server. None was remotely exploitable in normal use, but each is the class of latent flaw the audit existed to find. A new IPv6 status indicator was also added to the dashboard this release (its scoping bug is fixed in v1.8.3). *(Every finding, verified, is catalogued in [`REAPER-FIXES.md`](REAPER-FIXES.md).)*

## v1.8.1 — Gatekeeper anti-lockout hardening + boot/teardown logging
- **Gatekeeper re-grandfathers your devices every time you enable it.** The grandfather-in step previously ran once; now every enable re-reads the router's full device knowledge (address table, DHCP leases, named-client list), so a device that happened to be asleep the first time can't be stranded on a later toggle.
- **More of the boot and shutdown sequence now leaves a log trail.** The LAN bring-up/teardown boundaries and Warden feed-fetch failures now write to the system log, so the several-minute boot-stabilization window and any feed problem are diagnosable from the log instead of invisible.

## v1.8.0a — Reaper Warden threat/geo firewall, a security-hardening pass, and Samba CVE backport
- **File sharing: Samba updated to 4.15.13a (backported security fix).** The SMB3 file server is
  built from Samba **4.15.13** — the last release that matches this router's compiler toolchain, and
  therefore no longer receiving upstream security updates. Rather than leave it untouched, this build
  **backports the upstream fix for CVE-2025-9640** (an uninitialized-memory disclosure in the
  `streams_xattr` module that could leak stray router memory into a file's alternate data stream) and
  marks the result **4.15.13a** (`smbd` reports `4.15.13-Reaper-a`). An audit of every Samba security
  advisory published since 4.15.13 confirmed the *rest* do not apply to this build — they're either in
  the Active-Directory/LDAP/Kerberos code that Reaper does not compile in, were introduced in a later
  Samba than 4.15.13, or depend on file-sharing options this build never enables. This one was
  backported as defense-in-depth. *(Applies to the **RT-BE96U**, which is the model on Samba 4.)*
- **New: Reaper Warden — block malicious and by-country IP ranges at the router.** A new
  **Warden** page adds an optional, **default-OFF** firewall layer built on the kernel's `ipset`
  engine. It can automatically pull well-known **threat feeds** (known malware/botnet/attacker IP
  lists — FireHOL, Feodo, Spamhaus DROP, DShield) and refresh them on a schedule, block or allow
  **whole countries** by CIDR, and take your own **manual block / allow lists**. It has a strict
  **anti-lockout design** — your LAN, established connections, and an explicit allow-list are always
  let through *before* any drop rule — so turning it on can't strand you out of the router. Feeds
  are fetched over the router's own HTTPS and cached to JFFS so protection survives a reboot, and the
  rules **re-arm automatically** after any firewall restart or a cold boot. Optional drop-logging is
  available for auditing. *(Off until you enable it; costs nothing when unused.)*
- **Security-hardening pass (verified audit fixes).** A methodical firmware audit found and closed a
  set of latent issues in the Reaper-owned and adjacent code — all fixed and re-verified in this
  build: a format-string flaw in the network-tools handler; shell-injection hardening on the VPN
  Fusion (NordVPN/HMA) region fields, the WireGuard route path, and the Wi-Fi client-scan path; an
  out-of-bounds path check in the web server; an open-redirect guard on a login-redirect page; and
  input-sanitizing of the values spliced into the generated Gatekeeper firewall script. None were
  remotely exploitable in normal use, but each is now closed. *(Full technical detail in
  `REAPER-FIXES.md`.)*
- **Under the hood: cleaner theming and a lighter Traffic page.** The Reaper-native pages
  (Gatekeeper, Diagnostics, Wireless, Warden) no longer load the stock-page theme stylesheet that
  slightly fought their own layout, so they render cleaner. The **Traffic** page also stopped making
  a redundant second data request every refresh cycle — same information, half the polling.

## v1.7.9 — VPN page buttons restored, speed test made reliable, 2.4 GHz name fix completed
- **VPN client page: the buttons work again.** On the VPN client list ("VPN Fusion"-style page),
  the per-client controls rendered as solid **red blocks** and could not be used. Cause: a Reaper
  theme rule that recolors device icons in the Network Map "View List" was applied **site-wide**,
  and on the VPN page it painted the icon shapes into unreadable red squares. The rule is now
  scoped to the one place it was designed for, so the VPN page (and any other page using device
  icons) renders its controls normally — with the Reaper look unchanged where it belongs.
- **Internet speed test: no more first-try failures.** The built-in speed test could fail on the
  first run and then work on the second — reported across models. The test tool fetches its
  configuration from the internet exactly **once, with no retry**, so a just-booted or long-idle
  router could miss on a cold DNS lookup or a not-yet-synced clock and give up. The page now
  **retries once, silently,** before reporting an error — a real internet outage still reports
  immediately. In practice the "failed for no reason" case disappears.
- **2.4 GHz dashboard name: the remaining case.** v1.7.8 fixed the 2.4 GHz tile showing an
  internal ID when MLO reordered the network entries; field testing found one more path — when
  **2.4 GHz is excluded from MLO**, the band was dropped from the network's membership mask
  entirely, so the tile again fell back to the internal hex ID even though 2.4 GHz still
  broadcasts your network name. The dashboard now uses the network's real name for any band the
  mask misses (when a single main network exists), closing the loop.
- *Also this cycle (no firmware change):* a firmware-wide audit re-verified that the **ASUS
  cloud/remote-app tunnel is severed on every Reaper model** — reports of the ASUS app "still
  working" are local-network access only, which is expected and harmless. The teardown audit
  found no dangling references, broken shims, or dead-code hazards in the Reaper-owned surface.

## v1.7.8 — Encrypted SMB3 file sharing, SNMPv3-only, and SFTP as the secure default
- **Encrypted SMB3 file sharing (new "SMBv3" option).** The router's file-sharing service moves
  from the old Samba 3.6 (SMB2 at best) up to **Samba 4**, which speaks modern **SMB3 / SMB3.1.1**.
  A new **"SMBv3 (encrypted)"** choice on the Samba page turns on SMB3-only sharing with the
  transfer **encrypted end to end** (AES-GCM/CCM), so files copied to and from a USB drive on the
  router are no longer sent in the clear on your LAN. Current Windows, macOS, and Linux clients
  connect faster and more reliably over SMB3. *(Ships on the **RT-BE96U** first; the other models
  stay on the older Samba for now.)*
- **SNMP is now SNMPv3-only — no more cleartext monitoring.** If you use SNMP to monitor the
  router, the insecure legacy versions (**SNMPv1 / SNMPv2c**, which send a plaintext "community
  string" password over the network) are **removed** — from both the service and the settings page.
  SNMP now requires authenticated, encrypted **SNMPv3** (default **SHA + AES**). This closes a
  common router-hygiene weakness that internet scanners actively look for.
- **SFTP is the recommended way to move files (FTP is now the deliberate legacy choice).** The
  **FTP** page gains a **"File transfer method"** selector with **SFTP pre-selected**. SFTP runs
  over the router's existing SSH service — your transfers and login are encrypted — whereas plain
  FTP is unencrypted. Picking FTP is now an explicit "I want the old, unencrypted way" decision;
  the page links you to the SSH settings (it never silently enables SSH for you). An `sftp-server`
  is bundled in the image so SFTP works out of the box once SSH is on.
- **USB dashboard: hubs no longer show "empty."** On the Reaper dashboard, plugging a **USB hub**
  into a port used to leave that port's tile reading "empty." Ports are now grouped by their
  physical slot, so a hub shows as connected and a port with several drives shows the **device
  count**.
- **2.4 GHz dashboard tile shows the right name again (with MLO on).** Turning on **MLO** could
  reorder the Wi-Fi entries so the dashboard's 2.4 GHz tile displayed a raw internal ID instead of
  the network name. The dashboard now reads all the radio entries, so each band's tile shows its
  correct SSID regardless of MLO.
- *Under the hood:* the bundled **net-snmp** was modernized (5.7.2 -> 5.9.4) for current CVE
  hygiene; SNMPv3 already worked, this is maintenance.

## v1.7.7a — GT-BE98: Wireless Log shows all four bands again (model-specific hotfix)
- **The Wireless Log page now lists every radio on the GT-BE98.** On the quad-band **GT-BE98**,
  **System Log &rsaquo; Wireless Log** was falling into the generic three-band layout, so the
  **second 5 GHz band was missing** and the **2.4 GHz radio and its connected clients were dropped**
  from the page. The GT-BE98 is now handled like its quad-band sibling (GT-AXE16000, which shares the
  same band order), so all four sections — 5 GHz, 5 GHz-2, 6 GHz, and 2.4 GHz — and their client lists
  appear correctly. *(This is a **GT-BE98-only** hotfix; the RT-BE96U, RT-BE86U, RT-BE88U, and
  GT-BE98 Pro were not affected. The same fix is folded into the shared code for the next release of
  every model, where it is a harmless no-op on the non-quad-band units.)*

## v1.7.7 — VPN pages: no theme flash, plus a Network-Map lighting-control fix
- **No more stock-color flash on the VPN pages.** Opening **VPN &rsaquo; VPN Client** (PPTP/L2TP)
  or **VPN Server** could show the original blue ASUS styling for a split second before the Reaper
  theme took over. The nested settings panel now stays hidden over a dark background until it is
  fully themed, then fades in — so only the Reaper look is ever visible.
- **AURA/RGB lighting: no stray scrollbar.** On models with AURA/RGB lighting, the effect-scheme
  selector on the **Network Map** router panel showed an unnecessary horizontal scrollbar. That list
  already pages with its own left/right arrows, so the scrollbar has been removed. *(Affects the
  RGB-capable models; the RT-BE96U has no AURA hardware.)*

## v1.7.6 — VPN theming: no stuck colors, no endless loading, single scrollbar
- **VPN Client/Server pages theme correctly and settle down.** On **VPN &rsaquo; VPN Client**
  (PPTP/L2TP) and **VPN Server**, the server-list cards could stay stuck in the original ASUS
  blue/teal, and the page never went idle — a constant churn of background activity that some users
  saw as the page "always loading." Two routines were fighting over the panel's size and fell into a
  loop; the build now lets the page size itself and simply keeps the Reaper theme on top, so the
  pages render in the Reaper colors and go quiet once loaded.
- **One scrollbar on the Internet Speed test.** Under **Traffic Manager &rsaquo; Internet Speed**
  (Adaptive QoS), the page could show a second, inner scrollbar. The speed-test panel now grows to
  fit its content, so the page uses a single page scrollbar.

## v1.7.5 — Security: close the last `openssl passwd` command-injection path (ASUS PSIRT case 1006563)
- **Removed a root command-injection path in password verification.** An internal helper that
  falls back to the `openssl passwd` command-line tool (used only when the C library's own
  password hasher is unavailable) built that command as a shell string with the *supplied
  password* embedded in it — so a password containing shell metacharacters could have run
  arbitrary commands as root. This was a second, independent copy of a flaw already fixed
  elsewhere in v1.0 (finding **C6**); this copy lived in the `libpasswd` helper reached from the
  HTTP and WebDAV/SMB basic-authentication paths, with the attacker-supplied password as the
  injected value. The helper now runs `openssl` directly with the password as a literal
  argument — never through a shell — so no metacharacter can be interpreted. No change for
  normal logins.
- Found and closed while preparing the coordinated-disclosure proof-of-concept material
  requested by **ASUS PSIRT (case 1006563)**; the C6 fix was point-fixed in v1.0 and is now
  class-fixed across every `openssl passwd` sink. See [`REAPER-FIXES.md`](REAPER-FIXES.md).

## v1.7.4 — DHCP client picker + Wireless page theme-flash (on-metal fixes)
- **Static-DHCP client picker back on the button.** On **LAN &rsaquo; DHCP Server**, the
  "select a client" dropdown for the Manually Assigned IP table is again anchored to its
  input and now opens **upward** with its own scroll — instead of floating detached in the
  middle of the page (a side effect of the earlier clip fix). Opening upward also keeps the
  full list on screen without the framed page having to grow.
- **Wireless page no longer flashes stock colors.** The heavier settings pages (Wireless,
  DHCP) could still show the old ASUS styling for a split second when opened, because the
  framed content was revealed a touch too early. The frame now stays dark until it is fully
  themed, so the flash is gone there too.

## v1.7.3 — Gatekeeper reliability: no lockout, dependable cold-boot arming
- **No more admin lockout.** With Gatekeeper on, a device that was asleep or idle when you
  enabled the feature — potentially including the computer you administer from — could be held
  at the gate with no route back to the page that turns Gatekeeper off, and enabling it could
  quarantine much of the household at once. Turn-on now grandfathers every device the router
  already knows (its address table, its DHCP leases, and its named-client list), not only the
  ones talking at that instant, and the firewall now always leaves the HTTPS admin page
  reachable, so the owner can never be fenced out of the control that disables the feature.
- **Dependable arming after a cold boot.** After a full power-cycle, Gatekeeper could come up
  reading "on" without actually enforcing, because it tried to build its rules before the
  network was ready. It now resolves the network details when the rules are applied and
  re-applies them the moment the bridge is up, so enforcement is in place on its own.
- **Clear on/off state.** The Gatekeeper page now shows an "Arming" state while enforcement is
  coming up, and escalates to a visible "Not enforcing — check the System Log" warning if it
  ever fails to arm — so the feature is never silently off while appearing on.

## v1.7.2 — AiMesh node onboarding fix + UI polish + full menu translation
- **AiMesh node onboarding restored.** A factory-fresh router running Reaper could not be
  **found** when another router searched for a new AiMesh node — the search would run and
  return nothing. Cause: the v1.2.7 first-boot cleanup set the "already configured" flags on
  by default, which (as a side effect deep in the closed Wi-Fi stack) stopped the onboarding
  radio beacon a fresh node uses to announce itself, and left WPS onboarding enrollment
  disabled. The factory defaults are back to stock, and the first-boot setup wizard stays
  retired the intended way — at the web-server layer — so nothing about the login/first-run
  experience changes. A mesh already built under stock/Merlin firmware and then flashed to
  Reaper was never affected; this only concerns onboarding a **new** Reaper node. (After
  updating, a router intended as a node must be factory-reset on this firmware to become
  discoverable.)
- **Static-DHCP client picker no longer clips.** On **LAN &rsaquo; DHCP Server**, the
  "select a client" dropdown on the Manually Assigned IP table was cut off at the bottom of
  the page (adding a few rows to the table was a partial workaround). It now floats centered
  with its own scroll, so the full client list is always reachable.
- **No more stock-style flash.** Some settings pages briefly showed the old ASUS blue for a
  split second before the Reaper theme took over. Pages now paint dark from the first frame,
  and the framed content stays hidden until it is themed, so the flash is gone.
- **Full menu + page translation pass.** A sweep for untranslated interface text found that
  the **Gatekeeper** page and the **Wireless** diagnostics page still carried English in the
  24 non-English languages, and fourteen menu/tab labels (AI Advisor, System Info, VPN Status,
  VPN Director, DNS Director, Site Survey, Traffic Limiter, NFS Exports, Temperature,
  Notification, Tweaks, and others) were hard-coded English. All are now translated across the
  full language set (machine-assisted; native review still recommended before public release).
  Product and protocol names (Gatekeeper, AiMesh, VPN, IPv6, SNMP, MAC, Wi-Fi&hellip;) stay in
  their standard form, matching the stock UI's own convention. *Known limit:* the Gatekeeper
  "awaiting approval" waiting-room page is generated by the web server itself, outside the
  translation system, and remains English.
- All four changes are in shared code, so every model (RT-BE96U / RT-BE86U / RT-BE88U /
  GT-BE98 / GT-BE98 Pro) carries them; RT-BE96U is the primary, hardware-validated build.

## v1.7.1 — Security remediation batch + Network Map panel fix
- **Post-release security review — every finding fixed.** A full security audit of the v1.7.0
  release (centered on the new Gatekeeper subsystem) found no critical or high-severity issues;
  all ten findings — two medium, five low, three informational — are fixed in this rung:
  - **Wireless Diagnostics CSRF guard.** The Wireless page's control endpoint now requires the
    router's request token on every state-changing action (channel scans, captures, the
    channel-quality monitor toggle), the same guard the other Reaper endpoints already carried —
    a page you were tricked into visiting can no longer bounce a radio.
  - **Gatekeeper device-list race closed.** A decision saved at the same moment a guest pass
    expires can no longer be silently lost — both writers now re-read the device list under a
    lock before updating it.
  - **Gatekeeper MAC validation (defense-in-depth).** Every stored device entry is validated as
    a real MAC address before it reaches the firewall apply script, so a corrupted or hand-seeded
    hostile value is dropped, never executed.
  - **Robustness and hardening:** the Gatekeeper daemon ages out stale devices so its table can't
    fill over long uptimes; the first-boot wizard now submits the new password by POST (not in
    the URL) and actually checks the result — a failed credential save shows an error instead of
    redirecting as if it worked; reduced Gatekeeper self-heal fork churn; duplicate new-device
    log entries suppressed across daemon restarts; Traffic Analyzer per-queue QoS counter reads
    batched.
- **Network Map client panel fixed.** The client-status panel could overflow sideways into a
  horizontal scrollbar; the panel and its content box are now sized to fit, and the map's
  content area was widened to use the space properly.
- RT-BE96U flashed on hardware 2026-07-21 (core UI and Network Map verified). All 5 models built + shipped, both variants each
  (RT-BE96U / GT-BE98 / GT-BE98 Pro / RT-BE86U on 2026-07-21, RT-BE88U on 2026-07-22).

## v1.7.0 — Gatekeeper: device access control + field-test fixes
- **Gatekeeper — you decide who gets on your network.** A new opt-in, **default-deny device
  access control** with its own page and menu entry. When you enable it, everything already on
  the network is grandfathered in; from then on each newly seen device is **held at the gate** —
  no internet, no reaching other LAN devices — until you choose: **Block**, **Full access**,
  **Internet only**, or a **timed Guest pass**. A held device that opens a web page sees a themed
  "awaiting approval" notice instead of a dead connection, and every new arrival is recorded in
  the system log. Enforcement lives at the firewall/bridge layer and **self-heals** — if a stock
  service flushes the rules, they are re-applied within seconds. Off by default. The page states
  the honest limitation: a MAC address *identifies* a device, it doesn't *authenticate* it — a
  determined user behind your Wi-Fi password can spoof one.
- **Factory-reset first-run fixes** (found in GT-BE98 field testing, applied to all models):
  a factory-fresh box could bounce forever between the dashboard and the first-run wizard (the
  wizard's Wi-Fi step was being rewritten into the app shell, which re-fired the gate — no
  settings reachable at all); and credentials entered in the first-boot wizard could fail to
  actually apply, locking the new login out after a factory reset. Both fixed.
- **UI fixes (series-wide).** The dashboard client panel's "VIEW LIST" control — previously an
  inert placeholder — now opens a client-list modal grouped by band (6 / 5 / 2.4 GHz / Wired)
  with name, IP, IPv6 and MAC; the WAN page's assigned-DNS list no longer clips its lower rows
  off-screen; the Network Map no longer stacks a double scrollbar.
- **Diagnostics v1.0.1** — fixes from the diagnostic report's first on-hardware run: MAC
  addresses written *without* colons are now pseudonymized like every other form (a redaction
  gap); over-eager masking of short brand words fixed; hardware-acceleration and QoS sections no
  longer come back empty on tools the shell lacks; per-station detail now covers guest and
  secondary interfaces; and the page layout was tightened around the download button.
- Consolidates the internal v1.6.8 build. All 5 models, both variants, built + shipped
  2026-07-21.

## v1.6.7 — Reaper Diagnostics
- **One-click sanitized diagnostic report.** New **Administration &rsaquo; Diagnostics** tab with a
  single Download button. It collects everything a network engineer would gather by hand — model
  and firmware identity, per-radio channel/width/signal health and client counts, wired port link
  states, hardware-acceleration and QoS engine readings, DHCP lease and service overview, and
  recent kernel/system log excerpts — in one pass, then pushes the **entire report through a
  redaction engine** before a single byte is written out.
- **Privacy by architecture, not by checklist.** Passwords, Wi-Fi keys and tokens are *never
  collected* (the report only notes SET/EMPTY); every MAC address becomes a consistent pseudonym
  (`MAC-3`), Wi-Fi names, usernames and hostnames become tokens, and all public IPv4/IPv6
  addresses are masked. Pseudonyms stay consistent within one report — a device can be followed
  across sections without revealing which device it is — and every report opens with a ledger
  counting exactly what was withheld. Because the whole document passes through the engine, even
  log lines nothing anticipated cannot leak identifiers.
- **Plain text, downloaded, never transmitted.** The report saves through the browser as a
  readable text file for review before sharing; the router sends nothing anywhere on its own.
  A busy overlay guards the 20–30 second collection. Available in all 25 interface languages,
  and the same collector is callable from SSH as `reaper_diag`.
- Both images built + shipped 2026-07-20.

## v1.6.6a — GT-BE98 System Info fix (GT-BE98 only)
- **Quad-band radio mapping on System Info.** Field testing on the GT-BE98 showed the System Info
  page mishandling this model's unusual radio order (both 5 GHz radios first, 6 GHz third, 2.4 GHz
  *last*): wireless client counts appeared under the wrong band headings with the 6 GHz row empty,
  the Temperatures panel rendered blank, and the fourth radio was missing from the Wireless Driver
  Version list. The page's per-model mapping had entries for the GT-BE98 Pro but never for the
  non-Pro — it now handles both, restoring correct client counts per band, all four radio
  temperatures with live charts, and the full driver-version list.
- GT-BE98 images only; built + shipped 2026-07-20.

## v1.6.6 — First-boot language selector, QoS Cake jitter tuning
- **Language selector on the first-boot wizard.** The initial setup card (administrator
  username/password and Wi-Fi) now carries a language selector at the top, so the interface
  language can be chosen *before* credentials are set. The selection carries through into the rest
  of the UI. Previously the wizard was English-only until setup was finished and the language could
  be changed from the main interface.
- **Cake QoS — ACK filtering on upload.** In Cake mode the upload shaper now filters redundant TCP
  ACKs. On an asymmetric line the upstream carries the ACK flood for every download; thinning those
  ACKs frees upstream capacity and cuts the upload-direction jitter that asymmetry creates. Applied
  to the upload direction only (the constrained one).
- **Cake QoS — tighter latency target.** Cake's AQM now targets a realistic broadband base RTT
  (50 ms) instead of its 100 ms internet default, trimming the standing queue and jitter. The value
  is adjustable via the `qos_cake_rtt` setting for per-line tuning without a rebuild.
- Both images built + shipped 2026-07-19.

## v1.6.5 — QoS download tuning
- **Download cap made foolproof.** The Hardware-Classful ingress policer now applies **10%
  headroom automatically** — you enter your measured download speed and the router caps at 90% of
  it. Previously the field expected you to do that math yourself, and entering your full line rate
  (a natural mistake) collapsed download throughput. The help text now says to enter your measured
  speed; no manual 90% math.
- **Cake mode consistency.** The Cake QoS mode applies the same 10% headroom to both upload and
  download, so both QoS engines read the bandwidth fields the same way — as your measured speeds.
- Both images built + shipped 2026-07-19.

## v1.6.4 — VPN theme fix, tablet layout, i18n sweep, audit hardening
- **VPN pages themed correctly.** The VPN Client and VPN Server pages had kept the stock ASUS
  blue accents. The cause was a cache-busting query string on the theme stylesheet request that
  the router's web server rejected, so the Reaper theme never loaded inside those nested frames.
  The query is removed and a dedicated palette pass recolors the remaining stock blues (buttons,
  checkboxes, input focus rings, dropdowns) to the Reaper crimson/jade/amber set, including
  retheming a stock cyan notice box on the VPN Server page.
- **Tablet / iPad layout.** On narrower tablet viewports some fixed-width pages could render past
  the screen edge with no way to pan to the cut-off content. The framed content area now pans
  horizontally when a page is wider than the column, and the header condenses so it always fits.
  (Phone-size screens remain out of scope by design.)
- **Network (SDN) page cut-off fixed.** Expanding a profile's General settings while Advanced
  settings were collapsed could push content past the frame with no way to scroll to it. The
  frame now grows to fit its content in that case.
- **Language coverage.** A full pass over every Reaper page confirmed all user-facing text follows
  the selected language. The first-boot setup wizard — which postdated the earlier translation
  work — was fully tokenized and translated across all 25 languages (machine-assisted; native
  review still recommended before public release).
- **`rchqd` monitor — syslog trail.** The passive channel-quality monitor now records
  degraded/recovered transitions to the system log (edge-triggered and rate-limited per radio),
  so interference events leave a timestamped trail even when the Wireless page is not open. It
  remains strictly read-only — it never changes a channel.
- **Audit hardening.** A pre-build security and quality review of the release drove a set of
  robustness fixes: the monitor's logging no longer depends on its JSON status file being
  writable (so a full RAM disk cannot silence it), a partial status write can no longer overwrite
  the last good one, radio state is cleanly closed out on a wireless restart, the log rate-limit
  now uses a monotonic clock (immune to time-sync steps), and its per-tick diagnostic overhead is
  roughly halved. On the web side, per-frame observers are now released on navigation and the
  tablet width logic was made convergent. No exploitable issues were found.
- Both images built + shipped 2026-07-19.

## v1.6.3 — Channel-quality syslog trail
- **`rchqd` degraded-event logging.** The opt-in passive channel-quality monitor gained a system
  log trail: when a radio's current channel deteriorates past the advisory threshold it writes one
  warning to the system log (with the channel and the measured interference), and a matching notice
  when it recovers. Logging is **edge-triggered** (only on the transition, not every sample) and
  **rate-limited per radio** so a channel hovering near the threshold cannot flood the log. This
  gives a timestamped record of interference events — useful for correlating intermittent Wi-Fi
  problems — without anyone needing to have the Wireless page open. The monitor stays opt-in and
  strictly read-only. Both images built + shipped 2026-07-19.

## v1.6.2 — Auto Scan across all bands
- **Band selector.** Auto Scan now runs on any radio, one band at a time via a selector, with a
  **separate report per band** and **Pin-best pinning the winner to that radio** — so you build up
  the best 6 GHz / 5 GHz / 2.4 GHz channels independently.
- **5 GHz + 2.4 GHz coverage.** 6 GHz is unchanged (the distinct 320 MHz blocks). **5 GHz** sweeps
  the nine non-DFS 20 MHz channels (UNII-1 36–48 + UNII-3 149–165) — **DFS 52–144 is skipped** so a
  scan stays quick — and Pin-best pins the **80 MHz block** around the winner. **2.4 GHz** sweeps
  1 / 6 / 11.
- **Band-aware report + plot.** The spectrum plot uses a per-band frequency axis and moves labels
  outside the bar for the narrow 20 MHz channels; the report names the band in its title.
- **Measurement hardening.** The first `chanim` sample after each channel change is discarded and a
  short settle added, fixing the occasional bogus post-restart noise-floor reading.
- Both images built + shipped 2026-07-18.

## v1.6.1 — Channel-Quality Auto Scan + passive monitor
- **Auto Scan (6 GHz).** A one-click sweep on the Wireless Diagnostics page that measures every
  6 GHz 320 MHz channel and ranks them by cleanliness, so a user can move to a clean channel
  without reading `chanim` output. It pins each candidate through the same supported
  channel-lock path (a live `wl chanspec` set does not stick on a running AP), samples the radio
  on it, then **restores the original channel**; the operator clicks **Pin best** to commit the
  winner (with a best-vs-current comparison shown first). It is the only path on the page that
  changes a channel — deliberately disruptive, warned before it runs. The candidate set is the
  distinct physical 320 blocks (one PSC representative each) across the whole band, validated
  against real hardware output.
- **Sweep is unattended-safe.** Closing the tab or navigating away stops the sweep immediately
  (unload beacon) and, as a crash backstop, a stale browser heartbeat aborts it — either way the
  radio is returned to its original channel. A progress bar with an ETA shows how far along it is,
  and the admin session is kept alive during the scan (the normal idle timeout resumes when it
  ends).
- **Downloadable report.** The results can be printed or saved as a **landscape PDF**, or
  downloaded as a self-contained **HTML** document — a ranked table (channel, frequency span,
  occupancy, free airtime, glitches, noise floor, score) plus a left-to-right **spectrum plot**
  that places each 320 block by frequency and colors it by occupancy, so the clean and dirty parts
  of the band are visible at a glance.
- **Clear-results button** on the on-demand capture panel (resets the view without a page reload).
- **Passive channel-quality monitor (`rchqd`) — opt-in, read-only.** A new background daemon
  (off by default) that watches only the *current* operating channel — the same non-disruptive
  on-channel read the capture panel uses — and raises a soft "degrading — consider Auto Scan"
  advisory when it deteriorates. It never changes a channel or restarts wireless; the remedy is
  always the user running Auto Scan. Modeled on `rtrafd`.
- **i18n.** All new strings tokenized across the 25 language dicts.
- Both images built + shipped 2026-07-18.

## v1.6.0 — hardening pass + full 24-language UI
- **Traffic collector (`rtrafd`) efficiency.** The live-view writer took the nvram lock three
  times on every 100 ms tick for values that only change on a settings apply (~30 lookups/s for
  the router's whole uptime); those are now cached and refreshed once a second (**30/s → 3/s**).
  The WAN byte counters are read by holding the sysfs files open and using `pread` instead of
  reopening them every tick; each top-talker's MAC is resolved once when its row is built rather
  than re-scanned on every write; and the Traffic Analyzer Live view rebuilds its per-device /
  per-network / top-talker tables at ~1 Hz (their data only changes every 5 s) while the rolling
  charts still draw every poll. All bounded — no behavior change.
- **Robustness.** All 83 of `rtrafd`'s ring allocations are NULL-checked at startup (was 4); the
  Advisor daemon (`rmcpd`) no longer leaks a pipe descriptor and a zombie child if a command's
  output handle fails to open after the fork.
- **Input-validation hardening (defense-in-depth).** The Advisor arm handler strips CR/LF and
  validates the client pin as a dotted-quad before writing it into its newline-delimited session
  file; the boot-time firewall sweep validates `lan_ifname` before splicing it into an `iptables`
  command.
- **AI Advisor — "Save settings" now confirmed.** It was posting to the apply CGI without the CSRF
  token and reporting success unconditionally; it now sends the token and checks the response, so a
  rejected save is reported instead of silently claimed. The **Refresh** button was also moved in
  next to the title.
- **Login / Logout favicon.** Both screens show the Reaper emblem in the browser tab (were the
  stock ASUS icon).
- **Full UI translation — 24 languages.** Every Reaper-authored page string is now translated into
  all 24 non-English languages the firmware ships (was English-in-every-dict fallback). A
  completeness sweep also caught the last hardcoded strings — the rail clock's weekday/month names,
  the AI Advisor "Copy snippet" button, the traffic-quota line, the Wi-Fi encryption labels, the
  dashboard tab title — and tokenized them. Where a translated label runs longer than its space it
  now truncates with an ellipsis and reveals the full text on hover, instead of stretching the
  layout. *Machine-assisted translation; English stays selectable.*
- **Cleanup.** Removed a never-fired QoS mode-link branch; stranded the disabled EULA-policy check
  as a no-op stub; corrected a stale watchdog comment about the acsd cooldown.
- Both images, built + shipped 2026-07-17.
- **RT-BE88U brought directly to v1.6.0** (2026-07-18): the full v1.5.2 → v1.6.0 line
  cherry-picked onto the RT-BE88U branch (its first build since the v1.5.0e port), both
  image variants. The RT-BE86U / GT-BE98 / GT-BE98 Pro branches remain at v1.5.9.

---

## v1.5.9 — Traffic Analyzer resilience + shell scrollbar
- **Traffic Analyzer can no longer freeze.** The live view could stick at its last paint while
  the browser kept polling (one stalled response wedged the poll loop's in-flight guard forever).
  The fetch path is rebuilt on a single always-fires completion point with a request timeout and
  a watchdog that aborts any hung request, so the loop always self-heals. When polls stop
  answering, the page now keeps its last data and flips the status pill to an amber
  **"No response"** marker instead of silently rendering zeros; the history windows
  (5 min / 24 h / 14 d / By month) also auto-refresh every 30 s instead of going stale.
- **Master page scrollbar themed everywhere.** The far-right top-window scrollbar was
  black-track/crimson-thumb on the dashboard but stock gray on every shell-framed page; the
  app shell (the top window for all framed pages) now carries the same red scrollbar rules.
- UI only, both images, built and shipped 2026-07-17.
- **Wireless page — quad-band radio ceiling.** The v1.5.8 Wireless diagnostics backend
  enumerated at most three radios (a value carried over from the tri-band RT-BE96U), so on a
  four-radio model it hid the 4th radio and refused a channel capture on it. The ceiling is
  raised to four; it is self-configuring — a radio with no interface is skipped — so the
  RT-BE96U still shows exactly its three. No visible change on the RT-BE96U.

### v1.5.9 — sibling models RT-BE86U, GT-BE98, and GT-BE98 Pro
- **Both GT-BE98 variants and the RT-BE86U brought up to v1.5.9** (all of the above, plus
  the whole v1.5.2 → v1.5.9 line they had been missing: boot-efficiency, QoS v5 download
  side, the first-boot credentials wizard, the AI Advisor wireless-stations tool, the
  audit-fix rung, and the Wireless diagnostics page). All built in both variants — the
  cherry-pick applied with zero conflicts on each branch.
- **GT-BE98 (non-Pro) field-report fix.** A tester's GT-BE98 showed only three of four
  radios (no 6 GHz), an empty Wi-Fi client list, and roughly half the expected wired
  throughput. Root cause: the earlier GT-BE98 port linked four **GT-BE98 Pro** closed
  binaries as a stopgap — including the model-specific radio/board bring-up object — and the
  Pro's radio layout differs from the non-Pro's. All four are now the **official ASUS GT-BE98**
  binaries (from ASUS's GT-BE98 GPL source drop), with the build-compat shim reworked
  accordingly.
- Sibling-model images: flash only with a recovery path ready.

## v1.5.8 — Wireless diagnostics page
- **New "Wireless" diagnostics page** (`Reaper_Wireless.asp`): a live radio-state snapshot for
  every band, a one-click **channel Lock/Unlock** that pins the currently-running channel through
  the stock apply flow (so automatic channel selection can never drift it), a decoded view of the
  channel **exclusion list** and regulatory/board branch actually in effect, and an **on-demand
  channel-quality capture** — a bounded 1 Hz channel-utilization sample written to CSV in RAM
  (never always-on, never syslog). This productizes the manual capture loop that located a
  real-world 320 MHz interferer on the 6 GHz band on 2026-07-16.
- **Factory-default fix:** two duplicate defaults for the 6 GHz PSC-channel setting (`psc6g`)
  disagreed, so a factory reset landed on the unintended value; aligned to the intended default.
- Flashed to the physical RT-BE96U 2026-07-16.

## v1.5.7 — Audit fix rung
- Fixes from a 34-agent adversarial sweep of all Reaper-authored code (21 raw findings —
  12 upheld and fixed, 9 refuted and recorded so they are not re-found):
  - **Smart Connect:** the band bitmask is now indexed by slot, not by band count, so the
    toggle stays correct when a radio is disabled.
  - **System Log:** Broadcom wireless-driver errors are no longer filtered out of the log.
  - **Traffic Analyzer collector:** radio queries moved out of the hot sampling path, and
    rate reporting corrected.
  - **AI Advisor:** every tool command now carries a hard time bound, and session cleanup is
    armed before it can first be needed.
  - Smaller fixes: firewall mangle flush when leaving HW QoS, port-forward names with spaces,
    AiMesh config-sync client count, Advisor page CSS.

## v1.5.6 — AI Advisor: wireless-stations read tool
- **New curated read tool `get_wireless_stations`** (AI Advisor image only): per-station
  signal/PHY/rate detail plus channel-utilization for every wireless interface, gathered by one
  fixed, no-caller-input pipeline — so the Advisor can reason about Wi-Fi health without shell
  access. Metal-validated on the RT-BE96U.

## v1.5.5 — First-boot security wizard + dashboard/UX fixes
- **Mandatory first-boot / factory-reset credentials wizard.** A fully Reaper-authored, themed
  setup page (`Reaper_FirstBoot.asp`) now forces the admin **username + password** on a
  factory-fresh box (default `admin/admin` is disabled once setup completes, and "admin" is
  rejected as a password), then forces the wireless page until a **WiFi PSK** is set, before any
  other UI is reachable. Replaces the stock forced password-change gate (which lives in a closed
  blob and only changed the password). Upgrade-safe: the gate derives from live state, so a
  configured or upgraded box never sees it. This is the concrete mitigation for deferred finding
  **H15 (default admin creds)** and the primary credential-hygiene item from advisory
  **AA26-194A** (see `BACKLOG.md`). *Known limitation: the WiFi step releases on "configured",
  so an explicitly-open network can skip the PSK.*
- **Internet status now updates itself during boot.** The dashboard Internet card **and** the
  shell-header WAN pill poll the WAN state on their own and flip to Connected without a manual
  refresh — fast (~4 s) while disconnected, slow (~30 s) once up.
- **Waiting overlay for Reaper pages.** A reusable themed "applying" modal (modeled on the reboot
  overlay) now covers apply/arm actions on the Reaper-native pages that lacked one.
- **AI Advisor IP pin persists.** The client-IP pin is prefilled from the router and survives
  visits, reboots, and a later Save Settings (it was previously wiped to empty).

## v1.5.4 — QoS v5.1: download-policer metal tuning
- **Burst/rate fixes for the new download-side policer** from on-hardware tuning
  (2026-07-15). Small correctness rung on top of v1.5.3; no new features.

## v1.5.3 — QoS v5 download side + Traffic Analyzer Live (100 ms) + device identity
- **QoS v5: the download side.** A WAN-ingress RX policer (driven by the download bandwidth
  setting) plus a downstream DSCP→WMM class lift, so download traffic is now policed and
  classified like upload — previously the classful engine shaped upload only.
- **Traffic Analyzer "Live" tightened to 100 ms.** The collector tick and the page's Live
  option move together (200 ms → 100 ms) as a matched pair, with an in-flight request guard
  so a slow response skips ticks instead of stacking against the single-threaded web server.
- **Device identity rows.** Top Talkers and Top Devices now show the device **name** with an
  "IP · MAC" subline (names from the same source as the dashboard's client list), instead of
  raw addresses.

## v1.5.2 — Boot efficiency, round 1
- First fixes from the boot-behavior recon: the web UI no longer restarts when a USB drive
  mounts during bring-up, and watchdog wait paths were unblocked — trimming avoidable UI
  drops in the several-minute boot-stabilization window. (The wider boot-efficiency
  investigation remains open in `BACKLOG.md`.)

## v1.5.1 — GT-BE98 blob re-base (sibling models)
- The GT-BE98 ports' closed-source blobs were **re-based from the second-hand community
  import onto the official ASUS GPL drop** (102_39274), and the GT-BE98 quad-band gap was
  closed (`HAS_6G` — the 6 GHz radio was never enabled in the v1.5.0e port, the prime suspect
  in the GT-BE98 field report tracked in `BACKLOG.md`). Sibling-model build rung;
  no functional change to the RT-BE96U image.

## v1.5.0e — Factory-reset recovery fix + first sibling-model builds
- **Fixed the factory-reset redirect loop.** On a factory-clean box the first-run gate pages and
  Reaper's serve-time bounce redirected each other forever, so the UI never loaded and the router
  appeared bricked (recoverable only via the ASUS rescue tool). Setup/QIS pages are now excluded
  from the bounce. *Reported by tester PorscheT — credit him in the public release notes.*
- **First builds for sibling BCM4916 models.** GT-BE98 Pro, GT-BE98, and RT-BE86U (plus RT-BE96U)
  each built in both variants — closing the "wider BE-series support" investigation.
  Sibling models: flash only with a recovery path ready. (A GT-BE98 field report is tracked in
  `BACKLOG.md`.)
- **Reproducible branch builds.** The `be96u-only` branch now builds cleanly from a fresh
  checkout (it previously depended on uncommitted working-tree deletions).

## v1.5.0d — De-ASUS rebrand (UI only)
- **New wordmark banner.** The `REAPER1` wordmark banner replaces the previous logo everywhere it
  appeared: the dashboard and app-shell headers, the login/logout card, and the stock-page banner.
- **AiMesh backdrop.** The AiMesh node card now uses the `RLogo` artwork; the old ASUS logo asset is
  removed from the build entirely.
- **Live rail clock.** The "ASUS · Merlin · Reaper" wordmark at the top of the left rail is replaced
  by a themed, live, 24-hour **router-time clock** (date + seconds), on both the dashboard and the
  app shell. No functional/firmware change.

## v1.5.0c — Compliance: license headers + font license (no functional change)
- **SPDX license headers** (`GPL-2.0-only` + copyright) added to every Reaper-authored source
  file (the Traffic Analyzer and AI Advisor daemons, the theme-injection filter, the Reaper
  pages, CSS, and Makefiles) — provenance hygiene, no behavior change.
- **Font license shipped in the image.** The SIL Open Font License 1.1 text is now installed as
  `www/fonts/OFL.txt` so the license for the bundled Inter/Rajdhani web fonts travels with the
  firmware, as OFL 1.1 requires. Part of the 2026-07-13 release-compliance pass.

## v1.5.0b — Traffic Analyzer "Live (200ms)" mode + diag-aware AI Advisor
- **New "Live (200ms)" refresh mode** on the Traffic Analyzer. The collector's base tick moves
  from 1 s to 200 ms (work-time-paced so heavy samples never stretch the interval), giving the
  live WAN view true 5 Hz updates; the 1 s / 10 s / 30 s options remain and 1 s stays the default.
- **AI Advisor `initialize` instructions are now diagnostics-aware.** When a session has network
  diagnostics enabled, the Advisor is told the probes are active and to run them itself, instead
  of the previous static "read-only" wording that made it defer network probes back to the user.

## v1.5.0a — Network Diagnostics: AI network probes (+ security hardening)
- **AI Advisor network-diagnostics tier (AI Advisor image only).** When you explicitly allow it,
  the read-only Advisor can run bounded, read-only network probes — `ping`, `traceroute`,
  `DNS lookup`, `netstat` — so your own AI assistant can tell whether a problem sits at the
  **router, the client device, the ISP, or the wider internet**. It still cannot change a single
  setting.
  - **Off by default, per session.** An "Allow network diagnostics" checkbox on the arming
    card must be ticked *each time you arm*; the consent lives only in that session and never
    persists.
  - **Scoped + audited.** Every probe is fixed-argument (no shell), one-at-a-time, time-bounded,
    output-capped, and written to the system log. Targets are validated and resolved first, and
    loopback / link-local / ULA / private addresses that are **not** on this router's own LAN are
    refused — for IPv4 **and** IPv6 — so the Advisor cannot be turned into an internal-network scanner.
- **Security hardening.** The AI Advisor control endpoint now requires the router's request token
  on any state-changing action (CSRF protection); diagnostic input-validation, interface-name
  checks, and traffic-analyzer output escaping were tightened.
- **No bundled packet capture.** An earlier internal build carried a `tcpdump`-based "Packet
  Capture" page; it is **not** included — it pulled a large legacy dependency for a niche need.
  If you want packet capture, install `tcpdump` via Entware on a USB stick.
- **Metal-validated** on the RT-BE96U: the AI Advisor and its diagnostics tier verified on hardware.

## v1.4.9a — UI polish: navigation, in-rail language selector, AiMesh, System Info
- **Slimmer left navigation.** The side nav is back to just wide enough for the menu items and
  the "ASUS · Merlin · Reaper" wordmark on one line.
- **Language selector moved into the rail.** It now sits above the "General" heading as a compact
  "Language:" dropdown instead of in the topbar.
- **AiMesh card.** The router backdrop image now extends down behind the room selector so the
  dropdown sits on the image, up to the divider — closing the dark gap.
- **System Info "Features" row** now advertises Reaper's own packages (AI Advisor, Traffic
  Analyzer, HW QoS classful) alongside the stock
  capability list, so it reflects the true per-build feature set. UI/presentation only; both images.

## v1.4.9 — USB second factor made binding + AI Advisor lock-state UI fix
- **The USB key is now binding.** "Remove USB key" (unenroll) now requires the enrolled
  stick to be physically inserted — someone with only the admin login and the arming code can
  no longer strip the third factor, including via the deprovision-then-unenroll path. If the
  key is lost, a **factory reset / nvram clear** is the only way to clear it. This makes the
  USB factor tamper-resistant: removal is now at least as strong as arming.
- **The AI Advisor page reflects the lock immediately.** While a session is armed the page now
  re-polls the router every few seconds, so pulling the USB key (or a session timeout/disarm)
  flips the card to "locked" within seconds instead of counting down a session the router has
  already torn down. (The router-side teardown — firewall rule removed, session file deleted —
  already fired on key removal; this closes the front-end feedback gap.)
- Security/UI only, in the **AI Advisor image** (the standard/noMCP image has no Advisor, so it
  is unaffected).

## v1.4.8a — Bandwidth Limiter on the QoS page + language-selector fixes
- **Bandwidth Limiter moved onto the Reaper QoS page.** Choosing the Bandwidth Limiter mode
  now shows a per-device cap editor (pick a device or enter a MAC, set download/upload in
  Mb/s, enable/disable and remove rows — up to 32 devices) directly on the page instead of
  linking out to the stock editor. The old `QoS_EZQoS.asp` page is removed from the menu and
  any direct or framed hit redirects to the Reaper QoS page.
- **Language selector fixes (from v1.4.8 on-hardware testing):**
  - You can now switch **back to English**, and the dropdown shows the **active** language as
    selected. (ASUS's language list deliberately omits the current language, so it wasn't
    selectable; the current language is now included.)
  - The selector is more visible in the topbar — a globe icon, a crimson-tinted border, and
    brighter text.
- **"Traffic Analyzer" no longer scrolls the side nav sideways.** Five languages shipped that
  menu label as "English + native", which overflowed the rail; it now shows the native
  translation only, and nav labels ellipsize so no language can force a horizontal scrollbar.
- **Removed the red editor link** from the Bandwidth Limiter option (now that the editor lives
  on the page). Localization/UI only. Both images.

## v1.4.8 — Language packs + UI fixes
- **Language packs (i18n).** The five Reaper-native pages (dashboard, Traffic Manager,
  Traffic Analyzer, AI Advisor, and the app shell) were 100% hardcoded English and ignored
  the router's language setting. They are now fully tokenized (`<#...#>` dict entries) like
  every stock ASUS page, so they follow `preferred_lang`. Where a string already had an
  ASUS translation (menus, buttons, modes, common labels — ~70% of the chrome) the existing
  key is reused, so those localize **immediately in all 25 languages**. Reaper-specific
  strings (the QoS/Traffic/Advisor help prose) get new keys carrying English in every
  language for now — a translation drop-in point with no code change needed. 350 new dict
  keys added across all 25 language files, kept in lockstep.
- **Language selector in the Reaper topbar.** Reaper's chrome hid the stock language menu
  and offered no replacement, so the language could not be changed from the UI at all. A
  compact language dropdown now sits in the shell and dashboard topbars (populated with the
  router's compiled languages, localized names), applying the choice the same way the stock
  UI does.
- **Download Master advert removed** from the USB Application page — the advertised
  "PC-free download manager" install tile no longer appears.
- **Network Map USB icon** sizing corrected — the v1.4.7 change reframed the glyph because
  the icon is a sprite sheet; the slice is now scaled to its box so a plugged drive shows
  the clean centered glyph.
- **AiMesh backdrop** stretched to fill the card band so there is no dark gap below the ASUS
  logo and the room selector sits correctly.
- UI/localization only; no change to any underlying feature. Both images.

## v1.4.7 — UI polish + idle auto-logout
- **Idle auto-logout (15 min).** An unattended admin session now logs itself out after
  15 minutes of no activity (mouse/keyboard/touch), in the shell and inside the framed
  page alike. Closes the "walked away from the router page" exposure.
- **Traffic Analyzer** reading line now names the **selected timeframe** (Live / 24 hours /
  14 days / 1 year / By month) instead of always saying "Live".
- **Every page lands at the top** — switching pages in the app shell no longer leaves you
  scrolled down with the tab strip hidden.
- **Network Map USB tile:** the plugged-USB icon is centered in its ring, the disk-quota
  bar is removed, and a long disk name no longer clips.
- **AiMesh:** the backdrop behind the router/node name is now the ASUS logo instead of the
  stock room photo.
- Device/client icons already carry the red-on-black theme across the client-list pages
  (confirmed on hardware). UI/navigation only; no underlying feature change. Both images.

## v1.4.6 — Navigation cleanup: hide superseded and duplicate pages
- **Superseded stock pages are now hidden and redirected.** The stock Traffic Monitor
  and Statistic pages (replaced by the Reaper Traffic Analyzer) and the legacy QoS rule
  editors (replaced by the Reaper QoS page) are removed from the menu; visiting one by
  direct URL now bounces to its Reaper-native replacement instead of showing the dead
  stock page.
- **"Open NAT" removed from navigation.** It is just port forwarding, already covered by
  the Port Forwarding page — removed from the menu and the dashboard rail. The
  port-forwarding feature itself is unchanged and still reachable.
- **QoS page tidy-up.** Removed the "Related Pages" block at the bottom of the QoS panel;
  the one control it still pointed to (the per-device Bandwidth Limiter editor) now
  appears as a link inside the Bandwidth Limiter mode where it belongs.
- Navigation/UI only; no change to any underlying feature. Applies to both images.

## v1.4.5 — Exploit-mitigation build hardening (Reaper daemons)
- Compiles the two Reaper background daemons — the Traffic Analyzer collector
  (`rtrafd`, in both images) and the AI Advisor server (`rmcpd`, AI Advisor image
  only) — with modern exploit mitigations the stock BCM build omits: stack canaries
  (`-fstack-protector-strong`), buffer-overflow checks (`-D_FORTIFY_SOURCE=2`),
  format-string diagnostics (`-Wformat -Wformat-security`), position-independent
  executables (**PIE**), and **full RELRO** (`-Wl,-z,relro,-z,now`). The stock base
  ships neither stack canaries nor full RELRO, so this is a genuine hardening uplift
  for Reaper's own long-running processes.
- Build-only change (two Makefiles); no source or behaviour change. Verified on the
  built binaries: both are now position-independent with read-only relocations and
  stack-protection. Kept as its own release so the mitigation can be validated on
  hardware in isolation.
- Both images (Standard + AI Advisor) receive the `rtrafd` hardening; the AI Advisor
  image additionally hardens `rmcpd`.

## v1.4.4 — Security-review remediation, round 2 (defense-in-depth)
- Clears the remaining LOW / defense-in-depth items from the v1.4.2 code review
  (the HIGH/MEDIUM findings were fixed in v1.4.3). None was a live vulnerability;
  these tighten untrusted-input handling, cleanup, and CSRF posture.
- **Both images (Standard + AI Advisor):**
  - **Traffic Analyzer:** the persistent history database is now written safely on an
    untrusted USB mount — the file is created without following symlinks, is no longer
    world-readable, and the store directory is rejected if it isn't a real directory
    (blocking a planted symlink from redirecting history writes).
  - **Dashboard:** the live CPU/temperature/port tiles no longer evaluate the stock
    status responses as code — they parse them strictly as data, so an unexpected
    response can never execute.
- **AI Advisor image only:**
  - Clearing the arming code or removing the USB second factor now requires the current
    arming code, closing a cross-site-request path that a stale admin session could
    otherwise have ridden to weaken the advisor's setup. (Arming already required the
    code; this extends that to the two remaining state-changing actions.)
  - If the advisor ever exits uncleanly, its LAN firewall rule and session file are now
    swept away on the next boot instead of lingering.
- The Standard (no-AI-Advisor) image receives the Traffic Analyzer and Dashboard fixes
  and a matching version bump; the AI Advisor fixes are absent because that code isn't
  in it.

## v1.4.3 — Security-review remediation
- Fixes from a full multi-agent code review of the newest subsystems (AI Advisor,
  Traffic Analyzer, Hardware QoS, and the web UI). No router-compromise or
  secret-leak path was found; these harden availability and untrusted-input handling.
- **Both images (Standard + AI Advisor):**
  - **Traffic Analyzer:** a crafted history database (on a USB/JFFS store) could cause
    an out-of-bounds write — the on-disk header is now validated and its strings
    treated as untrusted. Per-client attribution no longer rescans the ARP table for
    every connection each second (a LAN device could otherwise spike router CPU); the
    optional latency-probe target is validated more strictly.
  - **Hardware QoS:** both ends of a QoS IP-range rule are now validated, closing a
    path where a malformed rule address could inject an extra firewall rule.
- **AI Advisor image only:**
  - A slow or stalled connection can no longer wedge the advisor and delay its
    self-lockdown — it now enforces a connection timeout, so session-expiry and
    USB-key-removal always take effect promptly.
  - Repeated bad-token attempts can no longer be used by an unauthenticated LAN device
    to shut down your active advisor session.
  - Constant-time token comparison and broader log-redaction as extra hardening.
- The Standard (no-AI-Advisor) image receives the Traffic Analyzer and QoS fixes and a
  matching version bump; the AI Advisor fixes are absent because that code isn't in it.

## v1.4.2 — AI Advisor: TLS via the router's own certificate
- The AI Advisor now serves **HTTPS using the router's own web (httpd) certificate**
  when one is loaded (the same `/etc/cert.pem` the router's web UI uses — **not** a
  separate cert), and falls back to plain HTTP when the router has no certificate.
  The arming page hands you the matching `https://` or `http://` connection URL
  automatically. (If the router's certificate is self-signed, your AI client may need
  to trust it.)
- **Friendly network names:** the advisor's wireless view now reports your real SSIDs
  (from the SDN profiles) instead of the internal onboarding IDs — still security
  *mode* only, never the Wi-Fi password.
- The **Standard (no-AI-Advisor) image was rebuilt to keep the version numbers in
  step** — it contains no AI Advisor code and is otherwise unchanged from v1.4.1.

## v1.4.1 — AI Advisor: optional USB second factor + clean two-build split
- **Mode B (optional USB key)** added to the AI Advisor: an opt-in physical second
  factor *on top of* the arming code. The router writes a generated key to your USB
  stick and stores only its fingerprint; when enrolled, arming also requires the
  stick, and removing it locks the advisor within ~1 second.
- **Two-build split finalized.** A single build flag (`RTCONFIG_REAPER_MCP`) produces
  either a build **with** the AI Advisor or one that **never compiled it in at all**
  (no daemon, no page, no menu, no settings — verified zero-trace), for users who
  want the MCP feature entirely absent.

## v1.4.0 — AI Advisor (optional, read-only LAN MCP server)
- New **optional** subsystem: a read-only [Model Context Protocol](https://modelcontextprotocol.io)
  server (`rmcpd`) that lets your **own** AI client (with your **own** API key) read
  the router's configuration and traffic to **audit and explain** it. It cannot
  change any setting - **yet**.
- Fenced hard to fit the project's threat model: **off by default**, never started at
  boot, **LAN-only**, read-only, secrets redacted, and gated behind a hashed **arming
  code** (a second factor beyond the admin password). Self-terminates on a session
  timeout. No API key is ever stored on the router; nothing is sent to any cloud by
  the router itself.

## v1.3.0 – v1.3.3 — Traffic Analyzer
- New native **Traffic Analyzer** subsystem (`rtrafd` collector + a Reaper-themed
  page): per-device, per-network, and per-QoS-class bandwidth with sub-daily history,
  live top-talkers, an optional monthly-quota warning, and an opt-in WAN latency
  probe. History storage is a required user choice (RAM / JFFS / USB).
- Accuracy reworked to read the Broadcom flow-accelerator's own flow table so
  per-device numbers are correct **with hardware acceleration on** (v1.3.1); endpoint
  and live-view fixes (v1.3.2); and a 1-second dual-cadence live view with a rolling
  chart and a refresh-rate selector (v1.3.3).

## v1.2.8 – v1.2.9 — Hardware QoS v3 and v4
- **QoS v3** (v1.2.8): aggregate rate cap, per-class guaranteed minimums, DSCP trust,
  and live per-class counters, on a native Traffic Manager page.
- **QoS v4** (v1.2.9): per-class weighted round-robin (WRR) weights and an
  experimental L4S (low-latency) flag.

## v1.2.7 — Remove the first-boot cloud-consent surface
- Removed the first-boot **QIS setup wizard's EULA / privacy-consent** screens and the
  Advanced privacy page (kept the AiMesh add-node wizard), and hardened an SNMP token
  path. Continues the de-cloud direction below.

## v1.2.1 – v1.2.6 — UI polish, stability, and code-scan hardening
- Post-login now lands directly on the Reaper dashboard (v1.2.1); a series of GUI
  theming sweeps and metal-tested fixes across VPN, USB, Network Analysis, and the QoS
  classful rule editor (v1.2.2 – v1.2.4); and a Reaper-authored-code security scan +
  performance pass (v1.2.5).

## v1.2 — De-cloud: attack-surface removal (consolidates the v1.1 betas)
- Removed AI-branded, cloud-coupled, and superfluous features to shrink the attack
  surface, consistent with the project's "local-only, no cloud, no fake-AI" direction:
  **Alexa / Google Assistant**, the **Trend Micro DPI engine** (AiProtection / DPI-based
  Adaptive QoS / web history), **AiCloud / WebDAV**, the **AiDisk** cloud-share wizard,
  and the **AAE / AiHome cloud tunnel** — each dropped along with its hooks, with the
  closed blobs left unmodified. Restored the local Speedtest.
- (These shipped incrementally as the `v1.1-beta1…beta5` images and were consolidated
  and released as **v1.2**, dropping the beta label.)

## v1.0 — Initial hardened release
- **Security hardening** of the open-source userspace: four audit rounds plus latent
  buffer hardening and an avahi mDNS CVE backport — the command-injection and
  buffer-overflow classes cleared across the ASUS/Merlin-authored userspace
  (per-finding detail in `REAPER-FIXES.md`).
- **Hardware QoS** — two engines ASUS never shipped: `qos_type=10` (hardware
  rate-shaping + PI2 AQM in the Broadcom Runner **with the flow accelerator left on**)
  and `qos_type=11` **Classful** (per-class priority queues), both validated on metal.
- **Reaper UI** — full matte-black + crimson rebrand and redesign: a live dashboard and
  an app-shell that loads stock settings pages unmodified, applied at serve time from a
  single httpd filter with a runtime kill-switch (`nvram set reaper_inject=0`).
- **Scheduled firmware-availability check** — fixed the dead stock setting and set it
  **default off** (no outbound update traffic unless you opt in; notification only,
  never auto-upgrade).
- Single-model tree: RT-BE96U only; all sibling BE models stripped.
