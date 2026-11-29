# 刷机与验证

## 0.（可选）先验证 vendor_boot 打包工具本身

`work/vendor_boot_test_repack.img` 是把**原厂 vendor ramdisk 原样**重新打包出来的（LZ4 改成 stored blocks，
header/dtb/cmdline 都取自原厂）。把它刷到**非活动槽**，如果系统/原厂 recovery 表现和原来一样，
就说明我们的 vendor_boot 打包链路是正确的 —— 之后再换 TWRP ramdisk 时，出问题就可以排除打包因素。

```bash
fastboot flash vendor_boot_b work/vendor_boot_test_repack.img
fastboot --set-active=b && fastboot reboot
# 确认能正常开机/进 recovery 后切回：
fastboot --set-active=a && fastboot reboot
```

（该镜像 52MB，header 里的 ramdisk 是未压缩的 LZ4 stored 块；如果这一步就起不来，先别刷 TWRP 版，把现象发我。）

## 前置

- Bootloader 已解锁（这台在跑 GSI + FolkPatch，已解锁）。
- 原厂 `vendor_boot_a.img` 已在项目根目录；**刷之前先把另一个槽的 vendor_boot 也备份**：
  ```bash
  adb shell su -c "dd if=/dev/block/by-name/vendor_boot_b of=/sdcard/vendor_boot_b.img"
  adb pull /sdcard/vendor_boot_b.img .
  ```
  （A/B 机型，`/dev/block/by-name/vendor_boot_<slot>`；确认路径可用 `ls -l /dev/block/by-name | grep vendor_boot`）

## 第一次测试：刷非活动槽

```bash
fastboot getvar current-slot          # 例如 a
# 我们做出来的镜像默认按 a 槽的原厂参数（ramdisk_addr/cmdline 与槽无关，两个槽通用）
fastboot flash vendor_boot_b work/vendor_boot_twrp.img
fastboot --set-active=b
fastboot reboot recovery              # 或 fastboot reboot 后按组合键
```

> 如果切槽后系统/GSI 起不来（另一槽可能是旧系统），进 fastboot 切回：`fastboot --set-active=a`。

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
fastboot --set-active=a                     # 回到原槽
fastboot flash vendor_boot_b vendor_boot_b.img   # 把原厂 vendor_boot 刷回去
fastboot reboot
```
