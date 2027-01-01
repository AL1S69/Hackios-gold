# Gold Wi-Fi · GOLD62

G61 实测：第一次关联超时，后两次成功。第一次成功后约 3 秒、重连后 t=33 系统观察到有效 IPv4，动态存储 primary/router/dns 都为 1；只代表存在配置。三次 HTTPS 均 -1001，驱动 TCP 接收计数为 0。原生 wifid 进程存在但 Wi-Fi 设置开关没有同步。退出未复现 G59 的 panic。

G62 仅在系统没有为 en0 管理服务且仍缺地址时申请一次补充 DHCP，避免重连时重复提交。补上按需运行的原生 trustd，不改变信任策略。网络状态 → 测试联网：仅在点击后，对同一 Apple 测试目标并行记录系统解析、en0 IPv4 TCP 443 和 NSURLSession HTTPS 阶段，结果按实际返回展示。G62 flow 是每次关联后的发送/单播接收计数，DNS 仅统计 UDP 53，TCP 列是总计，https 列为 TCP 443 而非 TLS 验证。没有新增自动外部请求。G62 尚未实机验证。

## GOLD61 历史记录

G60 在系统启动时 panic：`unexpected exec of non-platform binary: /redwood/bin/goldnet: com.apple.wifid`。启动扫描 6 个、XNU 扫描 9 个，en0 注册后尚未关联。不要再用 G60 测联网。G61 的 com.apple.wifid 直接运行系统 /usr/sbin/wifid，使用 wlan 设备树条件；仅成功交接时生成该节点。自有 IP 协调器只在 com.redwood.ip60 下运行，不再执行 wifid。启动条件先于 XNU 二次扫描，不等于 STA 已就绪。保留 configd / DNS 和手动入口。先验证能进桌面，再检查系统列表、关联、IPv4 和 HTTPS。若系统服务仍影响启动，回退已实测的 G59。

## GOLD60 历史记录

G59 实机：启动扫描得到 9 个 BSS，XNU 二次被动扫描 11 个，两次主动扫描分别 6/8 个，两次 WPA2 关联及装钥成功（589/242 ms）。但 en0 没有 UP、没有 IPv4，普通数据帧发送数为零。退出时 redwood_wifi_quiesce 调用统计 printf 触发 Console I/O from interrupt-disabled context。G60 仅在普通线程输出统计；无线链路就绪时提升接口标志。

G60 为系统网络实验版：新建 ramdisk launchd 作业，configd / IPConfiguration 管理 DHCP、路由及 DNS，mDNSResponder 提供系统解析。仅在 en0 的 Apple80211 状态查询成功后延迟执行系统 wifid；不抢占 com.apple.wifi.manager。不能把启动尝试等同于守护进程已工作。独立进程观察关联状态，若没有可用 IPv4 再限时请求 DHCP。保留设置 → Wi-Fi → 网络状态的手动入口；不要与系统列表同时发起连接。状态页仅展示真实地址；测试联网按钮仅在用户点击时通过系统 NSURLSession 访问 Apple HTTPS 测试页，不使用蜂窝数据。

验收：同一个已授权 2.4GHz WPA2 热点，连接后等 20–45 秒。查看 `G60 station=4`、`G60 network IPv4/primary/router/dns` 和 `G60 Settings HTTPS`，切换热点再试。路由、DNS 和 HTTPS 分别判定。长按跳过无线硬件试验并阻止启动 wifid，但不会移除 configd 和 DNS 作业；如启动受阻回退 G59。未验证 5GHz、WPA3、密码持久化或状态栏同步。

## GOLD59 历史记录

G58 已实测 RXD=20，两个 ROM 读回均为 0x8a00，五段固件加载、13 信道扫描完成，但 0 个 BSS。G59 实验版按小米 nic_rxd_v1_fill_rfb 的 rxd_size 修正数据起点，并记录固件信标数与解析数。只有启动扫描完成且 PDMA 已停，才将活跃 MCU 和保留缓冲交给 XNU。XNU 复核电源、重映射、芯片与固件状态，重建队列，匹配新的被动扫描完成事件后再注册 en0 与 STA。返回引导器时尝试停止 DMA 和 MCU，随后整机重启。首次跨内核保持无线供电，可能卡死或重启；长按电源约 1.5 秒确认 iOS 可跳过整个无线流程。

