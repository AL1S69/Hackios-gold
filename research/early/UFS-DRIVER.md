# MT6833 (gold) UFS 驱动 — 第一版设计记录

## 1. 硬件事实（全部来自 gold 自己的依据）

| 项 | 值 | 来源 |
|---|---|---|
| 控制器 | `mediatek,mt8183-ufshci` @ `0x11270000`，窗口 `0x2300` | gold DTB `ufshci@11270000` |
| 中断 | 0x69 | 同上 |
| MPHY 控制 | 窗口内偏移 `+0x2200` | vendor `ufs-mediatek.h` 的 `REG_UFS_MPHYCTRL` |
| 参考时钟控制 | `+0x144`，`mediatek,refclk_ctrl = <0x01>` | vendor `ufs-mediatek` + gold DTB |
| 时钟 | ufs-clk / ufs-unipro-clk / ufs-mp-clk / ufs-crypto-clk（+3 个 crypt_*） | gold DTB |
| 复位 | hci_rst / unipro_rst / crypto_rst | gold DTB |
| 特性 | `ufs-disable-ah8`、`ufs-boost-crypt`、`ufs-qos` | gold DTB |

与 MT6985 的关键差异：**gold 没有独立的 `ufs-ao` / `ufs-pdn` 寄存器窗口**，
MPHY 控制块就在 UFSHCI 窗口内。因此 MT6985 那套 `wr(ao,...)`/`wr(pdn,...)`
的路由在 gold 上不成立。

## 2. 为什么第一版是"继承 + 只读校验"

stock bootloader 为了读取 boot 镜像**已经初始化过这条 UFS 链路**。YukinoXNU 的
通用栈设计也是继承式的：

- `lk_ufs_snapshot()`：只读寄存器快照，不写、不发 UPIU
- `lk_ufs_open_inherited()`：**通用栈自己完成队列接管**（关闭中断、清 UTRL/UTRD
  基址、轮询队列空闲）
- 平台侧 `prepare` 的职责是**校验并报告**继承状态，而不是重新冷启动一条已经在跑的链路

所以本版 `platform/mediatek/MT6833/storage/ufs.c` 只做四件事：

| 函数 | 行为 |
|---|---|
| `mt6833_ufs_resources` | 从 FDT 精确校验 `mt8183-ufshci @ 0x11270000/0x2300` |
| `mt6833_ufs_legacy_mode` | 读 UFSHCI 版本，确认是 legacy UTRL 队列（≥3.0 的 MCQ 直接报不支持）|
| `mt6833_ufs_prepare` | 快照 → 校验"已使能 / 两队列就绪 / 无 pending doorbell"，读版本/MPHY/refclk 归档，**不写任何寄存器** |
| `mt6833_ufs_power` | 用标准 MIPI Unipro 属性（`PA_PWRMODE`/`PA_TXGEAR`/`PA_RXGEAR`/`PA_TXLANES`/`PA_RXLANES`/`PA_HSSERIES`）只读报告继承的链路，**不改 gear** |

失败时返回明确错误码（`LK_BLOCK_UNSUPPORTED` / `BUSY` / `IO`），真机日志里能直接看出
是哪一条前置条件不满足——而不是伪造成功。

## 3. 与通用栈的衔接

`application/xnu/kernel_storage.c` 的流程（未改动）：

```
lk_xnu_platform_ufs_prepare(COLD)      ← 我们实现
  → lk_ufs_open_inherited()            ← 通用栈接管队列
  → lk_ufs_nop()
  → lk_ufs_read_device_info()          ← 读设备描述符（spec/std/manufacturer/LUN）
  → lk_xnu_platform_ufs_power(gear)    ← 我们实现（只读报告）
  → lk_ufs_device_open(LUN)            ← 容量 + 逻辑块大小
  → GPT 校验 → 选根分区
```

也就是说：**如果真机上的继承状态是健康的，这条路径会自然走到"读容量 + GPT"**，
那就是里程碑 E 的第一个真实成果。

