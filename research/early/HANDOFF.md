# 交接文档 · 2026-12-06

**设备**：Redmi Note 13 5G（`gold`，MT6833 / 天玑 6080 = 天玑 700 改名版）
**状态**：已选 **方案 B — YukinoXNU（自研 LK）**，正在跑 QEMU 离线回归

---

## 一、路线决策（重要）

| 方案 | 结论 |
| --- | --- |
| HakiOS（自写 loader） | 内核已跑起来（`Darwin 22.5.0` 打印成功），但卡在系统根 |
| camellia UEFI | 补丁全过、clang 21 编译通了，卡在 `mu_nasm`（x86 汇编器，AArch64 用不着） |
| **YukinoXNU（自研 LK）** | **已选定**，按用户提供的《YukinoXNU 移植指南》为第一参考 |

选 B 的核心理由：**它有 `platform/common/ufs/`（549 行通用 UFS 实现）**，正是我们缺的最后一块。

---

## 二、已完成的事实采集（指南第 4 节的"事实表"）

### 设备身份

| 项 | 值 | 来源 |
| --- | --- | --- |
| 代号 | `gold` | product |
| SoC | `mt6833` / MT6833V/PNZA | `/proc/cpuinfo` |
| 内核 | Linux 5.10.252-android12-9 | `uname -a` |
| 槽位 | `_a`（A/B，**B 槽无系统**） | fastboot |
| 启动原因 | `lk_crash`（`fastboot boot` 时） | `ro.boot.bootreason` |

### 内存（一手数据）

| 项 | 值 |
| --- | --- |
| 内核加载 | `0x40080000`（`/proc/iomem` Kernel code） |
| System RAM | `0x48e00000`–`0x72bfffff` |
| XNU 内存 | `0x100000000` + `0xbff00000` |
| 链跳桩 | `0x4a000000` |
| marker | `0x80000000`（验证过能跨热重启） |

### 显示（dmesg 实测，**纠正过之前的错误判断**）

| 项 | 值 |
| --- | --- |
| 面板 | **`n17-42-0d-0b-dsc-vdo`**（不是 `n17-36-02-0a`） |
| 分辨率 | 1080×2400，DSC 关闭 |
| 时序 | HSA 8 / HBP 16 / HFP 194 / VSA 4 / VBP 8；VFP 120Hz=20 |
| framebuffer | `0x73c10000`，pitch 4352 |
| DSI 控制器 | `14013000.dsi` |

### 触摸（dmesg 实测）

| 项 | 值 |
| --- | --- |
| 芯片 | **FocalTech FT3683G**，SPI |
| 供应商 | **CSOT** |
| GPIO | irq **316**、reset **317**、iovdd **440** |
| 总线 | `spi4@11018000`，节点 `focaltech@0` |
| 备选 | Goodix GT9916R（模块加载后主动退出） |

### 存储

| 项 | 值 |
| --- | --- |
| 控制器 | **`11270000.ufshci`** |
| 设备 | **MICRON MT128GAXAU2U227X**，128 GB |
| LUN | 6 个，`0:0:0:0` 主盘 |
| 逻辑块 | **4096 字节** |
| **UFS 探针实测** | `HCE 0x1`、`DP 1`、`UTRLRSR 0x1`、`UTRLBA 0x48489400`、**`DME_GET result 0x0`（链路已建立）** |

### 电源

| 轨 | 归属 | 总线 |
| --- | --- | --- |
| SD 卡 `vmmc`/`vqmmc` | **MT6360** | **I2C-5 @ `11e01000`**（不是 PWRAP） |
| 主 PMIC | **MT6359P** | PWRAP `0x10026000` |
| GPU `mfgcfg` | **`0x13fbf000`** | 已写入 `soc/mt6833.toml` |

### SD 卡

| 项 | 值 |
| --- | --- |
| 规格 | SDHC 29.1 GiB，SDR104 |
| 分区 | `mmcblk0p1` FAT32，起始 LBA 2048，大小 61,065,183 扇区 |
| **尾部空白** | **约 28 GiB 可用** |
| loader 测试 | CMD0 成功、**CMD8 无应答**（卡未供电） |

---

## 三、素材与备份

### 固件（已提取，`_ref/device/firmware/`，34 个 / 7.8 MB）

| 用途 | 文件 |
| --- | --- |
| 触摸 | `focaltech_ts_fw_CSOT.bin`（156 KB，**本机用这个**） |
| Wi-Fi | `WIFI_RAM_CODE_soc2_2_1_1.bin`（739 KB）+ `soc2_2_ram_wifi_1_1_hdr.bin` |
| 蓝牙 | `soc2_2_ram_bt_1_1_hdr.bin` |
| 功放 | `aw87xxx_acf.bin`、`awinic_params.bin` |

