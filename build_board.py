"""
NEXUS-3588 SBC - parametric 4-layer KiCad 10 board builder + Freerouting autorouter.

Stackup: F.Cu (signal) / In1.Cu (GND plane) / In2.Cu (signal + power) / B.Cu (signal)
Board  : 146.0 x 100.0 mm

Rev 2.0 Upgrade Pipeline:
  1. `build_board.py`        -> Base 4-layer placement & Freerouting SES export
  2. `merge_and_verify.py`   -> S-expression merge, In1.Cu GND plane pour, DRC verification
  3. `upgrade_rev2.py`       -> Adds 58 Rev 2.0 components (3.3V @ 4A buck, 3x RF crystals,
                                18x PCIe/USB3 AC-coupling caps, 7x ESD TVS arrays, 12x I2C
                                pull-ups, NT_NFC spiral return), 0.35mm 50-Ohm RF widening +
                                GND via stitching, and 35/35 <= 0.15mm diff-pair length matching
  4. `export_deliverables.py`-> RS-274X Gerbers, Excellon drill, BOM, POS, and turnkey ZIP
  5. `verify_rev2_audit.py`  -> Automated ERC, DRC, SI/PI, RF, BOM, and Gerber re-check

NOTE: IC pin-to-signal maps (PD, bucks, SX1262, PN532, EM4095, PE42422, AP6275P, M.2 sockets,
      RK3588 SoM B2B) are architecture-level reference assignments. Verify every IC against its
      datasheet before ordering fabrication/assembly.
"""
import math
import os
import subprocess
import sys
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "nexus_sbc.kicad_pcb")
DSN = os.path.join(HERE, "nexus_sbc.dsn")
SES = os.path.join(HERE, "nexus_sbc.ses")
JAR = os.path.join(ROOT, "tools", "freerouting-1.9.0.jar")
LIB = r"C:\Program Files\KiCad\10.0\share\kicad\footprints"
PRETTY = os.path.join(HERE, "footprints.pretty")

W, H = 146.0, 100.0
FM = pcbnew.FromMM


def v2i(x, y):
    return pcbnew.VECTOR2I(FM(x), FM(y))


def ang(a):
    return pcbnew.EDA_ANGLE(a, pcbnew.DEGREES_T)


# ----------------------------------------------------------------------------------------------
# Signal allocation on the 224-pin SoM B2B connector (Bank A = pads 1..112, Bank B = 113..224)
# ----------------------------------------------------------------------------------------------
G1_PINS = [3, 5, 7, 8, 10, 11, 12, 13, 15, 16, 18, 19, 21, 22, 23, 24, 26, 29, 31, 32, 33, 35, 36, 37, 38, 40]
G2_PINS = [3, 5, 7, 8, 10, 11, 12, 13, 15, 16, 18, 19, 21, 22, 23, 24, 26, 27, 28, 29, 31, 32, 33, 35, 36, 37, 38, 40]
G1_GND = [6, 9, 14, 20, 25, 30, 34, 39]
G2_GND = [6, 9, 14, 20, 25, 30, 34, 39]


def lanes(prefix):
    return [f"{prefix}_TX{n}{p}" for n in range(4) for p in "PN"] + [f"{prefix}_RX{n}{p}" for n in range(4) for p in "PN"]


BANK_A = (
    ["GND", "GND", "V5", "V5", "V5", "V5", "V3P3", "V3P3", "GND", "GND"]
    + [f"GPIO1_{p}" for p in G1_PINS]
    + ["GND", "USBC_DP", "USBC_DN", "GND"]
    + ["HDMI_D2P", "HDMI_D2N", "HDMI_D1P", "HDMI_D1N", "HDMI_D0P", "HDMI_D0N", "HDMI_CKP", "HDMI_CKN",
       "HDMI_CEC", "HDMI_SCL", "HDMI_SDA", "HDMI_HPD", "GND"]
    + ["USB1_DP", "USB1_DN", "USB1_SSTXP", "USB1_SSTXN", "USB1_SSRXP", "USB1_SSRXN",
       "USB2_DP", "USB2_DN", "USB2_SSTXP", "USB2_SSTXN", "USB2_SSRXP", "USB2_SSRXN", "GND"]
    + ["SD_CLK", "SD_CMD", "SD_D0", "SD_D1", "SD_D2", "SD_D3", "SD_DET", "GND"]
    + [f"NVME_{n}" for n in lanes("X")[0:0]]
)
NVME = ([f"NVME_TX{n}{p}" for n in range(4) for p in "PN"] + [f"NVME_RX{n}{p}" for n in range(4) for p in "PN"]
        + ["NVME_REFP", "NVME_REFN", "NVME_PERST", "NVME_CLKREQ", "NVME_WAKE", "NVME_SCL", "NVME_SDA", "GND"])
