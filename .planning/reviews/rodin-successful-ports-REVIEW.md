# rodin: successful-port comparison

Date: 2026-11-02. **Verdict: our tree remains NOT FLASH-READY.**

This is a source/evidence comparison, not an approval of another project's
images. External source was read at pinned revisions, never imported or applied.
Only small reference text/screenshots were retained outside the repository.
No external firmware, module, patch, recovery image or AOSP baseline was imported.
No cloud build or device/partition operation was performed during this review.

## Evidence levels and pinned sources

| Reference | Revision | What it establishes |
| --- | --- | --- |
| [NEESCHAL source](https://github.com/NEESCHAL-3/OrangeFox-rodin-source/tree/283d40e6a515cf92a121e37c488714e66ffc1b55) | `283d40e6a515cf92a121e37c488714e66ffc1b55` | Packaging/init/patch source plus detailed maintainer-reported runtime results. Not independent verification of our build. |
| [woshimaniubi8 source](https://github.com/woshimaniubi8/orangefox_twrp_device_xiaomi_rodin/tree/90b75c7a640e6012dfafd2a9b084547d5483e174) | `90b75c7a640e6012dfafd2a9b084547d5483e174` | Explicit platform sanitation, Global module inputs and a staged failure/fix history. |
| [RooTurkk report](https://github.com/RooTurkk/orangefox-rodin/blob/2dc373809d8e592219dc25c9ab1c57e146dc18c8/README.md) | `2dc373809d8e592219dc25c9ab1c57e146dc18c8` | Another publisher reports on-device FBE, MTP/ADB and system reboot; explicitly credits woshimaniubi8. A distribution/test report, not a third independent implementation. |
| [Fastbootd issue #1](https://github.com/woshimaniubi8/orangefox_twrp_device_xiaomi_rodin/issues/1) | comments reviewed 2026-11-02 | Independent reporter describes broken Fastbootd fixed by stock rollback. Maintainer's October 3 reply includes screenshots showing Fastbootd enumeration and `is-userspace: yes`; no reporter retest appears in the reviewed comments. |

RooTurkk's README image digest matches its GitHub release asset metadata:
`39970541b8185f3835fd053ff02127c9f4c2f52eed022105e0d18fd351af3924`.
The image itself was not downloaded or examined. NEESCHAL's baseline-document
digests differ from its latest release's digests: they identify different
artifacts, so documentation results cannot automatically certify the newest
release bytes. The previously found mohamed-zaitoon repository returned HTTP 404;
it is not used as verified evidence.

## 1. First-stage init is not recovery second-stage init

Official Android [generic boot](https://source.android.com/docs/core/architecture/partitions/generic-boot#init-binaries-and-symlinks)
and [vendor boot](https://source.android.com/docs/core/architecture/partitions/vendor-boot-partitions#multiple-vendor-ramdisks-version-4)
documentation specifies a generic ramdisk loaded last. For launch devices using
`init_boot`, this normally supplies the first-stage `/init` and overwrites the
vendor ramdisk's `/init -> /system/bin/init` symlink. `/system/bin/init` supplies
recovery second-stage init, not automatically the first executable at boot.

Official `android-15.0.0_r1` `init/first_stage_init.cpp` selects the recovery
module load list, handles `androidboot.force_normal_boot`, switches root/mounts
as appropriate, then executes `/system/bin/init selinux_setup`.
`init/util.cpp::IsRecoveryMode()` tests the presence of `/system/bin/recovery`;
the interaction with force-normal-boot and root switching matters.

Local PLATFORM has the `/init` symlink and stock `/system/bin/init`. There is
still no verified matching `init_boot.img` in the tree. Follow-up read-only
inspection of the supplied external image found regular static ARM64 `/init`
and the real `/system/bin/init selinux_setup` handoff, but Android 16 generic
payload / Android 15 AVB properties conflict. Its sibling vendor_boot exactly
matches our Global input; that does not establish the generic image as untouched
stock or currently installed. LK's selected fragment order/boot arguments remain
unaudited; see `rodin-init-boot-REVIEW.md`.

**Correction:** replacing PBRP's `/system/bin/init` does not, by itself, prove
that normal Android first-stage init was replaced or explain the POCO-logo hang.
Likewise, a recovery-only vendor_boot fails because it lacks required vendor
support; that alone does not prove LK loads RECOVERY during normal boot.

## 2. Preserve normal-boot support, not necessarily duplicate stock recovery

woshimaniubi8's `tools/build-system-compatible-vendor-boot.sh:176-257` explicitly
removes duplicate stock recovery programs, UI resources and selected service
definitions while retaining stock init/linker support, fstab, firmware and all
244 platform modules. It relocates the stock AIDL BootControl device manifest
from `/system/etc/vintf/manifest` to `/vendor/etc/vintf/manifest` and checks for
remaining device fragments under the framework directory.

Its callback retains the built recovery runtime and only seven recovery-specific
modules. Thus its intended recovery overlay differs materially from our CLEAN
and ISOLATED strategies, which retain stock second-stage init/common services.
Packed external runtime bytes were not inspected in this review.

NEESCHAL's callback also describes platform sanitation. Its current HOS packer,
however, consumes an opaque pinned, preassembled unified PLATFORM blob; the
reviewed packer does not recreate that blob's original sanitation. Consequently
the exact final unified blob contents are not source-confirmed here. Its docs
are not evidence that it preserves every byte of an untouched stock PLATFORM.

Our full PLATFORM preservation remains an experimental choice, not a hardware
requirement established by prior failures. Local cache was checked against the
current decompressed prebuilt and is identical:

- stock image SHA-256: `d69219243c3a779b4d8520326bf5ca9548aced2b8b2005d6f45d873c9aa85f60`
- PLATFORM cpio SHA-256: `f10037083cb6fa3ee76c795a3dff33b6fcd64bb61cc293c4e8b9aad887f2403b`
- 244 platform modules; stock recovery fragment carries no module metadata.
- Two stock device VINTF fragments remain under `/system/etc/vintf/manifest`:
  `android.hardware.boot-service.mtk.xml` and
  `android.hardware.health-service.example.xml`.

Those manifests need an actual merged VINTF check, not deletion based only on
another port's list. Stock init lacks PBRP's hwbinder/vndbinder setup and
temporary keystore directories. Private ELF library selection does not restore
those prerequisites. The validator originally checked four primary entrypoints;
it now checks nine core executables plus six named vendor services when packaged.
This is still not complete service/crypto/startup validation.

## 3. Their loaded SCP module is not our unmodified SCP driver

woshimaniubi8's README describes a pstore-recorded panic at 2.712 seconds in
`scp_region_info_init()` when a second-pass loader pulled SCP from vendor_dlkm.
It then reports an ADB/DRM-stable build without that second-pass loader, followed
by staged crypto/touch fixes. This is detailed maintainer-reported evidence;
the raw pstore file was not obtained, and our tester has supplied no such log.

Both reference module patchers make SCP registration a no-op and disable
Goodix/FocalTech SCP helpers while retaining the AP-side touch path. A module
appearing as loaded does **not** prove the full original SCP driver/firmware
initialization ran. The reference also avoids OrangeFox's second-pass
`TW_LOAD_VENDOR_MODULES` path. No such setting is enabled in our BoardConfig.

Our module digests match woshimaniubi8's declared **unmodified Global inputs**,
not its patched outputs:

| Local module | SHA-256 |
| --- | --- |
| `scp.ko` | `b23492d891d88afcb00637a49b19b5fa460e2ee2c297d7436dd2ada22cffcd17` |
| `goodix_core_rodin.ko` | `c0e54ace6d081d949db7b900b0f10f890b7bf9e5eb763878f3c6874b806178d7` |
| `focaltech_touch_rodin.ko` | `87c41bce1aa64d855b685c5105ed177fe499968d44b802b48d7bd620697fe9da` |

Offline local disassembly shows `scp_region_info_init()` dereferencing the
pointer stored in `scpreg` without a preceding null guard in that function.
Goodix/FocalTech `.modinfo` names SCP, `mtk_tinysys_ipi` and
`xiaomi_touch_dali` as dependencies. Explicit insmod ordering needs dependency
and exported-symbol validation, not only a list of filenames.

The offline local DTB contains `scp-mem-key` referencing
`mediatek,reserve-memory-scp_share`, but no reserved-memory node with that
compatible was found. The live bootloader may transform the DTB; the offline
absence is a risk indicator, not proof of the device's live memory map.

**Local safety change:** remove generated automatic module startup, mark the
module service `disabled`, and make the helper diagnostic-only/fail closed even
when manually invoked. It performs no insmod. Stock platform first-stage module
loading remains unchanged. Touch/haptics are deliberately not claimed working.
No external binary patches, offsets or bypass instructions were applied.

### CRC comparison and the corrected vermagic warning

Read-only ELF-section inspection compared each local module's `__versions`
against CRCs for the same **imports observed in the 244 stock modules**:

| Module | Matching shared imports / all versioned imports |
| --- | --- |
| FocalTech | 109 / 147 |
| Goodix | 126 / 167 |
| NXP I2C | 60 / 61 |
| p73 | 28 / 37 |
| SCP | 137 / 147 |
| haptics | 88 / 97 |
| Xiaomi touch | 102 / 110 |

No disagreement was found in the compared subset; all seven recovery modules
and the stock module set use `module_layout` CRC `4e276f37`. The comparison is
not against the running kernel's exported CRCs, and 116 per-module imports are
not covered by this shared-import comparison. Dependencies, signatures, full
build flags, missing symbols and firmware initialization remain unverified.

Official Android common kernel source at
[`33f64c1712cc700513431ed498b35db84c20d411`](https://android.googlesource.com/kernel/common/+/33f64c1712cc700513431ed498b35db84c20d411/kernel/module/version.c)
shows `same_magic()` ignoring the kernel-release part when version CRCs are
present, then checking the remaining flags. This is common-kernel reference
code, not proof that the running vendor kernel has no changes.

`tools/verify-tree.sh` no longer states that every differing-revision insmod
will fail. It warns that neither acceptance nor rejection follows from this
release-string comparison. This correction does **not** re-enable the loader.

## 4. Touch success required more than module loading

The references run TouchReport with matching algorithms/HAL/configuration paths,
create its expected path mappings, initialize it before the GUI's boot trigger,
and wait for a readiness result. Their reported evidence includes raw-frame
processing, input DOWN/move/UP events and UI response.

Our rc files currently have no TouchReport service or readiness barrier. Some
touch dependencies are installed under `touch/lib64` rather than the private
`system/lib64/rodin-touch` path. Merely shipping the daemon/modules is insufficient.
These gaps must be resolved independently using matching local/vendor inputs.

## 5. FBE success was a service/TEE/VINTF chain, not just TW_INCLUDE_CRYPTO

woshimaniubi8 describes the sequence: missing KeyMint caused keystore2 aborts;
newer vendor libc++ symbols needed compatibility; relocating HAL executables
caused MiTEE path authentication failure; missing TAs and RPMB/UFS permissions
blocked sessions; a misplaced device VINTF fragment prevented registration;
then Weaver/secure-element prerequisites enabled user-0 credential decryption.

Reference source supplies service startup definitions, original vendor
executable paths, TAs, a read-only `ro,noload` persist mount, device permissions,
and distinct vendor/recovery interface-library handling. It also uses a
different recovery init/policy environment (including an early permissive write
in the reviewed rc); its LD environment usage does not validate ours under
stock enforcing-policy transitions. Do not adopt permissive mode or a libc++
stub merely because another tree contains it.

Our tree ships several blobs but no complete corresponding KeyMint/Gatekeeper/
Weaver startup rc. Optional wildcard copying can silently omit required pieces.
The stock/private ELF closure and a present keystore2 binary cannot certify FBE.
The cached PBRP protobuf gap remains rejected. No metadata-key deletion or
Format Data is an acceptable diagnostic substitute.

### Read-only startup ownership audit

The cached PBRP cpio used for this audit has SHA-256
`9181ed3c33a161bab3b1e6143281331f10f5e2b945eddc6c712712afb14f3687`.
It is historical evidence, not the latest source output or a new packed image.
A separate rc-ownership projection combines that old payload with current
stock-init cleanup/import intentions; it is **not** a staged candidate.

The declaration/import audit assumes `ro.hardware=mt6899`, an unset
`ro.boot.init_rc` and the Android 15 default startup directories. Official
[`init.cpp`](https://android.googlesource.com/platform/system/core/+/android-15.0.0_r1/init/init.cpp#337)
loads the main rc, then direct files in `/system/etc/init`, `/system_ext/etc/init`,
`/vendor/etc/init`, `/odm/etc/init` and `/product/etc/init`. Merely scanning root
`*.rc` files, or merely finding a service binary, is insufficient.

Findings in the examined default startup:

- Six packaged binaries have no imported service definitions: tee-supplicant,
  KeyMint, Gatekeeper, Weaver, secure element and TouchReport. A manifest does
  not itself supply a process startup definition.
- `servicemanager.rc` and `servicemanager.recovery.rc` both declare the same
  service without `override`. Sorted parsing retains the former's PBRP
  `u:r:recovery:s0` service, even in the stock-init projection; the latter's
  stock `u:r:servicemanager:s0` definition is ignored. This hybrid must be
  deliberately resolved, not assumed to be a stock service environment.
- keystore2 has an explicit `on late-init` start and uses `/tmp/misc/keystore`.
  That directory is created by PBRP's main rc, but not by the projected stock
  main rc. **Do not incorrectly diagnose keystore2 as unimported or dormant.**
- hwservicemanager/vndservicemanager rc files contain explicit starts; the
  stock main rc still omits PBRP's hwbinder/vndbinder setup. Start declarations
  do not establish that binder endpoints exist or registration works.
- Stock AIDL BootControl `vendor.boot-default` is `class early_hal`, whereas
  stock recovery explicitly starts only `default` and `hal`. There is no
  explicit start for that named service in the examined rc. Interface-demand
  activation may still occur; this is not proof of a Fastbootd deadlock.
- Historical mixed startup imports missing `init.recovery.mksh.rc` and
  `init.recovery.usb.rc`; the latter corresponds to the default-USB exclusion
  configuration, and inline USB actions still exist. Missing optional imports
  alone do not establish why the GUI/ADB failed.
- `lpdumpd`, `auditctl` and `system_ext/bin/mtk_plpath_utils` have declarations
  or references but no corresponding executable in this offline merged cache.
  A later partition mount could change availability. No speculative startup
  or service removal was made on this basis.

No actions or services were executed. This is not full Android rc parsing,
trigger evaluation, property/policy checking, VINTF merging or hardware testing.
The earlier RUNPATH linker probe is intentionally limited: executables absent
from that temporary probe must **not** be reported as absent from the complete
recovery payload.

## 6. USB/Fastbootd evidence must be feature-specific

NEESCHAL's DTB tool removes only `mediatek,usb-offload` from the expected xHCI
node and validates the MediaTek wrapper plus semantic scope. Its detailed USB
document ties this to **host OTG**, especially after recovery preservation;
it does not establish that this property causes every ADB/GUI failure.
Our offline DTB still contains the property. No DTB change was made here; a
vendor_boot DTB edit also affects normal boot and requires a scoped regression.

NEESCHAL's reviewed Fastbootd patches replace blocking optional HAL and
BootControl lookups with non-blocking lookup/fallback. Its docs report
`is-userspace: yes` on tested kernels. woshimaniubi8 issue #1 supplies additional
maintainer-posted screenshots of enumeration and that property after its fix.
The October 3 release claims Fastbootd works, while older README text still
says testing is pending. Use dated/revision-specific evidence, not either
statement as a universal guarantee. Our Fastbootd path remains untested.

## 7. Compression/size results are not interchangeable

- NEESCHAL reports Zstd PLATFORM + **LZ4 RECOVERY**, combined 61,165,686 bytes.
- woshimaniubi8's reviewed packer uses **LZ4 for both**, guard 60,000,000 bytes;
  its README reports an earlier Zstd RECOVERY failed before ADB.
- Our experimental ISOLATED uses Zstd RECOVERY, unlike those final layouts.

Kernel `CONFIG_RD_ZSTD` alone does not certify all bootloader placement, generic
ramdisk concatenation and runtime conditions. Neither reference's guard proves
an exact rodin physical-memory boundary. Our size limit remains protective.
Keep RECOVERY LZ4 as the baseline design to evaluate; do not declare Zstd the
sole failure cause or universally safe from the existing tests.

## Deliberate next-build gates

**Review recommendation, not an implemented migration:** plan a source-built
PBRP recovery second-stage overlay with a coherent init/library/policy/startup
set. Keep the stock-init/private-runtime experiment as diagnostic evidence,
not as the default release architecture. This is closer to the source-visible
runtime ownership in the reviewed working ports, but remains hardware-unproven.

Preserve matching stock normal-boot support, fstab, DTB wrapper and module data.
Any selective removal of duplicate stock recovery userspace requires an explicit
allowlist and retained-byte/mode/symlink validation. Do not implement that
removal until generic init and actual fragment selection are understood; do not
mix policies or vendor/PBRP C++ runtimes by guesswork. No architecture switch,
permissive-policy change, binary patch or cloud build was made here.

1. Resolve the supplied init_boot's Android 16 payload / Android 15 footer
   identity against the installed ROM; obtain verified matching generic input,
   current ROM/slot and exact hanging filename/checksum. The supplied /init
   handoff is statically confirmed; boot arguments/fragment selection are not.
2. Choose one coherent recovery second-stage runtime. Compare a source-built
   PBRP runtime overlay with the current stock-init/private-runtime prototype;
   do not just accumulate both architectures' workarounds.
3. Define independently verified recovery module/touch prerequisites before
   enabling any module helper. Preserve matching stock rollback and modules.
4. Validate complete startup imports, binder nodes, VINTF merge and TEE/library
   requirements. Check every relevant service, not only the four ELF entrypoints.
5. Prefer one LZ4 recovery candidate; calculate actual packed size. Any selective
   PLATFORM sanitation requires an allowlist plus byte/mode/symlink comparison
   of retained normal-boot support, and revised tree assertions. No blind pruning.
6. Only then cloud-build once and audit the actual artifact/checksums/AVB/DTB and
   fragment metadata before agreeing a single rollback-capable hardware test.

Keep `WOJMIXM` separate from `WOJCNXM`, despite unified-region compatibility
claims. Their Global `OS3.0.301.0` is also not automatically our matching
`OS3.0.302.0` baseline. No region payload substitutions are authorized.
Both AOSP variants still require the actual matching AOSP ROM vendor_boot;
four external filenames are not a substitute for that missing input.

Local regression suite after the extended review originally passed 32 tests;
the follow-up packaging/collection audit passes **41 tests**. Source/static
tests are not a boot certification. No new cloud artifact exists. The validator
also rejects guest symlink loops instead of falsely accepting an empty closure,
resolves guest directory symlinks without host access, and checks managers,
keystore2/logd plus the named vendor services when packaged. Missing vendor
services/blobs remain separate feature gates; this conditional ELF list is not
proof of complete FBE or touch support.

Follow-up tree validation from `/tmp/opencode`: **92 checks, zero failures**, with
the VINTF and module-release warnings retained. The earlier 106 count included
16 syntax checks on a pre-existing, Git-ignored `.collect-cache` reference tree.
Syntax discovery now excludes that cache, `.git` and `__pycache__`; no cached
files were deleted or imported. This corrects validation scope, not device boot.

Follow-up correction: official `VintfObjectRecovery` deliberately scans
`/system/etc/vintf` and coerces fragment types. The stock manager imports this
API, so its `/system` device fragments are not inherently misplaced; the local
`/vendor` security fragments are not proven visible to it. See
`rodin-vintf-tee-touch-REVIEW.md` for the full-cached-payload path/TA/ELF audit and
`rodin-second-stage-CONTRACT.md` for explicit **unimplemented** ownership gates.
Disposable packer staging and reference-only collection hardening were applied
locally; no architecture migration, external binary import or build occurred.

Temporary evidence: `/tmp/opencode/rodin-port-references/manifest.json`, pinned
reference texts, issue screenshots, and `local-evidence/`. Portable facts and
source links are recorded above; temporary files are not project dependencies.
