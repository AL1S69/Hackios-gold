# gold (Redmi Note 13 5G) — XNU 移植硬件依据

> 来源：本机 DTB 反编译（`gold-fdt.dts`，dtc 1.7.2）+ vendor 内核
> `miui-kernel`（5.10.168，含 `mt6833.dts` / `gold.dts`）。
> 本文档只陈述已从这两个来源读出的**事实**，不作跨机型推测。

## 1. 对应关系

| 项 | 值 |
|---|---|
| SoC | MT6833（Dimensity 6080 / 复用 Dimensity 700 内核）|
| 内核基准 | `xnu-8796.141.3`（iOS 14.7 源码，仓库 `xnu/source.json` 固定）|
| page_size | **16384（16 KiB）** — 由 `source.json` 固定，不是 4 KiB |
| vendor 内核 | 5.10.168，`miui-kernel/arch/arm64/boot/dts/mediatek/gold.dts` |

## 2. 中断 / 计时 / SMP（里程碑 C）

| 项 | gold 值 | 依据 |
|---|---|---|
| GIC | `arm,gic-v3`；dist `0x0C000000`，redist `0x0C040000` | gold-fdt.dts + mt6833.h |
| arch timer | `arm,armv8-timer`，`clock-frequency = 0xc65d40` = **13 MHz** | gold-fdt.dts:494 |
| PSCI | **`arm,psci-1.0`，method = `smc`** | gold-fdt.dts psci 节点 |
| CPU | 8 核，全部 `enable-method = "psci"` | gold-fdt.dts cpu@000..007 |
| PSCI 依据 | `miui-kernel/drivers/firmware/psci/psci.c`（上层层）| vendor 内核 |

**注意**：conduit 是 SMC（安全监控调用），不是 HVC。XNU 的 `psci` 调用系要按 SMC 建立；
`lk_platform_smp_config` 目前返回 -1（占位），真正的 SMP 接入从这里开始。

## 3. 存储（里程碑 E）

| 项 | gold 值 |
|---|---|
| UFS | `mediatek,mt8183-ufshci` @ `0x11270000`，size `0x2300` |
| 中断 | `irq 0x69` |
| 时钟 | ufs-clk / ufs-unipro-clk / ufs-mp-clk / ufs-crypto-clk (+ crypt_mux/lp/perf) |
| 复位 | hci_rst / unipro_rst / crypto_rst |
| 存储依据 | `miui-kernel/drivers/scsi/ufs/` |

## 4. 键 / PMIC（里程碑 B 遗留，暂不阻塞 XNU 主线）

| 项 | gold 值 |
|---|---|
| PWRAP | `mediatek,mt6833-pwrap` @ `0x10026000`，size `0x1000` |
| 按键 PMIC | MT6359P（`mt6359p` 子节点），pwrkey bit9 / homekey bit8 |

## 5. 显示（已证成）

- framebuffer `0x73c10000`，1080×2400，stride 4352，BGRA8888
- 活动图层在 **OVL0_2L `0x14006000`**（不是 OVL0 `0x14005000`）
- 面板 video mode，写内存即显示

## 6. 当前 LK 侧状态（真机已验证）

| 能力 | 状态 |
|---|---|
| 入口 / 日志 / 内存 / 显示 | ✅（`YukinoXNU Booted` + ramoops + 屏幕出字 + memory.planned=6GiB）|
| watchdog | ✅ 可停（`ramoops-watchdog` 诊断）|
| 电源键 / 音量上 | ⏳ PMIC 路径未接（不影响 XNU 主线，见 §4）|
| SMP / GIC / PSCI | ⬜ 占位（`lk_platform_smp_config` 返回 -1）|
| XNU payload | ⬜ 未提供容器（菜单 `XNU [unavailable]`）|

## 7. 下一步（里程碑 D）

1. ✅ 拉取并核验 `xnu-8796.141.3`（`build/fetch-xnu.py`）；commit `1b191cb5…` 与 pin 一致。
2. 🔄 用 `--target xnu-linux` 编译 ARM64 kernel（进行中）：59 个 common 补丁 +
   4 个 provider 补丁全部 OK，`firehose-build` OK，clang 正在编译 XNU 主体。
3. 为 MT6833 建立分层 patch 目录 `platform/mediatek/MT6833/xnu/8796/`，
   先放 MT6985 的 `inherited-ufs-resource` 这类 SoC 差异，**地址用本文档值重写**。