设置 → Wi-Fi → 扫描报告 → 扫描并连接：通过 Apple80211 ioctl 手动主动扫描 2.4GHz 1–11，选自己的 WPA2 个人热点，在设备本地输入密码。不要将密码写进构建输入或日志。此入口不是 wifid，未实现自动 DHCP；关联不代表有 IP 或互联网。未实机验证。使用 `tools/collect58.py --adb PATH --port PORT` 读取 Gold 过滤日志，查找 `G59 scan`、`G59 en0`、`G59 Settings`、`connsys: step 17`、`G59 join`、`G41 net`。不要公开原始日志或包含周围热点名称的截图。

## GOLD58 历史记录

G57 实机已确认 MCU idle=0x1d1e、WMT ready、建环通过，但停在 PDMA stage=2，未证实 ROM 响应，更没有扫描结果。G58 恢复原厂 HIF IRQ 及 PDMA mask 和错误事件设置，分开启用 PDMA 与 TX3 bypass。按匹配的 ROM 地址和序号识别 16/20 字节事件前缀，按 ECO 字段核对版本。这里只支持原有 16 字节数据帧解析，不能据事件前缀断言数据帧格式。

`/chosen/gold-wifi-scan` → XNU `kern.redwood.gold_wifi_scan` → 设置 → Wi-Fi → 扫描报告。此处只展示匿名的本次开机结果，不是常驻驱动或原生可连接列表。没有注册虚构网卡、自动打开无线或启动 wifid。`G58 system` 对照 en0、IO80211Controller 和 RedwoodWLAN；仅三者存在时查询 Apple80211 电源，-1 表示未查询。`G58 Settings WiFi panel visible` 证明设置控制器回调执行，不代表点击成功。

- G58 stage：0 跳过、1 内存/文件、2 供电、3 MCU、4 WMT、5 PDMA、6 ROM、7 下载、8 NIC/基本配置、9 扫描请求、10 扫描完成。旧 `G57 PDMA stopped stage` 仍是旧阶段编号。
- reason：0 无细分错误、1 所有权或建环、2 TX、3 未收到匹配回复、4 接收描述符异常、5 收到但未匹配、6 版本、7 固件拒绝、8 其他。`event` 是初始化事件候选头字段，非完整帧。TX/RX 索引及 IRQ、GLO 同时写入 loader 和 XNU 摘要。
- 测试时短按确认进入 iOS，进入 Wi-Fi 页面再返回，等待至少 100 秒。回到 Android 后用 `python3 tools/collect58.py --adb /path/to/adb` 读取当前两份 pstore 的 Gold 相关行，或 `--files DIR` 读取离线日志。脚本不修改设备。设备未启动 XNU 时只能依靠 console。保留两份原始文件供本地排查，公开前检查隐私。

## GOLD57 基线

## 一次性被动扫描（实验版，未真机确认）

G56 实测：两路电源成功、`clock=0x30001 ip=0x100a0000 hw=0x8a00 rom=0x8a00`，恢复 stage=4，XNU 读取原三份固件。**没有证明 MCU 启动、DMA 可达或扫描成功。**

G57 选择 iOS 后短按确认，loader 在跳转 XNU 前尝试一次扫描，按住约 1.5 秒再松开可跳过无线试验。不要用在其他板型。首次尝试真实无线 MCU 和 DMA，存在超时、重启和设备卡死风险，保留原厂恢复方式。只导出匿名计数和信道/信号，不关联热点。检查 console 中 `G57` 行，而非进入设置等列表。`SCAN_REQ_V2` 只表示准备发起；须有匹配序号的 `SCAN_DONE` 且 `unique_bss>0` 才能证明收到了热点。MCU 重置并恢复后 XNU 仍离线。若只有 `PDMA stopped stage=`，1=建环，2=ROM 查询，3=固件下载/启动，4=能力查询，5=配置，6=扫描。`G55 WiFi files` 来自沿用的内核检查，并非 loader 结果。

