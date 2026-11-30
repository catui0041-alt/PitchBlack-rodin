# rodin runtime deep review

**Verdict: NOT FLASH-READY. No perfect/boot-safe claim is supported.**

Scope: `f62c2be` runtime tools and their packer/workflow call chain, stock and
PBRP cached ELF/config archives, device properties and module-loader startup.
The specialized GSD reviewer agent is unavailable in this harness; this review
was performed inline, without substituting an unrelated agent.

## Critical findings

1. **Private-runtime environment discarded.** Stock binary policy denies
   `init -> recovery`, `init -> adbd`, and `init -> fastbootd` process:noatsecure.
   Official bionic ignores LD_LIBRARY_PATH at AT_SECURE. The previous per-service
   setenv approach could pass the Python simulation but not select private libs
   on an enforcing device. Local fix: embed DT_RUNPATH in retained AArch64 ELF
   executables and libraries after removing firmware-owned paths. No stock init,
   linker or ueventd patching is permitted. Test evidence: stock linker --list
   with no LD variables selects private service libraries and stock init libs.

2. **Static validator could hide an ABI failure.** It assumed private search
   paths not actually present in ELF, discarded symbol versions, and could union
   exports from both the stock and private libc++ when a fallback library needed
   the same SONAME. Local fix: use requesting ELF RUNPATH, retain versioned names
   and visibility, reuse first-selected dependency names in breadth-first order.
   New negative tests cover each case. The old cached protobuf fallback is now
   rejected, not treated as proof that recovery can run.
   Extended review: a symlink cycle could previously produce a successful empty
   closure. Guest file/directory symlinks now resolve with loop/missing-target
   rejection and no host filesystem access. Nine core executables and named
   packaged TEE/touch services are checked, without assuming extra search paths.

3. **Successful builds still expose known-hanging release names.** The HOS pair
   and historical alias still use the uncleaned release runtime, not ISOLATED.
   Local fix: remove generated flash commands and explicitly mark all images
   not approved for flashing. This does not repair those release variants.

4. **Unnecessary metadata key deletion opt-in.** device.mk enabled
   ro.crypto.metadata_init_delete_all_keys.enabled. AOSP vold read_key can invoke
   Keystore::deleteAllKeys when the first metadata key is absent. Local fix:
   disable the opt-in. No evidence shows this path ran on the tester's device;
   do not claim it caused the hang or that it explains lost data.

5. **Packer mutated its inputs and exposed outputs before failure.** Trimming
   and AVB-disabled fstab edits ran in the Android build root; diagnostics could
   fail after legacy images had already been written. Local fix: disposable
   root and private output staging, publishing only after the requested run
   succeeds. AOSP-only cannot reuse an earlier HOS alias. Synthetic regression
   tests demonstrate the bugs before the fix and pass afterward; no real new
   image has been built. The UBSan library directly required by secure-element
   is no longer trimmed; this does not repair its remaining runtime chain.

## Warnings / unresolved compatibility

- Root init.recovery.rodin-modules.rc was not imported, and stock recovery only
  starts default/hal, not late_start. The initially added explicit startup was
  withdrawn after comparing successful ports: local Global SCP/touch hashes
  match unmodified inputs, and the references disable their SCP firmware path.
  ISOLATED imports the service but does not start it; the service is disabled
  and the helper now fails closed without loading any recovery-only module.
  Module KMI, dependencies and touchscreen operation remain untested; a
  different vermagic alone is not conclusive under MODVERSIONS.
- Replacing recovery init with stock init loses PBRP-specific setup, including
  hwbinder/vndbinder and temporary keystore directories seen in PBRP's init.rc.
  Runtime library selection is not enough to certify decryption or HAL startup.
  No speculative binder/policy changes were applied without further evidence.
- Stock/PBRP graphics formats differ (BGRA property versus RGBX board setting).
  Display initialization and touch cannot be certified by ELF checks.
- AT_SECURE is not an SELinux access test. Offline policy queries allow the
  three primary domains read/map/execute on rootfs and system_lib_file, but this
  does not cover every device node, property, helper or HAL call they need.
- Static checking does not model all linker namespaces, symbol provider/version
  tables, dlopen behavior, constructors or every service. `linker64 --list`
  intentionally skips execution and is not a complete relocation test.
- AOSP variants still need an actual matching AOSP vendor_boot baseline. No
  AOSP binary was built or verified in this review. Do not substitute HOS.
