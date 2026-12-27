# TRACK-A 报告：xaga(MT6895) → gold(MT6833) A 路适配盘点、映射与 loader 复用判断

- 报告日期：2026-12-12
- 工作副本：`/home/builder/hakios/gold-hakios`（由 `cp -a /home/builder/hakios/ref/SLNeko-XNU` 建立；本报告所有相对路径均相对该目录）
- 约束执行情况：**未接触真机、未刷机、未执行 adb/fastboot/USB 操作**；`/home/builder/hakios/ref/SLNeko-XNU` 与 `/home/builder/hakios/YukinoXNU` 只读，未修改。工作副本内唯一"改动"是离线编译/打包验证产生的 `mtkloader/*.o`、`mtkloader/*.bin`。
- 本报告证据分级：**A=本机实测/已核对的源码或 DTB；B=参考项目文档结论；C=未知，需测量或取源码（一律不猜）**。

---

## 结论摘要

1. **参考项目里 xaga/MT6895 的硬编码点集中在 3 处**：`mtkloader/`（调试输出与内存/核心/boot 参数）、`bootchain/`（打包格式与 xaga 产物 hash）、`xnu/files/bsd/dev/`（UFS、按键、触摸等板级驱动）；`xnu/redwood.patch` 本身几乎不含板级地址，板级值都在 `xnu/files/*` 新文件里。共盘点 33 类点位（见第一节）。
2. **gold 侧大部分点位有硬依据**：UFS `0x11270000`/窗口 `0x2300`/irq `0x69`、GIC、13 MHz 计时器、DRAM `0x40000000+6 GiB`、PWRAP `0x10026000`、KP `0x10010000`、UART `0x11002000`、TOPRGU `0x10007000`、framebuffer `0x73c10000`(pitch 4352, 1080×2400) 等均由 `gold-fdt.dts` / 本机先前实测确认；本机 `xnu-kernel-mtk-helio-main` 树里还已有**按真机测得的 gold 板级包**（`devices/gold/board.toml`、`hardware.toml`、`build/boards/gold/hakios_platform.h`），可直接作为映射依据。
3. **gold mtkloader 不能直接承担 A 路**：它和参考 loader 是同一份 HakiOS 源码（`start.S`/`mtkdbg.h` 逐字节相同；`mtkloader.c` 仅差 109 行：参考多了 8 核支持与 packfs 命名，gold 版多了 CAM_PROBE），存储路径是 **eMMC `msdc_read` + `xnusys` 分区**；gold 是纯 UFS 且没有 `xnusys`/`iosroot`/`iosdata`。它"能在 gold 上跑起来并打印日志"是真的，但**不具备 A 路需要的 UFS 读/大镜像加载能力**。
4. **缺口比预想小**：gold 上 UFS 探针已实测通过（`HCE=1`、`DP=1`、`UTRLRSR=1`、`UTRLBA=0x48489400`、`DME_GET result 0x0`），说明 **LK 已把链路和队列建好，loader 只需构造 SCSI READ(10) 继承使用**；本机 `xnu-kernel-mtk-helio-main/loader/{ufs.h,ufs_probe.h,ufs_test.h}` 已有针对 `0x11270000` 的 READ(10) 实现骨架。A 路 loader = 现有 gold mtkloader 底座 + 移植 UFS 读路径 + gold 板级输出/内存参数。
5. **离线链路已全部跑通**：`pack_xaga.py`/`mkapfs.py`/`extract_parts.py` 语法与 `--help` OK；`mtkloader/build.sh` 与 `build-8core.sh` 用 clang 21.1.8 + ld.lld 21.1.8 编译成功（不依赖 zig）；**用 gold 自己的 boot_a + gold mtkloader 喂给 `pack_xaga.py` 成功产出 18,235,392 B 的 boot v4 镜像（<64 MiB）**；`mkapfs.py` 能生成 APFS 容器。
6. **关键未知项**（必须测量/取源码，报告不猜）：gold GPT 表头所在 **LUN**（xaga 是 LUN 2，gold 未测）、gold 分区表名与数量、OVL0_2L(`0x14006000`) 的寄存器偏移与 DISP mutex、LK 对 boot 镜像的 **gunzip 解压上限**（本机文档一处写 ~15 MiB，与另一处 55 MB 镜像记录冲突，需实测）、gold 内核侧 EPSS/RSC/Mali/USB 等地址。

---

## 一、xaga/MT6895 专有点清单

> 类别：**SoC 级**＝同一颗 SoC/IP 的地址或能力，MT6833 可能相同、需逐条核对；**板级**＝这棵 xaga 专有，gold 必须替换。
> 行号均为 `gold-hakios` 工作副本内行号；`.bin` 为二进制，用 `strings` 取证。

### A. loader 侧（`mtkloader/`）

