# SD 卡供电 · 完整诊断结果

时间：2026-12-06 12:15

## 一、结论（此前判断已纠正）

**SD 卡槽的供电来自 MT6360 副 PMIC，走 I2C；不是 MT6359P/PWRAP。**

证据：`/sys/devices/platform/11240000.mmc/` 的 supplier 链接

```
supplier:platform:mt6360_ldo.6.auto      ← MT6360 LDO，I2C-5 @ 11e01000
supplier:regulator:regulator.56          ← mt6360,ldo3
supplier:regulator:regulator.57          ← mt6360,ldo5
supplier:regulator:regulator.1           ← dvfsrc-vcore
```

而 `vemc`（regulator.36，MT6359P/PWRAP）虽然也是 3.0 V、状态 enabled，
**并不是 SD 卡槽的 `vmmc`**——它给别的东西供电（eMMC/闪存侧）。

## 二、完整的电源拓扑

| 轨 | 归属 | 总线 | 地址 | 当前状态 |
| --- | --- | --- | --- | --- |
| `vmmc`（SD 主供电） | **MT6360 LDO** | **I2C-5** | `11e01000` / slave `0x34` | 由内核开，loader 里关 |
| `vqmmc`（UHS 电平） | **MT6360 LDO** | 同上 | 同上 | 同上 |
| `vemc` | MT6359P | PWRAP | `0x10026000` | enabled（**与 SD 卡无关**） |
| `mt6360,ldo3` | MT6360 | I2C-5 | `11e01000` | enabled（这是 SD 的电源之一） |
| `mt6360,ldo5` | MT6360 | I2C-5 | `11e01000` | enabled |

MT6360 的完整功能节点（I2C-5，地址 0x34）：

```
mt6360_pmu.5.auto   mt6360_chg.3.auto   mt6360_ldo.6.auto
mt6360_led.4.auto   mt6360_adc.2.auto   mt6360_tcpc.7.auto
mt6360_dbg.8.auto
```

## 三、MT6360 LDO 的寄存器（已从官方源码取得）

文件：`drivers/regulator/mt6360-regulator.c`

电压表（`REGULATOR_LINEAR_RANGE`）：

| 起始 | 选择子范围 | 步进 |
| --- | --- | --- |
| 1.20 V | `0x00`–`0x09` | 10 mV |
| 1.30 V | `0x0a`–`0x10` | 0 |
| 1.31 V | `0x11`–`0x19` | 10 mV |
| 1.40 V | `0x1a`–`0x1f` | 0 |
| 1.50 V | `0x20`–`0x29` | 10 mV |
| … | … | … |
| 1.80 V | `0x3a`–`0x40` | 0 |
| 1.90 V | `0x4a`–`0x4f` | 0 |
| 2.00 V | `0x50`–`0x59` | 10 mV |
| … | … | … |

`vqmmc` 需要 1.80 V / 1.95 V（UHS），`vmmc` 需要 2.9–3.3 V。

## 四、对 loader 的影响

loader 目前**没有 I2C 驱动**，也没有 MT6360 驱动。要打开 SD 卡电源，需要新增：

1. **MTK I2C 控制器驱动**（`11e01000.i2c`，MT6833 的 I2C 是 QUP 架构）
2. **MT6360 LDO 控制**：通过 I2C 写 `mt6360_ldo` 的寄存器开电、设压
3. 或者：**换一条更简单的路**——见下节

## 五、更省事的替代方案

既然 MT6360 走 I2C 且驱动复杂，可以考虑：

| 方案 | 说明 | 工作量 |
| --- | --- | --- |
| **A. 写 I2C + MT6360** | 正统做法 | 大（要 QUP I2C + MT6360 完整协议） |
| **B. 让 LK 提前开电** | 修改 `lk_b` 分区里的 LK，让它上电后再跳转 | 中，但改 bootloader 风险高 |
| **C. 用 `vemc` 冒充** | 若卡能容忍 3.0 V 且 `vqmmc` 也由 vemc 供 | 不可行：`vqmmc` 必须是独立 1.8 V |
| **D. 放弃 SD，改用 UFS 读取** | UFS 链路已通（`DME_GET` 成功），只差 READ(10) | 中，且**不需要 PMIC** |

## 六、建议

**方案 D 更划算**：UFS 探针已经证明控制器在线、链路已建立、队列可用
（`UTRLRSR=1`、`UTRLBA=0x48489400`、`DME_GET` 返回成功）。
只差构造 SCSI READ(10)，**完全不涉及电源管理**。

而 SD 路线卡在 MT6360 的 I2C 电源控制上，是新增的一整块驱动。

**但方案 D 只能读不能写**，`system.apfs` 进不了闪存。所以两者结合起来才是完整方案：

1. **先做 D**：UFS 读取，验证能从闪存读出内容（比如读 GPT、读 boot_a 比对哈希）
2. **再做 A**：I2C + MT6360 开 SD 卡电源，然后 SD 读取
3. 最终：`system.apfs` 放 SD 卡尾部空白区，loader 从 SD 读进内存启动

## 七、设备侧已就绪

- 临时 ROOT：**已固化**（Magisk，重启不丢）
- SD 卡：29.1 GiB，尾部约 28 GiB 空白
- 所有固件已提取（34 个文件）
- `boot_a` / `boot_b` 原版均已备份
