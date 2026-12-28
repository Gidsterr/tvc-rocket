"""TVC flight computer v2 - single source of truth for the circuit.
Each part: (ref, symbol lib_id, value, footprint, {pin: net}, block, lcsc)
Pins not listed are left unconnected (no-connect flag)."""

R = "Resistor_SMD:R_0402_1005Metric"
C4 = "Capacitor_SMD:C_0402_1005Metric"
C8 = "Capacitor_SMD:C_0805_2012Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
SOT236 = "Package_TO_SOT_SMD:SOT-23-6"
HDR3 = "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical"
HDR2 = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
TP = "TestPoint:TestPoint_Pad_D1.0mm"

# LCSC numbers, all checked on jlcpcb.com/partdetail 2026-11-15. A "*" prefix marks one as unverified.
L = dict(r10k="C25744", r100k="C25741", r1k="C11702", r22="C25092", r5k1="C25905", r33k="C25779",
         r470="C25117", r100="C25076", r4k7="C25900", r2k2="C25879", r54k9="C11626", r33k2="C122548",
         c100n="C1525", c1u="C52923", c22u="C45783", c220u="C2833309",
         pfet="C15127", nfet="C20917", sch="C8598", tvs="C151248", ind="C408409", bead="C1002",
         esp="C2913202", bmi="C194919", bmp="C5124834", flash="C97521", b5="C116592", b3="C468250",
         usbesd="C7519", usb="C165948", buz="C94599", slide="C431540", btn="C231329", ledg="C72043", ledr="C2286",
         jst="C160404")

P = []  # parts


def add(ref, lib, value, fp, pins, block, lcsc=""):
    P.append(dict(ref=ref, lib=lib, value=value, fp=fp, pins={str(k): v for k, v in pins.items()}, block=block, lcsc=lcsc))


def res(ref, value, a, b, block, lcsc):
    add(ref, "Device:R", value, R, {1: a, 2: b}, block, lcsc)


def cap(ref, value, a, b, block, lcsc, fp=C4):
    add(ref, "Device:C", value, fp, {1: a, 2: b}, block, lcsc)


