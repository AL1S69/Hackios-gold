# Hackios-gold

Redmi Note13 5G的IOS构建库

## HakiOS · Gold

Redmi Note 13 5G（`gold` / MT6833 / Mali-G57 MC2）上的 XNU 8796.121.2 + iOS 16.5（20F66）移植研究。**GOLD50 是待实测的开发快照，不是日用 ROM。** 仅针对测试机 2312DRAABC 的硬件与特定 SD 布局，不能按营销名称推定兼容。

[构建与 CI](docs/BUILD.md) · [SD 分区与部署](docs/SD.md) · [问题、修复和待办](docs/BUGS.md) · [历史索引](research/README.md) · [最新校验值](docs/GOLD50.json) · [来源与分发](NOTICE.md)

## 启动路径

GOLD51：手动确认和超时启动均立即清除菜单，不再停留在“正在启动”。内核和用户态沿用 GOLD50。

原厂 LK → Android boot v4 内的 mtkloader → Android / Recovery / Fastboot / iOS。不是替换 LK 分区。音量键移动，电源键确认，60 秒无有效操作默认 Android。iOS 返回和异常恢复优先于菜单。独立 CPU5 看守，正常返回约 810 秒，看守约 870 秒。不要把超时当作随机重启。

<img src="docs/menu.png" alt="GOLD48 菜单模拟画面，时间温度为示例" width="270">

## 实机证据与本轮改动

- 之前实测：XNU 7 核运行（5×A55 + 2×A76）、3071 MiB 内存窗口、SD p2 只读 APFS、FT3683G、Panfrost GLES 桌面、MT6359P 震动。GOLD49 的日志仍有 `gate=1 request=Panfrost` 和长按到 PMIF 的记录。
- GOLD50 **重新编译了内核**，不是沿用 GOLD47。保存的电量均无效时才按 ADC0 和 Gold 25°C 曲线估算，绝不据此控制充电。辅助功能首页改用精简列表，链接系统子页；在列表末提供三张静态壁纸循环切换。功能须上机确认。
- 未完成：原生壁纸编辑、完整无障碍服务、持久化、扬声器/听筒/麦克风、Wi-Fi、蓝牙、物理高刷、亮度、可靠充电状态等。详见问题表。iOS 18 实验暂停。

## GitHub 云端构建 XNU

[Build XNU · Gold ARM64](https://github.com/AL1S69/Hackios-gold/actions/workflows/build-xnu.yml) → **Run workflow** → main → 4 jobs。使用 GitHub 托管 Ubuntu，不需要自建服务器。展开第 06 步看实时进度，成功后在 Artifacts 下载 Gold 内核与 SHA-256，保留 7 天。**不是可直接刷写的 boot 镜像。** [云端依赖与本地版差异](docs/BUILD.md#github-actions)。

## 快速验证（Linux）

```bash
bash tools/build.sh test
bash tools/kernel.sh --assemble   # 没有本地基线时从 Apple 官方 Git 拉取固定提交
```

本地原版多板型内核和整包构建需自备 SDK、依赖和私有输入；Git 仓库不含 iOS、Android 原厂 boot、固件或可直接刷写的整包。不要在手机上直接执行研究归档中的旧脚本；部分会写分区或重启。当前构建命令不操作设备。原始开发机上的 `local/` 和 `out/` 已忽略，**不要强制加入 Git，也不要把整个工作目录作为公开压缩包**。

## 源码布局

| 目录 | 作用 |
|---|---|
| `kernel/base.patch`、`kernel/overlay/` | 对固定 Apple XNU 的补丁和新增源码；当前 Gold 驱动已落到最终编译文件名 |
| `loader/` | ARM64 裸机 loader、四项菜单、RTC/NTC、SD、GPU 初始化和返回路径 |
| `userland/gold/` | 当前 SpringBoard、Preferences、backboardd 及健康检查的 Gold 版本 |
| `userland/src/` | 移植框架源码参考；存在其他板型代码，不代表已启用 |
| `tools/`、`tests/` | 装配、构建、打包、离线验证、APFS 工具与回归测试 |
| `sd/` | Android 端勘测脚本、部署模板、生成器和稀疏文件测试 |
| `research/` | 立项文档、实验脚本、补丁与历史镜像哈希，不是当前构建入口 |
