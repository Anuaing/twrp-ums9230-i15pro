# 分区与恢复布局（从原厂镜像 + fastboot 实测）

来源：`vendor_boot_a.img` 的 vendor ramdisk（`system/etc/recovery.fstab`、`prop.default`、`modules.load.recovery`）、
`fastboot getvar all`（2026-11-29，unlocked，current-slot a，slot-count 2）。
原始文件已存到本目录的 `stock-recovery.fstab` / `stock-prop.default` / `modules.load.recovery`。

## fastboot 实测的关键分区

| 分区 | 大小 | 备注 |
|---|---|---|
| `boot_a/b` | 0x4000000（64MB） | kernel + 原厂 ramdisk |
| `init_boot_a/b` | 0x800000（8MB） | A13 GKI 的 generic ramdisk |
| `vendor_boot_a/b` | 0x6400000（100MB） | **recovery ramdisk 在这里 → TWRP 打这里** |
| `dtbo_a/b`、`dtb_a/b` | 8MB | DTBO / dtb |
| `super` | 0x15E000000（≈5.5GB） | dynamic partitions 容器 |
| `userdata` | ≈55GB | |
| `metadata`、`cache` | 64MB / 64MB | |
| `vbmeta`、`vbmeta_system`、`vbmeta_vendor`、`vbmeta_product`、`vbmeta_odm`、`vbmeta_system_ext` | 1MB | AVB |
| 其它 | | `spl`、`uboot`、`sml`、`trustos`、`teecfg`、`l_*dsp`、`l_modem`、`l_*nv`、`wcnmodem`、`gnssmodem`、`pm_sys`、`misc`、`persist`、`logo`、`fbootlogo`、`prodnv`、`miscdata`、`sysdumpdb`、`blackbox`、`hypervsior`、`common_rs1/2`、`avbmeta_rs` |


## 布局

- A/B + **dynamic partitions**（`ro.boot.dynamic_partitions=true`），system/system_ext/product/vendor/odm/vendor_dlkm 都是逻辑分区。
- **没有 recovery 分区**：recovery 就是 vendor_boot 里 vendor ramdisk 的 `/system/bin/recovery`。
- 所以 TWRP = 替换 vendor_boot 的 vendor ramdisk（kernel 仍用 boot.img 里的原厂 5.4.210）。

## 物理分区（by-name）

```
spl/spl_bk (mmcblk0boot0/1), uboot, sml, trustos, teecfg,
vbmeta, vbmeta_system, vbmeta_vendor, dtbo,
l_ldsp l_gdsp l_agdsp l_cdsp l_modem, l_fixnv1 l_fixnv2 l_deltanv l_runtimenv1 l_runtimenv2,
wcnmodem, gnssmodem, pm_sys, misc, boot, vendor_boot,
persist, logo, fbootlogo, metadata, userdata, cache, prodnv, mmcblk1p1(SD)
```

## vendor_boot v4 头（原厂）

| 字段 | 值 |
|---|---|
| page_size | 4096 |
| kernel_addr | 0x8000 |
| ramdisk_addr | 0x5400000 |
| tags_addr | 0x100 |
| dtb_addr | 0x1f00000 |
| dtb_size | 122771（DTBO 格式） |
| cmdline | `console=ttyS1,115200n8 buildvariant=user` |
| vendor_ramdisk_size | 22,870,380（LZ4 legacy frame） |
| ramdisk table | 1 项，type=1（platform），name 空，board_id 全 0 |
| bootconfig | 0 |

## recovery 相关文件（都来自 vendor ramdisk）

- `system/bin/recovery`（2.15MB）
- `system/bin/init`、`system/bin/sh`、toybox、adbd、charger…
- `system/etc/recovery.fstab`、`system/etc/recovery.tmpfsdata.fstab`
- `init.recovery.common.rc`
- `lib/modules/*.ko`（143 个，vermagic `5.4.210 SMP preempt mod_unload modversions aarch64`）+ `modules.load.recovery`
- `sepolicy`、`plat_*_contexts`、`prop.default`
- `first_stage_ramdisk/fstab.ums9230_*`（first-stage 挂载表）

## 显示/触摸要点

- 显示：`sprd-drm.ko` **是模块**（依赖 `apsys-dvfs, trusty, trusty-ipc, lcdbias_ocp2131, unisoc-iommu, sprd-gsp`），
  TWRP 必须在 init 里按顺序 insmod，否则只能看到 U-Boot logo 帧。
- 屏幕：`lcd_ft8006s_hdplus1600`，`lcd_size=1600x720`，density 320 → TWRP 用 720x1600 竖屏。
- 触摸：模块列表里没有独立触摸驱动（应内置内核），TWRP 直接读 `/dev/input/event*`。
