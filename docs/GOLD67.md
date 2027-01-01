# GOLD67：原生应用依赖实验

G66 日志表明已完成 7764 次 TX 回收，Photos.sqlite 在第 100 与 170 秒采样之间出现。Files 进程启动，launchd 记录了 com.apple.accountsd.accountmanager、com.apple.bird、com.apple.bird.token、com.apple.kvsd、com.apple.managedconfiguration.profiled.public、com.apple.spotlight.SearchAgent 查找失败。不能据此确认相册故障原因，亦不代表图库数据库可读。

G67 保持 G66 的内核与网络、显示参数；新增 17 项按需服务，使用 20F66 系统里的原生程序，未修改系统分区、授权校验或用户凭证。配置按本地可执行文件、系统清单和历史日志重建，不是完整原厂 plist；已确认文件存在不等于进程能正常接受 XPC。没有给归属不明的 kvsd、SearchAgent 等端口伪造应答。保留 iAuth 官网说明，不含其插件。用户数据在 RAM，未验证登录、凭证安全或跨重启保存，请不要输入真实账号、密码或验证码。

测试先打开相册，记录闪退、白屏或卡住的形式；桌面出现约 2 分钟后再试。进入文件检查本地浏览和最近删除，最后只试 App Store 未登录的搜索及详情页。再访问 Safari 确认网络无回归。保留两份日志，分享前移除个人信息。G67 monitor/process/exit 仅记录固定进程名、PID 和状态变化；受权限和采样周期影响，无法保证发现短暂进程。若系统启动异常请回退 GOLD66，长按跳过无线不禁用新增服务。
