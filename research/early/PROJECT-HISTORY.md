# 从零到 iOS 用户态 —— Redmi Note 13 5G (`gold`, MT6833) 移植全记录

> 本文按时间顺序记录**立项 → 现在**的全部操作、每一次方案转向、以及踩过的每一个坑。
> 面向两类读者：想复现这条路线的人（可直接照抄命令与参数），以及想知道"为什么这么设计"的人（
> 每节都写了当时的证据与判断依据）。
>
> 记录范围：2026-12-04 立项 至 2026-12-13 12:45。

---

## 0. 一句话现状

**iOS 16.5 的用户态已经在 `gold` 上真实跑起来了**（`launchd.ios` 为 PID 1，libignition
完成点火，boot-task 依次执行），根文件系统由 **XNU 内核直接读 SD 卡上的 APFS 镜像**挂载；
图像已打好包含 Mesa/panfrost 与 Goodix 触摸驱动的版本，等待实机验证界面显示。
**触摸暂时不可用**（芯片固件需由 loader 灌入，尚未接入）。

| 里程碑 | 状态 | 证据 |
|---|---|---|
| loader 在真机运行 | ✅ | fbdiag 彩条 + pstore 日志 |
| XNU 内核启动 | ✅ | `Darwin Kernel Version 22.5.0 …` |
| SD 卡驱动（loader 侧）| ✅ | `OCR 0xc0ff8000`、`CSD 29818 MB` |
| 内核直接挂 APFS 根（SD）| ✅ | `BSD root: sd0, major 2, minor 0` |
| iOS 用户态 | ✅ | 截图：`launchd.ios`、boot-task、`hello_dyn` |
| 屏幕文字控制台 | ✅（已按需让位）| fbcon 滚动日志 |
| 图形界面（SpringBoard）| ⏳ 待验证 | GL/Mesa 已装进 `root.apfs` |
| 触摸 | ⏳ 驱动已写，缺固件 | `redwood_gt9916.c` |
| 音频 / Wi-Fi / 蜂窝 | ❌ 未开始 | — |

---

## 1. 目标与不可谈判的约束

**目标**：在 Redmi Note 13 5G 上运行 Apple 开源的 Darwin/XNU 内核 + iOS 16.5 原版用户态
（launchd → backboardd → SpringBoard），并保留 Android 可用。

**约束（项目所有者明确要求，后续所有设计都受它支配）**：

1. **不改分区表** —— "我明确说了不给划" / "准确来说应该是不给改分区表"。
   这一条直接否决了参考仓库最主流的方案（在 userdata 尾部切 `iosroot`）。
2. **手机必须保持可救** —— 每次刷写前必须有恢复镜像（原厂 `boot_a.base.img`，
   sha256 `63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577`）。
3. **以仓库为准** —— 显示、触摸、用户态等实现方式优先对齐 SLNeko-XNU（HakiOS 血统）。

---

## 2. 起始条件

| 项 | 值 |
|---|---|
| 设备 | Xiaomi Redmi Note 13 5G，型号 2312DRAABC，代号 **gold** |
| SoC | MediaTek Dimensity 6080（**MT6833**），6×Cortex-A55 + 2×Cortex-A76 |
| 存储 | **UFS**（不是 eMMC）+ microSD 卡槽 |
| 分区 | A/B，无独立 recovery（recovery 在 `vendor_boot`），`boot_a` 64 MiB，已解锁 |
| 主机 | Intel Celeron J1800（2 核 2.41 GHz）、2.8 GiB 内存、Windows 10 + WSL2 Ubuntu |
| 参考 | SLNeko-XNU（xaga/MT6895 主力机型 + X6826B/MT6768 第二机型）|

**主机侧的先天不足**（后面反复成为瓶颈）：2 核、2.8 GiB 内存 → XNU 内核编译必须开
8.7 GiB 交换（zram 1.5 GiB + swapfile 6 GiB + 原有 1 GiB），且只能用 `-j2`。

---

## 3. 时间线总览

