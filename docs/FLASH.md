# 刷机与验证

## 0. 先验证 vendor_boot 打包格式（不要切槽！）

**重要：这台机 b 槽是空的**（`system_b:0x0`，`boot_b` 也没验证过），
`fastboot --set-active=b` 会直接掉进 FDL 下载模式。**所有测试都在 a 槽做**，不要切槽。

artifact 里有两个镜像：

| 文件 | 用途 |
|---|---|
| `vendor_boot_stock_repack.img` | 原厂 vendor ramdisk 原样重打包（同样 header/dtb/LZ4 压缩/padding 到 100MB）。用来验证“我们打的 vendor_boot 格式能被 bootloader 接受”，与 TWRP 无关 |
| `vendor_boot_twrp.img` | TWRP 版 |

建议顺序：

1. 先刷 `vendor_boot_stock_repack.img` 到 `vendor_boot_a`，重启正常开机。
   - 能正常进系统 → 打包格式没问题（也说明 bootloader 没强制 AVB 校验）；
   - 起不来/FDL → 是 AVB 或镜像格式问题，先别刷 TWRP 版，把现象发我。
2. 再刷 `vendor_boot_twrp.img` 到 `vendor_boot_a`，重启进 recovery 看 UI。

```powershell
cd E:\platform-tools
.\fastboot getvar current-slot          # 必须是 a
.\fastboot flash vendor_boot_a vendor_boot_stock_repack.img
.\fastboot reboot
# 正常开机后，再：
.\fastboot flash vendor_boot_a vendor_boot_twrp.img
.\fastboot reboot recovery
```

任何一步失败，立刻回滚：

```powershell
.\fastboot flash vendor_boot_a vendor_boot_a.img
.\fastboot reboot
```

（原厂 `vendor_boot_a.img` 一直在项目根目录，别删。）

## 前置

- Bootloader 已解锁（这台在跑 GSI + FolkPatch，已解锁）。
- 原厂 `vendor_boot_a.img` 已在项目根目录，**刷任何东西之前先确认它还在**（回滚就靠它）。
- 需要时可以在 Android 里再备份一份当前分区：
  ```bash
  adb shell su -c "dd if=/dev/block/by-name/vendor_boot_a of=/sdcard/vendor_boot_a.img"
  adb pull /sdcard/vendor_boot_a.img .
  ```

## 测试都在 a 槽

**不要切 b 槽**（b 槽 system/boot 都是空的，切过去必掉 FDL）。
直接刷 a 槽，失败就用原厂 `vendor_boot_a.img` 刷回。

## 进 TWRP 后验证

1. **屏幕是否显示 TWRP UI**（这是 DRM legacy 补丁是否生效的直接证据）；
2. `adb devices` 能看到设备（TWRP 默认开 adbd）；
3. 触摸是否可用；
4. 终端里检查：
   ```bash
   ls -l /dev/dri/card0
   dmesg | grep -iE "sprd-drm|drm" | tail -20
   ls /system_root /vendor /product /data
   cat /proc/mounts | grep -E "system|vendor|data"
   ```
5. 日志：`/tmp/recovery.log`（TWRP 界面 Advanced → Log，或 `adb pull /tmp/recovery.log`）。

## 排错对照表

| 现象 | 可能原因 | 处理 |
|---|---|---|
| 卡 OEM logo，无 USB | ①DRM 补丁没生效 ②ramdisk 没换 ③vendor_boot 没刷对槽 | 确认 `graphics_drm.cpp` 里没有 `drmModeAtomicCommit`；确认刷的是 `vendor_boot_<slot>` 且槽位正确 |
| 黑屏但 adb 通 | `sprd-drm.ko` 没加载 / 分辨率不对 | `dmesg | grep -i sprd`；检查 `init.recovery.ums9230_1h10.rc` 的 insmod 是否被执行（`dmesg | grep insmod`） |
| 触摸无反应 | 触摸驱动未加载（可能是模块） | `lsmod`、`dmesg | grep -i touch`；把对应 .ko 加进 ramdisk 并 insmod |
| 花屏/偏移 | pixel format 不对 | 改 `TARGET_RECOVERY_PIXEL_FORMAT`（RGBX_8888 / ABGR_8888）再编 |
| 无法挂载 /data | FBE 加密，TWRP 未启用 crypto | 先保证能挂载 /system、/vendor；解密另做（需要 vendor keymaster 库） |
| 无法挂载 /system | 逻辑分区未启用 | 确认 `TW_INCLUDE_LOGICAL := true`，fstab 里 `logical;slotselect` |

## 回滚

```bash
fastboot flash vendor_boot_a vendor_boot_a.img
fastboot reboot
```
