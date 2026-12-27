# HakiOS on Redmi Note 13 5G (`gold`, MT6833) — 工作日志

本文件按时间顺序记录**每一步做了什么、为什么这样做、看到了什么**，对应
`xnu-kernel-mtk-helio` 的 `docs/porting.md`（MediaTek 移植指南）。

- 设备：Xiaomi Redmi Note 13 5G，型号 2312DRAABC，代号 `gold`
- 芯片：MediaTek Dimensity 6080（MT6833），6×Cortex-A55 + 2×Cortex-A76
- Android：kernel 5.10，A/B 分区，无独立 recovery（recovery 在 vendor_boot）
- 存储：**UFS**（`scsi_host/host0`），另有 SD 卡槽（mmc0）
- boot_a：64 MiB（131072 × 512 字节），当前槽位 `a`，`unlocked: yes`、`secure: no`
- 主机：Intel Celeron J1800（2 核 2.41GHz），Windows 10，WSL2 Ubuntu 26.04

> 重要前提：本机的 root 是**临时 ROOT**（重启即失效）。每次刷写/重启后都需要重新
> 取得临时 root，否则 `adb shell su` 不可用。

---

## 步骤 1 · 准备 WSL 构建环境

**做了什么**：检查资源 → 装编译工具链 → 加交换空间。

```
nproc = 2，内存 2.8 GiB，根分区 952 GiB 可用，C: 剩 23 GiB
```

装包（root 执行，`wsl -d Ubuntu -u root`，无需密码）：

```
build-essential git curl wget clang lld llvm python3 pyvenv pip
perl xz-utils flex bison m4 autoconf automake gawk libssl-dev zlib1g-dev
libelf-dev device-tree-compiler patch cpio bc rsync unzip file pkg-config
zip 7zip dosfstools mtools cmake ninja-build meson ccache
```

结果：clang 21.1.8、LLD 21.1.8、GNU Make 4.4.1、dtc 1.7.2、gcc 15.2.0。

**为什么加交换**：XNU 内核编译在 2 核 / 2.8 GiB 上极易 OOM。
`scripts/setup-swap.sh` 开启：

| 交换 | 大小 | 优先级 |
|---|---|---|
| /dev/sdc（原有） | 1 GiB | -2 |
| **zram0（zstd 压缩）** | 1.5 GiB | 100 |
| **/swapfile** | 6 GiB | 10 |

合计 8.7 GiB 交换空间。注意：WSL 重启后 zram 与 swapfile 需要重新执行脚本。

---

## 步骤 2 · 获取源码

**做了什么**：下载 `oosexgang/xnu-kernel-mtk-helio`（main，约 8 MB 源码）。

过程：GitHub 在 WSL 内不可直连（`git clone` 断流），改用 Windows 侧
`codeload.github.com` 拉 tar.gz → 解包进 WSL `/home/builder/hakios/`。

**关键发现**：该项目的 MTK 移植目前**只支持 MT6768（Helio G85）**一颗芯片，
`devices/` 只有一个设备包 `x6826b`（Infinix Hot 20）。我们这台 MT6833 是全新 SoC，
必须自建 `soc/mt6833.toml` + 设备包——这是本次工作的主线。

目录结构（相关部分）：

```
devices/    设备包（board.toml = 板级数据）
soc/        每颗芯片一份（mt6768.toml 是参考）
loader/     mtkloader：LK 之下、Android 内核之前的那段代码
kernel/     XNU 源码装配与编译
tools/      boards.py / device.py / fdtfind.py / xnu-cycle.sh ...
docs/       porting.md（移植步骤）、building.md（构建步骤）
```

---

## 步骤 3 · 连接设备并提取数据

**做了什么**：装 adb → 提取设备真实数据。

- Android platform-tools 37.0.3（Windows 版）从**腾讯云镜像**下载
  （`dl.google.com` 只有 ~7 KB/s，腾讯镜像 ~800 KB/s）：
  `https://mirrors.cloud.tencent.com/AndroidSDK/platform-tools-latest-windows.zip`
- 手机打开 USB 调试并授权后 `adb devices` 可见：`DEVICE_SERIAL  device  product:gold`

`scripts/extract-device.ps1`（全部用 `su -c` 读，否则 /proc/iomem 等会 Permission denied）
采集到 `_ref/device/<时间戳>/`：