## 4. 后续（按依赖顺序）

1. **读容量与 GPT**：确认 `lk_ufs_read_device_info` + `lk_ufs_device_open` 在真机上的
   返回值（`yukino-ufs-gear=0` 可跳过改 gear，先用继承 gear）。
2. **冷初始化**：目前不支持——若继承状态不可用，需要实现 MT8183 家族的
   MPHY/refclk/HCI 上电序列（vendor `ufs-mediatek.c` 的 mt8183 分支）。
3. **写入**：`lk_ufs_device_enable_writes` 仅在选定根分区后、按指南要求经授权再开。

## 5. UFSHCI 实现要点（来自 UniXNU UFS 页，通用且适用）

这些在后续实现真实读写时要遵守（MT6833 也是标准 UFSHCI）：

1. **请求列表项 32 字节、两项共用一条 64 字节缓存行** → 放在写合并页，或每槽独占
   一行；否则清理一项可能把旧副本写回、覆盖相邻项的完成状态。
2. **只有 UTRD 中断位（dword 0 bit 24）置位的描述符才会置 UTRCS 并产生完成中断**；
   只开 UTRCE，按已清除的 doorbell 位定位完成的命令（同 Linux ufshcd）。
3. **小块命令**先轮询约 200 µs 再睡，避免睡眠开销大于命令本身。
4. 改链路前用 **DME_GET** 读 `PA_TxGear`/`PA_RxGear`/`PA_HSSeries`/`PA_PWRMode`。
5. LBA→字节一律用**实际逻辑块大小**；GPT 与根卷窗口边界分别校验。

## 6. 文件分层（重要：踩过一次链接错误）

`storage.mk` 把驱动拆成两个编译单元：

| 文件 | 编进 LK | 编进 XNU | 原因 |
|---|---|---|---|
| `storage/ufs_resources.c` | ✅ | ❌ | 用 `lk_fdt_identity_bus_resources()`，这是 **LK 专有** FDT API |
| `storage/ufs.c` | ✅ | ✅（映射为 `libkern/yukino/platform_ufs.c`）| 只有 link/power/prepare，不碰 FDT |

第一版把 `mt6833_ufs_resources` 和其余函数放在同一个文件里，结果 XNU 内核链接报：

```
Undefined symbols: "_lk_fdt_identity_bus_resources", referenced from _mt6833_ufs_resources in platform_ufs.o
```

MT6985 也是同样的拆法（`ufs_resources.c` 只在 `PLATFORM_SOURCES`，`ufs.c` 同时在
`PLATFORM_SOURCES` 和 `XNU_PLATFORM_SOURCES`）。

## 6.5 gold 真机探针实测值（本机既有记录，作为验证判据）

来源：`drivers/FIXES-2026-12-06.md:11-15`、`HANDOFF.md:70`、`drivers/SD-POWER-DIAGNOSIS.md:82`
（此前项目阶段在 gold 真机上读出的 UFS 控制器状态，非推测）：

```text
CAP   0x3587071f   VER 0x200   HCS 0x10f   HCE 0x1
UTRLBA 0x48489400   UTRLDBR 0x0   UTRLRSR 0x1
DME_GET result 0x0   （链路已建立）
```

对照本驱动的校验项：

| 校验 | 实测 | 判定 |
|---|---|---|
| `VER` 在 0x200–0x3ff | **0x200** | 通过（2.x，legacy UTRL）|
| `HCE & 1` | **0x1** | 通过（控制器已使能，LK 没关）|
| `HCS & 3 == 3`（DP\|UTRLRDY）| **0x10f** 低 2 位 = 3 | 通过 |
| `UTRLDBR == 0`（无在飞请求）| **0x0** | 通过 |
| `CAP & (1<<24)`（64 位寻址）| 0x3587071f 命中 | 支持 |
| DME_GET 链路 | **result 0x0** | 链路已建立 |

