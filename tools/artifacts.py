"""Inventory the exact local runtime and build wheels. Use a clean wheelhouse."""

from email.parser import BytesParser
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def checksum(p):
    with p.open("rb") as f:
        h = sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


dist, house = map(Path, sys.argv[1:])
(wheel,) = dist.glob("*.whl")
(source,) = dist.glob("*.tar.gz")
lock = Path("locks/release.txt").read_text()
pins = {}
for line in lock.replace(chr(92) + "\n", "").splitlines():
    if not line.strip() or line.startswith("#"):
        continue
    spec, *hashes = line.split("--hash=sha256:")
    r = Requirement(spec.strip())
    if not r.marker or r.marker.evaluate():
        pins[canonicalize_name(r.name)] = (r.specifier, {h.strip() for h in hashes})


def bundled(z):
    result = []
    for path in sorted(z.namelist()):
        if path.count("/") > 1 and path.endswith(".dist-info/METADATA"):
            info = BytesParser().parsebytes(z.read(path))
            result.append((info["Name"], info["Version"]))
        if path == "pip/_vendor/vendor.txt":
            for line in z.read(path).decode().splitlines():
                line = line.split("#")[0].strip()
                if line:
                    n, v = line.split("==")
                    result.append((n, v))
    return [
        {
            "type": "library",
            "name": canonicalize_name(n),
            "version": v,
            "scope": "excluded",
            "purl": f"pkg:pypi/{canonicalize_name(n)}@{v}",
        }
        for n, v in result
    ]


components = {}
deps = {}
for p in [wheel, *sorted(house.glob("*.whl"))]:
    digest = checksum(p)
    with ZipFile(p) as z:
        (meta,) = [
            n
            for n in z.namelist()
            if n.count("/") == 1 and n.endswith(".dist-info/METADATA")
        ]
        data = BytesParser().parsebytes(z.read(meta))
        name = canonicalize_name(data["Name"])
        version = data["Version"]
        if name in components:
            raise ValueError("duplicate component")
        if p != wheel and (version not in pins[name][0] or digest not in pins[name][1]):
            raise ValueError("unexpected wheel")
        ref = f"pkg:pypi/{name}@{version}"
        components[name] = {
            "type": "library",
            "name": name,
            "version": version,
            "bom-ref": ref,
            "purl": ref,
            "hashes": [{"alg": "SHA-256", "content": digest}],
            "properties": [{"name": "vn-lpr:wheel", "value": p.name}],
        }
        vendored = bundled(z)
        if vendored:
            components[name]["components"] = vendored
        if p == wheel:
            components[name]["properties"].extend(
                {"name": "vn-lpr:sha256:" + n, "value": sha256(z.read(n)).hexdigest()}
                for n in sorted(z.namelist())
                if n.startswith("vn_lpr/assets/")
            )
        requires = map(Requirement, data.get_all("Requires-Dist", []))
        deps[name] = sorted(
            {
                canonicalize_name(r.name)
                for r in requires
                if not r.marker or r.marker.evaluate()
            }
        )
if set(components) != set(pins) | {"vn-lpr"}:
    raise ValueError("wheelhouse mismatch")
runtime = {"vn-lpr"}
for _ in components:
    runtime.update(d for k in list(runtime) for d in deps[k])
for k in components.keys() - runtime:
    components[k]["scope"] = "excluded"
links = [
    {
        "ref": components[k]["purl"],
        "dependsOn": [components[x]["purl"] for x in deps[k]],
    }
    for k in sorted(deps)
]
bom = {
    "bomFormat": "CycloneDX",
    "specVersion": "1.6",
    "version": 1,
    "metadata": {"component": components.pop("vn-lpr")},
    "components": list(components.values()),
    "dependencies": links,
}
out = dist / "sbom.cdx.json"
out.write_text(json.dumps(bom, indent=2) + "\n", encoding="utf8", newline="\n")
(dist / "SHA256SUMS").write_text(
    "".join(f"{checksum(p)}  {p.name}\n" for p in (wheel, source, out)),
    encoding="ascii",
    newline="\n",
)
