# rodin supplied init_boot / first-stage review

2026-11-02. **Read-only evidence; no firmware import, build or flash approval.**

## Verdict

The supplied directory contains a `vendor_boot.img` byte-identical to the
committed Global baseline. Its `init_boot.img` is now available and statically
inspected. The tester confirms this exact bundle is installed on the test
device, so it is the **observed installed baseline**; that does not make it an
untouched official stock pair. Its AVB properties declare Android 15 /
OS3.0.302.0.WOJMIXM while its payload declares Android 16 / SDK 36 / Xiaomi
missi. The ELF Android note independently records API 36. Sibling vbmeta images
have verification disabled and stale signatures for their current headers.

This is therefore a working hybrid: an Android 16 generic first stage with
older vendor/AVB metadata, not a hypothesis. It proves normal boot works with
that hybrid but neither incompatibility nor the cause of the tester's recovery
hang. The active slot and exact failing image still need to be recorded.
**G0 is partially resolved**, not closed. The directory name `HyperOS4_Rodin`
and matching footer properties do not prove official firmware provenance. No
MIXM/CNXM substitution is permitted.

## Image identity and container

Input directory: `/storage/emulated/0/HyperOS4_Rodin/images/`.

| Input | Bytes | SHA-256 |
|---|---:|---|
| `init_boot.img` | 8,388,608 | `1929a90581ec07767e2d937e0c118b2f79b924b01abcddd05c55e4be209b5dea` |
| `vendor_boot.img` | 67,108,864 | `d69219243c3a779b4d8520326bf5ca9548aced2b8b2005d6f45d873c9aa85f60` |
| `boot.img` | 67,108,864 | `cbc44ffd0617a9b86ba28ecf632c3d148bcb23a96180c4032c9f26fd725f3db3` |
| `vbmeta.img` | 12,288 | `b079ba33536dc7565f7230f02f144b26229d4c53d232da8694d56aeb5c556ef2` |
| `vbmeta_system.img` | 4,096 | `24d724f33dff4d9e57b51ccdc155c04599e59349b949bedb9770cb1c90406658` |
| `vbmeta_vendor.img` | 4,096 | `c4e0d2c83b099f8537d143a2527c0d6bf75f55ee14ff27ab3b08a01cbd5a4530` |
| `lk.img` | 3,829,760 | `7859ca5cfb7233946772811570f1c5ac554f85b14aa583350e09fb0e5cd02fe5` |

`init_boot` has boot header v4, header size 1,584, kernel size 0, ramdisk size
3,132,684, empty cmdline and packed `os_version=0` (unspecified, **not** a useful
`0.0.0` / `2000-00` identity). Its generic ramdisk starts at 4,096 and uses
LZ4 legacy. AVB footer v1.0 records original size / vbmeta offset 3,137,536 and
vbmeta size 832.

The sibling boot has v4, no ramdisk, empty cmdline and a 17,290,467-byte kernel
payload, SHA-256 `ae495de07e4eaeedf47a807163683978e036ab99512e351893fd5e69a369eb6c`.
This is **not** the project's older 17,184,688-byte historical kernel. Nothing
was extracted into `prebuilt/`; this review does not change kernel ownership.

## AVB checks and provenance limits

Used official `avbtool.py` from `android-15.0.0_r1`, source SHA-256
`78a50c8620985709f2e131cf948dcd66ecc43f09ed735e09d75751a7e21e4eb8`.
`info_image` and `verify_image` read the supplied files without modifying them.

- `init_boot` and `vendor_boot`: algorithm **NONE**, no authentication block;
  embedded SHA-256 hash checks pass. Hash integrity is not signer authentication.
- Both footers declare the alps Android 15 / `OS3.0.302.0.WOJMIXM` fingerprint;
  PLATFORM `prop.default` also uses alps. Correction to earlier documentation:
  the supplied sibling root vbmeta carries the separate POCO fingerprint for
  dtbo/odm; it is **not** this vendor_boot footer's fingerprint. Init_boot
  properties additionally declare security patch `2026-08-01`.
- The root vbmeta's hash descriptors agree with the supplied `init_boot`,
  `vendor_boot`, `dtbo` and `countrycode`. Init_boot's descriptor digest is
  `e8c5ffa33575db25f8b61089872060b2a778facd65e4aef37ad279226208c055`;
  vendor_boot's is `f2b7a077ac11c355a02411648253a1f83efa92ed8825909f460b9ff2c6f9b3f1`.
  These are salted AVB digests, not whole-file SHA-256 hashes.
