# YukinoXNU 构建状态（2026-12-11）

## 结论先说

**问题不在仓库，在宿主编译器。** 换上参考环境的 GCC 13 后，之前那一串错误全部消失，
仓库保持零改动（`git status` 干净，HEAD `03d8b58` = 上游 main）。

## 一、我之前的错误

我改过 8 个文件去迁就本机的新工具链：

```
build/dependencies.py  build/tests.mk  build/tests/android_test.c
build/tests/wifi_runtime_test.c  build/xnu-linux.py  build/xnu.mk
devices/mediatek/xiaomi-corot/android/android.c  platform/mediatek/MT6985/platform.mk
```

每一处改动又引出新的不匹配，形成连锁。**已全部 `git checkout` 还原。**

## 二、真正的根因

| 项 | 参考环境（指南第 5 节） | 本机 |
| --- | --- | --- |
| 发行版 | Ubuntu 24.04 | resolute |
| GCC | **13**（默认 gnu17） | **15**（默认 **C23**，`__STDC_VERSION__ 202311L`） |

C23 把 `constexpr` 变成关键字，而仓库自带的 `unifdef-2.12` 用它当变量名 →
宿主工具链第一步就崩。同理，GCC 15 的 `-Wmisleading-indentation` 更严、
新 glibc 的 libstdc++ 不再间接包含 `<cstdint>`。

**修法（纯环境，不动代码）**：装 `gcc-13`，用 PATH 前置的 shim 让 `gcc`/`g++`/`cc`/`c++`
解析到 13 系列。

```bash
apt-get install -y gcc-13 g++-13
# /home/builder/hakios/gcc13-shim/{gcc,cc,g++,c++} -> /usr/bin/{gcc,g++}-13
```

验证：`gcc -dM -E` 显示 `__STDC_VERSION__ 201710L`，`constexpr` 可作标识符。

## 三、换上 GCC 13 后的结果

`./build.sh xiaomi-corot debug --target test -j2`：

- 交叉工具链全部通过：`cctools` `mig` `iig` `unifdef` `apfs` `hfsplus`
- **39 个 host fixture 编译成功，逐个运行 38 个全过**（1 个 `ext4_test` 需要磁盘镜像参数，跳过）
- **7 个 fixture 编不出来**，原因是上游 `03d8b58` 自身的疏漏 ↓

### 7 个编不出的 fixture（与 gold/MT6833 无关）

| fixture | 原因 |
| --- | --- |
| `wifi_dma_test` `wifi_runtime_test` `wifi_scan_test` `wifi_station_test` `wifi_unified_test` | `application/include/lk/wifi.h:4` 无条件 `#include <platform/gpio.h>`，但这 5 条规则没传 SoC include 路径 |
| `wifi_power_test` | 依赖列表里写了不存在的 `application/include/lk/gpio.h` |
| `touch_test` | 依赖列表里写了不存在的 `application/include/lk/goodix.h`、`application/include/lk/spi.h` |

**证据**：同一个 `tests.mk` 里，其它依赖 MT6985 的规则**都显式写了**
`-Iplatform/mediatek/MT6985/include`（第 34、40、57、62、71 行），只有这 7 条漏了。
真机上存在的头文件是 `platform/common/include/goodix.h` 和
`platform/mediatek/MT6985/include/platform/spi.h`。

> 这些 fixture 测的是 **MT6985 的 wifi（mt6639）/ 触摸（Goodix）**，
> 对 gold（MT6833）没有价值。按指南第 8 节"不要把第三种任务升级成整条链重写"，
> 不建议为它们改动仓库。

## 四、按指南走到哪了

| 指南章节 | 状态 |
| --- | --- |
| 第 5 节 构建链理解 | ✅ 入口 `build.sh → build.py → device.mk → 通用 LK / XNU`，已跑通 |
| 第 14 节 离线验证 | ✅ **基本完成**：39/46 fixture 绿，7 个为上游缺陷 |
| 第 6 节 新增产品骨架 | ⬜ **下一步** |
| 第 7 节 里程碑 A（进 LK） | ⬜ |
| 第 8-13 节 里程碑 B-F | ⬜ |

