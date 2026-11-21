import json, stat, subprocess, tempfile
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from core.training_file_inventory import SoftwareInventoryService
from core.training_preflight import ContainedRuntimeQualificationService
from core.training_process import ProcessInventory

def digest(raw): return sha256(raw).hexdigest()
archive = Path("../stock-6xq4dmzd/attempt-a25514dd6bc14a0f9b9a2001f952b33d/MediaOrganizer-a.0.4.23-windows-x64.zip").resolve()
archive_hash = "aad65a14a2b40008d9a6597250eb15b823fd2df0fd78700f2300edc27db48802"
assert digest(archive.read_bytes()) == archive_hash
scratch = Path(tempfile.mkdtemp(prefix="worker-python-startup-", dir=".")).resolve()
root = scratch / "python"
root.mkdir()
prefix = "Runtime/python/"
selected = {}
with ZipFile(archive) as bundle:
    for entry in bundle.infolist():
        if not entry.filename.startswith(prefix):
            continue
        name = entry.filename[len(prefix):]
        rel = PurePosixPath(name)
        if not name or entry.is_dir():
            continue
        top = len(rel.parts) == 1
        if not (top and (rel.suffix.casefold() in {".pyd", ".dll", ".zip"}
                or name in {"python.exe", "LICENSE.txt", "python.cat"})
                or name.startswith(("Lib/site-packages/PIL/", "Lib/site-packages/pillow-12.3.0.dist-info/"))):
            continue
        assert not rel.is_absolute() and rel.as_posix() == name and ".." not in rel.parts
        assert not any(c in name for c in "\\:")
        assert stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
        assert name.casefold() not in selected
        raw = bundle.read(entry)
        target = root.joinpath(*rel.parts)
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
        selected[name.casefold()] = digest(raw)
assert {"python.exe","python313.zip","python313.dll","license.txt"} <= selected.keys()
pth = root / "python313._pth"
pth.write_bytes(b"python313.zip\r\n.\r\n")
owner = SoftwareInventoryService()
captured = owner.capture(root)
manifest = scratch / "worker-inventory.json"
owner.save(captured,manifest)
inv = ProcessInventory(str(root),str(manifest),captured.fingerprint,len(captured.files),captured.byte_count)
worker = ContainedRuntimeQualificationService.from_reviewed_worker_inventory(inv,"python.exe")
probe = '''
import json, sys
from pathlib import Path
root = Path(sys.executable).parent.resolve()
assert sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
assert [Path(p).resolve() for p in sys.path] == [root / "python313.zip", root]
assert "site" not in sys.modules
site = root / "Lib" / "site-packages"
sys.path.insert(0, str(site))
import PIL
from PIL import Image, _imaging
for module in (PIL, Image, _imaging):
    assert Path(module.__file__).resolve().is_relative_to(site)
im = Image.new("RGB",(2,2),"red")
assert im.getpixel((0,0)) == (255,0,0)
print(json.dumps({"python":sys.version.split()[0],"pillow":PIL.__version__,
    "origins":[str(Path(m.__file__).relative_to(root)) for m in (PIL,Image,_imaging)]}))
'''
run = subprocess.run([str(root/"python.exe"),"-I","-S","-B","-c",probe],
    cwd=scratch,capture_output=True,text=True,timeout=20)
assert run.returncode == 0, run.stderr
observed = json.loads(run.stdout)
assert observed["python"] == "3.13.15" and observed["pillow"] == "12.3.0"
assert owner.capture(root) == captured
data = {"directory":str(scratch),"archive_sha256":archive_hash,"software_inventory_sha256":captured.fingerprint,
    "files":len(captured.files),"bytes":captured.byte_count,"python_sha256":worker._worker_python.sha256,
    "startup_sha256":digest(pth.read_bytes()),"observed":observed}
Path("worker-startup-evidence.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
print(json.dumps(data))
