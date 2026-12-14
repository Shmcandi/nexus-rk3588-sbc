# NEXUS-3588 (Rev 2.0) — Hardware Audit Results & Complete Verification Test Plan

## 1. Automated Pre-Fabrication Re-Check Results (Rev 1.0 → Rev 2.0)

Verified via [`verify_rev2_audit.py`](verify_rev2_audit.py) and [`merge_and_verify.py`](merge_and_verify.py) on [`nexus_sbc.kicad_pcb`](nexus_sbc.kicad_pcb):

| Verification Category | Rev 1.0 Baseline | Rev 2.0 Verified Result | Status |
| :--- | :---: | :---: | :---: |
| **Total Footprints / Pads / Nets** | 75 / 870 / 234 | **133 / 993 / 257** (+58 Rev 2.0 parts) | **PASS** |
| **ERC Single-Pin / Floating Nets** | 7 floating (`LORA_XTA/B`, `CC_XOSC`, `LORA_DCC`, `LORA_DIO2`, `NFC_ANT_B`) | **0 floating nets** | **PASS** |
| **Geometric & Topological DRC** | 0 errors | **PASS (0 errors)** — 0 unconn, 0 shorts, 0 clearance (`>= 0.12 mm`), 0 edge | **PASS** |
| **Dedicated 3.3V High-Current Rail** | Missing (`V3P3` relied on SoM) | **3.3V @ 4A Sync Buck** (`U_B33`, `L_B33`, `C_B33B`, `R_F331/2`, `C_O33A/B`) | **PASS** |
| **RF Reference Oscillators** | 0 crystals | **3× Crystals**: `Y_LORA` (32 MHz + `L_LDCC` 15 µH), `Y_CC` (26 MHz), `Y_NFC` (27.12 MHz) | **PASS** |
| **PCIe 3.0 & USB 3.0 AC-Coupling** | 0 series caps | **18× Inline Caps** (`14× 220 nF` PCIe TX + `4× 100 nF` USB 3.0 SSTX) | **PASS** |
| **Diff-Pair Intra-Pair Skew (`<= 0.15 mm`)** | 15 / 35 passing (worst `28.5 mm`) | **35 / 35 PASS** (worst `NVME_RX2P/N = 0.109 mm`) | **PASS** |
| **50Ω RF Microstrip Width (`F.Cu`)** | `0.14–0.20 mm` (~75Ω) | **36 / 36 `F.Cu` RF segments at `0.35 mm`** (50Ω on `JLC04161H-7628`) + 13 GND stitching vias | **PASS** |
| **External Port ESD Protection** | USB-C TVS only | **7× ESD TVS Arrays** (USB-C, USB1, USB2, HDMI ×2, microSD, Nano-SIM) | **PASS** |
| **I2C Bus Pull-Up Resistors** | 0 pull-ups | **12× `4.7 kΩ` Pull-Ups** across all 6 I2C buses (`NFC`, `CAM`, `HDMI`, `NVME`, `CAMP`, `P1`) | **PASS** |
| **Onboard 13.56 MHz NFC Spiral** | Open inner tip (`NFC_ANT_B`) | **Closed via `NT_NFC`** (`NetTie-2` on `B.Cu` bridging `NFC_ANT_A ↔ NFC_ANT_B`) | **PASS** |
| **Turnkey Fab Archive (`gerbers/`)** | 12 files (75 parts) | **12 production files** (`68` grouped BOM lines, `129` POS placements) | **PASS** |

---

## 2. 7-Phase Hardware Bring-Up & Production Verification Test Plan

### Phase 1: Bare-Board & PCBA Pre-Power Inspection
- **Fab House E-Test:** 100% flying-probe netlist open/short test against IPC-D-356 netlist + controlled impedance coupon (`50 Ω ±10%` single-ended RF, `85 Ω / 90 Ω / 100 Ω ±10%` differential).
- **Pre-Power Resistance Checks (DMM, SoM unpopulated):**
  - `VBUS` to `GND`: `> 10 kΩ`
  - `V5` to `GND`: `> 1 kΩ`
  - `V3P8` to `GND`: `> 1 kΩ`
  - `V3P3` to `GND`: `> 500 Ω`
- **Visual / X-Ray:** Verify QFN thermal-pad solder coverage (`U_LORA`, `U_CC`, `U_NFC`, `U_SW3/4`, `U_WIFI`) and 0.4 mm / 0.5 mm fine-pitch B2B & M.2 alignment.

### Phase 2: Power Tree & PD 3.0 Bring-Up (SoM Unpopulated First)
- Apply current-limited 5V bench supply (500 mA limit) to `J_USBC`; verify `V5` = `5.00 V ±2%`, `V3P8` = `3.80 V ±2%`, `V3P3` = `3.30 V ±2%`.
- Connect USB-C PD 3.0 source (20V/3A); verify `HUSB238` (`U_PD`) negotiates 20V on `VBUS` cleanly.
- **Load & Ripple Test (20 MHz BW scope, spring-ground probe):**
  - `V5` @ 4A load: ripple `< 50 mVpp`, transient droop `< 150 mV`.
  - `V3P8` @ 2.5A pulsed GSM/5G burst (577 µs pulse): droop `< 120 mV`.
  - `V3P3` @ 3A load (`U_B33`): ripple `< 40 mVpp`, inductor temp `< 65 °C`.