Gold 原机 `mblock_info` 显示 Android 运行期的 BE/BF 地址在 LK 堆中。本版只在实时空闲表完整覆盖、无保留冲突时临时占用 0xb1000000 和 0xb2000000，退出前停 DMA、重新置复位、恢复映射、关域、清理缓冲。未修改 EMI MPU；可用 DRAM 不等于无线 MCU 已获访问权限。若映射不被硬件接受则停止，不尝试放宽保护。硬件不可恢复时走看守/重启。

构建需在 `local/inputs/wifi/` 加入同批 `soc2_2_ram_bt_1_1_hdr.bin`（共享 ROM 资源，非开启蓝牙）；顺序 **root → loader → pack**。生成脚本查找匹配 SHA-256 的原始连续固件并绑定辅助卷，绝不提交固件。Xaga 的 scan_req_v2、双队列排空和完成事件判定可参考；Gold 使用原有 CONNAC PDMA TX3/15、RX0/1，不照搬 Xaga 的 WFDMA RX2 和 24 字节 RXD。扫描限制为 2.4 GHz 1–13，被动模式，零 probe 请求。自动化仅覆盖主机模拟、设备树回放、格式和启动链，尚不代表实际扫描。

## GOLD56 历史记录

## 验收与应急入口

选 iOS，短按电源键后松开执行联合测试。若仍回 Android，下次在菜单中选中 iOS 后按住电源键约 1.5 秒再松开，跳过无线硬件测试；此分支只保留内核只读文件验证。无需重分区。不要在 Android 开机时一直按键。

1. `G56 CONN phase=0x5 ctl=0xd`：双 ACK、域复位已通过，查看同一行 rst、req、rdy。`ctl=0xc` 不是成功。`phase=0xe` 表示因域复位未就绪重新隔离。
2. `G56 CONN clock=... ip=0x100a0000` 与 `G56 WiFi restored selector=0xf00 stage=0x4`：版本复读及还原通过。stage=3 仅域，2 仅双电源。若状态不可确认，仍走保护重启。
3. `Jumping to XNU` 后再看 pmsg 中 `G55 WiFi files=3/3`。沿用 G55 内核标识，表示已读到 3 份匹配文件，不代表已经下载或联网。
4. 连接的最终验收应为：固件响应、扫描得到真实 AP、关联、取得 IP、收发数据、断开和重连。本版未达到，正常启动后 CONN 会关闭。

## 跨仓库核对

