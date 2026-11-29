# 构建说明（Linux）

本目录里的 Python 工具已经在 Windows 上验证过（vendor_boot 打包/解包往返一致），
但 **TWRP 本体必须在 Linux 上编译**。推荐 Ubuntu 22.04 / WSL2，磁盘 ≥ 150GB、内存 ≥ 16GB。

## 0. 环境

```bash
sudo apt update
sudo apt install -y git curl python3 rsync zip unzip openjdk-11-jdk \
    build-essential bc bison flex libssl-dev libncurses5-dev \
    libxml2-utils lz4 zlib1g-dev gcc-multilib g++-multilib
# repo
mkdir -p ~/bin && curl https://storage.googleapis.com/git-repo-downloads/repo > ~/bin/repo \
  && chmod a+x ~/bin/repo && export PATH=~/bin:$PATH
```

## 1. 同步 TWRP 12.1 源码（minimal manifest）

```bash
mkdir -p ~/twrp-12.1 && cd ~/twrp-12.1
repo init -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp -b twrp-12.1
repo sync -j8 --force-sync --no-clone-bundle --no-tags
```

## 2. 放置设备树 + 打 DRM 补丁

```bash
# 本项目目录记为 $PROJ
mkdir -p ~/twrp-12.1/device/unisoc
rsync -a "$PROJ/device/ums9230_i15pro/" ~/twrp-12.1/device/unisoc/ums9230_i15pro/

# 提取原厂内核到 prebuilt（TWRP 编译要一个 kernel，最终不写入 vendor_boot）
python3 "$PROJ/scripts/extract_stock.py" "$PROJ/boot_a.img" "$PROJ/vendor_boot_a.img"

# 打入展锐 legacy-KMS 补丁（去掉 atomic DRM）
bash "$PROJ/scripts/apply_drm_patch.sh" ~/twrp-12.1
```

## 3. 编译

```bash
cd ~/twrp-12.1
source build/envsetup.sh
lunch twrp_ums9230_i15pro-eng
make -j$(nproc) recoveryimage
```

产物：`out/target/product/ums9230_i15pro/recovery.img`

## 4. 合成 vendor_boot.img

```bash
python3 "$PROJ/scripts/pack_twrp_vendor_boot.py" \
  --recovery-img ~/twrp-12.1/out/target/product/ums9230_i15pro/recovery.img \
  --stock-vendor-boot "$PROJ/vendor_boot_a.img" \
  --stock-ramdisk "$PROJ/work/vendor_boot_a_vendor_ramdisk.cpio" \
  --out "$PROJ/work/vendor_boot_twrp.img"
```

该脚本会：
- 从 TWRP `recovery.img` 取出 ramdisk（支持 gzip/lz4/cpio）；
- 把原厂 vendor ramdisk 里的 `lib/modules/*.ko`、`modules.load.recovery`、
  `first_stage_ramdisk/*`、`ueventd.*.rc`、`system/etc/recovery.fstab`、`init.recovery.common.rc`
  合并进去（TWRP 已有的不覆盖）；
- 用原厂 vendor_boot 的 header/dtb/cmdline/table 重新打包（已往返验证）。

## 5. 刷入

```bash
# 备份当前槽的 vendor_boot（可选但强烈建议）
fastboot getvar current-slot
# 假设当前 a：
fastboot flash vendor_boot_a "$PROJ/work/vendor_boot_twrp.img"
fastboot reboot recovery
# 或：fastboot reboot 后 adb reboot recovery / 按键进 recovery
```

- 第一次测试建议刷 **非活动槽**（`fastboot --set-active=b` 后再刷 b 槽），确认能进 TWRP 再动主槽。
- 刷回原厂：`fastboot flash vendor_boot_a vendor_boot_a.img`（你给的原始镜像就是完整分区大小，可直接刷）。

## 6. 进 TWRP 后先确认

- 屏幕是否显示（DRM legacy 补丁生效）；
- `adb shell` 是否可用（TWRP 默认开 adbd）；
- 触摸是否可用；
- 挂载：`ls /system_root /vendor /data`；
- 若黑屏：`adb shell dmesg | tail`、`adb shell cat /tmp/recovery.log`。

## 7. 常见坑

| 现象 | 处理 |
|---|---|
| 卡 logo、USB/ADB 都没有 | DRM 补丁没生效或 ramdisk 没换成功；确认 `graphics_drm.cpp` 里没有 `drmModeAtomicCommit` |
| 黑屏但 adb 通 | 多半是 `sprd-drm.ko` 没加载（检查 `dmesg | grep sprd-drm`），或分辨率/格式不对 |
| 触摸无反应 | 触摸驱动未加载；在 `init.recovery.*.rc` 里 insmod 对应 .ko，或确认驱动内置 |
| 无法挂载 /data | fstab 的 f2fs/加密参数不对；先 `TW_INCLUDE_CRYPTO := false` 保证能挂载 |
| 无法挂载 /system | 逻辑分区（dynamic partitions）需要 `slotselect` + mapper 路径，见 `twrp.fstab` |