CSI = ["CSI_D0N", "CSI_D0P", "CSI_D1N", "CSI_D1P", "CSI_CKN", "CSI_CKP", "CSI_D2N", "CSI_D2P", "CSI_D3N",
       "CSI_D3P", "CAM_RST", "CAM_CLK", "CAM_SCL", "CAM_SDA"]
BANK_A += NVME + CSI

M2B_SIG = ["M2B_DP", "M2B_DN", "SIM_VCC", "SIM_RST", "SIM_CLK", "SIM_IO", "M2B_PWROFF", "M2B_RESET",
           "M2B_WDIS", "M2B_UTX", "M2B_URX"]
RFCTL = ["SW3_CTRL", "SW4_CTRL", "RF_SCK", "RF_MOSI", "RF_MISO", "LORA_CS", "LORA_RST", "LORA_BUSY",
         "LORA_DIO1", "CC_CS", "CC_GDO0", "CC_GDO2"]
NFC_SIG = ["NFC_SCL", "NFC_SDA", "NFC_IRQ", "NFC_RST"]
RFID_SIG = ["RFID_SHD", "RFID_MOD", "RFID_DEMOD", "RFID_CLK"]
WIFI_SIG = ["WIFI_TXP", "WIFI_TXN", "WIFI_RXP", "WIFI_RXN", "WIFI_REFP", "WIFI_REFN", "WIFI_PERST",
            "WIFI_WAKE", "WIFI_CLKREQ", "WL_REG_ON", "BT_REG_ON", "BT_TX", "BT_RX", "BT_RTS", "BT_CTS"]
CAMP = ["CAMP_TXP", "CAMP_TXN", "CAMP_RXP", "CAMP_RXN", "CAMP_REFP", "CAMP_REFN", "CAMP_PERST", "CAMP_CLKREQ",
        "CAMP_SCL", "CAMP_SDA"]
P1 = ["P1_TXP", "P1_TXN", "P1_RXP", "P1_RXN", "P1_REFP", "P1_REFN", "P1_PERST", "P1_CLKREQ", "P1_SCL", "P1_SDA"]
BANK_B = (["GND"] + [f"GPIO2_{p}" for p in G2_PINS] + ["GND"] + M2B_SIG + ["GND"] + RFCTL + NFC_SIG + RFID_SIG
          + ["GND"] + WIFI_SIG + ["GND"] + CAMP + ["GND"] + P1)

assert len(BANK_A) <= 112, len(BANK_A)
assert len(BANK_B) <= 112, len(BANK_B)
BANK_A += ["GND"] * (112 - len(BANK_A))
BANK_B += ["GND"] * (112 - len(BANK_B))
SOM_NETS = {str(i + 1): n for i, n in enumerate(BANK_A + BANK_B)}
for c in ("SH",):
    SOM_NETS[c] = "GND"

# ----------------------------------------------------------------------------------------------
# Connector pin maps
# ----------------------------------------------------------------------------------------------
USBC = {"A1": "GND", "B12": "GND", "A12": "GND", "B1": "GND", "SH": "GND", "A4": "VBUS", "B9": "VBUS",
        "A9": "VBUS", "B4": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USBC_DP", "B6": "USBC_DP",
        "A7": "USBC_DN", "B7": "USBC_DN"}
HDMI = {"1": "HDMI_D2P", "2": "GND", "3": "HDMI_D2N", "4": "HDMI_D1P", "5": "GND", "6": "HDMI_D1N",
        "7": "HDMI_D0P", "8": "GND", "9": "HDMI_D0N", "10": "HDMI_CKP", "11": "GND", "12": "HDMI_CKN",
        "13": "HDMI_CEC", "15": "HDMI_SCL", "16": "HDMI_SDA", "17": "GND", "18": "V5", "19": "HDMI_HPD",
        "SH": "GND"}


def usb3(p):
    return {"1": "V5", "2": f"{p}_DN", "3": f"{p}_DP", "4": "GND", "5": f"{p}_SSRXN", "6": f"{p}_SSRXP",
            "7": "GND", "8": f"{p}_SSTXN", "9": f"{p}_SSTXP", "SH": "GND"}


SDCARD = {"1": "SD_D2", "2": "SD_D3", "3": "SD_CMD", "4": "V3P3", "5": "SD_CLK", "6": "GND", "7": "SD_D0",
          "8": "SD_D1", "9": "SD_DET", "10": "GND", "SH": "GND"}
