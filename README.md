# TWRP for Unisoc T616 / UMS9230（Freeme 5G i15Pro / ums9230_1h10）

由DeepSeek构建
当前仍在测试阶段

本目录是给这台机（`5G/Freeme/i15Pro`，board `ums9230_1h10`，A13，A/B + dynamic partitions）
构建 TWRP 的工作区。当前进度、结论、需要你补的资料都在下面。

## 当前状态

| 项 | 状态 |
|---|---|
| 原厂镜像解析（boot/vendor_boot/dtbo） | ✅ 完成 |
| DRM legacy 补丁 | ✅ 已获取并校验（`open_drm`/`drm_init`/`drm_flip`/`drm_exit` 与 TWRP 12.1 接口一致，无 atomic） |
| vendor_boot 打包/解包工具 | ✅ 完成，原厂镜像往返验证 OK |
| TWRP ramdisk 合并工具（modules/fstab/ueventd） | ✅ 完成，端到端跑通 |
| 设备树骨架 | ✅ 已按原厂参数 + 同 SoC 参考树填好（kernel/dtb/cmdline/fstab/init.rc/分区） |
| 构建脚本 / 刷机脚本 / 文档 | ✅ 完成 |
| 产物校验工具 `verify_vendor_boot.py` | ✅ 完成（stock / template 两种模式都 PASS） |
| GitHub Actions 构建工作流 | ✅ 完成，且**不需要上传大镜像**（repo 内自带 prebuilt kernel/ramdisk/dtb/template） |
| 设备信息补全 | ✅ 背光 `/sys/class/backlight/sprd_backlight`（255）、屏幕 720x1600、分区尺寸已按 `fastboot getvar all` 核对 |
| **实际编译 TWRP** | ⏳ 需要 Linux / GitHub Actions |
| 刷机验证 UI | ⏳ 等镜像编译出来 |

**待你提供**：Linux 构建环境信息、`fastboot getvar all`、`twrp_info.txt`（见第四节）。

---

## 一、已经从你给的镜像里确认的事实

原料：`boot_a.img`（64MB）、`vendor_boot_a.img`（100MB）、`dtb_a.img`、`dtbo_a.img`

| 项 | 值 |
|---|---|
| 平台 | Unisoc UMS9230（T616），内核 **5.4.210** aarch64（Image 带 EFI stub，magic `MZ`+`ARMd`） |
| 设备 | `ro.product.device=i15Pro`，brand/manufacturer `5G`，`ro.board.platform=ums9230`，`ro.hardware=ums9230_1h10` |
| 系统 | Android 13（SDK 33），`build.type=user`，FreemeOS 15.0 |
| 分区 | A/B + dynamic partitions（system/system_ext/product/vendor/odm/vendor_dlkm 都是逻辑分区） |
| recovery 位置 | **没有独立 recovery 分区**；TWRP 必须做进 **vendor_boot**（stock vendor_boot 的 vendor ramdisk 里就是 recovery：`system/bin/recovery`、`system/etc/recovery.fstab`、`init.recovery.common.rc`、`lib/modules/*.ko`） |
| vendor_boot 头 | v4，page 4096，kernel_addr `0x8000`，ramdisk_addr `0x5400000`，tags `0x100`，dtb_addr `0x1f00000`，dtb_size 122771，cmdline `console=ttyS1,115200n8 buildvariant=user`，ramdisk 表 1 项（type=1 platform，board_id 全 0） |
| ramdisk 格式 | LZ4 legacy frame（magic `0x184C2102`），vendor ramdisk 解压后 52,100,096 字节 cpio |
| 屏幕 | cmdline：`lcd_name=lcd_ft8006s_hdplus1600_ank_hkc lcd_size=1600x720`，`ro.sf.lcd_density=320` → **720x1600 竖屏** |
| 显示 | **`sprd-drm.ko` 是模块**（不是内置），依赖 `apsys-dvfs, trusty, trusty-ipc, lcdbias_ocp2131, unisoc-iommu, sprd-gsp` |
| 触摸 | modules 列表里没有独立触摸驱动（应内置在内核），TWRP 直接读 `/dev/input/event*` 即可 |
| 模块签名 | vermagic `5.4.210 SMP preempt mod_unload modversions aarch64` |

## 二、卡 logo 的根因与现成补丁

结论和你贴的酷安帖一致：**TWRP 12.1 的 `minuitwrp/graphics_drm.cpp` 走 Qualcomm/SDE 的 atomic DRM**，
而展锐的 `sprd-drm` 对 atomic 支持不完整，`drmModeAtomicCommit` 不生效，屏就一直停在 U-Boot 留下的 logo 帧。

现成修复（Hovatek 帖子里指向的同一个仓库）已经放进本目录：

- `patches/graphics_drm.cpp.sprd_legacy_kms_fixed`（26,573 字节，来自 `rtyutechstudio/unisoc-twrp-sourcecode_patch`）
- 用法：替换 `bootable/recovery/minuitwrp/graphics_drm.cpp`，见 `scripts/apply_drm_patch.sh`

> 另一个可选方案：TWRP 的 **android-13 分支**里 `graphics_drm.cpp` 本身就是 legacy 实现（`drmModeSetCrtc`+`drmModePageFlip`，
> 没有 atomic），所以用 13 分支可以不打补丁。但 12.1 + 上述补丁是已经在 T616/T760 上验证过的组合，本方案默认走 12.1。

