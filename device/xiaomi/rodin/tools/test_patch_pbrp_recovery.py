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
#include <stdlib.h>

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

LOGD_FIXTURE = """\
static void DropPrivs(bool klogd, bool auditd) {
    if (set_sched_policy(0, SP_BACKGROUND) < 0) {
        PLOG(FATAL) << "failed to set background scheduling policy";
    }
}
"""

POWER_NDK_FIXTURE = """\
static const std::shared_ptr<ISystemSuspend> getSystemSuspendServiceOnce() {
    static std::shared_ptr<ISystemSuspend> suspendService =
        []() -> std::shared_ptr<ISystemSuspend> {
        std::string suspendServiceName =
            ISystemSuspend::descriptor + std::string("/default");
        return ISystemSuspend::fromBinder(ndk::SpAIBinder(
            AServiceManager_waitForService(suspendServiceName.c_str())));
    }();
    return suspendService;
}
"""

POWER_CPP_SM_FIXTURE = """\
sp<ISystemSuspend> getSystemSuspendServiceOnce() {
    return interface_cast<ISystemSuspend>(
        defaultServiceManager()->waitForService(String16("android.system.suspend.ISystemSuspend/default")));
}
"""

POWER_CPP_HELPER_FIXTURE = """\
sp<ISystemSuspend> getSystemSuspendServiceOnce() {
    return android::waitForService<ISystemSuspend>(String16("android.system.suspend.ISystemSuspend/default"));
}
"""

PARTITIONS_HPP_FIXTURE = """\
class TWPartitionManager {
public:
\tbool Unmap_Super_Devices();
};
"""

PARTITIONMANAGER_CPP_FIXTURE = """\
bool TWPartitionManager::Unmap_Super_Devices() {
\treturn true;
}
"""

TWINSTALL_CPP_FIXTURE = """\
#include <unistd.h>
static int Run_Update_Binary(const char *path, int* wipe_cache, zip_type ztype) {
\t\tret_val = abupdate_binary_command(path, 0, pipe_fd[1], &args);
\tpid_t pid = fork();
\tif (pid == 0) {
\t\tclose(pipe_fd[0]);
\t\texecve(chr_args[0], const_cast<char**>(chr_args), environ);
\t\t_exit(-1);
\t}
\tint waitrc = TWFunc::Wait_For_Child(pid, &status, "Updater");
\treturn INSTALL_SUCCESS;
}
int TWinstall_zip(const char* path, int* wipe_cache, bool check_for_digest) {
\tauto package = Package::CreateMemoryPackage(path);
\t\tif (FindEntry(Zip, ab_binary_name, &ab_binary_entry) == 0) {
\t\t\t// We need this so backuptool can do its magic
\t\t\tbool system_mount_state = PartitionManager.Is_Mounted_By_Path(PartitionManager.Get_Android_Root_Path());
\t\t\tbool vendor_mount_state = PartitionManager.Is_Mounted_By_Path("/vendor");
\t\t\tPartitionManager.Mount_By_Path(PartitionManager.Get_Android_Root_Path(), false);
\t\t\tPartitionManager.Mount_By_Path("/vendor", false);
\t\t\tret_val = Run_Update_Binary(path, wipe_cache, AB_OTA_ZIP_TYPE);
\t\t\tif (!vendor_mount_state)
\t\t\t\tPartitionManager.UnMount_By_Path("/vendor", false);
\t\t\tif (!system_mount_state)
\t\t\t\tPartitionManager.UnMount_By_Path(PartitionManager.Get_Android_Root_Path(), false);
\t\t}
\treturn ret_val;
}
"""

PACKAGE_CPP_FIXTURE = """\
  if (auto err = OpenArchiveFd(fd_.get(), path_.c_str(), &zip_handle_); err != 0) {
"""

IMAGE_MANAGER_H_FIXTURE = """\
class IImageManager {
    virtual bool RemoveAllImages() = 0;
};
class ImageManager : public IImageManager {
    bool RemoveAllImages() override;
};
"""