### Phase 3: Compute Core, Boot & Storage Bring-Up
- Seat RK3588-12GB SoM (`U1`), power on, capture UART debug console (1.5 Mbps).
- Verify all 8 CPU cores (4× A76 @ 2.4 GHz + 4× A55 @ 1.8 GHz) and full `12 GB` LPDDR5 via `memtester 10G 2`.
- Verify microSD (`J_SD`) UHS-I boot & `fio` read/write integrity, eMMC 5.1 throughput, and USB-C OTG MaskROM flashing.

### Phase 4: High-Speed Interfaces (PCIe 3.0, USB 3.0, HDMI 2.1, MIPI CSI-2)
- **M.2 Key-M (`J_M2M`):** Populate Gen3 x4 NVMe SSD; verify `lspci -vv` shows `LnkSta: Speed 8GT/s, Width x4`, `0` AER correctable/uncorrectable errors over 30-min `fio` stress.
- **PCIe x1 FFC Headers (`J_PCIE1`, `J_CAMPCIE`):** Verify link training (Gen2/Gen3 x1) and I2C control plane (`P1_SCL/SDA`, `CAMP_SCL/SDA`).
- **USB 3.0 Type-A (`J_USB1`, `J_USB2`):** Verify 5 Gbps SuperSpeed enumeration (`lsusb -t` `5000M`) and `> 350 MB/s` sustained transfer.
- **HDMI 2.1 (`J_HDMI`):** Verify EDID read (`HDMI_SCL/SDA`), HPD, CEC, and 4K60 / 4K120 / 8K60 output with zero sparkles.
- **MIPI CSI-2 (`J_CSI`):** Capture 4-lane raw frames (`v4l2-ctl`) with zero CRC/ECC frame drops.

### Phase 5: RF, Cellular 4G/5G, 433 MHz Switching, Wi-Fi 6E & NFC/RFID
- **VNA S-Parameter Sweep (100 MHz – 6.0 GHz on `J_SMA1..4`):**
  - Return loss `S11 < -12 dB` (target `< -15 dB`) at 433 MHz, 700–960 MHz, 1.7–2.7 GHz, 3.3–5.0 GHz.
  - Switch insertion loss (`PE42422` `U_SW3/4`): `< 0.8 dB` @ 433 MHz, `< 1.2 dB` @ 3.5 GHz.
  - Switch isolation (active vs. unselected port): `> 25 dB` @ 433 MHz, `> 18 dB` @ 3.5 GHz.
- **4G LTE / 5G NR Modem (`J_M2B` + `J_SIM`):** Verify Nano-SIM detection, AT/QMI RAT switching (`4G LTE Only` ↔ `5G NR Sub-6`), and throughput across `J_SMA1..4`.
- **433 MHz ISM (`SX1262` + `CC1101`):** Toggle `SW3_CTRL`/`SW4_CTRL` HIGH; verify `+22 dBm` LoRa TX (`SX1262`) on `J_SMA3` (spectrum analyzer harmonic suppression `> 45 dBc`) and OOK/FSK TX/RX (`CC1101`) on `J_SMA4`.
- **Wi-Fi 6E & BT 5.3 (`U_WIFI` `AP6275P`):** Verify PCIe enumeration, 2.4 / 5 / 6 GHz iperf3 throughput, and BT 5.3 UART HCI scan.
- **13.56 MHz NFC (`U_NFC` `PN532`):** Verify 27.12 MHz crystal oscillation (`Y_NFC`), coil resonance @ `13.56 MHz`, and Type-A/B/F tag read/emulation on both onboard spiral and `J_NFCEXT`.
- **125 kHz LF RFID (`U_RFID` `EM4095`):** Verify 125 kHz carrier on `L_RF1` and EM4100/T5577 card read/write.

### Phase 6: 80-Pin Dual GPIO & Peripheral Verification
- Loopback test all 54 active signal pins across `J_GPIO1` (40-pin RPi HAT) and `J_GPIO2` (40-pin Aux IO): GPIO high/low, SPI, I2C, UART, PWM, CAN, and ADC.

### Phase 7: Thermal, Power & EMC / ESD Soak
- 4-hour simultaneous stress (`stress-ng` CPU+NPU + NVMe `fio` + 5G TX + 433 MHz TX + Wi-Fi 6E): verify RK3588 die `< 85 °C`, buck inductors (`L_B5`, `L_B38`, `L_B33`) `< 75 °C`.
- ESD contact/air discharge verification (`±4 kV` contact / `±8 kV` air per IEC 61000-4-2) on `J_USBC`, `J_USB1/2`, `J_HDMI`, `J_SD`, `J_SIM`, and SMA shells.
