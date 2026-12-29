# Reaper Firmware — Installation & Rollback Guide

> **Doc status:** current as of **v4.2.0** · 2026-12-27 <!--@stamp-->

**Applies to:** Reaper (Asuswrt‑Merlin fork: the 3006.102.10 base for all eight models from v4.0.0; up to v3.9.0 the GT‑BE98, GT‑BE19000, BQ16 and BQ16 Pro were on 3006.102.8, as was every model before v3.6.0), current release **v4.0.0** <!--@pubver--> (`3006.102.10_Reaper_v<version>`) — the newest **published** release, available for all eight models on [Releases](https://github.com/TheUnboundDeveloper/AM-Reaper/releases); newer rungs sit beside it as `_BETA` pre-releases — for the **ASUS RT‑BE96U** (Broadcom BCM4916, WiFi 7). This guide is written for the RT‑BE96U specifically; Reaper also ships for the sibling BCM4916 models **RT‑BE86U**, **RT‑BE88U**, **GT‑BE98**, **GT‑BE98 Pro**, **GT‑BE19000**, **ZenWiFi BQ16** and **ZenWiFi BQ16 Pro**, and the **same flash and rollback procedure below applies to each — using that model's own image**.
**Status:** user‑facing. The Web UI install path (§3), the factory reset and the rollback are the paths this project uses on every release. Items marked **⚠ VERIFY ON UNIT** — the rescue‑mode details and any anti‑rollback gate — are stated from general ASUS/Merlin behaviour; confirm them on your own unit before relying on them.

> **Read first — flash only the image built for your exact model.** These instructions cover the RT‑BE96U; if you have a sibling model (RT‑BE86U / RT‑BE88U / GT‑BE98 / GT‑BE98 Pro / GT‑BE19000 / ZenWiFi BQ16 / ZenWiFi BQ16 Pro) follow the same steps with that model's image. Flashing an image built for a different model/SoC can brick the router. Do **not** cross‑flash between models. Always keep a stock ASUS firmware file **for your exact model** on hand before you begin (your rollback/rescue image).

---

## 1. What you’re flashing

Reaper ships two build variants. A recovery loader image is produced by every build but is **not** published on Releases (it is available on request):

| File | What it is |
|------|-----------|
| `RT-BE96U_3006_<series>_<EXTENDNO>_nand_squashfs.pkgtb` (`<series>`: `102.10`; `102.8` on images older than v3.6.0, and up to v3.9.0 on the GT‑BE98, GT‑BE19000, BQ16 and BQ16 Pro) | The **AI Advisor** firmware (includes the optional MCP server). |
| — with `_BETA` in `<EXTENDNO>` | A **pre-release** (beta) from the development branch `Dev-Uni` (`Dev` or `Dev-102.8` up to v3.9.0). Same install steps; less testing behind it. The router reports the same string on the dashboard and the About page, so you can always check which channel the firmware you are running came from. A release carries no marker. |
| — with `_ALPHA` in `<EXTENDNO>` | A **test build** of v3.9.0 or older, from the time the one-tree build was being proven. It does not look for updates: install v4.0.0 or later on it by hand once, from the Releases page. No image is stamped `_ALPHA` from v4.0.0. |
| `RT-BE96U_..._noMCP_...pkgtb` | The **Standard** firmware: the same image **without** the AI Advisor / MCP server compiled in (choose this if you don’t want the MCP feature present at all). |
| `..._loader.pkgtb` | **Recovery loader only** — used in Rescue Mode, *not* a normal firmware. Don’t flash this from the Web UI as your firmware. |

- Output format is **`.pkgtb`** (BCM NAND), not `.trx`.
- Confirm the file’s SHA‑256 against the published checksum before flashing. A truncated/corrupt image is a common cause of a failed flash.
- Pick **one** variant: **Standard** (`noMCP`) *or* **AI Advisor** (no `noMCP` in the file name). The MCP server in the AI Advisor build is **off until you explicitly arm it** — it is never started at boot — so that build is safe to run without ever enabling MCP.

> **v1.5.0a note:** the bundled **Packet Capture (tcpdump)** page has been **removed** — the firmware ships no packet-capture tool. Power users who want capture can install `tcpdump` on a USB stick via Entware (`opkg install tcpdump`). This keeps the image free of that dependency and its attack surface.

---

## 2. Pre‑flight checklist (do this every time)

1. **Back up your current config.** Coming from stock or Merlin: Web UI → *Administration → Restore/Save/Upload Setting* → **Save**, and store the `.cfg` off the router. Already on Reaper: *Administration → Backup & Restore* → **Download full backup**, and store the `.rbk` off the router.
2. **Download a stock ASUS RT‑BE96U firmware** from ASUS support and keep it with the Reaper image. This is your rollback and your rescue image. ⚠ VERIFY ON UNIT: confirm it’s the exact RT‑BE96U file.
3. **Be on a recent stock firmware first.** If you’re far behind, update to a recent official ASUS RT‑BE96U firmware *before* flashing Reaper. This avoids nvram/bootloader‑format mismatches. ⚠ VERIFY ON UNIT: whether the BE96U enforces any minimum‑version / anti‑rollback gate.
4. **Use a wired connection** (Ethernet from PC to a LAN port). Never flash over Wi‑Fi.
5. **Uninterruptible power.** Do not lose power mid‑flash — a firmware flash is recoverable, an interrupted **bootloader** write generally is not.
6. **Note your access details** (admin password, LAN IP). Plan to factory‑reset after flashing (below), which clears them.

---

## 3. Install — normal path (Web UI)

1. Log into the router (the factory LAN address on these models is `192.168.50.1`).
2. Go to **Administration → Firmware Upgrade**.
3. **Manual firmware upload** → select `RT-BE96U_..._nand_squashfs.pkgtb` (the standard or noMCP firmware, **not** the `_loader`). On the first flash from stock firmware the upload may be refused: run `nvram set DOWNGRADE_CHECK_PASS=1` over SSH, then upload again.
4. Upload and let it flash. **Do not touch power.** The router writes the image and reboots on its own (this can take several minutes).
5. Wait for it to come back up (power LED solid). If the UI doesn’t load, give it another minute and hard‑refresh.

### Strongly recommended after a major version change: reset to defaults
A cross‑major upgrade can leave stale nvram. To avoid odd behaviour:

1. After the first successful boot, go to **Administration → Backup & Restore** and use the factory-reset box (or hold the physical **Reset** button per §6). Leave *Restore to factory default settings while clearing all content and data logs* ticked (the default): that also erases `/jffs`, where Reaper keeps its rule lists.
2. Reconfigure from scratch (don’t restore the old `.cfg` across a major version if you can avoid it — re‑enter settings, or restore only if the versions are close).

### Verify the install
- **Administration → System / firmware version** shows the Reaper build.
- **System Info → Capabilities** lists the feature flags the image was built with, and the **About** page (the scythe mark at the foot of the menu) its patch count and upstream base.
- Internet + Wi‑Fi work.

---

## 4. Install — Rescue Mode (CFE / TFTP) path

Use this if the Web‑UI flash fails, or the router won’t boot normally. This is also the **un‑brick** path (§5).

1. Set your PC to a **static IP** on the router’s rescue subnet — commonly `192.168.1.10 / 255.255.255.0`, gateway `192.168.1.1`. ⚠ VERIFY ON UNIT.
2. Power the router **off**.
3. **Enter Rescue Mode:** hold the **Reset** button (some ASUS models use **WPS** — ⚠ VERIFY ON UNIT which one the BE96U uses) while powering **on**, and keep holding until the **power LED blinks slowly** (indicating rescue/recovery mode). Release.
4. Push the firmware using the **ASUS Firmware Restoration utility** (Windows/macOS tool from ASUS support) pointed at `192.168.1.1`, **or** a manual `tftp` PUT of the `.pkgtb` to `192.168.1.1`. Use the recovery `_loader` image if the utility requires the loader; otherwise the standard firmware. ⚠ VERIFY ON UNIT which image the BE96U’s recovery flow expects.
5. Wait for the write to complete and the router to reboot. Do not interrupt power.
6. Set your PC’s network back to DHCP and log in.

---

## 5. Rollback to stock ASUS firmware

Rolling back is the same operation as installing, using the **stock ASUS RT‑BE96U** image instead of Reaper:

- **Easiest:** Web UI → **Administration → Firmware Upgrade** → upload the **stock ASUS `.pkgtb`** → reboot → then **factory‑reset / format JFFS** (§3) so no Reaper nvram remains.
- **If the UI is unavailable:** use **Rescue Mode** (§4) to push the stock image.
- After rolling back, do a **factory reset** and reconfigure. ⚠ VERIFY ON UNIT: whether the BE96U enforces an anti‑rollback / minimum‑version gate that could block a downgrade to an older stock build (if so, roll back to a stock build at or above your current version). On the GT‑BE98 and GT‑BE98 Pro the stock board-id and downgrade checks are on from v4.1.0: the web upload and the rescue page refuse an image without the unit's board id.

There is **no cloud/account tie‑in** to undo — Reaper is de‑clouded, so rollback is purely a firmware re‑flash.

---

## 6. Recovery / un‑brick — and what actually bricks

**Physical Reset button (factory reset):** with the router on, hold **Reset** ~10 s until the power LED flashes, then release; it reboots to defaults. ⚠ VERIFY ON UNIT: exact hold time / LED behaviour on the BE96U.

**If it won’t boot at all → Rescue Mode (§4).** On ASUS routers the **bootloader (CFE/U‑Boot) is a separate region that a normal firmware flash does not overwrite**, so a bad *firmware* flash almost always recovers via Rescue Mode + a known‑good image.

**Brick taxonomy — set expectations honestly:**
- **Bad firmware image / interrupted firmware write → recoverable** via Rescue Mode. This is the common, fixable case.
- **Corrupted bootloader (CFE) → hard brick**, generally requiring serial/JTAG. This is why you never interrupt power and never flash a wrong‑model image.
- **⚠ Do not assume automatic dual‑partition rollback.** ASUS consumer routers historically do not expose Netgear‑style automatic A/B failover; the reliable safety net is **Rescue Mode + your saved stock image**, not an assumed auto‑rollback. ⚠ VERIFY ON UNIT: whether the BE96U keeps a usable second image.

**Golden rules:** keep a stock image staged · flash wired · never cut power mid‑flash · never cross‑flash another model.

---

## 7. This‑version security notes for installers

- **MCP / AI Advisor (the build without `noMCP` in its name):** off by default and **never started at boot**. It only runs after you explicitly *arm* it (with an arming code, optionally a USB key), binds to the LAN only, and pins the client. If you don’t want it present at all, install the **Standard** (`noMCP`) variant.
- **MCP diagnostics tier:** even after arming, the active network‑diagnostics tools (ping/traceroute/DNS/netstat) stay **off until you separately opt in per session**. Leave that opt‑in off unless you’re actively using it.
- **De‑clouded by design:** no AiCloud, no AiMesh cloud, no TrendMicro/bwdpi, no ASUS account, no phone‑home. This removes several known ASUS cloud vulnerability classes outright.
- **Keep WAN management off.** Do not enable remote/WAN administration or WAN SSH. The biggest real‑world ASUS threats target the internet‑facing management surface; keeping admin LAN‑only is your best protection.
- **Wi‑Fi chipset advisory (not fixable in firmware):** the BCM4916 WiFi‑7 radio shares a Broadcom software base with a known over‑the‑air 5 GHz denial‑of‑service issue (a malformed frame can drop the 5 GHz radio until reboot). This lives in the proprietary Broadcom blob, not Reaper’s code, and cannot be patched by this firmware — it is noted here for awareness.

---

*Questions marked ⚠ VERIFY ON UNIT are the ones to confirm on your own RT‑BE96U before you need them: the rescue button (Reset vs WPS) and LED sequence, the exact recovery image the BE96U’s restoration flow expects, whether a second/rollback image exists, and any minimum‑version/anti‑rollback enforcement on downgrade.*
