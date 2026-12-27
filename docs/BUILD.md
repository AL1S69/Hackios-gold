# GOLD50 构建说明

## 版本边界

本仓库是从真实构建目录整理的快照，不是上游的完整提交历史。基线为 [Apple XNU 8796.121.2](https://github.com/apple-oss-distributions/xnu/tree/c54f35ca767986246321eb901baf8f5ff7923f6a)。先应用 `kernel/base.patch`（79 个已跟踪文件变更），再覆盖 `kernel/overlay`。此目录已将历次脚本临时复制到内核中的文件固定下来，不再依赖旧随机目录。GOLD47–49 共用旧内核；GOLD50 修改了电量采样和发布，校验值见 [GOLD50.json](GOLD50.json)。

## 本地 Linux / WSL2

在 Linux 文件系统的临时目录编译，仓库可在 Windows 盘。推荐 Ubuntu x86_64、Clang/LLVM/LLD 21、GCC/G++、Git、GNU make、Bash、Python 3.11+、flex、bison、m4、perl、tar、patch、libssl-dev、zlib1g-dev、libxml2-dev。使用与生成依赖时 ABI 兼容的 Linux，给 TMPDIR 预留至少 6 GiB。默认 `JOBS=2`。各次临时目录在控制台显示，便于排错；不会自动清理。使用无空格路径。

```bash
cd /mnt/d/hakios-gold
bash tools/build.sh test
bash tools/kernel.sh --assemble
# 完整构建：以下步骤还需要表中私有材料
JOBS=2 bash tools/kernel.sh
bash tools/build.sh loader
bash tools/build.sh root
bash tools/build.sh pack
python3 tools/check.py out/kernel out/GOLD51-pack.img
```

`--assemble` 只验证固定版本、补丁和覆盖树，不产出内核。`kernel.sh` 完整构建输出 `out/kernel` 与 SHA-256。内核版本串、时间、路径和工具链可使全新构建哈希不同。GOLD50 本次用已有 XNU 增量缓存编译；新目录的干净装配与头文件导出已单独验证，不等于完整干净构建已验证。`root` 只重建 SpringBoard 和 Preferences 两个库及壁纸，其他程序继承上版辅助卷模板，不是从 IPSW 一键生成系统。

| 私有材料（不进 Git） | 用途与来源 |
|---|---|
| `local/xnu-base.tar.gz` | 可选，固定提交的 `git archive`，省去联网；没有时拉取官方提交。 |
| `local/deps.tar` | 受信任的 Linux XNU 依赖快照，根目录为 `host/bin/`、`hostinc/`、`sdk/iPhoneOS16.5.xnu.sdk/`（含 `usr/local/lib/kernel/lib{pthread_kext,firehose_kernel}.a`）、`iig-impl/`、`MacOSX13.3.sdk/System/Library/Frameworks/Kernel.framework/Headers/` 中的 DriverKit 头。需自备可合法使用的匹配 SDK 和工具。可用 `GOLD_DEPS_TAR` 覆盖。不要使用不可信 tar 或以 root 在 CI 解包。 |
| `local/inputs/bsd/dev/{redwood.nvt_fw.h,redwood_focaltech_fw.h}` | 继承驱动的私有编译输入，不代表 Gold 使用这两种固件。`GOLD_INPUTS` 指向 inputs 根。 |
| `local/inputs/{loader/touchfw.h,xnuloader/identity.h}` | 保留的 loader 编译输入，来自原本机构建环境，不发布固件或派生数据。 |
| `local/root-template.tar` | 原有配套辅助卷目录，归档根为 `root/`，保留符号链接和权限；可设置 `GOLD_TEMPLATE`。 |
| `local/release/` | `boot_a.base.img`、`flashboot.apfs` 与当前参考 `kernel`、`mtkloader.bin`、`root.apfs`、`GOLD50.img`。可用 `GOLD_RELEASE` 覆盖。原安卓 boot 严格按 SHA-256 检查。 |

只重打包参考组件：`bash tools/build.sh reference`，输出 `out/GOLD50-reference.img`，并与参考镜像逐字节对照。参考使用 Python 3.14 gzip；不同压缩器可能造成字节差异。`local/gold49/` 保存被替换的上一版组件。iOS 系统容器在外置 SD，**不包含在 boot 镜像中**。

## GitHub Actions

`gold.yml` 仅进行 push、PR 和手动源码验证。要编译内核，进入 [Build XNU · Gold ARM64](https://github.com/AL1S69/Hackios-gold/actions/workflows/build-xnu.yml) → Run workflow → `main`，并行数选 1/2/4/8（默认 4）。无需注册自托管 runner、上传本地 SDK 或设置仓库密钥。Fork 后在自己的 Actions 页启用工作流即可。

第 06 步显示编译日志，每 20 秒更新目标文件数和耗时，不是假百分比。第 07 步验证 Mach-O 及驱动标记，第 08 步上传 `gold50-xnu-arm64-运行号`，保留 7 天。解包后运行 `sha256sum -c kernel.sha256`。这是内核，不是 boot.img，不要直接刷写。[首次云端成功记录](https://github.com/AL1S69/Hackios-gold/actions/runs/52081569146)。

`tools/cloud.sh` 在 GitHub 托管 Ubuntu 24.04 + LLVM 18 上固定 XNU、AvailabilityVersions、libpthread、libdispatch、MIG 的 Git 提交，从 [macOS 13.3 SDK 发布页](https://github.com/joseluisq/macosx-sdks/releases/tag/13.3) 下载固定 SHA-256 的归档，只提取 Kernel.framework 供 DriverKit 接口使用。第三方来源并非 Apple 官方站点，使用前请确认适用许可。SDK 不提交、不打入产物。Linux 兼容头、包装脚本和 IIG 替代源码保存在 `kernel/cloud/`，不提供完整 DriverKit 用户态驱动支持。

云端构建只生成内核所需的 firehose 头及库，不依赖完整 iPhoneOS SDK。工作树排除其他机型 Goodix、Novatek 编译单元和初始化调用，保留 Gold FT3683G。与本地多板型版本的编译器、驱动集合和时间不同，哈希不会相同，仍需独立上机验证。

```bash
# 先安装工作流第 01 步的工具，在 Linux 上复现
export GOLD_WORK=$(mktemp -d) JOBS=4
for phase in source tools libs build; do bash tools/cloud.sh "$phase" || exit 1; done
python3 tools/check.py out/kernel
```

## 回归规则

- 保留 `G24 triangle closed gate=`、`G32 AS cfg=` 和 `G36 sd0 p2 verified`；拒绝 `GOLDSD06 session`。不要为了通过检查而硬编码 GPU 放行。
- GOLD51 只改 loader：确认和超时立即清黑，控制台日志继续写入 ramoops。`pack` 构建 GOLD51；`reference` 仍重现 GOLD50。使用 `loader/art.h` 构建，不要求运行 Windows 字体生成脚本。
- 菜单离线测试只写临时模拟画面；SD 测试只用稀疏文件。所有构建脚本不调用刷机工具。