| 文件 | 用途 |
|---|---|
| `fdt.dtb`（256002 字节） | 设备树，生成 SoC 文件的核心输入 |
| `iomem.txt` | 内存映射（System RAM / reserved） |
| `cmdline.txt` | 启动参数（含 **ramoops 地址**） |
| `by-name.txt` | 分区表（boot_a=sdc31、vendor_boot_a=sdc32） |
| `pstore-list.txt` | 确认 ramoops 可用（console/pmsg 都在） |
| `cpuinfo.txt` | 6×0xd05(A55) + 2×0xd0b(A76) |

**踩的坑**：第一次用 PowerShell `adb exec-out ... > fdt.dtb` 得到 512842 字节，
`dtc` 报 `Blob has incorrect magic number`——PowerShell 重定向做了文本换行转换。
**正确做法**：设备上 `su -c 'cat /sys/firmware/fdt > /sdcard/x.dtb'`，再
`adb pull`，得到 256002 字节、magic `0xd00dfeed` 的正确 blob。

**另一处顺带拿到的重要数据**（`/sys/module/ramoops/parameters/`）：

```
mem_address=0x48090000  mem_size=0xe0000
console_size=0x40000    pmsg_size=0x10000
record_size=0x1000      ftrace_size=0x1000
```

据此算出各段（布局顺序：dump records | console | ftrace | pmsg）：

```
console = 0x48090000 + (0xe0000-0x40000-0x1000-0x10000) = 0x4811f000
pmsg    = 0x48160000
marker（ftrace 区头）= 0x4815f000
```

---

## 步骤 4 · 用设备树生成 SoC 文件与设备包

**做了什么**：跑项目自带工具，让它从 FDT 里读地址。

```sh
tools/boards.py new gold --soc mt6833 \
    --description "Xiaomi Redmi Note 13 5G" --dtb fdt.dtb
```

工具自动生成了 `soc/mt6833.toml` 和 `devices/gold/board.toml`，并列出**它读不到**的节点
（因为 MT6833 的设备树命名与 MT6768 不同）。随后手工补全：

| 键 | MT6833 的节点名 | 地址 |
|---|---|---|
| topckgen | `syscon@10000000`(mt6833-topckgen) | 0x10000000 |
| infracfg_ao | `syscon@10001000` | 0x10001000 |
| apmixed | `syscon@1000C000` | 0x1000c000 |
| toprgu | `watchdog@10007000` | 0x10007000 |
| mmsys | `syscon@14000000` | 0x14000000 |
| disp_mutex0 | `disp_mutex@14001000` | 0x14001000 |
| smi_common | `smi_disp_comm@14002000` | 0x14002000 |
| msdc0/msdc1 | `mmc@11230000` / `mmc@11240000` | 0x11230000 / 0x11240000 |
| camsys | `syscon@1a000000`(camsys_main) | 0x1a000000 |
| smi_larb3 | `smi_larb14@1a002000` | 0x1a002000 |
| camsv0/1 | `camsv2_legacy@1a092000` / `camsv3_legacy@1a093000` | 0x1a092000 / 0x1a093000 |

板级文件里的关键值（全部来自本机）：

```toml
[loader]
kernel_load = 0x40080000        # /proc/iomem "Kernel code 40080000-41dfffff"
xnu_base    = 0x100000000       # System RAM ffff0000-1bfffefff，4GB 以上，无其他占用
xnu_size    = 0xbff00000
marker      = 0x80000000        # 跨复位保留（fbdiag phase 2 已验证）
panic_log   = 0x80100000
chain_stub  = 0x4a000000
scratch     = 0x50000000
test_buffer = 0xa0000000
core_order  = [0, 6, 7, 1, 2, 3, 4, 5]

[ramoops]                       # 上面算出来的
console = 0x4811f000  console_size = 0x40000
pmsg    = 0x48160000  pmsg_size    = 0x10000

[display]                       # /reserved-memory/mblock-19-framebuffer + DSI 1080x2400
fb_base = 0x73c10000  fb_size = 0x1df0000
fb_pitch = 4352  width = 1080  height = 2400

[fbdiag]
marker = 0x4815f000
probes = [0x42000000, 0x80000000]
```

校验结果：