| 日期 | 阶段 | 结果 |
|---|---|---|
| 12-04 ~ 12-05 | 环境、源码、设备数据提取、SoC/设备包 | `boards.py check` 通过 |
| 12-05 | loader 交叉编译 → fbdiag 真机运行 | **屏幕彩条**（第一次"上了屏幕"）|
| 12-05 | 发现存储是 **UFS** 而非 eMMC | 计划第 3 步作废，需重写 |
| 12-05 夜 | 内核构建打通 → 首次 XNU 启动 | `Darwin Kernel Version` |
| 12-05 夜 | 进程 1 被 SIGKILL 根因 | BAD_MACHO：根里缺 dyld |
| 12-06 ~ 12-11 | 存储方案 A/B/C 连续否决 | 见 §4 |
| 12-12 | UFS 驱动、APFS 移植、用户态约定 | 文档 `UFS-DRIVER.md`、`APFS-PORT.md` |
| 12-13 00:00 | 决定 **SD 卡启动** | `SD-DRIVER-DESIGN.md` |
| 12-13 01:00 | loader 侧 SD 驱动打通 | 读完 2.35 GiB → **Apple logo** |
| 12-13 02:00 | 内核日志写 SD + 屏幕控制台 | `DISPLAY-AND-SDLOG.md` |
| 12-13 08:38 | 内核侧 SD 驱动（`sd_root`）| **`BSD root: sd0`** |
| 12-13 09:08 | iOS 用户态跑起来 | 截图：`launchd.ios` |
| 12-13 09:40 | 显示路线对齐仓库（`v_display=1`）| 不再跑码 |
| 12-13 12:00 | Mesa(panfrost) + GL 用户态 | `libOSMesa` 14.8 MB 入 `root.apfs` |
| 12-13 12:41 | 触摸驱动 `redwood_gt9916.c` | 编译通过，待固件 |

---

## 4. 存储：四次转向（本项目最曲折的一段）

### 4.1 方案 A：从 userdata 尾部切出 `iosroot`

**做法**：参考仓库在 userdata 末尾用 f2fs shrink 切一块给 iOS 根。

**为什么失败**：

```
/dev/block/sdc  249,921,536 × 512 B，GPT 67 个分区，没有任何空闲 LBA
userdata = sdc66  f2fs 107 GiB，已用 94%
f2fs 最后一个 segment：54,612 / 54,613 —— 尾部仍有数据
```

f2fs 的最后一个段被占用 ⇒ 无法在不丢数据的前提下收缩。**要么清空 userdata，要么改分区表**
—— 而改分区表被明确禁止。

**这一条同时否决了仓库的默认路线**，所以后面全是自研方案。

### 4.2 方案 B：UFS runs（loader 传传输描述符，内核直接读分区）

**做法**：kernel 的 `redwood_ufs.c` 接管 UFS 控制器，用 loader 留下的 PRDT/传输链表读镜像。

**结果**：内核确实读到了东西并挂上了 APFS，但启动报错：

```
run 1:  panic: Process 1 exec of /sbin/launchd failed, errno 8  (ENOEXEC)
run 2:  panic: Process 1 exec of /sbin/launchd failed, errno 2  (ENOENT)
```

**根因（这一条花了很久才定位）**：

- APFS 容器超块在偏移 0，所以**即使后面的数据坏了也能"挂载成功"**；
- 但查 `/sbin` 目录要读后面的 fs-tree 块，读到垃圾就返回 **ENOENT**；
- 读到"半对"的数据时，Mach-O 解析失败 → **ENOEXEC**；
- 两个不同错误、同一根因：**loader 手工拼的 UFS 传输描述符布局不对，镜像在 DRAM 里是坏的**。

**验证**：把同一份镜像写到 SD 卡上（SHA256 校验过）后，同样的内核不再报 ENOENT ——
证明内核与 APFS 实现都没问题，错在读取路径。

### 4.3 方案 C：loader 把整块 2.35 GiB 预读进 DRAM

**做法**：loader 用 SD 驱动把 2,527,547,392 字节全部读进 DRAM，再由内核以 RAM 盘挂载。

**结果**：成功，且**第一次看到 Apple logo**（XNU 起来了）。但代价不可接受：

- 1-bit PIO 低时钟读 2.35 GiB ≈ **100–160 秒**（参考仓库文档也提到 11 MB/s、3.5 分钟）；
- 占用 **2.35 GiB / 6 GiB DRAM**，iOS 一启动就被 jetsam 杀进程。

### 4.4 方案 D（最终）：内核直接读 SD 卡上的 APFS（`sd_root`）

**做法**：
- 镜像一次性写到 SD 卡 LBA `0x3000000`（24 GiB）处，长度 2,527,547,392 字节；
- loader 只负责 **给卡上电 + 把引脚 mux 好**，并把 `sd_root=1` 写进 boot-args；
- **内核**自己识别卡、按需读块，把 `sd0` 作为根设备。

**收益**：启动不再搬 2.35 GiB（省下 ~2 分钟 + 2.35 GiB 内存），且没有"拷贝过程引入损坏"的风险。

**踩的坑**：`md0` 让位给 SD 根之后，stage0 需要的 `/redwood` 卷（`root.apfs`）必须发布成
**`RAMDisk1`（即 md1）**。loader 的 DT 代码里本来只有 `XNU_ROOT_EMMC` 分支这么做，
把 `XNU_ROOT_SD` 也纳入即可。

---

## 5. loader 侧 SD 驱动：照 U-Boot 逐行移植

