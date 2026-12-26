#!/usr/bin/env python3
"""Unit tests for patch-pbrp-recovery.py against live PBRP android-14.0 anchors."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

PATCHER_PATH = Path(__file__).resolve().parent / "patch-pbrp-recovery.py"
SPEC = importlib.util.spec_from_file_location("patch_pbrp_recovery", PATCHER_PATH)
assert SPEC and SPEC.loader
PATCHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PATCHER)


FIRST_STAGE_FIXTURE = """\
    while ((entry = readdir(base_dir.get()))) {
        if (entry->d_type != DT_DIR) {
            continue;
        }
        int dir_major, dir_minor;
        if (sscanf(entry->d_name, "%d.%d", &dir_major, &dir_minor) != 2 || dir_major != major ||
            dir_minor != minor) {
            continue;
        }
        module_dirs.emplace_back(entry->d_name);
    }

    std::sort(module_dirs.begin(), module_dirs.end());
"""

SOONG_FIXTURE = """\
\tif pb.debugPort != "" {
\t\tinvocationEnv["GODEBUG"] = "asyncpreemptoff=1"
\t}

\tvar allArgs []string
"""

INIT_RC_FIXTURE = """\
on property:sys.usb.config=adb && property:sys.usb.ffs.ready=1 && property:sys.usb.configfs=1
    write /config/usb_gadget/g1/idProduct 0xD001
    write /config/usb_gadget/g1/configs/b.1/strings/0x409/configuration "adb"
    symlink /config/usb_gadget/g1/functions/ffs.adb /config/usb_gadget/g1/configs/b.1/f1
    write /config/usb_gadget/g1/UDC ${sys.usb.controller}
    setprop sys.usb.state ${sys.usb.config}
"""

WEAVER_FIXTURE = """\
#include <android/hardware/weaver/1.0/IWeaver.h>

#include <iostream>

namespace android {
namespace vold {

Weaver::Weaver() {
\tmDevice = ::android::hardware::weaver::V1_0::IWeaver::getService();
\tGottenConfig = false;
}

bool Weaver::GetConfig() {
\tif (GottenConfig)
\t\treturn true;

\tWeaverStatus status;
\treturn true;
}

}  // namespace vold
}  // namespace android
"""


class TestPatchPbrpRecovery(unittest.TestCase):
    def _make_tree(self, tmp: str) -> Path:
        root = Path(tmp)
        files = {
            "system/core/init/first_stage_init.cpp": FIRST_STAGE_FIXTURE,
            "build/soong/ui/build/soong.go": SOONG_FIXTURE,
            "bootable/recovery/etc/init.rc": INIT_RC_FIXTURE,
            "system/vold/Weaver1.cpp": WEAVER_FIXTURE,
        }
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    def test_all_patches_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_tree(tmp)

            # First pass
            PATCHER.patch_first_stage_modules(root)
            PATCHER.patch_soong_gomemlimit(root)
            PATCHER.patch_usb_mtp_adb_fallback(root)
            PATCHER.patch_weaver_timeout(root)

            first_stage = (root / "system/core/init/first_stage_init.cpp").read_text(encoding="utf-8")
            self.assertIn("-android15-8-", first_stage)
            self.assertIn('sscanf(entry->d_name, "%d.%d%n"', first_stage)
            self.assertIn("rodin: prefer the highest compatible patchlevel", first_stage)

            soong = (root / "build/soong/ui/build/soong.go").read_text(encoding="utf-8")
            self.assertIn('pb.config.Environment().Get("GOMEMLIMIT")', soong)
            self.assertIn('invocationEnv["GOMEMLIMIT"] = v', soong)

            init_rc = (root / "bootable/recovery/etc/init.rc").read_text(encoding="utf-8")
            self.assertIn("on property:sys.usb.config=mtp,adb\n    start adbd\n", init_rc)
            self.assertIn("setprop sys.usb.state adb\n", init_rc)

            weaver = (root / "system/vold/Weaver1.cpp").read_text(encoding="utf-8")
            self.assertIn("#include <unistd.h>", weaver)
            self.assertIn('access("/dev/p73", F_OK) == 0', weaver)
            self.assertIn("IWeaver::tryGetService()", weaver)
            self.assertNotIn("IWeaver::getService()", weaver)
            self.assertIn("if (mDevice == nullptr)\n\t\treturn false;", weaver)

            snapshot = {
                rel: (root / rel).read_text(encoding="utf-8")
                for rel in (
                    "system/core/init/first_stage_init.cpp",
                    "build/soong/ui/build/soong.go",
                    "bootable/recovery/etc/init.rc",
                    "system/vold/Weaver1.cpp",
                )
            }

            # Second pass must be a no-op
            PATCHER.patch_first_stage_modules(root)
            PATCHER.patch_soong_gomemlimit(root)
            PATCHER.patch_usb_mtp_adb_fallback(root)
            PATCHER.patch_weaver_timeout(root)

            for rel, expected in snapshot.items():
                self.assertEqual((root / rel).read_text(encoding="utf-8"), expected)

    def test_missing_anchor_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_tree(tmp)
            (root / "system/vold/Weaver1.cpp").write_text("// unexpected\n", encoding="utf-8")
            with self.assertRaises(PATCHER.PatchError):
                PATCHER.patch_weaver_timeout(root)


if __name__ == "__main__":
    unittest.main()
