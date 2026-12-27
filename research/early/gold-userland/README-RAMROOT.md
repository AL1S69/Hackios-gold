# gold 用户空间 · 小根镜像（md1）

本目录是**已完成并通过离线校验**的产物。系统根（md0）还在等 iOS 16.5 固件，见"待办"。

## 产物

| 文件 | 大小 | sha256 |
| --- | --- | --- |
| `root.apfs` | 4,194,304 B | `b92d5b20312e31cfe7f5890cce87d9366dc4767357e7e9b7fb684eb621ead327` |

来源：上游 `oosexgang/hakios-xnu-kernel` @ `a962798418fa1ebaa06554a69955803860907c6b`（`mtk` 分支），
`userland/build.sh` 以 `PREBUILT=1` 运行（用仓库自带的静态程序，不交叉编译）。

## 它在启动链里的位置

```
内核 → md0 = system.apfs（/sbin/launchd = stage0）
         └─ stage0 把 md1 挂到 /redwood，exec /redwood/sbin/init
              └─ md1 = 本目录的 root.apfs
                   ├ /sbin/init    ← 36 项自检，然后按 /etc/rc 交给 iOS launchd
                   ├ /bin/child
                   ├ /etc/motd     ← "Darwin on redwood: image built ..."
                   ├ /share/pattern.bin
                   └ /LaunchDaemons/*.plist
```

`stage0.c:27` 是 `mount("apfs","/redwood",MNT_RDONLY,"/dev/md1")`，
`stage0.c:16` 是 `execv("/redwood/sbin/init")`——所以本镜像里必须有 **`/sbin/init`**（有），
且卷名是 **`redwood`**（是）。

## 离线校验（已通过）

用项目自己的 `tools/apfs/apfs.py` 读回：

```
卷名            redwood，1 卷，checksums verified，bad 0
目录树          14 条，含 /sbin/init、/bin/child、/etc/motd、/share/pattern.bin、/LaunchDaemons/*
必需路径        4/4 present；/sbin/init 模式 100755
提取 /sbin/init sha256 == prebuilt/userland/init  sha256（字节一致）
提取的 init     dylinker = 0（真正静态，不依赖 dyld）
```

复现校验：

```bash
python3 ~/hakios/original-mtk-20F66/tools/apfs/apfs.py info root.apfs
python3 ~/hakios/original-mtk-20F66/tools/apfs/apfs.py tree root.apfs
python3 ~/hakios/original-mtk-20F66/tools/apfs/apfs.py cat  root.apfs /sbin/init | sha256sum
```

## 为什么不用自己编的程序

本机 `ld64.lld` 会**静默忽略 `-static`**：

```
$ llvm-objdump --macho --private-headers s.out | grep LC_LOAD_DYLINKER
cmd LC_LOAD_DYLINKER        ← 给了 -static 仍然存在
```

也就是说自己编出的用户态程序总是动态链接的，必须有 dyld 才能启动。
上游 `prebuilt/userland/` 里的程序是 `flags:<NOUNDEFS>`、无 dylinker 的静态 Mach-O，
正是内核在 `rd=md0` 下能直接 exec 的形态，因此 `PREBUILT=1` 是当前工具链下唯一可复现的路径。

## 待办（等固件）

系统根 `system.apfs`（/dev/md0，约 2.5 GB）需要 iOS 16.5 (20F66) 固件：

| 成员 | 大小 | 用途 |
| --- | --- | --- |
| `rootfs.dmg` | 4.7 GB | 根文件系统 / `system.files` / `system.manifest` / `var.skel` |
| `cryptex-os.dmg` | 2.7 GB | **dyld 共享缓存**（`20F66__iPhone10,3_6/`，43 个文件） |
| `cryptex-app.dmg` | 10 MB | App cryptex |

到齐后：`userland/build.sh`（`PREBUILT=1`）→ `system.apfs`，其中
`/sbin/launchd` 会被替换成 `obj/stage0`（原 launchd 存为 `/sbin/launchd.ios`），
再用 `apfs.py` 与 `check-image.sh` 读回校验。
