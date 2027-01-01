# GOLD65 · Xaga 与 Gold 联网对照

核对版本 [Xaga 96a3f2c](https://github.com/lizi600jin/hakios-xaga/tree/96a3f2c43668a78624ea17c2f12ae68bda6f53f7)，取回时为 HEAD。已按 Git blob ID 检查六个参考文件。

- [net_test.m:489–675](https://github.com/lizi600jin/hakios-xaga/blob/96a3f2c43668a78624ea17c2f12ae68bda6f53f7/tree/userland/src/net_test.m#L489-L675)：Xaga 的 CONNSYS 选 en1，等待 configd 服务，缺失时经 SCPreferences 建立 NetworkSet / Wi-Fi NetworkService，提交并应用后才回退至 DHCP。Gold 复用这个顺序但用实测的 en0，已有服务不重建，用户数据仍在 RAM。G65 SC action=0 未尝试创建、1 已在集合、2 已提交应用、负值为失败，managed 表示动态存储里是否出现对应接口。API 运行期查找失败时保留原配置。
- [Apple80211](https://github.com/lizi600jin/hakios-xaga/blob/96a3f2c43668a78624ea17c2f12ae68bda6f53f7/tree/drivers/wifi/hakios.apple80211.c#L337-L346)：Xaga 还实现 COUNTRY_CODE 和 RSSI_BOUNDS。Gold 暂不模拟地区或把未实现的 383 请求伪报成功，原生开关同步待实测。
- [CONNSYS](https://github.com/lizi600jin/hakios-xaga/blob/96a3f2c43668a78624ea17c2f12ae68bda6f53f7/tree/mtk/mt6895/drivers/net/hakios.mt6895_connsys.c#L4655-L4690)：G64 的 MT6631 PDMA、WPA2 和 DHCP 已通过，未移植 MT6637 WFDMA 表、监管域或 5 GHz 参数。保留已消除花屏的内核。
- G64：单次连接 DHCP 2/2、DNS 5/5、TCP SYN 26/0。Android wlan0 下 1.1.1.1:443 同样超时，www.apple.com:443 成功；不能据此判定所有外网 TCP 不通。G65 不再使用 1.1.1.1。点击测试后比较系统 getaddrinfo、DNS-SD、当前 DNS 直接查询和返回的最多两个 Apple IPv4 的 TCP 443。HTTPS 独立执行，保留系统证书验证，不用直查地址替代系统 DNS。调整 mDNSResponder 作业账户及监听配置属于 Gold 试验，不是 Xaga 已证实的修复。
- 连上后等 15 秒，点网络状态中的 Apple 联网测试，再用 Safari 打开 https://www.apple.com/ 。记录 G65 SC、dnssd、Apple TCP443、G62 metrics/flow。未验证 Safari 可联网前请保留 G64。未上传私有镜像或原始日志。
