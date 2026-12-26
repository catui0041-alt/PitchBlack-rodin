#!/usr/bin/env python3
"""Apply the rodin recovery source fixes to a PBRP android-14.0 source checkout.

Anchors are verified against upstream PitchBlackRecoveryProject android-14.0:
  - system/core/init/first_stage_init.cpp
  - build/soong/ui/build/soong.go
  - bootable/recovery/etc/init.rc
  - system/vold/Weaver1.cpp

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
    """Use exact match first, else smart GKI KMI closest-patchlevel fallback."""
    path = source_root / "system/core/init/first_stage_init.cpp"
    text = path.read_text(encoding="utf-8")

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
            "        // the Android 15 GKI KMI contract (-android15-8-) and dir_patch <= run_patch.\n"
            "        // Non-GKI custom kernels still strictly require an exact uname -r match.\n"
            "        const char next = entry->d_name[version_end];\n"
            "        if (next == '.' || (next >= '0' && next <= '9')) {\n"
            "            int run_maj = 0, run_min = 0, run_patch = -1;\n"
            "            int dir_patch = -1;\n"
            '            bool gki_compat = strstr(uts.release, "-android15-8-") != nullptr &&\n'
            '                              strstr(entry->d_name, "-android15-8-") != nullptr &&\n'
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

    require(marker in text, "first_stage_init.cpp missing release-dir fallback guard after patch")
    require(sort_marker in text, "first_stage_init.cpp missing patchlevel sort comparator after patch")
    require(
        'sscanf(entry->d_name, "%d.%d%n"' in text,
        "first_stage_init.cpp fallback guard was not applied correctly",
    )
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
    """Keep ADB alive when PBRP requests sys.usb.config=mtp,adb.

    PBRP android-14.0 etc/init.rc has no ffs.mtp setup or mtp,adb trigger,
    yet TWPartitionManager::Enable_MTP() may set sys.usb.config=none (stopping
    adbd and clearing UDC) followed by sys.usb.config=mtp,adb. Without a
    trigger, ADB dies right after decryption on rodin.
    """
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


def patch_weaver_timeout(source_root: Path) -> None:
    """Bound HIDL Weaver service lookup so decryption never hangs forever.

    On custom kernels whose module_layout differs from Android 15 GKI, prebuilt
    p73.ko/nxp_i2c.ko cannot load if absent from vendor_dlkm, so Weaver may
    block inside /dev/p73 open retries. Skip Weaver when /dev/p73 is absent,
    bound tryGetService() to 5s, and guard null mDevice in GetConfig().
    """
    path = source_root / "system/vold/Weaver1.cpp"
    text = path.read_text(encoding="utf-8")

    marker = "rodin: bounded wait for HIDL IWeaver"
    if "#include <unistd.h>" not in text:
        text = replace_once(
            text,
            "#include <iostream>\n",
            "#include <iostream>\n#include <unistd.h>\n",
            "Weaver1.cpp unistd include",
        )
    if marker not in text:
        old = (
            "Weaver::Weaver() {\n"
            "\tmDevice = ::android::hardware::weaver::V1_0::IWeaver::getService();\n"
            "\tGottenConfig = false;\n"
            "}\n"
        )
        new = (
            "Weaver::Weaver() {\n"
            "\t// rodin: bounded wait for HIDL IWeaver (5s) so missing p73/nxp_i2c\n"
            "\t// fails cleanly instead of hanging forever on 'Trying decryption'.\n"
            "\tmDevice = nullptr;\n"
            '\tif (access("/dev/p73", F_OK) == 0) {\n'
            "\t\tfor (int attempt = 0; attempt < 50; ++attempt) {\n"
            "\t\t\tmDevice = ::android::hardware::weaver::V1_0::IWeaver::tryGetService();\n"
            "\t\t\tif (mDevice != nullptr) break;\n"
            "\t\t\tusleep(100000);\n"
            "\t\t}\n"
            "\t}\n"
            "\tGottenConfig = false;\n"
            "}\n"
        )
        text = replace_once(text, old, new, "Weaver1.cpp bounded service wait")

    if "if (mDevice == nullptr)\n\t\treturn false;" not in text:
        old_cfg = "\tWeaverStatus status;\n"
        new_cfg = (
            "\tif (mDevice == nullptr)\n"
            "\t\treturn false;\n"
            "\n"
            "\tWeaverStatus status;\n"
        )
        text = replace_once(text, old_cfg, new_cfg, "Weaver1.cpp GetConfig null guard")

    require(marker in text, "Weaver1.cpp missing bounded wait marker after patch")
    require('access("/dev/p73", F_OK) == 0' in text, "Weaver1.cpp missing /dev/p73 guard")
    require("if (mDevice == nullptr)" in text, "Weaver1.cpp missing mDevice null guard")
    require("IWeaver::getService()" not in text, "Weaver1.cpp still calls unbounded getService")
    path.write_text(text, encoding="utf-8")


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
    patch_weaver_timeout(root)
    print("  ok  system/vold/Weaver1.cpp")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