4. ✅ 在 `device.mk` 声明了最小入口 `XNU_NATIVE_SUPPORTED := 1`、`XNU_CPU_COUNT := 8`
   （`XNU_CPU_COUNT` 不走 JSON 配置，只在 lk.mk 打包阶段读；`XNU_NATIVE_SUPPORTED`
   是 xnu-linux.py 的硬 gate）。

### 7.1 已确认的构建事实

- `xnu-linux` 目标不 gate 在 make 层，但 `xnu-linux.py kernel` 强制要求
  `config["XNU_NATIVE_SUPPORTED"] == "1"`，否则 "native XNU is not enabled"。
- `patch_series()` 要求 device.mk 有**字面** `SOC_VENDOR :=` 和 `SOC :=`（gold 已具备）。
- `XNU_COMMON_SOURCES` 在 `build/xnu.mk` 里写死了 `platform/mediatek/MT6985/...`
  若干头文件；MT6833 尚无对应 —— 待 kernel 编译到它们时报什么再定修补方式。
- 编译 flags 已含 `-Iplatform/mediatek/MT6833/include` 和
  `VM_KERNEL_LINK_ADDRESS=0xfffffe0007004000`、`PAGE_SIZE_FIXED`、`march=armv8.5a`。

### 7.2 关键硬件依据（供 MT6833 SoC 补丁使用）

| 子系统 | gold 值 |
|---|---|
| PSCI | `arm,psci-1.0`，**method = smc** |
| GIC | `arm,gic-v3`（dist 0x0C000000 / redist 0x0C040000）|
| timer | 13 MHz（`clock-frequency = 0xc65d40`）|
| UFS | `mediatek,mt8183-ufshci` @ 0x11270000 |
| PWRAP | `mediatek,mt6833-pwrap` @ 0x10026000 |
| 显示 | OVL0_2L `0x14006000`，fb `0x73c10000` 1080×2400 stride4352，**video mode**，format BGRA8888 |

### 7.3 首次 xnu-linux 内核编译结果（离线，已完成）

- 59 common 补丁 + 4 provider 补丁全部应用 OK，`firehose-build` OK。
- bsd/iokit/libkern/pexpert/osfmk 数百 `.o` **全部编译通过**（clang `arm64-apple-macos13.5`）。
- **卡在链接前**：`No rule to make target '.../osfmk/arm64/yukino_display.c'`。
- 根因：common 补丁声明 `osfmk/arm64/yukino_display.c standard`，由 **SoC 层**提供；
  MT6985 用 `XNU_SOURCE_MAP` 把 `platform/mediatek/MT6985/xnu/xnu_console.c`
  映射成它。gold 是 MT6833，尚无 SoC 层 XNU 代码。

### 7.4 里程碑 D 需要的完整 SoC/设备层 XNU 源（gold 缺，对照 corot）

| 源文件 | 映射目标 | 说明 |
|---|---|---|
| `xnu.c`（LK 侧，`PLATFORM_SOURCES`）| — | `*_xnu_resources/describe/trace_io`；早期 profile 里现为 0 |
| `xnu_console.c` | `osfmk/arm64/yukino_display.c` | **当前直接 blocker** |
| `xnu_storage.c` | `libkern/yukino/platform_xnu_storage.c` | UFS 存储桥 |
| `kernel_i2c.c` / `kernel_pmif.c` | — | PMIC/I2C（键、电源）|
| 设备层 `xnu_touch/buttons/power/wifi.c` | — | 里程碑 F |

### 7.5 关键正确性要点（决定 display 实现，不解作占位）

- gold 面板是 **video mode**：持续扫描、写内存即显示、**无需提交帧**。
- MT6985 的 `display.c` 是 DSI command-mode 管线（含 `"…video mode"` 拒绝分支），
  **不能照抄**——gold 的 `yukino_display_present` 应是真正的 no-op。
- common `kernel_console.c` 只认 XRGB/ARGB，而 gold 真机 fb 是 BGRA8888；
  字节序契约在 `kernel_framebuffer.cpp:432`（`0x42475241`→ARGB）已有约定，需在
  gold 的 ADT 描述里对齐，避免显示花屏。
