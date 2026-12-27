# gold 项目总经验（全 md 汇总）

> 汇总自 21 份文档 + 本机实测。分"事实 / 结论 / 坑与修复 / 纪律"四类，
> 目的：任何人接手不再重复踩坑。

---

## 一、设备事实（全部真机或 DTB 依据）

| 项 | 值 |
|---|---|
| 机型 | Redmi Note 13 5G，代号 **gold**，`2312DRAABC` |
| SoC | MT6833（Dimensity 6080）|
| 内存 | 6 GiB；XNU 落点 `0x100000000`，size `0xbff00000` |
| 整盘 | `/dev/block/sdc`，**119.2 GiB**，**逻辑块 4096**，GPT 67 个分区、**无空闲间隙** |
| userdata | `sdc66`，f2fs，107 GiB，可用约 6.9–10.7 GiB（取决于用户清理）|
| UFS | `mediatek,mt8183-ufshci` @ **`0x11270000`** / `0x2300`，irq `0x69` |
| UFS 实测态 | `CAP 0x3587071f VER 0x200 HCS 0x10f HCE 0x1`、`UTRLBA 0x48489400`、`UTRLRSR 0x1`、`DME_GET 0` → **链路已建立、队列就绪** |
| 显示 | 活动层 **OVL0_2L `0x14006000`**；fb `0x73c10000`，1080×2400，pitch **4352**（1088px 对齐）|
| ramoops | console **`0x4811f000`**/`0x40000`，pmsg **`0x48160000`**/`0x10000` |
| 按键 | 音量下在 SoC keypad `0x10010000`（**0=按下**）；电源/音量上在 **MT6359P**（PWRAP `0x10026000`，TOPSTATUS `+0x28`，bit9=power、bit8=home）|
| 触摸 | FocalTech **FT3683G** @ SPI4 `0x11018000` |
| 充电 | **MT6360** i2c5 `0x11e01000`，addr `0x34` |
| GIC | GICD `0x0C000000`/`0x40000`，GICR `0x0C040000`/`0x200000` |
| 计时器 | 13 MHz（`0xc65d40`）|

---

## 二、启动链与镜像格式

| 结论 | 依据 |
|---|---|
| **boot_a 只能通过 fastboot 或 loader 链写入** | Android 内 `dd` 写 boot_a 会**静默丢弃**（hash 不变）；boot_b 反而可写 |
| **绝不写 boot_b** | 它是 Android 回退；内容来源不明 |
| boot_a = 64 MiB，Android boot **v4**（header 1584，sig 在 1580）| 实测 |
| 内核必须是 arm64 Image（gzip 可）| 实测 |
| 快速刷机 | 小镜像（20 MB）fastboot 约 41 s；填充 64 MiB 约 150 s；Windows fastboot 对 bootloader 接口**无驱动**，走 usbipd + WSL fastboot |
| 恢复镜像 | `inputs/xiaomi-gold/boot_a.base.img`，sha `63e1a3cd…`，**自带 Magisk Alpha** |

**两条启动链**：

```
B 路：原厂 BL → 我们的 LK（YukinoXNU）→ XNU          [已验证能到菜单/显示]
A 路：原厂 BL → mtkloader（SLNeko 系）→ XNU          [loader 已实测能在 gold 跑起来]
```

A 路 loader 关键机制（实测确认）：

- `MENU_DEFAULT_XNU=1` 才会启动 XNU，否则**默认启动 Android 回退**（`boot_choice()`）
- `XNU_ROOT_EMMC=0` → XNUP 的 `ramdisk` 拷入 DRAM 当 `md0`，boot args 为 `rd=md0`
- XNUP 只认 `kernel` / `ramdisk` 两个条目，`flashboot` 被忽略
- loader 日志写 ramoops，Android 起来后从 `/sys/fs/pstore/console-ramoops-0` 读

---

## 三、用户态契约（gold-userland 已构建并验证）

| 镜像 | 大小 | sha256 | 用途 |
|---|---|---|---|
| `system.apfs` | 2,527,547,392 B | `fe96f168…` | **md0**，卷 `System`，iOS 16.5 20F66 + dyld 缓存 + Sileo |
| `root.apfs` | 4,194,304 B | `86007403…` | **md1**，卷 `redwood`，`/sbin/init` |

启动契约：`/sbin/launchd` = **stage0** → 挂 md1 到 `/redwood` → exec `/redwood/sbin/init` →
init 交给真 launchd（`/sbin/launchd.ios`）。`CHECK=1` 时 apfsck 与 apfs-tool 双重校验通过。

