# Rev B 固件

[编译后的 UF2](debugprobe_revb.uf2)使用 RP2040 的 BOOTSEL 模式烧录。通过新增 GPIO6 驱动 SWDIO 方向，GPIO7 控制 SWCLK 输出使能。调试探针退出时，PIO 回到接收状态并关闭 SWCLK 输出。CDC UART 保留 GPIO4/5，SDK 的调试日志 UART 已关闭，避免占用开漏复位脚 GPIO1。

## 复现构建

使用 `board.json` 指定的 Raspberry Pi Debug Probe 和 Pico SDK 提交。安装 Arm GNU 工具链、CMake 与主机 C/C++ 工具链后执行。交付的 UF2 使用 Arm GCC 14.2.1 和 Pico SDK 2.3.0 构建。

```sh
probe_project="$PWD"
git clone https://github.com/raspberrypi/debugprobe.git debugprobe-source
git -C debugprobe-source checkout 262f9625d75a2bad8d76cc228ee5e21ca3a64d3a
git -C debugprobe-source submodule update --init --recursive
git -C debugprobe-source apply "$probe_project/firmware/revb.patch"

git clone https://github.com/raspberrypi/pico-sdk.git pico-sdk
git -C pico-sdk checkout 98a542c1a62fb549ffb5d66a3e5892b06276b670
git -C pico-sdk submodule update --init lib/tinyusb
cmake -S debugprobe-source -B build -DPICO_SDK_PATH="$PWD/pico-sdk" \
  -DPICO_BOARD=pico -DPROBE_REVB=ON
cmake --build build --parallel
python3 firmware/check-turnaround.py build/probe_revb.pio.h
```

回放使用编译器生成的 PIO 指令字，检查 SWD 时钟、FIFO 命令、引脚输出使能和方向顺序。验证的事务包括读、写、WAIT 和 FAULT，转向周期覆盖 1–4 个 SWCLK。首板还需测量目标实际驱动释放、线缆及负载影响。
