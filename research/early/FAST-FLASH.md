# 快速刷机流程（gold / Redmi Note 13 5G）

以后刷镜像**不用 WSL、不用 fastboot、不用进 bootloader**。

## 为什么能这样

设备有 root（Magisk Alpha，镜像自带），所以可以直接在 Android 里 `dd` 写分区。

实测对比（同一个 64 MiB 镜像）：

| 方式 | 耗时 | 代价 |
| --- | --- | --- |
| WSL + usbipd + fastboot（旧） | **约 50–60 秒** | 要进 bootloader、USB 重新枚举、adb 断开、每次都可能丢连接 |
| **root + dd（新）** | **约 5 秒** | 只需 adb；push 4.2 s + dd 0.8 s |

`dd` 写入速度 529 MB/s，瓶颈只在 `adb push`（15–20 MiB/s）。

## 用法

```powershell
# 刷 boot_a 并重启
.\scripts\flash-image.ps1 -Image .\out\...\xiaomi-gold-lk-boot-v4.img -Partition boot_a -Reboot

# 只刷不重启
.\scripts\flash-image.ps1 -Image .\_ref\device\boot_a_rooted_alpha.img
```

脚本会做三道校验，任何一步不符就中止：

1. 本地文件 sha256
2. push 到手机后重新 `sha256sum` 比对
3. `dd` 写入后再读分区比对

另外会先确认：设备已 root、目标分区存在、镜像不大于分区。

## 手动等价命令

```bash
adb push image.img /sdcard/t.img
adb shell su -c 'sha256sum /sdcard/t.img'          # 与本地比对
adb shell su -c 'dd if=/sdcard/t.img of=/dev/block/by-name/boot_a bs=1M; sync'
adb shell su -c 'sha256sum /dev/block/by-name/boot_a'
adb shell su -c 'rm -f /sdcard/t.img'
adb reboot
```

## 回退

```powershell
.\scripts\flash-image.ps1 -Image .\_ref\device\boot_a_rooted_alpha.img -Reboot
```

`boot_a_rooted_alpha.img` = `63e1a3cd53610f5c…`，**自带 Magisk Alpha**（不是原厂）。
刷它即恢复 root，但需要装 Magisk App 才能授权 `su`。

## 提速要点

1. **别 pad 到分区大小**。`pack-boot-v4` 加 `--pad` 会产出 64 MiB，
   不 pad 只有 450 KB —— 同样的流程，时间从 5 秒降到不到 1 秒。
   `device.mk` 里的 `BOOT_PAD := 1` 可以在做快速迭代时去掉。
2. 用现在这根线（15–20 MiB/s）；旧线只有 1 MB/s 级别。

## 为什么放弃 Windows fastboot

`USB\VID_18D1&PID_D00D`（bootloader 接口）在 Windows 上是 **Status: Error**，
没有绑定驱动。装 Google USB 驱动可以解决，但 `dl.google.com` 现在下载超时。
既然 root+dd 更快也更稳，就不折腾驱动了。

## 注意

- 写 `boot_a` 时 Android 正在运行也没关系：该分区未挂载。
- 写的是**当前槽位**（`_a`）。`boot_b` 内容来源不明（`9df392c1…`），不要拿它当备份。
- 每次刷完重启前，确认手边有 `boot_a_rooted_alpha.img`。
