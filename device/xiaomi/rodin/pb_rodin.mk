#
# PitchBlack Recovery Project (PBRP) product for rodin.
# Device: POCO X7 Pro / Redmi Turbo 4 (MediaTek MT6899)
#
# SPDX-License-Identifier: Apache-2.0
#

$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base.mk)
$(call inherit-product, device/xiaomi/rodin/device.mk)
$(call inherit-product, vendor/pb/config/common.mk)

PRODUCT_DEVICE := rodin
PRODUCT_NAME := pb_rodin
PRODUCT_BRAND := Redmi
PRODUCT_MODEL := 24129RT7CC
PRODUCT_MANUFACTURER := Xiaomi
PRODUCT_RELEASE_NAME := Redmi Turbo 4
PRODUCT_GMS_CLIENTID_BASE := android-xiaomi

BOARD_VENDOR := xiaomi
TARGET_VENDOR := xiaomi
PB_CODE := rodin

# Keep 34 on PBRP android-14.0 (BOARD_SYSTEMSDK_VERSIONS=34 rejects 35 in config.mk:835).
PRODUCT_SHIPPING_API_LEVEL := 34

BUILD_FINGERPRINT := POCO/rodin_global/rodin:15/AP3A.240905.015.A2/OS3.0.302.0.WOJMIXM:user/release-keys
PRIVATE_BUILD_DESC := rodin_global-user 15 AP3A.240905.015.A2 OS3.0.302.0.WOJMIXM release-keys

PRODUCT_BUILD_PROP_OVERRIDES += \
    TARGET_DEVICE=rodin \
    PRODUCT_NAME=rodin \
    PRIVATE_BUILD_DESC="$(PRIVATE_BUILD_DESC)"
