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
python3 tools/check.py out/kernel out/GOLD50-pack.img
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

`.github/workflows/gold.yml` 的 `verify` 在 push、PR 和手动触发时运行纯主机测试、装配固定源码。`kernel` 只允许 main 上手动选择 kernel，运行在标签为 `self-hosted, linux, x64, gold-xnu` 的隔离 runner。配置 `gold-build` 受保护环境和审批，检查 main 内容，勿将该 runner 暴露给不受信任的 PR；推荐一次性 VM。预置 `/opt/gold/deps.tar` 与 `/opt/gold/inputs/bsd/dev/` 的私有头，系统工具同上。构建真实内核，默认只上传校验值，不公开含私有固件的内核。没有 runner 时不要勾选 kernel。

### 独立 XNU 工作流

进入 [Build XNU · Gold ARM64](https://github.com/AL1S69/Hackios-gold/actions/workflows/build-xnu.yml) → Run workflow → `main`，并行数选 1/2/4/8（默认 2）。先在 GitHub 托管机运行回归测试，再由以上 `gold-xnu` 自托管机执行 `bash tools/kernel.sh`，不是只装配源码。没有在线匹配的 runner 时会排队。成功后，完整内核保留在 runner 的 `~/gold-xnu-builds/` 对应运行子目录，具体路径见日志；定期自行清理，临时 VM 销毁前请先取回。Actions 默认保留校验值与构建信息 14 天。仅私有仓库可选 `upload_kernel`，保留 1 天；公开仓库必须取消勾选。此任务不打包 boot、不刷机。

## 回归规则

- 保留 `G24 triangle closed gate=`、`G32 AS cfg=` 和 `G36 sd0 p2 verified`；拒绝 `GOLDSD06 session`。不要为了通过检查而硬编码 GPU 放行。
- `tools/build.sh loader` 以原 G48 标签链接，再仅换等长标签，避免常量布局改变。使用 `loader/art.h` 构建，不要求运行 Windows 字体生成脚本。
- 菜单离线测试只写临时模拟画面；SD 测试只用稀疏文件。所有构建脚本不调用刷机工具。
