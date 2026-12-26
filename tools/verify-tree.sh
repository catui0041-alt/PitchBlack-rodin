#!/usr/bin/env bash
# Static self-consistency checks for PitchBlack Recovery Project (PBRP) rodin.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEVICE_DIR="${REPO_DIR}/device/xiaomi/rodin"
WORKFLOW="${REPO_DIR}/.github/workflows/pbrp-build.yml"

errors=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1" >&2; errors=$((errors + 1)); }

echo "== required PBRP files"
for rel in \
  "device/xiaomi/rodin/AndroidProducts.mk" \
  "device/xiaomi/rodin/BoardConfig.mk" \
  "device/xiaomi/rodin/device.mk" \
  "device/xiaomi/rodin/pb_rodin.mk" \
  "device/xiaomi/rodin/vendorsetup.sh" \
  "device/xiaomi/rodin/installer/anykernel.sh" \
  "device/xiaomi/rodin/tools/patch-pbrp-recovery.py" \
  "device/xiaomi/rodin/tools/test_patch_pbrp_recovery.py" \
  "device/xiaomi/rodin/tools/make-pbrp-vendor-boot.sh" \
  "device/xiaomi/rodin/tools/rodin-vbpatch/rodin_vbpatch.c" \
  "device/xiaomi/rodin/tools/vendor_boot_profiles.py" \
  ".github/workflows/pbrp-build.yml" \
  "README.md" \
  "NOTICE" \
  "SHA256S.txt"
do
  if [[ -s "${REPO_DIR}/${rel}" ]]; then
    pass "${rel}"
  else
    fail "missing or empty: ${rel}"
  fi
done

echo "== forbidden OrangeFox leftovers"
for rel in \
  "device/xiaomi/rodin/twrp_rodin.mk" \
  "device/xiaomi/rodin/fox_rodin.mk" \
  "device/xiaomi/rodin/tools/patch-orangefox-recovery.py" \
  "device/xiaomi/rodin/tools/make-orangefox-vendor-boot.sh" \
  ".github/workflows/orangefox-build.yml"
do
  if [[ -e "${REPO_DIR}/${rel}" ]]; then
    fail "unexpected OrangeFox file still present: ${rel}"
  else
    pass "removed ${rel}"
  fi
done

echo "== product & board configuration"
grep -qF 'pb_rodin.mk' "${DEVICE_DIR}/AndroidProducts.mk" && pass "AndroidProducts.mk points to pb_rodin.mk" || fail "AndroidProducts.mk missing pb_rodin.mk"
grep -qF 'pb_rodin-eng' "${DEVICE_DIR}/AndroidProducts.mk" && pass "AndroidProducts.mk has pb_rodin-eng" || fail "AndroidProducts.mk missing pb_rodin-eng"
grep -qF 'vendor/pb/config/common.mk' "${DEVICE_DIR}/pb_rodin.mk" && pass "pb_rodin.mk inherits vendor/pb/config/common.mk" || fail "pb_rodin.mk missing vendor/pb/config/common.mk"
grep -qF 'PRODUCT_NAME := pb_rodin' "${DEVICE_DIR}/pb_rodin.mk" && pass "pb_rodin.mk sets PRODUCT_NAME := pb_rodin" || fail "pb_rodin.mk missing PRODUCT_NAME"
! grep -qF 'fox_rodin.mk' "${DEVICE_DIR}/BoardConfig.mk" && pass "BoardConfig.mk does not include fox_rodin.mk" || fail "BoardConfig.mk still includes fox_rodin.mk"
grep -qF 'PB_MAINTAINER := nader' "${DEVICE_DIR}/BoardConfig.mk" && pass "BoardConfig.mk sets PB_MAINTAINER" || fail "BoardConfig.mk missing PB_MAINTAINER"

echo "== shell & python syntax"
bash -n "${DEVICE_DIR}/vendorsetup.sh" && pass "vendorsetup.sh syntax" || fail "vendorsetup.sh syntax"
bash -n "${DEVICE_DIR}/tools/make-pbrp-vendor-boot.sh" && pass "make-pbrp-vendor-boot.sh syntax" || fail "make-pbrp-vendor-boot.sh syntax"
sh -n "${DEVICE_DIR}/installer/anykernel.sh" && pass "anykernel.sh syntax" || fail "anykernel.sh syntax"
python3 -m py_compile "${DEVICE_DIR}/tools/patch-pbrp-recovery.py" "${DEVICE_DIR}/tools/test_patch_pbrp_recovery.py" && pass "python syntax" || fail "python syntax"

echo "== workflow validation"
if python3 -c "import yaml" >/dev/null 2>&1; then
  python3 - "${WORKFLOW}" <<'PY' && pass "pbrp-build.yml valid YAML and dispatch-only" || fail "pbrp-build.yml invalid"
import sys, yaml
with open(sys.argv[1], encoding="utf-8") as fh:
    doc = yaml.safe_load(fh)
on = doc.get("on") or doc.get(True)
assert isinstance(on, dict) and set(on.keys()) == {"workflow_dispatch"}, f"unexpected triggers: {on}"
jobs = doc["jobs"]
assert "vbpatch" in jobs and "build" in jobs
PY
else
  grep -qF 'workflow_dispatch:' "${WORKFLOW}" && ! grep -qE '^[[:space:]]+push:' "${WORKFLOW}" && pass "pbrp-build.yml dispatch-only (PyYAML unavailable locally)" || fail "pbrp-build.yml trigger check"
fi
grep -qF 'manifest_pb' "${WORKFLOW}" && pass "workflow syncs manifest_pb" || fail "workflow missing manifest_pb"
grep -qF 'lunch pb_rodin-eng' "${WORKFLOW}" && pass "workflow lunches pb_rodin-eng" || fail "workflow missing lunch pb_rodin-eng"
grep -qF 'patch-pbrp-recovery.py' "${WORKFLOW}" && pass "workflow runs patch-pbrp-recovery.py" || fail "workflow missing patch-pbrp-recovery.py"
grep -qF 'make-pbrp-vendor-boot.sh' "${WORKFLOW}" && pass "workflow runs make-pbrp-vendor-boot.sh" || fail "workflow missing make-pbrp-vendor-boot.sh"
grep -qF '.repo/manifests/default.xml' "${WORKFLOW}" && pass "workflow preserves default.xml for roomservice.py" || fail "workflow missing default.xml guard"

echo "== patcher unit tests"
python3 -m unittest "${DEVICE_DIR}/tools/test_patch_pbrp_recovery.py" >/dev/null 2>&1 && pass "test_patch_pbrp_recovery.py" || fail "test_patch_pbrp_recovery.py"

if [[ "${errors}" -gt 0 ]]; then
  echo "FAILED with ${errors} error(s)" >&2
  exit 1
fi
echo "ALL CHECKS PASSED"
