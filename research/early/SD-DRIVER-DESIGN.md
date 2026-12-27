# gold · SD 卡启动驱动设计（对齐仓库，不改手机分区表）

时间：2026-12-13 00:20

## 为什么是这条路线

| 约束 | 来源 |
|---|---|
| **不许改手机分区表** | 群主明确「我明确说了不给划」「准确来说应该是不给改分区表」 |
| 需要 2.35 GiB 连续空间放 `system.apfs` | 镜像固定 2,527,547,392 B |
| SD 卡槽可用，卡 29.1 GiB | `mmcblk0` 已挂载 `/storage/6CEC-CA6F` |
| **卡点：loader 阶段 SD 不上电** | 群主「Loader阶段不上电呀」+ 我们实测 CMD8 无应答 |

结论：**iOS 根卷放到 SD 卡上，由 loader 读入 DRAM 当 md0**。
SD 卡自己的分区表可以随便改（不是手机分区表）。

## 一、SD 槽硬件（来自 gold DTS）

```
mmc@11240000  compatible = "mediatek,mt6833-mmc"
  reg        = 0x11240000 (0x1000) + 0x11c70000 (0x1000)
  interrupts = 0x67
  bus-width  = 4,  max-frequency = 200 MHz,  SDR104
  cd-gpios   = <0x28 0x04>          /* GPIO 40, pin 4 */
  vmmc-supply  = mt6360,ldo5        /* 3.3 V 卡电源 */
  vqmmc-supply = mt6360,ldo3        /* 1.8/3.3 V 信号电平 */
  no-mmc, no-sdio                   /* 只做 SD */
```

## 二、上电：MT6360 LDO（已完全查清）

MT6360 是 I2C 器件（不是 PWRAP）。LDO 块地址与协议：

```
LDO 块 7-bit 从机地址 = 0x64      (PMU=0x34, PMIC=0x1A)
写帧（厂商 mt6360_regulator_reg_write）：
    [reg(6bit)] [val] [crc8] [0x00 dummy]
    CRC8 = MSB-first, polynomial 0x07, init 0   （crc8_populate_msb(table, 0x7)）
    I2C: SMBus block write, command=reg, 3 data bytes {val, crc8, 0}
```

寄存器：

| 名称 | LDO3 (vqmmc) | LDO5 (vmmc) |
|---|---|---|
| EN_CTRL2（bit6=0x40 使能） | `0x05` | `0x0B` |
| CTRL3（电压 vsel，mask 0xff） | `0x09` | `0x0F` |
| 其它 | — | `CTRL0=0x0C`，**bit6 = SDCARD_DET_EN，开 LDO5 时必须置位** |

电压表（linear range）：
- LDO5 `ldo_volt_ranges2`：从 2.7 V 起，`vsel=0x00`→2.70 V … 需按表取 3.3 V 的 vsel
- LDO3 `ldo_volt_ranges1`：从 1.2 V 起，按表取 1.8 V（SDR104 用 1.8 V 电平）/ 3.3 V（初始化阶段）

电源时序（照厂商 `mt6360_ldo_enable`）：
1. 设 LDO5 vsel=3.3 V → 置 EN_CTRL2 bit6 → 置 LDO5_CTRL0 bit6（SDCARD_DET_EN）
2. 设 LDO3 vsel=3.3 V → 置 EN_CTRL2 bit6（卡初始化用 3.3 V）
3. 延时（off_on_delay 100 µs 量级）→ 再初始化卡；切 SDR104 前把 LDO3 改 1.8 V

## 三、I2C5 主机控制器

```
i2c@11e01000  compatible = "mediatek,mt6873-i2c"
  reg = 0x11e01000 (0x1000) + 0x10217500 (0x80, APDMA)
  irq = 0x75；clock-frequency = 54.4 MHz 源
```

**关键判断**：MT6360 是充电 PMIC，preloader/LK 必须访问它（充电/电量），
所以 I2C5 的引脚复用和时钟在 loader 阶段**本来就是通的**，直接驱动硬件控制器即可。