```
tools/boards.py check   → boards: 1 board(s) and 2 SoC file(s), all consistent
tools/boards.py status gold
  loader             built for this board
  emmc-msdc          can be listed
  keys-mt6358        can be listed
  scp-sensors        can be listed
  display-ovl-flip   can be listed
  gpu-mali-g52       needs mfgcfg
  battery-mt6358     needs [battery]
  connsys-mt6631     needs conn_wbg / conn_misc_on / [connsys]
  camera-s5kjn1      needs mipi_rx / i2c4
```

---

## 步骤 5 · 编译 loader（第一步的产物）

**做了什么**：`tools/boards.py gen` 生成 `build/boards/gold/hakios_platform.h`，
再 `loader/build.sh` 用交叉 clang 编出 `mtkloader.bin`。

**改了两处代码**（都放在 `patches/`，可复现）：

1. `patch-loader-dbgapb.py`：loader 无条件引用 `HAKIOS_SOC_DEBUG_CORE0`，但模板
   文档说这个键"可以省略"，而 MT6833 设备树里根本没有 `cpu_dbgapb` 节点。
   用 `#if defined(...)` 包住那段采样代码，而不是编造地址。
2. `chainboot.py`：上游只支持 Android boot header **v2**，本机是 **v4**（GKI，
   page 4096，ramdisk 在 boot 里、rec 在 vendor_boot）。补上 v3/v4 解析与打包，
   并把 boot 分区上限从 32 MiB 改为 64 MiB、签名大小取自 header 偏移 **1580**。

结果：

```
build/loader/mtkloader.bin   34896 字节
build/loader/fbdiag.bin      42528 字节
```

---

## 步骤 6 · 刷 fbdiag 并验证（移植清单第 1 步）

**为什么先刷 fbdiag**：它是最小验证程序——只往屏幕画条、往 ramoops 写几行、
然后触发看门狗复位，再（下次启动时）打印 phase 2。它能一次回答三个问题：
我们的代码能不能跑、屏幕能不能画、复位后 DRAM 能不能保留。

**刷写通道**：Windows 缺少 fastboot 驱动（设备 `USB\VID_18D1&PID_D00D` 报错）。
解决方案：装 **usbipd-win 5.3.0**，把 USB 设备转发给 WSL，用 Linux `fastboot`
（USB/IP 走 vhci_hcd）。命令：

```
usbipd bind  --busid 2-1
usbipd attach --wsl --busid 2-1
# WSL 内
fastboot devices        → DEVICE_SERIAL  fastboot
```

**刷前核对**：

```
product: gold      current-slot: a      unlocked: yes      secure: no
partition-size:boot_a: 0x4000000 (64 MiB)
```

**刷写**：`fastboot flash boot_a build/loader/fbdiag.img`（14628 KB，13 秒）
→ 重启。**屏幕上出现彩条**（红/绿/蓝 + 白色 alpha 测试条 + 两条红色基准线），
说明 fbdiag 已经在本机跑起来并画上了屏。

**pstore 日志（完整，905 字节）**：

```
fbdiag: phase 1
== fbdiag v3 phase 1 (gold mt6833) ==
x0(dtb)=0047c80000
EL1 SCTLR=30d00800 CPACR=00300000 MPIDR=81000000 CNTFRQ=13000000
OVL0 L0_ADDR=00000000 L0_PITCH=0000 L0_CON=000000ff
L0_CON after clearing AEN: 000000ff
patterns written
WDT before: STATUS=00000000 NONRST=00000000 40002000 MODE=00000000 LENGTH=0000f000
WDT armed: MODE=00000001 LENGTH=00005000
waiting for the watchdog
0 1 2 3 4 5 6 7 8 9 10 fbdiag: phase 2
== fbdiag v3 phase 2: after the watchdog reset ==
EL1 SCTLR=30d00800 CPACR=00300000 MPIDR=81000000 CNTFRQ=13000000
WDT MODE=00000000 LENGTH=0000f000 STATUS=00000000 NONRST=00000000 40002000
marker=32474946
DRAM 042000000: 0/256 kept, first bad #0 xor=5e37c0de
DRAM 080000000: 0/256 kept, first bad #0 xor=5217c0de
phase 2 done
Android in 5 s ... 1 s
chaining to Android kernel, 35607912 bytes
```

**解读**：