## 三、构建方案（需要 Linux）

Windows 上无法编译 TWRP（需要 Linux 工具链、约 100–150GB 磁盘、16GB+ 内存）。
本目录提供的是：设备树 + 补丁 + 打包/repack 工具 + 构建脚本，**编译那一步需要你在 Linux 上跑**。

已在本机验证通过的工具（纯 Python，无需 Linux）：

```bash
# 解析 boot/vendor_boot/dtbo
python tools/bootimg.py info boot_a.img vendor_boot_a.img dtb_a.img dtbo_a.img
python tools/bootimg.py extract work boot_a.img vendor_boot_a.img

# LZ4 legacy 帧解压 / cpio 读写
python tools/lz4block.py work/vendor_boot_a_vendor_ramdisk.bin work/vb.cpio
python tools/cpio.py list work/vb.cpio
python tools/cpio_pack.py <目录> <输出.cpio>

# 把任意 recovery ramdisk 重新打包成 vendor_boot.img（已用原厂镜像往返验证 OK）
python tools/repack_vendor_boot.py --stock vendor_boot_a.img \
       --ramdisk work/twrp_ramdisk.cpio --out work/vendor_boot_twrp.img
```

构建流程（Linux）：

1. 同步 TWRP 12.1 源码（minimal manifest），把 `device/ums9230_i15pro` 放进 `device/unisoc/`；
2. 用 `scripts/extract_stock.py` 从 `boot_a.img` 提取内核到 `device/.../prebuilt/Image`（仅为了让 TWRP 编译通过，最终不写进 vendor_boot）；
3. `scripts/apply_drm_patch.sh <TWRP源码根>` 打入 legacy DRM 补丁；
4. `lunch twrp_ums9230_i15pro-eng && make -j$(nproc) recoveryimage`；
5. 从产出的 `recovery.img` 提取 ramdisk（`tools/bootimg.py extract`），补上原厂 recovery ramdisk 里的
   `lib/modules/*.ko`、`first_stage_ramdisk/*`、`system/etc/recovery.fstab`、`init.recovery.common.rc` 等，
   再用 `tools/repack_vendor_boot.py` 打包成 `vendor_boot_twrp.img`；
6. `fastboot flash vendor_boot_a vendor_boot_twrp.img && fastboot reboot recovery`。

## 四、还需要你补的资料

### 1) 构建环境（决定能不能真出镜像）
- 有没有 Linux 环境：WSL2 / Ubuntu 虚拟机 / 云服务器 / 只能 Windows？
- 磁盘可用空间、内存多少？

### 2) fastboot 分区信息
```bash
fastboot getvar all > fastboot_all.txt
```
（这条不会改机器，只是读信息；我要 `partition-size:*`、`current-slot`、`unlocked`、`slot-count`、`page-size` 等）

### 3) 设备侧信息（方便填设备树）
```bash
adb shell ls /sys/class/backlight/
adb shell "dmesg | grep -iE 'touch|goodix|focal|novatek|chipone|silead|himax' | head -30"
adb shell "cat /proc/cmdline"
adb shell "ls -l /dev/block/by-name/ | head -60"
adb shell "getprop ro.boot.slot_suffix; getprop ro.boot.verifiedbootstate; getprop ro.boot.flash.locked"
```

### 4) 原厂固件里的其他镜像（如果你有）
`vbmeta.img`、`vbmeta_system.img`、`vbmeta_vendor.img`、`super.img`（可选，用来核对分区表/校验）。

---

## 五、目录结构

```
recovery on twrp/
├── README.md                        ← 本文件
├── boot_a.img / vendor_boot_a.img   ← 你放的原厂镜像
├── dtb_a.img / dtbo_a.img
├── patches/graphics_drm.cpp.sprd_legacy_kms_fixed
├── refs/                            ← 参考源码（TWRP 12.1/13 的 graphics_drm、bootimg.h、unisoc patch、同 SoC 设备树）
├── tools/                           ← 纯 Python 工具（bootimg/lz4/cpio/repack）
├── device/ums9230_i15pro/           ← 设备树（BoardConfig/device.mk/twrp.fstab/recovery/root/prebuilt）
├── scripts/                         ← 收集信息 / 打补丁 / 构建 / 打包 / 刷机
├── docs/                            ← BUILD.md（Linux 构建）、WSL2.md、FLASH.md、PARTITIONS.md
└── work/                            ← 解包产物（可随时删）
```

## 六、风险与注意

- **不要**用 FolkPatch 的 Magic Mount 那套思路来"挂" recovery；TWRP 是独立镜像，刷 `vendor_boot`。
- 刷 vendor_boot 前确认 bootloader 已解锁（你这台在跑 GSI + FolkPatch，应该已解锁）；刷错槽可以用
  `fastboot --set-active=<另一槽>` 回退，两个槽的 vendor_boot 建议先各备份一份：
  `fastboot getvar current-slot` 后用 `fastboot fetch`/dd 备份，或直接保存原厂 `vendor_boot_a.img`（已有）。
- 第一次测试建议只刷 **非活动槽** 的 vendor_boot，确认 TWRP 能起来再考虑当前槽。
