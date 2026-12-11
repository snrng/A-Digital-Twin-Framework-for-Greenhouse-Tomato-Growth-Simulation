"""
Ham Mendeley veri setlerini ortak ham veri klasörüne (proje kökü/raw_data/; bkz. sera/paths.py) indirir ve dosya özetlerini (SHA-256) doğrular.

    python tools/download_data.py            # indir + aç + doğrula
    python tools/download_data.py --verify   # yalnız doğrula (elle indirdiysen)

Veri setleri:
  xylem  doi:10.17632/9hyv69sm82.1  https://data.mendeley.com/datasets/9hyv69sm82/1   (CC BY 4.0)
  hoog   doi:10.17632/tkbkzdt5nr.2  https://data.mendeley.com/datasets/tkbkzdt5nr/2   (lisans belirtilmemiş)

Otomatik indirme adresi Mendeley'in genel "zip" arayüzüdür; bu proje hazırlanırken bu adres DENENEMEDİ
(çalışma ortamının internet erişimi yoktu). İndirme başarısız olursa: veri seti sayfasında "Download All"
ile zip'i indir, raw_data/xylem (veya raw_data/hoog) klasörüne aç, sonra --verify ile doğrula.
Doğrulama, klasör yapısından bağımsızdır: dosyalar göreli yollarıyla data/raw_manifest.json'daki özetlerle
karşılaştırılır.
"""

import argparse
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sera.paths import raw_root  # noqa: E402

RAW = raw_root()
DATASETS = {
    "xylem": ("9hyv69sm82", 1),
    "hoog": ("tkbkzdt5nr", 2),
}
URL = "https://data.mendeley.com/public-api/zip/{id}/download/{version}"


def download(name: str) -> None:
    ds_id, ver = DATASETS[name]
    url = URL.format(id=ds_id, version=ver)
    print(f"Downloading {name} from {url} …")
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    target = RAW / name
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(target)
        # iç içe zip'ler (Mendeley bazen dosyaları ayrı zip olarak verir)
    for inner in list(target.rglob("*.zip")):
        with zipfile.ZipFile(inner) as z:
            z.extractall(inner.parent)
    print(f"  extracted to {target}")


def verify(name: str, manifest: dict) -> bool:
    expected = manifest[name]
    found = {}
    for p in (RAW / name).rglob("*"):
        if p.is_file() and p.suffix != ".zip":
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            found.setdefault(h, []).append(p)
    missing = [rel for rel, meta in expected.items() if meta["sha256"] not in found]
    ok = not missing
    print(f"{name}: {len(expected) - len(missing)}/{len(expected)} files verified"
          + ("" if ok else f"; missing or changed: {missing[:5]}{' …' if len(missing) > 5 else ''}"))
    return ok


def main():
    ap = argparse.ArgumentParser(description="Download and verify the raw Mendeley datasets")
    ap.add_argument("--verify", action="store_true", help="only verify files already in the raw-data folder")
    ap.add_argument("--only", choices=list(DATASETS), nargs="*")
    a = ap.parse_args()
    manifest = json.loads((ROOT / "data" / "raw_manifest.json").read_text(encoding="utf-8"))
    names = a.only or list(DATASETS)
    ok = True
    for n in names:
        if not a.verify:
            try:
                download(n)
            except Exception as e:  # noqa: BLE001
                print(f"  automatic download failed ({e}). Download '{n}' manually (see the top of this file).")
                ok = False
                continue
        ok &= verify(n, manifest)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
