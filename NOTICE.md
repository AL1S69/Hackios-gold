# 来源与分发边界

此目录整理 Redmi Note 13 5G 的板级移植、实验和验证资料，不是 Apple、小米或联发科官方发布。保留各来源的许可、作者注释和文件头。不以一个新许可证覆盖所有第三方内容。尚未逐文件确认所有衍生内容的再分发许可，公开发布前请复核；尤其留意移植框架、生成图形、历史补丁以及设备专用代码。

- [Apple XNU](https://github.com/apple-oss-distributions/xnu/tree/c54f35ca767986246321eb901baf8f5ff7923f6a)：基线、[Apple Public Source License](kernel/APPLE_LICENSE)。Gold 修改见 kernel/base.patch 和 overlay。公开部署时请遵守适用的源代码提供、变更说明与公告要求。
- [HakiOS](https://github.com/oosexgang/hakios-xnu-kernel) 的 MTK / redwood 工程及本地 SLNeko-XNU 参考树是移植基础。保留 redwood 历史命名；不是所有编译单元都在 Gold 开启。
- [Xaga](https://github.com/lizi600jin/hakios-xaga/tree/96a3f2c43668a78624ea17c2f12ae68bda6f53f7)：启动链、显示、音频和无线对照。另参考 [Thyme](https://github.com/printlndarling/hakios-thyme)、[Zircon](https://github.com/MeowIce/ios4zircon) 和 [小米内核源码](https://github.com/MiCode/Xiaomi_Kernel_OpenSource)。参考仓库的功能不等于本机支持。
- [Mesa / Panfrost](https://gitlab.freedesktop.org/mesa/mesa)、[libdeflate](kernel/overlay/bsd/miscfs/apfs/libdeflate/COPYING) 等按各自许可。未将完整参考仓库、专有系统和用户数据一起上传。
- `local/` 包含 SDK、专有输入、个人开发环境档案、历史自包含 SD 脚本和参考镜像，`out/` 是构建产物。两者只在本地，禁止强制加入 Git。发布前使用 `git ls-files` 及 `git archive` 检查，不要直接压缩整个工作目录。安全默认值为不自动刷机、不推送、不上传二进制。