**要求来自项目所有者**："以 U-boot 那份文件看齐来写启动" —— 于是 `sd.h`（607 行）是
U-Boot `drivers/mmc/mtk-sd.c` 的忠实移植，而不是自创实现。

### 5.1 硬件事实

| 项 | 值 |
|---|---|
| 控制器 | MSDC1 `0x11240000`，IRQ `0x67`，4-bit，SDR104 |
| 卡检测 | GPIO40/4（`PS 0x2` = 卡在位）|
| 引脚 | GPIO125–130，function 1（preloader 已 mux，仍显式设置一遍）|
| 电源 | MT6360 **LDO5 = vmmc 3.3 V**，**LDO3 = vqmmc**（不是主 PMIC 的 PWRAP 稳压器）|

### 5.2 坑一：MT6360 的 I2C 帧必须把地址算进 CRC

MT6360 的寄存器写不是普通 I2C 写，帧是 `[reg(6bit)][val][crc8][dummy]`，
**CRC 覆盖 `[addr<<1, reg, val]` 三个字节**（多项式 0x07，MSB first，初值 0）。

> 漏掉地址字节时，I2C 照样 ACK、寄存器却一动不动 —— 第一轮测试的症状就是"写进去了但读回来没变"。

### 5.3 坑二：盲写会把电源关掉，必须读-改-写

第一版直接 `mt6360_write(LDO5_EN, 0x40)`，结果读回 `0x80 → 0x40`：
**bit7 被无意清掉，而它才是这颗 LDO 真正的使能位**，于是供电被关。

修复：`mt6360_rmw()`（读 → 按掩码改 → 写），之后
`LDO5 en 0xc4 vsel 0x50 | LDO3 en 0xc4 vsel 0xd0`，**CMD8 立刻应答 `0x1aa`**。

### 5.4 坑三：CMD8 每次同样的 CRC 错误 → 中断状态没清

现象：所有分频档位下 CMD8 都返回 **RSPCRCERR**，看似"卡不适配"。
根因：`msdc_int_seen` 是**跨命令累积**的，上一条命令的 INT 位残留下来污染了下一条。
修复：每条命令前清 INT、命令后清零累积变量。之后真正的原因才露出来（见 5.5）。

### 5.5 坑四：`DTYPE` 决定数据动不动

单块读时 `DTYPE=0`，控制器"完成"了但**一个字节也不搬**，PIO 循环直接卡死（表现为黑屏卡住）。

修复：`DTYPE = (blocks > 1) ? 2 : 1`（单块=1，多块=2）。同时给 PIO 循环加超时
（`spins > 50,000,000 → sd_err="data stalled"`），避免再次无响应。

### 5.6 坑五：PIO 的 RXCNT 是"字"不是"字节"

现象：`sd: read failed at 0 MB`（第一次读就失败）。

根因：把 `MSDC_FIFOCS.RXCNT` 当成字节数用了；它是**32-bit 字数**。
修复：照抄 U-Boot 的循环 —— `chksz = min(剩余, 128)`，等 `RXCNT(字数) >= chksz` 再搬，
结束时等 `XFER_COMPL`。修复后读取一路推进：64 MB → 448 MB → 2.35 GiB 读完。

### 5.7 结果

```
SD: OCR 0xc0ff8000 (SDHC)
rca 0x1
CSD_STRUCTURE 1, 29818 MB
card selected
```

完整的 2.35 GiB 读完，XNU 起来 → **Apple logo**（此时屏幕正常，因为还没到"交还屏幕"那一步）。

---

## 6. 内核侧 SD 驱动（`sd_root`）：把根搬到卡上

### 6.1 设计

`bsd/dev/redwood_emmc.c` 尾部追加三段自研代码（与 eMMC 驱动同文件，复用其风格）：

1. **`redwood_sd_root`** —— MSDC1 识别 + `bdevsw`/`cdevsw` 注册，导出 `/dev/sd0`、`/dev/rsd0`；
2. **`redwood_sdlog`** —— 把内核控制台字符写到卡的 LBA `0x3800000`（28 GiB，32768 扇区）；
3. **`redwood_fbcon`** —— 屏幕文字控制台（见 §7.2）。

镜像位置写死为 `SD_IMAGE_LBA 0x3000000`、`SD_IMAGE_BYTES 2527547392`。

### 6.2 坑六：内核里 `delay()` 的单位是微秒

内核侧识别一开始失败：

```
sd: CMD8 answered at divider 1
sd: ACMD41 stayed busy, last OCR 0xff8000      ← busy 位永远是 0
```

OCR 返回的正是我们送进去的电压窗口（0x00FF8000），说明卡根本没往前走。

根因：loader 用 `dbg_delay_ms(10)`（10 毫秒），内核版写成 `delay(10)` ——
**XNU 的 `delay()` 是微秒**，实际只等了 10 µs，200 次共 2 ms，卡上电都还没完成。

