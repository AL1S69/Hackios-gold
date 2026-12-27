# 启动方式与参考仓库（xaga / SLNeko-XNU）的逐项对照

> 目的：说清楚"卡加载"到底卡在哪一层，以及"向仓库看齐"具体要补什么。
> 依据全部来自仓库源码/文档与本机实测日志，不做推测性结论。

---

## 1. 两条启动链的结构差异

### 参考仓库（xaga，MT6895）

```
LK/preloader → mtkloader (H53/H71)
                 ├─ 在 0x60000000 发布 loader_block 页（GPT 分区表 + 请求/应答 + 缓冲）
                 ├─ 传 boot-args：ufs_native=1 ufs=2 ufs_shared_pa=0x60000000 root_apfs=ufs_iosroot
                 └─ 8 核、无 watcher（XNU_CORES=8, XNU_WATCH_SECONDS=0, XNU_WDT_SECONDS=0）
        → XNU
                 ├─ redwood_ufshc.c 接管 LK 已初始化的 UFS 控制器（不复位、不 link startup）
                 ├─ redwood_ufs.c 用 loader_block 的分区表映射出 /dev/ufs_<分区名>
                 └─ apfs_mountroot 挂 ufs_iosroot 上的 APFS  →  /sbin/launchd
```

关键点：**根文件系统从 UFS 读**，吞吐是 UFS 级别（仓库驱动自带 benchmark，几百 MB/s 量级）。

### 我们（gold，MT6833）

```
LK/preloader → mtkloader（公开源码，8 核，无 watcher）
                 ├─ 不发布 loader_block 页（公开源码里没有这部分）
                 ├─ 只把 SD 卡上电 + mux 引脚，传 sd_root=1
                 └─ 跳 XNU
        → XNU
                 ├─ redwood_emmc.c 里我们自写的 SD 块设备（MSDC1，PIO）
                 └─ 从 SD 卡 LBA 0x3000000 上的 system.apfs 挂根
```

关键点：**根文件系统从 SD 卡读**，吞吐是 SD 级别（我们优化后 11–13 MB/s）。

---

## 2. 逐项对照表

| 项 | 参考仓库 | 我们 | 影响 |
|---|---|---|---|
| 根设备 | UFS（`ufs_iosroot` 分区）| SD 卡（LBA `0x3000000` 上的镜像）| **吞吐差一个数量级** |
| loader → 内核契约 | `loader_block` 页 @ `0x60000000`（分区表/请求/应答/缓冲）| 无（只传 `sd_root=1`）| 内核拿不到分区表，无法用 UFS |
| 内核 UFS 驱动 | `ufs_native=1` 接管控制器 | 代码**在**（含 `ufs_native_map_noservice()`），但**没人传参、没有页** | 差一个"通电"的开关 |
| 数据卷 `/private/var` | `iosdata` 分区 + 每 120 s 落盘 | 内存盘（每次启动重建）| iOS 设置/照片不持久 |
| 日志 | loader 把 HLOG logbook 写 `iosroot` 尾部预留区 | 旧版 `_cnputc` 同步 SD logger 已被 GOLDSD06 RAM-ring/worker/logger header 替代；构建通过，未上机验证 | 不能宣称两种 logger 都已可靠持久化 |
| 核数 | 8/8，无 watcher | 现在也是 8/8，无 watcher ✅ | 已对齐 |
| 看门狗 | `XNU_WDT_SECONDS=0` | `XNU_WDT_SECONDS=0` ✅ | 已对齐 |
| 显示模式 | `v_display=1`（`fbwidth/fbheight` 传给 iOS）| `v_display=1` ✅ | 已对齐；但我们没传 `fbwidth/fbheight` |
| 触摸 | Novatek（`touchscreen=3`）| Goodix GT9916R（`touchscreen=4`，缺固件）| 芯片不同 |
| GPU | Mali（panfrost + Metal 驱动）| `mali=1` 起不来（`MFG_ASYNC` 电源域）| 两边都是难点 |

---