CSI_FFC = {"1": "GND", "2": "CSI_D0N", "3": "CSI_D0P", "4": "GND", "5": "CSI_D1N", "6": "CSI_D1P", "7": "GND",
           "8": "CSI_CKN", "9": "CSI_CKP", "10": "GND", "11": "CSI_D2N", "12": "CSI_D2P", "13": "GND",
           "14": "CSI_D3N", "15": "CSI_D3P", "16": "GND", "17": "CAM_RST", "18": "CAM_CLK", "19": "GND",
           "20": "CAM_SCL", "21": "CAM_SDA", "22": "V3P3", "MP": "GND"}


def pcie_ffc(p):
    return {"1": "GND", "2": f"{p}_TXP", "3": f"{p}_TXN", "4": "GND", "5": f"{p}_RXP", "6": f"{p}_RXN",
            "7": "GND", "8": f"{p}_REFP", "9": f"{p}_REFN", "10": "GND", "11": f"{p}_PERST",
            "12": f"{p}_CLKREQ", "13": f"{p}_SCL", "14": f"{p}_SDA", "15": "V3P3", "16": "V5", "MP": "GND"}


M2M = {"1": "GND", "2": "V3P3", "3": "NVME_TX0P", "4": "NVME_TX0N", "5": "GND", "6": "NVME_RX0P",
       "7": "NVME_RX0N", "8": "GND", "9": "NVME_TX1P", "10": "NVME_TX1N", "11": "GND", "12": "NVME_RX1P",
       "13": "NVME_RX1N", "14": "GND", "15": "NVME_TX2P", "16": "NVME_TX2N", "17": "GND", "18": "NVME_RX2P",
       "19": "NVME_RX2N", "20": "GND", "21": "NVME_TX3P", "22": "NVME_TX3N", "23": "GND", "24": "NVME_RX3P",
       "25": "NVME_RX3N", "26": "GND", "27": "NVME_REFP", "28": "NVME_REFN", "29": "GND", "30": "NVME_PERST",
       "31": "NVME_CLKREQ", "32": "NVME_WAKE", "33": "V3P3", "34": "V3P3", "35": "GND", "36": "GND",
       "37": "NVME_SCL", "38": "NVME_SDA", "39": "V3P3", "40": "GND", "SH": "GND"}
M2B = {"1": "GND", "2": "V3P8", "3": "V3P8", "4": "GND", "5": "M2B_DP", "6": "M2B_DN", "7": "GND",
       "8": "SIM_VCC", "9": "SIM_RST", "10": "SIM_CLK", "11": "SIM_IO", "12": "GND", "13": "M2B_PWROFF",
       "14": "M2B_RESET", "15": "M2B_WDIS", "16": "GND", "17": "GND", "18": "GND", "19": "GND",
       "20": "V3P8", "21": "V3P8", "22": "GND", "23": "M2B_UTX", "24": "M2B_URX", "SH": "GND",
       "ANT0": "ANT0", "ANT1": "ANT1", "ANT2": "ANT2", "ANT3": "ANT3"}
SIM = {"1": "SIM_VCC", "2": "SIM_RST", "3": "SIM_CLK", "5": "GND", "7": "SIM_IO", "SH": "GND"}
WIFI = {"1": "GND", "2": "WIFI_RXP", "3": "WIFI_RXN", "4": "GND", "5": "WIFI_TXP", "6": "WIFI_TXN", "7": "GND",
        "8": "WIFI_REFP", "9": "WIFI_REFN", "10": "GND", "11": "WIFI_PERST", "12": "WIFI_WAKE",
        "13": "WIFI_CLKREQ", "14": "WL_REG_ON", "15": "BT_REG_ON", "16": "BT_TX", "17": "BT_RX",
        "18": "BT_RTS", "19": "BT_CTS", "20": "V3P3", "21": "V3P3", "22": "GND", "23": "WIFI_ANT0",
        "24": "GND", "25": "GND", "26": "WIFI_ANT1", "27": "GND", "28": "GND", "EP": "GND"}