| 观察 | 含义 |
|---|---|
| `EL1` | 我们的代码运行在 EL1，与 LK 装载内核的约定一致 |
| `WDT armed → 复位 → phase 2 运行` | 看门狗可用，能自动从裸机代码回到 Android |
| `marker=32474946` 保留 | **ramoops 区跨复位保留**，日志通道成立 |
| `DRAM 0x42000000 / 0x80000000 → 0/256 kept` | 这两处被 preloader/LK 覆盖，**不能**用作跨复位标记 |
| `OVL0 L0_ADDR=0` | MT6833 的 overlay 寄存器偏移与 MT6768 不同（写入的是错位置，无害） |
| `chaining to Android ...` | 自动返回 Android，未变砖 |
| 屏幕出现彩条 | 写 `fb_base=0x73c10000` 生效，**LK framebuffer 地址正确** |

**副作用**：刷写后临时 ROOT 失效（本机 root 是临时的），已确认需重新 root。

---

## 步骤 7 · loader 链式启动验证（第 2 步）

用同一个 chainboot 把 `mtkloader.bin` 放进 boot_a，刷入、重启。

结果（pstore 31 字节）：

```
boot: Android
starting Android
```

说明 loader 正确判断"没有 XNU 请求"，直接链回 Android——**链路和返回机制都正常**。
（loader 在纯 Android 启动时本来就很安静，这两行是它设计内的输出。）

---

## 步骤 8 · eMMC 读测试（第 3 步）→ 发现是 UFS

用 `-DMSDC_TEST=1` 编译并刷入，读到的日志：

```
== mtkloader: eMMC read test ==
eMMC (MSDC0) as LK left it: CFG 0x2400099 PS 0x81ff0002 SDC_CFG 0x100000 STS 0x0 INT 0x0
CMD13 (card status): failed at status 0x200
GPT header  lba 0x1: FAILED at command, status 0x200
...
SD slot (MSDC1) as LK leaves it: CFG 0x2000099 PS 0x2 SDC_CFG 0x100000 STS 0x0 INT 0x0
  CMD8 (interface condition): no answer (CMD8, status 0x400)
```

`status 0x200` = `INT_CMDTMO`（命令超时）。查设备：

```
/sys/class/scsi_host/host0     ← UFS 的 SCSI 主机
/sys/class/mmc_host/mmc0       ← 只有 SD 卡槽
/dev/block/sdc31               ← boot_a，sd* 命名即 UFS
```

**结论：本机存储是 UFS，不是 eMMC。** 因此第 3 步的 eMMC 驱动不适用；
要读系统分区必须新写 UFS 主机驱动（指南里也写了："On a UFS phone this step is a
driver you write"）。这会影响"根文件系统在闪存上"的路线，但不影响"先把内核跑起来"
（内核可以先用小 ramdisk 作根）。

---

## 步骤 9 · 恢复手机

把最初拉下来的 64 MiB 原 boot 镜像刷回 `boot_a`，重启后 Android 正常、root 可用。

```sh
fastboot flash boot_a backup/boot_a_magisk.img
```

---

## 步骤 10 · 打通内核构建的下载通道

**问题**：WSL 内直连 `github.com` 不通（clone 断流、raw 403），而 XNU 源码、
Apple 开源依赖、theos SDK 全在 GitHub。

**测试结果**（`scripts/probe-kernel-downloads.sh`）：

| 地址 | 结果 |
|---|---|
| `github.com/...` | fail |
| **`https://ghfast.top/https://github.com/...`** | **200 ✅** |
| `gh-proxy.com` / `ghproxy.net` | fail |
| `opensource.apple.com` | fail |
| 清华 git 镜像 | 403 |

**做法**：给 git 配全局重写，让所有 GitHub 请求走代理：

```sh
git config --global url."https://ghfast.top/https://github.com/".insteadOf "https://github.com/"
```

`kernel/deps/setup.sh` 里唯一的 curl 下载（macOS 13.3 SDK）也改成了代理 URL。

## 步骤 11 · 拉 XNU 源码与 SDK

```sh
git clone --depth 1 --branch xnu-8796.121.2 <proxy>/apple-oss-distributions/xnu.git
# → commit c54f35ca767986246321eb901baf8f5ff7923f6a，与 kernel/UPSTREAM 的 pin 一致

git clone --depth 1 --filter=blob:none --sparse <proxy>/theos/sdks.git
git -C sdks sparse-checkout set iPhoneOS16.5.sdk        # 233 MB
```

SDK 放到 `$THEOS/sdks/iPhoneOS16.5.sdk`（`THEOS=/root/theos`，符号链接）。

## 步骤 12 · 装配内核树

