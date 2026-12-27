# iOS 根卷从闪存启动 — 进展与卡点（2026-12-12 夜）

## 已经打通的链路（全部真机验证）

```
原厂 BL → mtkloader（gold 适配版）
        → 读 XNUP：gold 内核 14,661,424 B + root.apfs 4 MiB + run 表 11,400 B
        → UFS READ(10) 从 /data 的 system.apfs 读 712 段进 DRAM
          「ufs: loading 712 runs from the flash」→「ufs: system image 2410 MB in memory」
        → DT 发布 RAMDisk=system(md0, 2.35 GiB) + RAMDisk1=root.apfs(md1, 4 MiB)
        → XNU 22.5.0 启动，BSD root = md0，APFS 挂载成功
        → load_init_program → /sbin/launchd
```

对照实验（关键）：

| 镜像 | /sbin/launchd | 结果 |
|---|---|---|
| 4 MiB `boot-stage0.apfs` | stage0 | ✅ **exec 成功**，stage0 打印 `cannot mount /dev/md1 on /redwood` |
| 2.35 GiB `system.apfs`（UFS 载入） | stage0（同一二进制） | ❌ `exec failed, errno 8 (ENOEXEC)` |

同一份 stage0 在小镜像里能跑、在大镜像里 exec 失败 → **问题不在二进制、不在 decmpfs**
（两者都是 decmpfs type 4，主机工具解出的首字节都是 `cffea dfe` = `feedfacf`）。

## 卡点：loader 的 UFS READ(10) 传输描述符布局不对

`mtkloader/ufs.h` 是手写的、**从未验证过数据正确性**（此前只验证过链路/DME_GET 探测）。
它假设一个槽是「UTRD(32) + UPIU(32) + PRDT」内联排列，与实际 UFSHCI 不符。

**参考实现**（`bsd/dev/redwood_ufshc.c`，同一 UFS IP，xaga 上真正读出过 APFS）的正确布局：

```c
struct hc_cmd { uint8_t upiu[32]; uint32_t dw0; };

/* command UPIU（32 字节）*/
upiu[0]=UPIU_COMMAND(0x01); upiu[1]=UPIU_FLAG_READ(0x40);
upiu[2]=lun; upiu[3]=tag;
upiu[12..15] = 期望传输字节数（大端）      ← 手写版**没有**这一项
upiu[16]=0x28; upiu[18..21]=lba; upiu[23..24]=blocks;
dw0 = UTRD_CT_UFS(1<<28) | UTRD_DD_IN(2<<25)   ← 手写版用的是 0x80080023，完全不同

/* UTRD（32 字节，只是"指针描述符"）*/
utrd[0] = dw0;  utrd[1]=0;  utrd[2]=OCS_INVALID(0xf);  utrd[3]=0;
utrd[4] = ucd_pa 低 32 位;   utrd[5] = ucd_pa 高 32 位;   ← 指向独立的 UCD 块
utrd[6] = (UCD_RESPONSE/4 << 16) | (UCD_RESPONSE/4);      ← response：偏移 | 长度（dword）
utrd[7] = (UCD_PRDT/4 << 16) | 表项数;                    ← PRDT：偏移 | 表项数

/* UCD 块（独立缓冲区）*/
UPIU @ 0；
response UPIU @ UCD_RESPONSE(512)；
PRDT @ UCD_PRDT(1024)，每项 16 字节：
  prd[0]=pa 低;  prd[1]=pa 高;  prd[2]=0;  prd[3]=字节数-1;
```

要点：
1. **UTRD 不内联 UPIU**，它只放指针（UCD 地址 + response/PRDT 的偏移与数量）。
2. **PRDT 支持 64 位地址**（gold `CAP=0x3587071f`，bit24 `CAP_64AS` 置位），
   因此可以**直接 DMA 到 SYSTEM_PA（0x108000000）**，不需要 bounce 缓冲区
   （现有实现用 0x60000000 做中转，既慢又多一层）。
3. 内核那份驱动用 `BLOCK=4096` 作为逻辑块；而 LK 交接给我们的设备状态
   从实测看是按 512 计（旧代码 512 能挂上 APFS），所以 loader 侧沿用 512，
   但**传输长度字段必须按实际字节写**。

## 下一步（明确、单点）

1. 用上面的正确布局重写 `mtkloader/ufs.h`：
   - 在低 4 GiB 放一个 UCD（如 `0x60000000`，4 KiB）
   - 复用 LK 留下的 UTRL（`UTRLBA`），只改 slot 0 的 UTRD
   - PRDT 直接指向目标物理地址（去掉 bounce）
   - 等待门铃清零 → 检查 response UPIU 的 `byte[6] == 0`
2. 重新编译 loader、重打镜像（run 表不变）、刷入。
3. 期望日志：`ufs: system image 2410 MB in memory` 之后不再出现 exec ENOEXEC，
   而是 stage0 → `mount md1 on /redwood` → `exec /redwood/sbin/init`。

## 其它已验证的事实（供后续使用）

- `system.apfs`：2,527,547,392 B，sha256 `fe96f168…`，在 `/data/local/tmp/ios-system.apfs`
- 其 `/sbin/launchd` = stage0（34,536 B，decmpfs type 4），主机 `apfs.py cat` 可正确解出
- `root.apfs`：4 MiB，`/sbin/init` = 52,224 B
- 712 段 extent 表已存 `logs/system-apfs-runs.bin`（11,400 B）
- 刷机走 WSL fastboot（Windows 版对 `18d1:d00d` 无驱动），21 MB 镜像约 15–19 s
