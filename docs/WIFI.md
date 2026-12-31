# Gold Wi-Fi · GOLD52

Android 实机属性 `vendor.connsys.adie.chipid=0x6631`，固件标识 `PALMER_SOC2_2_E1_MT6631_ASIC`。同一 vendor 同时放了 6635 的 `1a_1`，不要混用。参考 [小米 gold-s-oss 的 MT6833 平台代码](https://github.com/MiCode/MTK_kernel_modules/blob/d917ec30f6814f976c484482274ed1eb0b075ef6/connectivity/common/common_main/platform/mt6833.c#L2311-L2404) 和 [WMT 头定义](https://github.com/MiCode/MTK_kernel_modules/blob/d917ec30f6814f976c484482274ed1eb0b075ef6/connectivity/common/common_main/core/include/wmt_core.h#L441-L449)。不是 Xaga 的 MT6637，也不能开启原 MT6768 的 connsys_step。旧代码使用不同的 PWRAP、BTIF DMA 和固件寻址。

本地 `bash tools/build.sh root` 现在需要 `local/inputs/wifi/` 中的 `soc2_2_ram_mcu_1_1_hdr.bin`、`soc2_2_ram_wifi_1_1_hdr.bin`、`WIFI_RAM_CODE_soc2_2_1_1.bin`，仅从自己设备取得。`tools/wifi52.py` 核验哈希与版本，保留完整文件于辅助卷 `/redwood/fw/connsys/`。不是加载到无线 MCU。`pack` 生成 `out/GOLD52-pack.img`，`reference` 仍为 G50。云端内核构建不需要、也不会上传这些文件。

G52 在选择 iOS、看守已启动、SD 验证通过后，检查 CONN 双状态及隔离、MT6359P 身份和共享供电。只对未启用的固定 1.8 V VCN18 做一次短开关、监测和恢复。没有修改电压选择器、总线保护、EMI 或启动射频。没有启动 wifid。读取日志 `G52 WiFi`：`ACK restored` 仅证明供电验证通过；`skipped prerequisites` 表示状态不满足；`no ACK restored` 表示开启未确认；恢复失败则重启，不继续 XNU。

下一步需得到启动时真实的 CONSYS EMI 和 Wi-Fi DMA 分配。DT 动态预留为 5/6 MiB，不能把 Android iomem 中的空洞直接当可写地址。核验 RC/legacy、VCN33、时钟与复位后才能访问芯片 ID；其后再做 MCU 启动、WMT 应答、Gen4m 数据通路和 iOS 接口。未能扫描或联网。