# ----------------------------------------------------------------------------------------------
# Part table: (ref, library, name, x, y, rot, padnets, value)
# ----------------------------------------------------------------------------------------------
STD = {
    "usbc": ("Connector_USB", "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal"),
    "usb3": ("Connector_USB", "USB3_A_Molex_48393-001"),
    "hdmi": ("Connector_Video", "HDMI_A_Molex_208658-1001_Horizontal"),
    "sma": ("Connector_Coaxial", "SMA_Amphenol_132289_EdgeMount"),
    "ufl": ("Connector_Coaxial", "U.FL_Hirose_U.FL-R-SMT-1_Vertical"),
    "sd": ("Connector_Card", "microSD_HC_Hirose_DM3AT-SF-PEJM5"),
    "sim": ("Connector_Card", "nanoSIM_Hinged_CUI_NSIM-2-C"),
    "ffc16": ("Connector_FFC-FPC", "Amphenol_F32Q-1A7x1-11016_1x16-1MP_P0.5mm_Horizontal"),
    "ffc22": ("Connector_FFC-FPC", "Amphenol_F32Q-1A7x1-11022_1x22-1MP_P0.5mm_Horizontal"),
    "hdr40": ("Connector_PinHeader_2.54mm", "PinHeader_2x20_P2.54mm_Vertical"),
    "hdr2": ("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical"),
    "qfn24": ("Package_DFN_QFN", "HVQFN-24-1EP_4x4mm_P0.5mm_EP2.5x2.5mm"),
    "qfn20": ("Package_DFN_QFN", "QFN-20-1EP_4x4mm_P0.5mm_EP2.5x2.5mm"),
    "qfn40": ("Package_DFN_QFN", "HVQFN-40-1EP_6x6mm_P0.5mm_EP4.1x4.1mm"),
    "dfn8": ("Package_DFN_QFN", "DFN-8-1EP_2x2mm_P0.5mm_EP0.9x1.5mm"),
    "tsot6": ("Package_TO_SOT_SMD", "TSOT-23-6"),
    "soic16": ("Package_SO", "SOIC-16_3.9x9.9mm_P1.27mm"),
    "r": ("Resistor_SMD", "R_0603_1608Metric"),
    "c6": ("Capacitor_SMD", "C_0603_1608Metric"),
    "c8": ("Capacitor_SMD", "C_0805_2012Metric"),
    "c12": ("Capacitor_SMD", "C_1206_3216Metric"),
    "l6": ("Inductor_SMD", "L_0603_1608Metric"),
    "l18": ("Inductor_SMD", "L_1812_4532Metric"),
    "lpwr": ("Inductor_SMD", "L_Bourns_SRP7028A_7.3x6.6mm"),
    "tvs": ("Diode_SMD", "D_SMB"),
    "mh": ("MountingHole", "MountingHole_3.2mm_M3"),
}
CUSTOM = {"som": "RK3588_12GB_SoM_B2B", "m2b": "M2_KeyB_3052_WWAN", "m2m": "M2_KeyM_2242_PCIe",
          "wifi": "AP6275P_WiFi6E_BT53"}

PARTS = []


def P(ref, kind, x, y, rot, nets, value=""):
    PARTS.append((ref, kind, x, y, rot, nets, value or kind))


