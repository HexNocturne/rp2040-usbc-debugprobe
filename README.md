# RP2040 USB-C 调试探针

四层板，54 × 32.34 mm。USB 2.0 Full Speed 提供 CMSIS-DAP 和 UART，目标板独立供电。U1 使用 RP2040 QFN-56，外接 32 Mbit QSPI Flash 和 12 MHz 晶振。

## 固件与接口

Rev B 刷入 [debugprobe_revb.uf2](firmware/debugprobe_revb.uf2)。按住 BOOTSEL 插入 USB-C 进入 RP2040 的 UF2 引导。原有 SWD、UART 和 LED 逻辑脚号沿用 Raspberry Pi Debug Probe 配置。[固件构建与验收](firmware/README.md) · [GPIO 与封装脚号](firmware/board.json)

| 功能 | RP2040 GPIO | 物理脚 |
| --- | ---: | ---: |
| SWCLK | 2 | 4 |
| SWDIO | 3 | 5 |
| UART_TX | 4 | 6 |
| UART_RX | 5 | 7 |
| 活动 LED | 25 | 37 |
| 开漏复位控制 | 1 | 3 |
| SWDIO DIR | 6 | 8 |
| SWCLK OE | 7 | 9 |

| J2 Cortex 1.27 mm | 接线 | J3 2.54 mm | 接线 |
| ---: | --- | ---: | --- |
| 1 | VTREF | 1 | VTREF |
| 2 | SWDIO | 2 | GND |
| 3 | GND | 3 | SWDIO |
| 4 | SWCLK | 4 | SWCLK |
| 5 | GND | 5 | 探针 TX → 目标 RX |
| 6 | NC（SWO） | 6 | 探针 RX ← 目标 TX |
| 7 | NC（实装） | 7 | nRESET |
| 8 | NC | | |
| 9 | GND | | |
| 10 | nRESET | | |

J2 与 J3 为同一组信号的两种接法，使用一根目标线缆。J4 是探针 MCU 的调试口，依次为探针自身的 SWCLK、GND、SWDIO。

## 电源与生产要求