G = "GND"
# ---------------- power input: reverse protection + soft power switch ----------------
B = "1 POWER IN"
add("J1", "Connector_Generic:Conn_01x02", "XT30 2S LiPo", "Connector_AMASS:AMASS_XT30U-M_1x02_P5.0mm_Vertical", {1: G, 2: "VBAT_RAW"}, B)
add("Q1", "Transistor_FET:AO3401A", "AO3401A", SOT23, {1: "PWR_GATE", 2: "VBAT_MID", 3: "VBAT_RAW"}, B, L["pfet"])
add("Q2", "Transistor_FET:AO3401A", "AO3401A", SOT23, {1: "PWR_GATE", 2: "VBAT_MID", 3: "VBAT_SW"}, B, L["pfet"])
res("R1", "100k", "VBAT_MID", "PWR_GATE", B, L["r100k"])
cap("C1", "100n", "VBAT_MID", "PWR_GATE", B, L["c100n"])
res("R2", "10k", "PWR_GATE", "PWR_SW", B, L["r10k"])
add("SW1", "Switch:SW_SPDT", "MSK12C02 PWR", "tvc_fc:SW_Slide_MSK12C02", {2: "PWR_SW", 1: G}, B, L["slide"])
add("J2", "Connector_Generic:Conn_01x02", "EXT SWITCH", HDR2, {1: "PWR_SW", 2: G}, B)
add("D1", "Diode:SMAJ9.0A", "SMAJ9.0A", "Diode_SMD:D_SMA", {1: "VBAT_SW", 2: G}, B, L["tvs"])
res("R3", "100k", "VBAT_SW", "VBAT_SENSE", B, L["r100k"])
res("R4", "33k", "VBAT_SENSE", G, B, L["r33k"])
cap("C2", "100n", "VBAT_SENSE", G, B, L["c100n"])
# ---------------- 5 V / 3 A servo buck ----------------
B = "2 SERVO 5V BUCK"
add("U5", "Regulator_Switching:TPS563201", "TPS563201", SOT236, {1: G, 2: "SW5", 3: "VBAT_SW", 4: "FB5", 5: "EN5", 6: "BST5"}, B, L["b5"])
cap("C3", "22u 25V", "VBAT_SW", G, B, L["c22u"], C8)
cap("C4", "100n", "VBAT_SW", G, B, L["c100n"])
cap("C5", "100n", "BST5", "SW5", B, L["c100n"])
add("L1", "Device:L", "3.3uH 6A", "Inductor_SMD:L_Sunlord_MWSA0503S", {1: "SW5", 2: "+5V"}, B, L["ind"])
cap("C6", "22u 25V", "+5V", G, B, L["c22u"], C8)
cap("C7", "22u 25V", "+5V", G, B, L["c22u"], C8)
add("C8", "Device:C_Polarized", "220u 10V", "Capacitor_SMD:CP_Elec_6.3x5.4", {1: "+5V", 2: G}, B, L["c220u"])
res("R5", "54.9k", "+5V", "FB5", B, L["r54k9"])
res("R6", "10k", "FB5", G, B, L["r10k"])
res("R7", "100k", "VBAT_SW", "EN5", B, L["r100k"])
# ---------------- 3.3 V logic buck (own path from battery, USB fallback) ----------------
B = "3 LOGIC 3V3 BUCK"
add("D2", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {1: "VSYS", 2: "VBAT_SW"}, B, L["sch"])
add("Q3", "Transistor_FET:AO3401A", "AO3401A", SOT23, {1: "VBAT_SW", 2: "VSYS", 3: "VBUS"}, B, L["pfet"])
add("U6", "Regulator_Switching:TPS563208", "TPS563208", SOT236, {1: G, 2: "SW3", 3: "VSYS", 4: "FB3", 5: "EN3", 6: "BST3"}, B, L["b3"])
cap("C9", "22u 25V", "VSYS", G, B, L["c22u"], C8)
cap("C10", "100n", "VSYS", G, B, L["c100n"])
cap("C11", "100n", "BST3", "SW3", B, L["c100n"])
add("L2", "Device:L", "3.3uH 6A", "Inductor_SMD:L_Sunlord_MWSA0503S", {1: "SW3", 2: "+3V3"}, B, L["ind"])
cap("C12", "22u 25V", "+3V3", G, B, L["c22u"], C8)
cap("C13", "22u 25V", "+3V3", G, B, L["c22u"], C8)
res("R9", "33.2k", "+3V3", "FB3", B, L["r33k2"])
res("R10", "10k", "FB3", G, B, L["r10k"])
res("R11", "100k", "VSYS", "EN3", B, L["r100k"])
# ---------------- USB-C ----------------
B = "4 USB"
add("J9", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    {"A1": G, "B1": G, "A12": G, "B12": G, "SH": G, "A4": "VBUS", "B4": "VBUS", "A9": "VBUS", "B9": "VBUS",
     "A5": "CC1", "B5": "CC2", "A6": "USB_DP_C", "B6": "USB_DP_C", "A7": "USB_DN_C", "B7": "USB_DN_C"}, B, L["usb"])
