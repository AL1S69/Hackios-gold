# gold（Redmi Note 13 5G / MT6833）驱动对照 · 官方 Android 内核 vs HakiOS

本文件为后续修复 **WiFi / GPU / 触摸 / 显示** 等高风险组件做准备，把两侧的
代码位置、关键参数、缺口逐项列出，便于直接定位与移植。

## 0. 两端源码

| 侧 | 仓库 | 位置 |
| --- | --- | --- |
| Android（厂商） | `MiCode/Xiaomi_Kernel_OpenSource`，分支 **`gold-s-oss`** | `~/hakios/miui-kernel`（1.1 GB，已 sparse 检出） |
| HakiOS（Apple XNU 移植） | `oosexgang/hakios-xnu-kernel` @ `a962798…`（`mtk` 分支） | `~/hakios/original-mtk-20F66` |

> 两者不是同一套框架：Android 侧是 Linux 6.x 的 DRM/media/input 子系统，
> HakiOS 侧是 XNU 的 `bsd/dev/*` 裸寄存器驱动（`kernel/overlay/bsd/dev/`，被
> `kernel/redwood.patch` 打进内核树）。所以"对照"指的是**硬件参数与寄存器序列**，
> 不是移植 Linux 驱动代码本身。

---

## 1. 触摸（Touch）—— 最高优先级，没有它整机就是一张图

### 官方侧

| 项 | 值 |
| --- | --- |
| 芯片 | **FocalTech FT3683G**（主）、Goodix GT9916R（备选） |
| 驱动 | `drivers/input/touchscreen/FT3683G/focaltech_spi_v2.c` |
| 总线 | **SPI**（不是 I2C！） |
| 备选路径 | `drivers/input/touchscreen/GT9916R/goodix_ts_core.c`、`GT9896S/goodix_ts_spi.c` |

设备树里触摸挂在 **`/spi4@11018000`** 下（`goodix-touch@0` / `focaltech@0` 两个兼容节点都在），
这一点在之前的设备树导出里已经确认。

### HakiOS 侧

| 项 | 值 |
| --- | --- |
| 现有驱动 | `touch-td4160`（Infinix Hot 20 的芯片）——**不适配 gold** |
| 接口 | `hakios_touch_post(type, finger, x, y)`，注册 `/dev/hakios-touch` |
| SPI 支持 | `kernel/overlay/bsd/dev/mtkspi.h`（QUP SPI 控制器）已存在 |
| 板级配置 | `board.toml` 的 `touch { }`（serial-engine / clocks / pins / interrupt / reset） |

### 缺口

1. gold 用 **SPI** 触摸，`soc/mt6833.toml` 里还没有 SPI4 控制器条目（只有 `spi2`）。
2. FT3683G 需要**加载固件**（FT 系芯片多数带 flash 可直接跑；需先读 `focaltech_spi_v2.c` 确认）。
3. 需要从设备树读出：`interrupt-gpios`、`reset-gpios`、SPI 时钟、面板坐标范围。

### 下一步动作

- [ ] 从 `focaltech_spi_v2.c` 提取寄存器序列与固件加载流程
- [ ] 设备树补 `spi4` 条目到 `soc/mt6833.toml`
- [ ] 写 `kernel/overlay/bsd/dev/mtk_touch_ft3683g.c`，实现 `hakios_touch_post`

---

## 2. 显示（Display / DSI）—— 已确认部分参数

### 官方侧：面板 `panel-n17-36-02-0a-dsc-vdo`

文件：`drivers/gpu/drm/panel/panel-n17-36-02-0a-dsc-vdo.c`（2234 行）

| 参数 | 值 | 行号 |
| --- | --- | --- |
| 分辨率 | **1080 × 2400** | 66–67 |
| 物理尺寸 | 69552 × 154960（µm） | 69–70 |
| 面板名 | `dsi_n17_36_02_0a_dsc_vdo` | 193 |
| **DSC** | `DSC_ENABLE 0` ← **实际未启用** | 120 |
| DSC 版本 | 17（若启用） | 121 |
| slice | 540×20, chunk 540 | 132–134 |
| bpp | 128 | 129 |
| 最大亮度 | `MAX_BRIGHTNESS_CLONE 16383` | 54 |
| **DSI 模式** | `MIPI_DSI_MODE_VIDEO \| VIDEO_SYNC_PULSE` | 2104 |
| 备用 flags | `VIDEO_BURST \| LPM \| EOT_PACKET \| CLOCK_NON_CONTINUOUS` | 1355–1358 |
| 像素格式 | `MIPI_DSI_FMT_RGB888` | 2102 |
| 命令模式 | `MIPI_DSI_MODE_LPM` | 1351 |