- USB VBUS 经 3.3 V 稳压器供探针；VTREF 从目标取样并为转换器的目标侧供电，设计验证范围 1.8–5.0 V。三颗转换器均支持部分掉电隔离。U4 在探针启用后由 GPIO7 开启，U8 的 DIR 在复位时默认接收，U5 保留双电源使能。调试复位使用开漏输出。
- USB-C CC1 和 CC2 各自使用 5.1 kΩ 下拉；数据线通过低电容 ESD 器件并在 MCU 侧串入 27 Ω。目标端 SWD、UART 和复位串入 22 Ω，在接口侧布置 ESD 防护。
- D1–D4 统一使用 TI TPD2E2U06QDCKRQ1（C915089）。SC70-3 的 1、2 脚接信号，3 脚接地。工作电压为 5.5 V，每路典型电容为 1.5 pF，IEC 61000-4-2 接触放电额定 ±25 kV。沿用 Rev B 焊盘和布线。[TI 器件手册](https://www.ti.com/lit/ds/symlink/tpd2e2u06-q1.pdf)
- L1 信号、L2 地、L3 电源、L4 信号。USB 标称差分阻抗为 90 Ω。叠层、参考面和布线截面以生产导出及阻抗报告为准，投产按厂方最终叠层和阻抗条复核。连接器翻转接点、ESD 扇出及芯片焊盘过渡需要首板实测。
- U4 使用 TXU0101DCKR（C5217868）驱动 SWCLK，U8 使用 SN74LXC1T45DCKR（C5217888）转向 SWDIO，U5 使用 TXU0202DCUR（C5186957）转换两路 UART。J1 为 USB-C 混合安装，J2–J4 为通孔连接器。

## 电气验证

- 已在原生网表核对 U4、U5、U8 的所有引脚及 GPIO6/GPIO7 端点。按原厂 100 µA 输出负载规格、22 Ω 串阻和 0.7/0.3 × VTREF 的接收门限筛查 1.8、2.5、3.3、5.0 V。最低直流高、低电平余量均为 0.438 V。[工作角与掉电模型](verification/translator-screen.json)
- RP2040 PIO 回放覆盖 1–4 个转向周期下的读、写、WAIT 与 FAULT。最短 RP2040 释放到 DIR 切换为 512 ns，反方向最短 DIR 切换到 RP2040 驱动为 768 ns。固件把请求时钟限制为 1 MHz，125 MHz 系统时钟下实际约 0.977 MHz。[编译指令回放](verification/turnaround.json)
- 任一供电低于 100 mV 或断开且另一侧仍处于工作范围时，三颗转换器的端口按手册进入高阻。U8 在进入高阻前存在瞬时下拉。首板需测 1.8、3.3、5.0 V 下的 SWD 写读、UART 回环、热插拔波形、双侧掉电及整板反灌，另验证 USB-C 两种插头方向的枚举。

器件资料 [TXU0101](https://www.ti.com/lit/ds/symlink/txu0101.pdf) · [SN74LXC1T45](https://www.ti.com/lit/ds/symlink/sn74lxc1t45.pdf) · [TXU0202](https://www.ti.com/lit/ds/symlink/txu0202.pdf)

## Rev B 交付与核验

- [实装顶视](previews/assembly-top.png)、[实装斜视](previews/assembly-oblique.png)、[实装底视](previews/assembly-bottom.png)及[逐位号模型和输入文件校验](previews/placement-models.json)。全板元件均在顶面，底视显示实际底层铜形、板孔及通孔件和连接器的焊端。J2 按厂商图纸和十针孔位近似建模，J4 使用按原生焊盘配准的商城模型。装配工序见分工清单。
- [嘉立创 EDA 原生工程](eda/DebugProbe.eprj3)、[原理图预览](previews/schematic.svg)、[顶层制造图](previews/top.svg)。
- 顶层丝印覆盖 66 个元件位号，实装复核了 18 处首脚、极性和接口标记。D5 阴极 `K` 位于 Gerber 坐标 (6.650, 21.800) mm。移动器件时按报告复核独立丝印的位置和遮挡。[密集位号定位图](previews/component-locator.svg) · [逐位号 Gerber 测量](verification/silkscreen.json) · [实装丝印报告](verification/assembly-silkscreen.json) · [实装核验配置](acceptance/assembly-silkscreen.json)
- [Gerber 与钻孔](fabrication/gerber.zip)、[IPC-D-356A](fabrication/board.356)、[贴片 BOM](assembly/BOM.csv)、[贴片 CPL](assembly/CPL.csv)和[另行装配清单](assembly/separate-process.csv)。CPL 坐标单位为 mm，保留 EDA 导出的朝向。J1 单独审核插座外壳镀槽和定位孔，J2–J4 走通孔装配。盘中孔按树脂填孔及铜盖镀询价，检查钢网开口。[嘉立创盘中孔工艺](https://jlcpcb.com/help/article/via-in-pad-pofv-guide)
- [原生 DRC](verification/drc.json)、[生产 DFM](verification/dfm.json)、[逐脚接口检查](verification/interface.json)、[装配预检](verification/assembly.json)、[商城库存快照](assembly/stock.json)。原理图与 PCB 的逐脚对照、生产连通性和装配预检已通过。国际库库存快照对应此前选型。当前两款串阻的商城属性已核验，国内 SMT 库存和工单代贴资格待下单时确认。
- 通孔排针采购编号为 J2 **C55213909**、J3 **C492406**、J4 **C2937625**。J2 为全针 1.27 mm 2×5 排针，第 7 脚为 NC，需用第 7 位贯通的母插头。J4 采用 1.10 mm 钻孔。三件列入另行装配清单。[连接器替换核验](verification/connector-replacement.json)
- 器件标准化后按原理图设计值与商城规格重新对账。R3/R4 的 27 Ω 采用 **C25100**，R11–R15 的 22 Ω 采用 **C25092**。整板原生装配表共 66 个位号，SMT 下单文件包含 62 个贴装位号。以最终生产文件复验铜形、钻孔、连通性和双面丝印。[连接器替换前的器件标准化对账](verification/device-standardization.json)
- [叠层参考面检查](verification/plane-copper.json)用生产 Gerber 验证 L2 接地过孔及通孔焊盘连接同一地铜，L3 的 3V3 过孔连接同一供电铜。内层没有信号走线。
- [USB 截面报告](verification/usb-impedance.json)按成品外层 35 µm 铜、L1 到 L2 介质 0.2104 mm、Dk 4.2 及 10 µm 阻焊计算。十个受控直线截面为 90.0–96.5 Ω。连接器翻转并接区仍有两段各约 0.74 mm 的局部估算超出 ±10%，弯折和换层用例保留为未覆盖。首板复核 USB 枚举和信号质量，阻抗随厂商实际叠层复核。

可用 `jlc-pcb-cli` 重新检查任意同版板。激活 `DebugProbe` PCB 后运行 `export-production.py`，用本目录 `acceptance/interface.json` 和两个原生网表运行 `check-circuit-intent.py`。将导出的 Gerber 和 IPC 同时传给 `production-dfm.py --layers 4`。`acceptance/usb-impedance.json` 可直接传给 `check-integrity.py`。