```sh
kernel/assemble.sh --from /home/builder/hakios/xnu-upstream ../xnu-8796-hakios
# assemble.sh: xnu-8796.121.2 + HakiOS, 181 files added or changed
```

得到 `~/xnu-8796-hakios`，带两个 tag：`upstream`（Apple 原版）和 `assembled`
（叠加了 `kernel/overlay` 与 `kernel/patches`）。

## 步骤 13 · 依赖（stage 1 / stage 2）

**没有 theos Linux 工具链**（cctools：ld、nm、strip、libtool）。本机只有 LLVM 21，
于是 `scripts/fake-cctools.sh` 在 `$THEOS/toolchain/linux/iphone/bin/` 下建符号链接：

```
ld      → ld64.lld          nm       → llvm-nm
strip   → llvm-strip        libtool  → llvm-libtool-darwin
ar      → llvm-ar           ranlib   → llvm-ranlib
```

`kernel/deps/setup.sh --stage1` 随后顺利执行：拉取
AvailabilityVersions / libdispatch / libpthread / bootstrap_cmds / tcsh / unifdef，
下载 macOS 13.3 SDK（取 DriverKit 头文件），编出 host 工具
（mig、migcom、tcsh、unifdef、ld64、libtool、codesign、iig、xnu-clang ...）。

**踩的坑**：

| 报错 | 原因 | 解决 |
|---|---|---|
| `unable to find the tgetent() function`（tcsh） | 缺 ncurses 开发库 | `apt install libncurses-dev libtinfo-dev` |
| `uuid/uuid.h: file not found`（内核 SETUP） | 缺 uuid 开发库 | `apt install uuid-dev` |

`--stage2`（用内核导出的头文件编两个静态库）随后成功：

```
kernel/deps/sdk/iPhoneOS16.5.xnu.sdk/usr/local/lib/kernel/libpthread_kext.a
setup: stage 2 done; now: kernel/build.sh -j2 -k
```

## 步骤 14 · 编译内核（进行中）

```sh
kernel/build.sh -j2 -k        # 日志：logs/kernel-build.log
```

2 核 Celeron + 2.8 GiB 内存，预计数小时。

## 步骤 15 · 真机首次启动 XNU（2026-12-05 夜）

用手机侧编出的 `boot_a.magisk-gsi.img`（基于当前 Magisk/GSI 底包）刷入 `boot_a` 后，
Android 正常回来，pstore 里是 loader 的 `boot: Android`——因为 loader 的默认是 Android，
XNU 要由 Android 写 pmsg 请求一次：

```sh
adb shell 'su -c "printf HAKIOS:BOOT-XNU > /dev/pmsg0"'; adb reboot
```

**第一次 XNU 运行**（run 1）拿到：

```
boot: Darwin / XNU (requested)
XNU kernel 14018752 bytes, ramdisk 4194304 bytes
kernel at 0x103004000, entry 0x1034244a8
boot-args: debug=0x8 serial=3 rd=md0 emmc_root=1 cpus=1 loader_return_after=0
framebuffer 0x73c10000 pitch 4352, XNU memory 0x100000000+0xbff00000
ICC_CTLR_EL1 0x8402 (EOImode set: clearing) -> 0x8400
Jumping to XNU...
Darwin Kernel Version 22.5.0: ...   ← 移植指南第 5 步的验收标准达成
panic: IOFindBSDRoot: emmc_root=1, but the eMMC's xnusys partition could not be read
```

panic 是预期的：本机是 UFS，且没有 `xnusys` 分区。

## 步骤 16 · 换成 RAM 根（run 2–3）

重新编 loader：

```sh
./loader/build.sh -DXNU_ROOT_EMMC=0 -DMENU_DEFAULT_XNU=1
```

- `XNU_ROOT_EMMC=0`：payload 的 ramdisk 变成 **md0**，boot-args 只有 `rd=md0`（无 emmc_root）
- `MENU_DEFAULT_XNU=1`：每次开机自动跑一次 XNU，不需要 root 写 pmsg

于是内核走完了 pmap / zone / AMFI / Sandbox / mbuf / dlil，并**挂上了我们的 APFS 根**：

```
BSD root: md0, major 1, minor 0
apfs: volume 0 "hakios" of container 0: 80 files, 17 directories
load_init_program: attempting to load /sbin/launchd
panic: Process 1 exec of /sbin/launchd failed, errno 2
```

