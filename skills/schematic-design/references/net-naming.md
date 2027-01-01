# Net Naming (网络命名)

## Rules

1. **UPPER_SNAKE_CASE.** Letters, digits, single underscores. No spaces, no
   dashes, no mixed case (EDA may fold case and merge nets).
2. **Functional, port-relative names.** A reader must infer direction and
   purpose without opening the datasheet.
3. **Voltage rails carry their voltage:** `3V3`, `5V0`, `1V8`, `VBAT`,
   `VBUS_IN` (raw input before regulation), `GND`.
4. **One net, one name, globally.** Never `SDA` on one page and `I2C_SDA` on
   another — pick one and use it everywhere.
5. Flags vs labels: power/ground flags (netflag) for rails; net labels for
   signals. Both must carry the same exact name as the wires they join.

## Vocabulary

| Prefix | Meaning | Examples |
|---|---|---|
| `MCU_` | MCU-side pin | `MCU_UART1_TX`, `MCU_GPIO4_JTDO` |
| `USB_` | USB differential pair | `USB_DP`, `USB_DM` |
| `UART<n>_` | bridge-side serial | `UART1_TX_OUT`, `UART1_RX_IN` |
| `SW`/debug | debug header nets | `SWDIO`, `SWCLK`, `NRST`, `BOOT` |
| `_P`/`_N` | differential polarity | `USB_DP`/`USB_DM` (USB uses DP/DM convention), `CANH`/`CANL` |
| rails | voltages | `3V3`, `5V0`, `V3_INT` (internal regulator node) |

## Good / bad table

| Good | Bad | Why |
|---|---|---|
| `MCU_UART1_TX` | `TX` | direction + owner |
| `USB_DP` | `usb dp`, `USBDp` | UPPER_SNAKE |
| `3V3` | `VCC`, `VDD`, `3.3V` | one rail name per design; dots are fragile in some tools |
| `I2C_SDA` | `data` | functional |
| `EN_MCU` | `net_37` | auto-names are forbidden in the final design |
| `BOOT` | `GPIO9` | function beats pin |

## Flag conventions

| Type | Rotation | Net name |
|---|---|---|
| power flag | 0 | `3V3`, `5V0`, `VBUS_IN` |
| ground flag | 180 | `GND` |

## Naming before wiring

Write the net list (name + member pins) into `docs/spec-nets.json` BEFORE
wiring, derived from the spec and recipes. This doubles as the acceptance
expectation file (`references/acceptance.md`) — design and proof use the same
document, so a wrong net can never pass its own review.