| # | 位置 | xaga/源树值 | 类别 | 备注 |
|---|---|---|---|---|
| 1 | `mtkloader/mtkdbg.h:21-27` | ramoops console `0x4d09f000`/`0x40000`；pmsg `0x4d0e0000`/`0x10000` | 板级 | 注释头明说这是 **X6826B(MT6768)** 的值；xaga 也沿用了它，gold 完全不同 |
| 2 | `mtkloader/mtkdbg.h:29-36` | TOPRGU `0x10007000`，MODE/RESTART/SWRST key | SoC 级 | gold DTS `watchdog@10007000` 一致 |
| 3 | `mtkloader/mtkdbg.h:39-43` | LK FB `0x787b0000`/`0x1050000`，pitch `2944`，面板 `720×1640` | 板级 | X6826B 面板尺寸；xaga/gold 是 1080×2400 |
| 4 | `mtkloader/mtkdbg.h:45-46` | DISP_MUTEX_EN/RUN `0x14001020/0x14001024` | SoC 级 | 基址 0x14001000 在 gold 也成立，具体层/通道待核 |
| 5 | `mtkloader/mtkdbg.h:48-52` | OVL0_BASE `0x1400b000`，OVL_SRC_CON/L0_CON/L0_PITCH/L0_ADDR 偏移 | SoC/板级 | ×xaga 与 gold 的 OVL 实例/基址都不同（见映射表） |
| 6 | `mtkloader/mtkloader.c:32-43` | XNU_PHYS_BASE `0xc0000000`、XNU_MEM_SIZE `0xfe000000`（"到 dramc-rk1 0x1bffff000"）、SYSTEM_PA=base+`0x08000000`、KERNEL_VIRT_BASE `0xfffffff004000000` | 内存布局（板级） | MT6768 内存图；gold 的 XNU 落点实测在 `0x100000000` |
| 7 | `mtkloader/mtkloader.c:36,598` | SYSTEM_PART `"xnusys"` | 板级 | HakiOS 把 userdata 尾部划出的分区；gold 无此分区 |
| 8 | `mtkloader/mtkloader.c:65-73,81` | `XNU_CORES` 默认 4；`core_order[8]={0,7,6,1,2,3,4,5}`；WATCH_CORE | SoC 级 | MT6768 4×A55+4×A75；gold 是 6×A55+2×A76（大核 6/7） |
| 9 | `mtkloader/mtkloader.c:119-143` | `XNU_EXTRA_ARGS "cpus=1"`；`rd=md0 emmc_root=1`；watchdog/return_after 默认 | 方案级 | gold 无 eMMC，`emmc_root=1` 不可用 |
| 10 | `mtkloader/mtkloader.c:146-153` | CHAIN_OFFSET `0x40000`、KERNEL_PA `0x40080000`、CHAIN_STUB_PA `0x4a000000`、MARKER_PA `0x80000000` | SoC/板级 | 与 gold 板级包一致（见映射表），可保留 |
| 11 | `mtkloader/mtkloader.c:337` | MT6768_UART_BASE `0x11002000` | SoC 级 | gold DTS `serial@11002000` 一致 |
| 12 | `mtkloader/mtkloader.c:812-813` | PANIC_LOG `0x80100000`/`0x80000` | 板级 | gold 板级包同值 |
| 13 | `mtkloader/mtkloader.c:1606-1607` | GICD `0x0c000000`、GICR_SGI `0x0c040000+0x10000` | SoC 级 | gold GIC 一致 |
| 14 | `mtkloader/mtkloader.c:1980` | TOUCH_STAGE `0x50000000` | 板级 | gold 板级包 `scratch=0x50000000` 同值 |
| 15 | `mtkloader/mtkloader.c:2105-2107` | APMIXED `0x1000c000`、ARMPLL_CON1 `0x20c`、BIG_MHZ `1176` | SoC 级 | MT6768 频点；gold A76 最高 2.2 GHz，PLL 偏移未知 |
| 16 | `mtkloader/msdc.h:17-18` | MSDC0 `0x11230000`、MSDC1 `0x11240000`（eMMC/SD） | SoC 级 | gold DTS 有 msdc 节点但存储是 UFS，不能作为系统根路径 |
| 17 | `mtkloader/mtkspi.h:15` | SPI2 `0x11012000`（xaga 触摸总线） | SoC 级 | gold 触摸在 **SPI4 `0x11018000`** |
| 18 | `mtkloader/mtkpwrap.h:16` | PWRAP `0x1000d000`（WACS2 0xc20…） | SoC 级 | **gold PWRAP 是 `0x10026000`**，且按键走 TOPSTATUS 而不是 WACS2 |
| 19 | `mtkloader/mtkmali.h:83` | MALI_BASE `0x13040000` | SoC 级 | xaga/MT6895 GPU 视图；gold 是 Mali-G57，`0x13000000`/MFGCFG `0x13fbf000` |
| 20 | `mtkloader/build-8core.sh:10-17` | xaga 8 核编译开关与 boot args：`cpus=8 fbwidth=1080 fbheight=2460 touchscreen=3 root_apfs=ufs_iosroot flash_launchd=ios ufs=2 ufs_native=1 ufs_shared_pa=0x60000000` | 板级 | 这些是 **xaga 用户态/内核侧**约定；gold 无 iosroot、无 ufs page 约定 |
| 21 | `mtkloader/mtkloader-h53.bin` | 262144 B 二进制；strings 含 `Darwin/XNU on XAGA (MT6895)`、`ufs block: iosroot/iosdata/page`、`ufs service on cpu` | 板级（二进制） | **public 源码不含这段 UFS page 实现**（`README-8CORE.md:36-48` 明确说明）；这是 xaga loader 与公开源码的关键差 |

### B. 打包侧（`bootchain/`）

| # | 位置 | xaga 值 | 类别 | 备注 |
|---|---|---|---|---|
| 22 | `bootchain/pack_xaga.py:24-28` | PAGE `4096`、PARTITION_SIZE `64<<20`、CHAIN_OFFSET `0x40000`、`ARM\x64`/`XNUP` magic | 格式 | **与 gold boot_a=64 MiB、Android v4 兼容**（见第四节实测） |
| 23 | `bootchain/pack_xaga.py:43-56,83-93` | Android boot v4 / header 1584、kernel 可 gzip、fallback 必须是 arm64 Image | 格式 | gold boot_a 同样是 v4/1584，可复用 |
| 24 | `bootchain/pack_xaga.py:109-123` | prefix = loader(≤0x40000) + Android Image，res2@0x28=Image 长度、res3@0x30=payload 偏移 | 格式/SoC | 与 `mtkloader.c:457,980` 的解析偏移一致，自洽 |
| 25 | `bootchain/README.md:1-30,84-89` | xaga H14 base / H53/H71 镜像名与 SHA、xaga Android backup hash | 板级产物 | gold 不能复用这些 hash；需用 gold 自己的 boot_a |
| 26 | `bootchain/manifests/{h53,h71}.json` | `iosroot`/`iosdata`、`H71 canonical init`、loader hash | 板级 | 记录的是 xaga 分区与镜像，gold 无对应分区 |