def build_parts():
    # --- compute + connectors
    P("U1", "som", 55, 33, 0, SOM_NETS, "RK3588-12GB")
    P("J_USBC", "usbc", 3.1, 14, 270, USBC, "USB-C PD")
    P("J_HDMI", "hdmi", 5.71, 34, 180, HDMI, "HDMI-A")
    P("J_USB1", "usb3", 9.6, 56, 270, usb3("USB1"), "USB3-A")
    P("J_USB2", "usb3", 9.6, 74, 270, usb3("USB2"), "USB3-A")
    P("J_SD", "sd", 28, 81.2, 0, SDCARD, "microSD")
    P("J_CSI", "ffc22", 62, 94, 0, CSI_FFC, "CSI-2 4L")
    P("J_CAMPCIE", "ffc16", 84, 94, 0, pcie_ffc("CAMP"), "PCIe cam")
    P("J_PCIE1", "ffc16", 106, 94, 0, pcie_ffc("P1"), "PCIe x1")
    P("J_M2M", "m2m", 60, 72, 0, M2M, "M.2 Key-M")
    P("J_M2B", "m2b", 105, 28, 0, M2B, "M.2 Key-B 5G")
    P("J_SIM", "sim", 44, 92, 0, SIM, "nanoSIM")
    g1 = {str(p): f"GPIO1_{p}" for p in G1_PINS}
    g1.update({"1": "V3P3", "17": "V3P3", "2": "V5", "4": "V5"})
    g1.update({str(p): "GND" for p in G1_GND})
    P("J_GPIO1", "hdr40", 24, 5.0, 90, g1, "GPIO 40p")
    g2 = {str(p): f"GPIO2_{p}" for p in G2_PINS}
    g2.update({"1": "V3P3", "17": "V3P3", "2": "V5", "4": "V5"})
    g2.update({str(p): "GND" for p in G2_GND})
    P("J_GPIO2", "hdr40", 84, 8, 0, g2, "AUX GPIO 40p")

    # --- 4x SMA (right edge) + RF switches
    for i, y in enumerate([12, 27, 42, 57], start=1):
        P(f"J_SMA{i}", "sma", 134, y, 0, {"1": f"SMA{i}", "2": "GND"}, f"SMA{i}")
    P("U_SW3", "dfn8", 129, 40, 0, {"1": "ANT2", "2": "GND", "3": "SMA3", "4": "GND", "5": "LORA_RF",
                                    "6": "V3P3", "7": "SW3_CTRL", "8": "GND", "9": "GND"}, "PE42422")
    P("U_SW4", "dfn8", 129, 55, 0, {"1": "ANT3", "2": "GND", "3": "SMA4", "4": "GND", "5": "CC_RF",
                                    "6": "V3P3", "7": "SW4_CTRL", "8": "GND", "9": "GND"}, "PE42422")
    P("R_RF1", "r", 126, 12, 0, {"1": "ANT0", "2": "SMA1"}, "0R")
    P("R_RF2", "r", 126, 27, 0, {"1": "ANT1", "2": "SMA2"}, "0R")
    P("C_SW3", "c6", 129, 44, 0, {"1": "V3P3", "2": "GND"}, "100nF")
    P("C_SW4", "c6", 129, 59, 0, {"1": "V3P3", "2": "GND"}, "100nF")

    # --- Wi-Fi 6E + BT 5.3
    P("U_WIFI", "wifi", 99, 70, 0, WIFI, "AP6275P")
    P("J_WANT0", "ufl", 94, 58.5, 0, {"1": "WIFI_ANT0", "2": "GND"}, "U.FL")
    P("J_WANT1", "ufl", 106, 58.5, 0, {"1": "WIFI_ANT1", "2": "GND"}, "U.FL")
    P("C_WF1", "c6", 99, 79, 0, {"1": "V3P3", "2": "GND"}, "100nF")
    P("C_WF2", "c8", 92, 79, 0, {"1": "V3P3", "2": "GND"}, "10uF")

    # --- 433 MHz radios
    P("U_LORA", "qfn24", 113, 65, 0,
      {"1": "V3P3", "2": "GND", "3": "LORA_DCC", "4": "LORA_VREG", "5": "GND", "6": "LORA_XTA", "7": "LORA_XTB",
       "8": "GND", "10": "V3P3", "11": "LORA_DIO2", "12": "LORA_DIO1", "13": "LORA_BUSY", "14": "LORA_RST",
       "15": "RF_MISO", "16": "RF_MOSI", "17": "LORA_CS", "18": "RF_SCK", "19": "GND", "20": "LORA_RF",
       "21": "GND", "22": "LORA_VRPA", "25": "GND"}, "SX1262")
    P("U_CC", "qfn20", 113, 76, 0,
      {"1": "RF_SCK", "2": "RF_MISO", "3": "CC_GDO2", "4": "V3P3", "5": "CC_DCPL", "6": "CC_GDO0", "7": "CC_CS",
       "8": "CC_XQ1", "9": "V3P3", "10": "CC_XQ2", "11": "V3P3", "12": "CC_RF", "13": "CC_RFN", "14": "V3P3",
       "15": "V3P3", "16": "GND", "17": "CC_RBIAS", "18": "GND", "19": "GND", "20": "RF_MOSI", "21": "GND"},
      "CC1101")
    P("C_L1", "c6", 119, 60, 0, {"1": "V3P3", "2": "GND"}, "100nF")
    P("C_L2", "c6", 119, 66, 0, {"1": "LORA_VREG", "2": "GND"}, "1uF")
    P("C_C1", "c6", 119, 72, 0, {"1": "V3P3", "2": "GND"}, "100nF")
    P("C_C2", "c6", 119, 76, 0, {"1": "CC_RFN", "2": "GND"}, "100pF")
    P("C_C3", "c6", 119, 79, 0, {"1": "CC_DCPL", "2": "GND"}, "100nF")
    P("R_C1", "r", 121, 82, 0, {"1": "CC_RBIAS", "2": "GND"}, "56k")

    # --- NFC 13.56 MHz (PN532) with PCB spiral antenna
    P("U_NFC", "qfn40", 98, 84, 0,
      {"1": "GND", "2": "NFC_SCL", "3": "NFC_SDA", "4": "NFC_IRQ", "5": "NFC_RST", "6": "V3P3", "7": "GND",
       "10": "V3P3", "11": "GND", "20": "V3P3", "21": "GND", "30": "NFC_TX1", "31": "GND", "32": "NFC_TX2",
       "41": "GND"}, "PN532")
    P("L_N1", "l6", 107, 83, 0, {"1": "NFC_TX1", "2": "NFC_EA"}, "470nH")
    P("L_N2", "l6", 107, 86, 0, {"1": "NFC_TX2", "2": "NFC_EB"}, "470nH")
    P("C_N1", "c6", 111, 83, 0, {"1": "NFC_EA", "2": "NFC_ANT_A"}, "68pF")
    P("C_N2", "c6", 111, 86, 0, {"1": "NFC_EB", "2": "NFC_ANT_B"}, "68pF")
    P("C_N3", "c6", 91, 81, 0, {"1": "V3P3", "2": "GND"}, "100nF")
    P("J_NFCEXT", "hdr2", 141, 66, 0, {"1": "NFC_ANT_A", "2": "NFC_ANT_B"}, "NFC ext coil")

    # --- RFID 125 kHz (EM4095)
    P("U_RFID", "soic16", 125, 69, 0,
      {"1": "RFID_SHD", "2": "RFID_MOD", "3": "RFID_DEMOD", "4": "RFID_CLK", "5": "V3P3", "6": "GND",
       "9": "RFID_COIL1", "11": "RFID_COIL2", "12": "GND", "16": "GND"}, "EM4095")
    P("L_RF1", "l18", 134, 76, 0, {"1": "RFID_COIL1", "2": "RFID_COIL2"}, "125k coil")
    P("C_RF1", "c6", 128, 76, 0, {"1": "RFID_COIL1", "2": "RFID_COIL2"}, "2.2nF")
    P("C_RF2", "c6", 128, 62, 0, {"1": "V3P3", "2": "GND"}, "100nF")
    P("J_RFIDEXT", "hdr2", 141, 76, 0, {"1": "RFID_COIL1", "2": "RFID_COIL2"}, "RFID ext coil")

    # --- Power tree: USB-C PD 9-20V -> 5V 5A buck, 3.8V 3A buck
    P("D_TVS", "tvs", 16, 8, 0, {"1": "VBUS", "2": "GND"}, "SMBJ20CA")
    P("U_PD", "dfn8", 16, 15, 0, {"1": "VBUS", "2": "CC1", "3": "CC2", "4": "GND", "9": "GND"}, "HUSB238")
    P("C_IN1", "c12", 15, 22, 0, {"1": "VBUS", "2": "GND"}, "10uF 25V")
    P("C_IN2", "c12", 21.5, 22, 0, {"1": "VBUS", "2": "GND"}, "10uF 25V")
    P("U_B5", "qfn24", 25, 12, 0,
      {"1": "VBUS", "2": "VBUS", "3": "GND", "4": "SW5", "5": "SW5", "6": "BST5", "7": "FB5", "8": "VBUS",
       "9": "GND", "25": "GND"}, "5V 5A buck")
    P("C_B5B", "c6", 25, 16.5, 0, {"1": "BST5", "2": "SW5"}, "100nF")
    P("L_B5", "lpwr", 24, 30, 0, {"1": "SW5", "2": "V5"}, "2.2uH 8A")
    P("C_O51", "c12", 14.5, 38, 0, {"1": "V5", "2": "GND"}, "22uF")
    P("C_O52", "c12", 20.5, 38, 0, {"1": "V5", "2": "GND"}, "22uF")
    P("C_O53", "c12", 26, 38, 0, {"1": "V5", "2": "GND"}, "22uF")
    P("R_F51", "r", 16, 43.5, 0, {"1": "V5", "2": "FB5"}, "100k")
    P("R_F52", "r", 20, 43.5, 0, {"1": "FB5", "2": "GND"}, "13k")
    P("U_B38", "tsot6", 17, 48, 0,
      {"1": "SW38", "2": "GND", "3": "FB38", "4": "V5", "5": "V5", "6": "BST38"}, "3.8V 3A buck")
    P("C_B38B", "c6", 22, 48, 0, {"1": "BST38", "2": "SW38"}, "100nF")
    P("L_B38", "lpwr", 24, 60, 0, {"1": "SW38", "2": "V3P8"}, "2.2uH 5A")
    P("C_O38", "c12", 15, 60, 0, {"1": "V3P8", "2": "GND"}, "22uF")
    P("C_O38B", "c12", 15, 65, 0, {"1": "V3P8", "2": "GND"}, "22uF")
    P("R_F381", "r", 21, 53, 0, {"1": "V3P8", "2": "FB38"}, "180k")
    P("R_F382", "r", 25, 53, 0, {"1": "FB38", "2": "GND"}, "43k")
    P("C_5B", "c12", 22, 69, 0, {"1": "V5", "2": "GND"}, "22uF")
    P("C_5C", "c12", 28.5, 69, 0, {"1": "V5", "2": "GND"}, "22uF")
    P("C_3V3", "c12", 33, 62, 0, {"1": "V3P3", "2": "GND"}, "22uF")

    for i, (mx, my) in enumerate([(4, 4), (80, 3.5), (4, 96), (142, 96)], start=1):
        P(f"MH{i}", "mh", mx, my, 0, {}, "M3")


