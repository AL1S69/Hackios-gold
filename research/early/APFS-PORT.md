# 只读 APFS 移植（B 路，里程碑 F 的前置）

## 1. 为什么必须做

iOS 的根卷与数据卷都是 **APFS**。我们的 XNU 构建原本只有 `YUKINO_HFS` + `MOCKFS`，
没有 APFS——所以 `rd=yukino0` 或任何 iOS 根卷路径都无法成立。

参考项目 `SLNeko-XNU`（xaga / MT6895）提供了一套**独立的只读 APFS 实现**，
并已在真机上挂载 iOS 16 的 `System` 卷（`apfs: volume 0 "System" ... 45592 files`）。

## 2. 来源与许可

- 来源：`SLNeko-XNU/xnu/files/bsd/miscfs/apfs/`（`Xaga` 分支）
- 该模块是独立实现，不复制 Apple 代码：`apfs_lib.{h,c}` 是纯格式层，可在主机上
  对照真实镜像测试（他们自带 `tools/apfs/run-tests.sh`）
- 上游声明：XNU 派生补丁遵循 APSL-2.0，其余文件（含本模块）除文件头另有说明外
  MIT。移植保留原始文件头。
- 记录在 `platform/common/apfs/PROVENANCE.md`

## 3. 落地方式（不改上游源码）

| 内容 | 位置 |
|---|---|
| 模块源码（31 文件 / 580 KB）| `platform/common/apfs/`（新增文件）|
| 源码映射 | `platform/common/apfs/apfs.mk`（自动生成）：把每个文件映射到 `bsd/miscfs/apfs/<同名>`，使 `<miscfs/apfs/apfs.h>` 的包含路径与上游一致 |
| 构建接线 | `platform/common/xnu/8796/0060-read-only-apfs.patch`（第 60 号补丁）|
| 构建包含 | `devices/mediatek/xiaomi-gold/device.mk` 中 `include platform/common/apfs/apfs.mk` |

## 4. 0060 补丁改了什么（4 个文件，130 行）

| 文件 | 改动 |
|---|---|
| `bsd/conf/files` | 加入 7 个模块源文件，均标 `optional apfs` |
| `config/MASTER` | 加入 `options APFS`（全局，与 `MOCKFS`/`YUKINO_HFS` 同级）|
| `bsd/conf/Makefile.arm64` | `apfs_deflate.o_CFLAGS_ADD += -idirafter $(shell $(CC) -print-resource-dir)/include`（内嵌 libdeflate 的 arm 头文件需要编译器自带的 `<arm_acle.h>`/`<arm_neon.h>`）|
| `bsd/vfs/vfs_conf.c` | ① `apfs_vfsops`/`apfs_mountroot` 外部声明；② `FT_APFS = 0x61706673`；③ vfstable 条目（`MNT_LOCAL | MNT_RDONLY`，置于 `MOCKFS` 之前，因为 mockfs 会接受任意设备）；④ `apfs_vnodeop_opv_desc` 声明与注册 |

**为什么必须排在 mockfs 之前**：`mockfs` 是"最后的兜底"（接受任何根设备）；
apfs 挂载非 APFS 设备时应返回 `EINVAL`，让 `vfs_mountroot()` 继续尝试下一个。

## 5. 验证状态

| 项 | 状态 |
|---|---|
| 补丁顺序 | ✅ 干净应用：fresh tree + 0001..0059 + **0060** = 60 个补丁全部成功 |
| 接线落地 | ✅ 验证树中 `bsd/conf/files` 有 7 条 apfs、`config/MASTER` 有 `options APFS`、`vfs_conf.c` 有 `FT_APFS`/vfstable/opv 注册 |
| 构建变量 | ✅ `make` 变量中已带 31 个 `platform/common/apfs/` 文件 |
| **编译** | 🔄 进行中（参考模块来自 8796.121.2，我们是 8796.141.3，接口差异待暴露）|

## 6. 预期会遇到的接口差异（来自参考项目的补丁）

参考项目的 APFS 依赖它自己给内核打的辅助补丁，我们的树没有这些，可能需要适配：

1. **线程运行时间统计**：`apfs_vnops.c` 用了 `apfs_ticks()` 一类的辅助（参考补丁在
   `osfmk/kern/thread.c` 加"当前线程可运行/已运行时长"）。若不补，编译会报未声明。
2. **`decmpfs` 解压钩子**：iOS 大量文件是 decmpfs 压缩，参考补丁改了
   `bsd/kern/decmpfs.c`；我们的树有该文件但未打对应补丁。
3. **`buf`/`disk` 接口**：`apfs_store.c` 通过设备 vnode 读块，141.3 的相关签名可能变化。
4. **`VFSATTR_*` 宏**：`apfs_vfsops.c` 的 getattr 部分依赖属性接口，版本间有差异。

处理原则：**只改我们自己的映射文件**（在 `platform/common/apfs/` 内就地适配），
或新增我们自己的补丁；**不改上游源码、不动 0001–0059**。

## 7. 后续

1. 编译通过 → 在内核里注册可用（`apfs` 出现在 `vfsconf`）
2. 需要块设备来源：`apfs_mountroot()` 要能拿到根设备——与 UFS 驱动衔接
3. 用参考项目的 `tools/apfs/mkapfs.py` 造测试镜像，做成 ramdisk 先验证挂载
   （比等闪存分区更快得到"APFS 能挂"的证据）
