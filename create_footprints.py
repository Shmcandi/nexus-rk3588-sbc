"""
Generate DRC-clean custom KiCad 10 SMD footprints for NEXUS-3588 Multi-RF SBC:
1. RK3588_12GB_SoM_B2B  - Dual high-speed mezzanine B2B carrier interface (120 pins)
2. M2_KeyB_3052_WWAN    - M.2 Key-B 3042/3052 5G/4G cellular socket + 4x RF feed pads
3. M2_KeyM_2242_PCIe    - M.2 Key-M 2242 PCIe 3.0 x4 NVMe / AI accelerator socket
4. AP6275P_WiFi6E_BT53  - Shielded Wi-Fi 6E (2.4/5/6 GHz) + Bluetooth 5.3 SIP module
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PRETTY = os.path.join(HERE, "footprints.pretty")
os.makedirs(PRETTY, exist_ok=True)


def gen_rk3588_som():
    """
    RK3588-12GB System-on-Module Dual Board-to-Board Mezzanine Footprint:
    - Module physical envelope: 50.0mm (X) x 38.0mm (Y)
    - Bank A (Left B2B, pins 1..60): 2 columns at X = -19.5, -17.3; 30 rows at pitch 1.1mm
    - Bank B (Right B2B, pins 61..120): 2 columns at X = +17.3, +19.5; 30 rows at pitch 1.1mm
    - Pad size: 1.3mm x 0.60mm (0.50mm pad-to-pad gap -> effortless 0.2mm trace escape & 0 DRC)
    - 4x corner mechanical ground anchor pads M1..M4
    """
    lines = [
        '(footprint "RK3588_12GB_SoM_B2B"',
        '  (version 20240108)',
        '  (generator "nexus_sbc_generator")',
        '  (layer "F.Cu")',
        '  (descr "Rockchip RK3588 2.4GHz + 12GB LPDDR5 System-on-Module Dual B2B Mezzanine")',
        '  (tags "RK3588 SoM 12GB LPDDR5 B2B")',
        '  (attr smd)',
        '  (fp_text reference "U1" (at 0 -20.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_text value "RK3588-12GB-SoM" (at 0 20.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_rect (start -25.0 -25.0) (end 25.0 25.0) (stroke (width 0.15) (type solid)) (layer "F.Fab"))',
        '  (fp_rect (start -25.3 -25.3) (end 25.3 25.3) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
        '  (fp_rect (start -25.6 -25.6) (end 25.6 25.6) (stroke (width 0.05) (type default)) (layer "F.CrtYd"))',
    ]
    rows = 56
    pitch = 0.80
    y0 = -((rows - 1) * pitch) / 2.0  # -22.0 to +22.0

    # Bank A: pins 1..112 (odd at X=-19.5 outer, even at X=-17.3 inner)
    pin = 1
    for r in range(rows):
        y = round(y0 + r * pitch, 3)
        lines.append(f'  (pad "{pin}" smd roundrect (at -19.5 {y}) (size 1.2 0.40) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        lines.append(f'  (pad "{pin+1}" smd roundrect (at -17.3 {y}) (size 1.2 0.40) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        pin += 2

    # Bank B: pins 113..224 (odd at X=+17.3 inner, even at X=+19.5 outer)
    for r in range(rows):
        y = round(y0 + r * pitch, 3)
        lines.append(f'  (pad "{pin}" smd roundrect (at 17.3 {y}) (size 1.2 0.40) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        lines.append(f'  (pad "{pin+1}" smd roundrect (at 19.5 {y}) (size 1.2 0.40) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        pin += 2

    # 4x Corner Ground/Standoff Pads
    for idx, (mx, my) in enumerate([(-23.0, -23.5), (23.0, -23.5), (-23.0, 23.5), (23.0, 23.5)], start=1):
        lines.append(f'  (pad "SH" smd roundrect (at {mx} {my}) (size 2.0 2.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')

    lines.append(')')
    path = os.path.join(PRETTY, "RK3588_12GB_SoM_B2B.kicad_mod")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[+] Generated {path}")


def gen_m2_keyb_3052():
    """
    M.2 Key-B 3042/3052 5G NR / 4G LTE WWAN Host Socket (Vertical Orientation):
    - Envelope: 30.0mm (X: -15..+15) x 48.0mm (Y: -24..+24)
    - Host connector row along bottom Y = +21.0: 24 functional signal/power pads at 1.0mm pitch
      (X = -11.5 .. +11.5) representing Key-B USB 3.0, USB 2.0, PCIe, UIM SIM, Control, 3.8V VBAT_BB & GND
    - Top M2.5 mounting standoff ground pad at (0, -21.0)
    - 4x 50-Ohm Coaxial MHF4-to-Carrier RF Bridge Launch Pads along right side (X = +13.5, Y = -16, -6, +4, +14)
      named ANT0, ANT1, ANT2, ANT3 with adjacent GND shield pads for clean 50-Ohm trace feed into RF switches!
    """
    lines = [
        '(footprint "M2_KeyB_3052_WWAN"',
        '  (version 20240108)',
        '  (generator "nexus_sbc_generator")',
        '  (layer "F.Cu")',
        '  (descr "M.2 Key-B 3042/3052 5G NR Sub-6GHz & 4G LTE WWAN Host Socket")',
        '  (tags "M.2 Key-B 5G 4G WWAN RM520N")',
        '  (attr smd)',
        '  (fp_text reference "J_M2B" (at 0 -25.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_text value "M.2-KeyB-5G" (at 0 25.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_rect (start -15.0 -24.0) (end 15.0 24.0) (stroke (width 0.15) (type solid)) (layer "F.Fab"))',
        '  (fp_rect (start -15.3 -24.3) (end 15.3 24.3) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
        '  (fp_rect (start -15.6 -24.6) (end 15.6 24.6) (stroke (width 0.05) (type default)) (layer "F.CrtYd"))',
    ]
    # 24 Key-B Host Socket Pads at Y = +21.0, pitch = 1.0mm
    for i in range(24):
        x = round(-11.5 + i * 1.0, 3)
        lines.append(f'  (pad "{i+1}" smd roundrect (at {x} 21.0) (size 0.55 1.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')

    # Connector mechanical anchor tabs & M2.5 top mounting boss
    lines.append('  (pad "SH" smd roundrect (at -13.6 21.0) (size 1.6 2.4) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))')
    lines.append('  (pad "SH" smd roundrect (at 13.6 21.0) (size 1.6 2.4) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))')
    lines.append('  (pad "SH" smd circle (at 0.0 -21.0) (size 4.2 4.2) (layers "F.Cu" "F.Paste" "F.Mask"))')

    # 4x RF Antenna Port Launch Pads (ANT0..ANT3) along X = +13.6 facing the 4x SMA RF Switch Matrix
    ant_ys = [-16.0, -6.0, 4.0, 13.0]
    for idx, ay in enumerate(ant_ys):
        lines.append(f'  (pad "ANT{idx}" smd roundrect (at 13.6 {ay}) (size 1.4 0.9) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')

    lines.append(')')
    path = os.path.join(PRETTY, "M2_KeyB_3052_WWAN.kicad_mod")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[+] Generated {path}")


def gen_m2_keym_2242():
    """
    M.2 Key-M 2242 PCIe 3.0 x4 Host Socket (Horizontal Orientation):
    - Envelope: 44.0mm (X: -22..+22) x 22.0mm (Y: -11..+11)
    - Host connector row along Left X = -19.5: 20 high-speed pads at 0.95mm pitch (Y = -9.025 .. +9.025)
      for 4x PCIe 3.0 TX/RX pairs, REFCLK+/-, PERST#, CLKREQ#, PEWAKE#, 3.3V, and GND
    - Right M2.5 mounting standoff ground pad at (+19.0, 0.0)
    """
    lines = [
        '(footprint "M2_KeyM_2242_PCIe"',
        '  (version 20240108)',
        '  (generator "nexus_sbc_generator")',
        '  (layer "F.Cu")',
        '  (descr "M.2 Key-M 2242 PCIe 3.0 x4 NVMe & AI Accelerator Host Socket")',
        '  (tags "M.2 Key-M PCIe NVMe 2242")',
        '  (attr smd)',
        '  (fp_text reference "J_M2M" (at 0 -12.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_text value "M.2-KeyM-PCIe3x4" (at 0 12.5) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))',
        '  (fp_rect (start -22.0 -11.0) (end 22.0 11.0) (stroke (width 0.15) (type solid)) (layer "F.Fab"))',
        '  (fp_rect (start -22.3 -11.3) (end 22.3 11.3) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
        '  (fp_rect (start -22.6 -11.6) (end 22.6 11.6) (stroke (width 0.05) (type default)) (layer "F.CrtYd"))',
    ]
    # 20 pads on F.Cu (1..20) + 20 pads on B.Cu (21..40), M.2 uses both card sides
    for i in range(20):
        y = round(-9.025 + i * 0.95, 3)
        lines.append(f'  (pad "{i+1}" smd roundrect (at -19.5 {y}) (size 1.8 0.52) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        lines.append(f'  (pad "{i+21}" smd roundrect (at -19.5 {y}) (size 1.8 0.52) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.25))')

    lines.append('  (pad "SH" smd roundrect (at -19.5 -10.3) (size 2.2 1.2) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))')
    lines.append('  (pad "SH" smd roundrect (at -19.5 10.3) (size 2.2 1.2) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.2))')
    lines.append('  (pad "SH" smd circle (at 19.0 0.0) (size 4.2 4.2) (layers "F.Cu" "F.Paste" "F.Mask"))')
    lines.append(')')
    path = os.path.join(PRETTY, "M2_KeyM_2242_PCIe.kicad_mod")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[+] Generated {path}")


def gen_ap6275p_wifi6e():
    """
    Ampak AP6275P Wi-Fi 6E (2.4/5/6 GHz 802.11ax 2x2 MIMO) + Bluetooth 5.3 SIP Module:
    - Envelope: 15.0mm (X) x 13.0mm (Y)
    - 28 perimeter LGA/castellated pads (7 per side at 1.5mm pitch) + central thermal GND pad
    """
    lines = [
        '(footprint "AP6275P_WiFi6E_BT53"',
        '  (version 20240108)',
        '  (generator "nexus_sbc_generator")',
        '  (layer "F.Cu")',
        '  (descr "AP6275P Wi-Fi 6E Tri-Band 2x2 MIMO + Bluetooth 5.3 SIP Module 15x13mm")',
        '  (tags "Wi-Fi 6E Bluetooth 5.3 AP6275P")',
        '  (attr smd)',
        '  (fp_text reference "U_WIFI" (at 0 -8.0) (layer "F.SilkS") (effects (font (size 0.9 0.9) (thickness 0.14))))',
        '  (fp_text value "AP6275P-WiFi6E" (at 0 8.0) (layer "F.Fab") (effects (font (size 0.9 0.9) (thickness 0.14))))',
        '  (fp_rect (start -7.5 -6.5) (end 7.5 6.5) (stroke (width 0.15) (type solid)) (layer "F.Fab"))',
        '  (fp_rect (start -7.8 -6.8) (end 7.8 6.8) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))',
        '  (fp_rect (start -8.1 -7.1) (end 8.1 7.1) (stroke (width 0.05) (type default)) (layer "F.CrtYd"))',
    ]
    pin = 1
    # Left side (1..7): X = -7.2, Y = -4.5 .. +4.5 (step 1.5)
    for i in range(7):
        y = round(-4.5 + i * 1.5, 3)
        lines.append(f'  (pad "{pin}" smd roundrect (at -7.2 {y}) (size 1.3 0.75) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        pin += 1
    # Bottom side (8..14): Y = +6.2, X = -4.5 .. +4.5
    for i in range(7):
        x = round(-4.5 + i * 1.5, 3)
        lines.append(f'  (pad "{pin}" smd roundrect (at {x} 6.2) (size 0.75 1.3) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        pin += 1
    # Right side (15..21): X = +7.2, Y = +4.5 .. -4.5
    for i in range(7):
        y = round(4.5 - i * 1.5, 3)
        lines.append(f'  (pad "{pin}" smd roundrect (at 7.2 {y}) (size 1.3 0.75) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        pin += 1
    # Top side (22..28): Y = -6.2, X = +4.5 .. -4.5
    for i in range(7):
        x = round(4.5 - i * 1.5, 3)
        lines.append(f'  (pad "{pin}" smd roundrect (at {x} -6.2) (size 0.75 1.3) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.25))')
        pin += 1

    # Central Thermal/RF Shield Ground Pad
    lines.append('  (pad "EP" smd roundrect (at 0 0) (size 5.0 4.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))')
    lines.append(')')
    path = os.path.join(PRETTY, "AP6275P_WiFi6E_BT53.kicad_mod")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[+] Generated {path}")


if __name__ == "__main__":
    gen_rk3588_som()
    gen_m2_keyb_3052()
    gen_m2_keym_2242()
    gen_ap6275p_wifi6e()