修复：`delay(10000)` + 500 次重试（约 5 秒）。立刻变成：

```
sd: ACMD41 ready, OCR 0xc0ff8000
sd: card identified, image at LBA 0x3000000, 2410 MB
BSD root: sd0, major 2, minor 0
```

### 6.3 坑七：内核缺控制器初始化（patch bits / IOCON）

补完延时后又出现"CMD8 应答但 ACMD41 不就绪"。对比 loader 的 `sd_init_hw()` 发现内核版少了：

```
MSDC_IOCON   = 0
PATCH_BIT0   = 0x403c0046
PATCH_BIT1   = 0xffff4089
SDC_CFG     |= SDIO, &= ~SDIOIDE
```

这些是 MTK MSDC 命令/响应正确性所必需的（eMMC 路径"看起来不需要"，是因为 LK 已经配好了
同一控制器；MSDC1 没人配）。补上后识别才稳定。

---

## 7. 可观测性：把日志搬到能看到的地方

设备没有串口、没有 TWRP，早期只能靠 `/sys/fs/pstore/console-ramoops-0` 事后取日志。
为此做了两条"看得见"的通道。

### 7.1 内核日志写 SD 卡

`_cnputc` 每输出一个字符，`redwood_sdlog_putc` 就往卡的 LBA `0x3800000` 累积一个扇区；
满了再写下一个。位置选在 28 GiB，**落在镜像区之外**，不会破坏 APFS。

### 7.2 屏幕控制台（fbcon）：两次翻车

**第一次翻车：`ml_io_map` 直接 panic**

```
panic: kmem_alloc(..., 10452992 (0x9f8000), ...) failed with 3 @vm_kern.c:178
backtrace: _redwood_fbcon_init+0x28
```

根因：这个内核的 `ml_io_map()` 会为映射申请**等量内核内存**（10.4 MB 帧缓冲 → 10.4 MB kmem_alloc），
必然失败。缩小到 1 MB 分块**依然失败**。

正解：照抄 XNU 自己 `osfmk/console/video_console.c` 映射同一块帧缓冲的方式：

```c
ml_io_map_unmappable(FBCON_PHYS, round_page_64(FBCON_SIZE), VM_WIMG_WCOMB /* 0x6 */);
```

**第二次翻车：屏幕"一直跑码"**

fbcon 能画之后，iOS 的 `launchd` 无限往控制台打日志，屏幕就永远滚下去，用户反馈
"怎么一直在跑码"。

根因其实是我**违背了仓库的约定**：loader 已经写了 `video.v_display = 1`（图形模式），
它的含义就是"别画文字，屏幕留给 iOS"。而 fbcon 无视这个标志强行绘制。

修复：`v_display == 1` 时 fbcon 直接不初始化；另外加 500 次滚动上限作为保险
（跑码会自己停下，屏幕停在最后一屏）。

> 这一步的价值：仓库里 `v_display=1` 不是"开关显示"，而是"把屏幕交还给 iOS"的信号 ——
> 理解这一点之后，界面黑屏的性质就变了：不是"没画"，而是"iOS 还没画出来"。

---

## 8. iOS 用户态真的跑起来了

修好内核 SD 驱动后的一次启动，屏幕（当时还开着 fbcon）出现了：

```
== /redwood/sbin/launchd.ios
Darwin Ignition Sequence Version 1.0.0: Mon Apr 20 20:08:20 PDT 2023
libignition: 1  configuration    : Launchd.ios
libignition: 1  rd               : md0
libignition: 1  hello: hello from launchd.ios!
goodbye: ignition sequence complete
com.apple.xpc.launchd[...] : boot-args = debug=0x8 serial=3 rd=md0 sd_root=1 cpus=1
com.apple.xpc.launchd[...] : launchd logging initialized, name: com.apple.xpc.launchd.ios, pid: 1
[system events] Skipping boot-task mount-phase-1 / dirs_cleaner / ...
/redwood/bin/hello_dyn started by launchd
```

**这是整个项目的分水岭**：iOS 16.5 的原版用户态，在 MT6833 + SD 卡根上，由 XNU 拉起。

---

## 9. 界面：仓库的配方，以及下载地狱

### 9.1 仓库怎么做到界面

`README.hakios.md` 一句话：

> **Graphics** — an in-kernel Mali driver (`bsd/dev/redwood_mali.c`), Mesa with **panfrost**, and a **Metal** driver

加上 `userland/build.sh` 的开关说明：