BINDER_CPP_FIXTURE = """\
class ImageManagerBinder {
    bool RemoveAllImages() override;
};
bool ImageManagerBinder::DisableImage(const std::string& name) {
    return true;
}
"""

IMAGE_MANAGER_CPP_FIXTURE = """\
bool ImageManager::MapImageDevice() {
#ifndef __ANDROID_RAMDISK__
    if (!MapWithDmLinear(*partition_opener_.get(), name, timeout_ms, path)) {
        return false;
    }
#else
    // In recovery, we can *only* use device-mapper, since partitions aren't
    // mounted. That also means we cannot call GetBlockDeviceForFile.
    if (!MapWithDmLinear(*partition_opener_.get(), name, timeout_ms, path)) {
        return false;
    }
#endif
    return true;
}
bool ImageManager::Validate() {
    return true;
}
bool ImageManager::RemoveDisabledImages() {
    return true;
}
"""

SNAPSHOT_CPP_FIXTURE = """\
    if (device_->IsRecovery() || device_->IsFirstStageInit()) {
        ok = images_->MapImageWithDeviceMapper(opener, cow_image_name, &cow_dev);
    }
        if (!EnsureImageManager() || !images_->RemoveAllImages()) {
            LOG(ERROR) << "Could not remove all snapshot artifacts";
            return false;
        }
"""

VOLD_BP_FIXTURE = """\
    shared_libs: [
        "android.hardware.security.keymint-V3-ndk",
    ],
"""

RECOVERY_MK_FIXTURE = """\
        android.hardware.weaver@1.0 \\
"""

WEAVER_H_FIXTURE = """\
#include <android/hardware/weaver/1.0/IWeaver.h>
class Weaver {
\tpublic:
\t\texplicit operator bool() { return mDevice.get() != nullptr; }
\tprivate:
\t\tsp<hardware::weaver::V1_0::IWeaver> mDevice;
\t\thardware::weaver::V1_0::WeaverConfig config;
};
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

bool Weaver::GetSlots(uint32_t* slots) {
\tif (!GetConfig())
\t\treturn false;
\t*slots = config.slots;
\treturn true;
}

bool Weaver::GetKeySize(uint32_t* keySize) {
\tif (!GetConfig())
\t\treturn false;
\t*keySize = config.keySize;
\treturn true;
}

bool Weaver::GetValueSize(uint32_t* valueSize) {
\tif (!GetConfig())
\t\treturn false;
\t*valueSize = config.valueSize;
\treturn true;
}

bool Weaver::WeaverVerify(const uint32_t slot, const void* weaver_key, std::vector<uint8_t>* payload) {
\tconst auto readRet = mDevice->read(slot, key, [&](WeaverReadStatus s, WeaverReadResponse r) {
\t});
\treturn false;
}

}  // namespace vold
}  // namespace android
"""

KEYUTIL_FIXTURE = """\
#include <fcntl.h>
    if (ioctl(fd, FS_IOC_ADD_ENCRYPTION_KEY, arg) != 0) {
        PLOG(ERROR) << "Failed to install fscrypt key to " << mountpoint;
        return false;
    }
    if (!installProvisioningKey(key, ref, arg->key_spec)) return false;
"""

FSCRYPT_FIXTURE = """\
    KeyBuffer device_key;
install:
    if (!retrieveOrGenerateKey(device_key_path, device_key_temp, kEmptyAuthentication,
                               makeGen(s_data_options), &device_key))
        return false;

    // This initializes s_device_policy, which is a global variable so that
    // fscrypt_init_user0() can access it later.
    if (!install_storage_key(DATA_MNT_POINT, s_data_options, device_key, &s_device_policy)) {
        if (retry) {
            printf("Trying %s wrappedkey\\n", s_data_options.use_hw_wrapped_key ? "without" : "with");
            GetEntryForMountPoint(&fstab_default, DATA_MNT_POINT)->fs_mgr_flags.wrapped_key =
                s_data_options.use_hw_wrapped_key = !s_data_options.use_hw_wrapped_key;
            retry = false;
            goto install;
        }
        return false;
    }
    KeyBuffer per_boot_key;
    if (!generateStorageKey(makeGen(s_data_options), &per_boot_key)) return false;
    EncryptionPolicy per_boot_policy;
    if (!install_storage_key(DATA_MNT_POINT, s_data_options, per_boot_key, &per_boot_policy))
        return false;
"""