- Sibling boot's SHA256_RSA4096 signature verifies against its **embedded**
  public key. Root vbmeta chain keys match boot/vbmeta_system/vbmeta_vendor;
  embedded AVB public-key SHA-1 is `e293e9ea66fb2c2ec8532f4f864b44b6d52dc61c`.
  No independently trusted OEM/device key was supplied, so this is not an OEM
  authenticity or device acceptance check.
- Root/system/vendor vbmeta each has flags **2**, i.e.
  `AVB_VBMETA_IMAGE_FLAGS_VERIFICATION_DISABLED`. Each current header+aux digest
  differs from its stored authentication hash, so its self-signature check fails.
  Changing **only flags to zero in an in-memory copy** makes all three stored
  hashes and embedded-key signature checks pass. This establishes a flag/header
  alteration relative to the signed blobs, not who made it or a boot failure.
  No rewritten image was emitted; do not "repair" or flash vbmeta from this test.
- Root/system vbmeta properties also describe Android 16 missi system payloads,
  including `test-keys`; vendor properties remain Android 15 Global. Full system
  hashtrees, trusted chain and installed partition state were **not** verified.

## Actual generic ramdisk and /init

Strict newc parsing reached the trailer with zero-only trailing padding. The
project's pure-Python LZ4 decode was independently compared with system `lz4`;
the resulting archives are identical. No guest paths, symlinks, device nodes or
archive permissions were recreated on the host; selected regular files were
written under neutral names in temporary audit storage and never executed.

- 24 entries, unpacked size 5,830,656.
- Compressed ramdisk SHA-256:
  `3039e566a3b8011581a8ed9642510f341efd41feda7b2d3743845f6a72d81679`.
- Cpio SHA-256:
  `d7b0c22aa89c7cc6af1d2d0194f16341046a3e1609d1039a00cd01ca34a29645`.
- `/init` is a **regular** file, archive mode `0750`, uid/gid 0/0, 3,623,184
  bytes; SHA-256 `31e4f1857c01449272702cb302ccfb6130015fa2a7c6b8fd1f19455823eae18d`.
  ELF64 AArch64 ET_EXEC, entry `0x2f4000`, no PT_INTERP or dynamic section.
  Its first execution does not depend on selecting PBRP/stock shared libc/C++.
  This does not verify all syscalls, modules, mounts or second-stage dependencies.
- ELF build ID: `5c1ecb510710d824e1aed70a88fc4290`; `.note.android.ident` = 36.
- `/system/etc/ramdisk/build.prop` declares Android 16 / SDK 36, build
  `16OS3.1.260826.172029767.MTPEGL.S`, date 2026-08-26 and fingerprint
  `Xiaomi/missi/missi:16/BP2A.250605.031.A3/16OS3.1.260826.172029767.MTPEGL.S:user/release-keys`.
- Also supplies `snapuserd_ramdisk`, `toolbox_ramdisk`, their applet symlinks and
  `system/etc/init/snapuserd.rc`. It supplies **no** `/system/bin/init`,
  `/system/bin/recovery`, linker, first-stage fstab or module load lists.

### Binary control-flow evidence, not strings alone

Read-only AArch64 disassembly confirms:

1. At `0x37efe4` the first-stage path supplies `/system/bin/recovery` to the
   access wrapper (`0x328410`); success branches at `0x37eff4` toward the
   "First stage mount skipped (recovery mode)" path.
2. At `0x37f1d4`–`0x37f224` it constructs arguments
   `{/system/bin/init, selinux_setup, NULL}` and calls the execv wrapper.
   That wrapper at `0x32a290` supplies environ and branches to `0x360cc0`,
   which issues AArch64 syscall 221 (`execve`). This is a real handoff in the
   supplied binary, **not** execution observed on the tester's device.
3. Function `0x380000` compares the bootconfig/cmdline force-normal-boot forms;
   first-stage code also references `modules.load`, `.recovery` and `.charger`.
   Official Android 16 source confirms the relevant force-normal-boot,
   recovery-presence, root-switch and handoff design. It is a semantic reference,
   not an exact source-provenance match for this proprietary build.

