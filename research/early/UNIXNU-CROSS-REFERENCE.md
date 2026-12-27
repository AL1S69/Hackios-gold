# UniXNU 文档对照记录（第二参考，第一指南仍是 YukinoXNU）

> 阅读时间：2026-12-12。来源 <https://unixnu.com/zh/porting/> 及其子页。
> **身份说明**：YukinoXNU 移植指南仍是第一参考；本文只记录 UniXNU 站点中
> 与当前 gold 移植工作可对照、可采纳的部分，不改变既有技术路线。

## 1. 两个项目的本质区别（决定了我们不能改用 UniXNU）

| | YuninoXNU（当前路线）| UniXNU |
|---|---|---|
| 启动链 | 原厂 bootloader → **自有 LK** → XNU | 原厂 bootloader → BootShim → **Mu-Silicium UEFI** → UniXNU.efi → DarwinBoot → XNU |
| 前提 | SoC 可由自制 LK 接管 | 需要该 SoC 有可用的 Mu-Silicium UEFI 固件 |
| 对 gold 的可用性 | ✅ 已证成（LK 能跑、屏幕能出字）| ❌ MT6833 没有 Mu-Silicium 支持 |

**结论**：UniXNU 的**路线**不适用于 gold（无 UEFI 固件），但其**方法论与
驱动经验**高度可复用，尤其 bring-up 验证顺序、日志分层、UFS 与输入的实现细节。

## 2. 已读页面

| 页面 | 关键内容 |
|---|---|
| `/zh/porting/` 欢迎 | 六层架构：BootShim / UEFI / 启动管理器 / 加载器 / 内核 / 用户态 |
| `/zh/porting/steps` | 八步移植流程；每步写明"结果" |
| `/zh/porting/bring-up` | **7 个启动阶段**与每阶段的可见结果、失败隔离表 |
| `/zh/porting/log-capture` | 日志分层：固件二维码 → 内核串口/屏幕 → 持久化区域 |
| `/zh/porting/drivers` | 驱动接口五要素（硬件/传输/内存/OS/构建）+ 硬件依赖顺序 |
| `/zh/porting/platform` | CPU/中断资源清单、E/P 簇、DMA 与 SMMU、块设备与 OS 服务 |
| `/zh/porting/display` | 先读固件扫描输出状态；帧缓冲 BGRA；面板自刷新无需 start |
| `/zh/porting/ufs` | UFSHCI 请求列表/缓存行、UTRD 中断位、轮询策略、DME_GET |
| `/zh/porting/input` | 传输/传感器协议、HID 报告、按键用 report 2 的 Power/Vol± 位 |
| `/zh/guide/debugging` | **入口色条与入口探针**、reset-delay 判定 MMU 已开、panic 屏幕、拍照规范 |
| `/zh/reference/troubleshooting` | 构建/IPSW/启动三类现象表；早期启动检查 |

## 3. 与我们当前进度直接对应的技术（可采纳）

### 3.1 入口诊断：色条 + 探针（最有价值）

UniXNU 在无法绘图阶段的证据链：

| 色条 | 含义 |
|---|---|
| 绿 | 加载器已退出 boot services，即将跳转内核 |
| 蓝 | 内核入口代码已执行，MMU 仍关 |
| 品红 | 内核到达打开 MMU 之前的位置 |
| 无色条 + `reset_delay` 后自动重启 | **MMU 已成功打开**（PSCI SYSTEM_RESET）|

**我们的等价物**：YukinoXNU 已有 `xnu_early_trace`（回调 + `lk_xnu_trace_build`），
把 stage 文本直接画到他 framebuffer；`trace_io` 也已为 gold 实现（校验 OVL 两实例后
发布 OVL0_2L 窗口）。这比色条信息量更大（能打印 stage 号与 ESR/ELR/FAR）。

**可补的一项**：XNU 侧"打开 MMU 后延时自动重启"的探针，能在没有串口/存储时
用"设备是否自行重启"回答"MMU 是否打开"。这需要给 XNU 打补丁，属里程碑 D 后期。