## 四之二、§6 已完成：gold 产品骨架 + LK 编出来了（2026-12-11 晚）

### 新增文件（**没有修改任何已有文件**）

```
platform/mediatek/MT6833/platform.mk
platform/mediatek/MT6833/boot/boot.mk
platform/mediatek/MT6833/boot/early.c
platform/mediatek/MT6833/include/platform/mt6833.h
devices/mediatek/xiaomi-gold/device.mk
devices/mediatek/xiaomi-gold/memory/memory.mk
devices/mediatek/xiaomi-gold/memory/memory_map.c
devices/mediatek/xiaomi-gold/display/display.mk
devices/mediatek/xiaomi-gold/display/framebuffer.c
devices/mediatek/xiaomi-gold/input/input.mk
devices/mediatek/xiaomi-gold/input/input.c
```

`git status`：**修改的已跟踪文件 0 个**，仅 2 个新目录。

### 所有硬件值来自本机 DTB

用 `dtc` 反编译 `/home/builder/hakios/gold-fdt.dtb`（本机 12/5 抓的，256002 B）：

| 项 | 值 | 来源节点 |
| --- | --- | --- |
| model | `MT6833V/PNZA` | `/` |
| compatible | `mediatek,MT6833` | `/` |
| **DRAM** | `0x40000000` + `0x180000000`（**6 GB**） | `/memory` reg |
| **UART0** | `0x11002000`，`mediatek,mt6577-uart`，IRQ 109 | `serial@11002000` |
| GIC | dist `0x0C000000`+0x40000，redist `0x0C040000`+0x200000 | `interrupt-controller` |
| **timer 频率** | **13 MHz**（`clock-frequency = 0xc65d40`） | `timer` |
| watchdog | `0x10007000`，`mediatek,mt6833-wdt` | `watchdog@10007000` |
| UFS | `0x11270000`，`mediatek,mt8183-ufshci` | `ufshci@11270000` |
| eMMC / SD | `0x11230000` / `0x11240000` | `mmc@` |

### 验证结果

```
$ ./build.sh --list
  qemu-virt     devices/qemu-virt/device.mk
  xiaomi-corot  devices/mediatek/xiaomi-corot/device.mk
  xiaomi-gold   devices/mediatek/xiaomi-gold/device.mk        ← 被发现

$ ./build.sh xiaomi-gold debug --toolchain llvm --target all -j2
  ARM64 Image validated: 438464 bytes

out/xiaomi-gold/llvm-debug/lk.bin   438464 B
sha256 a4dc12b734d707cd285b2752fad68d5b9d66f8bc6d16c0f9ee3ce3f5ba363ccd
```

> 用 `--toolchain llvm` 是因为 `gnu` 路线要联网下载 `aarch64-none-elf-gcc`，
> 这里连不上；`build/tools/llvm` 里的 clang-18 是仓库自带、已下好的。

### 刻意没有实现的东西（按指南"不要谎报支持"）

| 项 | 原因 |
| --- | --- |
| `lk_platform_puts` | UART 需要时钟门控和引脚复用，未在真机验证，不猜寄存器 |
| `lk_platform_hardware_layout` | EMI/DRAM 控制器地址未读回，不套用 MT6985 的值 |
| `lk_platform_smp_config` | 返回 -1：MPIDR affinity 与 PSCI conduit 未在真机确认 |
| `lk_device_framebuffer` | 面板 `n17-42-0d-0b` 的 videolfb 解码未做 |
| `lk_device_memu_*` | 触摸 FT3683G、音量键都还没有驱动 |

### 发现的上游问题（未修改）

`application/memory/memory.mk:2` 把 `platform/mediatek/MT6985/memory/emi.c`
写进了**共享模块**，于是 gold 的镜像里也编了 MT6985 的 EMI 解码器。
因为 `dram_kind = NONE`，这段是死代码；但这是上游的分层问题，按你的要求没有改动。

## 四之三、里程碑 A 的镜像已产出并校验（2026-12-11 22:48）

### 采集的输入（`inputs/xiaomi-gold/`，只读采集）

