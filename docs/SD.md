# 外置 microSD 布局及部署

**已经部署的测试卡不需要重新分区。不要在手机上执行历史脚本来升级 GOLD50。** 该版本只更新合并 boot，不改系统容器。此处保留的是原型卡专用脚本，非任意 32 GB 卡的通用安装器。

原卡：61,067,264 个 512 字节扇区，MBR。下表右端不含。

| 区域 | LBA 起点 | 结束 | 说明 |
|---|---:|---:|---|
| p1 FAT32 | 2048 | 41943040 | 约 20 GiB，首次部署会清空 |
| p2 0xda | 41943040 | 61065216 | 多个内部区域，不是整分区 APFS |
| A / B | 41943040 / 46137344 | 46137344 / 50331648 | 各 2 GiB，预留，不代表已持久化 |
| system | 50331648 | 55268264 | 617077 × 4096 B，XNU 只读 sd0 |
| marker | 55572480 | 55572488 | GOLD-IOSDATA-v1 |
| 旧辅助卷 | 55574528 | 55586032 | 历史部署兼容数据，不是 GOLD50 的 md1 |

## 保留下来的材料

- `sd/gold-sd-check.sh` 与 `sd/gold-sd-check-v2.sh`：Android root 只读采集卡布局，报告写到临时目录。旧检查报告可能把现有 p2 包含系统区标成 overlap，不可据此判断空闲。
- `local/sd/gold-ios-deploy.sh`：原版自包含安装器，5,875,023 字节，SHA-256 `3401001594b6b74045c9b0250a69d4d3ca60c8fc07d15c477b72fba45663bcd5`。本次重生成脚本的 gzip 流及其校验行不同，但解压后的 FAT + 辅助卷逐字节一致（SHA-256 `a82aa3ccbb54c4bef90ba469354ce5a8a6beba4e52520a2eb17d72307b85e971`）。含旧辅助 APFS，保留原件但不进入 Git。
- `sd/deploy.in`、`sd/fat20.gz.b64`、`sd/make_deploy.py`：公开的分区与部署脚本源。使用自备 `local/sd/gold25-root.apfs` 生成。**不是**用当前 root.apfs 替换：脚本校验旧卷的长度和哈希。

```bash
# Linux 普通用户；安装 fdisk、dosfstools。只写临时模拟文件，不访问手机。
bash sd/prepare.sh --test
# 输出 out/gold-ios-deploy.sh，默认 --check，不自动下发。
```

该安装器要求卡上原本就有上述偏移的 20F66 系统 APFS，且原始 MBR、FAT 参数、卷 ID 和设备均匹配。它不是空卡系统写入器。首次分区会清空 FAT32、写两处槽头、标签和旧辅助卷，最后写 MBR；没有自动备份或断电回滚。自行备份并确认设备后，才可以把生成的原件放到 Android `/data/local/tmp/gold-ios-deploy.sh`，先执行 `--check`。`--apply` 是破坏性选项，须先卸载卡；已匹配新布局会拒绝重复写入。不得删掉身份、挂载及边界检查来适配另一张卡。不要格式化 p2，不要写内置 UFS。