NETS = set()


def collect_nets():
    for ref, kind, x, y, rot, nets, val in PARTS:
        NETS.update(nets.values())
    NETS.update(["NFC_ANT_A", "NFC_ANT_B"])
    NETS.discard("")
    NETS.discard(None)


def load_fp(kind):
    if kind in CUSTOM:
        return pcbnew.FootprintLoad(PRETTY, CUSTOM[kind])
    lib, name = STD[kind]
    return pcbnew.FootprintLoad(os.path.join(LIB, lib + ".pretty"), name)



def outline(board):
    w = FM(0.1)
    r = 3.0

    def line(a, b):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(a); s.SetEnd(b); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(w); board.Add(s)

    def arc(cx, cy, a0):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        pts = [v2i(cx + r * math.cos(math.radians(a0 + k)), cy + r * math.sin(math.radians(a0 + k))) for k in (0, 45, 90)]
        s.SetArcGeometry(*pts); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(w); board.Add(s)

    line(v2i(r, 0), v2i(W - r, 0)); arc(W - r, r, 270)
    line(v2i(W, r), v2i(W, H - r)); arc(W - r, H - r, 0)
    line(v2i(W - r, H), v2i(r, H)); arc(r, H - r, 90)
    line(v2i(0, H - r), v2i(0, r)); arc(r, r, 180)


