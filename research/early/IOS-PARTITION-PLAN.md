# 仓库的 iOS 分区方案 · gold 实测结论

时间：2026-12-13 00:05

## 仓库到底怎么给 iOS 划分区（已核实，不是 cust）

| 项 | 仓库做法 |
|---|---|
| 分区名 | **`iosroot`**（APFS `System` 卷）+ **`iosdata`**（4 GiB，`/private/var`）|
| 类型 GUID | `7c3457ef-0000-11aa-aa11-00306543ecac`（APFS container）|
| 划区工具 | **`tools/userdata-carve.py`** + 手机端 **`tools/android/f2fs-resize`**（源码，可自编）|
| 流程 | ① 用 Android 内核 `F2FS_IOC_RESIZE_FS` **把 userdata 的 f2fs 就地缩小** ② 重写 GPT 两份副本，把缩小后腾出的空间建成新分区 ③ `root_apfs=ufs_iosroot` 由内核原生 UFS 驱动直接挂载 |
| 硬性前提 | 新边界之后的 f2fs segment **不能有任何有效块**，否则工具拒绝 |

`tools/userdata-carve.py` 在 gold 上可直接用（GPT 两份副本校验通过），只需两处小适配：
- 允许 userdata 不是最后分区（gold 后面有 `flashinfo` 16 MiB）
- `new_last = min(last_usable, flashinfo.first - 1)`

适配版已存于 `/tmp/carve-gold.py`（未提交到仓库）。

## gold 实测：当前**无法划区**，原因明确

```
f2fs: 28,080,120 blocks, main area from block 117,760,
      54,613 segments of 512 blocks (2 MiB each)
the last segment holding data is 54,612     ← 最后一个 segment 就有数据
→ 3 GiB 探测：尾部 1,239 个 segment 全部有数据，拒绝
```

- userdata 已用 100 GB / 107 GB，**数据一直写到文件系统最后一个 segment**
- 删掉我们自己的 7 GB 测试文件后（空闲 7.6 GB → 14.7 GB），**最后一个有数据的 segment 仍是 54,612**
- `gc_urgent` + `fstrim` 也没有把尾部数据搬走

f2fs 是日志结构，尾部 segment 的数据只有在**被删除或被 GC 迁移**之后才会空。
所以要么让这部分数据搬走，要么 userdata 接近空（工厂重置）。

## 三条可行路径（按成本排序）

| 路径 | 需要做的事 | 成本 | 风险 |
|---|---|---|---|
| **A. 让 f2fs 腾出尾部** | 腾出大量空间 + 触发整卷 GC/defrag，把尾部 segment 清空；再跑 carve | 多次尝试、不确定 | 低（只读探测）|
| **B. SD 卡分区** | 卡已插（29.1 GiB，Android 挂载中，`p1` 占满）→ 重新分区留 4 GiB raw；但 loader 要新写 **I2C+MT6360 LDO、MSDC SD 初始化、loader page 邮箱服务** | 数天 | Android 零风险 |
| **C. 重置 userdata** | 清空后划区最干净 | 用户数据全丢 | 高（用户决定）|

## 无论哪条路径，都还差的最后一环

仓库的内核靠 **loader page**（`ufs_page->part[]` 的名字/起始 LBA/块大小）才知道 `iosroot` 在哪。
我们的 loader 还没发布这个页（内核日志里的 `bootloader said 'no part'` 就是它）。
所以划完区之后仍需：**loader 发布分区表页** → 内核 `root_apfs=ufs_iosroot` 挂载。

## 已验证可用的资产

- `system.apfs`（2,527,547,392 B，sha256 `fe96f168…`）已验证完整，PC 上有主副本
- `root.apfs`（4 MiB，`/sbin/init`）、`boot.apfs`
- gold 内核 `mach.gold.bcm2837`（keys 修复版，sha256 `0f3c68c5…`）
- loader `mtkloader.bin`（UFS run 表 + 双 ramdisk 发布已实现）
- 712 段 extent 表 `logs/system-apfs-runs.bin`
- 小镜像路径已证明**能跑到用户态**（stage0 成功 exec）
