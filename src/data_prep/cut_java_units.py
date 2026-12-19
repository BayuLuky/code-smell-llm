# =====================================================================
# src/data_prep/cut_java_units.py  —  POTONG BERKAS JAVA KE UNIT BERLABEL
# ---------------------------------------------------------------------
# Berkas Java mentah berupa FILE UTUH (header lisensi, package, import,
# seluruh kelas). Skrip ini memotong tiap berkas ke UNIT yang dinilai
# (method/kelas pada baris start_line..end_line), agar tiap sampel
# benar-benar berisi satu unit berlabel saja — konsisten dgn sampel Python.
#
#   Label MLCQ (long_method, god_class, feature_envy, data_class,
#   non_smells): dipotong memakai baris dari java_mlcq_manifest.csv.
#   long_parameter_list: tidak ada di manifes -> method >7 parameter
#   dicari dgn javalang lalu dipotong dgn penghitungan kurung kurawal.
#
# AMAN & DAPAT DIULANG: file utuh dicadangkan ke data/raw/java_full_backup
# lebih dulu; pemotongan selalu dilakukan DARI cadangan itu.
#
# Setelah menjalankan ini, jalankan ulang:
#     python src\data_prep\assemble_dataset.py
#     python src\data_prep\prep_sonar_scan.py
# =====================================================================

import sys
import re
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import config
import pandas as pd
import javalang

RAWJAVA = config.RAW_DIR / "java"
BACKUP = config.RAW_DIR / "java_full_backup"
MANIFEST = config.LABELS_DIR / "java_mlcq_manifest.csv"
MLCQ_LABELS = ["long_method", "god_class", "feature_envy", "data_class", "non_smells"]
LPL = "long_parameter_list"
PARAM_THRESHOLD = config.THRESHOLDS["long_parameter_list_count"]   # 7


def cut(lines, s, e):
    return "\n".join(lines[s - 1:e]) + "\n"


def dedouble(lines):
    """Perbaiki berkas yang 'berganda' (tiap baris diikuti baris kosong akibat
    akhir-baris \\r\\r\\n). Jika >90% baris ganjil kosong, ambil baris genap saja
    sehingga penomoran kembali sesuai aslinya. Berkas normal tidak berubah."""
    if len(lines) < 6:
        return lines
    odd = lines[1::2]
    blank = sum(1 for l in odd if l.strip() == "")
    if blank / max(1, len(odd)) > 0.9:
        return lines[0::2]
    return lines


# --- penghitungan kurung kurawal untuk menemukan akhir method (LPL) ---
def _strip_noise(line, state):
    """Hapus string, char, dan komentar agar tak salah hitung '{' '}'."""
    out = []
    i = 0
    in_block = state["block"]
    while i < len(line):
        two = line[i:i + 2]
        if in_block:
            if two == "*/":
                in_block = False; i += 2; continue
            i += 1; continue
        if two == "/*":
            in_block = True; i += 2; continue
        if two == "//":
            break
        c = line[i]
        if c == '"':
            i += 1
            while i < len(line) and line[i] != '"':
                if line[i] == "\\": i += 1
                i += 1
            i += 1; continue
        if c == "'":
            i += 1
            while i < len(line) and line[i] != "'":
                if line[i] == "\\": i += 1
                i += 1
            i += 1; continue
        out.append(c); i += 1
    state["block"] = in_block
    return "".join(out)


def find_end_by_brace(lines, start_idx):
    depth = 0; started = False; state = {"block": False}
    for i in range(start_idx, len(lines)):
        clean = _strip_noise(lines[i], state)
        for ch in clean:
            if ch == "{":
                depth += 1; started = True
            elif ch == "}":
                depth -= 1
            elif ch == ";" and not started:
                return i          # method abstrak/interface: berakhir di ';'
        if started and depth == 0:
            return i
    return len(lines) - 1


def lpl_range(full_text):
    """Cari method/konstruktor pertama dgn >7 parameter; kembalikan (start,end) 1-based."""
    try:
        tree = javalang.parse.parse(full_text)
    except Exception:
        return None
    lines = full_text.splitlines()
    starts = []
    for _, node in tree:
        if isinstance(node, (javalang.tree.MethodDeclaration,
                             javalang.tree.ConstructorDeclaration)):
            if node.parameters and len(node.parameters) > PARAM_THRESHOLD:
                if node.position:
                    starts.append(node.position.line)
    if not starts:
        return None
    s = min(starts)
    e = find_end_by_brace(lines, s - 1) + 1
    return s, e


def main():
    if not MANIFEST.exists():
        print("java_mlcq_manifest.csv tidak ada."); return
    m = pd.read_csv(MANIFEST)
    m["sample_id"] = m["sample_id"].astype(str)
    rng = {r["sample_id"]: (int(r["start_line"]), int(r["end_line"]))
           for _, r in m.iterrows()}

    if not BACKUP.exists():
        shutil.copytree(RAWJAVA, BACKUP)
        print(f"Cadangan file utuh dibuat: {BACKUP}")
    else:
        print(f"Cadangan sudah ada, memotong dari sana: {BACKUP}")

    stats = {"mlcq_ok": 0, "tanpa_manifes": 0, "lpl_ok": 0, "lpl_gagal": 0,
             "diperbaiki_berganda": 0}
    fail_ids = []

    for label in MLCQ_LABELS:
        sdir, odir = BACKUP / label, RAWJAVA / label
        if not sdir.exists():
            continue
        odir.mkdir(parents=True, exist_ok=True)
        for f in sorted(sdir.glob("*.java")):
            raw = f.read_text(encoding="utf-8").splitlines()
            lines = dedouble(raw)
            if len(lines) != len(raw):
                stats["diperbaiki_berganda"] += 1
            if f.stem in rng:
                s, e = rng[f.stem]
                e = min(e, len(lines))
                (odir / f.name).write_text(cut(lines, s, e), encoding="utf-8")
                stats["mlcq_ok"] += 1
            else:
                (odir / f.name).write_text("\n".join(lines) + "\n", encoding="utf-8")
                stats["tanpa_manifes"] += 1
                fail_ids.append(f"{label}/{f.stem}")

    sdir, odir = BACKUP / LPL, RAWJAVA / LPL
    if sdir.exists():
        odir.mkdir(parents=True, exist_ok=True)
        for f in sorted(sdir.glob("*.java")):
            raw = f.read_text(encoding="utf-8").splitlines()
            ded = dedouble(raw)
            if len(ded) != len(raw):
                stats["diperbaiki_berganda"] += 1
            text = "\n".join(ded)
            r = lpl_range(text)
            if r:
                s, e = r
                (odir / f.name).write_text(cut(text.splitlines(), s, e), encoding="utf-8")
                stats["lpl_ok"] += 1
            else:
                (odir / f.name).write_text(text, encoding="utf-8")
                stats["lpl_gagal"] += 1
                fail_ids.append(f"{LPL}/{f.stem}")

    print("\n=== Pemotongan selesai ===")
    for k, v in stats.items():
        print(f"  {k:<14}: {v}")
    if fail_ids:
        print("\n[PERHATIAN] Berkas yang tidak terpotong (dibiarkan utuh):")
        for x in fail_ids:
            print("   -", x)
    print("\nLangkah berikutnya: jalankan ulang assemble_dataset.py lalu prep_sonar_scan.py")


if __name__ == "__main__":
    main()
