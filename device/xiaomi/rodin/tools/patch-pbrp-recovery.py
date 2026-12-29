#!/usr/bin/env python3
"""Apply the rodin recovery source fixes to a PBRP android-14.0 source checkout.

Anchors are verified against upstream PitchBlackRecoveryProject android-14.0:
  - system/core/init/first_stage_init.cpp
  - build/soong/ui/build/soong.go
  - bootable/recovery/etc/init.rc
  - bootable/recovery/Android.mk
  - bootable/recovery/libtar/Android.mk
  - system/logging/logd/main.cpp
  - system/vold/Android.bp
  - system/vold/Weaver1.h
  - system/vold/Weaver1.cpp
  - system/vold/KeyUtil.cpp
  - system/vold/FsCrypt.cpp
  - system/vold/KeyStorage.cpp
  - system/vold/Keystore.cpp
  - system/vold/Decrypt.cpp

Every patch is idempotent and fails fast with a clear error if an expected
anchor is missing.

Usage: python3 patch-pbrp-recovery.py <PBRP source root>
"""
from __future__ import annotations

import sys
from pathlib import Path


class PatchError(RuntimeError):
    """Raised when a required PBRP source anchor does not match."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise PatchError(message)


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise PatchError(f"{label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def patch_first_stage_modules(source_root: Path) -> None:
    """Use exact match first, else strict stock Android 15 GKI KMI fallback."""
    path = source_root / "system/core/init/first_stage_init.cpp"
    text = path.read_text(encoding="utf-8")

    helper_marker = "rodin_is_stock_gki_kmi"
    if helper_marker not in text:
        if "#include <string.h>" not in text:
            text = replace_once(
                text,
                "#include <stdlib.h>\n",
                "#include <stdlib.h>\n#include <string.h>\n",
                "first_stage_init.cpp string.h include",
            )
        old_fn = "    while ((entry = readdir(base_dir.get()))) {\n"
        new_fn = (
            "    // rodin: accept only stock Android 15 GKI releases matching\n"
            "    // <maj>.<min>.<patch>-android15-8-g<hex>(-ab<digits>)?(-4k)? so custom\n"
            "    // kernels such as -Yuki- or -kana-vane-hota- never load wrong first-stage\n"
            "    // modules from a mismatched GKI subdirectory.\n"
            "    auto rodin_is_stock_gki_kmi = [](const char* rel) -> bool {\n"
            '        const char* tag = strstr(rel, "-android15-8-g");\n'
            "        if (!tag) return false;\n"
            "        const char* p = tag + 14;\n"
            "        const char* hex_start = p;\n"
            "        while ((*p >= '0' && *p <= '9') || (*p >= 'a' && *p <= 'f')) ++p;\n"
            "        if (p == hex_start) return false;\n"
            '        if (strncmp(p, "-ab", 3) == 0) {\n'
            "            p += 3;\n"
            "            const char* dig_start = p;\n"
            "            while (*p >= '0' && *p <= '9') ++p;\n"
            "            if (p == dig_start) return false;\n"
            "        }\n"
            '        return *p == \'\\0\' || strcmp(p, "-4k") == 0;\n'
            "    };\n"
            "\n" + old_fn
        )
        text = replace_once(text, old_fn, new_fn, "first_stage_init.cpp stock GKI helper")

    marker = "rodin: a full release name such as 6.6.118-android15-8"
    if marker not in text:
        old = (
            "        int dir_major, dir_minor;\n"
            '        if (sscanf(entry->d_name, "%d.%d", &dir_major, &dir_minor) != 2 || dir_major != major ||\n'
            "            dir_minor != minor) {\n"
            "            continue;\n"
            "        }\n"
            "        module_dirs.emplace_back(entry->d_name);\n"
        )
        new = (
            "        int dir_major = 0, dir_minor = 0, version_end = 0;\n"
            '        if (sscanf(entry->d_name, "%d.%d%n", &dir_major, &dir_minor, &version_end) != 2 ||\n'
            "            dir_major != major || dir_minor != minor) {\n"
            "            continue;\n"
            "        }\n"
            "        // rodin: a full release name such as 6.6.118-android15-8-...-4k is only\n"
            "        // safe as a fallback when both the running kernel and directory share\n"
            "        // the stock Android 15 GKI KMI contract and dir_patch <= run_patch.\n"
            "        // Custom kernels still strictly require an exact uname -r match.\n"
            "        const char next = entry->d_name[version_end];\n"
            "        if (next == '.' || (next >= '0' && next <= '9')) {\n"
            "            int run_maj = 0, run_min = 0, run_patch = -1;\n"
            "            int dir_patch = -1;\n"
            "            bool gki_compat = rodin_is_stock_gki_kmi(uts.release) &&\n"
            "                              rodin_is_stock_gki_kmi(entry->d_name) &&\n"
            '                              sscanf(uts.release, "%d.%d.%d", &run_maj, &run_min, &run_patch) == 3 &&\n'
            '                              sscanf(entry->d_name, "%d.%d.%d", &dir_major, &dir_minor, &dir_patch) == 3 &&\n'
            "                              dir_patch >= 0 && dir_patch <= run_patch;\n"
            "            if (!gki_compat) {\n"
            '                LOG(INFO) << "Skipping release-specific kernel module dir " << entry->d_name\n'
            '                          << " for kernel " << uts.release;\n'
            "                continue;\n"
            "            }\n"
            '            LOG(INFO) << "Accepting GKI KMI fallback dir " << entry->d_name\n'
            '                      << " for kernel " << uts.release;\n'
            "        }\n"
            "        module_dirs.emplace_back(entry->d_name);\n"
        )
        text = replace_once(text, old, new, "first_stage_init.cpp module dir fallback")
    elif "rodin_is_stock_gki_kmi(uts.release)" not in text:
        old_check = (
            '            bool gki_compat = strstr(uts.release, "-android15-8-") != nullptr &&\n'
            '                              strstr(entry->d_name, "-android15-8-") != nullptr &&\n'
        )
        new_check = (
            "            bool gki_compat = rodin_is_stock_gki_kmi(uts.release) &&\n"
            "                              rodin_is_stock_gki_kmi(entry->d_name) &&\n"
        )
        text = replace_once(text, old_check, new_check, "first_stage_init.cpp tighten GKI check")

    sort_marker = "rodin: prefer the highest compatible patchlevel"
    if sort_marker not in text:
        old_sort = "    std::sort(module_dirs.begin(), module_dirs.end());\n"
        new_sort = (
            "    // rodin: prefer the highest compatible patchlevel first (e.g. 6.6.143 -> 6.6.118 -> 6.6.89).\n"
            "    std::sort(module_dirs.begin(), module_dirs.end(),\n"
            "              [](const std::string& a, const std::string& b) {\n"
            "                  int am = 0, an = 0, ap = -1, bm = 0, bn = 0, bp = -1;\n"
            '                  sscanf(a.c_str(), "%d.%d.%d", &am, &an, &ap);\n'
            '                  sscanf(b.c_str(), "%d.%d.%d", &bm, &bn, &bp);\n'
            "                  if (ap != bp) return ap > bp;\n"
            "                  return a < b;\n"
            "              });\n"
        )
        text = replace_once(text, old_sort, new_sort, "first_stage_init.cpp module dir sort")

    require(helper_marker in text, "first_stage_init.cpp missing stock GKI helper after patch")
    require("rodin_is_stock_gki_kmi(uts.release)" in text, "first_stage_init.cpp missing strict GKI check")
    require(sort_marker in text, "first_stage_init.cpp missing patchlevel sort comparator after patch")
    path.write_text(text, encoding="utf-8")


def patch_soong_gomemlimit(source_root: Path) -> None:
    """Forward GOMEMLIMIT to soong_build, which bootstrap ninja starts with env -i."""
    path = source_root / "build/soong/ui/build/soong.go"
    text = path.read_text(encoding="utf-8")

    marker = 'invocationEnv["GOMEMLIMIT"] = v'
    if marker not in text:
        old = (
            '\t\tinvocationEnv["GODEBUG"] = "asyncpreemptoff=1"\n'
            "\t}\n"
            "\n"
            "\tvar allArgs []string\n"
        )
        new = (
            '\t\tinvocationEnv["GODEBUG"] = "asyncpreemptoff=1"\n'
            "\t}\n"
            '\t// soong_build is started with "env -i", so the Go runtime\'s memory limit has to be\n'
            "\t// passed explicitly.\n"
            '\tif v, ok := pb.config.Environment().Get("GOMEMLIMIT"); ok {\n'
            '\t\tinvocationEnv["GOMEMLIMIT"] = v\n'
            "\t}\n"
            "\n"
            "\tvar allArgs []string\n"
        )
        text = replace_once(text, old, new, "soong.go GOMEMLIMIT forwarding")

    require(marker in text, "soong.go missing GOMEMLIMIT forwarding after patch")
    path.write_text(text, encoding="utf-8")


def patch_usb_mtp_adb_fallback(source_root: Path) -> None:
    """Keep ADB alive when PBRP requests sys.usb.config=mtp,adb."""
    path = source_root / "bootable/recovery/etc/init.rc"
    text = path.read_text(encoding="utf-8")

    marker = "rodin: fallback mtp,adb to ffs.adb"
    if marker not in text:
        old = (
            "on property:sys.usb.config=adb && property:sys.usb.ffs.ready=1 && property:sys.usb.configfs=1\n"
            "    write /config/usb_gadget/g1/idProduct 0xD001\n"
            '    write /config/usb_gadget/g1/configs/b.1/strings/0x409/configuration "adb"\n'
            "    symlink /config/usb_gadget/g1/functions/ffs.adb /config/usb_gadget/g1/configs/b.1/f1\n"
            "    write /config/usb_gadget/g1/UDC ${sys.usb.controller}\n"
            "    setprop sys.usb.state ${sys.usb.config}\n"
        )
        new = old + (
            "\n"
            "# rodin: fallback mtp,adb to ffs.adb so Enable_MTP() never leaves adbd stopped\n"
            "# and UDC unbound (PBRP android-14.0 recovery has no ffs.mtp trigger).\n"
            "on property:sys.usb.config=mtp,adb\n"
            "    start adbd\n"
            "\n"
            "on property:sys.usb.config=mtp,adb && property:sys.usb.ffs.ready=1 && property:sys.usb.configfs=1\n"
            "    write /config/usb_gadget/g1/idProduct 0xD001\n"
            '    write /config/usb_gadget/g1/configs/b.1/strings/0x409/configuration "adb"\n'
            "    symlink /config/usb_gadget/g1/functions/ffs.adb /config/usb_gadget/g1/configs/b.1/f1\n"
            "    write /config/usb_gadget/g1/UDC ${sys.usb.controller}\n"
            "    setprop sys.usb.state adb\n"
        )
        text = replace_once(text, old, new, "etc/init.rc mtp,adb fallback trigger")

    require(marker in text, "etc/init.rc missing mtp,adb fallback marker after patch")
    require("on property:sys.usb.config=mtp,adb\n" in text, "etc/init.rc missing mtp,adb start adbd")
    path.write_text(text, encoding="utf-8")


def patch_logd_nonfatal_sched(source_root: Path) -> None:
    """Prevent logd SIGABRT crash loop when recovery lacks cgroup.rc/SCHED_SP_BACKGROUND."""
    path = source_root / "system/logging/logd/main.cpp"
    text = path.read_text(encoding="utf-8")

    marker = "PLOG(WARNING) << \"failed to set background scheduling policy\";"
    if marker not in text:
        old = '        PLOG(FATAL) << "failed to set background scheduling policy";\n'
        new = '        PLOG(WARNING) << "failed to set background scheduling policy";\n'
        text = replace_once(text, old, new, "logd/main.cpp non-fatal set_sched_policy")

    require(marker in text, "logd/main.cpp missing non-fatal set_sched_policy after patch")
    path.write_text(text, encoding="utf-8")


def patch_weaver_timeout(source_root: Path) -> None:
    """Add AIDL IWeaver V2 client support + /dev/p73 guard + 5s bounded wait.

    rodin's NXP Weaver HAL registers AIDL android.hardware.weaver.IWeaver/default
    (version 2), not HIDL weaver@1.0. Link android.hardware.weaver-V2-ndk in
    libvold, recovery, and libtar, query AIDL first when declared in VINTF, and
    fall back to bounded HIDL weaver@1.0 lookup.
    """
    # 1. system/vold/Android.bp
    vold_bp = source_root / "system/vold/Android.bp"
    text = vold_bp.read_text(encoding="utf-8")
    if '"android.hardware.weaver-V2-ndk"' not in text:
        old = '        "android.hardware.security.keymint-V3-ndk",\n'
        new = old + '        "android.hardware.weaver-V2-ndk",\n'
        text = replace_once(text, old, new, "system/vold/Android.bp weaver-V2-ndk")
    require('"android.hardware.weaver-V2-ndk"' in text, "vold Android.bp missing weaver-V2-ndk")
    vold_bp.write_text(text, encoding="utf-8")

    # 2. bootable/recovery/Android.mk
    rec_mk = source_root / "bootable/recovery/Android.mk"
    text = rec_mk.read_text(encoding="utf-8")
    if "android.hardware.weaver-V2-ndk" not in text:
        old = "        android.hardware.weaver@1.0 \\\n"
        new = old + "        android.hardware.weaver-V2-ndk \\\n"
        text = replace_once(text, old, new, "bootable/recovery/Android.mk weaver-V2-ndk")
    require("android.hardware.weaver-V2-ndk" in text, "recovery Android.mk missing weaver-V2-ndk")
    rec_mk.write_text(text, encoding="utf-8")

    # 3. bootable/recovery/libtar/Android.mk
    tar_mk = source_root / "bootable/recovery/libtar/Android.mk"
    text = tar_mk.read_text(encoding="utf-8")
    if "android.hardware.weaver-V2-ndk" not in text:
        old = "        android.hardware.weaver@1.0 \\\n"
        new = old + "        android.hardware.weaver-V2-ndk \\\n"
        text = replace_once(text, old, new, "bootable/recovery/libtar/Android.mk weaver-V2-ndk")
    require("android.hardware.weaver-V2-ndk" in text, "libtar Android.mk missing weaver-V2-ndk")
    tar_mk.write_text(text, encoding="utf-8")

    # 4. system/vold/Weaver1.h
    header = source_root / "system/vold/Weaver1.h"
    text = header.read_text(encoding="utf-8")
    if "<aidl/android/hardware/weaver/IWeaver.h>" not in text:
        old_inc = "#include <android/hardware/weaver/1.0/IWeaver.h>\n"
        new_inc = old_inc + "#include <aidl/android/hardware/weaver/IWeaver.h>\n"
        text = replace_once(text, old_inc, new_inc, "Weaver1.h AIDL include")
        old_bool = "\t\texplicit operator bool() { return mDevice.get() != nullptr; }\n"
        new_bool = "\t\texplicit operator bool() { return mAidlDevice != nullptr || mDevice.get() != nullptr; }\n"
        text = replace_once(text, old_bool, new_bool, "Weaver1.h operator bool")
        old_mem = (
            "\t\tsp<hardware::weaver::V1_0::IWeaver> mDevice;\n"
            "\t\thardware::weaver::V1_0::WeaverConfig config;\n"
        )
        new_mem = (
            "\t\tsp<hardware::weaver::V1_0::IWeaver> mDevice;\n"
            "\t\tstd::shared_ptr<::aidl::android::hardware::weaver::IWeaver> mAidlDevice;\n"
            "\t\thardware::weaver::V1_0::WeaverConfig config;\n"
            "\t\t::aidl::android::hardware::weaver::WeaverConfig aidlConfig;\n"
        )
        text = replace_once(text, old_mem, new_mem, "Weaver1.h AIDL members")
    require("mAidlDevice" in text, "Weaver1.h missing mAidlDevice after patch")
    header.write_text(text, encoding="utf-8")

    # 5. system/vold/Weaver1.cpp
    path = source_root / "system/vold/Weaver1.cpp"
    text = path.read_text(encoding="utf-8")

    marker = "rodin: bounded AIDL/HIDL Weaver lookup"
    if marker not in text:
        if "#include <android/binder_manager.h>" not in text:
            text = replace_once(
                text,
                "#include <android/hardware/weaver/1.0/IWeaver.h>\n",
                "#include <android/binder_manager.h>\n"
                "#include <android/hardware/weaver/1.0/IWeaver.h>\n"
                "#include <aidl/android/hardware/weaver/IWeaver.h>\n",
                "Weaver1.cpp AIDL includes",
            )
        if "#include <unistd.h>" not in text:
            text = replace_once(
                text,
                "#include <iostream>\n",
                "#include <iostream>\n#include <stdio.h>\n#include <unistd.h>\n",
                "Weaver1.cpp stdio+unistd include",
            )
        old_ctor = (
            "Weaver::Weaver() {\n"
            "\tmDevice = ::android::hardware::weaver::V1_0::IWeaver::getService();\n"
            "\tGottenConfig = false;\n"
            "}\n"
        )
        new_ctor = (
            "Weaver::Weaver() {\n"
            "\t// rodin: bounded AIDL/HIDL Weaver lookup (5s) gated by /dev/p73 so\n"
            "\t// AIDL android.hardware.weaver.IWeaver/default (v2) works cleanly while\n"
            "\t// missing p73/nxp_i2c fails fast instead of hanging decryption.\n"
            "\tmAidlDevice = nullptr;\n"
            "\tmDevice = nullptr;\n"
            '\tif (access("/dev/p73", F_OK) == 0) {\n'
            "\t\tconst std::string instance =\n"
            '\t\t\tstd::string(::aidl::android::hardware::weaver::IWeaver::descriptor) + "/default";\n'
            "\t\tif (AServiceManager_isDeclared(instance.c_str())) {\n"
            "\t\t\tfor (int attempt = 0; attempt < 50; ++attempt) {\n"
            "\t\t\t\tAIBinder* binder = AServiceManager_checkService(instance.c_str());\n"
            "\t\t\t\tif (binder != nullptr) {\n"
            "\t\t\t\t\tmAidlDevice = ::aidl::android::hardware::weaver::IWeaver::fromBinder(\n"
            "\t\t\t\t\t\tndk::SpAIBinder(binder));\n"
            "\t\t\t\t\tbreak;\n"
            "\t\t\t\t}\n"
            "\t\t\t\tusleep(100000);\n"
            "\t\t\t}\n"
            "\t\t\tif (mAidlDevice == nullptr) {\n"
            '\t\t\t\tprintf("AIDL weaver %s declared but unavailable\\n", instance.c_str());\n'
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tif (mAidlDevice == nullptr) {\n"
            "\t\t\tfor (int attempt = 0; attempt < 50; ++attempt) {\n"
            "\t\t\t\tmDevice = ::android::hardware::weaver::V1_0::IWeaver::tryGetService();\n"
            "\t\t\t\tif (mDevice != nullptr) break;\n"
            "\t\t\t\tusleep(100000);\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t}\n"
            "\tGottenConfig = false;\n"
            "}\n"
        )
        text = replace_once(text, old_ctor, new_ctor, "Weaver1.cpp AIDL+HIDL ctor")

        old_cfg = (
            "\tif (GottenConfig)\n"
            "\t\treturn true;\n"
            "\n"
            "\tWeaverStatus status;\n"
        )
        new_cfg = (
            "\tif (GottenConfig)\n"
            "\t\treturn true;\n"
            "\n"
            "\tif (mAidlDevice != nullptr) {\n"
            "\t\tauto r = mAidlDevice->getConfig(&aidlConfig);\n"
            "\t\tif (r.isOk()) {\n"
            "\t\t\tGottenConfig = true;\n"
            "\t\t\treturn true;\n"
            "\t\t}\n"
            "\t\treturn false;\n"
            "\t}\n"
            "\n"
            "\tif (mDevice == nullptr)\n"
            "\t\treturn false;\n"
            "\n"
            "\tWeaverStatus status;\n"
        )
        text = replace_once(text, old_cfg, new_cfg, "Weaver1.cpp GetConfig AIDL+null guard")

        text = replace_once(
            text,
            "bool Weaver::GetSlots(uint32_t* slots) {\n"
            "\tif (!GetConfig())\n"
            "\t\treturn false;\n"
            "\t*slots = config.slots;\n"
            "\treturn true;\n"
            "}\n",
            "bool Weaver::GetSlots(uint32_t* slots) {\n"
            "\tif (!GetConfig())\n"
            "\t\treturn false;\n"
            "\tif (mAidlDevice != nullptr) {\n"
            "\t\t*slots = static_cast<uint32_t>(aidlConfig.slots);\n"
            "\t\treturn true;\n"
            "\t}\n"
            "\t*slots = config.slots;\n"
            "\treturn true;\n"
            "}\n",
            "Weaver1.cpp GetSlots AIDL",
        )
        text = replace_once(
            text,
            "bool Weaver::GetKeySize(uint32_t* keySize) {\n"
            "\tif (!GetConfig())\n"
            "\t\treturn false;\n"
            "\t*keySize = config.keySize;\n"
            "\treturn true;\n"
            "}\n",
            "bool Weaver::GetKeySize(uint32_t* keySize) {\n"
            "\tif (!GetConfig())\n"
            "\t\treturn false;\n"
            "\tif (mAidlDevice != nullptr) {\n"
            "\t\t*keySize = static_cast<uint32_t>(aidlConfig.keySize);\n"
            "\t\treturn true;\n"
            "\t}\n"
            "\t*keySize = config.keySize;\n"
            "\treturn true;\n"
            "}\n",
            "Weaver1.cpp GetKeySize AIDL",
        )
        text = replace_once(
            text,
            "bool Weaver::GetValueSize(uint32_t* valueSize) {\n"
            "\tif (!GetConfig())\n"
            "\t\treturn false;\n"
            "\t*valueSize = config.valueSize;\n"
            "\treturn true;\n"
            "}\n",
            "bool Weaver::GetValueSize(uint32_t* valueSize) {\n"
            "\tif (!GetConfig())\n"
            "\t\treturn false;\n"
            "\tif (mAidlDevice != nullptr) {\n"
            "\t\t*valueSize = static_cast<uint32_t>(aidlConfig.valueSize);\n"
            "\t\treturn true;\n"
            "\t}\n"
            "\t*valueSize = config.valueSize;\n"
            "\treturn true;\n"
            "}\n",
            "Weaver1.cpp GetValueSize AIDL",
        )
        old_verify = (
            "\tconst auto readRet = mDevice->read(slot, key, [&](WeaverReadStatus s, WeaverReadResponse r) {\n"
        )
        new_verify = (
            "\tif (mAidlDevice != nullptr) {\n"
            "\t\t::aidl::android::hardware::weaver::WeaverReadResponse rep;\n"
            "\t\tauto r = mAidlDevice->read(static_cast<int32_t>(slot), key, &rep);\n"
            "\t\tif (r.isOk() && rep.status == ::aidl::android::hardware::weaver::WeaverReadStatus::OK && rep.timeout == 0) {\n"
            "\t\t\t*payload = rep.value;\n"
            "\t\t\treturn true;\n"
            "\t\t}\n"
            '\t\tprintf("AIDL weaver read failed: status=%d timeout=%lld\\n",\n'
            "\t\t       static_cast<int>(rep.status), static_cast<long long>(rep.timeout));\n"
            "\t\treturn false;\n"
            "\t}\n"
            "\tif (mDevice == nullptr)\n"
            "\t\treturn false;\n"
            "\tconst auto readRet = mDevice->read(slot, key, [&](WeaverReadStatus s, WeaverReadResponse r) {\n"
        )
        text = replace_once(text, old_verify, new_verify, "Weaver1.cpp WeaverVerify AIDL")

    require(marker in text, "Weaver1.cpp missing bounded AIDL/HIDL marker after patch")
    require('access("/dev/p73", F_OK) == 0' in text, "Weaver1.cpp missing /dev/p73 guard")
    require("mAidlDevice->read(" in text, "Weaver1.cpp missing AIDL read")
    require("IWeaver::getService()" not in text, "Weaver1.cpp still calls unbounded getService")
    path.write_text(text, encoding="utf-8")


def patch_vold_decrypt_fixes(source_root: Path) -> None:
    """Fix PBRP android-14.0 FBE/Keystore2/Weaver decrypt crashes and false failures."""
    # 1. system/vold/KeyUtil.cpp: non-fatal installProvisioningKey + print errno
    #    Proven in logs.zip: FS_IOC_ADD_ENCRYPTION_KEY succeeded at 41.223s
    #    (storage.xml decrypted via hctr2_base at 43.266s), yet PBRP failed
    #    installProvisioningKey(), flipped to wrappedkey, and hit MITEE cmd 24 -33.
    keyutil = source_root / "system/vold/KeyUtil.cpp"
    text = keyutil.read_text(encoding="utf-8")
    if "rodin: ignoring installProvisioningKey failure" not in text:
        if "#include <string.h>" not in text:
            text = replace_once(
                text,
                "#include <fcntl.h>\n",
                "#include <fcntl.h>\n#include <stdio.h>\n#include <string.h>\n",
                "KeyUtil.cpp stdio+string.h include",
            )
        old_ioctl = (
            "    if (ioctl(fd, FS_IOC_ADD_ENCRYPTION_KEY, arg) != 0) {\n"
            '        PLOG(ERROR) << "Failed to install fscrypt key to " << mountpoint;\n'
            "        return false;\n"
            "    }\n"
        )
        new_ioctl = (
            "    if (ioctl(fd, FS_IOC_ADD_ENCRYPTION_KEY, arg) != 0) {\n"
            "        int saved_errno = errno;\n"
            '        printf("rodin: FS_IOC_ADD_ENCRYPTION_KEY failed on %s: %s (%d)\\n",\n'
            "               mountpoint.c_str(), strerror(saved_errno), saved_errno);\n"
            "        errno = saved_errno;\n"
            '        PLOG(ERROR) << "Failed to install fscrypt key to " << mountpoint;\n'
            "        return false;\n"
            "    }\n"
        )
        text = replace_once(text, old_ioctl, new_ioctl, "KeyUtil.cpp ioctl errno log")
        old_prov = "    if (!installProvisioningKey(key, ref, arg->key_spec)) return false;\n"
        new_prov = (
            "    if (!installProvisioningKey(key, ref, arg->key_spec)) {\n"
            "        // rodin: ignoring installProvisioningKey failure once the kernel\n"
            "        // filesystem keyring already accepted the key (matches AOSP 15/16 vold).\n"
            '        LOG(WARNING) << "Ignoring installProvisioningKey failure for " << ref;\n'
            '        printf("rodin: ignoring installProvisioningKey failure after FS_IOC_ADD_ENCRYPTION_KEY succeeded\\n");\n'
            "    }\n"
        )
        text = replace_once(text, old_prov, new_prov, "KeyUtil.cpp non-fatal installProvisioningKey")
    require("rodin: ignoring installProvisioningKey failure" in text, "KeyUtil.cpp missing fix")
    keyutil.write_text(text, encoding="utf-8")

    # 2. system/vold/FsCrypt.cpp: do not leave use_hw_wrapped_key poisoned if retry fails
    fscrypt = source_root / "system/vold/FsCrypt.cpp"
    text = fscrypt.read_text(encoding="utf-8")
    if "rodin: restore wrapped_key flag" not in text:
        old_init = (
            "    KeyBuffer device_key;\n"
            "install:\n"
            "    if (!retrieveOrGenerateKey(device_key_path, device_key_temp, kEmptyAuthentication,\n"
            "                               makeGen(s_data_options), &device_key))\n"
            "        return false;\n"
            "\n"
            "    // This initializes s_device_policy, which is a global variable so that\n"
            "    // fscrypt_init_user0() can access it later.\n"
            "    if (!install_storage_key(DATA_MNT_POINT, s_data_options, device_key, &s_device_policy)) {\n"
            "        if (retry) {\n"
            '            printf("Trying %s wrappedkey\\n", s_data_options.use_hw_wrapped_key ? "without" : "with");\n'
            "            GetEntryForMountPoint(&fstab_default, DATA_MNT_POINT)->fs_mgr_flags.wrapped_key =\n"
            "                s_data_options.use_hw_wrapped_key = !s_data_options.use_hw_wrapped_key;\n"
            "            retry = false;\n"
            "            goto install;\n"
            "        }\n"
            "        return false;\n"
            "    }\n"
        )
        new_init = (
            "    KeyBuffer device_key;\n"
            "    const bool orig_wrapped = s_data_options.use_hw_wrapped_key;\n"
            "    bool toggled_wrapped = false;\n"
            "install:\n"
            "    if (!retrieveOrGenerateKey(device_key_path, device_key_temp, kEmptyAuthentication,\n"
            "                               makeGen(s_data_options), &device_key)) {\n"
            '        printf("rodin: retrieveOrGenerateKey(device_key) failed (wrapped=%d)\\n",\n'
            "               s_data_options.use_hw_wrapped_key ? 1 : 0);\n"
            "        if (toggled_wrapped) {\n"
            "            // rodin: restore wrapped_key flag if fallback attempt failed.\n"
            "            GetEntryForMountPoint(&fstab_default, DATA_MNT_POINT)->fs_mgr_flags.wrapped_key =\n"
            "                s_data_options.use_hw_wrapped_key = orig_wrapped;\n"
            "        }\n"
            "        return false;\n"
            "    }\n"
            "\n"
            "    // This initializes s_device_policy, which is a global variable so that\n"
            "    // fscrypt_init_user0() can access it later.\n"
            "    if (!install_storage_key(DATA_MNT_POINT, s_data_options, device_key, &s_device_policy)) {\n"
            "        if (retry) {\n"
            '            printf("Trying %s wrappedkey\\n", s_data_options.use_hw_wrapped_key ? "without" : "with");\n'
            "            GetEntryForMountPoint(&fstab_default, DATA_MNT_POINT)->fs_mgr_flags.wrapped_key =\n"
            "                s_data_options.use_hw_wrapped_key = !s_data_options.use_hw_wrapped_key;\n"
            "            retry = false;\n"
            "            toggled_wrapped = true;\n"
            "            goto install;\n"
            "        }\n"
            '        printf("rodin: install_storage_key(device_key) failed (wrapped=%d)\\n",\n'
            "               s_data_options.use_hw_wrapped_key ? 1 : 0);\n"
            "        if (toggled_wrapped) {\n"
            "            GetEntryForMountPoint(&fstab_default, DATA_MNT_POINT)->fs_mgr_flags.wrapped_key =\n"
            "                s_data_options.use_hw_wrapped_key = orig_wrapped;\n"
            "        }\n"
            "        return false;\n"
            "    }\n"
        )
        text = replace_once(text, old_init, new_init, "FsCrypt.cpp restore wrapped_key flag")
        old_per_boot = (
            "    KeyBuffer per_boot_key;\n"
            "    if (!generateStorageKey(makeGen(s_data_options), &per_boot_key)) return false;\n"
            "    EncryptionPolicy per_boot_policy;\n"
            "    if (!install_storage_key(DATA_MNT_POINT, s_data_options, per_boot_key, &per_boot_policy))\n"
            "        return false;\n"
        )
        new_per_boot = (
            "    KeyBuffer per_boot_key;\n"
            "    if (!generateStorageKey(makeGen(s_data_options), &per_boot_key)) {\n"
            '        printf("rodin: generateStorageKey(per_boot) failed\\n");\n'
            "        return false;\n"
            "    }\n"
            "    EncryptionPolicy per_boot_policy;\n"
            "    if (!install_storage_key(DATA_MNT_POINT, s_data_options, per_boot_key, &per_boot_policy)) {\n"
            '        printf("rodin: install_storage_key(per_boot) failed\\n");\n'
            "        return false;\n"
            "    }\n"
        )
        text = replace_once(text, old_per_boot, new_per_boot, "FsCrypt.cpp per_boot logs")
    require("rodin: restore wrapped_key flag" in text, "FsCrypt.cpp missing wrapped_key fix")
    fscrypt.write_text(text, encoding="utf-8")

    # 3. system/vold/KeyStorage.cpp: restore empty std::optional guard before deref!
    #    Proven in PBRP android-14.0: line 365 dereferences *opHandle.getUpgradedBlob()
    #    unconditionally, causing UB / Scudo ERROR: invalid chunk state SIGABRT.
    ks = source_root / "system/vold/KeyStorage.cpp"
    text = ks.read_text(encoding="utf-8")
    if "    if (!opHandle.getUpgradedBlob()) return opHandle;\n" not in text:
        old_mkdir = (
            "    if (TEMP_FAILURE_RETRY(mkdir(temp_dir.c_str(), 0700)) == -1) {\n"
            '        PLOG(ERROR) << "key mkdir " << temp_dir;\n'
            "    }\n"
        )
        new_mkdir = (
            "    if (TEMP_FAILURE_RETRY(mkdir(temp_dir.c_str(), 0700)) == -1 && errno != EEXIST) {\n"
            '        PLOG(ERROR) << "key mkdir " << temp_dir;\n'
            "    }\n"
        )
        text = replace_once(text, old_mkdir, new_mkdir, "KeyStorage.cpp ignore EEXIST")
        old_upg = "    // if (!opHandle.getUpgradedBlob()) return opHandle;\n"
        new_upg = "    if (!opHandle.getUpgradedBlob()) return opHandle;\n"
        text = replace_once(text, old_upg, new_upg, "KeyStorage.cpp restore getUpgradedBlob guard")
    require(
        "    if (!opHandle.getUpgradedBlob()) return opHandle;\n" in text,
        "KeyStorage.cpp missing getUpgradedBlob guard",
    )
    ks.write_text(text, encoding="utf-8")

    # 4. system/vold/Keystore.cpp: guard optional out_vec before deref
    keystore = source_root / "system/vold/Keystore.cpp"
    text = keystore.read_text(encoding="utf-8")
    if "if (output && out_vec)" not in text:
        old_out = "    if (output) *output = std::string(out_vec->begin(), out_vec->end());\n"
        new_out = "    if (output && out_vec) *output = std::string(out_vec->begin(), out_vec->end());\n"
        text = replace_once(text, old_out, new_out, "Keystore.cpp finish out_vec guard")
    require("if (output && out_vec)" in text, "Keystore.cpp missing out_vec guard")
    keystore.write_text(text, encoding="utf-8")

    # 5. system/vold/Decrypt.cpp: include order, safe .weaver BE parse, null/optional guards
    dec = source_root / "system/vold/Decrypt.cpp"
    text = dec.read_text(encoding="utf-8")
    if '// rodin: include Weaver1.h after libchrome/keystore headers' not in text:
        text = replace_once(
            text,
            '#include "Weaver1.h"\n',
            "",
            "Decrypt.cpp remove early Weaver1.h include",
        )
        text = replace_once(
            text,
            '#include "KeyStorage.h"\n',
            '#include "KeyStorage.h"\n'
            "// rodin: include Weaver1.h after libchrome/keystore headers (logging macro clash).\n"
            '#include "Weaver1.h"\n',
            "Decrypt.cpp place Weaver1.h after KeyStorage.h",
        )
    if "rodin: safe big-endian .weaver slot parse" not in text:
        old_w = (
            "\tconst unsigned char* byteptr = (const unsigned char*)weaver_data.data();\n"
            "\twd->version = *byteptr;\n"
            "\t// printf(\"weaver version %i\\n\", wd->version);\n"
            "\tconst int* intptr = (const int*)weaver_data.data() + sizeof(unsigned char);\n"
            "\twd->slot = *intptr;\n"
        )
        new_w = (
            "\t// rodin: safe big-endian .weaver slot parse (1-byte version + 4-byte BE slot).\n"
            "\tif (weaver_data.size() < 5) {\n"
            '\t\tprintf("Invalid .weaver file size %zu\\n", weaver_data.size());\n'
            "\t\treturn false;\n"
            "\t}\n"
            "\tconst auto* b = reinterpret_cast<const uint8_t*>(weaver_data.data());\n"
            "\twd->version = b[0];\n"
            "\tconst uint32_t slot_be = (static_cast<uint32_t>(b[1]) << 24) |\n"
            "\t                         (static_cast<uint32_t>(b[2]) << 16) |\n"
            "\t                         (static_cast<uint32_t>(b[3]) << 8) |\n"
            "\t                         static_cast<uint32_t>(b[4]);\n"
            "\twd->slot = static_cast<int>(slot_be);\n"
        )
        text = replace_once(text, old_w, new_w, "Decrypt.cpp safe Get_Weaver_Data")
    if "rodin: guard null keystore2/optional" not in text:
        old_ks = (
            '\t\t\t::ndk::SpAIBinder keystoreBinder(AServiceManager_checkService("android.system.keystore2.IKeystoreService/default"));\n'
            "\t\t\tauto keystore = ks2::IKeystoreService::fromBinder(keystoreBinder);\n"
            "\t\t\tauto rc = keystore->getKeyEntry(keyDescriptor(keystore_alias), &keyEntryResponse);\n"
        )
        new_ks = (
            "\t\t\t// rodin: guard null keystore2/optional to prevent SIGABRT/SIGSEGV.\n"
            '\t\t\t::ndk::SpAIBinder keystoreBinder(AServiceManager_checkService("android.system.keystore2.IKeystoreService/default"));\n'
            "\t\t\tauto keystore = ks2::IKeystoreService::fromBinder(keystoreBinder);\n"
            "\t\t\tif (!keystore) {\n"
            '\t\t\t\tprintf("keystore2 service unavailable\\n");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tauto rc = keystore->getKeyEntry(keyDescriptor(keystore_alias), &keyEntryResponse);\n"
        )
        text = replace_once(text, old_ks, new_ks, "Decrypt.cpp keystore null guard")
        old_op = (
            "\t\t\tauto begin_rc = keyResponse.iSecurityLevel->createOperation(\n"
            "\t\t\t\tkeyResponse.metadata.key, begin_params.vector_data(), true,\n"
            "\t\t\t\t&encOperationResponse);\n"
            "\t\t\tif (!begin_rc.isOk()) {\n"
            '\t\t\t\tprintf("Begin Operation failed\\n");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tstd::optional<std::vector<uint8_t>> optPlaintext;\n"
            "\n"
            "\t\t\tbegin_rc = encOperationResponse.iOperation->finish(cipher_text_hidlvec, {}, &optPlaintext);\n"
            "\t\t\tif (!begin_rc.isOk()) {\n"
            '\t\t\t\tprintf("finish reponse failed");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\n"
            "\t\t\tsize_t keystore_result_size = optPlaintext->size();\n"
        )
        new_op = (
            "\t\t\tif (!keyResponse.iSecurityLevel) {\n"
            '\t\t\t\tprintf("keyResponse.iSecurityLevel is null\\n");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tauto begin_rc = keyResponse.iSecurityLevel->createOperation(\n"
            "\t\t\t\tkeyResponse.metadata.key, begin_params.vector_data(), true,\n"
            "\t\t\t\t&encOperationResponse);\n"
            "\t\t\tif (!begin_rc.isOk() || !encOperationResponse.iOperation) {\n"
            '\t\t\t\tprintf("Begin Operation failed\\n");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tstd::optional<std::vector<uint8_t>> optPlaintext;\n"
            "\n"
            "\t\t\tbegin_rc = encOperationResponse.iOperation->finish(cipher_text_hidlvec, {}, &optPlaintext);\n"
            "\t\t\tif (!begin_rc.isOk() || !optPlaintext || optPlaintext->size() <= 12) {\n"
            '\t\t\t\tprintf("finish response failed or empty plaintext\\n");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\n"
            "\t\t\tsize_t keystore_result_size = optPlaintext->size();\n"
        )
        text = replace_once(text, old_op, new_op, "Decrypt.cpp optPlaintext guard")
        old_evp = (
            "\t\t\tEVP_CIPHER_CTX *d_ctx = EVP_CIPHER_CTX_new();\n"
            "\t\t\tconst unsigned char* key = (const unsigned char*)personalized_application_id; // The key is the now personalized copy of the application ID\n"
            "\t\t\t// printf(\"key: \"); output_hex((const unsigned char*)key, 32); printf(\"\\n\");\n"
            "\t\t\tEVP_DecryptInit(d_ctx, EVP_aes_256_gcm(), key, intermediate_iv);\n"
            "\t\t\tunsigned char* secret_key = (unsigned char*)malloc(cipher_size);\n"
            "\t\t\tif (!secret_key) {\n"
            '\t\t\t\tprintf("malloc failure on secret key\\n");\n'
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tEVP_DecryptUpdate(d_ctx, secret_key, &actual_size, intermediate_cipher_text, cipher_size);\n"
            "\t\t\tunsigned char tag[AES_BLOCK_SIZE];\n"
            "\t\t\tEVP_CIPHER_CTX_ctrl(d_ctx, EVP_CTRL_GCM_SET_TAG, 16, tag);\n"
            "\t\t\tEVP_DecryptFinal_ex(d_ctx, secret_key + actual_size, &final_size);\n"
            "\t\t\tEVP_CIPHER_CTX_free(d_ctx);\n"
            "\t\t\tfree(personalized_application_id);\n"
            "\t\t\tfree(keystore_result);\n"
            "\t\t\tint secret_key_real_size = actual_size - 16;\n"
        )
        new_evp = (
            "\t\t\tEVP_CIPHER_CTX *d_ctx = EVP_CIPHER_CTX_new();\n"
            "\t\t\tif (!d_ctx) {\n"
            "\t\t\t\tfree(personalized_application_id);\n"
            "\t\t\t\tfree(keystore_result);\n"
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tconst unsigned char* key = (const unsigned char*)personalized_application_id; // The key is the now personalized copy of the application ID\n"
            "\t\t\tEVP_DecryptInit(d_ctx, EVP_aes_256_gcm(), key, intermediate_iv);\n"
            "\t\t\tunsigned char* secret_key = (unsigned char*)malloc(cipher_size);\n"
            "\t\t\tif (!secret_key) {\n"
            '\t\t\t\tprintf("malloc failure on secret key\\n");\n'
            "\t\t\t\tEVP_CIPHER_CTX_free(d_ctx);\n"
            "\t\t\t\tfree(personalized_application_id);\n"
            "\t\t\t\tfree(keystore_result);\n"
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tEVP_DecryptUpdate(d_ctx, secret_key, &actual_size, intermediate_cipher_text, cipher_size);\n"
            "\t\t\tunsigned char tag[AES_BLOCK_SIZE] = {};\n"
            "\t\t\tEVP_CIPHER_CTX_ctrl(d_ctx, EVP_CTRL_GCM_SET_TAG, 16, tag);\n"
            "\t\t\tEVP_DecryptFinal_ex(d_ctx, secret_key + actual_size, &final_size);\n"
            "\t\t\tEVP_CIPHER_CTX_free(d_ctx);\n"
            "\t\t\tfree(personalized_application_id);\n"
            "\t\t\tfree(keystore_result);\n"
            "\t\t\tif (actual_size < 16) {\n"
            '\t\t\t\tprintf("secret_key decrypt output too small: %d\\n", actual_size);\n'
            "\t\t\t\tfree(secret_key);\n"
            "\t\t\t\treturn disk_decryption_secret_key;\n"
            "\t\t\t}\n"
            "\t\t\tint secret_key_real_size = actual_size - 16;\n"
        )
        text = replace_once(text, old_evp, new_evp, "Decrypt.cpp EVP guard")
        old_wsec = (
            "\t\tvoid* weaver_secret = PersonalizedHashBinary(PERSONALISATION_WEAVER_PASSWORD, (const char*)weaver_payload.data(), weaver_payload.size());\n"
            "\t\t// printf(\"weaver secret: \"); output_hex((unsigned char*)weaver_secret, SHA512_DIGEST_LENGTH); printf(\"\\n\");\n"
            "\t\t// The application ID is the password token and weaver secret appended to each other\n"
            "\t\tmemcpy((void*)&application_id[0], (void*)&password_token[0], PASSWORD_TOKEN_SIZE);\n"
            "\t\tmemcpy((void*)&application_id[PASSWORD_TOKEN_SIZE], weaver_secret, SHA512_DIGEST_LENGTH);\n"
        )
        new_wsec = (
            "\t\tvoid* weaver_secret = PersonalizedHashBinary(PERSONALISATION_WEAVER_PASSWORD, (const char*)weaver_payload.data(), weaver_payload.size());\n"
            "\t\tif (!weaver_secret) {\n"
            '\t\t\tprintf("malloc error getting weaver_secret\\n");\n'
            "\t\t\treturn Free_Return(retval, weaver_key, &pwd);\n"
            "\t\t}\n"
            "\t\tmemcpy((void*)&application_id[0], (void*)&password_token[0], PASSWORD_TOKEN_SIZE);\n"
            "\t\tmemcpy((void*)&application_id[PASSWORD_TOKEN_SIZE], weaver_secret, SHA512_DIGEST_LENGTH);\n"
            "\t\tfree(weaver_secret);\n"
        )
        text = replace_once(text, old_wsec, new_wsec, "Decrypt.cpp weaver_secret guard+free")
        old_sec = (
            "\t\tmemcpy((void*)&application_id[0], (void*)&password_token[0], PASSWORD_TOKEN_SIZE);\n"
            "\t\tmemcpy((void*)&application_id[PASSWORD_TOKEN_SIZE], secdiscardable, SHA512_DIGEST_LENGTH);\n"
        )
        new_sec = old_sec + "\t\tfree(secdiscardable);\n"
        text = replace_once(text, old_sec, new_sec, "Decrypt.cpp secdiscardable free")
        old_pwd = (
            "\t\tpassword_data_struct pwd;\n"
            "\t\tif (!Get_Password_Data(spblob_path, handle_str, &pwd)) {\n"
        )
        new_pwd = (
            "\t\tpassword_data_struct pwd = {};\n"
            "\t\tif (!Get_Password_Data(spblob_path, handle_str, &pwd)) {\n"
        )
        text = replace_once(text, old_pwd, new_pwd, "Decrypt.cpp zero-init pwd")
        old_pwd_ret = (
            "\t\tprintf(\"using default password\\n\");\n"
            "\t\treturn 0; // We'll try the default password\n"
        )
        new_pwd_ret = (
            "\t\tif (pwd.salt) free(pwd.salt);\n"
            "\t\tif (pwd.password_handle) free(pwd.password_handle);\n"
            "\t\tprintf(\"using default password\\n\");\n"
            "\t\treturn 0; // We'll try the default password\n"
        )
        text = replace_once(text, old_pwd_ret, new_pwd_ret, "Decrypt.cpp free pwd in default return")
    require("rodin: safe big-endian .weaver slot parse" in text, "Decrypt.cpp missing weaver parse fix")
    require("rodin: guard null keystore2/optional" in text, "Decrypt.cpp missing null/optional guard")
    dec.write_text(text, encoding="utf-8")


def patch_libhardware_legacy_suspend(source_root: Path) -> None:
    """Make ISystemSuspend lookup non-blocking so Weaver/OMAPI never hangs in recovery."""
    power_cpp = source_root / "hardware/libhardware_legacy/power.cpp"
    require(power_cpp.is_file(), f"missing {power_cpp}")
    text = power_cpp.read_text(encoding="utf-8")
    marker = "// rodin: non-blocking SystemSuspend lookup in recovery"
    if marker not in text:
        if "AServiceManager_waitForService(" in text:
            text = replace_once(
                text,
                "AServiceManager_waitForService(",
                "AServiceManager_checkService(",
                "power.cpp AServiceManager_waitForService -> checkService",
            )
        elif "android::waitForService<" in text:
            text = replace_once(
                text,
                "android::waitForService<",
                "android::checkService<",
                "power.cpp android::waitForService -> checkService",
            )
        elif "defaultServiceManager()->waitForService(" in text:
            text = replace_once(
                text,
                "defaultServiceManager()->waitForService(",
                "defaultServiceManager()->checkService(",
                "power.cpp defaultServiceManager()->waitForService -> checkService",
            )
        else:
            raise PatchError(
                "hardware/libhardware_legacy/power.cpp does not contain a recognized waitForService call"
            )
        text = f"{marker}\n{text}"
        power_cpp.write_text(text, encoding="utf-8")
    require(marker in text, "power.cpp missing SystemSuspend non-blocking marker")
    require("waitForService" not in text, "power.cpp still contains waitForService")


def patch_fs_mgr_vab_recovery(source_root: Path) -> None:
    """Fix Virtual A/B snapshot cleanup and unencrypted /data COW loop mapping in recovery."""
    # 1. image_manager.h: declare DisableAllImages().
    hdr = source_root / "system/core/fs_mgr/libfiemap/include/libfiemap/image_manager.h"
    require(hdr.is_file(), f"missing {hdr}")
    hdr_text = hdr.read_text(encoding="utf-8")
    if "DisableAllImages()" not in hdr_text:
        hdr_text = replace_once(
            hdr_text,
            "    virtual bool RemoveAllImages() = 0;",
            "    virtual bool RemoveAllImages() = 0;\n\n"
            "    // Find and mark all images for deletion upon next reboot.\n"
            "    virtual bool DisableAllImages() = 0;",
            "image_manager.h IImageManager::DisableAllImages declaration",
        )
        hdr_text = replace_once(
            hdr_text,
            "    bool RemoveAllImages() override;",
            "    bool RemoveAllImages() override;\n"
            "    bool DisableAllImages() override;",
            "image_manager.h ImageManager::DisableAllImages declaration",
        )
        hdr.write_text(hdr_text, encoding="utf-8")
    require("DisableAllImages()" in hdr_text, "image_manager.h missing DisableAllImages")

    # 2. binder.cpp: stub ImageManagerBinder::DisableAllImages().
    binder = source_root / "system/core/fs_mgr/libfiemap/binder.cpp"
    require(binder.is_file(), f"missing {binder}")
    binder_text = binder.read_text(encoding="utf-8")
    if "DisableAllImages()" not in binder_text:
        binder_text = replace_once(
            binder_text,
            "    bool RemoveAllImages() override;",
            "    bool RemoveAllImages() override;\n"
            "    bool DisableAllImages() override;",
            "binder.cpp ImageManagerBinder::DisableAllImages declaration",
        )
        binder_text = replace_once(
            binder_text,
            "bool ImageManagerBinder::DisableImage(const std::string& name) {",
            "bool ImageManagerBinder::DisableAllImages() {\n"
            "    return true;\n"
            "}\n\n"
            "bool ImageManagerBinder::DisableImage(const std::string& name) {",
            "binder.cpp ImageManagerBinder::DisableAllImages definition",
        )
        binder.write_text(binder_text, encoding="utf-8")
    require("ImageManagerBinder::DisableAllImages()" in binder_text, "binder.cpp missing DisableAllImages")

    # 3. image_manager.cpp: DisableAllImages(), defer RemoveDisabledImages() in recovery,
    #    and loop-map recovery backing images when /data is mounted without device-mapper.
    im = source_root / "system/core/fs_mgr/libfiemap/image_manager.cpp"
    require(im.is_file(), f"missing {im}")
    im_text = im.read_text(encoding="utf-8")
    if "ImageManager::DisableAllImages()" not in im_text:
        im_text = replace_once(
            im_text,
            "bool ImageManager::Validate() {",
            "bool ImageManager::DisableAllImages() {\n"
            "    if (!MetadataExists(metadata_dir_)) {\n"
            "        return true;\n"
            "    }\n"
            "    auto metadata = OpenMetadata(metadata_dir_);\n"
            "    if (!metadata) {\n"
            "        return false;\n"
            "    }\n"
            "\n"
            "    bool ok = true;\n"
            "    for (const auto& partition : metadata->partitions) {\n"
            "        auto partition_name = GetPartitionName(partition);\n"
            "        ok &= DisableImage(partition_name);\n"
            "    }\n"
            "    return ok;\n"
            "}\n\n"
            "bool ImageManager::Validate() {",
            "image_manager.cpp ImageManager::DisableAllImages definition",
        )
    defer_marker = "Deferring disabled image cleanup until normal boot"
    if defer_marker not in im_text:
        im_text = replace_once(
            im_text,
            "bool ImageManager::RemoveDisabledImages() {\n",
            "bool ImageManager::RemoveDisabledImages() {\n"
            "#if defined(__ANDROID_RECOVERY__)\n"
            "    // Disabled /data-backed images are intentionally deferred in recovery.\n"
            "    // Normal Android boot will remove them when /data is safely available.\n"
            "    LOG(INFO) << \"Deferring disabled image cleanup until normal boot\";\n"
            "    return true;\n"
            "#endif\n",
            "image_manager.cpp RemoveDisabledImages recovery defer",
        )
    loop_marker = "rodin: loop-map recovery backing image"
    if loop_marker not in im_text:
        im_text = replace_once(
            im_text,
            "#else\n"
            "    // In recovery, we can *only* use device-mapper, since partitions aren't\n"
            "    // mounted. That also means we cannot call GetBlockDeviceForFile.\n"
            "    if (!MapWithDmLinear(*partition_opener_.get(), name, timeout_ms, path)) {\n"
            "        return false;\n"
            "    }\n"
            "#endif",
            "#else\n"
            "#if defined(__ANDROID_RECOVERY__)\n"
            "    // rodin: loop-map recovery backing image when /data is mounted directly on\n"
            "    // the physical userdata device without dm (prevents dm-linear -EBUSY).\n"
            "    if (device_info_.is_recovery.has_value() && device_info_.is_recovery.value()) {\n"
            "        std::string recovery_block_device;\n"
            "        bool recovery_uses_dm = false;\n"
            "\n"
            "        if (FiemapWriter::GetBlockDeviceForFile(\n"
            "                    image_header, &recovery_block_device, &recovery_uses_dm)) {\n"
            "            if (!recovery_uses_dm) {\n"
            "                LOG(INFO) << \"Recovery: mapping backing image \" << name\n"
            "                          << \" through loop device because \"\n"
            "                          << recovery_block_device\n"
            "                          << \" is mounted without a device-mapper layer\";\n"
            "                if (!MapWithLoopDevice(name, timeout_ms, path)) {\n"
            "                    LOG(ERROR) << \"Recovery: failed to loop-map backing image \" << name;\n"
            "                    return false;\n"
            "                }\n"
            "                auto prop_name = GetStatusPropertyName(name);\n"
            "                if (!android::base::SetProperty(prop_name, *path)) {\n"
            "                    UnmapImageDevice(name, true);\n"
            "                    return false;\n"
            "                }\n"
            "                return true;\n"
            "            }\n"
            "        } else {\n"
            "            LOG(WARNING) << \"Recovery: could not determine backing device for \"\n"
            "                         << image_header << \"; falling back to dm-linear\";\n"
            "        }\n"
            "    }\n"
            "#endif\n"
            "    // In recovery, we can *only* use device-mapper, since partitions aren't\n"
            "    // mounted. That also means we cannot call GetBlockDeviceForFile.\n"
            "    if (!MapWithDmLinear(*partition_opener_.get(), name, timeout_ms, path)) {\n"
            "        return false;\n"
            "    }\n"
            "#endif",
            "image_manager.cpp MapImageDevice recovery loop fallback",
        )
    require("ImageManager::DisableAllImages()" in im_text, "image_manager.cpp missing DisableAllImages")
    require(defer_marker in im_text, "image_manager.cpp missing recovery defer")
    require(loop_marker in im_text, "image_manager.cpp missing recovery loop fallback")
    im.write_text(im_text, encoding="utf-8")

    # 4. snapshot.cpp: let recovery use MapImageDevice() loop fallback and DisableAllImages().
    snap = source_root / "system/core/fs_mgr/libsnapshot/snapshot.cpp"
    require(snap.is_file(), f"missing {snap}")
    snap_text = snap.read_text(encoding="utf-8")
    map_marker = "rodin: let recovery MapImageDevice choose loop"
    if map_marker not in snap_text:
        snap_text = replace_once(
            snap_text,
            "    if (device_->IsRecovery() || device_->IsFirstStageInit()) {",
            "    // rodin: let recovery MapImageDevice choose loop when /data is on physical userdata.\n"
            "    if (device_->IsFirstStageInit()) {",
            "snapshot.cpp MapCowImage recovery loop path",
        )
    if "images_->DisableAllImages()" not in snap_text:
        snap_text = replace_once(
            snap_text,
            "        if (!EnsureImageManager() || !images_->RemoveAllImages()) {\n"
            "            LOG(ERROR) << \"Could not remove all snapshot artifacts\";\n"
            "            return false;\n"
            "        }",
            "        if (!EnsureImageManager()) {\n"
            "            return false;\n"
            "        }\n"
            "        if (device_->IsRecovery()) {\n"
            "            if (!images_->DisableAllImages()) {\n"
            "                LOG(ERROR) << \"Could not remove all snapshot artifacts in recovery\";\n"
            "                return false;\n"
            "            }\n"
            "        } else if (!images_->RemoveAllImages()) {\n"
            "            LOG(ERROR) << \"Could not remove all snapshot artifacts\";\n"
            "            return false;\n"
            "        }",
            "snapshot.cpp RemoveAllSnapshots recovery DisableAllImages",
        )
    require(map_marker in snap_text, "snapshot.cpp missing MapCowImage marker")
    require("images_->DisableAllImages()" in snap_text, "snapshot.cpp missing DisableAllImages")
    snap.write_text(snap_text, encoding="utf-8")


def patch_ab_ota_super_unmap(source_root: Path) -> None:
    """Unmap super partitions before A/B OTA and surface update_engine_sideload stderr."""
    # 1. partitions.hpp: declare non-destructive Unmap_Super_Devices_For_Ota().
    hpp = source_root / "bootable/recovery/partitions.hpp"
    require(hpp.is_file(), f"missing {hpp}")
    hpp_text = hpp.read_text(encoding="utf-8")
    if "Unmap_Super_Devices_For_Ota()" not in hpp_text:
        hpp_text = replace_once(
            hpp_text,
            "\tbool Unmap_Super_Devices();",
            "\tbool Unmap_Super_Devices_For_Ota();\n\tbool Unmap_Super_Devices();",
            "partitions.hpp Unmap_Super_Devices_For_Ota declaration",
        )
        hpp.write_text(hpp_text, encoding="utf-8")
    require("Unmap_Super_Devices_For_Ota()" in hpp_text, "partitions.hpp missing Unmap_Super_Devices_For_Ota")

    # 2. partitionmanager.cpp: unmount & destroy dynamic DM nodes for both slots without deleting TWPartition*.
    pm = source_root / "bootable/recovery/partitionmanager.cpp"
    require(pm.is_file(), f"missing {pm}")
    pm_text = pm.read_text(encoding="utf-8")
    pm_marker = "bool TWPartitionManager::Unmap_Super_Devices_For_Ota()"
    if pm_marker not in pm_text:
        helper = (
            "bool TWPartitionManager::Unmap_Super_Devices_For_Ota() {\n"
            "#ifndef TW_EXCLUDE_APEX\n"
            "\ttwrpApex apex;\n"
            "\tapex.Unmount();\n"
            "#endif\n"
            "\tUnMount_By_Path(Get_Android_Root_Path(), false);\n"
            "\tUnMount_By_Path(\"/vendor\", false);\n"
            "\tconst std::string active_suffix = Get_Active_Slot_Suffix();\n"
            "\tconst std::string inactive_suffix = (active_suffix == \"_a\") ? \"_b\" : ((active_suffix == \"_b\") ? \"_a\" : \"\");\n"
            "\tfor (auto iter = Partitions.begin(); iter != Partitions.end(); ++iter) {\n"
            "\t\tif (!(*iter)->Is_Super) continue;\n"
            "\t\t(*iter)->UnMount(false);\n"
            "\t\tconst std::string bare = Get_Bare_Partition_Name((*iter)->Get_Mount_Point());\n"
            "\t\tconst std::string suffixes[3] = { active_suffix, inactive_suffix, \"\" };\n"
            "\t\tfor (int i = 0; i < 3; ++i) {\n"
            "\t\t\tif (i > 0 && suffixes[i].empty()) continue;\n"
            "\t\t\tif (i == 2 && !active_suffix.empty()) continue;\n"
            "\t\t\tconst std::string name = bare + suffixes[i];\n"
            "\t\t\tconst std::string dev = \"/dev/block/mapper/\" + name;\n"
            "\t\t\tstruct stat st;\n"
            "\t\t\tif (lstat(dev.c_str(), &st) == 0) {\n"
            "\t\t\t\tLOGINFO(\"rodin: unmapping super partition for OTA: %s\\n\", name.c_str());\n"
            "\t\t\t\tDestroyLogicalPartition(name);\n"
            "\t\t\t}\n"
            "\t\t\tconst std::string cow = name + \"-cow\";\n"
            "\t\t\tconst std::string cow_dev = \"/dev/block/mapper/\" + cow;\n"
            "\t\t\tif (lstat(cow_dev.c_str(), &st) == 0) {\n"
            "\t\t\t\tLOGINFO(\"rodin: unmapping cow partition for OTA: %s\\n\", cow.c_str());\n"
            "\t\t\t\tDestroyLogicalPartition(cow);\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t}\n"
            "\treturn true;\n"
            "}\n\n"
        )
        pm_text = replace_once(
            pm_text,
            "bool TWPartitionManager::Unmap_Super_Devices() {",
            helper + "bool TWPartitionManager::Unmap_Super_Devices() {",
            "partitionmanager.cpp Unmap_Super_Devices_For_Ota definition",
        )
        pm.write_text(pm_text, encoding="utf-8")
    require(pm_marker in pm_text, "partitionmanager.cpp missing Unmap_Super_Devices_For_Ota")

    # 3. twrpinstall/twinstall.cpp: unmap super instead of mounting /system_root + /vendor, and capture stderr.
    ti = source_root / "bootable/recovery/twrpinstall/twinstall.cpp"
    require(ti.is_file(), f"missing {ti}")
    ti_text = ti.read_text(encoding="utf-8")
    if "#include <fstream>" not in ti_text:
        ti_text = replace_once(
            ti_text,
            "#include <unistd.h>",
            "#include <unistd.h>\n#include <fstream>",
            "twinstall.cpp add fstream include",
        )

    ab_marker = "rodin: unmap super before A/B OTA"
    if ab_marker not in ti_text:
        old_ab_pre = (
            "\t\t\t// We need this so backuptool can do its magic\n"
            "\t\t\tbool system_mount_state = PartitionManager.Is_Mounted_By_Path(PartitionManager.Get_Android_Root_Path());\n"
            "\t\t\tbool vendor_mount_state = PartitionManager.Is_Mounted_By_Path(\"/vendor\");\n"
            "\t\t\tPartitionManager.Mount_By_Path(PartitionManager.Get_Android_Root_Path(), false);\n"
            "\t\t\tPartitionManager.Mount_By_Path(\"/vendor\", false);\n"
        )
        new_ab_pre = (
            "\t\t\t// rodin: unmap super before A/B OTA so update_engine_sideload has exclusive super access\n"
            "\t\t\t// and recovery /vendor (VINTF/HALs) is never shadowed by the ROM's vendor_a.\n"
            "\t\t\tPartitionManager.Unmap_Super_Devices_For_Ota();\n"
            "\t\t\tPartitionManager.Unlock_Block_Partitions();\n"
        )
        ti_text = replace_once(ti_text, old_ab_pre, new_ab_pre, "twinstall.cpp AB_OTA pre-flash unmap")
        old_ab_post = (
            "\t\t\tif (!vendor_mount_state)\n"
            "\t\t\t\tPartitionManager.UnMount_By_Path(\"/vendor\", false);\n"
            "\t\t\tif (!system_mount_state)\n"
            "\t\t\t\tPartitionManager.UnMount_By_Path(PartitionManager.Get_Android_Root_Path(), false);\n"
        )
        ti_text = replace_once(ti_text, old_ab_post, "", "twinstall.cpp AB_OTA remove post-flash unmount")

    err_marker = "rodin: capture update_engine_sideload stderr"
    if err_marker not in ti_text:
        old_fork = "\tpid_t pid = fork();\n\tif (pid == 0) {\n\t\tclose(pipe_fd[0]);\n\t\texecve(chr_args[0], const_cast<char**>(chr_args), environ);\n"
        new_fork = (
            "\t// rodin: capture update_engine_sideload stderr\n"
            "\tif (ztype == AB_OTA_ZIP_TYPE)\n"
            "\t\tunlink(\"/tmp/update_engine_sideload.err\");\n"
            "\tpid_t pid = fork();\n"
            "\tif (pid == 0) {\n"
            "\t\tclose(pipe_fd[0]);\n"
            "\t\tif (ztype == AB_OTA_ZIP_TYPE) {\n"
            "\t\t\tint err_fd = open(\"/tmp/update_engine_sideload.err\", O_CREAT | O_WRONLY | O_TRUNC | O_CLOEXEC, 0644);\n"
            "\t\t\tif (err_fd >= 0) {\n"
            "\t\t\t\tdup2(err_fd, STDERR_FILENO);\n"
            "\t\t\t\tclose(err_fd);\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\texecve(chr_args[0], const_cast<char**>(chr_args), environ);\n"
        )
        ti_text = replace_once(ti_text, old_fork, new_fork, "twinstall.cpp fork stderr capture")
        old_wait = "\tint waitrc = TWFunc::Wait_For_Child(pid, &status, \"Updater\");\n"
        new_wait = (
            "\tint waitrc = TWFunc::Wait_For_Child(pid, &status, \"Updater\");\n"
            "\tif (ztype == AB_OTA_ZIP_TYPE) {\n"
            "\t\tstd::ifstream ue_err(\"/tmp/update_engine_sideload.err\");\n"
            "\t\tstd::vector<std::string> ue_highlights;\n"
            "\t\tstd::string ue_line;\n"
            "\t\twhile (std::getline(ue_err, ue_line)) {\n"
            "\t\t\tprintf(\"%s\\n\", ue_line.c_str());\n"
            "\t\t\tif (ue_line.find(\"ERROR\") != std::string::npos ||\n"
            "\t\t\t    ue_line.find(\"Unable to open\") != std::string::npos ||\n"
            "\t\t\t    ue_line.find(\"does not exist\") != std::string::npos ||\n"
            "\t\t\t    ue_line.find(\"Failed\") != std::string::npos ||\n"
            "\t\t\t    ue_line.find(\"Cannot\") != std::string::npos ||\n"
            "\t\t\t    ue_line.find(\"Error\") != std::string::npos) {\n"
            "\t\t\t\tue_highlights.push_back(ue_line);\n"
            "\t\t\t\tif (ue_highlights.size() > 6)\n"
            "\t\t\t\t\tue_highlights.erase(ue_highlights.begin());\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tif (waitrc != 0) {\n"
            "\t\t\tfor (const auto& l : ue_highlights)\n"
            "\t\t\t\tgui_print(\"UE: %s\\n\", l.c_str());\n"
            "\t\t}\n"
            "\t}\n"
        )
        ti_text = replace_once(ti_text, old_wait, new_wait, "twinstall.cpp print update_engine stderr")
    require(ab_marker in ti_text, "twinstall.cpp missing AB_OTA unmap marker")
    require(err_marker in ti_text, "twinstall.cpp missing stderr capture marker")

    # 4. twinstall.cpp: use file-backed package reader for /sideload FUSE ZIPs.
    sideload_marker = "rodin: file-backed package for /sideload"
    if sideload_marker not in ti_text:
        ti_text = replace_once(
            ti_text,
            "\tauto package = Package::CreateMemoryPackage(path);",
            "\t// rodin: file-backed package for /sideload FUSE (never mmap 4-6GB ADB sideload ZIPs)\n"
            "\tstd::unique_ptr<Package> package;\n"
            "\tif (path != nullptr && strncmp(path, \"/sideload\", 9) == 0) {\n"
            "\t\tLOGINFO(\"ADB sideload: using file-backed package reader.\\n\");\n"
            "\t\tpackage = Package::CreateFilePackage(path, [](float progress) { DataManager::SetProgress(progress); });\n"
            "\t} else {\n"
            "\t\tpackage = Package::CreateMemoryPackage(path);\n"
            "\t}",
            "twinstall.cpp /sideload CreateFilePackage",
        )

    # 5. twinstall.cpp: prepare Virtual A/B workspace before update_engine_sideload.
    vab_marker = "rodin: prepare Virtual A/B workspace"
    if vab_marker not in ti_text:
        ti_text = replace_once(
            ti_text,
            "\t\tret_val = abupdate_binary_command(path, 0, pipe_fd[1], &args);",
            "\t\t// rodin: prepare Virtual A/B workspace (/metadata/ota/snapshots, /metadata/gsi/ota, /data/gsi/ota)\n"
            "\t\t{\n"
            "\t\t\tstd::string vab_out;\n"
            "\t\t\tif (!PartitionManager.Is_Mounted_By_Path(\"/metadata\")) {\n"
            "\t\t\t\tPartitionManager.Mount_By_Path(\"/metadata\", true);\n"
            "\t\t\t}\n"
            "\t\t\tif (PartitionManager.Is_Mounted_By_Path(\"/metadata\")) {\n"
            "\t\t\t\tTWFunc::Exec_Cmd(\n"
            "\t\t\t\t\t\"mkdir -p /metadata/ota/snapshots /metadata/gsi/ota \"\n"
            "\t\t\t\t\t\"&& chown 0:1000 /metadata/ota /metadata/ota/snapshots /metadata/gsi /metadata/gsi/ota \"\n"
            "\t\t\t\t\t\"&& chmod 0750 /metadata/ota /metadata/ota/snapshots \"\n"
            "\t\t\t\t\t\"&& chmod 0771 /metadata/gsi /metadata/gsi/ota\",\n"
            "\t\t\t\t\tvab_out);\n"
            "\t\t\t\tTWFunc::Exec_Cmd(\"restorecon -RF /metadata/ota /metadata/gsi 2>/dev/null || true\", vab_out);\n"
            "\t\t\t} else {\n"
            "\t\t\t\tLOGERR(\"A/B OTA: unable to mount /metadata before update_engine_sideload.\\n\");\n"
            "\t\t\t}\n"
            "\t\t\tif (!PartitionManager.Is_Mounted_By_Path(\"/data\")) {\n"
            "\t\t\t\tPartitionManager.Mount_By_Path(\"/data\", false);\n"
            "\t\t\t}\n"
            "\t\t\tif (PartitionManager.Is_Mounted_By_Path(\"/data\")) {\n"
            "\t\t\t\tTWFunc::Exec_Cmd(\n"
            "\t\t\t\t\t\"mkdir -p /data/gsi/ota \"\n"
            "\t\t\t\t\t\"&& chown 0:0 /data/gsi /data/gsi/ota \"\n"
            "\t\t\t\t\t\"&& chmod 0700 /data/gsi /data/gsi/ota\",\n"
            "\t\t\t\t\tvab_out);\n"
            "\t\t\t\tTWFunc::Exec_Cmd(\"restorecon -RF /data/gsi 2>/dev/null || true\", vab_out);\n"
            "\t\t\t}\n"
            "\t\t\tsync();\n"
            "\t\t}\n"
            "\t\tret_val = abupdate_binary_command(path, 0, pipe_fd[1], &args);",
            "twinstall.cpp Virtual A/B workspace preparation",
        )
    require(sideload_marker in ti_text, "twinstall.cpp missing /sideload file package marker")
    require(vab_marker in ti_text, "twinstall.cpp missing VAB workspace marker")
    ti.write_text(ti_text, encoding="utf-8")

    # 6. twrpinstall/package.cpp: avoid double-close of fd_ in FilePackage.
    pkg = source_root / "bootable/recovery/twrpinstall/package.cpp"
    require(pkg.is_file(), f"missing {pkg}")
    pkg_text = pkg.read_text(encoding="utf-8")
    if "OpenArchiveFd(fd_.get(), path_.c_str(), &zip_handle_, false)" not in pkg_text:
        pkg_text = replace_once(
            pkg_text,
            "OpenArchiveFd(fd_.get(), path_.c_str(), &zip_handle_);",
            "OpenArchiveFd(fd_.get(), path_.c_str(), &zip_handle_, false);",
            "package.cpp OpenArchiveFd close_fd=false",
        )
        pkg.write_text(pkg_text, encoding="utf-8")
    require(
        "OpenArchiveFd(fd_.get(), path_.c_str(), &zip_handle_, false)" in pkg_text,
        "package.cpp missing OpenArchiveFd close_fd=false",
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: patch-pbrp-recovery.py <PBRP source root>", file=sys.stderr)
        return 2
    root = Path(sys.argv[1]).resolve()
    require((root / "bootable/recovery").is_dir(), f"{root} is not a PBRP source tree")

    patch_first_stage_modules(root)
    print("  ok  system/core/init/first_stage_init.cpp")
    patch_soong_gomemlimit(root)
    print("  ok  build/soong/ui/build/soong.go")
    patch_usb_mtp_adb_fallback(root)
    print("  ok  bootable/recovery/etc/init.rc")
    patch_logd_nonfatal_sched(root)
    print("  ok  system/logging/logd/main.cpp")
    patch_libhardware_legacy_suspend(root)
    print("  ok  hardware/libhardware_legacy/power.cpp (non-blocking SystemSuspend)")
    patch_weaver_timeout(root)
    print("  ok  system/vold/Weaver1.{h,cpp} + Android.{bp,mk} (AIDL Weaver V2)")
    patch_vold_decrypt_fixes(root)
    print("  ok  system/vold/{KeyUtil,FsCrypt,KeyStorage,Keystore,Decrypt}.cpp")
    patch_fs_mgr_vab_recovery(root)
    print("  ok  system/core/fs_mgr (Virtual A/B recovery COW loop + deferred cleanup)")
    patch_ab_ota_super_unmap(root)
    print("  ok  bootable/recovery/{partitions.hpp,partitionmanager.cpp,twrpinstall/{twinstall,package}.cpp} (A/B OTA super unmap + VAB workspace + sideload)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
