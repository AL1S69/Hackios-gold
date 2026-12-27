# gold 首启测试说明（可刷入产物已就绪）

> 产物位置：`YukinoXNU/out/xiaomi-gold/candidates/1b191cb/boot-test-1/gold-lk-boot-v4-boot-test.img`
> 也有一份在工作区：`_ref/device/`（见下）

## 一、这个镜像是什么

| 项 | 值 |
|---|---|
| boot 镜像 | 67,108,864 B（boot_a 分区容量）|
| **sha256** | **`dc5e3acbe9227097ebd69cd0b299d16f2d272eca319165a3de8e1bfaa7c4af16`** |
| LK Image（压缩前） | 46,733,584 B，sha256 `dee944fb…` |
| 内核 | 11,679,568 B，sha256 `2ea5f241…`（含 UFS 驱动 + MTK 私有寄存器诊断）|
| payload 容器 | `YUKXNU01`，命令行为 `-v keepsyms=1 rd=md0 yukino-test-init=1` |
| 内嵌根文件系统 | HFSX 33 MiB，含自编 PID 1（`/sbin/launchd`）|
| 压缩后内核槽 | 4.34 MiB（厂商 loader 上限约 15 MiB，安全）|

**它做了什么**：原厂 bootloader → 我们的 LK（画面出日志与菜单）→ LK 等待 6 秒后
**自动确认默认项 XNU**（因为这台机器的电源键在 PMIC 上、目前读不到）→ 把内存中的
XNU 内核和 HFS 根镜像交接给内核 → XNU 尝试挂 `/dev/md0` 作为根并启动 `/sbin/launchd`。

## 二、预期现象（按顺序看屏幕）

| 阶段 | 屏幕上应该看到 | 含义 |
|---|---|---|
| 1 | LK 启动日志、`YukinoXNU Booted`、`platform=mediatek name=MT6833` | **已验证过**，一定能到 |
| 2 | 菜单三行（Android / XNU / Advanced），`> XNU` 光标 | 已验证过 |
| 3 | `YukinoXNU: no readable confirm key; default entry auto-boots in 6s` | 本次新增 |
| 4 | `YukinoXNU: auto-confirming the default (XNU) entry` | 本次新增，**说明自动确认生效** |
| 5 | `YukinoXNU: XNU early stage=xx` 之类的早期 trace 文本 | **如果看到，说明 XNU 开始执行了**——这是本次最关键的一步 |
| 6 | 屏幕变化/卡住/黑屏/自动重启 | 都是有用信息，记录下来 |

**重要**：如果第 5 步出现任何 `XNU early stage=` 字样，请**拍照**——那是 XNU 入口
第一条证据。如果只到第 4 步就黑屏或循环，也拍照。

## 三、刷入（Windows 侧，两条命令）

手机连电脑、正常开机（Android 状态）即可，不需要手动按键进 fastboot。

```powershell
# 1) 切 fastboot、挂到 WSL、刷入、重启，脚本一次做完
wsl -d Ubuntu -u root -- bash /work/gold/scripts/flash-ramoops-fastboot.sh
```

该脚本会：`adb reboot bootloader` → `usbipd attach --wsl` → `fastboot flash boot_a` →
`fastboot reboot`，最后观察 90 秒 adb 是否回来。

**如果脚本报 "no fastboot device"**：说明设备没进 fastboot，长按电源 10–15 秒关机，
再按住**音量下 + 电源**进 fastboot，然后重跑脚本。

### 可选：先试非破坏性 RAM 启动

```powershell
# 不写任何分区，只在内存里启动；本机此前失败过，但值得一试
wsl -d Ubuntu -u root -- bash -c "usbipd attach --wsl --busid $(usbipd list | awk '/18d1:d00d/{print $1}'); fastboot boot /home/builder/hakios/YukinoXNU/out/xiaomi-gold-lk-boot-v4.img"
```

成功的话屏幕会直接走上面的流程，且 `boot_a` 不被改动。

## 四、恢复（出问题就执行这一条）

```powershell
wsl -d Ubuntu -u root -- bash -c "usbipd attach --wsl --busid $(usbipd list | awk '/18d1:d00d/{print $1}'); fastboot flash boot_a /home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img; fastboot reboot"
```

该镜像 sha256 `63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577`
—— **自带 Magisk Alpha**，刷回后 Android 与 root 都恢复（需装 Magisk App 才能授权 su）。

如果设备卡在菜单/循环、连不上 adb：长按电源 10–15 秒强制关机 → 音量下 + 电源进
fastboot → 执行上面这条恢复命令。

## 五、测完把日志取回来

刷回 root 镜像、Android 起来之后，执行：

```powershell
wsl -d Ubuntu -u root -- bash /work/gold/scripts/restore-and-read-pstore.sh
```

它会恢复 root 镜像并读取 LK 写在 ramoops 里的日志（`/sys/fs/pstore/console-ramoops-0`）。

> 注意：**不要用长按电源强制断电后再取 pstore**——断电会丢 DRAM 内容。要用恢复脚本
> 走 fastboot 刷回，这样上一次启动的 ramoops 才保留。

## 六、诚实的预期

- 这台机器上 **XNU 还从未真正启动过**。内核是我们离线编出来的，入口契约（ADT /
  boot_args / 页表 / GIC / 计时器）都按源码核对过，但没有硬件验证。
- 因此**失败是正常结果**，本次测试的价值在于：**确认 XNU 入口能执行到哪一步**。
- 最可能的三种情况：
  1. 看到 `XNU early stage=xx` 后停住 → 有进展，按 stage 号定位
  2. 菜单后直接黑屏/重启 → XNU 入口即异常，需要看 pstore
  3. 一直停在菜单 → 自动确认没生效（检查屏上第 3、4 行是否出现）

## 七、我这边的下一步（你测试前）

1. 等你反馈屏幕现象
2. 若第 5 步出现 stage 号，按 stage 定位到具体子系统
3. 若完全没有 XNU 迹象，先做"最小标记内核"实验，确认 payload 是否被 LK 正确交接