### C. 内核/板级驱动（`xnu/files/bsd/dev/`）

| # | 位置 | xaga 值 | 类别 | 备注 |
|---|---|---|---|---|
| 27 | `redwood_ufshc.c:76-77` | `UFSHC_PHYS 0x112b0000`、SIZE `0x3000` | SoC 级 | 与 gold `0x11270000`/`0x2300` 同 IP 不同基址 |
| 28 | `redwood_ufshc.c:105` | `IS_FATAL = UE|DFES|UTPES|HCFES|SBFES = 0x31804` | SoC 级（同 IP） | 参考结论：**不是 MT6985 的 0x70884**；gold 同 IP 沿用 |
| 29 | `redwood_ufshc.c:1474` | 8 核 loader 的 UTRD 指向 `0x60101000`；`ufs_shared_pa` 区域 | 板级/方案 | loader↔kernel 的继承态契约，gold 需重新定义 |
| 30 | `redwood_ufs.c:1582-1589` | `ml_io_map_unmappable(0x112b0000,0x3000)`、`hc_pa=0x112b0000`、`area_pa=0x60200000` | SoC/板级 | gold 改 `0x11270000`，area 需重选（gold 内存图不同） |
| 31 | `redwood_ufs.c:78-80` | `UFS_WRITE_FIRST=2042368`、`UFS_DARWIN_FIRST=25374720`、`UFS_DARWIN_BLOCKS=5242875` | 板级 | darwin 分区在 xaga 上不存在（xaga 用 iosdata），gold 两者都没有 |
| 32 | `redwood_ufs.c:1094-1121` | `ufs_entry("iosdata")`；`/dev/rufs_iosdata` 原生写 | 板级 | xaga 专有分区名 |
| 33 | `redwood_ufs.c:959` | `ufs_check` 分区名表：`bluetooth/abl/aop/xbl/...` | 板级 | gold GPT 名/数量需实测（xaga 89 分区，gold 未知） |

### D. 其他板级驱动（同目录，A 路首启真正需要的只有显示/存储/按键，其余可延后）

| # | 位置 | xaga 值 | 类别 | 备注 |
|---|---|---|---|---|
| 34 | `redwood_emmc.c:38-40` | MSDC0 `0x11230000`、`"xnusys"`、`EMMC_MAX_BLOCKS 256` | SoC/板级 | gold 无 eMMC 根路径 |
| 35 | `redwood_mtkkeys.c:26-35,103,200` | KPD `0x10010000`；**PWRAP `0x1000d000`**、WACS2 `0xc20`；APMIXED `0x1000c000`；TOPCKGEN `0x10000000` | SoC/板级 | gold：KPD 同址，但 **PWRAP 0x10026000 + TOPSTATUS** |
| 36 | `redwood_nvt.c:195-198,337` | Novatek NT36672E、`1125` px、NVT 固件地址表 | 板级 | gold 是 **FocalTech FT3683G**，整驱动换 |
| 37 | `redwood.nvt_fw.h` / `redwood_focaltech_fw.h` | 两份触摸固件 | 板级 | gold 用 `focaltech_ts_fw_CSOT.bin`（`drivers/FIXES-2026-12-06.md:108`） |
| 38 | `xaga_usb.c:141` | `USB_GIC_INTID 160`（"MT6895 DTS GIC_SPI 128 + 32"） | SoC 级 | gold USB 控制器/中断号未取 |
| 39 | `redwood_cpufreq.c:57,309,381` | EPSS `0x18591000`、CMD_DB `0x80860000`、RSC `0x18220000` | SoC 级 | MT6895 专有；gold MT6833 对应地址未知 |
| 40 | `redwood_mali.c:42-46` | TOPCKGEN/INFRACFG/SPM/MFGCFG `0x13000000`/MALI `0x13040000` | SoC 级 | xaga MT6895 视图；gold GPU 不同 |
| 41 | `redwood_backlight.c:29-36,366` | GPIO `0x10005000`、RT4831 `0x11`、AFE `0x1e100000` | 板级 | gold 背光/偏压走 i2c7 `0x11f00000` 的 `i2c_lcd_bias@73`（`gold-fdt.dts:5822`） |
| 42 | `redwood_xaga_battery.c:27-39` | GPIO 0x10005000、I2C 33/34、MT6375 充电寄存器 | 板级 | gold 是 **MT6360 i2c5 `0x11e01000`/addr 0x34** + sc8551x/ln8000 |
| 43 | `redwood_connsys.c:1049,1391-1392`；`redwood_mtkwifi.c:483` | `soc1_0_*` CONNSYS 固件名 | 板级 | gold 是 `soc2_2` 代（`devices/gold/hardware.toml:56-62`） |
| 44 | `redwood_haptic.c:566`；`redwood_sound.c:1380` | `aw8697_haptic.bin`；`aw882xx_acf.bin` | 板级 | xaga 振动/功放；gold 器件不同，非首启必需 |
| 45 | `redwood.goodix.c` / `redwood_input.c:13,235-240` | Goodix GT9916R 备用触摸；输入汇聚点 | 板级 | gold 有 GT9916R 模块但主动退出（`hardware.toml:39`） |