def set_rules(board):
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.m_MinThroughDrill = FM(0.2)
    ds.m_HoleClearance = FM(0.1)
    ds.m_HoleToHoleMin = FM(0.25)
    ds.m_CopperEdgeClearance = FM(0.2)
    ds.m_TrackMinWidth = FM(0.127)
    ds.m_ViasMinSize = FM(0.45)
    ds.m_ViasMinAnnulus = FM(0.125)
    ds.m_MinClearance = FM(0.127)
    ds.m_MinSilkTextHeight = FM(0.6)
    ns = ds.m_NetSettings
    d = ns.GetDefaultNetclass()
    d.SetClearance(FM(0.15)); d.SetTrackWidth(FM(0.15)); d.SetViaDiameter(FM(0.5)); d.SetViaDrill(FM(0.25))
    pw = pcbnew.NETCLASS("Power")
    pw.SetClearance(FM(0.2)); pw.SetTrackWidth(FM(0.6)); pw.SetViaDiameter(FM(0.6)); pw.SetViaDrill(FM(0.3))
    ns.SetNetclass("Power", pw)
    for n in ("V5", "V3P3", "V3P8", "VBUS", "SW5", "SW38"):
        ns.SetNetclassPatternAssignment(n, "Power")
    rf = pcbnew.NETCLASS("RF50")
    rf.SetClearance(FM(0.2)); rf.SetTrackWidth(FM(0.3)); rf.SetViaDiameter(FM(0.5)); rf.SetViaDrill(FM(0.25))
    ns.SetNetclass("RF50", rf)
    for n in ("ANT0", "ANT1", "ANT2", "ANT3", "SMA1", "SMA2", "SMA3", "SMA4", "LORA_RF", "CC_RF",
              "WIFI_ANT0", "WIFI_ANT1"):
        ns.SetNetclassPatternAssignment(n, "RF50")