- **`GL=1`**：Mesa（`tools/mk-mesa.sh` 取源码并构建）在 `src/eagl.c` 之后，
  产出 `lib/libOSMesa.8.dylib`（15 MB）与 `lib/libredwood-gl.dylib`；
  **内核已启动 GPU 时，CoreAnimation 就用 OpenGL ES 渲染器经由该 GPU 绘制（boot-arg `gpu=1`；
  Mali 机型是 `mali=1`）**。
- **`METAL=1`**：Metal 驱动包 `RedwoodMetal.bundle` + `libredwoodair.dylib`（AIR→panfrost）。

所以我们缺的就是 **Mesa 库**，其它（`eagl.c`、注入、`MiniIOMobileFramebuffer`）都在树里。

### 9.2 下载地狱（这一段值得单独记）

1. `archive.mesa3d.org` 实测 **~16 KB/s**，Windows 侧更慢（1 KB/s）；
2. GitHub / codeload / gh-proxy / ghfast / gh-proxy.com **全部 0 字节**（被挡）；
3. 一度以为文件是 19.9 MB（curl 的 range 测试误导），实际 **46,849,080 字节（44.7 MB）**；
   因此前几次"下完了但 SHA 不对"其实是**没下完**；
4. 曾误删过一次已接近完成的残包；
5. 最终解法：**服务器支持 Range** → 16 路并行分片下载（140 KB/s，6 分钟下完）。

**坑八**：分片拼接用 `cat part.*` —— shell 按字典序排成
`0,1,10,11,12,13,14,15,2,3,...`，**顺序全错**，大小对但 SHA 不对。
改为按数字遍历拼接后：`592272df3cf01e85e7db300c449df5061092574d099da275d19e97ef0510f8a6` ✅

### 9.3 构建

- `DRIVERS="softpipe,panfrost" bash tools/mk-mesa.sh`（交叉编译到 `arm64-apple-ios16.5`）
- 1092 个构建步骤，2 核约 35 分钟
- **坑九**：最后一步 `install_name_tool: command not found`（THEOS 的 cctools 没装），
  于是 rc=127。用 LLVM 等价工具补完：
  `llvm-install-name-tool -id /redwood/lib/libOSMesa.8.dylib`、`llvm-nm --defined-only` 导出
  **1296 个 gl\*** 函数、复制 `gl.xml`、写 `built-from` 戳。
- **坑十**：`GL=1 bash userland/build.sh` 会**顺带重建 2.48 GB 的 `system.apfs`**；
  而第一次打包我误用了工作区里旧的 `root.apfs`，导致新库没进镜像。改用
  `gold-hakios/userland/root.apfs` 后确认：

```
/lib/libOSMesa.8.dylib       14,795,132 B
/lib/libredwood-gl.dylib        540,464 B
```

---

## 10. 触摸：仓库的办法，以及 gold 的真实硬件

### 10.1 仓库在 MTK 上怎么做的（`redwood_tcm.c`）

| 环节 | 做法 |
|---|---|
| 传输 | **不用内核 SPI 框架**，自己映射控制器 → FIFO 轮询、32 字节一次；控制器 done 标志不稳时**降级为 GPIO 手工位翻转** |
| 引脚 | 写 `GPIO_MODE<n>` 把引脚切成 SPI 功能 |
| 固件 | **由 loader 先灌**（`mtkloader/tcm.h`），内核只读报文 |
| 上报 | 线程 **125 Hz 轮询中断脚**，`redwood_touch_post()` → `/dev/redwood-touch` → 注入的 dylib |

### 10.2 gold 的真实硬件

| 项 | 值 | 来源 |
|---|---|---|
| 控制器 | **SPI4 `0x11018000`**，`compatible = "mediatek,mt6765-spi"` | DTS，和 tcm.c 的 SPI2 同一套寄存器 |
| 芯片 | **Goodix GT9916R** | DTS `goodix,9916r-spi` |
| 中断 / 复位 / IOVDD | GPIO **14** / **15** / **138** | DTS |
| avdd | **MT6360 LDO2 "vtp" 3.3 V** | DTS `0x325aa0`；厂商驱动：EN `0x211`（掩码后 `0x11`）、VSEL `0x215`（`0x15`）= `0xd0` |
| 引脚选择 | `mediatek,pad-select = <0 1>` → 由 `SPI_PAD_SEL` 决定，**不需要 GPIO mux** | DTS |

### 10.3 写出的驱动：`bsd/dev/redwood_gt9916.c`

关键设计决定：**Goodix 一次读要求连续 CS，但 FIFO 只有 32 字节**。
解法：Goodix 是**按地址读**的，所以长读按 **24 字节分片**（每片自己发一条读命令，
地址递增），写按 **27 字节分片**；块尾校验和跨分片拼接后依然成立。

其余：MT6360 LDO2 上电（I2C5 v2 寄存器 + CRC-8 帧 + 读改写）、reset 脉冲、
GPIO14 轮询、`IC_INFO` 解析出 report/command 地址与面板尺寸（1080×2400）、
`touch_flip` 翻转、60 秒一次统计行。

