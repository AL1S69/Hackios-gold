# GOLD63 · Gold 与 Xaga 对照及验收

基准：Gold 20F66，G62 两份实机日志。Xaga [源码版本 96a3f2c](https://github.com/lizi600jin/hakios-xaga/tree/96a3f2c43668a78624ea17c2f12ae68bda6f53f7/tree)。逐文件 Git blob 校验，仅参考逻辑与接口，不直接使用其他芯片的电源或显示寄存器。

|模块|Xaga|Gold 处理与边界|
|---|---|---|
|Mali|G610 MC6 CSF，固件命令流|G57 MC2 JM/Panfrost，保留已验证的任务提交与内存属性。G62 典型绘制约 8–10 ms，GPU 等待约 1 µs，仅代表合成前等待，不代表整个 GPU 耗时。|
|显示|双 OVL4/6，TearGuard 在 VFP+WAIT_SOF 提交并等待新帧锁存|原 G62 为单 OVL0 直接写前台，90 Hz 软件目标对 60 Hz 硬件。G63 将系统目标对齐 60，缩短队列，完整帧优先；仅板型、尺寸、实时预留、时序、供电和层状态通过后使用第二页。未修改面板 PLL 或 DSI 时序。|
|振动|所审查的 Xaga power/battery 代码没有可移植的 Gold VIBR 控制|保留 MT6359P 3 V 限制、关断及恢复检查，35 ms 脉冲、冷却、每 2500 次轮询最多 6 次；失败停用。不是全系统 Taptic Engine。|
|充电|MT6375 + 独立电量计、TCPC，额外充电策略有故障保护|MT6359P CHR_CON0 0xa88 bit0 双读，仅报告外部电源检测，电流保留原始值。不写 AICR/ICHG 或绕过温度保护，插线不等于电池正在充电。|
|持久化|init 支持 var_hfs 或 var_store，从专用可写后端恢复|Gold 系统在 SD p2 内偏移处，只读。两个 2 GiB 槽仅首 4 KiB 读到零，不代表全空；旧 var_store 目标为 UFS，不能直接启用。没有在未授权的卡上初始化或写入。|
|无线|Xaga 的 WFDMA 与 Gold PDMA 不同，Apple80211 层可对照|保留 G62 已验证的扫描、WPA2、DHCP；同时测试系统 DNS、当前网络 DNS、独立 TCP 和 Apple HTTPS。只在点击后向网络已配置的 DNS 查询 www.apple.com，向 1.1.1.1:443 建立 TCP 连接，HTTPS 仍用正常证书校验。|

## 一次开机操作

1. 短按确认 iOS。进入桌面，连续滚动设置列表 20 秒、切换应用、锁屏再唤醒。若黑屏，下一次长按确认约 1.5 秒跳过双缓冲和无线；保留 G62 回退。首次 OVL 切换未实机验证。
2. 插拔已知正常的充电线各保持 10 秒；短按音量键，30 多秒后再按；避免持续反复触发。
3. 连接获准使用的 WPA2 热点，获取 IPv4 后在网络状态中点一次联网测试，等待至多 32 秒。不要发送密码。保持连接约 1 分钟后正常退出。
4. 保存 console 和 pmsg。G63 armed 表示已映射而非证明显示正确；present 中 committed 是地址写入计数，miss 为未命中窗口，latch_wait 为未确认切换，fence 为未完成画面，period_us 为筛选后的近似边沿间距。G37 是合成统计，不是实测面板刷新率。以实际滚动观感和 G63/G42/G37 一起判断。G63 CHRDET、G44 motor、G42 slot、G62 flow、G63 DNS/TCP 共同验收。保留原始日志在本地，分享前注意隐私。
