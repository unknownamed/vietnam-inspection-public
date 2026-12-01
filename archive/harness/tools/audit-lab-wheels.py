"""Audit downloaded wheels against Linux/Python 3.10, without installing them."""

from concurrent.futures import ThreadPoolExecutor
import email
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import urllib.parse
import urllib.request
import zipfile

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(value for key, value in attrs if key == "href")


def publisher(row):
    if row["name"] in {"torch", "torchvision", "triton"}:
        index = "https://download.pytorch.org/whl/cu128/" + row["name"] + "/"
        links = Links()
        links.feed(urllib.request.urlopen(index, timeout=30).read().decode())
        for href in links.hrefs:
            url = urllib.parse.urljoin(index, href)
            parsed = urllib.parse.urlparse(url)
            if urllib.parse.unquote(parsed.path.rsplit("/", 1)[-1]) == row["filename"]:
                expected = urllib.parse.parse_qs(parsed.fragment).get("sha256", [None])[0]
                if expected != row["sha256"]:
                    raise ValueError("Official Torch wheel digest differs")
                return {"url": url.split("#", 1)[0], "publisher_metadata": index,
                        "publisher_digest_verified": True}
        raise ValueError("Exact wheel missing from official Torch index")
    url = "https://pypi.org/pypi/" + row["name"] + "/" + row["version"] + "/json"
    metadata = json.loads(urllib.request.urlopen(url, timeout=30).read())
    for item in metadata["urls"]:
        if item["filename"] == row["filename"]:
            if item["digests"]["sha256"] != row["sha256"] or item["size"] != row["bytes"]:
                raise ValueError("PyPI publisher wheel digest differs: " + row["filename"])
            return {"url": item["url"], "publisher_metadata": url,
                    "publisher_digest_verified": True}
    raise ValueError("Exact wheel missing from PyPI release metadata")


def main():
    root = Path(__file__).resolve().parent.parent
    input_path = root / "requirements/model-runtime-lab.in"
    folder = root / "runtime/lab-gpu-wheels"
    readback_path = root / "qa-output/lab-runtime-target-readback-2026-10-16.json"
    readback_raw = readback_path.read_bytes()
    readback = json.loads(readback_raw)["nvml_snapshot"]
    if readback.get("ready") is not True or readback.get("python_version") != [3, 10, 12]:
        raise ValueError("Observed lab Python version required")
    target = {"os_name": "posix", "sys_platform": "linux",
              "platform_system": "Linux", "platform_machine": "x86_64",
              "implementation_name": "cpython", "platform_python_implementation": "CPython",
              "python_version": "3.10", "python_full_version": "3.10.12",
              "implementation_version": "3.10.12", "extra": "",
              "platform_release": readback["platform_release"], "platform_version": readback["platform_version"]}
    rows, by_name = [], {}
    for path in sorted(folder.glob("*.whl")):
        with zipfile.ZipFile(path) as archive:
            names = [name for name in archive.namelist()
                     if name.count("/") == 1 and name.endswith(".dist-info/METADATA")]
            if len(names) != 1:
                raise ValueError("One package metadata record is required")
            metadata = email.message_from_bytes(archive.read(names[0]))
        name = canonicalize_name(metadata["Name"])
        if name in by_name:
            raise ValueError("Multiple wheel versions require explicit reconciliation")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        row = {"name": name, "version": metadata["Version"], "filename": path.name,
               "sha256": digest, "bytes": path.stat().st_size,
               "requires_python": metadata.get("Requires-Python"),
               "requires_dist": metadata.get_all("Requires-Dist", []), "required_for_target": False}
        rows.append(row)
        by_name[name] = row
    roots = [Requirement(line.strip()) for line in input_path.read_text().splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    queue = [(requirement, "root") for requirement in roots]
    checked, missing, conflicts = set(), {}, []
    while queue:
        requirement, source = queue.pop()
        if requirement.marker and not requirement.marker.evaluate(target):
            continue
        name = canonicalize_name(requirement.name)
        row = by_name.get(name)
        if row is None:
            missing.setdefault(str(requirement), []).append(source)
            continue
        if not requirement.specifier.contains(row["version"], prereleases=True):
            conflicts.append({"name": name, "installed_version": row["version"], "requirement": str(requirement), "source": source})
        if row["requires_python"] and not SpecifierSet(row["requires_python"]).contains("3.10.12"):
            conflicts.append({"name": name, "requires_python": row["requires_python"]})
        row["required_for_target"] = True
        key = name, tuple(sorted(requirement.extras))
        if key in checked:
            continue
        checked.add(key)
        for raw in row["requires_dist"]:
            child = Requirement(raw)
            environments = [{**target, "extra": extra} for extra in (requirement.extras or {""})]
            if not child.marker or any(child.marker.evaluate(value) for value in environments):
                queue.append((Requirement(str(child).split(";", 1)[0]), name))
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row, information in zip(rows, pool.map(publisher, rows)):
            row.update(information)
    report = {"schema_version": 1, "state": "metadata_verified" if not missing and not conflicts else "dependencies_incomplete",
              "target_environment": target, "input_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
              "target_readback_sha256": hashlib.sha256(readback_raw).hexdigest(),
              "installed_on_lab": False, "model_loaded": False, "gpu_used": False,
              "packages": rows, "missing_dependencies": missing, "dependency_conflicts": conflicts,
              "required_packages": sum(row["required_for_target"] for row in rows),
              "total_download_bytes": sum(row["bytes"] for row in rows)}
    (root / "requirements/model-runtime-lab.lock.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("state", "required_packages", "total_download_bytes", "missing_dependencies", "dependency_conflicts", "installed_on_lab")}))
    return 0 if report["state"] == "metadata_verified" else 2


if __name__ == "__main__":
    raise SystemExit(main())