- gold 的 framebuffer 由 LK 侧 `lk_device_framebuffer`（读 OVL0_2L）得到，
  不依赖 DSI 寄存器，与 MT6985 的 `display-reg` 7-bank 无关。

### 7.6 已实现：gold 第一个 SoC 层 XNU 源（display）

新建 `platform/mediatek/MT6833/xnu/`（不碰上游/MT6985）：

- `xnu_console.c` → 映射 `osfmk/arm64/yukino_display.c`
  - compatible `mediatek,mt6833-video-framebuffer`（诚实的 SoC 标识）
  - `prepare` 校验 compatible；`activate` 校验 1080×2400 / stride4352；
    `present` 是真 no-op（video-mode 持续扫描，无帧提交）
- `xnu.mk`：`XNU_PLATFORM_SOURCES +=` + `XNU_SOURCE_MAP +=`
- `platform.mk` 增加 `include .../xnu/xnu.mk`

`XNU_SOURCE_MAP` 经 `build/config.mk`（`device.mk → platform.mk → xnu.mk`）正确求值。

### 7.7 里程碑 D 达成：原生 XNU 内核已产出（离线，已验证）

产物（已固化到 `out/xiaomi-gold/candidates/1b191cb/xnu-native-first/`）：

| 文件 | 大小 | sha256 |
|---|---|---|
| `kernel` | 11,663,064 B（Mach-O arm64, NOUNDEFS\|PIE）| `a7945ee0…` |
| `payload.bin`（YUKXNU01 v1）| 11,663,182 B | `3c696b4e…` |

- 未定义符号 **0**；59 个 common 补丁全部应用；bootstrap 源 93 个
- 加载检查：10 段，virtual_base `0xfffffe0006000000`，entry `0xfffffe00073ab488`
- 构建步骤全 OK：`xnu-exporthdrs / firehose-build / xnu-kernel / check-xnu-build / pack-xnu`
- 诚实标记：`hardware_boot_verified=false`、`ios_boot_verified=false`、`device_tested=false`

### 7.8 LK 侧 bootstrap 实现（为真机进入 XNU 准备，全部来自 gold 自身依据）

| 新增文件 | 作用 | 依据 |
|---|---|---|
| `MT6833/memory/emi.c` | EMI v2 容量解码（真实 DRAM 字节数）| DTS `emicen@10219000` / `emichn@10235000` |
| `MT6833/entropy/entropy.c` | MediaTek SiP 安全 RNG 配置 | DTS `hwrng { arm,sec-rng; methods="smc"; method-fid=[02 6a]; quality=[03 84] }` |
| `MT6833/xnu/xnu.c` | `mt6833_xnu_resources` + `mt6833_xnu_describe`（ADT）| GIC `0x0C000000/0x40000`、`0x0C040000/0x200000`；UFS `0x11270000/0x2300`；keypad `0x10010000` |
| `MT6833/include/platform/xnu.h` | 上述接口声明 | — |
| `early.c`（修改）| `hardware_layout` 用 EMI v2；profile 接 resources/describe | — |
| `display/framebuffer.c`（修改）| 补 `lk_device_framebuffer_present/handoff` | video-mode 面板无需提交帧 |

**启动策略（首启最稳妥）**：`single_cpu = 1` + payload 命令行为 `cpus=1`
（`prepare.c` 明确要求：设置 `single_cpu` 时 payload 必须恰好带 `cpus=1`）。
SMP/PSCI 8 核留到首启成功之后再做。

**关键设计决策 — 显示格式**：本代码库 `LK_PIXEL_ARGB8888` 打包为 `0xAARRGGBB`，
小端内存序是 **B,G,R,A**，正好等于 MTK 32 位图层的真实内存序；而
`LK_PIXEL_BGRA8888` 是 **A,R,G,B**。同时 XNU 的 native vc 只接受
XRGB/ARGB。因此 ADT 中的 `format` 发布 **ARGB8888**（字节序正确且被 vc 接受）。
若真机显示颜色异常，说明该判断需要在设备上复核。

### 7.9 距离“可刷入”还差什么

1. `--target xnu-ufs-payload`（device.mk 改动会改变内核构建指纹，触发一次全量重建）
2. `--target boot-v4 --diagnostic ramoops-display --xnu-bootstrap --xnu-bundle <payload>`
3. fastboot 刷 `boot_a` → 观察屏幕早期 trace / 恢复后读 pstore
