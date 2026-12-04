"""Build a test-only Go overlay for a pinned, clean checkout. Only I/O constructors change."""
import argparse
import json
import pathlib
import subprocess

root = pathlib.Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("checkout", type=pathlib.Path)
parser.add_argument("out", type=pathlib.Path)
args = parser.parse_args()
repo = args.checkout.resolve()
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
commit = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD"], text=True).strip()
if subprocess.check_output(["git","-C",repo,"status","--porcelain"]):
    raise SystemExit("Use a clean source checkout and keep all outputs outside it.")
tree = subprocess.check_output(["git", "-C", repo, "rev-parse", "HEAD^{tree}"], text=True).strip()
records = json.loads((root / "results.json").read_text())
if tree not in {entry["tree"] for entry in records.values()}:
    raise ValueError("Checkout differs from the four source trees in results.json")
mapping = {}
def instrument(file, function, substitutions):
    path = repo / "csi" / file
    original = subprocess.check_output(["git", "-C", repo, "show", "HEAD:csi/"+file]).decode()
    if path.read_text() != original:
        raise ValueError(f"Source differs from Git: {file}")
    source = pathlib.Path(mapping[str(path)]).read_text() if str(path) in mapping else original
    start = source.index(function)
    end = source.find("\nfunc ", start+len(function))
    if end < 0:
        end = len(source)
    region = source[start:end]
    for old, new, count in substitutions:
        found = region.count(old)
        if found != count:
            raise ValueError(f"{file}: expected {count} copies of {old}, found {found}")
        region = region.replace(old,new)
    target = out / file
    target.write_text(source[:start] + region + source[end:])
    mapping[str(path)] = str(target)
instrument("node_server.go", "func (ns *NodeServer) getMounter(", [
    ('mount.New("")', 'researchMount', 3),
    ('mount.New("/usr/local/sbin/nsmounter")', 'researchMount', 1),
    ('Exec: utilexec.New()', 'Exec: researchMountExec', 1),
    ('NewForcedParamsExec(cmdParamMapping)', 'researchForcedExec(cmdParamMapping)', 1),
])
instrument("node_server.go", "func (ns *NodeServer) NodeStageVolume(", [
    ('crypto.VolumeMapper(volumeID, dataEngine)', 'researchMappedDevice', 1),
    ('crypto.OpenVolume(volumeID, dataEngine, devicePath, passphrase)', 'researchOpen(devicePath)', 1),
    ('crypto.IsDeviceMappedToNullPath(cryptoDevice)', 'researchNull(cryptoDevice)', 1),
    ('crypto.EncryptVolume(devicePath, passphrase, cryptoParams)', 'researchUnexpectedCrypto(cryptoParams)', 1),
    ('crypto.CloseVolume(volumeID, dataEngine)', 'researchUnexpectedCrypto(volumeID)', 1),
    ('mount.NewResizeFs(utilexec.New())', 'mount.NewResizeFs(researchResizeExec)', 1),
])
instrument("util.go", "func getDiskFormat(", [
    ('mount.New("")', 'researchMount', 1),
    ('Exec: utilexec.New()', 'Exec: researchOuterExec', 1),
])
for dest,src in [('coverage_effects.go','effects.go.txt'),('coverage_lifecycle_test.go','lifecycle_test.go.txt')]:
    mapping[str(repo/'csi'/dest)] = str(root/src)
(out/'overlay.json').write_text(json.dumps({'Replace':mapping},indent=2)+'\n')
print(commit)