- [Xaga 上电](https://github.com/lizi600jin/hakios-xaga/blob/96a3f2c43668a78624ea17c2f12ae68bda6f53f7/tree/mtk/mt6895/drivers/net/hakios.mt6895_connsys.c#L805-L825)：CLK_DIS 清除、等 1 µs、ISO 清除、RST_B 置位，等 500 µs 后检查。MT6833 不能沿用 MT6895 的 ACK 位置，本机用 SPM+0x16c/170 的 bit1。Android 在线实测 +0x178 为 1，不能再强求 bit1。
- GOLD54 实机读到 VCN33_1 复位选择器 0xf00；Android 实测 0xd00/3.3 V。GOLD55 两路供电成功、ACK `f83a1bc3/f83a1bc3`，但 ctl 停在 0xc 后退回 Android，未到 XNU。日志无法区分中间 RDY 抖动与 RST_B 未锁存。GOLD56 对这两种场景分别做模拟，保留 MCU 独立复位；若卡在 0xc 则先恢复隔离，再确认总线保护和撤电。
- [Xaga 无线启动](https://github.com/lizi600jin/hakios-xaga/blob/96a3f2c43668a78624ea17c2f12ae68bda6f53f7/tree/mtk/mt6895/drivers/net/hakios.mt6895_connsys.c#L5980-L6017) 在 CONN、A-die 就绪后才启动 WFSYS、下载 RAM，最后注册 STA。不能将 MT6637 WFDMA 描述符当成 Gold 的 PDMA。小米 gen4-mt79xx 的 connac2x2.c 有类似 TX ring 3/15，但文件声明的是 soc2_0，不能仅凭队列号判为 soc2_2。
- Gold 的 WMT 头长 48 字节；主固件尾部 36 字节、5×40 字节区域表，3 段下载、2 段 EMI，另有 144 字节非下载数据。本机 Android 重映射 0xbf00 对应 0xbf000000；LK 的值却是 0x8000，直接使用会碰到本项目 0x80000000 启动标记。Android 动态分配记录不等于 LK 已交接所有权。旧 MT6768 路径使用 0x51000000/0x51400000 和 soc1_0，已对 Gold 禁止回落。没有写未知物理内存、释放 MCU 或伪造网卡。

## GOLD54 历史记录

GOLD52、53 两次实机均记录 `VCN18 ACK restored`。GOLD54 将供电和 CONN 电源域合并在一次 iOS 启动中测试，**不是完整无线启动**。如果 VCN33_1 选择器不是原厂 3.3V 档（bits 11:8 = 13）、存在共享请求或状态异常，停止而不改电压。电源域测试保持 MCU 复位和总线保护，不访问门控窗口；依次请求两路电源、检查双 ACK、撤时钟门控与隔离、解除域复位，检查 TOP，然后关域并还原请求。无法确认恢复时重启。未启动无线固件，不应预期设置可联网。

查看 `console-ramoops-0` 的 `G54` 行：`restored stage=0x1` 只确认 VCN18，`0x2` 两路供电已确认但域未确认，`0x3` 两路供电、域上电及恢复均确认。若缺少 stage，保留 VCN33 选择器、共享请求和保护超时信息。成功后域会主动关闭，后续 XNU `wifi_bt=0` 属预期。GOLD54 只做过模拟及镜像校验，等待实测。

## GOLD52 基线

Android 实机属性 `vendor.connsys.adie.chipid=0x6631`，固件标识 `PALMER_SOC2_2_E1_MT6631_ASIC`。同一 vendor 同时放了 6635 的 `1a_1`，不要混用。参考 [小米 gold-s-oss 的 MT6833 平台代码](https://github.com/MiCode/MTK_kernel_modules/blob/d917ec30f6814f976c484482274ed1eb0b075ef6/connectivity/common/common_main/platform/mt6833.c#L2311-L2404) 和 [WMT 头定义](https://github.com/MiCode/MTK_kernel_modules/blob/d917ec30f6814f976c484482274ed1eb0b075ef6/connectivity/common/common_main/core/include/wmt_core.h#L441-L449)。不是 Xaga 的 MT6637，也不能开启原 MT6768 的 connsys_step。旧代码使用不同的 PWRAP、BTIF DMA 和固件寻址。

本地 `bash tools/build.sh root` 现在需要 `local/inputs/wifi/` 中的 `soc2_2_ram_mcu_1_1_hdr.bin`、`soc2_2_ram_wifi_1_1_hdr.bin`、`WIFI_RAM_CODE_soc2_2_1_1.bin`，仅从自己设备取得。`tools/wifi52.py` 核验哈希与版本，保留完整文件于辅助卷 `/redwood/fw/connsys/`。不是加载到无线 MCU。`pack` 生成 `out/GOLD54-pack.img`，`reference` 仍为 G50。云端内核构建不需要、也不会上传这些文件。

G52 在选择 iOS、看守已启动、SD 验证通过后，检查 CONN 双状态及隔离、MT6359P 身份和共享供电。只对未启用的固定 1.8 V VCN18 做一次短开关、监测和恢复。没有修改电压选择器、总线保护、EMI 或启动射频。没有启动 wifid。读取日志 `G52 WiFi`：`ACK restored` 仅证明供电验证通过；`skipped prerequisites` 表示状态不满足；`no ACK restored` 表示开启未确认；恢复失败则重启，不继续 XNU。

下一步需得到启动时真实的 CONSYS EMI 和 Wi-Fi DMA 分配。DT 动态预留为 5/6 MiB，不能把 Android iomem 中的空洞直接当可写地址。核验 RC/legacy、VCN33、时钟与复位后才能访问芯片 ID；其后再做 MCU 启动、WMT 应答、Gen4m 数据通路和 iOS 接口。未能扫描或联网。
