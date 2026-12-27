# GitHub 同类项目调研结论（2026-12-13）

## 一、找到的关键项目

| 项目 | 内容 | 对我们的价值 |
|---|---|---|
| **UniXNU/UniXNU** | HakiOS 体系的**官方组织**，按机型维护 `docs/devices/*.md`（数百个移植）| 每个机型一条完整"已验证/未完成"清单，含启动链与存储方案 |
| **docs/devices/camellia.md** | **MT6833 / 红米 Note 10 5G**——和 gold **同一个 SoC** | 直接可比：他们卡在哪 |
| `stanveyjiang/uefi-camellia` | camellia 的 UEFI 固件与 UniXNU 板级配置（board.toml / porting.toml）| 本地已有其源码快照 `~/hakios/uefi-camellia-src` |
| `stanveyjiang/UniXNU-camellia` | camellia 的 UniXNU 板级分支 | 板级参数参考 |
| malachite 移植（MT6878） | **UFS works；iOS 16.5 system image on `userdata` 即 md0** | 证明"iOS 根放 userdata"这条路在别的 SoC 上跑通了 |
| U-Boot `drivers/mmc/mtk-sd.c` | MSDC/SD 初始化参考（含 MIN_BUS_CLK 200 kHz）| SD 驱动可照抄 |

## 二、camellia.md 的实测结论（MT6833）

**已验证**：Configuration / Firmware and boot / CPU+interrupts / Memory+DMA / Display / Image assembly / Diagnostics
**未完成**：Input、GPU、Network、Audio、Power
**存储**：`implemented`，但——

> **Native UFS reads are not available in the current Camellia UEFI path.**
> "The UFS controller, PHY, clocks, reset, power, SMMU stream and LUN path are not implemented."

他们能做的只是：把 **64 MiB payload 写进 `vendor_boot_a`**，UEFI 里做成 **RAM block device + FAT** 卷，让 UniXNU 菜单能看到 payload。**iOS 系统镜像（2.35 GiB）根本没法这样放。**

启动链（他们验证过的唯一路径）：

```
LK → Linux（preboot）→ 最小 initramfs → drm_linear → uefi_jump → UEFI → UniXNU payload 菜单
```

并明确记载：
- **LK 直接执行内嵌 BootShim/UEFI FD 不行**（约 30 秒复位）
- 这台设备 `fastboot boot` 不可用，只能 `fastboot flash boot_a`

## 三、对我们的意义

1. **MT6833 上"iOS 根在 UFS"是公开未解的问题**——camellia（官方）没做出来，malachite（MT6878）做出来了但是另一颗 SoC。
2. **我们的进度实际上已超过 camellia 的公开状态**：
   - 内核 22.5.0 在 gold 真机启动 ✅
   - APFS 从 md0 挂载成功 ✅
   - 用户态交接成功（stage0/init 真的 exec 并运行）✅
   - loader 从 UFS **读进 2.35 GiB 系统镜像**（extent 712 段）✅（只剩数据正确性）
3. camellia 的 UEFI 路线目前**比我们还落后**（UFS 完全没实现），所以**不建议转 UEFI**。
4. 我们的 LK 路线是唯一已经有"内核+用户态"实证的路径，**应继续把 UFS 读修完**。

## 四、可直接借用的东西

- `mtk-sd.c`（U-Boot）：MSDC 时钟/命令/数据路径，若以后做 SD 卡方案照抄
- `uefi-camellia-src/Silicon/MediaTek/MT6833Pkg/Library/MsdcImplLib`：MT6833 的 SD/eMMC 实现（EDK2 风格）
- `uefi-camellia-src` 的 UFS PHY/UFSHCI 参考（若走 UEFI 路线）
- UniXNU 各机型的 `docs/devices/*.md`：排障套路（哈希记录、帧缓冲阶段色、pstore 记录）

## 五、结论

**继续走现有 LK 路径，收尾 UFS 读的正确性**（这是所有方案的共同前提，也是我们唯一已跑到用户态的路）。
SD 卡方案留作备份——它的前提（loader 点亮 SD）在 MT6833 上同样无公开先例。
