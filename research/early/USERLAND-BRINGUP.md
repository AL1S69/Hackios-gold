# gold 用户态构建（里程碑 E/F 的离线第一步）

> 目标：按 YukinoXNU 指南 §11「先让自编译的最小 PID 1 证明内核、根文件系统和
> 基础系统调用可用」，在**不依赖 UFS、不需要真机**的前提下产出完整的用户态启动件。

## 1. 为什么可以不用 UFS

内核已经带了这些 common 补丁：`0017-mockfs-ramdisk-root`、
`0021-builtin-ram-root-services`、`0023-builtin-hfs-root`、
`0030-native-ios-root-executables`。因此有两条根路径：

| 引导参数 | 根来源 | 依赖 |
|---|---|---|
| `rd=yukino0` | UFS 块设备（`yukino_storage_rootdev`）| **需要 UFS 驱动**（未实现）|
| `rd=md0` + `yukino-test-init=1` | `/chosen/memory-map` 的 `RAMDisk` | 只要 LK 提供 ramdisk |

数据通路（全部已在源码中确认）：

```
payload 内 ramdisk
  → LK prepare.c:105 发布 /chosen/memory-map RAMDisk = {phys, size}
  → XNU IOKitBSDInit.cpp  mdevadd() → /dev/md0
  → rd=md0 → 挂 HFSX 卷 → exec /sbin/launchd
```

所以用户态可以**先于** UFS 驱动启动，这正是指南规定的顺序。

## 2. 已构建的产物

| 文件 | 大小 | sha256 |
|---|---|---|
| `pid1-launchd`（自编 PID 1）| 32,936 B | `4be3a341…` |
| `root.hfs`（HFSX 根镜像，33 MiB）| 34,603,008 B | `b6980596…` |
| `xnu-payload.bin`（YUKXNU01，内核+根）| 46,266,216 B | `234283a2…` |
| `gold-lk-boot-v4-userland.img`（boot 镜像）| 67,108,864 B | `27b87536…` |

位置：`out/xiaomi-gold/candidates/1b191cb/xnu-userland-first/`

## 3. 最小 PID 1 的实现

**为什么自编**：苹果的 `launchd` 依赖 dyld、共享缓存与完整 iOS 根，属里程碑 F 后期；
指南要求先用自编译 PID 1 证明内核路径可用。

- 形式：**免 freestanding 的 arm64 Mach-O**，`MH_EXECUTE` +
  `LC_UNTHREAD`（入口 `_start` @ `0x100003f48`），不链接 libSystem
- 系统调用：`x16` = 调用号、`x0..x2` = 参数、`svc #0x80`
  （编号取自 `bsd/kern/syscalls.master`：exit=1、read=3、write=4、open=5）
- 行为：`open("/dev/console")` → 打印横幅 → 在 `read(0)` 上永久阻塞
  （PID 1 退出会导致内核 panic，所以必须常驻）
- 放在根镜像的 `/sbin/launchd`（XNU `load_init_program()` 的默认路径）

## 4. 关键参数选择

payload 命令行：`-v keepsyms=1 rd=md0 yukino-test-init=1`

- **不带** `yukino-ios-userland=1`：该开关启用 AMFI 权限策略
  （`yukino_amfi.c` 注释明确 "Disabled unless yukino-ios-userland=1"），
  而本测试 PID 1 按设计不签名。
- 不带 `yukino-root-partition`：RAM 根不使用块分区。

## 5. 已完成的验证（均为离线，可复现）

| 检查 | 结果 |
|---|---|
| PID 1 Mach-O 形状 | `Mach-O 64-bit arm64 executable`，`MH_EXECUTE`，`LC_UNIXTHREAD`，入口 `_start` |
| HFSX 镜像 | `fsck.hfsplus -f -n` → **"The volume YukinoRoot appears to be OK"**，大小写敏感 |
| `/sbin/launchd` 读回 | 与源文件**逐字节一致** |
| payload 容器 | `YUKXNU01`，`kernel_sha256` / `ramdisk_sha256` 与输入一致 |
| payload 内嵌 | 在 `lk.bin` 偏移 `0x6e100` 找到完整容器 |
| boot 镜像解压 | gzip 解压后与 `lk.bin` **仅 1 字节不同**（offset 10，落在 `text_offset`，即 v4 packer 把 `0x80000` 置 0 的既定行为）|
| loader 容量 | kernel 槽压缩后 **4.34 MiB**，远低于厂商 loader 约 15 MiB 的上限 |

## 6. 与 UniXNU「开发驱动」页的对应

该页把驱动分三层：UEFI 驱动 / 内置 XNU 驱动（静态归档）/ kext。
我们的 LK 路线没有 UEFI 层，对应关系如下：

| UniXNU 层 | 我们的对应物 | 现状 |
|---|---|---|
| UEFI 驱动（XNU 之前的显示/输入/存储）| **LK 内的 device/platform 代码** | 显示 ✅、按键部分 ✅、存储 ⬜ |
| 内置 XNU 驱动（provider 匹配 `IOPlatformDevice`）| `platform/mediatek/MT6833/xnu/*.c` + ADT 节点 | 已按"板级主动启动的服务"实现（该页 §3 允许：板级主动启动的服务由板级初始化显式调用）|
| kext | 暂不需要 | — |

因此 gold 的下一批驱动按该页的依赖顺序是：**UFS 存储** →
再显示/输入的真实实现（当前是诚实骨架）。

## 7. 仍需真机才能确认的事

1. RAM 根能否真正挂上（`rd=md0`）——依赖 LK 的 `RAMDisk` 属性与 XNU 的 mdev 路径，
   两者都已按源码核对，但未在设备上执行。
2. 未签名 PID 1 能否被 exec（AMFI 关闭时应当可以，需实测）。
3. 显示格式：ADT 发布 ARGB8888，若颜色异常需复核。

## 8. 复现命令

```bash
./scripts/build-minimal-pid1.sh        # 汇编+链接 PID 1
./scripts/build-hfs-root-image.sh      # 建 HFSX 根镜像并校验
./scripts/pack-userland-payload.sh     # 打包 YUKXNU01（含 ramdisk）
./scripts/build-userland-boot.sh       # 生成 boot 镜像
./scripts/verify-userland-delivery.sh  # 交付核验 + 固化候选
```