### E. 用户态与工具

| # | 位置 | xaga 值 | 类别 | 备注 |
|---|---|---|---|---|
| 46 | `userland/build.sh:5-8` | `root.apfs`（小镜像）→ `/dev/md1` → 挂 `/redwood` | 方案 | xaga 约定，gold 可沿用但需确认内核 md 编号 |
| 47 | `userland/build.sh:44-48` | `system.apfs`（根，`/dev/md0`，约 2.5 GB） | 方案/板级 | 关键：boot_a 装不下，xaga 靠 UFS 上的 iosroot；gold 必须另找存储路径 |
| 48 | `userland/build.sh:265-267` | `XAGA_HAPTIC_BRIDGE`/`XAGA_HAPTIC_FRAME_BRIDGE` 编译开关 | 板级 | xaga 振动桥，gold 不需要 |
| 49 | `userland/rc.launchd.*`、`inject*.c` | `/redwood/{bin,lib,share}` 路径约定；`/dev/redwood-*` 设备名 | 命名（可移植） | 纯命名，不涉及硬件值，gold 可保留 |
| 50 | `tools/apfs/mkapfs.py` | `NAME=DIR` 通用 APFS 构建器 | 工具（无板级值） | gold 可直接复用（已实测，见第四节） |
| 51 | `xnu/redwood.patch:73,88,3527-3534` | 新增 `bsd/dev/xaga_usb.c`、`redwood_xaga_battery.c`，控制台 hook 到 `xaga_usb_console_write` | 板级 | patch 主体是通用 XNU 适配；板级值都在 `xnu/files/*`，patch 内几乎没有地址 |

---

## 二、映射到 gold 的真实值

> 依据优先级：**A** = `gold-fdt.dts`（本机 DTB 反编译）、本机先前真机实测记录；**B** = 参考项目文档结论；**C** = 未知。

### 2.1 存储 / UFS（A 路成败关键）

| 点位 | xaga 值 | **gold 值** | 依据 | 状态 |
|---|---|---|---|---|
| UFS 控制器基址 | `0x112b0000` | **`0x11270000`** | `gold-fdt.dts:3693` `reg = <0 0x11270000 0 0x2300>` | A |
| 窗口大小 | `0x3000` | **`0x2300`** | 同上 | A |
| 中断 | — | **irq `0x69`（GIC SPI 105）** | `gold-fdt.dts:3694` | A |
| IP / compatible | mt8183-ufshci | **同** `mediatek,mt8183-ufshci` | `gold-fdt.dts:3692` | A |
| 致命中断掩码 | `0x31804` | **同 `0x31804`**（同 IP；不是 0x70884） | `redwood_ufshc.c:105` + 参考结论 | A/B |
| MPHY 控制 / refclk | — | **`+0x2200` / `+0x144`**（窗口内） | 事实表 + `UFS-DRIVER.md:9-10` | A |
| 时钟/复位 | — | **ufs/unipro/mp/crypto 四组 + hci/unipro/crypto 复位** | 事实表；`XNU-PORT-PLAN.md:35` | A |
| 继承态（真机实测） | — | **HCE=1、DP=1、UTRLRSR=1、UTRLBA=0x48489400、HCS=0x10f、DME_GET result 0x0、bRefClkFreq=0xa2** | `drivers/FIXES-2026-12-06.md:11-17`、`HANDOFF.md:70` | A |
| GPT 表头 LUN | **LUN 2**（xaga，89 分区） | **未知**（gold 有 6 个 LUN；`ufs.h` 里"lun 0 是主 LUN"只是未验证假设） | 事实表"同款 IP"但 LUN 布局是板级 | C |
| 分区名/数量 | iosroot、iosdata 等 89 个 | **未知**；已知只有 boot_a/boot_b(各64MiB)、userdata，无 init_boot/iosroot/iosdata | 事实表 | C（数量/名） |
| 逻辑块 | — | 4096 B（128 GB Micron MT128GAXAU2U227X，6 LUN） | `hardware.toml:41-48` | A |
| loader 侧读路径 | eMMC `msdc_read` | **UFS READ(10) 经 LK 继承队列**（helio-main `loader/ufs.h` 已实现，未真机验证） | `xnu-kernel-mtk-helio-main/loader/ufs.h:26-30,149-200` | A（代码）/C（实测） |
| 系统镜像载体 | `xnusys` 分区（eMMC 上 2.5 GB） | **需在 gold 上重建**：carve 分区或找 raw extent；且 loader 读入 DRAM 与 6 GiB 内存图冲突（见 3.3） | 事实表 + 内存图 | C（方案待定） |

### 2.2 内存 / CPU / 中断