def silk(board, s, x, y, size=1.0, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(v2i(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(FM(size), FM(size))); t.SetTextThickness(FM(size / 8))
    board.Add(t)


def add_spiral(board, cx, cy):
    """4-turn rectangular 13.56 MHz planar antenna on B.Cu (net NFC_ANT_A outer -> NFC_ANT_B inner)."""
    na, nb = board.FindNet("NFC_ANT_A"), board.FindNet("NFC_ANT_B")
    p = 0.9
    xl, xr, yt, yb = cx - 8.0, cx + 8.0, cy - 6.0, cy + 6.0
    pts = [(xl, yt)]
    for _ in range(4):
        pts.append((xr, yt)); yt += p
        pts.append((xr, yb)); xr -= p
        pts.append((xl, yb)); yb -= p
        pts.append((xl, yt)); xl += p
    for a, b in zip(pts[:-1], pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(v2i(*a)); t.SetEnd(v2i(*b)); t.SetWidth(FM(0.4)); t.SetLayer(pcbnew.B_Cu); t.SetNet(nb)
        board.Add(t)
    # outer end belongs to ANT_A: first segment gets net A (loop is one conductor; the nets are the two
    # ends, so give the first track A and the rest B -> a tiny net-tie by construction is avoided by using
    # a single net for the whole loop and exposing the ends through vias on the two nets.
    for tr in board.GetTracks():
        if tr.GetLayer() == pcbnew.B_Cu and tr.GetNetname() == "NFC_ANT_B":
            tr.SetNet(na)  # whole loop is one conductor -> single net
    start, end = pts[0], pts[-1]
    for pt, net in ((start, na), (end, na)):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(v2i(*pt)); v.SetWidth(FM(0.6)); v.SetDrill(FM(0.3)); v.SetNet(net)
        board.Add(v)
    return pts


def build():
    build_parts()
    collect_nets()
    board = pcbnew.BOARD()
    set_rules(board)
    nets = {}
    for n in sorted(NETS):
        ni = pcbnew.NETINFO_ITEM(board, n)
        board.Add(ni)
        nets[n] = ni

    for ref, kind, x, y, rot, padnets, val in PARTS:
        fp = load_fp(kind)
        if fp is None:
            raise RuntimeError(f"missing footprint {kind}")
        fp.SetReference(ref)
        fp.SetValue(val)
        fp.SetPosition(v2i(x, y))
        fp.SetOrientation(ang(rot))
        for pad in fp.Pads():
            nm = pad.GetNumber()
            if nm in padnets:
                pad.SetNet(nets[padnets[nm]])
        board.Add(fp)
        fp.Value().SetVisible(False)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(FM(0.8), FM(0.8)))
        fp.Reference().SetTextThickness(FM(0.12))
        if ref[0] in "RC" and kind in ("r", "c6", "c8", "c12"):
            fp.Reference().SetVisible(False)

    outline(board)
    add_spiral(board, 127, 91)
    silk(board, "NEXUS-3588  RK3588 2.4GHz / 12GB LPDDR5", 70, 97.5, 1.2)
    silk(board, "SMA1-2: 4G/5G MIMO   SMA3/4: 5G <-> 433MHz (GPIO switch)", 70, 99.0, 0.8)
    silk(board, "NFC 13.56MHz", 127, 82.8, 0.8)
    board.Save(OUT)
    return board


def add_zones(board):
    gnd = board.FindNet("GND")
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.In1_Cu)
    z.SetLayerSet(ls); z.SetNet(gnd)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetMinThickness(FM(0.2))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for p in [(0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)]:
        ch.Append(v2i(*p))
    ch.SetClosed(True); z.AddPolygon(ch)
    board.Add(z)


def add_keepouts(board):
    """No-fill region under the NFC spiral on In1 (GND plane would detune/absorb the 13.56 MHz field)."""
    ka = pcbnew.ZONE(board)
    ka.SetIsRuleArea(True)
    ka.SetDoNotAllowZoneFills(True)
    ka.SetDoNotAllowTracks(False)
    ka.SetDoNotAllowVias(False)
    ka.SetDoNotAllowPads(False)
    ka.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.In1_Cu)
    ka.SetLayerSet(ls)
    ch = pcbnew.SHAPE_LINE_CHAIN()
    for p in [(117.5, 83.5), (137.5, 83.5), (137.5, 98.5), (117.5, 98.5)]:
        ch.Append(v2i(*p))
    ch.SetClosed(True); ka.AddPolygon(ch)
    ka.SetZoneName("nfc_in1_keepout")
    board.Add(ka)


def route(timeout=900):
    board = pcbnew.LoadBoard(OUT)
    add_zones(board)
    add_keepouts(board)
    board.Save(OUT)
    board = pcbnew.LoadBoard(OUT)
    if not pcbnew.ExportSpecctraDSN(board, DSN):
        print("DSN export failed"); return 2
    if os.path.exists(SES):
        os.remove(SES)
    cmd = ["java", "-jar", JAR, "-de", DSN, "-do", SES, "-mp", "40"]
    try:
        p = subprocess.run(cmd, cwd=HERE, timeout=timeout, capture_output=True, text=True)
        print("\n".join((p.stdout + p.stderr).strip().splitlines()[-10:]))
    except subprocess.TimeoutExpired:
        print("freerouting timeout")
    if not os.path.exists(SES):
        print("no SES"); return 3
    if not pcbnew.ImportSpecctraSES(board, SES):
        print("SES import failed"); return 4
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(OUT)
    tr = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vi = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    print("routed: %d segments, %d vias" % (len(tr), len(vi)))
    return 0


if __name__ == "__main__":
    build()
    print("built", OUT)
    if "--noroute" not in sys.argv:
        sys.exit(route(int(os.environ.get("ROUTE_TIMEOUT", "900"))))