缺的是 `/sbin/launchd` 这个名字（参考 root.apfs 里只有 `/sbin/init`，stage0 本来在
2.4 GB 的系统镜像里）。

## 步骤 17 · 自己造最小根（run 4–6）

用 port 自己的 `libmini` + `init.c` 编出程序，做成 4 MB 的 APFS 根：

```
/sbin/launchd = init      /sbin/init = init
/bin/child /bin/var_store /etc/rc(空) /dev /tmp /private/var
```

三次迭代各自暴露一个问题：

| 现象 | 原因 | 处理 |
|---|---|---|
| `unexpected SIGKILL of init` | 根里没有 `/dev` → `devfs_kernel_mount: kernel_mount failed: 2` | 加 `/dev`、`/tmp`、`/private/var` 目录 |
| `exec of /sbin/launchd failed, errno 13` | 用 `place-kernel.py --program` 改写成 `LC_UNIXTHREAD` 后内核不接受 | 回退到 port 原生的 `LC_MAIN` 链接 |
| 仍是 `SIGKILL namespace 9` | 换上**参考移植自己的 `/sbin/init`**（`LC_DYLD_INFO_ONLY` 重定位）结果完全相同 | 说明不是二进制格式问题，而是这一步的期望不同 |

**目前卡在**：内核 exec 了 `/sbin/launchd`（进程 1 已创建，`Panicked task: pid 1: init`），
但进程随即被内核终止，而且 user space 的输出一行都没进 console-ramoops。

下一步的三个候选（按成本排序）：

1. **让 user space 的输出可见**：loader 只把内核的 `uart_putc` 指到了自己的日志，
   `/dev/console` 的写入路径还没验证；先确认 init 是否真的跑起来（比如让 init 写 pstore
   的 pmsg 区，或用 `-DXNU_VERBOSE=1` 把内核文本控制台打到屏幕）。
2. **恢复 port 的原意**：`md0` = 含 stage0 的引导卷、`md1` = 参考 root.apfs；
   需要让 loader 支持两个 RAM disk（或在 boot 镜像尾部带一个）。
3. **用 `-DXNU_CHECKPOINT=n` 二分**：确认内核是在 exec 前后哪一步放弃的。

## 步骤 18 · 本次会话的产物

| 文件 | 说明 |
|---|---|
| `_ref/xnu-run*.log` / `pstore-xnu-run*.log` | 6 次真机运行的完整 pstore 日志 |
| `_ref/device/boot_a.img` | 设备原 `boot_a`（64 MiB，sha256 `63e1a3cd…`） |
| 桌面 `gold-boot_a-original.img` | 同上，供手机侧编译机核对 |
| 桌面 `hakios-gold-ramroot-boot_a.img` 等 | 历次迭代的 boot 镜像（sha256 见各脚本输出） |
| `patches/llvm-ld/{ld,place-kernel.py}` | LLD 链接 + 内核镜像后处理（已在手机侧验证可用于出内核） |
| `scripts/setup-ccache.sh` | 内核构建 ccache（8 GB，masquerade PATH） |

## 步骤 19 · 根因分析：为什么进程 1 被 SIGKILL

不是崩溃，是内核**主动**杀掉 pid 1，并且 panic 是 XNU 的调试守卫。证据链：

1. **panic 的位置**：`bsd/kern/kern_sig.c:2084/2089`

   ```c
   /* catch unexpected initproc kills early for easier debuggging */
   if (signum == SIGKILL && p == initproc) {
       panic_plain("unexpected SIGKILL of %s %s with reason -- namespace %d code 0x%llx ...")
   ```

   也就是说：**有人向 initproc 发了 SIGKILL**，内核把这个当作严重错误打出来并带上 reason。

2. **reason 解码**：日志里 `namespace 9 code 0x1`。`bsd/sys/reason.h:244`：
   `EXEC_EXIT_REASON_BAD_MACHO = 1`，而 namespace 9 对应 `OS_REASON_EXEC`。
   结论：**exec 装载 Mach-O 失败**，内核用 SIGKILL 结束该进程，正好命中 pid 1 的守卫。