| 点位 | xaga 源树值 | **gold 值** | 依据 | 状态 |
|---|---|---|---|---|
| XNU 物理基址 | `0xc0000000` | **`0x100000000`**（4 GiB 以上；低 2 GiB 内 System RAM 只有 `0x48e00000-0x72bfffff`） | `xnu-kernel-mtk-helio-main/devices/gold/board.toml:18`（注释"本机 /proc/iomem 读出"） | A |
| XNU 内存大小 | `0xfe000000` | **`0xbff00000`** | `board.toml:19` | A |
| kernel load | `0x40080000` | **`0x40080000`** | `board.toml:16`（/proc/iomem "Kernel code 40080000-…"） | A |
| chain stub | `0x4a000000` | **`0x4a000000`** | `board.toml:17` | A |
| marker | `0x80000000` | **`0x80000000`**（已验证可存活 warm reset） | `board.toml:20` | A |
| panic log | `0x80100000`/`0x80000` | **同** | `board.toml:21-22` | A |
| scratch/test buffer | `0x50000000` / — | **`0x50000000` / `0xa0000000`** | `board.toml:23-24` | A |
| DRAM | MT6768 图 | **`0x40000000` 起 6 GiB**（`reg = <0 0x40000000 1 0x80000000>`） | `gold-fdt.dts:751-757` | A |
| 保留内存 | — | framebuffer `0x73c10000+0x1df0000`、pstore `0x48090000+0xe0000`、tee/sspm/md 等 | `gold-fdt.dts:760-900` | A |
| CPU 核数/顺序 | 8×A55/A75（MT6768） | **8 核 = 6×A55 + 2×A76（core 6/7），`core_order={0,6,7,1,2,3,4,5}`** | `gold-fdt.dts:491-585`、`hakios_platform.h:23,70` | A |
| PSCI | v1.0 smc | **同（`compatible="arm,psci-1.0"`，method=smc）** | `gold-fdt.dts:700`、`hakios_platform.h:25` | A |
| GIC | `0x0c000000`/`0x40000`，GICR `0x0c040000`/`0x200000` | **同** | `gold-fdt.dts:1064-1071`、事实表 | A |
| 计时器 | 13 MHz | **13 MHz（`clock-frequency=0xc65d40`）** | `gold-fdt.dts:301`、事实表 | A |
| UART | `0x11002000` | **`0x11002000`** | `gold-fdt.dts:3381`、`hakios_platform.h:20` | A |
| TOPRGU | `0x10007000` | **`0x10007000`** | `gold-fdt.dts:3263` | A |
| APMIXED / PLL 频点 | `0x1000c000` / `ARMPLL_CON1 0x20c` / 1176 MHz | **APMIXED `0x1000c000` 一致；PLL 偏移/频点未知** | `hakios_platform.h:33`（APMIXED）；PLL 无依据 | A/C |

### 2.3 显示 / 按键 / 电源 / 触摸 / 熵源 / 其它

| 点位 | xaga 源树值 | **gold 值** | 依据 | 状态 |
|---|---|---|---|---|
| 调试输出 ramoops | `0x4d09f000`/`0x4d0e0000` | **console `0x4811f000`/`0x40000`；pmsg `0x48160000`/`0x10000`** | `devices/gold/board.toml:28-32`（`/sys/module/ramoops/parameters` 实测） | A |
| Framebuffer | `0x787b0000`/pitch 2944/720×1640 | **`0x73c10000`/`0x1df0000`，pitch 4352，1080×2400，video mode** | `board.toml:34-39`、事实表 | A |
| 活动 OVL | `0x1400b000`（X6826B）/ xaga 用 OVL0 系列 | **OVL0_2L `0x14006000`（不是 OVL0 `0x14005000`）** | 事实表；`gold-fdt.dts:41` alias `ovl3=/disp_ovl0_2l@14006000` | A |
| OVL 寄存器偏移 | `OVL_SRC_CON 0x2c`、`L0_CON 0x30`、`L0_PITCH 0x44`、`L0_ADDR 0xf40` | **未知**（0x14006000 实例的同类偏移需测量/取 vendor disp 源码） | 无 | C |
| DISP mutex | `0x14001020/24` | 基址 `0x14001000`（`hakios_platform.h:47`）；OVL0_2L 对应通道未知 | 部分 A | A/C |
| 电源/音量键 | KPD `0x10010000` + PWRAP `0x1000d000` WACS2 | **KPD `0x10010000`（音量下，矩阵 position 0，低有效）；电源/音量上在 MT6359P PMIC：PWRAP `0x10026000`，TOPSTATUS `+0x28`，bit9=电源、bit8=home/音量上** | 事实表；`gold-fdt.dts:3022,3263`；`hakios_platform.h:34-35` | A |
| 充电 | MT6375（xaga 电池驱动） | **MT6360 PMU @ i2c5 `0x11e01000`，addr `0x34`；sc8551x `0x66`、ln8000 `0x51` 双电荷泵** | 事实表；`gold-fdt.dts:5509,5654` | A |
| 触摸 | Novatek NT36672E @ SPI2 `0x11012000` | **FocalTech FT3683G @ SPI4 `0x11018000`；irq GPIO316/reset 317/iovdd 440；10 点；`display-coords 0,0→0x4380,0x9600`** | 事实表；`gold-fdt.dts:6038`；`hardware.toml:25-39` | A |
| 熵源 | — | **`arm,sec-rng`，`methods="smc"`，`method-fid=[02 6a]`，`quality=[03 84]`** | 事实表；`gold-fdt.dts:3298-3300` | A |
| GPIO | `0x10005000` | **`0x10005000`** | `hakios_platform.h:30`、`gold-fdt.dts` pinctrl | A |
| PWRAP | `0x1000d000` | **`0x10026000`** | 事实表；`hakios_platform.h:34` | A |
| GPU | Mali `0x13040000`（MT6895 视图） | **Mali-G57 MC2，`0x13000000`，MFGCFG `0x13fbf000`** | `hardware.toml:50-54` | A |
| 分区/槽位 | — | **A/B，boot_a/boot_b 各 64 MiB，无 init_boot/无 iosroot/无 iosdata，userdata 存在** | 事实表；`pack_xaga.py:25` 的 64 MiB 一致 | A |
| boot 参数 | `rd=md0 emmc_root=1`；xaga `ufs=2 ufs_native=1 ufs_shared_pa=0x60000000 ...` | gold 首启最少集：`debug serial cpus fbwidth=1080 fbheight=2460 touchscreen=?`；UFS 相关参数（`ufs_native`/`ufs_shared_pa`）需按 gold 内存图重定 | `build-8core.sh:16`、`DUAL-TRACK-PLAN.md:21-23` | A/C（fbheight 等 gold 值待定） |

