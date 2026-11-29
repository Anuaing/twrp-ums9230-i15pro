# 用 GitHub Actions 构建（你有 GitHub，推荐这条路）

项目已经做成**自包含**的：不需要上传 164MB 的原厂镜像，仓库里只放构建必需的三个文件：

| 文件 | 大小 | 用途 |
|---|---|---|
| `device/ums9230_i15pro/prebuilt/kernel` | 38 MB | 原厂 5.4.210 Image（编译 recovery.img 用） |
| `device/ums9230_i15pro/prebuilt/dtb.img` | 120 KB | 原厂 vendor_boot 的 dtb/DTBO |
| `device/ums9230_i15pro/prebuilt/vendor_ramdisk.lz4` | 22.8 MB | 原厂 vendor ramdisk（用来合并 `lib/modules/*.ko`、`recovery.fstab`、`ueventd rc`） |
| `device/ums9230_i15pro/prebuilt/vendor_boot_template.json` | 0.5 KB | vendor_boot v4 头参数（page/addr/cmdline/table） |

> 原厂 `boot_a.img` / `vendor_boot_a.img` 已被 `.gitignore` 排除，不会进仓库；
> 本地构建时如果它们存在，`extract_stock.py` 会自动重新生成上面这些 prebuilt 文件。

## 步骤

### 1. 建仓库并推上去

```bash
cd "recovery on twrp"
git init -b main
git add .
git commit -m "TWRP device tree for ums9230 i15Pro + sPRD legacy DRM patch"
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin main
```

（`work/`、`refs/*.zip`、`*.img` 都已在 `.gitignore` 里；仓库大约 62MB。）

### 2. 跑 workflow

仓库 → **Actions** → `Build TWRP (ums9230_i15pro)` → **Run workflow**。

workflow 做的事（`.github/workflows/build-twrp.yml`）：

1. 清理 runner 磁盘（删 dotnet/Android SDK 等，腾 20–30GB）；
2. `repo init -u .../platform_manifest_twrp_aosp -b twrp-12.1 --depth=1 --partial-clone --clone-filter=blob:limit=10m` + `repo sync -c -j4`；
3. `bash scripts/build_twrp.sh "$GITHUB_WORKSPACE/twrp"`：
   - 把 `device/ums9230_i15pro` 放进 TWRP 源码；
   - 打 `patches/graphics_drm.cpp.sprd_legacy_kms_fixed`（去掉 atomic DRM）；
   - `lunch twrp_ums9230_i15pro-eng` + `make recoveryimage`；
   - 从 `recovery.img` 取 ramdisk，合并原厂 `lib/modules`/`recovery.fstab`/`ueventd`，用 template 打 `work/vendor_boot_twrp.img`；
   - `verify_vendor_boot.py` 校验（header/dtb/ramdisk/所需文件/分区大小）。
4. 上传 artifact `vendor_boot_twrp`。

### 3. 下载并刷入

run 页面底部下载 `vendor_boot_twrp` → 解压得到 `vendor_boot_twrp.img`：

```bash
fastboot getvar current-slot          # 你是 a
fastboot flash vendor_boot_b vendor_boot_twrp.img
fastboot --set-active=b
fastboot reboot recovery
```

先刷**非活动槽**，确认 TWRP 能显示再考虑主槽（见 [`FLASH.md`](FLASH.md)）。

## 可能遇到的问题

| 现象 | 处理 |
|---|---|
| workflow 在 `repo sync` 或编译时因磁盘不足被杀 | 把 `repo sync -j4` 改 `-j2`；或改用自建 Linux/WSL2（[`WSL2.md`](WSL2.md)） |
| `repo init` 不支持 `--partial-clone` | 删掉这两个参数，回到普通 clone（更慢更占盘） |
| 编译报 `error: ... device/unisoc/ums9230_i15pro/...` | 看 workflow 的 `Build` 日志，把报错行发我 |
| 打包/校验失败 | `verify_vendor_boot.py` 会打印 FAIL 原因（header/dtb/ramdisk/大小），把那段发我 |

## 不想用 CI

本机 WSL2 一样跑同一个脚本：

```bash
bash scripts/build_twrp.sh ~/twrp-12.1
```
