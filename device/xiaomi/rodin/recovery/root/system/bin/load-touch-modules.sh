#!/system/bin/sh
# Diagnostic-only until a recovery-specific module design is validated.
# The local Global SCP/Goodix/FocalTech binaries are unmodified. Their SCP path
# requires firmware/reserved memory not yet verified in recovery. insmod can
# panic the kernel before it returns, so neither error logging nor a vermagic
# check is an adequate safety gate. Keep stock first-stage module loading intact.
LOG="${RODIN_MODULE_LOG:-/tmp/rodin-module-load.log}"
mkdir -p "$(dirname "${LOG}")"
echo "Recovery module startup blocked, kernel: $(uname -r)" > "${LOG}"

echo "BLOCKED: SCP/touch prerequisites and module dependencies are unverified." >> "${LOG}"
echo "No recovery-only modules were loaded; touch/haptics remain unvalidated." >> "${LOG}"
echo "rodin recovery module loading is blocked; see ${LOG}" >&2
exit 1
