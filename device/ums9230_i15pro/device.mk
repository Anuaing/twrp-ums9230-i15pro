# Device config — Unisoc UMS9230 (T616), Freeme 5G i15Pro
LOCAL_PATH := device/unisoc/ums9230_i15pro

# TWRP 的 device/*/recovery/root 会自动合并进 ramdisk；
# 这里再用 PRODUCT_COPY_FILES 显式复制一份，保证在 minimal manifest 下也一定进 ramdisk。
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/recovery/root/init.recovery.ums9230_1h10.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.ums9230_1h10.rc \
    $(LOCAL_PATH)/recovery/root/init.recovery.common.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.common.rc \
    $(LOCAL_PATH)/recovery/root/ueventd.ums9230_1h10.rc:$(TARGET_COPY_OUT_RECOVERY)/root/ueventd.ums9230_1h10.rc

# 需要进 recovery 的基础工具。
# 注意：adbd 是 host 模块（PRODUCT_HOST_PACKAGES），TWRP 的 recovery 构建会自己加 adbd.recovery，
# 这里千万不要写 adbd，否则 build/make/core/main.mk 会报 "Host modules should be in PRODUCT_HOST_PACKAGES"。
PRODUCT_PACKAGES += \
    toybox \
    mke2fs \
    e2fsck \
    fsck.f2fs \
    make_f2fs

TW_EXTRA_LANGUAGES := true
TW_INCLUDE_RESETPROP := true
TW_INCLUDE_LIBRESETPROP := true