**坑十一**：`touchscreen=` 的编号 1/2/3 已被其它机型占用（1=Qualcomm Goodix，2=OmniVision TCM，
3=xaga Novatek），gold 必须用 **4**。

### 10.4 还差固件

GT9916R 的固件在 RAM 里，复位就丢。仓库的分工是 **loader 灌**，所以还缺：
从手机 `/vendor` 或 `/odm` 取 `gt9916r_ts_fw_tm.bin`，在 loader 里加 SPI4 + Goodix 固件下载。
驱动已能在"无固件"时明确打印提示而不是死读。

---

## 11. 踩坑总表

### A. 主机与构建环境

| 现象 | 根因 | 修复 |
|---|---|---|
| XNU 编译随机 `unable to rename temporary 'X.o.tmp'` | 2 核 / 2.8 GiB + 偶发文件系统抖动（非 ccache、非磁盘满、非并行度）| **多次重试循环**（每次都能向前推进一点）；`PASS_n_RC=0` 才算成功 |
| 链接器 `SIGBUS`（`ld64.lld` 在 `rerootPath` 崩溃）| `/tmp` 是 1.4 GB tmpfs，mmap 写入满即 SIGBUS | `TMPDIR=/home/builder/hakios/tmp`（ext4，925 GB 空）|
| 构建"成功"但内核字节不变 | `doconf` 没重跑，`optional xxx` 全被跳过 | 删 `BUILD/obj/.../bsd` 强制重配 |
| `undefined symbol: redwood_xaga_keys_init` | 公开源码只有声明与调用，没有实现 | 新增实现（基线=空桩，gold=真实现）|
| `iig shim: no pre-generated header` | 用了仓库桩，不是已编译的 `iig-impl` | 链接本机已构建的 deps |
| 宿主 GCC 15 + C23 相关报错（`unifdef.c: constexpr`、`PList.h uint8_t`）| 新宿主编译器 | GCC 13 shim / `-std=gnu11` / 补 `<cstdint>` |
| `unknown argument '-z'` | `deps/host/bin/ld` 是 Mach-O 包装器，被 host 工具误用 | 本地副本把 GNU 参数转交系统 `ld` |
| `xnu-clang` 是坏符号链接 | 指向不存在的目录 | 指向 `xnu-kernel-mtk-helio-main/kernel/deps/host/bin/xnu-clang` |
| `xnu-env.sh` 默认 `XNU_SRC` 指向基线树 | 默认值 | 显式 `export XNU_SRC=<gold 树>` |

### B. 启动链与镜像

| 现象 | 根因 | 修复 |
|---|---|---|
| `chainboot` 报 header v4 | 本机是 GKI boot v4 | 用项目自带 `patches/chainboot.py` |
| Windows 看不到 fastboot 设备 | 缺 `18d1:d00d` 驱动 | `usbipd attach --wsl --busid 2-1`，在 WSL 里跑 fastboot |
| 刷完 `fastboot reboot` 报 No such device | 设备写完后自行重启 | 忽略，等 adb 重新出现 |
| loader 不启动 XNU | `MENU_DEFAULT_XNU` 默认关 | 编译加 `-DMENU_DEFAULT_XNU=1` |
| stage0 找不到 `/redwood` | `root.apfs` 发布成 `RAMDisk`(md0)，而它在等 md1 | `sd_root` 模式下也发布 `RAMDisk1` |
| 屏幕黑但内核活着 | 图形模式（`v_display=1`）意味着"屏幕归 iOS" | 理解语义，别在图形模式下画文字 |
| 一次 `dd` 写 boot_a 静默失败 | Android 侧写保护 | 一律用 fastboot 刷 |

### C. 存储

| 现象 | 根因 | 修复 |
|---|---|---|
| 无法从 userdata 切 `iosroot` | f2fs 最后一个 segment 仍是数据；且**分区表禁改** | 改走 SD 卡 |
| `exec /sbin/launchd failed, errno 8 (ENOEXEC)` | 镜像数据损坏（UFS 描述符布局错）| 换 SD 路线；镜像 SHA256 校验 |
| `errno 2 (ENOENT)` | 同上：fs-tree 块读到垃圾 | 同上 |
| loader 预读 2.35 GiB 太慢且吃内存 | 1-bit PIO 低时钟 + 占 2.35/6 GiB DRAM | 内核按需读（`sd_root`）|
| pstore 空 | 强制断电丢 DRAM | 用 fastboot 刷回后再取日志 |

### D. SD / MT6360 寄存器