> **注意**：Wi-Fi 是 **soc2_2** 代次，不是 YukinoXNU 默认假设的 MT6631。

### 用户空间产物（`gold-userland/`）

| 文件 | 大小 | sha256 |
| --- | --- | --- |
| `root.apfs` | 4,194,304 B | `86007403…d68271a4` |
| `system.apfs` | 2,527,547,392 B | `fe96f168…20078b1` |

`system.apfs` 已内含 Sileo 2.5.1（`/jb`，130 MB）。

### 启动分区备份

| 分区 | sha256 |
| --- | --- |
| `boot_a` 原版 | `63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577` |
| `boot_b` 原版 | `5a4ba80c5159c9c480088c655091fd87be2305bec32c96c15a6c353c0b0cbf4e` |

---

## 四、YukinoXNU 落地进展（本轮正在做）

### 已完成

1. 仓库克隆：`~/hakios/YukinoXNU` @ `03d8b58`
2. 依赖检查通过：`Host dependencies: OK (base, ios, native, qemu, test)`
3. **单元测试 8/8 通过**
4. **修了一个真问题**：`build/xnu.mk` 里 4 个 `MT6985` 头文件被塞进 `XNU_COMMON_SOURCES`，
   已移到 `platform/mediatek/MT6985/platform.mk` 的 `XNU_PLATFORM_SOURCES`
   （这正是指南第 328-330 条要求的分层）
5. 11 个固定版本源码全部拉齐并校验通过（`0 problem(s)`）
6. cctools / mig / iig 交叉工具链编译完成

### 本轮修的 6 个环境/兼容问题

| 问题 | 原因 | 修法 |
| --- | --- | --- |
| `libxml2.so.2` 缺失 | resolute 只有 `.so.16` | 建兼容链接（导出 1400 符号，关键 API 一致） |
| `mu_nasm` 拉不下来 | NuGet 源不通 | 该 x86 汇编器对 AArch64 无用，跳过 |
| 源码 pin 校验失败 | 全局 `insteadOf` 改写了 origin | 撤掉全局改写，克隆时单次带代理 |
| `unifdef` 编译失败 | GCC 默认 C23，`constexpr` 变关键字 | 加 `-std=gnu11` |
| `apfs-fuse` 编译失败 | `PList.h` 缺 `#include <cstdint>`，新 glibc 不再间接包含 | 补上 `#include <cstdint>` |
| `flex`/`bison` 缺失 | 未装 | 已装 |

> **经验**：这个仓库的源码比当前 Ubuntu resolute（GCC 15 / glibc 2.43）旧，
> 编译老代码时容易遇到"头文件不再间接包含"与"C23 关键字冲突"两类问题。
> 看到 `'xxx' was not declared` 先往上找第一个 error，那才是真原因。

### 结论

交叉工具链（cctools/mig/iig/unifdef）**全部编译成功**，
阻塞点在 `apfs-fuse`（用于读写 APFS 镜像的宿主机工具），已修，正在重跑。

```
./build.sh qemu-virt debug --target test -j2
```

---

## 五、下次继续（按指南里程碑顺序）

### 里程碑 A：能进 LK
1. 新建 `platform/mediatek/MT6833/`
   - `platform.mk`（参考 MT6985）
   - `early.c`、`include/platform/*`
   - UFS 基址 **`0x11270000`**
2. 新建 `devices/mediatek/xiaomi-gold/`
   - `device.mk`、`memory_map.c`、`framebuffer.c`、`input.c`
3. `./build.sh --list` 确认能发现新产品

### 里程碑 B-E 的已知输入

| 里程碑 | 我们已有的 |
| --- | --- |
| B（显示/日志） | 面板 `n17-42-0d-0b` 时序、fb `0x73c10000`、ramoops 地址 |
| C（GIC/PSCI） | 8 核（2×A76 + 6×A55），需实测 PSCI conduit |
| D（XNU） | 内核基线 xnu-8796.141.3，**注意 page_size=16384** |
| E（存储/PID 1） | UFS 控制器基址、`platform/common/ufs` 可复用 |
| F（用户态） | `system.apfs`（2.5 GB，含 Sileo）已备好 |

### 关键技术提醒

- **内核槽 gunzip 上限约 15 MiB**，`system.apfs` 放不进去，必须从 UFS 读
- `BOOT_PARTITION_SIZE` 必须用 **67108864**（本机实测）
- **B 槽无系统**，切槽不是恢复手段
- 每次重启后**临时 root 会丢**（除非用 Magisk 固化）

---

## 六、设备当前状态

- Android 正常运行，`boot_a` 是原版
- 临时 root：**由 Magisk 固化**（用户已确认）
- SD 卡已插入，尾部 28 GiB 空白可用
- **没有刷任何东西**，设备安全
