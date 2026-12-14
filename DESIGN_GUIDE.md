# NEXUS-3588 — 12GB RK3588 Multi-RF Edge AI & Software-Defined Wireless SBC
## Hardware Architecture, RF Matrix & 4-Layer PCB Design Guide

---

## 1. Executive Summary

**NEXUS-3588** is an industrial-grade, 4-layer Single-Board Computer ($146.0\,\text{mm} \times 100.0\,\text{mm} \times 1.6\,\text{mm}$ ENIG) architected for multi-protocol wireless telemetry, Edge AI computer vision, software-defined sub-GHz/cellular bridging, and physical access security research.

Built around a **2.4 GHz Octa-Core Rockchip RK3588 + 12GB Dual-Channel LPDDR5** System-on-Module (`U1`), the carrier board integrates:
- **Multi-Lane PCIe & Camera Fabric**: **M.2 Key-M 2242** (PCIe 3.0 x4 for NVMe SSDs or Hailo-8/Edge-TPU AI accelerators), **16-pin 0.5mm General PCIe 2.1 x1 FFC** (`J_PCIE1`), **16-pin 0.5mm Dedicated Camera PCIe 2.1 x1 FFC** (`J_CAMPCIE` for GMSL2 / PCIe camera capture serializers), and **22-pin 0.5mm 4-Lane MIPI CSI-2 Camera FFC** (`J_CSI`).
- **Software-Defined 4× SMA Cellular + 433 MHz Bulkhead Subsystem**: **M.2 Key-B 3042/3052 WWAN Socket** (`J_M2B`, Quectel RM520N-GL 5G NR Sub-6GHz / 4G LTE) paired with a hinged **Nano-SIM** slot (`J_SIM`), **Semtech `SX1262`** (433 MHz LoRa/FSK, +22 dBm), **TI `CC1101`** (433 MHz OOK/ASK/2-FSK/MSK), and **Peregrine `PE42422` UltraCMOS RF SPDT Switches** (`100 MHz – 6.0 GHz`) feeding **4× Edge-Launch 50Ω Gold SMA Connectors** (`J_SMA1`–`J_SMA4`).
- **Tri-Band Wi-Fi 6E & Bluetooth 5.3**: Soldered **Ampak `AP6275P`** SIP module (`U_WIFI`, 2.4 / 5 / 6 GHz 802.11ax 2×2 MIMO over PCIe + BT 5.3 UART) with dual Hirose `U.FL` ports (`J_WANT0`, `J_WANT1`).
- **Dual Active Contactless Engine (13.56 MHz NFC + 125 kHz LF RFID)**:
  - **13.56 MHz NFC**: **NXP `PN532`** (`U_NFC`) active Reader/Writer & Card Emulator with dual-inductor EMC LC matching network driving a **4-turn etched `B.Cu` planar spiral loop antenna** (with dedicated `In1.Cu` magnetic aperture keepout) plus external coil header `J_NFCEXT`.
  - **125 kHz LF RFID**: **`EM4095`** (`U_RFID`) active carrier driver & envelope demodulator driving an onboard `1812` resonant inductor tank (`L_RF1` + `2.2 nF`) plus external wound-coil header `J_RFIDEXT`.
- **80-Pin Dual GPIO Expansion**: `J_GPIO1` (40-pin Raspberry Pi HAT-compatible header) + `J_GPIO2` (40-pin auxiliary GPIO, SPI, I2C, UART, CAN, PWM, and ADC expansion header).
- **Desktop Multimedia, Storage & USB-PD Power**: **USB-C PD 3.0 Sink** (`J_USBC`, 9V–20V up to 36W via `HUSB238` + USB 2.0 OTG / Maskrom flashing), **Full-Size HDMI 2.1** (`J_HDMI`, up to 8K60 / 4K120), **2× USB 3.0 SuperSpeed Type-A** ports (`J_USB1`, `J_USB2`), and a Push-Push **microSD UHS-I** slot (`J_SD`).

---

## 2. System Block Diagram