### 3.2 日志分层，与我们现状一致

UniXNU：固件菜单期用二维码导出 → 内核期用串口或**屏幕诊断** → 存储可用后持久化。

我们：LK 期用 ramoops/pstore（已验证可读回）→ 屏幕（已验证）→ 后续 UFS 可用再做持久化。
**一致**，且我们的 pstore 在"复位不断电"场景下已验证有效。

### 3.3 UFS 实现经验（里程碑 E 直接可用）

MT6833 的 UFS 是标准 UFSHCI（`mediatek,mt8183-ufshci`），以下经验通用：

1. **请求列表项 32 字节，两项共用一个 64 字节缓存行** → 在非一致性 stream 上
   清理一项可能把旧副本写回、覆盖相邻项的完成状态。必须放在写合并页，或每个槽独占一行。
2. **只有 UTRD 中断位（dword 0 bit 24）置位的描述符才会置 UTRCS 并产生完成中断**；
   只开 UTRCE，按已清除的 doorbell 位找完成命令（同 Linux ufshcd）。
3. **小块命令**：先轮询 ~200 µs 再睡，避免"睡眠开销大于命令本身"。
4. **改链路前用 DME_GET 读** `PA_TxGear/PA_RxGear/PA_HSSeries/PA_PWRMode`。
5. LBA→字节一律用**实际逻辑块大小**；GPT 与根卷窗口边界分别校验。

### 3.4 输入

按键走 HID report 2 的 Power / Volume Increment / Volume Decrement 位。
与 YukinoXNU 的 `lk_buttons_update` + `kernel_hid.cpp` 路径一致；
gold 的键源仍是 keypad 矩阵（音量下）+ PMIC（电源/音量上）。

### 3.5 迭代方式：`fastboot boot` 而不是写 flash

UniXNU 全程用 `fastboot boot <img>` RAM 启动，不写分区，因此**不动 boot_a**。
我们此前 `fastboot boot` 失败过（"Booting FAILED / Status read failed"），
但那次是链式镜像；**值得用本次的 bootstrap 镜像再试一次**——若成功，
则每轮测试都不再需要刷写与恢复，也不会丢 root。

## 4. 与我们判断一致 / 被其印证的点

- **一次只改一个变量**、记录"最后完成的阶段"——与我们踩坑后的做法一致。
- **先读硬件当前状态再改动**（显示：先读固件扫描输出）——我们正是读 OVL 寄存器。
- **面板自刷新时，flush/start 不是必需的**——印证 gold `present()` 是真实 no-op。
- **帧缓冲格式必须与硬件一致**，不要为通过检查而伪报格式（我们在 ADT 里
  发布 ARGB8888 是因为 MTK 32 位层内存序为 B,G,R,A，并已记录该判断依据）。
- **不能用"进入内核"一行日志当作内核已启动**——与 YukinoXNU 指南 §10 完全一致。

## 5. 需要留意的差异（避免误用）

- UniXNU 的补丁体系、`boot_args` 参数名、ADT 属性名与 YukinoXNU 不同，
  **不能把 UniXNU 的补丁或参数直接搬到 YukinoXNU**。
- 其 `gop-framebuffer`/`MobileFramebuffer` ABI 是 UEFI 方案专属，与我们 LK 无关。
- 其设备记录里的 SM8550 地址、SMMU stream、GENI 控制器等**与本机无关**。

## 6. 本轮据此产生的行动项

1. （已做）为 gold 实现 `profile.trace_io`——否则 `LK_XNU_BOOTSTRAP`+debug 下
   `prepare.c` 会以 "XNU early trace resources refused" 拒绝移交。
2. （待做）首次真机测试优先尝试 **`fastboot boot`**，失败再退回刷 `boot_a`。
3. （待做）UFS 驱动按 §3.3 的五条实现，尤其是请求列表的缓存行处理。
4. （待做）若 XNU 入口无输出，采用"stage 文本 + reset-delay"双证据判定
   MMU 是否打开。