KEYSTORAGE_FIXTURE = """\
    if (TEMP_FAILURE_RETRY(mkdir(temp_dir.c_str(), 0700)) == -1) {
        PLOG(ERROR) << "key mkdir " << temp_dir;
    }
    // if (!opHandle.getUpgradedBlob()) return opHandle;
"""

KEYSTORE_FIXTURE = """\
    if (output) *output = std::string(out_vec->begin(), out_vec->end());
"""

DECRYPT_FIXTURE = """\
#include "Weaver1.h"
#include "KeyStorage.h"
\tconst unsigned char* byteptr = (const unsigned char*)weaver_data.data();
\twd->version = *byteptr;
\t// printf("weaver version %i\\n", wd->version);
\tconst int* intptr = (const int*)weaver_data.data() + sizeof(unsigned char);
\twd->slot = *intptr;
\t\t\t::ndk::SpAIBinder keystoreBinder(AServiceManager_checkService("android.system.keystore2.IKeystoreService/default"));
\t\t\tauto keystore = ks2::IKeystoreService::fromBinder(keystoreBinder);
\t\t\tauto rc = keystore->getKeyEntry(keyDescriptor(keystore_alias), &keyEntryResponse);
\t\t\tauto begin_rc = keyResponse.iSecurityLevel->createOperation(
\t\t\t\tkeyResponse.metadata.key, begin_params.vector_data(), true,
\t\t\t\t&encOperationResponse);
\t\t\tif (!begin_rc.isOk()) {
\t\t\t\tprintf("Begin Operation failed\\n");
\t\t\t\treturn disk_decryption_secret_key;
\t\t\t}
\t\t\tstd::optional<std::vector<uint8_t>> optPlaintext;

\t\t\tbegin_rc = encOperationResponse.iOperation->finish(cipher_text_hidlvec, {}, &optPlaintext);
\t\t\tif (!begin_rc.isOk()) {
\t\t\t\tprintf("finish reponse failed");
\t\t\t\treturn disk_decryption_secret_key;
\t\t\t}

\t\t\tsize_t keystore_result_size = optPlaintext->size();
\t\t\tEVP_CIPHER_CTX *d_ctx = EVP_CIPHER_CTX_new();
\t\t\tconst unsigned char* key = (const unsigned char*)personalized_application_id; // The key is the now personalized copy of the application ID
\t\t\t// printf("key: "); output_hex((const unsigned char*)key, 32); printf("\\n");
\t\t\tEVP_DecryptInit(d_ctx, EVP_aes_256_gcm(), key, intermediate_iv);
\t\t\tunsigned char* secret_key = (unsigned char*)malloc(cipher_size);
\t\t\tif (!secret_key) {
\t\t\t\tprintf("malloc failure on secret key\\n");
\t\t\t\treturn disk_decryption_secret_key;
\t\t\t}
\t\t\tEVP_DecryptUpdate(d_ctx, secret_key, &actual_size, intermediate_cipher_text, cipher_size);
\t\t\tunsigned char tag[AES_BLOCK_SIZE];
\t\t\tEVP_CIPHER_CTX_ctrl(d_ctx, EVP_CTRL_GCM_SET_TAG, 16, tag);
\t\t\tEVP_DecryptFinal_ex(d_ctx, secret_key + actual_size, &final_size);
\t\t\tEVP_CIPHER_CTX_free(d_ctx);
\t\t\tfree(personalized_application_id);
\t\t\tfree(keystore_result);
\t\t\tint secret_key_real_size = actual_size - 16;
\t\tvoid* weaver_secret = PersonalizedHashBinary(PERSONALISATION_WEAVER_PASSWORD, (const char*)weaver_payload.data(), weaver_payload.size());
\t\t// printf("weaver secret: "); output_hex((unsigned char*)weaver_secret, SHA512_DIGEST_LENGTH); printf("\\n");
\t\t// The application ID is the password token and weaver secret appended to each other
\t\tmemcpy((void*)&application_id[0], (void*)&password_token[0], PASSWORD_TOKEN_SIZE);
\t\tmemcpy((void*)&application_id[PASSWORD_TOKEN_SIZE], weaver_secret, SHA512_DIGEST_LENGTH);
\t\tmemcpy((void*)&application_id[0], (void*)&password_token[0], PASSWORD_TOKEN_SIZE);
\t\tmemcpy((void*)&application_id[PASSWORD_TOKEN_SIZE], secdiscardable, SHA512_DIGEST_LENGTH);
\t\tpassword_data_struct pwd;
\t\tif (!Get_Password_Data(spblob_path, handle_str, &pwd)) {
\t\tprintf("using default password\\n");
\t\treturn 0; // We'll try the default password
"""


