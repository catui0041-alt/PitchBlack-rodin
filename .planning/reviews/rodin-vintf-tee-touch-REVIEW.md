# rodin VINTF / MiTEE / TouchReport audit

**2026-11-02 — NOT FLASH-READY. Structural/static evidence, not hardware proof.**

## Inputs and limits

Read the actual historical cached archives, not just the intentionally limited
RUNPATH probe:

* PLATFORM cpio SHA-256:
  `f10037083cb6fa3ee76c795a3dff33b6fcd64bb61cc293c4e8b9aad887f2403b`.
* PBRP cpio SHA-256:
  `9181ed3c33a161bab3b1e6143281331f10f5e2b945eddc6c712712afb14f3687`.
* Current local proprietary bytes and copy rules were inspected read-only.

The historical cpio is **not** a fresh build of the local changes. No firmware,
community patch or binary was imported; no image was packed for a device, cloud
build launched or partition changed. Synthetic test fragments are not artifacts.
Temporary raw evidence: `/tmp/opencode/rodin-port-references/local-evidence/`
`vintf-tee-touch-audit.json`. Portable conclusions are recorded here.

## 1. Recovery VINTF is not ordinary Android VINTF

**Correction to the earlier placement concern:** the stock BootControl/health
`type="device"` fragments under `/system/etc/vintf/manifest` are not inherently
misplaced. Android recovery's `VintfObjectRecovery::fetchRecoveryHalManifest`
explicitly reads `/system/etc/vintf`, accepts fragment-only layouts, and coerces
framework/device fragments to device type. The stock `servicemanager` imports
both `VintfObjectRecovery::GetInstance` and `getRecoveryHalManifest`, and stock
`libvintf.so` exports them. This agrees with official recovery servicemanager.

Consequently, the five local MiTEE/Weaver manifests installed under
`/vendor/etc/vintf/manifest` are **outside that stock recovery API's scan**.
Their presence is not proof of declaration visibility/registration in ISOLATED.
Do not relocate stock manifests to `/vendor` merely to imitate another port;
that port may use a different manager/VINTF implementation.

The cached PBRP manager has no matching *dynamic* API imports. That alone does
not prove which API it uses: static linking, build flags or patched code must be
checked against the actual build. Ordinary `VintfObject` uses different paths,
requires an applicable base/legacy manifest, and rejects mixed schema types in
`HalManifest::addAll`. Neither cached archive contains the ordinary system/vendor
base or legacy manifest. These ordinary-API facts do not invalidate the stock
recovery API's fragment-only layout.

Local XML declarations are structurally present:

| HAL | Declared interface/version |
|---|---|
| KeyMint | v3 `IKeyMintDevice/default`, `IRemotelyProvisionedComponent/default` |
| Weaver | v2 `IWeaver/default` |
| Gatekeeper | `IGatekeeper/default` (AIDL default version when omitted) |
| SecureClock | `ISecureClock/default` (AIDL default version when omitted) |
| SharedSecret | `ISharedSecret/default` (AIDL default version when omitted) |

Omitted AIDL versions are not automatically invalid. The KeyMint executable
imports descriptors for all four security interfaces, but descriptor imports
do not demonstrate successful registration. No secure-element/touch declaration
was found in these manifests. No real `checkvintf`, selected recovery-API merge,
matrix compatibility test or live service registration was performed.

## 2. Actual cached service dependency gaps

An intentionally broad search of existing `system/lib64`, `vendor/lib64` and
`vendor/lib64/hw` was used to expose missing files even under generous lookup.
It is an audit aid, **not** an accurate simulation of every bionic namespace.
The earlier version-aware checker preserved first-selected dependency identity.

| Entrypoint | Cached findings |
|---|---|
| tee-supplicant | Broad static ELF subset resolves; startup/devices/storage unverified |
| KeyMint | Missing `libtrusty.so`; incompatible C++ verbose-abort import |
| Gatekeeper | Incompatible C++ verbose-abort import |
| Weaver | Closure lacks `android.system.suspend-V1-ndk.so`; several C++/suspend imports unresolved |
| secure-element | Missing UBSan runtime; C++ and UBSan imports unresolved |
| touchfeature-recovery | Four direct dependencies outside the searched directories; 24 unresolved direct imports |

The four touch dependencies exist in the cached `/touch/lib64` inventory:
sensorservice, sensors, libmisight and touchfeature NDK libraries. That directory
is not in the current embedded RUNPATH. Do not call them absent from the payload
or fix the ABI by globally selecting its additional libc++ for unrelated services.

`libtrusty.so` exists in local proprietary inputs and is requested in BoardConfig,
but is absent from the audited cpio. A make variable/file on disk does not prove
installation or compatibility in the next image.

**Confirmed local fix:** removed the UBSan library from `RECOVERY_TRIM_PATHS`;
secure-element has a direct `DT_NEEDED` for it. Keeping it repairs that deletion,
not the remaining C++ ABI, missing libraries, service definitions or FBE chain.
The existing conditional packaged-service ELF checks remain a subset, not a
complete startup or required-feature gate.

## 3. Absolute TouchReport paths are unresolved

