# Source Availability & Written Offer (GPL v2 & v3)

> **Doc status:** current as of **v3.6.5** · 2026-11-02 <!--@stamp-->

This document is how **Reaper** satisfies the "complete corresponding source"
obligation of the GNU General Public License — **version 2** for the base and the
bulk of the firmware (see [`../LICENSE`](../LICENSE)), and **version 3** for the
GPLv3 components it bundles (Samba, GNU wget, GNU nano — see § 5) — for every
GPL-covered portion of the firmware.

Read this together with [`../LICENSE.reaper`](../LICENSE.reaper) (what is and is not
Reaper's own work) and [`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md)
(bundled third-party and proprietary components).

---

## 1. What the complete corresponding source is

The Reaper firmware is a derivative of Asuswrt-Merlin, which is a derivative of
ASUS's GPL firmware release. The **complete corresponding source** for the
GPL-covered portions of any Reaper build is, deterministically:

1. **The upstream Asuswrt-Merlin source**, at the exact pinned base:
   - Repository: <https://github.com/Asuswrt-Merlin/asuswrt-merlin.ng>
   - Commit: **`ca72a61f8bc`** (Asuswrt-Merlin 3006.102.10, ASUS GPL 102_40585; untagged upstream)
   - Up to v3.5.0 the base was tag `3006.102.8-beta2`, commit `a7ebfa133a`
   - From v3.6.0 to v3.9.0 the GT-BE98, GT-BE19000, ZenWiFi BQ16 and BQ16 Pro were built from the
     `Dev-102.8` branch on that older base (commit `a7ebfa133a`). For those versions the per-model
     release tag holds that branch's copy of this file, patch series and overlays: their
     corresponding source. From v4.0.0 they are built from the tree described here.
   - (Equivalently, ASUS's own GPL source tarball for the applicable RT-BE
     model — RT-BE96U / RT-BE86U / RT-BE88U / GT-BE98 / GT-BE98 Pro / GT-BE19000 /
     ZenWiFi BQ16 / ZenWiFi BQ16 Pro — from
     <https://www.asus.com/support> provides the same GPL/Broadcom sources.)
2. **The Reaper patch series** in [`../patches/`](../patches/) — the full set of
   `git format-patch` files that transform the pinned upstream tree into the
   Reaper source tree, including all build scripts, Makefiles, and configuration
   changes needed to control compilation and installation.
3. **The build instructions** in [`DEV-SETUP.md`](DEV-SETUP.md) and the
   pinned build inputs (toolchain, host environment) in
   [`../DEPENDENCIES.md`](../DEPENDENCIES.md).

Applying the patch series to the pinned upstream commit reproduces the Reaper
source tree byte-for-byte under `release/src/router` (verified with
`git am --keep-cr`, plus the hash-pinned `overlays/openssl-3.5-source.tar.gz` for the
OpenSSL 3.5 source tree; see [`../patches/README.md`](../patches/README.md)). The
vendor's own `libnvram.so`/`libwlcsm.so` pair (a closed Broadcom component) is carried
unmodified: ASUS's 102_40585 pair, which the 3006.102.10 base carries, or, for a model whose
platform tree comes from an older ASUS GPL (every 3006.102.8 model), the pair from ASUS's
public 9.0.0.6.102_42015 firmware, shipped as `overlays/wlcsm-42015-blobs.tar.gz`, hash-pinned. That
reconstructed tree, built per `DEV-SETUP.md`, is the complete corresponding
source for the GPL portions of the RT-BE96U image.

**The sibling models** are that same tree plus up to four more inputs from
[`../overlays/`](../overlays/), each SHA-256 pinned beside it and applied by the
clean-room build ([`../build-scripts/ci/container_build.sh`](../build-scripts/ci/container_build.sh)):

- **`<MODEL>.patch`** — every sibling. The model's identity overlay: its build
  target in `target.mak`, its banner and animated header, and the pages that
  reference them (11 to 25 files). Reaper-authored source, in `git format-patch`
  form like the series.
- **`<MODEL>-platform.tar.gz`** — GT-BE98, GT-BE19000, ZenWiFi BQ16 and ZenWiFi BQ16
  Pro. The model's platform tree (`router-sysdep.<model>` and the model's files
  under `release/src/router`), which the pinned base does not carry because these
  models come from different ASUS GPL releases. It holds GPL source and the vendor's
  prebuilt components, as ASUS published them in that model's GPL release. The
  GT-BE98's closed components are the ASUS GPL 102_40585 set as published in
  the Asuswrt-Merlin gnuton tree (github.com/Asuswrt-Merlin/asuswrt-merlin.ng-gnuton,
  release 3006.102.9_1-gnuton1); its boot loader objects are from 102_39274.
- **`uboot-rtl8372-*.tar.gz`** — the models whose boot loader drives a Realtek
  RTL8372 switch (RT-BE86U, GT-BE98, GT-BE98 Pro, GT-BE19000). One prebuilt object,
  `RTL_OBJS.o`, linked into u-boot. ASUS distributes it as an object file in its
  boot-loader release, and Reaper has no source for it; it is carried unmodified.
- **`hndnvram-40585.sh`** — the 3006.102.8 line only (v3.6.3). The Wi-Fi start-up script
  from ASUS GPL 102_40585 (Asuswrt-Merlin `d7c6a53e440`), carried as published and swapped in over the
  known older copy in those models' platform trees.

The RT-BE96U, RT-BE88U and both BQ16 models take no u-boot archive. With these
applied, the reconstructed tree for a sibling is the complete corresponding source
for the GPL portions of that model's image, in the same sense as above. The
prebuilt components inside the platform and u-boot archives are vendor binaries,
under the vendor notice in [`README.proprietary`](README.proprietary) and listed in
[`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md).

**Per-release verification.** [`BUILD-PROVENANCE.md`](BUILD-PROVENANCE.md) and the
machine-readable [`../provenance/manifest.json`](../provenance/manifest.json) pin,
for each published image, the exact **Git tree hash** of `release/src/router` it
was built from, together with the image SHA-256 and the build/verification logs.
The [`verify-provenance`](../.github/workflows/verify-provenance.yml) CI workflow
re-derives that tree hash from the published patches on every run, so anyone can
confirm — automatically — that the published image corresponds to the published
source with nothing added or omitted.

> **Why patches instead of a source dump.** The full buildable tree (~10.6 GB)
> contains proprietary Broadcom/ASUS/Trend Micro/Tuxera components that are
> **licensed for use on genuine ASUS hardware only** and that this project has
> **no right to redistribute** (see [`README.proprietary`](README.proprietary)
> and [`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md)). Pinning the exact
> public upstream commit and shipping the GPL delta as patches provides the
> complete corresponding source for the GPL parts **without** redistributing the
> proprietary parts — apart from the few vendor files listed above that the
> clean-room build cannot obtain from the pinned base, carried unmodified in
> `overlays/`. GPL v2's obligation attaches to the GPL-covered work.

