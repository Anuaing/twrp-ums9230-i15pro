# TWRP product for Unisoc UMS9230 (T616), Freeme 5G i15Pro
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)

$(call inherit-product, device/unisoc/ums9230_i15pro/device.mk)
$(call inherit-product, vendor/twrp/config/common.mk)

PRODUCT_DEVICE := ums9230_i15pro
PRODUCT_NAME := twrp_ums9230_i15pro
PRODUCT_BRAND := 5G
PRODUCT_MODEL := i15Pro
PRODUCT_MANUFACTURER := 5G

PRODUCT_GMS_CLIENTID_BASE := android-unisoc

PRODUCT_BUILD_PROP_OVERRIDES += \
    PRIVATE_BUILD_DESC="ums9230_1h10-user 13 TP1A.220624.014 2401231630 release-keys"

BUILD_FINGERPRINT := 5G/Freeme/i15Pro:13/TP1A.220624.014/2401231630:user/release-keys

TW_DEVICE_VERSION := ums9230_i15pro
