# Can a staging retry reach the XFS formatter?

Longhorn checks the device before Kubernetes checks it again inside `SafeFormatAndMount`. In a controlled staging request, the first probe identified XFS and the second returned no signature. Upstream requested a formatter. Carrying the first observation into the mount step stopped that request and returned the retryable CSI status `Aborted`.

The four variants below use the same Longhorn master revision. The numbers count requests received by an inert formatter during one staging call. Each observation repeated identically three times.

| Device observation | Upstream | Readability change #5243 | Same-device observation change | Both changes |
| --- | ---: | ---: | ---: | ---: |
| First probe identified XFS, second found no signature | 1 | 1 | **0** | **0** |
| First probe found no signature, first-block read returned zero bytes | 1 | **0** | 1 | **0** |
| New device, readable first block, neither probe found a signature | 1 | 1 | 1 | 1 |
| Previously initialized device after restart, readable first block, neither probe found a signature | 1 | 1 | 1 | 1 |

MathGraph scored nine cases covering both guards, first use, filesystem checks, probe errors, read-only staging and an encrypted mapping. Upstream passed 7/9, each change individually passed 8/9, and both together passed 9/9. Adding the last row as a tenth requirement made the combined result 9/10. The final two rows present identical probe and first-block results. The driver would need independent information to distinguish the two histories.

The native harness calls the Longhorn CSI `NodeStageVolume` RPC with a fresh node server for each stage, an in-memory manager API, regular temporary files and recorded command and mount effects. The zero-byte read uses a zero-length regular file. The formatter, mount and encryption operations are simulated. The operator report establishes that formatting was attempted during an outage. Its first and second probe results are unknown.

[Operator report](https://github.com/longhorn/longhorn/issues/14042) · [Readability change #5243](https://github.com/longhorn/longhorn-manager/pull/5243) · [Same-device observation change](https://github.com/metalogiclabs/longhorn-manager/commit/9dcb6c689fa819b0fd49e9a203bc694c6c41a646)

## Run the native comparison

Use Linux, Python 3.9 or later, Git and Go 1.27.3. Set `EVIDENCE` to the absolute path of this evidence directory. From a separate scratch directory, prepare a disposable checkout with the three public revisions. Use a fresh output directory.

```sh
git clone https://github.com/longhorn/longhorn-manager.git longhorn-source
git -C longhorn-source fetch https://github.com/guolxingxing/longhorn-manager.git acf6ac7e5636e481c11f96308c4856f54a80217d
git -C longhorn-source fetch https://github.com/metalogiclabs/longhorn-manager.git 9dcb6c689fa819b0fd49e9a203bc694c6c41a646
git -C longhorn-source switch --detach cec1f1f70c3b8237eff4af9cdee945bf6b17fda6
python3 "$EVIDENCE/replay.py" longhorn-source native-output
```

The runner applies the readability patch to each base using a temporary Git index. It checks all four Git tree hashes, runs ten scenarios three times on each tree and compares all 120 results with [the recorded observations](results.json). The output directory contains the Go test logs.

With a checkout of MathGraph at commit `e1e6d302491e9925394baea70d946466cc572220`, the following command replays the formatter counts from the observations and checks the nine-case and ten-case conclusions.

```sh
python3 "$EVIDENCE/mathgraph_comparison.py" "$MATHGRAPH" mathgraph-output
```