---

## 2. Written Offer (GPL v2 §3(b))

> **The maintainer of Reaper offers, to any third party, for a period of at
> least three (3) years from the date on which any Reaper binary firmware image
> was last distributed, to provide a complete machine-readable copy of the
> complete corresponding source code for the GPL-covered portions of that image,
> under the terms of the GNU General Public License, version 2, for a charge no
> greater than the maintainer's actual cost of physically performing the source
> distribution.**
>
> To request source, open an issue on this repository, or email the project
> address in [`../SECURITY.md`](../SECURITY.md) / [`../LICENSE.reaper`](../LICENSE.reaper)
> with the subject line "GPL source request" and the exact version string of the
> image you received. The corresponding source is also published directly in
> this repository (upstream pin + `patches/`) per §1, which independently
> satisfies GPL v2 §3(a) for any recipient who obtains a binary accompanied by
> this repository.

This offer is honored regardless of whether ASUS or Asuswrt-Merlin ever
incorporate any change upstream. It is **not** conditioned on any future event.

---

## 3. Getting a build

Reaper firmware images are **publicly hosted in this GitHub repository.** A
flashable build for every model in the ASUS RT-BE Series (RT-BE96U / RT-BE86U /
RT-BE88U / GT-BE98 / GT-BE98 Pro; the GT-BE19000 from v3.1.4, the ZenWiFi BQ16 from v3.3.2 and the
ZenWiFi BQ16 Pro from v3.3.4, as prereleases) is published on
the [**Releases**](https://github.com/TheUnboundDeveloper/AM-Reaper/releases)
page — one per-model release per version (`v<version>-<MODEL>`), each carrying
both variants plus a `SHA256SUMS-<MODEL>-<version>.txt`. The in-tree
[`../releases/`](../releases/) folder holds only the firmware update check's
manifest, not images.

Each image is published **from the same repository as its complete corresponding
source** (§1: the `patches/` series against the pinned upstream commit, plus
`provenance/` tying each published image back to its source tree). Hosting the
binary and its source together is a GPL v2 **§3(a)** delivery — every downloader
receives the source alongside the image, with no separate request or written
offer required.

**Which file.** Pick your **model**, then the **variant** — `Standard` (no AI
Advisor) or the `…_MCP` **AI Advisor** image (the optional, off-by-default MCP
build). Verify the download against the release's `SHA256SUMS` file before
flashing. Recovery `_loader.pkgtb` images are not published (see the release
process notes); they are available on request if you need one.

**Older or unlisted versions.** If you need a specific version that is no longer
on the Releases page, email **theunbounddeveloper@outlook.com** with the model,
variant, and version and it will be provided with its corresponding source.

Under GPL v2 you may use, study, modify, and redistribute the GPL-covered
portions freely; if you ship a modified build, please brand it as your own (see
[`../LICENSE.reaper`](../LICENSE.reaper) § 3(c)).

> **Note.** A build bundles proprietary Broadcom/ASUS/Trend Micro/Tuxera
> components licensed for use on genuine ASUS hardware only. They are provided for
> flashing your own ASUS RT-BE Series router and are **not** separately licensed
> for redistribution. See § Proprietary components in
> [`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md).

---

## 4. If you redistribute a Reaper image

GPL v2 requires that GPL binaries travel with either the corresponding source
(**§3(a)**) or a copy of a written offer like §2 above (**§3(b)/§3(c)**), and
with the GPL license text itself; GPL v3 imposes the equivalent, plus the
Installation Information of § 5. Concretely, any place that hosts a Reaper
`.pkgtb` image **must** also carry, at minimum:

- [ ] the applicable license texts — GPL v2 ([`../LICENSE`](../LICENSE)) and, for the
      bundled GPLv3 / LGPL components, [`../LICENSES/`](../LICENSES/),
- [ ] either the corresponding source (this repo / the `patches/` series against
      the pinned upstream commit) **or** a verbatim copy of the §2 written offer,
- [ ] [`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md).

A firmware-image host that carries **only** the images, a README, and checksums
does **not** satisfy GPL v2. (This was the defect that took the earlier
image-hosting repository offline; do not re-publish images without the above.)

> **Separate, unresolved question — proprietary components.** A compiled `.pkgtb`
> image also bundles the proprietary Broadcom/ASUS/Trend Micro/Tuxera binaries,
> which are licensed for genuine ASUS hardware only and are **not** covered by
> the GPL offer above. Whether, and how, compiled images that bundle those
> components may be redistributed publicly is a question for a qualified
> attorney — it is **not** resolved by this document, which addresses only the
> GPL source obligation. See [`../THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md)
> § Proprietary components.

---

## 5. GPL v3 & LGPL components — source + Installation Information (GPL v3 § 6)

The firmware bundles components licensed under **GPL v3** — notably **Samba
4.15.13a** (the SMB3 file server), **GNU wget**, and **GNU nano** — and **LGPL
v2.1** shared libraries (glib, avahi, libdaemon, …). Their license texts ship in
[`../LICENSES/`](../LICENSES/): [`GPL-3.0.txt`](../LICENSES/GPL-3.0.txt) and
[`LGPL-2.1.txt`](../LICENSES/LGPL-2.1.txt), alongside the GPL v2 text at the repo
root and the per-license map in [`../LICENSES/README.md`](../LICENSES/README.md).

**Complete corresponding source** for these components is provided by the same
mechanism as § 1: the pinned upstream tree plus the [`../patches/`](../patches/)
series reconstructs the exact source of every GPL- and LGPL-covered component in
the image. No additional step is required for the v3 parts.

**Installation Information (GPL v3 § 6 / anti-tivoization).** A Reaper firmware
image is a "User Product" running on a consumer device, so GPL v3 additionally
requires the information needed to install a modified version of the GPLv3
components on that device. Reaper imposes **no lock** of its own:

- the complete **build** procedure is [`DEV-SETUP.md`](DEV-SETUP.md) +
  [`../build-scripts/`](../build-scripts/) + the pinned inputs in
  [`../DEPENDENCIES.md`](../DEPENDENCIES.md);
- the **flash / recovery** procedure is
  [`INSTALL-AND-ROLLBACK.md`](INSTALL-AND-ROLLBACK.md) (GUI *Administration →
  Firmware Upgrade*, and ASUS Firmware Restoration for recovery).

Together these are the Installation Information: you can build a modified image
from this source and flash it to the same class of ASUS RT-BE device by the same
path Reaper itself is installed. Reaper neither requires nor withholds any signing
key. (The stock ASUS bootloader's own signature handling is a vendor property of
the hardware, unchanged by Reaper — Reaper adds no cryptographic restriction on
user-built firmware.)

## 6. Third-party components Reaper modifies

GPL v2 §2(a) asks that a modified file carry a notice saying it was changed and when. Every file Reaper changes
carries a comment naming Reaper and the date of the change beside the changed lines, and every change is a
commit in the patch series ([`../patches/`](../patches/)). This table is the overview: which third-party
programs Reaper ships modified, the upstream release each is based on, and what kind of change Reaper makes.
Per-change detail is in [`CHANGELOG.md`](CHANGELOG.md) and [`REAPER-FIXES.md`](REAPER-FIXES.md).

| Component | Upstream base in the image | Reaper's changes |
|---|---|---|
| Linux kernel | 4.19.294 (Broadcom BSP 5.04) | Security fixes backported from later 4.19.y stable releases (the 4.19 branch is end-of-life), privilege checks on Broadcom netlink and `/proc` interfaces, and build-configuration changes (unused protocols and modules off) |
| dnsmasq | 2.93 | Reaper's Wallguard and Dreadwatch lookup engines, an EDNS option that carries the asking device's address from Encrypted DNS, and hardening of the files it writes |
| strongSwan | 6.0.4 | Fixes backported from strongSwan 6.0.5-era releases: EAP-PEAP/TTLS, rekey collisions, PKCS#5/#7 parsing, RADIUS and SIM/AKA length checks, constant-time RSA, X.509 NameConstraints |
| inadyn | 2.10.0 (as ASUS ships it) | Log lines redact credentials and tokens (`log_redact()`) |
| miniupnpd | 2.3.11 | Logs the User-Agent a UPnP client sends (bounded, cut at the first control character), to diagnose clients that fail to map a port |
| net-snmp | 5.9.4 | A SET with an empty (NULL) value no longer crashes the agent |
| libcodb | as ASUS ships it | SQL built with `%Q` quoting throughout |
| Tor | 0.4.9.13 | No source change: updated to the upstream release that carries its security fixes (Tor is off unless switched on) |
| vsftpd | 3.x as ASUS ships it | Not modified (the FTP server is off unless switched on) |

The table lists the components a full code review on 2026-11-03 identified with their bases; it records what
Reaper changed, not a hunk-by-hunk comparison with each upstream release. Components that ship unmodified apart
from ASUS's own changes are covered by section 1 and the ASUS GPL source.
