# gold（MT6833）驱动移植 · 设备侧资源清单与修复计划

本文件记录**从设备上提取到的全部驱动资源**，以及每一项对应的 HakiOS 缺口与修复路径。
所有固件都在 `_ref/device/firmware/`（34 个文件，7.8 MB），**不可分发、不入库**。

## 1. 设备确认

| 项 | 值 | 来源 |
| --- | --- | --- |
| 平台 | `mt6833` | `getprop ro.board.platform` |
| 内核 | `5.10.252-android12-9-Kirara-R-MTK-26Y0314B` | `uname -a` |
| **UFS 控制器** | **`11270000.ufshci` → `0x11270000`** | `/sys/devices/platform/` |
| 触摸 SPI | **`spi4@11018000`**，下挂 `focaltech@0` + `goodix-touch@0` | 设备树 |
| CONNSYS | `consys@18002000`，`reg` 192 字节（6 个区域） | 设备树 |
| Mali | `mali@13000000` | 设备树 |

## 2. 提取到的固件（全 34 个）

### 2.1 触摸 —— FocalTech FT3683G

| 文件 | 大小 | 用途 |
| --- | --- | --- |
| `focaltech_ts_fw_CSOT.bin` | 156,804 B | **CSOT 面板**触摸固件 |
| `focaltech_ts_fw_CSOT_mask0x01.bin` | 156,804 B | CSOT 变体（mask 0x01） |
| `focaltech_ts_fw_TianMa.bin` | 158,184 B | **天马面板**触摸固件 |
| `Conf_MultipleTest_CSOT.ini` | 31,102 B | CSOT 测试配置 |
| `Conf_MultipleTest_TianMa.ini` | 31,961 B | 天马测试配置 |

> 两个面板供应商各有固件，说明同一机型两种屏。**必须实测确认是哪种**，
> 或先读触摸芯片 ID 再选。备选 Goodix：`gt9916r_ts_fw_tm.bin`（223,744 B）、
> `goodix_cfg_group.bin`（1,643 B）。

### 2.2 Wi-Fi / 蓝牙（CONNSYS）

| 文件 | 大小 | 用途 |
| --- | --- | --- |
| `WIFI_RAM_CODE_soc2_2_1_1.bin` | 739,532 B | **Wi-Fi 固件**（主） |
| `WIFI_RAM_CODE_soc2_2_1a_1.bin` | 728,268 B | Wi-Fi 固件（变体 a） |
| `soc2_2_ram_wifi_1_1_hdr.bin` | 241,508 B | Wi-Fi 头部 |
| `soc2_2_ram_wifi_1a_1_hdr.bin` | 243,568 B | Wi-Fi 头部（变体） |
| `soc2_2_ram_bt_1_1_hdr.bin` | 688,780 B | 蓝牙固件 |
| `soc2_2_ram_bt_1a_1_hdr.bin` | 690,700 B | 蓝牙（变体） |
| `soc2_2_ram_mcu_1_1_hdr.bin` | 186,544 B | CONNSYS MCU |
| `soc2_2_ram_mcu_1a_1_hdr.bin` | 185,940 B | CONNSYS MCU（变体） |
| `WMT_SOC.cfg` | 195 B | WMT 配置 |
| `wifi.cfg` | 417 B | Wi-Fi 配置 |
| `txpowerctrl.cfg` | 1,250 B | 发射功率表 |
| `BT_FW.cfg` | 443 B | 蓝牙配置 |

**注意**：`soc2_2` 是 **CONNSYS 的型号代次**，不是 MT6631。HakiOS 现有
`connsys-mt6631` 驱动是给 Infinix（MT6768）的，gold 用的是 **soc2_2 这一代**，
`mtkconnsys.h` 里的寄存器序列需要按代次调整。

### 2.3 音频 / 功放

| 文件 | 大小 | 用途 |
| --- | --- | --- |
| `aw87xxx_acf.bin` | 1,434 B | **AW87xxx 功放配置** |
| `awinic_params.bin` | 49,616 B | AWINIC 参数 |
| `awinic_sinwave_params.bin` | 16,416 B | 正弦波参数 |
| `lib3a.ccu` | 2,648,384 B | 相机 3A 协处理固件 |

### 2.4 其他

`mt6631_fm_v1_patch.bin` / `_coeff.bin`（FM 收音）、`mt6635_fm_*`（另一代 FM）、
`st21nfc_fw.bin` / `st21nfc_fw7.bin`（NFC）、`remoteproc_scp`（SCP 传感器协处理）、
`sipa.bin`、`fm_cust.cfg`。

## 3. 每项的修复路径

### 3.1 UFS 读取（当前最大阻塞，最优先）

**问题**：loader 的 `load_system_image()` 用 `msdc_read()` 读 eMMC，UFS 上超时，
日志 `no xnusys partition on the flash (or the GPT could not be read)`。

**已知**：
- 控制器基址 **`0x11270000`**
- 官方驱动 `drivers/scsi/ufs/ufs-mediatek.c`（通用 MTK UFSHCI，compatible `mediatek,mt8183-ufshci`）
- 设备树标志：`mediatek,ufs-disable-ah8`、`mediatek,ufs-qos`、`mediatek,ufs-boost-crypt`、
  `mediatek,refclk_ctrl`、`boost-crypt-vcore-min`

**方案**：写 `mtkloader/ufs.h`，实现与 `msdc.h` 同签名的 `msdc_read(lba, blocks, dst)`，
内部走 UFSHCI：
1. 读 `REG_CONTROLLER_CAPABILITIES (0x00)` 确认控制器在线
2. `DME_LINK_STARTUP` 建立链路（若 LK 已建立则跳过）
3. 构造 SCSI READ(10) 经 UTP 传输请求
4. 轮询 `UTP_TRD` 完成，把数据拷到 `dst`

### 3.2 触摸（第二优先）

**已有**：SPI4 基址 `0x11018000`、固件、两个供应商的 bin。

**待做**：
- 从设备树读 `focaltech@0` 的 `interrupt-gpios` / `reset-gpios`
- 解 `Conf_MultipleTest_*.ini` 确认面板类型（或运行时读芯片 ID）
- 实现 `bsd/dev/mtk_touch_ft3683g.c`：SPI 读芯片 ID → 加载对应固件 → 上报 `hakios_touch_post`

### 3.3 Wi-Fi（第三优先）

**已有**：soc2_2 全系列固件。

**待做**：
- `soc/mt6833.toml` 补 `conn_wbg`、`conn_misc_on`（从 `consys@18002000` 的 `reg` 192 字节解出）
- `mtkconnsys.h` 按 soc2_2 代次调整
- 板级 `[connsys]` 填 EMI / wifi_dma 内存区间

### 3.4 GPU（已解锁）

`mfgcfg = 0x13fbf000` 已确认并写入，`boards.py status` 显示 `gpu-mali-g52 can be listed`。

**待做**：gold 自己的 GPU 固件（**本机 /vendor/firmware 里没有 Mali 固件**，
说明 GPU 固件在 `vendor_boot` 或 GPU 驱动的 `gpu_mali` 目录内嵌），需另行提取。

## 4. 下一步

1. **写 UFS 驱动**（3.1）—— 没有它系统根永远加载不了
2. 触摸固件选型与 SPI 驱动（3.2）
3. CONNSYS 寄存器补齐（3.3）

> 全部固件已就位，剩下都是代码工作，不再需要从设备提取。
