# NEXUS-3588 — 12GB RK3588 Multi-RF Edge AI & Software-Defined Wireless SBC

[![KiCad 10](https://img.shields.io/badge/KiCad-10.0-blue.svg)](https://kicad.org)
[![Revision](https://img.shields.io/badge/Hardware-Rev%202.0-purple.svg)]()
[![Stackup](https://img.shields.io/badge/Stackup-4--Layer%20ENIG-teal.svg)]()
[![Routing](https://img.shields.io/badge/Routing-100%25%20(257%20Nets)-brightgreen.svg)]()
[![DRC](https://img.shields.io/badge/DRC%2FERC-0%20Errors%20%7C%2035%2F35%20Diff--Pairs-success.svg)]()

**NEXUS-3588 (Rev 2.0)** is a custom 4-layer Single-Board Computer (`146.0 mm × 100.0 mm`, 133 components, 993 copper pads, 257 nets) built around a **2.4 GHz Octa-Core Rockchip RK3588 + 12GB Dual-Channel LPDDR5** compute core, integrating high-speed PCIe 3.0 / camera expansion, **80-pin dual GPIO headers**, **Wi-Fi 6E + Bluetooth 5.3**, **dual active 13.56 MHz NFC + 125 kHz LF RFID**, and a **4-port SMA RF bulkhead subsystem** routed from an **M.2 Key-B 5G NR / 4G LTE WWAN modem** with hardware wideband RF switching into **433 MHz ISM (`SX1262` LoRa + `CC1101` Sub-GHz OOK/FSK)**.

### ✨ Rev 2.0 Production Hardware Upgrades (All Verified 0 ERC / 0 DRC)
- **Dedicated 3.3V @ 4A Synchronous Buck (`U_B33`, `L_B33`, `C_B33B`, `R_F331/2`, `C_O33A/B`):** Powers `V3P3` directly from `V5` with full high-current headroom for NVMe SSDs, `AP6275P` Wi-Fi 6E, and 433 MHz RF transceivers.
- **3× RF Crystal Oscillators & SX1262 Power Network:** `Y_LORA` (32 MHz TCXO/XTAL + `L_LDCC` 15 µH DC-DC buck + `C_LPA1/2` PA decoupling + `R_LDIO2`), `Y_CC` (26 MHz XTAL), and `Y_NFC` (27.12 MHz XTAL on `U_NFC.28/29`) — **0 floating ERC nets**.
- **18× Inline High-Speed AC-Coupling Capacitors:** `220 nF` series caps on all PCIe TX lanes (`NVME_TX0..3`, `CAMP_TX`, `P1_TX`, `WIFI_TX`) and `100 nF` series caps on USB 3.0 SuperSpeed TX (`USB1_SSTX`, `USB2_SSTX`).
- **35 / 35 Length-Matched Differential Pairs:** All 35 PCIe 3.0, HDMI 2.1, USB 3.0/2.0, and MIPI CSI-2 pairs serpentine-tuned to **`<= 0.15 mm`** intra-pair skew (worst-case **`0.109 mm`**).
- **50Ω Controlled-Impedance RF Microstrips:** All 36 `F.Cu` RF feedlines (`ANT0..3`, `SMA1..4`, `WIFI_ANT0/1`) widened to exact **`0.35 mm`** (50Ω on JLCPCB `JLC04161H-7628`) with 13 coplanar `GND` stitching vias.
- **7× ESD TVS Protection Arrays + 12× I2C 4.7 kΩ Pull-Ups + NFC Spiral Return (`NT_NFC`):** Full IEC 61000-4-2 ESD protection on USB-C, USB 3.0 ×2, HDMI 2.1, microSD, and Nano-SIM; pull-ups on all 6 I2C buses; `B.Cu` `NetTie-2` closing the 4-turn NFC planar spiral antenna.

---

## ⚡ Key Hardware Specifications

| Subsystem | Implementation | Key Capabilities |
| :--- | :--- | :--- |
| **Processor & RAM** | **RK3588-12GB SoM** (`U1`, Dual 112-pin B2B) | 4× Cortex-A76 @ **2.4 GHz** + 4× Cortex-A55 @ 1.8 GHz, **12GB LPDDR5-6400** (2× 6GB), 6 TOPS NPU, Mali-G610 MP4 GPU, 64GB eMMC 5.1, RK806-1 PMIC |
| **GPIO Expansion** | **80 Pins Total** (`J_GPIO1` + `J_GPIO2`) | `J_GPIO1`: 40-pin Raspberry Pi HAT-compatible header; `J_GPIO2`: 40-pin Aux GPIO / SPI / I2C / UART / PWM / CAN / ADC header |
| **PCIe & Camera Headers** | **`J_M2M` + `J_PCIE1` + `J_CAMPCIE` + `J_CSI`** | **M.2 Key-M 2242** (PCIe 3.0 x4 NVMe/AI) + **16-pin General PCIe x1 FFC** + **16-pin Dedicated Camera PCIe x1 FFC** (GMSL2/Capture) + **22-pin 4-Lane MIPI CSI-2 Camera FFC** |
| **USB-C, HDMI & USB 3.0** | **`J_USBC` + `J_HDMI` + `J_USB1` + `J_USB2`** | **USB-C PD 3.0 Sink** (9V–20V up to 36W via `HUSB238` + USB OTG flashing), **Full-Size HDMI 2.1** (8K60/4K120), **2× USB 3.0 SuperSpeed Type-A** (5 Gbps) |
| **Removable Storage & SIM** | **`J_SD` + `J_SIM`** | Push-Push **microSD UHS-I** boot/storage slot + Hinged **Nano-SIM** socket wired directly to M.2 Key-B UIM bus |
| **Wi-Fi 6E & Bluetooth** | **Ampak `AP6275P`** (`U_WIFI` + `J_WANT0/1`) | Soldered Tri-Band **Wi-Fi 6E** (2.4 / 5 / 6 GHz 802.11ax 2×2 MIMO over PCIe) + **Bluetooth 5.3** (UART + control) + 2× Hirose `U.FL` antenna ports |
| **4× SMA Switchable Cellular / 433 MHz Matrix** | **M.2 Key-B (`J_M2B`) + `PE42422` (`U_SW3/4`) + `SX1262` (`U_LORA`) + `CC1101` (`U_CC`)** | 4× Edge-Launch 50Ω Gold SMA ports (`J_SMA1..4`): software AT/QMI switches **4G LTE ↔ 5G NR**, while wideband 0.1–6.0 GHz UltraCMOS RF SPDT switches (`PE42422`) dynamically switch SMA ports into **433 MHz LoRa** and **433 MHz OOK/ASK/FSK** |
| **Active 13.56 MHz NFC** | **NXP `PN532`** (`U_NFC`) + Etched Spiral + `J_NFCEXT` | Active 13.56 MHz NFC Reader/Writer & Card Emulator with EMC LC matching network, **4-turn etched `B.Cu` planar spiral antenna** (with `In1.Cu` magnetic keepout aperture), and 2-pin external NFC coil header |
| **Active 125 kHz LF RFID** | **`EM4095`** (`U_RFID`) + `L_RF1` + `J_RFIDEXT` | Active 125 kHz Low-Frequency RFID Reader/Writer/Cloner front-end with `1812` resonant coil tank (`L_RF1` + `2.2 nF`) and 2-pin external coil header |
| **Power Architecture** | **`D_TVS` + `U_PD` + `U_B5` + `U_B38` + `U_B33`** | `SMBJ20CA` surge protection, USB-PD 9V–20V negotiation, **5.0V @ 5A** primary synchronous buck (`L_B5`), **3.8V @ 3A** dedicated low-ripple 5G cellular buck (`L_B38`), and **3.3V @ 4A** dedicated system/NVMe/RF buck (`L_B33`) |

---

## 📡 4× SMA Multi-Band RF Switching Truth Table (4G / 5G / 433 MHz)

The 4× edge-launch 50Ω SMA connectors (`J_SMA1`–`J_SMA4`) combine **modem-level RAT selection (4G LTE vs. 5G NR)** across all four M.2 Key-B ports (`ANT0`–`ANT3`) with **hardware GPIO-controlled UltraCMOS SPDT RF switching (`PE42422`, 100 MHz – 6.0 GHz, 0.35 dB insertion loss)** into the dual onboard 433 MHz transceivers:

| Operating Mode | Modem AT / QMI Mode | `SW3_CTRL` (GPIO) | `SW4_CTRL` (GPIO) | `J_SMA1` (`ANT0`) | `J_SMA2` (`ANT1`) | `J_SMA3` (Switched) | `J_SMA4` (Switched) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **5G NR 4×4 MIMO** | `5G NR Sub-6` | `LOW (0)` | `LOW (0)` | 5G Main TX/RX | 5G MIMO1 | 5G MIMO2 / GNSS | 5G MIMO3 / DIV |
| **4G LTE 4×4 MIMO** | `4G LTE Only` | `LOW (0)` | `LOW (0)` | 4G Main TX/RX | 4G MIMO1 | 4G MIMO2 / GNSS | 4G Diversity |
| **Hybrid 4G/5G + Dual 433 MHz** | `4G/5G Auto` | `HIGH (1)` | `HIGH (1)` | 4G/5G Main | 4G/5G MIMO1 | **433 MHz LoRa (`SX1262`)** | **433 MHz OOK/FSK (`CC1101`)** |
| **5G + 433 MHz LoRa Gateway** | `4G/5G Auto` | `HIGH (1)` | `LOW (0)` | 4G/5G Main | 4G/5G MIMO1 | **433 MHz LoRa (`SX1262`)** | 4G/5G Diversity |
| **5G + 433 MHz Sub-GHz Transceiver** | `4G/5G Auto` | `LOW (0)` | `HIGH (1)` | 4G/5G Main | 4G/5G MIMO1 | 4G/5G MIMO2 / GNSS | **433 MHz OOK/FSK (`CC1101`)** |

> **Antenna Note:** Attach wideband cellular/sub-GHz whips (410 MHz – 6000 MHz) or band-matched 433 MHz / 5G antennas to `J_SMA3` and `J_SMA4` according to the active RF profile before transmitting +22 dBm on `SX1262`.

---

## 📦 Manufacturing & Design Files

- **KiCad 10 4-Layer Routed PCB:** [`nexus_sbc.kicad_pcb`](nexus_sbc.kicad_pcb)
- **KiCad 10 Project File:** [`nexus_sbc.kicad_pro`](nexus_sbc.kicad_pro)
- **Atopile Architecture Spec:** [`main.ato`](main.ato) / [`ato.yaml`](ato.yaml)
- **Custom Footprints Library:** [`footprints.pretty/`](footprints.pretty/)
- **DRC Verification Report:** [`drc_report.txt`](drc_report.txt) / [`drc_report.json`](drc_report.json)
- **Automated Rev 2.0 Re-Check Script:** [`verify_rev2_audit.py`](verify_rev2_audit.py) & [`upgrade_rev2.py`](upgrade_rev2.py)
- **Order-Ready Gerbers, Drill, BOM & Pick-and-Place ZIP:** [`nexus_rk3588_sbc_gerbers.zip`](nexus_rk3588_sbc_gerbers.zip)
- **Full Engineering Design Guide:** [`DESIGN_GUIDE.md`](DESIGN_GUIDE.md)
- **Hardware Audit & 7-Phase Bench Test Plan:** [`TEST_AND_AUDIT_PLAN.md`](TEST_AND_AUDIT_PLAN.md)

> **Pre-Fabrication Verification Note:** Component pin-to-signal footprints for the custom RK3588 SoM B2B mezzanine and reference QFN ICs are architectural reference mappings; cross-check against the exact chosen SoM vendor pinout (e.g., Radxa CM5 / Core-3588J) and IC datasheets prior to turnkey PCBA production.