- The exact hanging release filename, current active slot/ROM revision and
  device logs remain unconfirmed. No complete hardware root cause is proven.
- The first-stage /init normally comes from the generic init_boot ramdisk,
  loaded last. Stock /system/bin/init is recovery second-stage init. The supplied
  image is now inspected but its Android 16 payload conflicts with Android 15
  AVB properties; matching stock/installed identity and LK selection remain
  unverified. Do not attribute normal-boot failure solely to overwriting
  /system/bin/init or assume LK loads RECOVERY in normal boot. See
  rodin-init-boot-REVIEW.md; its actual static /init performs the second-stage
  handoff without using the recovery's dynamic libraries for its own execution.
- Correction: stock /system device VINTF fragments are intentional for
  VintfObjectRecovery, which the stock manager imports. Local /vendor HAL
  fragments are outside that API's scan; the PBRP manager's actual API/build
  still needs validation. Do not assume ordinary Android VINTF placement.
  See rodin-vintf-tee-touch-REVIEW.md for full-cached-payload findings, absolute
  TouchReport path gaps, TA correlations and unverified device permissions.
- Default startup retains a duplicate servicemanager definition in the PBRP
  recovery domain, even in the stock-init rc projection. keystore2 does have
  an explicit start, but its tmp database directory is not created there.
  The six packaged TEE/touch binaries lack service definitions in that audit.
- The shared-import CRC subset and module_layout agree across local recovery
  and stock modules despite differing release strings. This is partial static
  evidence, not live exported-CRC/module acceptance or SCP initialization proof.

## Validation performed

- 41 unit regression tests: pass (including disposable packaging/collection,
  the firmware fstab symlink guard, and the disabled/fail-closed module
  service and static ARM32 parted, which must
  not be sent to patchelf; kernel COMPAT support is still a runtime prerequisite).
- Final verify-tree.sh from /tmp/opencode: 92 checks, zero failures, with VINTF
  and release-string warnings. Earlier 105/106 counts included 16 syntax checks
  on an ignored reference cache; discovery now excludes it without deleting it.
- git diff --check: pass.
- Actual stock sepolicy offline access queries: noatsecure denied for all three
  primary services; read/map/execute allowed for rootfs/system_lib_file.
- Actual stock linker library-selection probes in temporary chroots: no device,
  block-partition or SELinux filesystem mounts; recovery itself never executed.
- RUNPATH prototype uses cached old, incomplete PBRP payload, not a fresh build.
  Init/adbd static closure passes; recovery/fastbootd correctly fail on stock
  protobuf's __libcpp_verbose_abort reference. This is negative-test evidence,
  **not** a validated candidate artifact.
- Rechecked actual cached ELF bytes with the extended guest resolver: init,
  adbd, servicemanager, keystore2 and logd still pass the limited static subset;
  recovery/fastbootd still correctly reject the stock protobuf C++ mismatch.
  This limited probe does not contain every service and is not a complete image.
- Run 41529988109: cancellation confirmed; no image recommended from it.

## Before another hardware test

0. Complete the architecture/module/init_boot gates in
   rodin-second-stage-CONTRACT.md and rodin-successful-ports-REVIEW.md before
   launching another cloud build. The contract is proposed, not implemented.
1. Cloud-build the hardened source once and retain build outputs/logs. Verify
   the actual packed candidate, not just the source staging tree.
2. Verify every checksum (including consolidated sums and alias), AVB NONE
   footer/fingerprint, DTB wrapper, v4 fragment metadata/board IDs and sizes.
3. Compare decompressed platform byte-for-byte with the tester's matching stock
   platform; compare first-stage executable/library bytes and archive modes.
4. Verify actual ELF paths/versions and imported service overrides in the packed
   recovery; check remaining startup/binder/key-service prerequisites.
5. Record that GUI, modules, USB, decryption and Android normal boot remain
   hardware-pending even if these checks pass. Agree one rollback-capable test
   with the tester; no wipe, bootloader lock, vbmeta/preloader/other-slot writes.

Sources: official android-15.0.0_r1 bionic linker_main.cpp/linker.cpp, system/core
init init.cpp/parser.cpp/import_parser.cpp/service_parser.cpp/service.cpp,
system/sepolicy private/init.te, Android common kernel module/version.c and vold
MetadataCrypt.cpp. Local evidence is under /tmp/opencode/rodin-official-audit and
/tmp/opencode/rodin-linker-check; temporary evidence paths are not portable.