**重要更正**：虽然文件名带 `dsc`，但驱动里 `DSC_ENABLE` 是 **0**，实际走的是
**未压缩 video 模式**（1080×2400 RGB888）。这与之前从 `/sys/module/ramoops` 和 DRM 读到的
`1080x2400` 一致。

### HakiOS 侧

| 项 | 值 |
| --- | --- |
| 驱动 | `kernel/overlay/bsd/dev/redwood_display.c`（referred as `display-ovl-flip`） |
| 板级帧缓冲 | `board.toml` `[display]`: `fb_base 0x73c10000`, `pitch 4352`, 1080×2400 |
| OVL 寄存器 | `soc/mt6833.toml`: `disp_ovl0 = 0x14005000`, `mmsys = 0x14000000` |
| 已实测 | fbdiag 能画彩条（`fb_base` 正确），但 `OVL0 L0_ADDR=0` → **OVL 寄存器偏移与 MT6768 不同** |

### 缺口

1. **OVL 寄存器布局**：gold 的 `disp_ovl0` 在 `0x14005000`（MT6768 是 `0x1400b000`），
   `L0_ADDR` 等字段偏移需从 `mediatek_v2/mtk_disp_ovl*.c` 重新读出。
2. **DSI 时序**：从面板驱动 1351–1358 行及 `mode` 结构体提取 porch 参数。
3. 亮度：`MAX_BRIGHTNESS_CLONE 16383`，面板走 DCS 0x51 还是 MI 私有命令需确认。

### 下一步动作

- [ ] 从 `mtk_disp_ovl` 系列读出 gold 的 OVL 寄存器偏移
- [ ] 提取 panel `mode` 结构体的 h/v porch、clock
- [ ] 修正 `kernel/overlay/bsd/dev/redwood_display.c` 的 OVL 偏移

---

## 3. GPU（Mali）

### 官方侧（已查到确切的寄存器基址）

文件：`drivers/gpu/mediatek/gpufreq/v2/gpufreq_mt6833.c`（MT6833 **专用** GPU 平台代码）

| 资源名（设备树） | 含义 | 地址 | 依据 |
| --- | --- | --- | --- |
| `mediatek,mali` | Mali 主体 | **0x13000000** | 第 1709–1710 行注释 `/* 0x13000000 */` |
| `mfg_top_config` | **mfgcfg**（GPU 时钟门控 / 电源） | **0x13FBF000** | 由 `MFG_TIMESTAMP 0x13FBF130`、`MFG_QCHANNEL_CON 0x13FBF0B4`、`MFG_ASYNC_CON 0x13FBF020` 反推 |
| `mfg_pll` | MFG PLL 控制 | apmixed 内 `MFGPLL_CON1` | 第 1768 行 |
| `mfg_rpc` | RPC 时钟门控 | 见 `CLK_MUX_OFS` | 第 1717–1738 行 |

**`mfgcfg` 缺失问题已解决**：`mfgcfg = 0x13FBF000` 这个地址来自官方驱动里
逐条写明的寄存器注释（`0x13FBF130`、`0x13FBF0B4`、`0x13FBF020`、`0x13FBF170/178`、`0x13FBF024`、
`0x13FBF0B0`、`0x13FBFF60`），不是猜测。

关键初始化序列（`__gpufreq_clock_en` 附近）：

| 寄存器 | 偏移 | 值 | 含义 |
| --- | --- | --- | --- |
| MFG_TIMESTAMP | 0x130 | 0x00000003 | 使能 timestamp |
| MFG_QCHANNEL_CON | 0xB4 | 0x00000001 | 时钟门控使能 |
| MFG_DEBUG_SEL | 0x170 | 0x00000003 | 调试选择 |
| MFG_ASYNC_CON | 0x020 | bit22–25 | MEM0/1 MST/SLV CG 使能 |
| MFG_GLOBAL_CON | 0x0B0 | 清 bit8/9/19 | 关闭 free run |
| MFG_ASYNC_CON_1 | 0x024 | bit0 | FAXI_CK_SOC_IN 使能 |
| MFG_I2M_PROTECTOR | 0xF60 | bit0 | GPM 使能 |

电源域：**MFG0–MFG3** 四个 power domain（`__gpufreq_mfg0_control` … `mfg3_control`），
通过 SPM 的 `PWR_STATUS` / `PWR_STATUS_2ND` 确认上电。

