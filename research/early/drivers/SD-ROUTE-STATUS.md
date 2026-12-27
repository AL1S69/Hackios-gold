# SD 卡路线 · 进度与下一步

时间：2026-12-06 11:35

## 一、已经确认的事实

| 项 | 结果 | 证据 |
| --- | --- | --- |
| SD 卡槽控制器 | **MSDC1 @ `0x11240000`** | 设备树 `msdc@11240000` |
| SD 卡存在 | **SDHC 29.1 GiB**，SDR104，FAT32 分区 | `dmesg`：`new ultra high speed SDR104 SDHC card` |
| 卡布局 | `p1` 起始 LBA 2048，大小 61,065,183 扇区 | `sysfs` |
| **尾部空白** | **约 28 GiB 未分配** | 卡总长 61,067,264 扇区，`p1` 到 61,067,231 |
| MSDC1 控制器 | **已上时钟，CMD0 成功** | loader 测试输出 |
| SD 卡 | **不响应 CMD8** → 未供电 | loader 测试输出 |

## 二、loader SD 测试的完整输出

```
== SD slot test (MSDC1 at 0x11240000) ==
CMD0  go idle      ok
CMD8  2.7-3.6V     no answer -- the slot is not powered, or no card
CMD55 app cmd      FAILED
ACMD41 init        FAILED
CMD2  send CID     FAILED
CMD3  send RCA     FAILED
== end SD slot test ==
```

**判读**：控制器通路正常（CMD0 有响应），但卡完全没有应答。这说明
`vmc`（SD 卡供电）与 `vqmmc`（信号电平）这两条 PMIC 电源轨在 loader 里是关的。

## 三、启动方式结论（重要）

| 方式 | 结果 |
| --- | --- |
| `fastboot boot` | ❌ LK 报 `lk_crash`：不接受「loader + Android 内核」的链式镜像 |
| `fastboot flash boot_b` + `set-active=b` | ❌ **B 槽没有 Android 系统**，启动失败后自动回退 A 槽 |
| **`fastboot flash boot_a`** | ✅ **唯一可行**，已验证多次，可完整回退 |

所以每次真机测试都是：写 `boot_a` → 重启 → 读 pstore → 立即写回原版。
`boot_a` 原版：sha256 `63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577`。
`boot_b` 原版也已备份：sha256 `5a4ba80c5159c9c480088c655091fd87be2305bec32c96c15a6c353c0b0cbf4e`。

## 四、阻碍与所需信息

要打开 SD 卡电源，loader 需要知道：

1. **PMIC 型号**（决定寄存器地址）。可能是 MT6359，需从设备确认。
2. **`vmc` 是哪条轨**（通常是 VMCH），它的使能寄存器与电压。
3. **`vqmmc` 是哪条轨**（通常是某个 LDO），同上。
4. **PWRAP 基址**：`soc/mt6833.toml` 里已有 `pwrap = 0x10026000`。

loader 已带 `mtkpwrap.h`（`pwrap_read` / `pwrap_write`），并已用于 MT6358 的
GPU 电压调节——只要拿到上面 4 项就能照做。

## 五、下一步

1. 从设备读取 PMIC 型号与 regulator 列表（需要**临时 ROOT**）
2. 在 loader 里加 `sd_power_on()`：开 VMCH + LDO，延时等卡上电
3. 补全 SD 初始化：ACMD41 → CMD2 → CMD3 → CMD9 → CMD7 → ACMD6（4-bit）
4. 实现 `sd_read(lba, blocks, dst)`，从卡尾空白区读 `system.apfs`
5. 改 `load_system_image()`：优先从 SD 读，没有才走闪存分区

## 六、设备侧还需要的确认

- **临时 ROOT**：每次重启后失效，需要重新获取
- PMIC 型号、`vmc`/`vqmmc` 对应的 regulator 名字与寄存器