## 3. "卡加载"最可能的三层原因（按证据强度排序）

### 3.1 单核 vs 8 核（已排除）

之前 `cpus=1`，`launchd` 之后几十个 daemon 只能串行拉起。现已改为 8 核（`XNU_CORES=8`、`cpus=8`、无 watcher）。

**实测结果：仍然卡住** → 说明不是核数问题。

### 3.2 存储延迟（部分解释）

- 我们实测：顺序读 11–13 MB/s，**随机 4 KB 读只有 630 KB/s**（日志 `32 MB in 5339 ms = 630 KB/s`）
- iOS 启动后期要读 **45,075 个文件的元数据**，几乎全是随机小读
- 按每次 4 KB 读 ~6 ms 估算：45,000 × 6 ms ≈ **4.5 分钟**，这段时间屏幕无任何输出
- 参考仓库从 UFS 读同样的元数据，单次延迟低一到两个数量级

**这是"看起来卡死"的最强解释**：不是死，是随机读慢。

### 3.3 GPU 缺失导致 CoreAnimation 退化（次要但真实）

```
mali: power domain MFG_ASYNC did not come up (status 0)
mali: step 1 of 6
```

按 `userland/src/inject.c` 的设计，此时 CoreAnimation 会退回**自己的软件渲染器**（能画，但慢）。所以 GPU 不是"卡住"的主因，但会让每一步都更慢。

---

## 4. "向仓库看齐"要补的三件事

### ① loader 发布 `loader_block` 页（核心）

- 位置：`0x60000000`（与仓库一致），布局 = `xnuloader/loader.c` 的 `struct loader_block`
- 内容：GPT 分区表（gold 的 67 个分区）、请求/应答槽、I/O 缓冲
- boot-args 追加：`ufs_native=1 ufs_shared_pa=0x60000000`
- 我们的 loader 已经会读 GPT（Android 回退需要），所以数据是现成的

### ② 让根镜像搬到 UFS 上（不改分区表）

不能新建 `iosroot` 分区，但可以：
- 把 `system.apfs` 作为 **`/data` 里的一个文件**（Android 侧写入）
- 内核通过 UFS 驱动读 `userdata` 分区，按文件的**物理 extent** 定位数据
- 这就是项目最早的原始设计（"镜像放 /data，按 extent 读"），当时失败是**loader 传的 runs 描述符不对**；现在改为内核自己解析 extents，风险低得多

### ③ 传 `fbwidth/fbheight`（小改动，对齐显示）

```
fbwidth=1080 fbheight=2400
```
让 iOS 侧知道面板尺寸，避免它按默认值排版。

---

## 5. 结论与建议

| 方案 | 工作量 | 收益 | 风险 |
|---|---|---|---|
| **A. 补齐 loader_block + ufs_native + extents 块设备**（对齐仓库）| 大（loader 页 + 内核 extent 解析）| 吞吐从 12 MB/s → UFS 级别，随机读延迟降 1–2 个数量级 | 中（内核 UFS 代码已在，需验证 gold）|
| B. 继续优化 SD（更大窗口/队列化）| 小 | 顺序读最多再 2×；**随机读改善有限** | 低 |
| C. 先把 GPU 修好（`MFG_ASYNC`）| 中 | 界面更快出现，但仍受存储限制 | 中 |

**建议顺序：A 优先**。原因：卡点在"45,000 个文件的随机读"，这是 SD 路径的结构性弱点，继续优化顺序读帮助不大；而 UFS 的随机延迟天生低。

---

## 6. 已知的确定性成果（不会回退）

- SD 直读 APFS、`BSD root: sd0`、iOS 用户态跑到 `launchd.ios` + backboardd
- SD 吞吐：4-bit + 自适应预取（顺序 11–13 MB/s，原 1.7）
- GOLDSD06 SD logger 源码已构建（持久化/恢复仍待设备验证）、8 核无 watcher、显示模式对齐仓库
- 内核已归档：`out-kernels/archive/mach.gold.2026-12-14-00-13.bin`（sha `99B79FB8…`）
