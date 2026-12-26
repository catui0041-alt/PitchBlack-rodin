#!/usr/bin/env bash
# Recovery build environment for rodin (PitchBlack Recovery Project).
# Sourced by build/envsetup.sh; keep it side-effect free.

export ALLOW_MISSING_DEPENDENCIES=true
export LC_ALL=C

# Only matters on older envsetup; harmless on newer trees.
add_lunch_combo pb_rodin-eng 2>/dev/null || true

# PBRP build metadata.
if [ -f "${PWD}/vendor/pb/config/common.mk" ]; then
    export PB_MAINTAINER=nader
fi