class TestPatchPbrpRecovery(unittest.TestCase):
    def _make_tree(self, tmp: str) -> Path:
        root = Path(tmp)
        files = {
            "system/core/init/first_stage_init.cpp": FIRST_STAGE_FIXTURE,
            "build/soong/ui/build/soong.go": SOONG_FIXTURE,
            "bootable/recovery/etc/init.rc": INIT_RC_FIXTURE,
            "bootable/recovery/Android.mk": RECOVERY_MK_FIXTURE,
            "bootable/recovery/libtar/Android.mk": RECOVERY_MK_FIXTURE,
            "system/logging/logd/main.cpp": LOGD_FIXTURE,
            "hardware/libhardware_legacy/power.cpp": POWER_NDK_FIXTURE,
            "system/vold/Android.bp": VOLD_BP_FIXTURE,
            "system/vold/Weaver1.h": WEAVER_H_FIXTURE,
            "system/vold/Weaver1.cpp": WEAVER_FIXTURE,
            "system/vold/KeyUtil.cpp": KEYUTIL_FIXTURE,
            "system/vold/FsCrypt.cpp": FSCRYPT_FIXTURE,
            "system/vold/KeyStorage.cpp": KEYSTORAGE_FIXTURE,
            "system/vold/Keystore.cpp": KEYSTORE_FIXTURE,
            "system/vold/Decrypt.cpp": DECRYPT_FIXTURE,
            "bootable/recovery/partitions.hpp": PARTITIONS_HPP_FIXTURE,
            "bootable/recovery/partitionmanager.cpp": PARTITIONMANAGER_CPP_FIXTURE,
            "bootable/recovery/twrpinstall/twinstall.cpp": TWINSTALL_CPP_FIXTURE,
            "bootable/recovery/twrpinstall/package.cpp": PACKAGE_CPP_FIXTURE,
            "system/core/fs_mgr/libfiemap/include/libfiemap/image_manager.h": IMAGE_MANAGER_H_FIXTURE,
            "system/core/fs_mgr/libfiemap/binder.cpp": BINDER_CPP_FIXTURE,
            "system/core/fs_mgr/libfiemap/image_manager.cpp": IMAGE_MANAGER_CPP_FIXTURE,
            "system/core/fs_mgr/libsnapshot/snapshot.cpp": SNAPSHOT_CPP_FIXTURE,
        }
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    def _run_all(self, root: Path) -> None:
        PATCHER.patch_first_stage_modules(root)
        PATCHER.patch_soong_gomemlimit(root)
        PATCHER.patch_usb_mtp_adb_fallback(root)
        PATCHER.patch_logd_nonfatal_sched(root)
        PATCHER.patch_libhardware_legacy_suspend(root)
        PATCHER.patch_weaver_timeout(root)
        PATCHER.patch_vold_decrypt_fixes(root)
        PATCHER.patch_fs_mgr_vab_recovery(root)
        PATCHER.patch_ab_ota_super_unmap(root)

    def test_all_patches_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_tree(tmp)
            self._run_all(root)

            first_stage = (root / "system/core/init/first_stage_init.cpp").read_text(encoding="utf-8")
            self.assertIn("rodin_is_stock_gki_kmi", first_stage)
            self.assertIn("#include <string.h>", first_stage)
            self.assertIn("rodin: prefer the highest compatible patchlevel", first_stage)

            logd = (root / "system/logging/logd/main.cpp").read_text(encoding="utf-8")
            self.assertIn('PLOG(WARNING) << "failed to set background scheduling policy";', logd)
            self.assertNotIn("PLOG(FATAL)", logd)

            power = (root / "hardware/libhardware_legacy/power.cpp").read_text(encoding="utf-8")
            self.assertIn("// rodin: non-blocking SystemSuspend lookup in recovery", power)
            self.assertIn("AServiceManager_checkService(suspendServiceName.c_str())", power)
            self.assertNotIn("waitForService", power)

            weaver = (root / "system/vold/Weaver1.cpp").read_text(encoding="utf-8")
            self.assertIn("#include <stdio.h>", weaver)
            self.assertIn('access("/dev/p73", F_OK) == 0', weaver)
            self.assertIn("AServiceManager_isDeclared", weaver)
            self.assertIn("mAidlDevice->read(", weaver)
            self.assertIn("IWeaver::tryGetService()", weaver)
            self.assertNotIn("IWeaver::getService()", weaver)

            keyutil = (root / "system/vold/KeyUtil.cpp").read_text(encoding="utf-8")
            self.assertIn("rodin: ignoring installProvisioningKey failure", keyutil)
            self.assertIn("FS_IOC_ADD_ENCRYPTION_KEY failed", keyutil)

            fscrypt = (root / "system/vold/FsCrypt.cpp").read_text(encoding="utf-8")
            self.assertIn("rodin: restore wrapped_key flag", fscrypt)

            ks = (root / "system/vold/KeyStorage.cpp").read_text(encoding="utf-8")
            self.assertIn("    if (!opHandle.getUpgradedBlob()) return opHandle;\n", ks)
            self.assertIn("errno != EEXIST", ks)

            keystore = (root / "system/vold/Keystore.cpp").read_text(encoding="utf-8")
            self.assertIn("if (output && out_vec)", keystore)

            dec = (root / "system/vold/Decrypt.cpp").read_text(encoding="utf-8")
            self.assertIn("rodin: safe big-endian .weaver slot parse", dec)
            self.assertIn("rodin: guard null keystore2/optional", dec)
            self.assertGreater(dec.index('#include "Weaver1.h"'), dec.index('#include "KeyStorage.h"'))

            hpp = (root / "bootable/recovery/partitions.hpp").read_text(encoding="utf-8")
            self.assertIn("bool Unmap_Super_Devices_For_Ota();", hpp)
            pm = (root / "bootable/recovery/partitionmanager.cpp").read_text(encoding="utf-8")
            self.assertIn("bool TWPartitionManager::Unmap_Super_Devices_For_Ota()", pm)
            ti = (root / "bootable/recovery/twrpinstall/twinstall.cpp").read_text(encoding="utf-8")
            self.assertIn("#include <fstream>", ti)
            self.assertIn("rodin: unmap super before A/B OTA", ti)
            self.assertIn("PartitionManager.Unmap_Super_Devices_For_Ota();", ti)
            self.assertIn("rodin: capture update_engine_sideload stderr", ti)
            self.assertIn('gui_print("UE: %s\\n", l.c_str());', ti)
            self.assertIn("rodin: file-backed package for /sideload", ti)
            self.assertIn("Package::CreateFilePackage(", ti)
            self.assertIn("rodin: prepare Virtual A/B workspace", ti)
            self.assertIn("mkdir -p /metadata/ota/snapshots /metadata/gsi/ota", ti)
            self.assertIn("mkdir -p /data/gsi/ota", ti)
            self.assertNotIn('PartitionManager.Mount_By_Path("/vendor", false);', ti)

            pkg = (root / "bootable/recovery/twrpinstall/package.cpp").read_text(encoding="utf-8")
            self.assertIn("OpenArchiveFd(fd_.get(), path_.c_str(), &zip_handle_, false);", pkg)

            im_h = (root / "system/core/fs_mgr/libfiemap/include/libfiemap/image_manager.h").read_text(encoding="utf-8")
            self.assertIn("virtual bool DisableAllImages() = 0;", im_h)
            self.assertIn("bool DisableAllImages() override;", im_h)

            binder = (root / "system/core/fs_mgr/libfiemap/binder.cpp").read_text(encoding="utf-8")
            self.assertIn("bool ImageManagerBinder::DisableAllImages()", binder)

            im_cpp = (root / "system/core/fs_mgr/libfiemap/image_manager.cpp").read_text(encoding="utf-8")
            self.assertIn("bool ImageManager::DisableAllImages()", im_cpp)
            self.assertIn("Deferring disabled image cleanup until normal boot", im_cpp)
            self.assertIn("rodin: loop-map recovery backing image", im_cpp)
            self.assertIn("MapWithLoopDevice(name, timeout_ms, path)", im_cpp)

            snap = (root / "system/core/fs_mgr/libsnapshot/snapshot.cpp").read_text(encoding="utf-8")
            self.assertIn("rodin: let recovery MapImageDevice choose loop", snap)
            self.assertIn("if (device_->IsFirstStageInit()) {", snap)
            self.assertIn("images_->DisableAllImages()", snap)

            tracked = (
                "system/core/init/first_stage_init.cpp",
                "build/soong/ui/build/soong.go",
                "bootable/recovery/etc/init.rc",
                "bootable/recovery/Android.mk",
                "bootable/recovery/libtar/Android.mk",
                "system/logging/logd/main.cpp",
                "hardware/libhardware_legacy/power.cpp",
                "system/vold/Android.bp",
                "system/vold/Weaver1.h",
                "system/vold/Weaver1.cpp",
                "system/vold/KeyUtil.cpp",
                "system/vold/FsCrypt.cpp",
                "system/vold/KeyStorage.cpp",
                "system/vold/Keystore.cpp",
                "system/vold/Decrypt.cpp",
                "bootable/recovery/partitions.hpp",
                "bootable/recovery/partitionmanager.cpp",
                "bootable/recovery/twrpinstall/twinstall.cpp",
                "bootable/recovery/twrpinstall/package.cpp",
                "system/core/fs_mgr/libfiemap/include/libfiemap/image_manager.h",
                "system/core/fs_mgr/libfiemap/binder.cpp",
                "system/core/fs_mgr/libfiemap/image_manager.cpp",
                "system/core/fs_mgr/libsnapshot/snapshot.cpp",
            )
            snapshot = {rel: (root / rel).read_text(encoding="utf-8") for rel in tracked}
            self._run_all(root)
            for rel, expected in snapshot.items():
                self.assertEqual((root / rel).read_text(encoding="utf-8"), expected, rel)

    def test_power_cpp_variants_and_idempotency(self) -> None:
        for label, fixture, expected in (
            (
                "defaultServiceManager",
                POWER_CPP_SM_FIXTURE,
                "defaultServiceManager()->checkService(",
            ),
            (
                "android::waitForService",
                POWER_CPP_HELPER_FIXTURE,
                "android::checkService<ISystemSuspend>(",
            ),
        ):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                power_cpp = root / "hardware/libhardware_legacy/power.cpp"
                power_cpp.parent.mkdir(parents=True, exist_ok=True)
                power_cpp.write_text(fixture, encoding="utf-8")

                PATCHER.patch_libhardware_legacy_suspend(root)
                first = power_cpp.read_text(encoding="utf-8")
                self.assertIn("// rodin: non-blocking SystemSuspend lookup in recovery", first)
                self.assertIn(expected, first)
                self.assertNotIn("waitForService", first)

                PATCHER.patch_libhardware_legacy_suspend(root)
                self.assertEqual(power_cpp.read_text(encoding="utf-8"), first)

    def test_missing_anchor_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = self._make_tree(tmp)
            (root / "system/vold/Weaver1.cpp").write_text("// unexpected\n", encoding="utf-8")
            with self.assertRaises(PATCHER.PatchError):
                PATCHER.patch_weaver_timeout(root)


if __name__ == "__main__":
    unittest.main()
