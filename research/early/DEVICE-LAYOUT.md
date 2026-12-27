# gold 存储布局实测（2026-12-12，真机只读读取）

## 磁盘

| 项 | 值 |
|---|---|
| 整盘设备 | `/dev/block/sdc` |
| 容量 | 249,921,536 × 512 B = **119.2 GiB** |
| **逻辑块大小** | **4096 B** |
| GPT 扇区 | 4096 B（header 在偏移 4096）|
| first_usable_lba | 34（× 4096 B）|
| last_usable_lba | 31,240,183 |
| 分区数 | **67**（GPT 共 128 槽）|

## 关键分区

| 分区 | 起始 LBA | 大小 | 说明 |
|---|---|---|---|
| `boot_a` | 163,840 | 64 MiB | 我们的测试目标 |
| `boot_b` | 303,104 | 64 MiB | **绝不碰**（Android 回退）|
| `boot_para` | 230,016 | 26 MiB | |
| `super` | 927,744 | 8,704 MiB | Android 动态分区 |
| `cust` | 351,488 | 2,048 MiB | 地区定制文件 |
| `rescue` | 875,776 | 128 MiB | |
| `userdata` | 3,155,968 | **109,687 MiB（107 GiB）** | f2fs，挂 `/data` |
| `flashinfo` | 31,236,088 | 16 MiB | 盘尾最后一个分区 |

## 空闲空间：**没有**

按 GPT 计算，所有 LBA 区间首尾相接，**不存在 ≥64 MiB 的未分配间隙**。

## userdata 现状（B 方案唯一可用的落点）

| 项 | 值 |
|---|---|
| 文件系统 | **f2fs**（`/dev/block/sdc66`）|
| 总容量 | 112,318,432 KiB ≈ **107.1 GiB** |
| 已用 | 105,123,524 KiB ≈ 100.2 GiB |
| **可用** | **7,194,908 KiB ≈ 6.86 GiB（94% 已用）** |
| f2fs 特性 | `extent_cache`、`inline_data`、`inline_dentry`、`background_gc=on`、`discard` |

## 这对 B 方案意味着什么

1. **无法新建 GPT 分区** —— 盘已满，除非缩小 userdata；而 f2fs **不支持缩容**。
2. **只能把 iOS 根放在 userdata 内的大文件里**，读它的物理 extent。
3. 空间很紧：参考项目的 `system.apfs` 是 **2.5 GB**，放进 6.86 GB 后 Android 只剩约 4.3 GB。
   他们的 `/private/var` 持久化还要 4 GiB（2×2 GiB 槽），第一版应改用**内存文件系统**（他们 H53 的做法）。
4. **f2fs 风险**：`background_gc` 可能搬动文件的物理块。虽然 GC 通常不搬活跃段，但 94% 使用率下会频繁 GC。
   缓解办法：每次启动前在 Android 侧重读 extent（f2fs 支持 FIEMAP），把结果交给 loader。

## 三条可选路线

| 路线 | 优点 | 缺点 |
|---|---|---|
| **① userdata 内大文件 + extent** | 真·零破坏，Android 完全无感 | 仅 6.86 GB；f2fs GC 可能搬块，需每次重读 extent |
| **② 复用 `cust`（2 GiB）** | 独立分区、无 GC 风险 | 2 GiB 可能装不下 iOS 16 根；会破坏地区定制功能（可恢复） |
| **③ 用 microSD** | 完全独立、零风险、空间大 | 需要内核里有 SD 驱动（目前没有）；速度慢 |

## 结论

- 走 **①**：在 `/data` 放一个约 3 GiB 的文件，iOS 根卷写进去，启动前在 Android 侧用 FIEMAP 读出 extent 交给 loader。
- `cust`(②) 和 SD(③) 作为空间不够时的备选。

## 七、extent 实测（已在真机验证）

写了一个 4 KB 的静态 ARM64 裸系统调用工具（`scripts/extents.c`，4,232 B ELF），
推入 `/data/local/tmp` 跑 FIEMAP：

**刚写完未 sync：**
```
L0 P0 N100000 [LAST]      ← physical=0，数据还在页缓存（delalloc）
```

**sync 之后：**
```
L0       P12a72c4000 N13c000 [-]
L13c000  P12a9a00000 N2c4000 [LAST]
count 2   contiguous no
```

结论：

1. **f2fs 的 FIEMAP 可用**，`P` 是**字节**偏移（÷4096 = 4K LBA）。
2. **必须 `sync` 之后**才能读到真实物理块。
3. 一个 4 MiB 文件就分成 **2 段不连续** extent —— 所以 loader/内核的块层必须支持
   **run 列表**（多段映射），不能假设连续。
4. `rescue` 分区**被 Android 挂载使用**（首 4K 有非零结构），不适合当 extent 交接区；
   `cust`/`misc` 同理有用途。

### 交接方式（不需要额外分区）

把 **extent 表直接嵌进 boot_a 的 payload**：

```
Android: dd 建文件 → sync → extents 工具读出 run 列表
PC:      把 run 列表打进 boot 镜像（loader 内嵌表）
刷 boot_a → loader 按表把 run 拼成一个块设备 → XNU 挂 APFS
```

因为 extent 可能被 f2fs GC 改变，每次启动前重新读表并重刷 boot_a。
小镜像（约 18 MB）刷入只需几十秒，bring-up 阶段可接受。
