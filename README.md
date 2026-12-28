# TVC Rocket

A model rocket that steers by tilting its motor (thrust vector control), with a custom flight computer. It is designed around an Estes E16-0 motor.

![Rocket CAD, v2](images/rocket_v2.png)

**Status: in development.** The flight computer has not been built or powered, there is no firmware here yet, and nothing has flown.

## Flight computer

![Flight computer, top](images/board_top.png)

78 x 38 mm, 4 layers, designed in KiCad 10.

| Block | Parts |
|---|---|
| Processor | ESP32-S3-WROOM-1 (N16R8) |
| Motion sensor | BMI088 |
| Barometer | BMP390 |
| Flight log | W25Q128 flash on its own SPI bus |
| Servos | 4 outputs, 5 V / 3 A supply separate from the logic supply |
| Pyro | 2 channels with a hardware arm jumper and continuity sensing |
| Power | 2S LiPo with reverse-polarity protection, or USB-C for the logic only |

- Open `flight-computer/tvc_fc.kicad_pro` in KiCad 10.
- Without KiCad, see the [schematic PDF](flight-computer/docs/tvc_fc_schematic.pdf), [layer PDF](flight-computer/docs/tvc_fc_layers.pdf) and [3D STEP model](flight-computer/docs/tvc_fc.step).
- `flight-computer/fab/` has Gerbers, parts lists and placement files for JLCPCB and PCBWay.
- `flight-computer/gen/` has the Python scripts that generated the board, including the autorouter.

### Known problems: do not order this revision as is

- The buzzer (BZ1) and C29 pads overlap by 0.26 mm. They are on the same net, so KiCad's design rule check does not flag it.
- The flash chip's decoupling capacitor (C23) is 9.5 mm from its power pin and should be next to it.
- The BMP390 and the green LED were out of stock at JLCPCB on 2026-12-22.
- The power stages have not been simulated or measured, and there is no fuse.

## CAD

![Gimbal, pulled apart](images/gimbal_apart.png)

The motor sits in a two-ring gimbal moved by two servos. The gimbal is designed for ±5° and its clearances were checked to ±7°.

| What | Where |
|---|---|
| Whole rocket (STEP) | `cad/v2/tvc_v2_assembly.step` |
| Gimbal, assembled and pulled apart (Fusion and STEP) | `cad/v2/TVC gimbal only.f3d`, `.step` |
| Printable parts | `cad/v2/stl/` |
| PETG gimbal for bench tests with SG90 servos (not for a motor burn) | `cad/v2/bench-test-print/` |
| Model source (Python, build123d) | `cad/tvc_v2.py` |
| Older version | `cad/v1.1/` |

The whole-rocket picture above predates the latest gimbal fix. The STEP and STL files are current.

No strength analysis has been done. Estimated stability is 1.0 caliber, the bare minimum, so weigh the finished parts and find the real center of gravity before flying.

## Running the scripts

The scripts use fixed folder paths from the original computer (`D:\Claude\TVCRocket\...`). Change those at the top of each script first.
