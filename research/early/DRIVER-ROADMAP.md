# 后续驱动路线图（WiFi / 蓝牙 / 声音 / 振动 / 显示触摸 / App Store 联网）

> 方法依据：[UniXNU 开发驱动](https://unixnu.com/zh/porting/driver-development)、
> [Wi-Fi](https://unixnu.com/zh/porting/network)、[蓝牙](https://unixnu.com/zh/porting/bluetooth)、
> [显示与亮度](https://unixnu.com/zh/porting/display)、[DSP/音频/电源](https://unixnu.com/zh/porting/power)。
> 硬件依据：gold 本机 DTB + 已提取的 `/vendor/firmware`（34 个文件）。

## 总原则（先记这三条）

1. **三层选一**：XNU 之前的显示/输入/存储 → UEFI 驱动；XNU 内的平台/CPU/存储/显示/GPU → 内置 XNU 驱动；外部加载器注入 → kext。我们走**内置 XNU 驱动**。
2. **依赖顺序**：平台内存/中断/DMA → 存储 → 显示 → 输入 → GPU → WiFi → 蓝牙 → USB → 音频。
3. **每个驱动都要有"可观察结果"**：日志行、设备节点、或屏幕/声音的实际变化。没有验收点的实现不算完成。

---

## 1. 显示与刷新率（120 Hz）

| 项 | gold 事实 |
|---|---|
| 面板 | 1080×2400，`panel1@0`，双供应商（CSOT / TianMa，见固件 `Conf_MultipleTest_*.ini`）|
| 显示控制器 | OVL0_2L `0x14006000`（活动扫描层）|
| Framebuffer | `0x73c10000`，stride 4352，BGRA |
| 帧率线索 | `atag,videolfb-fps = 0x1770`；`fpsgo` 节点；`disp_wait_dsi0_te` |
| 背光 | MT6359P 上的 `mt6359p_vcn*` 系列（非 I2C backlight 芯片）|

**方法**（UniXNU 显示页）
1. 先确认固件扫描输出正常（我们 LK 已验证：`framebuffer 0x73c10000 wxh=1080x2400 stride=4352`）。
2. 内核显示后端接管 `PE_current_console` 的帧缓冲，做 present/swap。
3. **刷新率**：读控制器 vsync 计数器测实际帧时序；OS 侧用 `vsync=120` 请求高刷（参考实现做法）。
   面板是 **video mode 持续扫描**（我们在 LK 已确认 `present=0` 也能出画面），所以"提交帧"不是必须的，
   关键是**按 vsync 节流**，否则会撕裂或空转。
4. 背光走 MT6359P 寄存器 + `IODisplayParameters`（`brightness` / `BrightnessMilliNits`）发布。

**验收**：`[display]` 日志出现实际 vsync 计数、刷新率；滑动列表不撕裂；亮度滑块生效。

**风险**：双供应商面板时序不同 → 需要按 panel id 选择时序表。

---

## 2. 触控

| 项 | gold 事实 |
|---|---|
| 候选 A | FocalTech **FT3683G**（`focaltech,fts`）@ SPI4 `0x11018000` |
| 候选 B | Goodix **GT9916R**（`goodix,gt9916`）|
| 固件 | `focaltech_ts_fw_CSOT.bin`、`focaltech_ts_fw_TianMa.bin`、`gt9916r_ts_fw_tm.bin` |
| 中断 | DTS 有 `mi,esd-err-irq-gpio`（ESD 复位）|

**注意**：DTB 里同时存在 FocalTech 与 Goodix 节点，**实际是哪一颗需在真机运行时判定**
（读 SPI/ I2C 总线上的 chip id），不能按文件名猜。

**方法**：SPI 驱动 + 中断 + 上报到 `/dev/redwood-touch`（HakiOS 的输入 ABI），
多指坐标按 `display-coords 1080×2400` 换算。参考项目 xaga 用 Novatek 的同类路径。

**验收**：`/dev/redwood-touch` 能读到单点/多点坐标；屏幕点击位置正确。

---

## 3. 声音（AFE + AW87xxx）

| 项 | gold 事实 |
|---|---|
| 音频基址 | `audio_base = <0x17000000>`；AFE 时钟域 |
| 功放 | **AWINIC AW87xxx**（`aw87xxx_pa@5b`，I2C）|
| 固件 | `aw87xxx_acf.bin`、`awinic_params.bin`、`awinic_sinwave_params.bin` |
| 耳机检测 | MT6359P `accdet` |
| I2S | `aud_gpio_i2s0..5` 引脚组 |

**方法**（UniXNU 音频页思路，换成 MTK AFE）：
1. 传输层：MTK AFE 的 DL1/UL1 内存接口 + I2S 主时钟（不是 Qualcomm 的 GPR/AudioReach）。
2. 设备协议：I2C 配置 AW87xxx（增益、bypass、启动序列）。
3. OS 服务：发布音频端点给 iOS 的 HAL（参考 HakiOS 的 `/dev/redwood-audio` sink + `RedwoodAudio.driver`）。

**第一步只做扬声器播放**（参考项目 xaga 也是先打通 AFE DL1 → I2S → 功放）；
麦克风与耳机检测后置。

**验收**：`[audio]` 路由启动、播放已知 PCM、声音从扬声器出来；CoreAudio 的 host clock 常量要与 MTK 时基一致（否则周期会偏）。

---

## 4. 振动

| 项 | gold 事实 |
|---|---|
| 节点 | `vibrator@0`，`compatible = "mediatek,vibrator"` |
| 供电 | `regulator_vibrator`（`regulator-vibrator`）|
| 方式 | MTK 的 vibrator 驱动走寄存器/LED 控制器，不是 AW8697 这类 I2C 触觉芯片 |

**方法**：按 MTK `mediatek,vibrator` 的寄存器协议（`mtk_vibrator` 驱动）做**有限时长脉冲**：
写启动位 → 定时关闭。HakiOS 的 xaga 用 `/dev/redwood-haptic` 暴露"单次 30ms 脉冲"的简单 ABI，
我们可以照做（不需要波形、不需要 autostart）。

**验收**：`echo 1 > /dev/redwood-haptic` 触发一次震动；长按图标有反馈。

**风险低**：这是所有驱动里最简单的一个，适合作为"第一个能立刻验证"的外设。

---

## 5. WiFi（CONNSYS soc2_2）

| 项 | gold 事实 |
|---|---|
| 控制器 | `wifi@18000000`，`compatible = "mediatek,wifi"`（AXI CONNSYS，非 PCIe）|
| 固件代次 | **soc2_2**（`WIFI_RAM_CODE_soc2_2_1_1.bin`、`soc2_2_ram_wifi_1_1_hdr.bin`）|
| 配套固件 | `soc2_2_ram_mcu_1_1_hdr.bin`、`WMT_SOC.cfg` |
| 供电 | MT6359P `ldo_vcn33_1_wifi` / `ldo_vcn33_2_wifi` |
| 内存 | `wifi-reserve-memory`（reserved-memory）|
| 参考项目状态 | xaga（MT6895，soc7_0）**也还没做成**；HakiOS 估计 "2 周" |

**方法**（MTK 路线，与 UniXNU 的高通 PCIe 路线不同）：
1. **不适用 PCIe 步骤**——MTK CONNSYS 是挂在 AXI 上的子系统，走 **WFDMA 环形队列 + WMT 协议**
   （HCI/WIFI 命令经 WMT 封装），固件由 `soc2_2_ram_wifi_*_hdr.bin` 下载。
2. 需要先有：**平台中断/DMA**、reserved-memory 映射、`ldo_vcn33_*` 上电、CONNSYS 复位序列。
3. 协议层：WMT（命令/事件）→ 固件下载 → 扫描/关联 → 帧收发。
4. OS 接口：把 scan/connect/tx/rx 接到 XNU 的 `Apple80211`/网络栈（参考 `WifiNet.cpp` 的所有权模型）。

**验收**：`[connsys]` 固件启动成功 → 扫描产生 BSS 列表 → 关联 WPA2 → 拿到 DHCP 地址。

**风险最高**：MTK 无线是全家桶（WMT + CONNSYS + 固件三元组），
且**没有现成的 XNU 实现可抄**（参考项目也没成），是整个项目最大的单点风险。

---

## 6. 蓝牙（同一颗 CONNSYS + WMT）

| 项 | gold 事实 |
|---|---|
| 固件 | `soc2_2_ram_bt_1_1_hdr.bin`、`BT_FW.cfg`、`WMT_SOC.cfg` |
| 供电 | `ldo_vcn33_1_bt` / `ldo_vcn33_2_bt`（与 WiFi 共用 WCN 电源域）|
| FM | `mt6631_fm_v1_*`、`mt6635_fm_v1_*`（说明基带内 FM 模块代次混杂）|

**方法**：
1. 与 WiFi 共用 **WCN 电源票**（谁最后释放谁关电）。
2. 串口/传输：MTK BT 走 **BTIF/串口 + WMT**（不是高通 GENI UART），`BT_EN` GPIO + `h4` 字节流。
3. 上层交给苹果的 `bluetoothd`（配对/密钥依赖钥匙串 → 依赖 AppleKeyStoreState 路径）。
4. 音频配置文件需要 BT 音频 HAL 插件可见。

**验收**：设置里蓝牙可开、能扫描到设备、能配对；重启能回连。
**依赖**：WiFi 的 WMT/CONNSYS 基础设施（同一套），所以**跟在 WiFi 之后**。

---

## 7. App Store 联网（最后一步，需要前面全通）

App Store 不是"一个驱动"，而是**整条链**：

```
WiFi 驱动 → XNU 网络栈(socket/AF_INET) → DNS/TLS(证书信任) → 时间同步 → 
Apple ID 认证(钥匙串 + aks) → iTunes Store 协议 → App Store 界面
```

| 前提 | 现状 / 缺口 |
|---|---|
| 有线/WiFi 网络接口 | ❌ 需 WiFi 驱动（第 5 节）|
| XNU 网络栈 | ✅ 内核自带（`bsd/net`），但要能绑到我们的设备 |
| 证书信任 / 时间 | ⚠️ 需 RTC 与 `trustd` 正常；时间偏差大 → TLS 失败 |
| Apple ID 登录 | ⚠️ 需钥匙串（`AppleKeyStoreState` / aks）——参考项目也依赖它 |
| 激活状态 | ⚠️ iOS 需要"已激活"才允许商店请求；非苹果硬件上需要伪造/绕过（**法律与合规风险，需你确认边界**）|
| 商店域名可达 | DNS/TCP443 到 `*.apple.com`；需要能解析并保持长连接 |

**现实结论**：
- **App Store 联网的最小前置是 WiFi 驱动**（第 5 节），这是唯一硬门槛。
- 即使 WiFi 通了，App Store 还需要 **Apple ID + 激活 + 钥匙串**三件事同时成立，
  这在非苹果硬件上没有任何"官方"路径，参考项目（xaga / HakiOS）也**没有做到商店**。
- 建议先做到"**能上网**"（浏览器/Safari 访问 https），
  再评估商店；不要把它当作近期可完成项。

---

## 8. 依赖图与建议顺序

```
平台(内存/中断/DMA)
   ├─ UFS(已有第一版) ──→ 根文件系统
   ├─ 显示(已有 LK 基础) ──→ 背光 ──→ 刷新率
   ├─ 触控(FT3683G/GT9916R)
   ├─ 振动(最简单，建议第一个做)
   └─ CONNSYS 电源/固件 ──→ WiFi ──→ 蓝牙 ──→ ★网络能通★ ──→ (远期)App Store
        └─ 音频(AFE + AW87xxx) 独立于网络，可与触控并行
```

**建议顺序**（按"能最快看到实际效果"排）：

| 顺序 | 驱动 | 理由 | 预估 |
|---|---|---|---|
| 1 | **振动** | 寄存器最简单，一天内可验证 | 1 天 |
| 2 | **触控** | 有 LK 显示基础，参考项目有同类实现 | 3–5 天 |
| 3 | **背光 + 刷新率** | 背光决定"好不好看"，刷新率是体验关键 | 3–5 天 |
| 4 | **音频（仅扬声器）** | AFE+I2S+AW87xxx，跑通一条路由即可 | 1–2 周 |
| 5 | **WiFi** | 最大风险项，需要 WMT/CONNSYS 全套 | 2 周+ |
| 6 | **蓝牙** | 复用 WiFi 基础设施 | 1 周 |
| 7 | App Store | 依赖 1–6 + 激活/钥匙串 | 不可估 |

## 9. 每项都要准备的输入（写驱动前先取齐）

| 驱动 | 必须先从真机/DTS 取到 |
|---|---|
| 显示 | panel id（双供应商）、DSI 时序、背光寄存器编码、vsync 计数器地址 |
| 触控 | 实际芯片型号（读 chip id）、SPI 频率、INT/RST GPIO、固件变体 |
| 音频 | AFE 寄存器基址、I2S 实例与时钟、AW87xxx I2C 地址与启动序列 |
| 振动 | `mediatek,vibrator` 寄存器基址与使能位 |
| WiFi/BT | CONNSYS 基址/中断、WFDMA 环地址、WMT 配置、固件三元组、电源 LDO 序列 |