The unchanged touchfeature ELF contains `/odm/lib64/libtouchreport.so` and
`/odm/lib64/libtouchreport%d.so`. The former path does not resolve in the cached
guest map, while the copy rule installs it at
`/system/lib64/rodin-touch/libtouchreport.so`. RUNPATH cannot rewrite an absolute
dlopen request. No local path bridge or binary rewrite was introduced.

TouchReport names additional algorithm/hal/sensor plugins under ODM/vendor,
`/dev/xiaomi-touch`, and `/data/vendor/touch`. The HAL references normalization
CSV files and sensor code references `film_model.tflite`, `water_check.tflite`
and `glove_model.tflite` at original ODM firmware paths. The three model paths
are absent from the cached ramdisk. A string can describe an optional branch;
absence does not establish that every branch executes or caused the black screen.

Before activation, establish the actual controller/algorithm/plugin selection,
all executed dlopen paths and dependencies, original firmware/config visibility,
device-node/policy access and a readiness barrier. No speculative TouchReport
service, path remap or module loading was added.

## 4. TA correlations, storage and permissions

The actual cached cpio contains three regular TAs at `/vendor/mitee/ta`, mode
`0644`, sizes 446560, 417448 and 1397840 bytes respectively. Direct little-endian
TEEC UUID byte sequences correlate:

* `dba51a17-0563-11e7-93b16fa7b0071a51.ta` with the KeyMint executable.
* `2e8fade5-0c7a-46cc-810e6468baee66b9.ta` with `libmigpese@2.0.so`.

No direct byte-sequence correlation was found for the third TA in the inspected
local ELF set. This does not prove it is unused or that Gatekeeper's TA is
missing: a UUID can be constructed or passed indirectly. Two byte correlations
are not complete TA coverage, signature validation, TEE execution or anti-rollback
proof. `hal_uuid_map_rodin.xml` supplies secure-element access rules, not a
certificate of MiTEE TA completeness.

tee-supplicant references `/vendor/mitee/ta`, `/odm/mitee/ta`,
`/data/vendor/mitee/sfs_data`, `/mnt/vendor/persist`, `/dev/teepriv%zu`, UFS/RPMB
devices and eSE nodes; libteecli references `/dev/tee%zu`. Which paths are used
depends on hardware/code branches. Preserve matching original secure-storage
paths; do not replace them with temporary directories or reset keys to satisfy
a static check. Persistent paths may not be available before `/data` decryption;
the correct backend and ordering still need evidence.

All six packaged entrypoints have actual cached cpio mode `0755`, despite the
phone filesystem reporting local source mode `0660`. Official fs_config has
`0755` bin-path rules: source modes alone do **not** establish an exec failure.
Actual packed owners, ancestor traversal, labels/transitions and device-node
access remain unvalidated. Cached generic ueventd imports vendor/ODM rules but
those imported files are absent; it has no MiTEE/eSE/Xiaomi-touch-specific rule
in the inspected subset. This does not prove access denial for every root service.

## 5. Packaging / collection safety changes

* Trimming and AVB-disabled fstab edits now operate on a disposable recovery
  copy, never the Android build input root. All images/checksums remain private
  until the whole requested invocation succeeds, including ISOLATED checks when
  diagnostics are requested. This does not make legacy HOS a validated runtime.
* Failed packaging preserves earlier user outputs; it does not delete unrelated
  artifacts before publication. AOSP-only runs cannot create an alias from a
  stale HOS image. Final copies are not a directory-wide filesystem transaction:
  an I/O failure during publication can leave a partial set; require successful
  script exit and checksum verification. The consolidated checksum is copied last.
* Community import flags now fail before cloning/copying; ignored reference cache
  is untouched. Matching-dump collection handles regular TAs separately and
  reports inventory/count limitations. Only synthetic dumps were used in tests.

41 local regression tests pass, with 92 project-tree checks and zero failures.
Tests exercise negative
ELF cases and packer control flow with tiny fake fragments, not AVB/firmware or
hardware boot. The architecture recommendation remains **unimplemented**; see
`rodin-second-stage-CONTRACT.md` for pending pre-build gates.

## Official source snapshot

Read on 2026-11-02 from Android 15 release branches, resolved to:

* [libvintf](https://android.googlesource.com/platform/system/libvintf/+/0748000fca71d7ecea7184883fed4c23997f91b6/):
  `VintfObjectRecovery.cpp`, `VintfObject.cpp`, `HalManifest.cpp`, `parse_xml.cpp`.
* [frameworks/native](https://android.googlesource.com/platform/frameworks/native/+/9224694e64b2464dcdc03fe42740d06c08b27a88/cmds/servicemanager/ServiceManager.cpp):
  recovery manager selects `getRecoveryHalManifest`.
* [fs_config.cpp](https://android.googlesource.com/platform/system/core/+/32bd7a7dd5190626302b661d818f1d23d9be7b0b/libcutils/fs_config.cpp):
  source-to-archive mode normalization.

Source text and SHA-256 observations are retained under
`/tmp/opencode/rodin-official-audit`; these references are not the verified exact
build source of every proprietary binary.