**明确标"未知，需要测量/取源码"的项（不猜）**：
- gold GPT 表头 LUN、分区表项数/名字/GUID；
- gold OVL0_2L(`0x14006000`) 的 SRC_CON/L0_CON/L0_PITCH/L0_ADDR 偏移与 DISP mutex 通道；
- gold LK 的 gzip 解压上限与 boot 镜像最大可加载布局（本机文档一处写 ~15 MiB，另一处有 55 MB 解压记录，冲突未解）；
- gold 内核侧 EPSS/RSC/cpufreq、Mali、USB 控制器与中断号；
- gold 的 `ufs_shared_pa`/`area_pa` 应落在哪段 DRAM（gold 6 GiB 保留区见 `gold-fdt.dts:760-900`）；
- xaga 的 89 分区/iosroot 约定在 gold 上如何替代（carve 还是 raw extent）。

---

## 三、A 路 loader 复用判断

### 3.1 对照方法

```bash
diff -rq /home/builder/hakios/original-mtk-20F66/mtkloader \
         /home/builder/hakios/ref/SLNeko-XNU/mtkloader
diff -u  .../mtkloader.c
sha256sum .../mtkloader.bin .../mtkloader-h53.bin
strings -a .../mtkloader.bin | grep -iE 'ufs|xnusys|iosroot|Darwin'
```

### 3.2 结果（证据）

| 项目 | 现有 gold mtkloader (`original-mtk-20F66/mtkloader`) | 参考 xaga (`ref/SLNeko-XNU/mtkloader`) | 差异 |
|---|---|---|---|
| `start.S` | 9124 B | 9124 B | **逐字节相同**（diff -rq 未列出） |
| `mtkdbg.h` | 7114 B（X6826B 值） | 7114 B | **逐字节相同** |
| `mtkloader.c` | 106754 B | 106434 B | 109 行 diff：参考多 **8 核支持**（`XNU_CORES=8`/`WATCH_CORE=0`/static_assert）与 packfs 命名；gold 版多 `CAM_PROBE`（+`mtkcam.h`） |
| 存储路径 | `msdc_read()`（MSDC0，eMMC PIO）+ `gpt_find` 读 LBA1 + `SYSTEM_PART "xnusys"` | 同（public 源码同源） | 参考的 xaga 实际能力在 `mtkloader-h53.bin` 二进制里，**源码没有** |
| 二进制 strings | 只有 `xnusys`（无 UFS/iosroot/Darwin 字样） | `mtkloader-h53.bin` 含 `ufs block: iosroot/iosdata/page`、`Darwin/XNU on XAGA (MT6895)`、`ufs service on cpu`、boot args `ufs=2 ufs_native=1 ufs_shared_pa=0x60000000` | 差 262144 vs 147064 B |
| 构建 | `build.sh` 用 clang + `ld.lld`（无 zig 时回退） | 同 + `build-8core.sh` | 本机均可编译（见第四节） |

gold mtkloader 的实测运行记录（本机已有）：
- `WORKLOG.md:297-320`：gold 上跑 eMMC 读测试 → **超时**，确认"本机存储是 UFS，不是 eMMC"，第 3 步 eMMC 驱动不适用；
- `WORKLOG.md:443`：后续启动 panic 是"预期：本机是 UFS，且没有 xnusys 分区"。

### 3.3 能力清单与缺口

| A 路所需能力 | 现有 gold mtkloader | 结论 |
|---|---|---|
| 在 gold 上进入 loader、出日志（ramoops + 屏幕） | ✅ 已有（X6826B 的 ramoops/OVL 值恰好能在 gold 显示一部分？→ 需按 gold 值改） | **部分具备**：机制具备，板级值要换（ramoops `0x4811f000`、FB `0x73c10000`/4352/1080×2400、OVL0_2L `0x14006000`） |
| 解析 XNUP、构建 XNU 设备树与 boot_args、PSCI 启动 8 核 | ✅（4 核默认；参考已有 8 核补丁可合入） | **具备**（合并参考的 8 核改动即可） |
| chain 回 Android | ✅（需要 boot_a 内保留 Android Image；gold 是 A/B，可改为不写 boot_b 的 boot_b 回退策略） | 具备，但打包布局需重定 |
| 加载"大 ramdisk"（2.5 GB system） | ❌ 只能读 XNUP 内小 ramdisk；大镜像走 `msdc_read`→`xnusys`（eMMC） | **不具备** |
| UFS 服务（loader page + 请求/应答） | ❌ 源码与二进制均无 | **不具备**（xaga 的实现只在 H53 二进制里） |
| 读 UFS GPT/分区（loader 自用） | ❌ 无 | **不具备**（但本地 helio-main 已有 `ufs.h` 骨架 + 真机 probe 通过） |
| 内核继承态对接（`ufs_native`/`ufs_shared_pa`） | ❌ 无 | **不具备**（属内核侧，参考 `redwood_ufs.c` 需改） |

**内存布局的硬约束（必须指出）**：gold 的 XNU 实测放 `0x100000000`，大小 `0xbff00000`（≈3 GiB，到 `0x1BFF00000`）。若沿用 HakiOS"loader 把 2.5 GB system 读进 `SYSTEM_PA`"的方案，`SYSTEM_PA=XNU_BASE+0x08000000` 会与本就要给 XNU 的内存重叠；6 GiB 内也无法同时容纳 3 GiB XNU + 2.5 GiB system + 其它保留区。→ **A 路不应把 system 镜像读进 DRAM**，应走"内核侧 UFS 按需读（`ufs_native=1`）"路线（参考 xaga 的 H53/H71 结论）。

### 3.4 判断