**结论**：gold 上这条链路的状态满足本驱动的全部前置条件，真机应能通过
`mt6833_ufs_prepare` 并被通用栈 `lk_ufs_open_inherited` 接管。

独立交叉验证：`xnu-kernel-mtk-helio-main/devices/gold/board.toml` 记录
`fb_base 0x73c10000`、`fb_pitch 4352`、`1080×2400`、`ramoops console_size 0x40000`，
与我们 LK 侧读 OVL0_2L 得到的结果**完全一致**。

## 6.6 本机已存在的 gold 专用 UFS 代码（重要参考）

路径：`/home/builder/hakios/xnu-kernel-mtk-helio-main/loader/{ufs_probe.h,ufs.h,ufs_test.h}`
（此前阶段为 gold 编写，并用于产出上面那组实测值）。

**MTK 私有寄存器（gold，均在 `0x11270000` 窗口内）**

| 名称 | 偏移 |
|---|---|
| `XOUFS_CTRL` | `0x140` |
| `REFCLK_CTRL` | `0x144` |
| `MPHYCTRL` | `0x2200` |
| **`HW_VER`** | **`0x2240`** |
| `UFS_PROBE_REG` | `0x22C8` |
| UNIPRO 视图基址 | `0x1127FC00` |

本驱动目前读了 `0x144`（refclk）与 `0x2200`（MPHY），与上表一致；后续可补读
`XOUFS_CTRL`/`HW_VER` 以增强日志。

**一条已在 gold 上验证过的 READ(10) 路径**（`ufs.h`）：直接复用 LK 留下的队列
（`UTRLBA`），在 slot 0 构造 *UTP Transfer Request Descriptor(32 B) + Command UPIU(32 B)
+ PRDT*，写 `UTRLDBR` bit0 触发，轮询完成，再查 UPIU 第 6 字节响应是否为 0。
这与通用栈 `lk_ufs_*` 的做法一致，可作为真机排错时的对照实现。

**证据冲突及裁决**

`ufs_probe.h` 把 `UTRLRDY` 写成 `0x800`（bit 11），但实测 `HCS = 0x10f` 的 bit 11
并未置位，若采信则队列"未就绪"，与同批记录的 `UTRLRSR = 0x1`（队列正在运行）矛盾。
按 **UFSHCI 规范（HCS bit0=DP、bit1=UTRLRDY、bit2=UTMRLRDY、bit3=UCRDY）**、
以及**参考项目在真机跑通的驱动同样用 bit0/bit1**，判定 **UTRLRDY = bit 1**。
实测 `0x10f` 的 bit0/bit1/bit2/bit3/bit8 全为 1 —— 与"链路已建立、队列已就绪"吻合。
本驱动采用的即是 bit 0 / bit 1。

**另一处不确定性**：`ufs.h` 注释称"LUN 0 是本机主 LUN"，而 xaga 的实测经验是
**分区表头在 LUN 2**。gold 的 GPT 究竟在哪个 LUN **仍未确定**，后续读取时应按
`2, 0, 1, 3..7` 顺序探测，而不是假定 LUN 0。

## 7. 已完成的验证

- **LK 编译**：`storage/ufs.c` + `storage/ufs_resources.c` 通过 `-Wall -Wextra -Werror`
- **通用栈**：`CONTROLLER_MODULES += ufs` 已启用，`lk_ufs_uic`/`lk_ufs_snapshot` 链接解析
- **内核侧**：`xnu_storage.c` 转调 `mt6833_*`，`platform_ufs.c` 映射已加入
- **尚未真机验证**：所有返回值都依赖设备上继承的 UFS 状态

## 8. 过程中的一个判断错误（记录以免复发）

早期我用 `wsl ... bash -c '...; echo rc=$?'` 读构建结果，但 PowerShell 会先把 `$?`
展开成自己的布尔值，于是打印出 `rc=True`——**那不是 bash 的退出码**。真实结果应以
产物时间戳与 `build.json` 的 `success` 字段为准。后续脚本已改为写 `.rc` 文件。