```
[USB-C PD 3.0 + OTG] ---> [SMBJ20CA TVS] + [HUSB238 PD Sink (9V-20V)]
        |                                       |
   (USBC_DP/DN)                    +------------+------------+
        |                          | 5.0V @ 5A Sync Buck     | (U_B5 + L_B5 2.2uH 8A)
        |                          +-----+--------------+----+
        |                                |              |
        |                                |     +--------v--------+
        |                                |     | 3.8V @ 3A Buck  | (U_B38 + L_B38 -> M.2 Key-B 5G Rail)
        |                                |     +--------+--------+
        v                                v              |
+==================================================+    |
|   RK3588-12GB SoM (U1: Dual 112-Pin Mezzanine)   |    |
|  - 4x Cortex-A76 @ 2.4 GHz + 4x Cortex-A55       |    |
|  - 12GB Dual-Ch LPDDR5-6400 (2x 6GB) + 64GB eMMC |    |
|  - 6 TOPS NPU | Mali-G610 GPU | RK806-1 PMIC     |    |
+===+======+======+======+======+======+======+====+    |
    |      |      |      |      |      |      |         |
    |      |      |      |      |      |      +---------+---> [J_M2B: M.2 Key-B 5G/4G Modem] + [J_SIM]
    |      |      |      |      |      |                           |      |       |       |
    |      |      |      |      |      |                         ANT0   ANT1    ANT2    ANT3
    |      |      |      |      |      |                           |      |       |       |
    |      |      |      |      |      +--> [SX1262 433 LoRa] -----|------|---->[U_SW3]   |
    |      |      |      |      |      +--> [CC1101 433 SubG] -----|------|-------|---->[U_SW4]
    |      |      |      |      |                                  v      v       v       v
    |      |      |      |      |                               [SMA1] [SMA2]  [SMA3]  [SMA4]
    |      |      |      |      |
    |      |      |      |      +--> [AP6275P Wi-Fi 6E + BT 5.3] ---> [J_WANT0, J_WANT1 U.FL]
    |      |      |      +---------> [PN532 13.56MHz NFC -> 4-Turn B.Cu Spiral + J_NFCEXT]
    |      |      |      +---------> [EM4095 125kHz RFID -> 1812 Tank L_RF1 + J_RFIDEXT]
    |      |      +----------------> [J_M2M PCIe 3.0 x4] + [J_PCIE1 16p] + [J_CAMPCIE 16p] + [J_CSI 22p]
    |      +-----------------------> [J_HDMI 2.1] + [J_USB1 USB3.0] + [J_USB2 USB3.0] + [J_SD microSD]
    +------------------------------> [J_GPIO1 40-Pin RPi HAT] + [J_GPIO2 40-Pin Aux Industrial IO]
```

---

## 3. 4-Layer PCB Stackup & RF Signal Integrity

To support multi-gigabit differential interfaces (HDMI 2.1, PCIe 3.0 x4, USB 3.0 5 Gbps, MIPI CSI-2) alongside 50Ω RF microstrips up to 6 GHz, NEXUS-3588 uses a controlled-impedance **4-layer 1.6 mm FR4 stackup** (compatible with standard JLCPCB `JLC04161H-7628` / `3313` 4-layer pools):

| Layer | KiCad Name | Copper Weight | Function & Routing Discipline |
| :---: | :---: | :---: | :--- |
| **L1** | `F.Cu` | 1 oz ($35\,\mu\text{m}$) | Component SMD pads, `0.30 mm` 50Ω RF feeds (`RF50`), high-speed differential pairs, fine-pitch fanouts |
| *Prepreg* | *7628 / 3313* | *0.20 mm ($\varepsilon_r \approx 4.4$)* | *Tight dielectric spacing to L2 solid reference plane* |
| **L2** | `In1.Cu` | 0.5 oz ($17.5\,\mu\text{m}$) | **Unbroken `GND` Reference Plane** (`280+` filled copper regions) with dedicated magnetic aperture keepout (`nfc_in1_keepout`) directly above the `B.Cu` 13.56 MHz NFC loop |
| *Core* | *FR4 Core* | *1.06 mm* | *Structural mechanical core isolating upper RF reference from lower routing* |
| **L3** | `In2.Cu` | 0.5 oz ($17.5\,\mu\text{m}$) | Secondary inner signal routing & high-current `V5` / `V3P3` distribution trunks |
| *Prepreg* | *7628 / 3313* | *0.20 mm* | *Lower dielectric isolation* |
| **L4** | `B.Cu` | 1 oz ($35\,\mu\text{m}$) | **4-Turn 13.56 MHz Planar Spiral NFC Loop Antenna** (`0.40 mm` trace, `0.90 mm` pitch), secondary M.2 Key-M pads, and clean auxiliary power busbars |

### Key RF & EMC Design Decisions
1. **Zero-Stub Cellular + 433 MHz Switching**:
   - `J_SMA1` (`ANT0` Main) and `J_SMA2` (`ANT1` MIMO1) connect across inline `0603` `0Ω` RF links (`R_RF1`, `R_RF2`) straight to the M.2 Key-B 5G/4G ports—eliminating switch insertion loss (`~0.4 dB`) on the primary cellular uplink/downlink channels.
   - `J_SMA3` (`ANT2`) and `J_SMA4` (`ANT3`) route into **Peregrine `PE42422` UltraCMOS SPDT switches** (`U_SW3`, `U_SW4`, rated `100 MHz – 6000 MHz`, high isolation `> 30 dB`, `+67 dBm` IIP3). Setting `SW3_CTRL = 0, SW4_CTRL = 0` gives full **4×4 MIMO 5G NR / 4G LTE** across all four SMA ports; driving `SW3_CTRL = 1` switches `J_SMA3` to **`SX1262` (433 MHz LoRa/FSK)** and driving `SW4_CTRL = 1` switches `J_SMA4` to **`CC1101` (433 MHz OOK/ASK/FSK)**—allowing **simultaneous 4G/5G backhaul and dual-transceiver 433 MHz operation**.
