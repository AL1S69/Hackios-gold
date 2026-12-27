# gold（MT6833）用户空间 · 构建状态

更新时间：2026-12-06 07:50
上游：`oosexgang/hakios-xnu-kernel` @ `a962798418fa1ebaa06554a69955803860907c6b`（分支 `mtk`）
固件：iOS 16.5 **20F66**（iPhone10,3），与内核 Darwin 22.5.0 / xnu-8796.121.2 同代

## 一、两个根镜像（已完成，含 Sileo）

| 镜像 | 大小 | sha256 | 说明 |
| --- | --- | --- | --- |
| `root.apfs` | 4,194,304 B | `86007403b76b1f812a35b10b359258570526c3268a0e2dd659f93f29d68271a4` | 小根，`/dev/md1`，卷名 `redwood` |
| `system.apfs` | 2,527,547,392 B | `fe96f1685ea2afa47644d124c0ea5460574574974bb82a515f6f579b720078b1` | 系统根，`/dev/md0`，卷名 `System`，含 130 MB Procursus + Sileo |

构建命令（上游 worktree `~/hakios/original-mtk-20F66`）：

```sh
cd userland
PREBUILT=1 CHECK=1 SYSTEM=1 ./build.sh
# build.sh: the package manager's prefix: 130M as /jb (init puts it at /var/jb)
# mkapfs.py: system.apfs: 617077 blocks of 4096 bytes, 256 free
# rc=0
```

`CHECK=1` 的双重校验（早前同一构建流程的完整输出）：

```
check-image.py: apfsck -cw: clean
check-image.py: volume 0: 78 entries read back by apfs-tool, every one as in root
check-image.py: apfsck -cw: clean
check-image.py: volume 0: 62261 entries read back by apfs-tool, every one as in sysroot
```

## 二、启动链契约（全部实测通过）

| 约定 | 位置 | 验证 |
| --- | --- | --- |
| `/sbin/launchd` = **stage0** | `system.apfs` | 提取 sha256 `02629167…` 与 `prebuilt/userland/stage0` **一致** |
| `/sbin/launchd.ios` = 真 launchd | `system.apfs` | 525,088 B，`LC_LOAD_DYLINKER` = 1 |
| stage0 挂 `md1`→`/redwood`，exec `/redwood/sbin/init` | `stage0.c:16,27` | `system.apfs` 有 `/redwood`、`root.apfs` 有 `/sbin/init` |
| `/System/Library/LaunchDaemons` → `/redwood/LaunchDaemons` | 符号链接 | `mode 120777` |
| dyld 共享缓存 | `/System/Cryptexes/OS/System/Library/Caches/com.apple.dyld` | **43 个文件**，`dyld_v1   arm64` |

## 三、Sileo 越狱环境（已内置）

| 项 | 结果 |
| --- | --- |
| bootstrap | Procursus rootless `1800`，21 MB `.tar.zst` |
| 前缀大小 | **130 MB**，6,926 条目 |
| Sileo | 2.5.1，`Sileo.app`（4.5 MB arm64 Mach-O） |
| `giveMeRoot` | `-rwsr-xr-x`（**setuid 位正确**，Sileo 才能安装包） |
| 包管理 | `/jb/usr/bin/apt`、`/jb/usr/bin/dpkg` 均在 |
| tweak 支持 | `/jb/usr/lib/TweakInject`、`libellekit.dylib` 在 |
| 附带包 | ellekit、openssh(server/client/sftp)、preferenceloader、debianutils、launchctl |
| 运行时位置 | 镜像内 `/jb`（只读），init 每次启动复制到 `/private/var/jb` |

## 四、镜像内容规模

| 卷 | 文件 | 目录 | 符号链接 |
| --- | --- | --- | --- |
| `redwood` | 6 | 8 | 0 |
| `System` | 50,586 | 17,108 | 1,833 |

## 五、驱动对照（已产出）

见 [../drivers/DRIVER-COMPARISON.md](../drivers/DRIVER-COMPARISON.md)。要点：

- **面板**：`panel-n17-36-02-0a-dsc-vdo`，1080×2400，`DSC_ENABLE 0`（实际未压缩 video 模式）
- **触摸**：FocalTech **FT3683G（SPI）**，在 `/spi4@11018000`
- **GPU `mfgcfg` 已解决** → `0x13fbf000`，`boards.py status` 已显示 `gpu-mali-g52 can be listed`
- Wi-Fi 仍缺 `conn_wbg` / `conn_misc_on`

## 六、未完成 / 待办

1. `system.apfs` 复制到工作区（跨 9p 挂载，分块复制中）。
2. 打包 `boot_a` 镜像（loader + 内核 + payload）。
3. 真机验证 —— **需你确认后才刷**。
4. Wi-Fi 的 `conn_wbg` / `conn_misc_on` 地址仍待厂商驱动中确认。
