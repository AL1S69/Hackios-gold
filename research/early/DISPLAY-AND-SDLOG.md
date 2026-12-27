# 显示与 SD 内核日志（状态更新：2026-12-18）

## 显示路径：参照 Xaga，不用自制面板驱动

| 层 | gold 当前事实 | 状态/注意事项 |
|---|---|---|
| 面板/DSI 时序 | loader/LK 初始化；loader 交给 XNU 的 framebuffer 为 `0x73c10000`、1080×2400、stride 4352 | 已由项目 loader 日志/源码确认；并非证明 Apple UI 可以持续扫描 |
| 用户态显示 | `MiniIOMobileFramebuffer` / iOS compositing 需要可用 GPU 后端 | 仍是另一个未完成工作，不应和 SD 日志故障混为一谈 |
| GPU | `redwood_adreno.c`、`redwood_mali.c` / RedwoodGPU IOKit 服务存在 | 驱动存在不等于启动/提交/同步/display scanout 已实机验证 |
| CPU fallback | 仅用于诊断/显示引导日志，不可替代完整 iOS GPU 合成 | 另行实现及验证；本次 SD logging 不宣称解决 GPU 黑屏 |

若当前内核启用 fbcon，日志字符写入 loader framebuffer；否则 console 仍走 XNU console 输出。不要把“面板初始化已完成”写成“iOS GPU 显示栈已可用”。

## SD 内核日志：根因与新方案

### 旧 logger 为什么没产出可用日志

这是源码/协议直接支持的故障路径，不只是卡速或“也许卡没准备好”：

1. **CMD13 参数错误**：旧 `sdlog_probe()` 对 CMD13/SEND_STATUS 写 `SDC_ARG=0`。SD 状态命令须带 CMD3 分配的 RCA（`RCA << 16`）；旧驱动没有把 RCA 暴露给独立 logger。因此常见结果是探测失败并关闭 logger。
2. **共享 MSDC1 无总线所有权**：SD root `sd_strategy()` 在自己的 `sd_lock` 内操作 MSDC1；旧 logger 另行直接写同一组 CMD/FIFO/INT 寄存器、不拿该锁。并发 root 读与 logger 写会互相踩寄存器/状态。
3. **在 `_cnputc()` 同步写卡**：每个字节进入 `_cnputc()`；512 字节满时在 console 调用路径轮询 CMD24/FIFO，可能阻塞、重入或卡住 panic/debugger 输出。该行为也会让日志功能反过来破坏启动。
4. **无一致恢复格式**：旧格式无 magic、版本、sequence、CRC 或提交头；部分 sector 不会被 flush；读回原始 LBA 时无法区分有效日志和旧卡数据。
5. **初始化过晚**：旧 `redwood_input_init()` 位于 `vfs_mountroot()` 返回以后，SD root/APFS mount 读阶段的早期日志已错过。新 worker 改由 `redwood_sd_root()` 在识别 SD 后启动，console hook 则从内核早期就只把字节暂存 RAM。
6. **物理布局需谨慎**：源代码规划日志区从 LBA `0x3800000` 起、16 MiB，预期在系统镜像 `0x3000000` 之后；实写前仍须确认真实卡容量、loader/Android 的分区和保留区布局及 LBA 单位。此改动不改 GPT/分区表，且不会自动刷机。

旧 logger 的“挂载/探测一定成功”或“全量 kprintf 已持久化”并未由旧实现证明。此前 Android 对旧日志区的读取未发现可辨识 kernel 字符串，因此不能声称旧方案实际写出过日志。

### GOLDSD06 新方案（源码已写，实机尚未验证）

- console hook 仅 try-lock RAM ring（1 MiB），锁忙则计数丢字节；不触碰 SD，不等待，不分配内存。
- `redwood_sd_root()` 确认 SD 卡已识别、选中后（APFS mount 之前）启动 delayed worker。worker 与 `sd_strategy()` 共用 `sd_lock`。
- MSDC 写路径使用已识别 RCA；检查 CMD24 传输完成并通过 CMD13 检查 READY_FOR_DATA + TRAN。
- 日志区域：LBA `0x3800000`、16 MiB；两个 header sectors 交替写入，header 有 magic/version/boot id/session slot/sequence/CRC。
- 剩余空间按 1 MiB boot session slot 轮转；最多保留 15 个 slot（新 slot 覆盖最旧 slot）。每个 slot 的完整 sectors 与两个 partial-tail scratch sector 分离，避免提交未完成数据。
- worker 按有限批次写入完整 sector；只有所有先前完整 sector 都已落盘后，才允许提交该连续前缀末尾不足 512 bytes 的 partial tail。tail 使用两个 scratch sector 交替，header 记录精确 committed length。断电一致性依赖设备完成报告；软件不宣称等同于有电容保护的 fsync。
- 写失败关闭 logger，不关闭/破坏 SD root 的 `sd_card_ready` 状态，不从 console 路径重试硬件写。
- header 和 data area 独立于 APFS image 的布局仍需设备上验证；不修改分区表。

### 主机端 pull / decode

需要 Android 已启动且 adb root 可用；脚本会读取原始 16 MiB 区域到临时文件，再解码最新 CRC-valid header：

```powershell
.\scripts\pull-gold-sdlog.ps1
```

也可手动从设备读取：`skip=58720256` sectors（十进制 `0x3800000`），`count=32768`，`bs=512`，然后：

```sh
python3 scripts/read-gold-sdlog.py sdlog-area.bin gold-sdlog.txt
```

decoder 会在没有有效 GOLDSD06 header、文件短读或 CRC 错时明确报错，不会把原始卡上的 JPEG/旧数据误当日志。解析器使用 synthetic tests 覆盖新旧 header 选择、部分尾部恢复、torn header fallback 和无效区域拒绝。

## 构建/验证状态

- 当前源码已在明确设置 `XNU_SRC=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2` 后构建成功（`RC=0`，产物 `mach.development.bcm2837`；`redwood_emmc.o` 时间晚于源代码修改）。输出有 XNU export-symbol warnings，build 配置将相关 symbolset 检查标记为 ignored；没有新的 logger compile error。
- 最新 kernel SHA-256：`ec0cd6157515f3299ba924b5f423862da9fb48e33d237040cc7078b1171ad09b`。源码 SHA-256：`38dbfe32610fd57791f57665890f4ace85250fa53871cbdd571bc8d5ef7e6502`。
- Decoder synthetic tests 已通过：最新 header 选择、partial tail 恢复、torn-header fallback、空 session 与无效区域拒绝。
- 未刷入手机，不自动刷机，不改分区表。**构建通过不等于设备验证通过；当前不建议直接用于关键启动测试**，因为仍需审查 boot-session slot 重用以及并发/断电行为。
- 若进入下一轮上机验证，优先用可恢复的测试镜像/备份流程、保存原始 16 MiB log area、确认卡容量和日志范围，然后验证 header CRC、首段 log、root 并发读、断电/重启恢复；不要在没采日志前强制断电。