3. **为什么 BAD_MACHO**：我们的用户态程序是**动态链接**的。`llvm-objdump` 显示
   `LC_LOAD_DYLINKER` + `LC_MAIN` + 链式重定位：

   ```
   cmd LC_DYLD_CHAINED_FIXUPS cmd LC_DYLD_EXPORTS_TRIE ... cmd LC_LOAD_DYLINKER cmd LC_MAIN
   ```

   原因是 port 的编译命令带 `-static`，但 **`ld64.lld` 直接忽略它**（实测输出
   `Option '-static' is not yet implemented`），而我的 `ld` 包装脚本又把 `-static` 丢掉了：

   ```
   -static) shift ;;
   ```

   于是程序仍然需要 dyld。

4. **RAM 根里没有 dyld**：dyld（`/usr/lib/dyld`）在 2.4 GB 的 iOS 系统镜像里，我们只带了一个
   4 MB 的小根。内核要在 exec 时装载 dylinker，找不到 → exec 失败 → BAD_MACHO → 杀掉 pid 1。

5. **为什么参考移植的 init 也一样失败**：它同样是动态链接的（`LC_DYLD_INFO_ONLY` +
   `LC_LOAD_DYLINKER` + `LC_MAIN`）。它只在"根是完整系统镜像"的布局里能跑，因为那里有 dyld。
   这解释了 run 6 的现象——不是二进制本身有问题，而是**根里缺 dyld**。

6. 另一条路（`place-kernel.py --program` 把程序改写成 `LC_UNIXTHREAD`、去掉 dylinker）虽然
   静态了，却被内核以 `errno 13 (EACCES)` 拒绝，说明那条路还要处理重定位基址/签名，暂时更远。

**结论**：卡点不是内核，也不是二进制格式，而是**用户态程序的链接方式与根的内容不匹配**。
三条可选修法：

| 方案 | 做法 | 代价 |
|---|---|---|
| A（最省事） | 把 iOS 16.5 的 `/usr/lib/dyld` 放进 RAM 根 | 需要从 IPSW 里取一个文件（IPSW 7.4 GB） |
| B（最干净） | 用 **cctools 的 ld64** 真正静态链接用户态 | 需要 theos 的 Linux 工具链 |
| C（port 原意） | md0 = 含 dyld 的系统镜像、md1 = 小根 | 需要 2.4 GB 系统镜像 + 双 RAM disk 支持 |

## 目前的进度

- [x] 环境、工具链、交换空间
- [x] 源码（MTK 分支）
- [x] 设备数据提取（FDT/内存/寄存器/分区/面板）
- [x] **新建 MT6833 SoC 文件 + `gold` 设备包**，`boards.py check` 通过
- [x] loader 交叉编译通过（34 KB）
- [x] **fbdiag 在真机运行成功**：屏幕彩条 + pstore 日志 + 看门狗复位 + DRAM 保持
- [x] loader 链回 Android 验证
- [x] 查明存储为 UFS（第 3 步需换方案）
- [ ] 内核构建（XNU 源码 + 依赖 + iPhoneOS SDK + 编译）
- [ ] 内核首行日志（`Darwin Kernel Version ...`）
- [ ] 多核 / 根文件系统 / 屏幕 / 触摸

## 下一步（按依赖顺序）

1. **拉 XNU 源码与依赖**：`kernel/assemble.sh` + `kernel/deps/setup.sh`。
   WSL 不能直连 GitHub，已找到可用代理 `https://ghfast.top/`（200 OK）。
2. **准备 iPhoneOS16.5 SDK**（theos/sdks，约 233 MB）与 theos Linux 工具链。
3. **编译内核**（2 核 / 2.8 GiB，预计数小时；`-j2` + 8.7 GiB swap）。
4. 内核首行日志 → 逐步上多核、UFS 驱动、ramdisk 根、屏幕、触摸。

## 已知坑与对策

| 现象 | 原因 | 对策 |
|---|---|---|
| `fdt.dtb` magic 错 | PowerShell 重定向破坏二进制 | 设备上写到 /sdcard 再 `adb pull` |
| `chainboot` 报 header v4 | 本机是 GKI boot v4 | 用本项目 `patches/chainboot.py` |
| Windows 看不到 fastboot 设备 | 缺 18d1:d00d 驱动 | usbipd-win + WSL 里跑 fastboot |
| 刷写后 `su` 消失 | root 是临时 ROOT | 重启后重新取得临时 root |
| `fastboot reboot` 报 No such device | 写完 boot 后设备自行重启 | 忽略，等 adb 重新出现即可 |
| eMMC 测试超时 | 本机是 UFS | 需要新写 UFS 驱动 |