寄存器表（v1，`mt_i2c_regs_v1[]`；mt6873 需确认是否 v2，v2 仅多 SLAVE_ADDR1/多 DMA 项）：

```
DATA_PORT 0x00  SLAVE_ADDR 0x04  INTR_MASK 0x08  INTR_STAT 0x0c
CONTROL   0x10  TRANSFER_LEN 0x14  TRANSAC_LEN 0x18  DELAY_LEN 0x1c
TIMING    0x20  START 0x24  EXT_CONF 0x28  FIFO_STAT 0x30  FIFO_THRESH 0x34
FIFO_ADDR_CLR 0x38  IO_CONFIG 0x40  SOFTRESET 0x50
CLOCK_DIV 0x70  SCL_HIGH_LOW_RATIO 0x74  STA_STO_AC_TIMING 0x80
```

控制位：

```
CONTROL_RS(0x1<<1) 控制  ACKERR_DET_EN(0x1<<5)  DIR_CHANGE(0x1<<4)
TRANSFER_LEN_CHANGE(0x1<<6)  CLK_EXT_EN(0x1<<3)
START: TRANSAC_START(0x1<<0)；INTR: TRANSAC_COMP(0x1<<0), HS_NACKERR(0x1<<2)
IO_CONFIG: 开漏 0x0003 / 推挽 0x0000（gold 是 use-push-pull → 0x0000）
```

最小实现顺序（先写后读）：
1. `SOFTRESET=1`，清 FIFO（`FIFO_ADDR_CLR=1`）
2. `SLAVE_ADDR = 0x64 << 1`（写）
3. `TRANSAC_LEN = 1`（一段传输）、`TRANSFER_LEN = 4`（reg+val+crc+dummy）
4. FIFO 写入这 4 字节（`DATA_PORT` 写 4 次，或 `TRANSFER_LEN_AUX`）
5. `START = 1` → 轮询 `INTR_STAT & TRANSAC_COMP`（或超时看 NACK）
6. 读校验：先写 reg，再 `SLAVE_ADDR = (0x64<<1)|1`，`TRANSAC_LEN=2`（写 reg + 读 2 字节），读 FIFO

## 四、验证里程碑（先做这个，风险最低）

```
① loader 里 I2C5 读 MT6360 LDO 块任一寄存器（如 LDO5 EN_CTRL2 = 0x0B）
   → 能读出非 0xFF 的合理值 = 总线通
② 写 LDO5 = 3.3 V + EN + SDCARD_DET_EN，写 LDO3 = 3.3 V + EN
③ 跑现有 loader 的 SD 探测 → 期望 CMD8 从「no answer」变成有应答
```

第 ③ 步成功就是群主说的那个卡点被打通，之后才值得投入 MSDC 初始化。

## 五、SD 初始化 + 读（第二阶段）

照厂商 `drivers/mmc/host/mtk-sd.c` 移植，MSDC 控制器 `0x11240000`：

```
CMD0（go idle）→ CMD8（2.7–3.6 V，应答里带电压/校验）
→ CMD55+ACMD41（OCR 轮询到 ready）→ CMD2（CID）→ CMD3（RCA）
→ CMD9（CSD：容量/块大小）→ CMD7（选中）→ ACMD6（4-bit）
→ CMD16（blocklen 512）→ CMD17/18（读块）
```

读通路：卡上自建 raw 区（卡的分区表，允许改）放 `system.apfs`，
loader 从固定 LBA 线性读 2.35 GiB 到 `SYSTEM_PA`，DT 发布 md0（现有能力）。

时钟/分频：源 54.4 MHz（`clock-frequency`），400 kHz 初始 → 提速。
`msdc.h` 里 eMMC 那套在 gold 无效，需按 `mtk-sd.c` 重写 SD 分支。

## 六、日志采集（不需要 TWRP）

一直用的办法：`/sys/fs/pstore/console-ramoops-0`（ramoops 区 `0x4811f000`/0x40000），
loader 的早期输出也在里面（`host_keep` 段落），回退到 Android 后 `adb shell su -c cat` 取走。