| 文件 | 大小 | 说明 |
| --- | --- | --- |
| `live.dtb` | 256006 | `/sys/firmware/fdt`，magic 校验通过 |
| `boot_a.header` | 4096 | `ANDROID!` v4，header_size 1584，signature_size 0 |
| `vendor_boot_a.header` | 4096 | `VNDRBOOT` v4，page 4096，dtb_size 190569 |
| `boot_a.base.img` | 67108864 | 原厂 boot_a 回读，**sha256 `63e1a3cd…`**（与会话早前记录一致） |
| `vendor_boot_a.img` | 67108864 | 原厂 vendor_boot_a 回读 |

采集方式：`adb exec-out "su -c '…'"`（`adb shell` 会插 CR，FDT 会从 256006 涨到 256230）。

### 打包结论：要用 `boot-v4`，不是 `boot-v2`

- `boot-v2` 要求 boot v4 是 **kernel-only**（`ramdisk_size == 0`）配 init_boot
- **gold 没有 init_boot 分区**，ramdisk 就在 boot 里（`ramdisk_size=1686564`）
- `boot-v4` 才是给"boot 带 ramdisk 的 v4"用的，保留原厂头页

### 产物

```
out/xiaomi-gold/candidates/03d8b58/lk-boot-v4/
  xiaomi-gold-lk-boot-v4.img   67108864 B  sha256 3f7e9ae622eda10d…
  lk.bin                         438464 B  sha256 a4dc12b734d707cd…
  README.md / .json / inputs-device.json
```

### 逐项校验（解压后比对）

| 项 | 结果 |
| --- | --- |
| 头 | v4，header_size 1584，signature_size 0 |
| 内核 | gzip → **438464 B**，`ARMd` magic@56，image_size 一致 |
| 压缩方式 | **gzip**，与原厂 boot_a 内核（`1f 8b`）一致（v4 打包器默认 lz4，已改） |
| ramdisk | 48 B，gzip → 124 B cpio |
| 大小 | 67108864 B，等于分区大小（已 `--pad`） |
| os_version / cmdline | 与原厂头页一致（`0x18000181` / `androidboot.selinux=permissive`） |
| vendor DT blob | sha256 `38d1610d…` 与 vendor_boot 内一致，`compatible=mediatek,MT6833` |
| 唯一差异 | `text_offset` 被置 0——**打包器有注释说明**：加载器在 `kernel_addr 0x40080000` 进入，`0x80000` 会落到镜像之外 |

### 还没做

**镜像从未在真机上跑过，也没有向设备写入任何东西。** 里程碑 A 的"能进 LK"需要下一步刷机验证。

## 五、下一步：里程碑 A（让原有 bootloader 进入 LK）

`lk.bin` 已经能编出来并通过头校验，但要它**在真机上跑起来**还差一步：
仓库默认的 `boot-v2` 打包需要本机自己的原厂输入（`boot.header`、`vendor_boot.img`、
`live.dtb`），按指南必须从目标设备的正确槽位采集，不能用 corot 的。

顺序建议：

1. 采集 `xg`... 采集 gold 的 `boot_a` 头部、`vendor_boot` 和 live FDT，放进
   `inputs/xiaomi-gold/`（这几个文件 `.gitignore` 已排除，不入库）
2. 在 `device.mk` 里声明 `BOOT_HEADER` / `VENDOR_BOOT` / `LIVE_FDT` /
   `BOOT_PARTITION_SIZE := 67108864`（本机实测 64 MiB）
3. `./build.sh xiaomi-gold debug --target boot-v2 --diagnostic ramoops-display`
4. **用 `fastboot boot` 或写 `boot_a` 验证进 LK**（设备不在身边时先跳过）
5. 进 LK 后先解决日志通道（先屏幕后 UART），再谈里程碑 B-F

> 里程碑 A 之前，`lk.bin` 只能证明"能编、头合法"，不能证明"能跑"。

## 六、环境备忘

```bash
# 每次构建前
export PATH=/home/builder/hakios/gcc13-shim:$PATH
cd ~/hakios/YukinoXNU

# 完整回归（当前 39 绿 / 7 上游缺陷）
./build.sh xiaomi-corot debug --target test -j2

# ccache（已配 20G，shim 在 /home/builder/hakios/ccache-shim）
ccache -s
```