- **不能直接复用**现有 gold mtkloader 作为 A 路 loader；它是"同源底座"，不是"能用件"。
- **可以复用的部分**：`start.S`/异常向量/PSCI/mmu/boot_args/DTB 构建/XNUP 解析/chain 机制/ramoops+fb 日志框架/编译脚本——与参考逐字节或近似一致。
- **必须补的缺口**（按工作量排序）：
  1. **UFS READ(10) 读路径**（把本地 `xnu-kernel-mtk-helio-main/loader/ufs.h` 移植进来，替换 `gpt_find`/`load_system_image` 的 `msdc_read`；保留 eMMC 作为编译期可选）；
  2. **gold 板级参数**（ramoops/FB/OVL0_2L/PWRAP/内存图/核顺序）；
  3. **LUN 判定与 GPT LUN 处理**（xaga 是 LUN 2；gold 未知，代码要能探测 LUN 0/2/1/3..7）；
  4. **分区/系统镜像载体方案**（gold 无 iosroot/iosdata/xnusys；carve 破坏性或 raw extent 方案，见第五节）；
  5. 内核侧 `redwood_ufshc.c`/`redwood_ufs.c` 同款适配（基址 `0x11270000`、`IS_FATAL 0x31804`、LUN 映射、`ufs_shared_pa`）。
- **额外好消息**：gold 真机的 UFS 探针已证明 `HCE=1 / DP=1 / UTRLRSR=1 / UTRLBA=0x48489400 / DME_GET 0x0`，所以 **loader 不需要重做 UFS 上电/时钟/MPHY/gear**，只需继承 LK 的队列做 READ(10)——这正是 `ufs.h` 的设计假设；缺口集中"读写实现 + 分区/内存方案"。

---

## 四、离线验证记录（实际命令与结果）

环境：WSL2 Ubuntu（root），clang 21.1.8，ld.lld 21.1.8，Python 3.14.4；无 zig（不需要）。

| # | 命令 | 结果 |
|---|---|---|
| V1 | `python3 -m py_compile bootchain/pack_xaga.py bootchain/extract_parts.py tools/apfs/mkapfs.py` | **全部 OK**（exit 0） |
| V2 | `python3 bootchain/pack_xaga.py --help` | 正常；参数 `--base/--android/--loader/--kernel/--ramdisk/--flashboot/--out/--manifest/--expected-sha256/--force` |
| V3 | `python3 tools/apfs/mkapfs.py --help` | 正常；`volumes NAME=DIR[,manifest=FILE] -o OUT [-z] [--plain] [--time] [--slack]` |
| V4 | `python3 bootchain/extract_parts.py --help` | 正常；`--out-dir`、`--loader` |
| V5 | `cd mtkloader && ./build.sh` | **exit 0**，产出 `mtkloader.bin` **144224 B**（用系统 clang/ld.lld，自动回退，无需 zig） |
| V6 | `./mtkloader/build-8core.sh`（带 `-DXNU_CORES=8 ...` 与 xaga boot args） | **exit 0**，产出 `mtkloader.bin` **147360 B** |
| V7 | 检查 gold boot_a（`original-mtk-20F66/backup/boot_a_magisk.img`） | `ANDROID!`，**header_version=4，header_size=1584**，kernel_size=13274035（gzip），ramdisk_size=1686564，signature=0，总 64 MiB——**与 pack_xaga 的解析前提一致** |
| V8 | `pack_xaga.parse_android_v4(gold boot_a)` / `android_kernel_image(gold boot_a)` | **OK**：header 4096、kernel 13274035、ramdisk 1686564、sig 0；kernel 解 gzip 后 35,607,908 B，偏移 0x38 处 magic = `ARMd`（合法 arm64 Image） |
| V9 | 用 gold 输入喂 `pack_xaga.py`（base/android=gold boot_a，loader=gold `mtkloader.bin`，kernel/ramdisk/flashboot=各 1 MiB 占位） | **exit 0**；输出 **18,235,392 B（< 64 MiB boot_a）**，`ANDROID!`/v4/1584；内层 gunzip 39,015,904 B，loader magic 保留，`XNUP` 存在，且能搜到 `xnusys` 字符串（说明 gold loader 被原样装进镜像）。**注意：payload 是占位数据，只证明"打包器接受 gold 输入"，不证明镜像可启动**（缺 gold 的 XNU kernel/root APFS/flashboot 真实产物） |
| V10 | `mkapfs.py System=/tmp/volroot/System -o /tmp/test.apfs` | **exit 0**：`volume 0 "System": 1 files …`，输出 4,194,304 B 容器（工具可用） |

未做/不能离线做的：gold 的 XNU 内核构建产物（`mac…` 未在本地为该板构建）、真实 root/system APFS 与 XNU 打包、真机上的 UFS/LK 行为。

---

## 五、A 路最小可行步骤序列

> 原则：**先离线、先不写 boot_a、优先 `fastboot boot` 临时启动**；`boot_b` 永不碰（A/B 的 Android 回退）；任何写分区/清 userdata 的动作都要用户明确批准后才做。

### 阶段 0：离线（不接触真机，全部可在 WSL 内完成）