With generic-last unpacking, its regular `/init` would replace PLATFORM and
historical PBRP `/init -> /system/bin/init` symlinks. `/system/bin/init` itself
still belongs to the selected vendor/recovery runtime until root switching /
first-stage mounts determine the namespace. The conditional cached-archive
projection is **not** measured LK fragment selection or a new packed candidate.
It preserves the earlier correction: replacing `/system/bin/init` alone does
not prove replacement of the generic first executable or explain normal boot.
The generic snapuserd/applications and rc must also enter future ownership and
startup audits; a PLATFORM+RECOVERY-only map omits them.

## Cross-version handoff and generic overlay behavior (static)

Android API levels read from each binary's `.note.android.ident`, with ELF type
and dynamic-linking state from `readelf` — never by executing a firmware binary:

| Binary | Archive | API | Type | Dynamic |
|---|---|---:|---|---|
| `/init` | generic | 36 | ET_EXEC | no PT_INTERP, no `.dynamic` |
| `/system/bin/toolbox_ramdisk` | generic | 36 | ET_EXEC | static |
| `/system/bin/snapuserd_ramdisk` | generic | 36 | ET_EXEC | static |
| `/system/bin/init` | PLATFORM | 35 | ET_DYN | dynamic, `/system/bin/linker64` |
| `/system/bin/recovery` | PLATFORM | 35 | ET_DYN | dynamic |
| `/system/bin/init` | historical PBRP | 34 | ET_DYN | dynamic |

Consequences, scoped to this generic image being the installed first stage
(tester-confirmed; active slot still unrecorded):

1. **Normal boot stays version-coherent.** Force-normal-boot performs
   `SwitchRoot("/first_stage_ramdisk")`, so the init that continues is the real
   system partition's, which the root vbmeta properties describe as Android 16.
   Generic first stage and system init then share API 36.
2. **Recovery mode is a cross-version handoff.** Recovery skips first-stage
   mount and does not switch root, so the API 36 static `/init` execs the
   ramdisk's dynamically linked API 35 PLATFORM init (or API 34 PBRP init when
   that owns `/system/bin/init`) for `selinux_setup` and second stage. AOSP
   builds both stages from one source revision; this mix is not covered by that
   assumption. It is **unverified**, not proven broken: environment variables,
   ramdisk-prop import, rc grammar and policy expectations would all have to
   match across versions. No device log demonstrates either outcome.
3. **The generic toolkit is static, so no libc/C++ mixing applies to it.**
   Its empty `DT_NEEDED` / no `PT_INTERP` result is why a closure check reports
   no missing libraries; that is expected for a static binary and must not be
   read as runtime compatibility evidence. `validate-recovery-runtime.py` now
   reports such entrypoints as `STATIC ... dynamic dependency closure not
   applicable` instead of implying a resolved dependency graph. Verified against
   the cached archives: generic `/init`, `toolbox_ramdisk` and
   `snapuserd_ramdisk` classify static, while PLATFORM and historical PBRP
   binaries classify dynamic.
4. **Generic applet symlinks shadow the PLATFORM ones.** Generic unpacked last
   replaces `getprop`, `setprop`, `start`, `stop`, `getevent` and `modprobe`,
   retargeting them from `toolbox` (API 35, dynamic, 153,584 bytes) to
   `toolbox_ramdisk` (API 36, static, 800,184 bytes). Both provide those applet
   names, so rc/`exec` paths that invoke them change implementation and version,
   not just bytes. `system/bin/toolbox` itself is not overridden.
5. **Generic `snapuserd.rc` is imported by the older second-stage init.** It adds
   `snapuserd`/`snapuserd_proxy` services (`oneshot`, `disabled`,
   `seclabel u:r:snapuserd:s0`) and one property trigger. The PLATFORM binary
   `sepolicy` does contain the `snapuserd` domain string, which is weak positive
   evidence that the label resolves; `task_profiles OtaProfiles` availability in
   recovery was **not** established (no `task_profiles` file is present in the
   vendor ramdisk). Runtime service start/denial behavior is unverified.

Therefore the candidate contract must pin one second-stage version and either
supply a matching generic first stage or record a verified cross-version
handoff. Adding a v16 generic overlay on top of v15 PLATFORM/v14 PBRP without
that decision is an architecture change, not packaging.

## PBRP branch ceiling and the 36→34 init handoff

