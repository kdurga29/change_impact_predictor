# WSL disk lock: measured diagnosis

December 2, 2026, approximately 20:19–20:28 IST. **Not recovered.** This continuation investigated the existing Ubuntu disk without changing application code, repeating GNN training or running another Windows restart. [Raw measurements and complete administrator diagnostic transcripts](./benchmarks/wsl-disk-lock-diagnosis.json).

## Findings

1. Windows reports kernel boot November 30, 09:48:24 IST. The original `vmwp.exe` PID 18316 and `vmmemWSL` PID 21876 still have their December 2, 13:13:30 creation times. This is the observed connected environment; it does not establish what restart action was attempted outside this session.
2. VHDMP event 12 associates the existing Ubuntu disk with VM `487526DE-5E43-4F17-9DAD-EF65B0A3ED8D`; event 17 records its successful guest-only surface at 13:13:32.
3. **At 14:39:02 Windows logged resource-exhaustion event 2004.** Largest reported consumers were Python 3,273,248,768 bytes, WSL 3,085,631,488 bytes and the editor 1,733,689,344 bytes. At 14:39:13 Windows displayed an out-of-virtual-memory warning.
4. **At 14:39:24 VHDMP event 11 recorded a disk flush failure, `0xC000009A` (`STATUS_INSUFFICIENT_RESOURCES`), and surface invalidation.** This is stronger evidence than the previous generic restart recommendation. It does not prove filesystem damage or establish the exact kernel deadlock.
5. A fresh Ubuntu `/bin/true` launch still fails at `CreateInstance/MountDisk/HCS/ERROR_SHARING_VIOLATION`. VHDMP records the corresponding backing-file sharing failure `0xC0000043`.
6. A read-only shared file open succeeds; a read-only exclusive open fails. Neither probe writes to the disk. `Get-DiskImage` reports `Attached=False`, which excludes a normal host-mounted disk from the observed result, not a guest/kernel storage reference.
7. Microsoft-signed Sysinternals Handle was downloaded from Microsoft's official site and its Authenticode signature verified. An elevated all-process search found no named disk handle. Full worker-handle enumeration found STORVSP adapter/share handles but no endpoint explicitly naming this Ubuntu disk. **The exact remaining lock holder has not been identified.** Absence from Handle is not proof that antivirus or another kernel component is uninvolved.
8. The retained worker has exactly one thread, TID 23876, `Wait/Executive`. HCS enumerates the VM as `Unknown`. This is consistent with incomplete VM/kernel-storage cleanup; no local kernel stack dump was obtained, so an exact VID/STORVSP code path is not claimed.

## Non-destructive recovery attempts in this continuation

- Microsoft's documented `HcsShutDownComputeSystem` opened the exact existing VM and accepted the graceful request, but `HcsWaitForOperationResult` timed out after 20 seconds (`0x80370118`). The worker remained.
- One normal Host Compute Service stop/restart attempt was guarded against other compute systems and running dependent services. The graceful stop timed out after 20 seconds. **`vmcompute` remains `StopPending`; it did not reach a state where the script could start it.** `WslService` remains running. No service process was forcibly killed.
- No Windows restart, disk deletion, distro unregister, disk detach, handle closure, filesystem repair, kernel-memory modification or recovery from an alternate distro was attempted. The existing image and registration remain in place.

These observations do not establish a safe automated release procedure. Do not repeat service-stop/restart loops while the service is pending. Do not treat a host `Attached=False` result as permission to manipulate guest storage.

## Remaining boundary and next validation

The current restriction against destructive recovery is preserved. Force-closing unidentified storage/VID handles, forcibly detaching the image or patching kernel state can put existing data at risk and was excluded. The next useful step is Windows virtualization support/debugger investigation of the retained worker and storage references, using this evidence. No logs were uploaded, support issue created or message sent externally. No additional restart is scheduled or pending approval in this continuation.

Memory pressure should be addressed before resumed inference/browser validation: on this approximately 6 GB host, run ML/browser workloads sequentially and assess a conservative WSL memory/swap budget. Current measurements show an 18,331 MB paging file; this is not evidence that its allocation was sufficient at the original failure. No paging-file or WSL configuration changes were made, and increasing paging is not claimed to release the current lock.

After genuine recovery, validate the existing guest filesystem/services and Docker containment attestation before executing imported repositories. Then run the four runtime tests, actual AI browser workflow, bounded public tqdm model repair with unchanged Docker regression tests, and complete isolated Python suite. The last completed suite remains **94 passed, 4 failed, 0 skipped**; it was not rerun against the unavailable backend in this diagnosis-only continuation. Production-readiness remains incomplete.

## Reference checks

- [Microsoft Handle documentation](https://learn.microsoft.com/en-us/sysinternals/downloads/handle) describes handle inspection and warns about forced handle closure.
- [Microsoft graceful HCS shutdown API](https://learn.microsoft.com/en-us/virtualization/api/hcs/reference/hcsshutdowncomputesystem) and [bounded operation wait](https://learn.microsoft.com/en-us/virtualization/api/hcs/reference/hcswaitforoperationresult) were used for the supported shutdown attempt.
- [An analogous upstream WSL teardown report](https://github.com/microsoft/WSL/issues/41966) describes a single-thread worker and kernel wait. Its specific root cause and invasive workaround are **not verified for this computer** and were not applied. In particular, this session did not find the disk-naming endpoint required by that report's workaround.