### HakiOS 侧

| 项 | 值 |
| --- | --- |
| 功能名 | `gpu-mali-g52`（`kernel/overlay/bsd/dev/redwood_mali.c`） |
| 板级键 | `gpu { }`（chip-id、firmware、gmem-kb、speeds 等） |
| SoC 键 | `soc/mt6833.toml` 的 `mali = 0x13000000` ✅ 与官方一致 |
| **待补** | `mfgcfg = 0x13FBF000` |

### 缺口

1. ~~`mfgcfg` 地址未知~~ → **已确定并写入 `soc/mt6833.toml`：`mfgcfg = 0x13fbf000`**，
   `tools/boards.py status gold` 现已显示 **`gpu-mali-g52 can be listed (mali=1)`**。
2. G57 与 G52 的 GMU/电源序列不同；gold 是 **4 个 MFG 电源域**，需按上面序列实现。
3. 需要 gold 自己的 GPU 固件（`a6xx_zap.*`、`a6xx_sqe.fw`、`a6xx_gmu.bin`，
   从手机 `/vendor/firmware` 提取，**不可上传仓库**）。

---

## 4. Wi-Fi（CONNSYS）

### 官方侧

| 项 | 值 |
| --- | --- |
| 目录 | `drivers/misc/mediatek/connectivity/` |
| 子模块 | `common/`（WMT、电源、BT 共享）、`power_throttling/` |
| 适配层 | `wmt_build_in_adapter.c`、`connectivity_build_in_adapter.c` |

### HakiOS 侧

| 项 | 值 |
| --- | --- |
| 功能名 | `connsys-mt6631`（`redwood_connsys.c`） |
| SoC 键 | `conn = 0x18000000`、`conn_mcu = 0x18002000`、`conn_hif_on = 0x18007000`、`conn_top_misc_off = 0x180b1000` |
| **缺** | `conn_wbg`、`conn_misc_on`（设备树里没有，需从厂商驱动读） |
| 板级键 | `[connsys] emi/wifi_dma` 内存区间 |

### 缺口

1. `conn_wbg` / `conn_misc_on` 地址未知（`boards.py status` 明确指出）。
2. WMT 协议版本：gold 用的是较新的 CONNSYS，`mtkconnsys.h` 里的序列需与 `connectivity/common` 对齐。
3. 需要手机自己的 WLAN 固件（`wpss.*`、`bdwlan*`）——**从设备提取，不入库**。

---

## 5. 电源 / PMIC

### 官方侧

`drivers/misc/mediatek/` 下有 `pmic/`、`spmi/`；PMIC 型号需从设备树 `pwrap` 节点确认。

### HakiOS 侧

| 项 | 值 |
| --- | --- |
| SoC 键 | `pwrap = 0x10026000`（MT6768 是 `0x1000d000`，**不同**） |
| 相关功能 | `buttons-pmic`、`battery-mt6358` |

### 缺口

PMIC 型号未确认。若是 MT6359（MT6833 常见），`battery-mt6358` 的寄存器表需要改。

> 从设备树看，`mt6359p-rtc` 出现在 `/proc/iomem` 里（早前采集），提示 PMIC 很可能是 **MT6359P**。

---

## 6. 优先级建议

| 顺序 | 组件 | 理由 | 预估 |
| --- | --- | --- | --- |
| 1 | **显示 OVL 偏移** | 没有显示就看不到任何东西，且已有数据可算 | 1–2 天 |
| 2 | **触摸 FT3683G** | 没有输入，系统无法交互 | 3–5 天 |
| 3 | **UFS 读取** | `rd=md0` 可暂缓，但长期必须 | 1 周 |
| 4 | GPU (Mali-G57) | Metal 依赖它，但可先用 CPU 绘制 | 1–2 周 |
| 5 | Wi-Fi | 需要固件 + WMT 协议对齐 | 2 周 |
| 6 | PMIC / 电池 | 影响长时间运行 | 1 周 |

## 7. 设备侧需要提取的文件（不涉密但需从机器取）

| 用途 | 来源 |
| --- | --- |
| GPU 固件 | `/vendor/firmware/a6xx*`（zap、sqe、gmu） |
| Wi-Fi 固件 | `/vendor/firmware/wpss.*`、`bdwlan*` |
| 触摸固件（若需要） | `/vendor/firmware/` 下 FT3683G 相关 bin |
| 面板初始化序列 | 已在 `panel-n17-36-02-0a-dsc-vdo.c`（无需从设备取） |