The PBRP manifest repository has no Android 15 or 16 branch. Measured
2026-11-03 with `git ls-remote --heads` on
`PitchBlackRecoveryProject/manifest_pb`: the newest usable branch is
`android-14.0` at `64fd80912e957bf3fb8cc373f4d1b63684b499bc`, whose
`default.xml` pins AOSP `android-14.0.0_r17`. The branch named `PBRP` is an
Android 8.1 manifest, not a newer one. A source-built PBRP init is therefore
API 34; a matching API 36 first stage cannot be produced from that source.

So on the installed baseline the only PBRP-native recovery path is:

```
API 36 static /init (init_boot, unchangeable)
  -> execv /system/bin/init selinux_setup
  -> API 34 PBRP init and API 34 PBRP policy/libraries (vendor_boot recovery)
```

Static comparison against official sources found no concrete blocker in that
interface:

- Android 16 `FirstStageMain` execs exactly
  `{"/system/bin/init", "selinux_setup"}`; Android 14 `main.cpp` handles that
  argument and calls `SetupSelinux`.
- The extra first-stage environment keys (`INIT_AVB_VERSION`,
  `INIT_FIRST_STAGE_STARTED_AT`, `INIT_MODULE_DURATION_MS`) and the
  `/second_stage_resources` mount are not read by the Android 14 init path; they
  are ignored, not interpreted with different semantics.
- Android 14 `SetupSelinux` loads policy from the ramdisk's own `/system` and
  `/vendor` policy files, which PBRP supplies at API 34, so policy and libselinux
  remain internally matched. The first stage does not preload an API 35 policy.
- Both stages agree on the standard `/dev`, `/proc`, `/sys`, `selinuxfs` and
  recovery-mode mounts.

This is a static argument, not a boot proof. It does not cover MTK first-stage
mount differences, SELinux denials, a PBRP policy/file omission, or the recovery
binary's own runtime. It also does not make the API 36 first stage official
stock. A device log is still the only evidence that the chain reaches PBRP.

The alternative avoids the 36→34 init gap by keeping the stock API 35 init and
starting a private-runtime PBRP `recovery` (the `ISOLATED` diagnostic). That is a
36→35 init handoff plus an API 34 private process, but it does not load PBRP's
full init.rc/service graph. Neither architecture is hardware-verified; the
choice must be explicit rather than implied by packaging.

## Boot arguments and remaining G0 evidence

The byte-identical vendor_boot has type-1 PLATFORM and type-2 RECOVERY, zero
board IDs, no static bootconfig and cmdline
`bootopt=64S3,32N2,64N2 erofs.reserved_pages=64`.
LK strings identify `init_boot`, `vendor_boot`, `traverse_vendor_ramdisk_entry`,
`load_ramdisk_image`, board-ID mismatch handling and
`androidboot.force_normal_boot=1`. These show relevant loader machinery, **not**
which branch, fragment set/order or final arguments the tester actually used.
No complete LK disassembly/control-flow or live bootconfig audit was performed.

Still obtain:

1. The exact custom/OEM build revision and current active slot; the tester
   confirms this bundle is installed, but slot identity is still unrecorded.
2. The exact hanging release filename/SHA-256 and available bootloader/kernel/
   init logs; measure normal/recovery arguments and fragment selection.

Keep the recovery-only helper disabled, preserve known-working stock rollback,
and withhold PLATFORM sanitation, architecture migration, cloud build and
hardware flashing until the remaining contract gates are satisfied.

## Evidence location / sources

Raw inventories, AVB outputs, digests, disassembly and source manifests:
`/tmp/opencode/rodin-init-boot-audit-20261102/` (temporary, not a release input).

- [Official AVB tool](https://android.googlesource.com/platform/external/avb/+/refs/tags/android-15.0.0_r1/avbtool.py), especially `verify_vbmeta_signature`, hash descriptor verification and read-only image parsing.
- [Official AVB flags](https://android.googlesource.com/platform/external/avb/+/refs/tags/android-15.0.0_r1/libavb/avb_vbmeta_image.h).
- [Android 16 first_stage_init](https://android.googlesource.com/platform/system/core/+/refs/tags/android-16.0.0_r1/init/first_stage_init.cpp), `ForceNormalBoot`, `GetBootMode`, `FirstStageMain`.
- [Android 16 init main](https://android.googlesource.com/platform/system/core/+/refs/tags/android-16.0.0_r1/init/main.cpp) and [recovery-mode test](https://android.googlesource.com/platform/system/core/+/refs/tags/android-16.0.0_r1/init/util.cpp).

No supplied prebuilt was replaced, no supplied image was modified and no
external community payload was copied into this project. No commit/push occurred.
