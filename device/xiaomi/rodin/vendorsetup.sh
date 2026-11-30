#!/usr/bin/env bash
# Recovery build environment for rodin (OrangeFox and PBRP).
# Sourced by build/envsetup.sh; keep it side-effect free.

export ALLOW_MISSING_DEPENDENCIES=true
export LC_ALL=C

# Only matters on the older envsetup; harmless on newer trees.
add_lunch_combo pb_rodin-eng 2>/dev/null || true
add_lunch_combo twrp_rodin-bp2a-eng 2>/dev/null || true

# OrangeFox-specific environment. Gate on the OrangeFox common config so a
# PBRP checkout is never given FOX_* values it does not consume. These are
# build-time switches only; they do not enable a runtime service.
if [ -f "${PWD}/vendor/twrp/config/common.mk" ]; then
    export FOX_BUILD_DEVICE=rodin
    export FOX_AB_DEVICE=1
    export FOX_VIRTUAL_AB_DEVICE=1
    export OF_USE_LZ4_COMPRESSION=1
fi
