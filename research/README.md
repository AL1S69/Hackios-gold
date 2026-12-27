# 从立项到 GOLD50

这里按成果归档，不伪造旧提交。`early/` 保留最初的技术备忘，`rounds/` 选录各轮脚本、补丁和单测，`versions.json` 收录能找到清单的历史整包哈希。旧文档中的“目前”和路径仅适用于当时，路径已作脱敏。它们可能依赖已清理的临时目录、参考树、编译缓存和原厂文件。**请勿批量运行历史脚本**。原开发机 `local/history/` 另存更完整的源码材料，不用于自动构建或发布。

| 时期 | 重点 | 入口 |
|---|---|---|
| 2026-12-04 至 12-13 | 立项、板级描述、回退启动、Darwin、初始存储路线、APFS、点火 | [立项记录](early/PROJECT-HISTORY.md)、[工作日志](early/WORKLOG.md)、[早期教训](early/LESSONS.md) |
| 启动链 / SD | 放弃内置 UFS 部署，外卡 4-bit、早期调试日志槽、SD 根与 RAM 根比较 | [SD 设计](early/SD-DRIVER-DESIGN.md)、[APFS](early/APFS-PORT.md)、[UFS](early/UFS-DRIVER.md) |
| G10–15 | 用户态、桌面、显示/HID、FT3683G | [早期脚本](rounds/scripts/)、[G15](rounds/gold15/) |
| G16–24 | PMIC、GPU 电源域、JM 作业、硬件自检和进程交接 | [G19](rounds/gold19/)、[G24](rounds/gold24/) |
| G25–33 | 绘制覆盖率、Mesa/Gallium、G57 勘误、页表属性与 Panfrost | [G29](rounds/gold29/)、[G31](rounds/gpu31/)、[关键修复 G32](rounds/gpu32/) |
| G34–38 | 合成优化、壁纸、电量、RTC、SD 只读根和早期马达试验 | [G36](rounds/gold36/)、[G38](rounds/gold38/) |
| G39–45 | 本地化回退、合成队列、七核验证、无线服务回归与马达成功 | [G39](rounds/gold39/)、[G42](rounds/gold42/)、[G44](rounds/gold44/)。G45 是 G43 loader 重标 + G43 辅助卷 + G44 内核。 |
| G46–49 | GPU/SD 回归修复、长按触觉、四项菜单、设置崩溃定位 | [G47](rounds/gold47/)、[G48](rounds/gold48/)、[G49](rounds/gold49/) |
| G50 | 电量计无效时的电压估算、辅助功能兼容首页、三张静态壁纸切换 | [问题表](../docs/BUGS.md)、[构建记录](../docs/GOLD50.json) |

优先级：保住 Android 回退、只读 SD、Panfrost 门控与七核；再逐项验证用户态和外设。iOS 18.6.2（22G100）只做过离线研究，未替换 20F66。历史清单有缺号，不推断缺失版本结果。