| 现象 | 根因 | 修复 |
|---|---|---|
| MT6360 写入"无效"（读回不变）| CRC 没算地址字节 | `seed[0] = 0x64<<1` 一起算 |
| LDO5 使能读回 `0x80 → 0x40`，供电被关 | 盲写清掉 bit7（真正的使能位）| `mt6360_rmw()` 读-改-写 |
| CMD8 在所有分频都 RSPCRCERR | INT 累积未清 | 每命令前清 INT |
| 单块读"完成"但没数据、PIO 卡死 | `DTYPE=0` | 单块=1、多块=2；加超时 |
| 首次读就失败 | `RXCNT` 是**字数**不是字节 | 照 U-Boot：`chksz=min(size,128)` + `XFER_COMPL` |
| 内核 ACMD41 永远 busy（OCR `0xff8000`）| `delay()` 是**微秒**，只等了 10 µs | `delay(10000)` × 500 次 |
| 内核 ACMD41 仍不稳 | 缺 IOCON/patch bits/SDC_CFG | 补 `sd_init_hw()` |

### E. 显示与内核内存

| 现象 | 根因 | 修复 |
|---|---|---|
| `kmem_alloc(…, 10452992) failed` → panic | `ml_io_map()` 会申请等量内核内存 | `ml_io_map_unmappable(phys, round_page(sz), VM_WIMG_WCOMB)`，与 `video_console.c` 一致 |
| 分块到 1 MB 仍 panic | 同上 | 同上（无需分块） |
| 屏幕一直滚码 | fbcon 无视 `v_display=1` | 图形模式下不初始化 fbcon；另加滚动上限 |

### F. 网络与下载

| 现象 | 根因 | 修复 |
|---|---|---|
| `git clone` 断流 / codeload 空 | 网络限制 | Windows 侧拉 tar.gz 再拷进 WSL；`dl.google.com` 只有 7 KB/s 时用腾讯云镜像（~800 KB/s）|
| Mesa 下载 16 KB/s | 源站限速 | **16 路 Range 并行**（140 KB/s）|
| 分片拼完 SHA 不对（大小却对）| `cat part.*` 字典序（0,1,10,11,…,2,3）| 按数字顺序拼接 |
| 误判文件 19.9 MB | 用 range 探测时误读 `Content-Length` | 用 `curl -sI` 读**真实** `Content-Length`（46,849,080）|

### G. 流程与工具

| 现象 | 根因 | 修复 |
|---|---|---|
| PowerShell 下 `adb exec-out > fdt.dtb` 得到坏 blob | PS 重定向做文本换行转换 | 设备上写到 `/sdcard` 再 `adb pull` |
| PowerShell `$?` 误读成功/失败 | `$?` 是 PS 自己的布尔值 | 用文件记录真实退出码 + 看产物时间戳 |
| 多行 bash 经 `wsl bash -c '…'` 被拆坏（反复踩）| PowerShell → WSL 的引号/换行处理 | **一律写成 .sh 文件再执行** |
| `touchscreen=3` 指向了 Novatek | 编号已被 xaga 占用 | gold 用 4 |
| 打包用了工作区旧 `root.apfs` | 构建产物在 `gold-hakios/userland/` | 打包前核对路径与 sha |

---

## 12. 关键地址与数据（附录）

### 12.1 gold 硬件

```
SoC            MT6833 (Dimensity 6080)   6×A55 + 2×A76
UFS            0x11270000（gold 实际；仓库为 0x112b0000）
MSDC1 (SD)     0x11240000   IRQ 0x67   4-bit SDR104
SD 引脚        GPIO125-130  function 1
I2C5 (MT6360)  0x11e01000   寄存器图 v2
SPI4 (触摸)    0x11018000   mediatek,mt6765-spi
GPIO 基址      0x10005000
帧缓冲         0x73c10000   1080×2400  stride 4352  32bpp
ramoops        0x4811f000 / 0x40000（console）
```

### 12.2 存储布局

```
SD 卡            61,067,264 扇区（29.1 GiB）
  system.apfs    LBA 0x3000000（24 GiB），2,527,547,392 字节，NXSB 已校验
  内核日志        LBA 0x3800000（28 GiB），32,768 扇区
  root.apfs      md1（loader 的 RAMDisk1），5,849,088 字节（含 GL 库）
```

### 12.3 启动参数（当前）

```
debug=0x8 serial=3 rd=md0 sd_root=1 cpus=1 mali=1 touchscreen=4 loader_return_after=0
```

### 12.4 关键镜像