0.1 在 `gold-hakios/mtkloader/` 引入 gold 平台头（可参考本机 `xnu-kernel-mtk-helio-main/build/boards/gold/hakios_platform.h`；值来源见第二节），把 `mtkdbg.h` 的 ramoops/LK_FB/pitch/PANEL/OVL/PWRAP/TOPRGU 参数化。
0.2 把本地 `xnu-kernel-mtk-helio-main/loader/ufs.h`（READ(10) over LK-inherited queue）移植进 gold-hakios；把 `gpt_find()`、`load_system_image()` 的 `msdc_read` 换成 `ufs_read`（保留 `-DXNU_ROOT_EMMC`/`-DMSDC_TEST` 编译开关）；把 `msdc.h` 的 GPT 读改为 "先读 LUN0 LBA1，若不是 `EFI PART` 再按 xaga 经验探 LUN2/1/3..7"。
0.3 更新内存/boot 参数：XNU_BASE `0x100000000`、XNU_SIZE `0xbff00000`、MARKER `0x80000000`、PANIC `0x80100000`、CHAIN_STUB `0x4a000000`、KERNEL_PA `0x40080000`、`core_order={0,6,7,1,2,3,4,5}`、8 核（合入参考的 8 核改动）；**放弃把 2.5 GB system 读进 DRAM**，改内核侧 `ufs_native` 方案（见 3.3）。
0.4 合并参考 `redwood_ufshc.c` 的 `IS_FATAL=0x31804` 与"清陈旧致命位"逻辑；内核侧 UFS 基址改 `0x11270000`、窗口 `0x2300`；`ufs_shared_pa`/`area_pa` 按 gold 内存图重选。
0.5 板级驱动排期：首启只做 **显示（FB/OVL0_2L）+ 存储（UFS）+ 按键（KPD + MT6359P TOPSTATUS）**；触摸/充电/音频/振动/CONNSYS 后置。
0.6 打包：沿用 `pack_xaga.py` 的格式（v4/64 MiB/XNUP），用 gold `boot_a_magisk.img` 做 `--base`；**Android fallback 是否嵌入要在阶段 1 用实测解压上限决定**（可先做"仅 loader+XNUP"最小布局）。
0.7 离线自检：`build.sh`、`pack_xaga.py`、`extract_parts.py` 反向解包、`objdump -d` 检查 UFS 路径；全部通过再进阶段 1。

### 阶段 1：必须真机（非破坏性优先）

1.1 **`fastboot boot` 方式**临时启动 UFS 探针/读测试 loader（不写 boot_a/boot_b），从 pstore ramoops 读回日志：确认 gold 上 `READ(10)` 能读、确认 GPT 在哪个 LUN、分区表名/数量、boot_a 内容 hash 与备份一致。
1.2 用最小 loader+payload 递增体积，**实测 gold LK 的 gzip 解压上限**与可接受布局（解决"15 MiB vs 55 MB"的冲突）。
1.3 首次启动 XNU：先 `debug=0x8 serial` + ramoops 日志，验证 8 核、GIC、计时器、内存布局；不做任何写入。
1.4 内核侧 UFS 继承态接管（`ufs_native=1`）读只读 root，确认 LUN/分区映射。
1.5 需要"系统镜像落到闪存"的破坏性操作（carve 分区 / 写 userdata）单独列计划，执行前再次取得用户明确同意。

### 阶段 2：用户态（后续）

2.1 root.apfs（`/dev/md1` → `/redwood`）→ init/launchd 垫片 → 2.2 backboardd/SpringBoard；2.3 触摸/按键/充电等按需补。

---

## 六、必须真机的部分

| 项 | 为什么必须真机 | 备注 |
|---|---|---|
| UFS READ(10) 实测 | 只有硬件能回答 LK 继承队列是否允许 loader 构造 UTRD/UPIU/PRDT 并收完成 | 探针已证 HCE/DP/UTRRSR/UTRLBA/DME_GET，但读命令未记录成功 |
| gold GPT 所在 LUN 与分区表 | xaga 是 LUN 2，gold 是 6 LUN 的不同设备，属板级事实 | 不能靠猜；读 GPT 后记录到 `board.toml` |
| LK gunzip 解压上限 / boot 镜像布局 | LK 行为只能实测 | 直接决定"Android fallback 是否放得下"和"XNUP 能带多大 ramdisk" |
| OVL0_2L 寄存器偏移/DISP mutex | 需要读实际硬件或 vendor disp 源码（源码可取，但以真机验证为准） | 只影响 loader 屏幕日志，不影响内核启动 |
| XNU 内存布局/保留区冲突 | 需要真机 `/proc/iomem`/panic 日志验证 | 本机 board.toml 已有实测值，仍需在启动时复核 |
| 内核 UFS 继承态/APFS 挂载/launchd | 只能真机跑 | 阶段 1.3 之后 |
| 任何写闪存（carve iosroot/写 userdata） | 破坏性、需用户批准 | A/B 下不写 boot_b；优先 `fastboot boot` |

---

## 附：证据索引

- 工作副本：`/home/builder/hakios/gold-hakios`（由 ref 复制；ref 与 YukinoXNU 未改）
- 参考 loader 差异：`diff -u original-mtk-20F66/mtkloader/mtkloader.c ref/SLNeko-XNU/mtkloader/mtkloader.c`（109 行）
- 二进制差异：`sha256sum` → gold `68b2ee9c…`、xaga H53 `c13a91b3…`；strings 对比见 3.2
- gold 板级实测值：`xnu-kernel-mtk-helio-main/devices/gold/{board.toml,hardware.toml}`、`build/boards/gold/hakios_platform.h`；UFS 探针实测 `drivers/FIXES-2026-12-06.md:11-17`、`HANDOFF.md:70`
- gold DTB：`/home/builder/hakios/gold-fdt.dts`（UFS 3691-3694、GIC 1064-1071、timer 301/1090、memory 751-757、kp 3022、toprgu 3263、uart 3381、rng 3298、i2c5 5509、spi4 6038、ovl alias 40-41、framebuffer 838、pstore 849）
- gold 输入打包验证：见第四节 V7-V9；产物 `/tmp/gold_pack.img`（18,235,392 B，dummy payload）
- 约束：本报告全程未执行任何真机/USB/adb/fastboot/刷写操作。
