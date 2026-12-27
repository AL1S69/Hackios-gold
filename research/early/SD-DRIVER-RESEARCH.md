# SD 卡驱动 · GitHub 调研与可复用代码（2026-12-13）

## 已落盘的参考代码

| 文件 | 来源 | 大小 | 用途 |
|---|---|---|---|
| `_ref/sd-drivers/sd_bio.c` | [bzdOS/bzdk](https://github.com/bzdOS/bzdk)（BSD-2）| 44,809 B | **裸机 SD 协议状态机**：与我们的 loader 同构（freestanding、MMU off、32-bit MMIO、PIO FIFO）|
| `_ref/sd-drivers/u-boot-mtk-sd.c` | [u-boot/u-boot](https://github.com/u-boot/u-boot/blob/master/drivers/mmc/mtk-sd.c)（GPL-2，MediaTek 官方）| 51,470 B | **MTK MSDC 主机控制器**权威实现：寄存器全表、init、命令/数据路径、PIO 读写 |

## 为什么这两个正好够用

**`sd_bio.c` 给"发什么命令"**（SD 规范层）：
```
400 kHz 识别时钟（时钟关闭时改 CCU/NTSR/SAMP_DL → 再开）
CMD0  GO_IDLE_STATE（send-init 序列）
CMD8  SEND_IF_COND  arg=0x1AA，校验回显 0xAA → 判定 v2 / SDHC
ACMD41（CMD55+CMD41）arg=VWIN|HCS，轮询 OCR bit31；bit30=CCS → 块寻址
CMD2  ALL_SEND_CID (R2 long)
CMD3  SEND_RELATIVE_ADDR → RCA 在 RESP0[31:16]
CMD9  SEND_CSD (R2 long) → 解析 C_SIZE 得容量
CMD7  SELECT_CARD (R1b)
CMD16 SET_BLOCKLEN 512
可选：CMD6 SWITCH 进 High Speed / 4-bit（ACMD6 + BWT=1）
读：CMD17 单块 / CMD18 多块（自动 CMD12 停止）
```
它还记录了大量**实战坑**，每条都对我们有用：
- 切 4-bit 后必须用 LBA0 双向对读验证（CRC 通过但线是死的也算错）
- HS/SDR104 切换失败要能回退
- DMA 前必须做 cache clean/invalidate
- 所有轮询都要有迭代上限（防死循环）

**`u-boot-mtk-sd.c` 给"怎么驱动 gold 的 MSDC1"**（控制器层）：
```
struct mtk_sd_regs 全偏移表（msdc_cfg/iocon/ps/int/inten/fifocs/txdata/rxdata/
  sdc_cfg/sdc_cmd/sdc_arg/sdc_sts/sdc_resp[4]/sdc_blk_num/…/patch_bit0..2/pad_ctrl…）
MSDC_CFG_MODE / PIO / CKPDN / CKSTB / CKDIV
SDC_CFG: DTOC、SDIO、SDIOIDE、BUSWIDTH(17:16)
SDC_CMD: BLK_LEN(27:16)、STOP(14)、WR(13)、DTYPE(12:11)、RSPTYP(9:7)、CMD(5:0)
msdc_reset_hw() / msdc_init_hw() / msdc_start_command() / msdc_pio_read/write() / msdc_dma_*
```
我们 loader 的 `msdc.h` 已经有 `msdc_wait_int / msdc_pio_mode / msdc_fifo_clear / msdc_read(CMD17/18)`，
缺的正是 **init + SD 命令序列**，这两份文件刚好补齐。

## 其它检索到的仓库（备用）

| 仓库 | 说明 |
|---|---|
| [zephyrproject-rtos/zephyr `subsys/sd/sd_ops.c`](https://github.com/zephyrproject-rtos/zephyr) | SD 规范状态机（CMD 构造、CSD 解析），可交叉核对 |
| Linux `drivers/mmc/host/mtk-sd.c`（本地 miui-kernel）| 与 U-Boot 版同源，寄存器语义一致；本地还带 PMIC/时钟集成 |
| `uefi-camellia-src/Silicon/MediaTek/MT6833Pkg/Library/MsdcImplLib` | MT6833 的 EDK2 风格 SD/eMMC 实现（若走 UEFI 路线）|
| `bzdOS/bzdk` 的 `emmc_bio.c` / `emmc.c` | 同一控制器 IP 的 eMMC 实现，时钟/复位/PIO 代码可对照 |

## 与我们 loader 的对接方式（下一步）

`mtkloader/msdc.h` 已有：
```c
msdc_wait_idle(); msdc_pio_mode(); msdc_wait_int(); msdc_read(lba, blocks, dst);
```
计划新增 `mtkloader/sd.h`：
```c
sd_init(void)      // 上电后：400 kHz → CMD0/8/55+41/2/3/9/7/16 → 可选 4-bit/HS
sd_read(lba, n, dst)   // 直接用现有的 msdc_read（CMD17/18 路径已实现）
```
其中"上电"用 `mt6360_pwr.h`（已写：I2C5 + MT6360 LDO5/LDO3）。

## 卡上布局（不动手机分区表）

SD 卡自己重新分区（卡的分区表可以改）：
```
LBA 0        MBR/GPT（可选，loader 也可直接固定偏移读）
LBA 2048     FAT32（保留，用户数据）
LBA N        原始区域 4 GiB：system.apfs（2,527,547,392 B）原样写入
```
loader 从固定 LBA 线性读 2.35 GiB 到 `SYSTEM_PA`，DT 发布 md0 → 内核挂 APFS → stage0。