res("R12", "5.1k", "CC1", G, B, L["r5k1"])
res("R13", "5.1k", "CC2", G, B, L["r5k1"])
add("U7", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", SOT236, {1: "USB_DN_C", 6: "USB_DN_C", 3: "USB_DP_C", 4: "USB_DP_C", 2: G, 5: "VBUS"}, B, L["usbesd"])
res("R14", "22", "USB_DN_C", "USB_DN", B, L["r22"])
res("R15", "22", "USB_DP_C", "USB_DP", B, L["r22"])
cap("C14", "1u", "VBUS", G, B, L["c1u"])
# ---------------- MCU ----------------
B = "5 MCU"
add("U1", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N16R8", "RF_Module:ESP32-S3-WROOM-1",
    {1: G, 40: G, 41: G, 2: "+3V3", 3: "EN",
     4: "VBAT_SENSE", 5: "ARM_SENSE", 6: "CONT1", 7: "CONT2", 8: "SERVO1", 9: "SERVO2", 10: "SERVO3", 11: "SERVO4",
     12: "ACC_INT", 13: "USB_DN", 14: "USB_DP",
     16: "LED", 17: "GYRO_CS", 18: "ACC_CS", 19: "SPI_MOSI", 20: "SPI_SCK", 21: "SPI_MISO", 22: "BARO_CS",
     23: "GYRO_INT", 24: "PYRO1", 25: "PYRO2",
     27: "BOOT", 31: "FLASH_CS", 32: "FLASH_SCK", 33: "FLASH_MOSI", 34: "FLASH_MISO", 35: "BUZZER",
     36: "UART_RX", 37: "UART_TXD", 38: "EXP_SCL", 39: "EXP_SDA"}, B, L["esp"])
cap("C15", "22u 25V", "+3V3", G, B, L["c22u"], C8)
cap("C16", "100n", "+3V3", G, B, L["c100n"])
res("R16", "10k", "+3V3", "EN", B, L["r10k"])
cap("C17", "1u", "EN", G, B, L["c1u"])
add("SW3", "Switch:SW_Push", "RESET", "Button_Switch_SMD:SW_SPST_B3U-1000P", {1: "EN", 2: G}, B, L["btn"])
add("SW2", "Switch:SW_Push", "BOOT", "Button_Switch_SMD:SW_SPST_B3U-1000P", {1: "BOOT", 2: G}, B, L["btn"])
res("R17", "470", "UART_TXD", "UART_TX", B, L["r470"])
add("TP5", "Connector:TestPoint", "TX", TP, {1: "UART_TX"}, B)
add("TP6", "Connector:TestPoint", "RX", TP, {1: "UART_RX"}, B)
# ---------------- sensors ----------------
B = "6 SENSORS"
add("FB1", "Device:FerriteBead", "600R", "Inductor_SMD:L_0603_1608Metric", {1: "+3V3", 2: "3V3_S"}, B, L["bead"])
cap("C18", "22u 25V", "3V3_S", G, B, L["c22u"], C8)
add("U2", "tvc_fc:BMI088", "BMI088", "Package_LGA:Bosch_LGA-16_4.5x3mm_P0.5mm_LayoutBorder7x1y_ClockwisePinNumbering",
    {2: G, 4: G, 6: G, 7: G, 3: "3V3_S", 11: "3V3_S", 8: "SPI_SCK", 9: "SPI_MOSI", 10: "SPI_MISO", 15: "SPI_MISO",
     5: "GYRO_CS", 14: "ACC_CS", 12: "GYRO_INT", 16: "ACC_INT"}, B, L["bmi"])
cap("C19", "100n", "3V3_S", G, B, L["c100n"])
cap("C20", "100n", "3V3_S", G, B, L["c100n"])
add("U3", "tvc_fc:BMP390", "BMP390", "tvc_fc:Bosch_BMP390_LGA-10_2x2mm",
    {1: "3V3_S", 10: "3V3_S", 3: G, 8: G, 9: G, 2: "SPI_SCK", 4: "SPI_MOSI", 5: "SPI_MISO", 6: "BARO_CS"}, B, L["bmp"])
cap("C21", "100n", "3V3_S", G, B, L["c100n"])
cap("C22", "100n", "3V3_S", G, B, L["c100n"])
res("R18", "10k", "+3V3", "ACC_CS", B, L["r10k"])
res("R19", "10k", "+3V3", "GYRO_CS", B, L["r10k"])
res("R20", "10k", "+3V3", "BARO_CS", B, L["r10k"])
# ---------------- log flash ----------------
B = "7 LOG FLASH"
add("U4", "Memory_Flash:W25Q128JVS", "W25Q128JVSIQ", "Package_SO:SOIC-8_5.3x5.3mm_P1.27mm",
    {1: "FLASH_CS", 2: "FLASH_MISO", 3: "FLASH_WPH", 4: G, 5: "FLASH_MOSI", 6: "FLASH_SCK", 7: "FLASH_WPH", 8: "+3V3"}, B, L["flash"])
cap("C23", "100n", "+3V3", G, B, L["c100n"])
res("R21", "10k", "+3V3", "FLASH_CS", B, L["r10k"])
res("R22", "10k", "+3V3", "FLASH_WPH", B, L["r10k"])
# ---------------- servos ----------------
B = "8 SERVOS"
for i in range(1, 5):
    add("J%d" % (3 + i), "Connector_Generic:Conn_01x03", "SERVO%d" % i, HDR3, {1: G, 2: "+5V", 3: "SERVO%d_O" % i}, B)
    res("R%d" % (22 + i), "100", "SERVO%d" % i, "SERVO%d_O" % i, B, L["r100"])
# ---------------- pyro ----------------
B = "9 PYRO"
add("J3", "Connector_Generic:Conn_01x02", "ARM", HDR2, {1: "VBAT_SW", 2: "VPYRO"}, B)
add("J8", "Connector:Screw_Terminal_01x04", "PYRO 1+ 1- 2+ 2-", "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MPT-0,5-4-2.54_1x04_P2.54mm_Horizontal",
    {1: "VPYRO", 2: "PYRO1_N", 3: "VPYRO", 4: "PYRO2_N"}, B)
for i, (q, rs, rp, cg, ra, rb, cc) in enumerate([("Q4", "R27", "R29", "C24", "R31", "R32", "C26"), ("Q5", "R28", "R30", "C25", "R33", "R34", "C27")], 1):
    add(q, "Transistor_FET:AO3400A", "AO3400A", SOT23, {1: "PYRO%d_G" % i, 2: G, 3: "PYRO%d_N" % i}, B, L["nfet"])
    res(rs, "10k", "PYRO%d" % i, "PYRO%d_G" % i, B, L["r10k"])
    res(rp, "100k", "PYRO%d_G" % i, G, B, L["r100k"])
    cap(cg, "100n", "PYRO%d_G" % i, G, B, L["c100n"])
    res(ra, "100k", "PYRO%d_N" % i, "CONT%d" % i, B, L["r100k"])
    res(rb, "33k", "CONT%d" % i, G, B, L["r33k"])
    cap(cc, "100n", "CONT%d" % i, G, B, L["c100n"])
res("R35", "100k", "VPYRO", "ARM_SENSE", B, L["r100k"])
res("R36", "33k", "ARM_SENSE", G, B, L["r33k"])
cap("C28", "100n", "ARM_SENSE", G, B, L["c100n"])
res("R37", "2.2k", "VPYRO", "ARM_LED", B, L["r2k2"])
add("D4", "Device:LED", "RED ARMED", "LED_SMD:LED_0603_1608Metric", {1: G, 2: "ARM_LED"}, B, L["ledr"])
# ---------------- buzzer, LED, expansion, test points ----------------
B = "10 UI + EXPANSION"
add("BZ1", "Device:Buzzer", "MLT-8530", "tvc_fc:Buzzer_MLT-8530", {1: "+3V3", 2: "BUZ_N"}, B, L["buz"])
add("Q6", "Transistor_FET:AO3400A", "AO3400A", SOT23, {1: "BUZ_G", 2: G, 3: "BUZ_N"}, B, L["nfet"])
add("D3", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", {1: "+3V3", 2: "BUZ_N"}, B, L["sch"])
res("R38", "1k", "BUZZER", "BUZ_G", B, L["r1k"])
res("R39", "10k", "BUZ_G", G, B, L["r10k"])
cap("C29", "1u", "+3V3", G, B, L["c1u"])
res("R40", "470", "LED", "LED_A", B, L["r470"])
add("D5", "Device:LED", "GREEN STATUS", "LED_SMD:LED_0603_1608Metric", {1: G, 2: "LED_A"}, B, L["ledg"])
add("J10", "Connector_Generic_MountingPin:Conn_01x04_MountingPin", "EXP I2C/UART", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
    {1: G, 2: "+3V3", 3: "EXP_SDA", 4: "EXP_SCL", "MP": G}, B, L["jst"])
res("R41", "4.7k", "+3V3", "EXP_SDA", B, L["r4k7"])
res("R42", "4.7k", "+3V3", "EXP_SCL", B, L["r4k7"])
add("TP1", "Connector:TestPoint", "3V3", TP, {1: "+3V3"}, B)
add("TP2", "Connector:TestPoint", "5V", TP, {1: "+5V"}, B)
add("TP3", "Connector:TestPoint", "VBAT", TP, {1: "VBAT_SW"}, B)
add("TP4", "Connector:TestPoint", "GND", TP, {1: G}, B)
for i in range(1, 5):
    add("H%d" % i, "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, B)

POWER_NETS = ["GND", "+3V3", "+5V", "VBUS", "VBAT_RAW", "VBAT_MID", "VBAT_SW", "VSYS", "3V3_S", "VPYRO"]
FLAG_NETS = ["GND", "+3V3", "+5V", "VBUS", "VBAT_RAW", "VBAT_SW", "VSYS", "3V3_S"]
