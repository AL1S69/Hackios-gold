# gold 双路线并行方案

> 决策：同时推进两条路，互不阻塞。共同的技术依赖是 **APFS 只读支持**，
> 参考实现来自 `SLNeko-XNU`（MIT/APSL，独立实现的只读 APFS）。

## 两条路的本质区别

| | **B 路：YukinoXNU 自有 LK**（已走到内核可刷）| **A 路：HakiOS/SLNeko 系 loader**（参考项目已验证）|
|---|---|---|
| 启动链 | 原厂 bootloader → **我们的 LK** → XNU | 原厂 bootloader → **mtkloader** → XNU |
| 根文件系统 | **UFS 闪存上的块设备**（`rd=yukino0`）| **RAM 盘镜像**（`/dev/md0` 系统 2.5 GB + `/dev/md1` root），或 UFS |
| 镜像上传 | boot_a 分区 64 MiB 内 | loader 通过 `xl ramdisk` 上传，不受分区限制 |
| 现有进度 | LK 真机跑通、显示通、内核可刷、UFS 驱动第一版 | 参考项目在 MT6895 上**完整跑通 iOS 16.5 + SpringBoard** |
| 主要缺口 | **APFS 只读**；UFS 真实读（容量/GPT/LUN2）| 全部 SoC/板级文件要从 MT6895 改到 MT6833 |
| 优势 | 不需要巨型 ramdisk；沿用我们已验证的 LK/显示/UFS | 端到端已被证明；APFS/userland 工具齐备 |

**两条路最终都需要**：APFS 只读 + 可用的 UFS 读路径 + iOS 16 用户态文件。

## B 路（YukinoXNU，主控：lead）

目标：UFS 直读闪存上的 iOS APFS 卷，不依赖巨型 ramdisk。

1. 内核侧 UFS：继承态校验（已实现，含同款 IP 的致命中断位清理）→ 读容量/GPT（**分区表头在 LUN 2**，参考 xaga 证据）→ 发布根设备
2. 移植**只读 APFS**：`apfs_lib.c`（格式）+ `apfs_vfsops.c` + `apfs_vnops.c` + `apfs_store.c` + `apfs_deflate.c`（+内嵌 libdeflate 处理 decmpfs）+ `apfs_zbitmap.c`，按"新文件 / 补丁"方式接入，不改上游源码
3. 与 `0017-mockfs`/`0023-hfs` 的根路径并存；`rd=` 选择 UFS 或 ramdisk
4. 验收：内核能挂 APFS 卷并列出目录（离线可验证到编译+链接）

## A 路（HakiOS/SLNeko 系，子代理推进）

工作树：`/home/builder/hakios/gold-hakios/`（参考仓库副本，**不碰 YukinoXNU**）

1. 盘点参考项目中所有 xaga/MT6895 专有的板级与 SoC 文件，逐个对照 gold 的真实依据，列出必须改动的清单
2. 把 gold 已知硬件事实映射进去（见下方事实表）
3. 复用我们已有的 gold `mtkloader`（HakiOS 生成、在 gold 上实机跑通过）——确认它与参考 mtkloader 的差异，判断能否直接作为 A 路的 loader
4. 产出：适配计划 + 逐文件改动清单 + 可离线验证的部分（编译、镜像打包）

## 进展记录

### B 路（lead）
- ✅ UFS 驱动第一版：继承态校验（编译+链接+打包通过，内核符号已确认）
- ✅ 依据同款 IP（xaga/MT6895）参考修正：致命中断掩码 `0x31804`、清理陈旧 IS 位、
  版本范围 2.x–3.x、校验 HCE/HCS/RSR/doorbell
- 🔄 内核重建中（带上述修正）
- ✅ APFS 只读模块已落位 `platform/common/apfs/`（31 文件 / 580 KB，含
  `PROVENANCE.md` 与自动生成的 `apfs.mk`，已将每个文件映射到
  `bsd/miscfs/apfs/<同名>`）
- ⏭ 待做：写接线补丁（`bsd/conf/files`、`config/MASTER.arm64.MacOSX`、
  `bsd/conf/Makefile.arm64`、`bsd/vfs/vfs_conf.c`、`bsd/vfs/vfs_vnops.c`），
  然后编译迭代

关键认知：`xnu/upstream` 是纯净 141.3，YukinoXNU 的 HFS/mockfs 改动来自其 59 个补丁，
所以 APFS 补丁必须是第 **0060** 号、基于"打完前 59 个补丁"的树生成。

### A 路（子代理 track-a）
- 🔄 进行中：`gold-hakios` 工作树已建立，正在盘点 xaga 专有点并映射到 gold、
  判断现有 gold mtkloader 能否复用

## 共用硬件事实表（gold / MT6833，全部来自本机 DTB 或 vendor 内核）

| 项 | 值 |
|---|---|
| SoC | MT6833（Dimensity 6080）|
| CPU | 8 核，`enable-method="psci"`，**PSCI v1.0 / method=smc** |
| GIC | `arm,gic-v3`；GICD `0x0C000000`/0x40000，GICR `0x0C040000`/0x200000 |
| 计时器 | 13 MHz（`clock-frequency=0xc65d40`）|
| DRAM | EMI central `0x10219000`，通道 `0x10235000`；6 GiB |
| UFS | `mediatek,mt8183-ufshci` @ **`0x11270000`**/0x2300，irq 0x69，MPHY `+0x2200`，refclk `+0x144` |
| 显示 | 活动图层 **OVL0_2L `0x14006000`**；fb `0x73c10000`，1080×2400，stride 4352，video mode |
| 按键 | keypad `kp@10010000`（音量下，低有效）；电源/音量上在 **MT6359P PMIC**（PWRAP `0x10026000`，TOPSTATUS+0x28 bit9/bit8）|
| 充电 | **MT6360 PMU** i2c5 `0x11e01000`，addr `0x34`；sc8551x `0x66`、ln8000 `0x51` |
| 触摸 | **FocalTech FT3683G**，SPI4 `0x11018000`，display-coords 1080×2400 |
| 熵源 | `arm,sec-rng` / `methods="smc"` / `method-fid=[02 6a]` |

## 关键参考结论（来自 SLNeko-XNU，已用于 B 路 UFS 驱动）

1. **同款 UFS IP**：xaga(MT6895) 与 gold 都是 `mediatek,mt8183-ufshci`——其原生驱动经验可直接迁移
2. **致命中断掩码**：本 IP 为 `UE|DFES|UTPES|HCFES|SBFES = 0x31804`（不是 MT6985 的 0x70884）
3. **必须清理 loader 留下的陈旧致命 IS 位**（写一清零），否则原生 probe 误判
4. **分区表头在 LUN 2**，89 个分区映射到 LUN 2
5. **不改时钟/电源/复位**，只接管传输链表（UTRLRSR 停止→换 UTRLBA→启动）
6. **绝不写 `boot_b`**（Android 回退必须保留）
7. 用户态：`/sbin/launchd` 用垫片，`rc` 里 `exec /sbin/launchd.ios` 交给真 launchd

## 验收与记录

- 两条路都遵守：**不伪造成功**；未在真机验证的记为未知
- 每路各自维护候选产物与哈希
- 冲突点：两条路都要改 `boot_a`（**互斥**），真机测试必须串行；文件系统上保持互不重叠