**硬约束**：2.35 GiB 的 system.apfs **塞不进 64 MiB 的 boot_a**，必须从闪存读（extent 方案）。

---

## 四、存储与根载体

| 结论 | 说明 |
|---|---|
| 盘已满，**不能新建分区** | 67 个分区首尾相接，无空闲 LBA；f2fs 不支持缩容 |
| 只能放 userdata 内大文件 | 用 FIEMAP 读物理 extent |
| **FIEMAP 必须 sync 后读** | 未 sync 时 physical=0（delalloc）|
| 文件天然**不连续** | 4 MiB 文件就分 2 段 → 块层必须支持 **run 列表** |
| f2fs `background_gc` 风险 | 高使用率会搬块 → **每次启动前重读 extent** |
| 交接方式 | extent 表嵌进 boot_a payload（loader 内嵌），不占额外分区 |

---

## 五、工具链（三条主线，全部复用本机资源）

| 项 | 结论 |
|---|---|
| YukinoXNU 构建 | 宿主必须 **GCC 13 shim** 在前（GCC 15 的 C23 会炸）|
| SLNeko 构建 | 用本机 `xnu-kernel-mtk-helio-main/kernel/deps`（SDK + mig/iig/ld64），**无需下载** |
| WSL 规格 | **2 核 / 2 GB 内存** → 构建慢，别开多任务；`-j8` 反而更慢 |
| ccache | 可用：把 `ccache-shim` 放 PATH，让 `xnu-clang` 调用的 `clang` 命中 ccache |
| GitHub 速度 | 直连约 13 KB/s；有代理可用；本机已有 8796.121.2（`xnu-upstream` @ `c54f35c`）|

---

## 六、坑与修复目录（最值钱的部分）

| 现象 | 根因 | 修复 |
|---|---|---|
| `unifdef.c: constexpr` / `PList.h uint8_t` | 宿主 GCC 15 + C23 | GCC 13 shim / `-std=gnu11` / 补 `<cstdint>` |
| XNU 构建 `unknown argument '-z'` 等 | `deps/host/bin/ld` 是 **Mach-O 包装器**，却被 host 工具用上 | 本地副本对 GNU 参数转交系统 `ld` |
| `iig shim: no pre-generated header` | 用的是仓库桩，不是已编译的 `iig-impl` | 链接本机已构建 deps |
| 构建"成功"但内核字节不变 | **doconf 没重跑**，`optional xxx` 全被跳过 | 删 `BUILD/obj/<...>/bsd` 强制重配 |
| `undefined symbol: redwood_xaga_keys_init` | 公开源码**只声明+调用，没有实现** | 新增实现文件（基线=空桩，gold=真实现）|
| 桩文件 `unknown type name 'bool'` | `redwood_input.h` 依赖内核 `bool` | 先 `#include <mach/mach_types.h>` |
| 菜单自己乱跳 | keypad 锁存瞬读 0，被当成"按下" | 连续 5 次采样一致 + 全 0 视为无效 |
| 自动确认落到 Android | 选中项被乱跳弹走 | 键位去抖后重新验证 |
| loader 不启动 XNU | `MENU_DEFAULT_XNU` 默认关 | 编译加 `-DMENU_DEFAULT_XNU=1` |
| boot_a dd 静默失败 | Android 侧写保护 | 用 fastboot |
| adb 看不到设备 | 设备枚举成 `2717:ff48` | 换线；或等枚举 `18d1:4ee7` |
| pstore 空 | 强制断电丢 DRAM | 用 fastboot 刷回后再取 |
| PowerShell `$?` 误读 | `$?` 是 PS 自己的布尔值 | 用文件记录真实退出码 + 看产物时间戳 |

---

## 七、流程纪律

1. **不刷 boot_b**、不在没有恢复镜像时刷 boot_a
2. **产物存在 ≠ 内核执行**（指南第 7 节）：`hardware_boot_verified=false`
3. 一次只改一个变量；失败先读日志，不要改可以跑的代码
4. 仓库/参考树保持干净：只加新文件或独立补丁
5. 每个可刷产物记录 sha256 + 恢复方法

---

## 八、当前双内核结构

| 树 | 路径 | 内容 |
|---|---|---|
| **基线（原版）** | `gold-hakios/xnu-src/xnu-8796.121.2` | SLNeko 原样；仅补 `redwood_xaga_keys_init` 空桩以便链接 |
| **gold 修改版** | `gold-hakios/xnu-src-gold/xnu-8796.121.2` | 基线 + gold 实测值：UFS `0x112b0000→0x11270000`（3 处）、MT6359P 按键实现 |