| 文件 | 大小 | sha256 |
|---|---|---|
| 原厂 `boot_a`（恢复用）| — | `63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577` |
| `out-gold-touch.img`（最新）| 25,239,552 | `329b5c37ea55dd362fa4fcb5d8272e1db65150c637e0c953624f2d216ad3e75d` |
| `mach.gold.bcm2837`（含触摸驱动）| 14,695,944 | `96c8b3cb056fd38f6d07520201e6345abf598529efe74edc2b487ed544d18296` |
| `userland/root.apfs`（含 GL 库）| 5,849,088 | `bb1332916747c55a26fe3b5d226a44613f4cafcfb9d81428320e13f1940aa2f3` |
| Mesa `libOSMesa.8.dylib` | 14,795,132 | `68dce8edf8580ace42a3f82beee2d4198daaa06822850bf3e3835cf2c3b6b26f` |
| Mesa 源码包 `mesa-25.0.7.tar.xz` | 46,849,080 | `592272df3cf01e85e7db300c449df5061092574d099da275d19e97ef0510f8a6` |

---

## 13. 与仓库的一致性

仓库 `xnu/files/` 共 **124 个补丁文件**：

- 缺失：**0**
- 内容不同的：**5 个**，全部是 gold 必需的有意改动

```
bsd/dev/redwood_emmc.c     + SD 块设备（sd_root）+ 内核日志写 SD + 屏幕控制台
bsd/dev/redwood_input.c    + 上述组件的初始化调用
bsd/dev/redwood_ufs.c      UFS 基址 0x112b0000 → 0x11270000
bsd/dev/redwood_ufshc.c    同上
bsd/sys/redwood_emmc.h     + redwood_sd_root / sd_devfs 声明
```

新增（仓库没有）：`bsd/dev/redwood_gt9916.c`（gold 触摸）、`bsd/dev/redwood_font8x16.h`。

---

## 14. 现在能跑到哪（理论天花板）

链路：`backboardd` → `libredwood.dylib`（注入）→ 发现 `RedwoodMali` 服务 →
加载 `/redwood/lib/libredwood-gl.dylib` → `eagl` → `libOSMesa`（panfrost 或 **softpipe**）→
CoreAnimation 渲染 → `MiniIOMobileFramebuffer` 呈现到 `0x73c10000` → 屏幕。

**结论：理论上可以到"iOS 界面显示出来"（SpringBoard 画面）。**

三个风险点：

| 风险 | 影响 |
|---|---|
| Mali-G57 是 Valhall，而 `redwood_mali.c` 按 G52（Bifrost）写 | GPU 可能起不来 → 退回 **softpipe** 纯 CPU 渲染（能画，但个位数 fps）|
| `MiniIOMobileFramebuffer` 的呈现未在实机验证 | 若不通，画面画在别处、屏幕仍黑 |
| 触摸固件未灌 | **一定摸不动** |

---

## 15. 经验教训（方法论）

1. **先读日志，再改代码。** 本项目几乎每个"玄学"现象最后都落在一行具体数字上：
   `0xff8000`（延时单位错）、`0x9f8000`（映射会分配内存）、`RXCNT` 是字数、`DTYPE=0`。
2. **"挂载成功"不等于数据正确。** APFS 超块在偏移 0，坏镜像照样能挂上，然后在查目录时
   以 ENOENT/ENOEXEC 报错 —— 这类错误必须怀疑**数据通路**，而不是文件系统实现。
3. **仓库的约定往往有语义。** `v_display=1` 不是开关，是"把屏幕交给 iOS"；
   理解它之后，"黑屏"从 bug 变成了进度指示。
4. **能复用就复用，但要看清楚适配边界。** `redwood_goodix.c` 的**芯片协议**可直接复用，
   它的**总线半**（Qualcomm GENI/RPMh/TLMM）完全不能用；`redwood_tcm.c` 的**MTK SPI 传输**
   可直接复用，它的**芯片协议**不适用。
5. **传输大小先测准，再估算时间。** 一次 `Content-Length` 的误读，让下载方案绕了将近两小时。
6. **单连接慢就并行。** 服务器支持 Range 时，16 路分片把 6 KB/s 变成 140 KB/s。
7. **每次刷机留下可恢复路径与 sha256**，并且只改一个变量。
8. **脚本落盘再执行。** 内联多行 bash 经 PowerShell → WSL 的引号处理反复被拆坏，
   这是本项目最无谓的时间损耗之一。

---

## 16. 下一步

1. **刷 `out-gold-touch.img`**，看三行日志判断走到哪：
   `mali: GPU_ID …`（GPU 起没起）、`goodix: …`（触摸有无固件）、
   `libredwood-gl` / `eagl`（渲染器选的是 panfrost 还是 softpipe）。
2. **取触摸固件** `gt9916r_ts_fw_tm.bin`（手机 `/vendor` 或 `/odm`），
   在 loader 里加 SPI4 + Goodix 固件下载。
3. 若 GPU 起不来：按 Valhall（G57）修正 `redwood_mali.c` 的寄存器/时钟序列。
4. 之后才是音频、Wi-Fi、蜂窝（均未开始）。