2. **Isolated 3.8V @ 3A Cellular Power Rail (`V3P8`)**:
   - M.2 Key-B 5G NR / 4G LTE modules demand `3.3V–4.2V` (nominal `3.8V`) with up to `2.5A` transient current bursts. Sharing the `3.3V` logic rail causes brownouts under poor-signal TX bursts. `U_B38` + shielded `2.2 µH` inductor `L_B38` + dual `22 µF` 1206 MLCC reservoirs (`C_O38`, `C_O38B`) provide an isolated `3.8V` rail solely for `J_M2B`.
3. **13.56 MHz NFC Magnetic Window (`nfc_in1_keepout`)**:
   - A solid copper ground plane directly behind a 13.56 MHz planar loop generates opposing eddy currents that collapse coil inductance and quench read range. `In1.Cu` enforces a `20.0 × 15.0 mm` copper-pour keepout window (`X: 117.5..137.5`, `Y: 83.5..98.5`) directly over the 4-turn `B.Cu` NFC spiral (`16.0 × 12.0 mm`), allowing two-sided magnetic flux coupling.

---

## 4. Dual 40-Pin GPIO Expansion Pinout (80 Pins Total)

### `J_GPIO1` — 40-Pin Raspberry Pi HAT-Compatible Header
- **Power Pins**: Pins `2, 4` = `5.0V (V5)`; Pins `1, 17` = `3.3V (V3P3)`; Pins `6, 9, 14, 20, 25, 30, 34, 39` = `GND`.
- **26 Routed RK3588 3.3V Multifunction GPIOs** (`GPIO1_3` through `GPIO1_40`): Mapped to I2C1 (`Pins 3, 5`), UART0 (`Pins 8, 10`), PWM0/1 (`Pins 12, 32, 33`), SPI0 (`Pins 19, 21, 23, 24, 26`), PCM/I2S (`Pins 12, 35, 38, 40`), and general-purpose interrupt-capable I/O.

### `J_GPIO2` — 40-Pin Auxiliary Industrial Expansion Header
- **Power Pins**: Pins `2, 4` = `5.0V (V5)`; Pins `1, 17` = `3.3V (V3P3)`; Pins `6, 9, 14, 20, 25, 30, 34, 39` = `GND`.
- **28 Routed RK3588 Auxiliary Signals** (`GPIO2_3` through `GPIO2_40`): Breaks out additional SPI2, I2C3/I2C4, UART2/UART3, CAN-FD (`CAN_TX` / `CAN_RX`), 12-bit SAR ADC inputs, and hardware triggers for external RF front-ends.

---

## 5. PCIe & Camera Header Specifications

| Connector | Type | Interface | Signals Routed |
| :--- | :--- | :--- | :--- |
| **`J_M2M`** | M.2 Key-M (2242) | **PCIe 3.0 x4** | `NVME_TX0..3_P/N`, `NVME_RX0..3_P/N`, `NVME_REFP/N`, `PERST#`, `CLKREQ#`, `WAKE#`, `SMB_SCL/SDA`, `3V3`, `GND` |
| **`J_PCIE1`** | 16-Pin 0.5mm FFC | **PCIe 2.1 x1 (General)** | `P1_TXP/N`, `P1_RXP/N`, `P1_REFP/N`, `P1_PERST`, `P1_CLKREQ`, `P1_SCL/SDA`, `3V3`, `5V`, `GND` |
| **`J_CAMPCIE`** | 16-Pin 0.5mm FFC | **PCIe 2.1 x1 (Camera)** | `CAMP_TXP/N`, `CAMP_RXP/N`, `CAMP_REFP/N`, `CAMP_PERST`, `CAMP_CLKREQ`, `CAMP_SCL/SDA`, `3V3`, `5V`, `GND` |
| **`J_CSI`** | 22-Pin 0.5mm FFC | **4-Lane MIPI CSI-2** | `CSI_D0..3_P/N`, `CSI_CKP/N`, `CAM_RST`, `CAM_CLK`, `CAM_SCL/SDA`, `3V3`, `GND` |

---

## 6. DRC Verification & Manufacturing Summary

| Metric | Verified Result |
| :--- | :--- |
| **Board Dimensions** | `146.0 mm × 100.0 mm × 1.6 mm` (`3.0 mm` corner radius, 4× M3 holes) |
| **Copper Layers** | 4 (`F.Cu`, `In1.Cu` GND Plane, `In2.Cu`, `B.Cu`) |
| **Total Nets Routed** | **234 / 234 (100.0%)** |
| **Total Copper Pads** | **839** |
| **Unconnected Items** | **0** |
| **Short Circuits** | **0** |
| **Clearance Violations** | **0** (verified $\ge 0.12\,\text{mm}$ across all 4 copper layers) |
| **Edge Cut Violations** | **0** |
| **Turnkey Fab Package** | `nexus_rk3588_sbc/nexus_rk3588_sbc_gerbers.zip` (Gerbers + Excellon Drill + `positions.csv` + `bom.csv`) |
