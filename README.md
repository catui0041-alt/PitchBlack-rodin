# PitchBlack Recovery Project (PBRP) for POCO X7 Pro / Redmi Turbo 4 (`rodin`)

Unofficial PitchBlack Recovery Project (`android-14.0` / `vendor_pb pb-14.0`) device tree for Xiaomi POCO X7 Pro / Redmi Turbo 4 (MediaTek MT6899).

## Device Specifications

| Component | Specification |
| :--- | :--- |
| SoC | MediaTek Dimensity 8400-Ultra (`mt6899`) |
| Architecture | ARM64 (`arm64-v8a`) |
| Display | 1220 x 2712 |
| Recovery partition | Ramdisk inside `vendor_boot` (A/B, dynamic partitions, header v4) |
| Encryption | FBE v2 + metadata encryption (KeyMint 3.0 / MiTEE / NXP Weaver) |
| Touch drivers | Goodix + FocalTech |
| Haptics | `si_haptic.ko` |

## Supported ROMs & Kernels

The universal `vendor_boot` image bundles **1,171 kernel modules** across the following baselines, with automatic GKI KMI patch-level fallback for compatible Android 15 GKI 6.6 (`-android15-8-`) kernels:

| ROM / Source | Android | Kernel Release (`uname -r`) | Modules |
| :--- | :--- | :--- | :---: |
| **HyperOS 3 / 4** (Global & CN) | 15 / 16 | `6.6.89-android15-8-g8e4be6b47e40-ab14134548-4k` / `6.6.118-android15-8-gb0395fa07b32-4k` | 247 |
| **AOSP 16** (Lunaris 3.14) | 16 | `6.6.118-android15-8-gb0395fa07b32-4k` | 247 |
| **rexprjkt OSS 16.2** | 16 | `6.6.89-android15-8-g03fb7c87b0b5-4k` | 248 |
| **AOSP 17** (PixelOS 17.0) | 17 | `6.6.143-android15-8-ge6c23f621ca6-4k` | 226 |
| **rexprjkt OSS 17.0** | 17 | `6.6.143-android15-8-ge6c23f621ca6-4k` | 225 |
| **LineageOS 24.0** (unofficial) | 17 | `6.6.143-android15-8-ge73c6b29af13-4k` | 225 |
| **Halcyon** (`halcyon_rodin`) | 17 | `6.6.143-kana-vane-hota-4k-g6fe9e94d9b0c` | 225 |

> The OSS 16.2 module directory is stored as `6.6.089-...` so unpatched `init_boot` picks it before `6.6.118` during normal Android boot on `6.6.89` kernels.

## Deliverables

Builds produce:

- `PBRP-rodin-Universal-AVB-ENABLED.img` — universal `vendor_boot` image with unsigned AVB hash footer.
- `PBRP-rodin-Universal-AVB-DISABLED.img` — universal `vendor_boot` image with AVB fstab flags stripped.
- `PBRP-rodin-Universal-KernelFlasher.zip` — AnyKernel3-style repack ZIP that preserves your current ROM/kernel platform modules, DTB, bootconfig, and cmdline while injecting PitchBlack Recovery.
- `RODIN-PBRP-SHA256SUMS.txt` — release SHA-256 checksums.

Prebuilt baseline checksums are listed in [`SHA256S.txt`](SHA256S.txt).

## Flashing

Make sure your bootloader is unlocked and keep a backup of your stock `vendor_boot.img` before flashing.

```bash
fastboot flash vendor_boot PBRP-rodin-Universal-AVB-DISABLED.img
fastboot reboot recovery
```

If you run a kernel/ROM whose platform modules are not listed above, flash `PBRP-rodin-Universal-KernelFlasher.zip` from a kernel flasher app instead of overwriting `vendor_boot` directly.

## Building

Builds run via GitHub Actions (`.github/workflows/pbrp-build.yml`, manual dispatch):

- `pbrp_branch`: `android-14.0`
- `runner`: `ubuntu-24.04`
- `repack_only`: `false` for a full compile (also saves the `recovery/root` cache), `true` for fast script/module repacks (~5–6 min)

Or locally inside an initialized `manifest_pb` (`android-14.0`) tree:

```bash
python3 device/xiaomi/rodin/tools/patch-pbrp-recovery.py .
source build/envsetup.sh
export ALLOW_MISSING_DEPENDENCIES=true
lunch pb_rodin-eng
mka vendorbootimage avbtool
bash device/xiaomi/rodin/tools/make-pbrp-vendor-boot.sh --both-avb --profile universal --out-dir out/target/product/rodin
```

## Layout

```text
.github/workflows/pbrp-build.yml        CI build workflow
device/xiaomi/rodin/                    PBRP device tree, prebuilts, init scripts, patcher
tools/                                  Verification script, swap helper, Windows safety helper, tests
SHA256S.txt                             Prebuilt SHA-256 checksums
```

## Technical Notes & References

Lessons applied from community PBRP MediaTek recovery trees:

- **Private runtime isolation (`rodin-compat`):** Inspired by [`recovery_device_xiaomi_everpal`](https://github.com/anasvhora284/recovery_device_xiaomi_everpal), PBRP `android-14.0` keeps its own native `/system/lib64/libc++.so` while staging AOSP 16 `libc++.so` (`__libcpp_verbose_abort`) and `android.system.suspend-V1-ndk.so` under `/system/lib64/rodin-compat/`. Only the firmware-built MT6899 HALs (`boot`, `keymint@3.0`, `gatekeeper`, `weaver`, `secure_element`, `touchfeature`) receive that `DT_RUNPATH` via `patchelf`.
- **VINTF cleanup:** Based on [`device_lenovo_tb373fu_pitchblack`](https://github.com/Yeet-Masta/device_lenovo_tb373fu_pitchblack), duplicate `vendor/etc/vintf/manifest/android.hardware.boot@1.1.xml` is removed when `1.2.xml` is present to avoid `libvintf` conflicts.
- **Security patch level warning:** Both reference trees note that KeyMint binds encryption keys to `ro.build.version.security_patch` / `release`. Future revisions should prefer dynamic ROM prop matching (`prepdecrypt`) instead of hardcoded future dates (`2099-12-31`).
- **`vendor_boot` write protection:** On `rodin` (MT6899), the bootloader enforces UFS hardware write protection (`Sense Key 0x7 / ASC 0x27`) on `vendor_boot` while Android is booted, so final flashing always requires Fastboot (PC or Bugjaeger + OTG).

## Credits

- **PitchBlack Recovery Project (PBRP)** — recovery source (`android-14.0` / `vendor_pb pb-14.0`).
- **Team Win Recovery Project (TWRP)** — base recovery framework.
- **osm0sis** — AnyKernel3 installer framework.
- **rexprjkt** — OSS 16.2 (`6.6.89`) and 17.0 (`6.6.143`) kernel modules for `rodin` ([android_device_xiaomi_rodin-kernel](https://github.com/rexprjkt/android_device_xiaomi_rodin-kernel)).
- **Lunaris AOSP, PixelOS, LineageOS & Halcyon** maintainers — ROM `vendor_boot` baselines for `rodin`.
- **Xiaomi / MediaTek** — stock firmware, DTBs, vendor libraries, and kernel modules.
- **nader295** — device tree maintainer.

## License

Licensed under the Apache License, Version 2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
