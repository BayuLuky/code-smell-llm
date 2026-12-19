# =====================================================================
# src/sonar/pull_sonar_results.py  —  TARIK TEMUAN -> PREDIKSI PER SAMPEL
# ---------------------------------------------------------------------
# Menarik semua issue (hanya 6 aturan kita) dari SonarQube lewat Web API,
# memetakan tiap issue ke kelas smell, lalu menyimpulkan SATU prediksi
# per sampel untuk dibandingkan dengan ground_truth.csv.
#
# Pemetaan aturan -> kelas:
#   S138  -> long_method
#   S107  -> long_parameter_list
#   S1448, S6539 -> god_class
# (data_class, feature_envy: SonarQube tak punya aturan -> mustahil terdeteksi)
#
# Bila >1 kelas menyala pada satu sampel (mis. kelas god yang juga punya
# method panjang), dipilih menurut PRIORITY (didokumentasikan). Jumlah
# konflik dilaporkan agar dampaknya transparan.
#
# Keluaran: results/sonar/sonar_predictions.csv  (id, language, true_label,
# sonar_pred, rules_fired) + ringkasan akurasi & matriks kebingungan.
#
# Jalankan dari folder utama proyek (server harus hidup):
#     python src\sonar\pull_sonar_results.py TOKEN_ANDA
# =====================================================================

import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import config
import requests
import pandas as pd

BASE = "http://localhost:9000"
PROJECT = "code-smell-llm"

RULES = ["java:S138", "java:S107", "java:S1448", "java:S6539",
         "python:S138", "python:S107"]
RULE2CLASS = {
    "java:S138": "long_method", "python:S138": "long_method",
    "java:S107": "long_parameter_list", "python:S107": "long_parameter_list",
    "java:S1448": "god_class", "java:S6539": "god_class",
}
# Prioritas saat >1 kelas menyala pada satu sampel.
# Alasan: S107 (long_parameter_list) adalah aturan LANGSUNG & pasti (hitungan
# parameter tepat), sedangkan god_class hanya PROXY heuristik (S1448/S6539);
# maka aturan langsung yang lebih presisi diutamakan. god_class (struktur
# tingkat-kelas) di atas long_method (panjang method).
PRIORITY = ["long_parameter_list", "god_class", "long_method"]

GT_PATH = config.DATA_DIR / "dataset" / "ground_truth.csv"
OUT = config.RESULTS_DIR / "sonar" / "sonar_predictions.csv"


def get_token():
    return sys.argv[1] if len(sys.argv) > 1 else input("Tempel token SonarQube: ").strip()


def pull_issues(auth):
    issues, page = [], 1
    while True:
        r = requests.get(f"{BASE}/api/issues/search", params={
            "componentKeys": PROJECT, "rules": ",".join(RULES),
            "ps": 500, "p": page}, auth=auth)
        r.raise_for_status()
        data = r.json()
        issues += data.get("issues", [])
        total = data.get("paging", {}).get("total", data.get("total", 0))
        if page * 500 >= total or not data.get("issues"):
            break
        page += 1
    return issues


def sample_id_from_component(comp):
    # "code-smell-llm:data/sonar_scan/java/java_long_method_001.java" -> java_long_method_001
    return comp.split("/")[-1].rsplit(".", 1)[0]


def main():
    auth = (get_token(), "")
    issues = pull_issues(auth)
    print(f"Total issue (6 aturan kita) ditarik: {len(issues)}")

    fired = defaultdict(set)
    for it in issues:
        cls = RULE2CLASS.get(it.get("rule"))
        if cls:
            fired[sample_id_from_component(it["component"])].add(cls)

    if not GT_PATH.exists():
        print(f"ground_truth.csv tak ditemukan di {GT_PATH}"); return
    gt = pd.read_csv(GT_PATH)

    rows = []
    for _, g in gt.iterrows():
        sid = str(g["id"])
        classes = fired.get(sid, set())
        if not classes:
            pred = "non_smells"
        else:
            pred = next((c for c in PRIORITY if c in classes), sorted(classes)[0])
        rows.append({
            "id": sid, "language": g["language"], "true_label": g["label"],
            "sonar_pred": pred,
            "rules_fired": ";".join(sorted(classes)) if classes else "-",
        })
    pred = pd.DataFrame(rows)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pred.to_csv(OUT, index=False)

    acc = (pred["true_label"] == pred["sonar_pred"]).mean()
    conflicts = pred["rules_fired"].apply(lambda s: ";" in s).sum()
    print(f"\nDisimpan: {OUT}")
    print(f"Akurasi kasar (semua kelas): {acc:.3f}")
    print(f"Sampel dgn >1 aturan-kelas menyala (konflik prioritas): {conflicts}")

    labels = config.CLASSES
    ct = pd.crosstab(pred["true_label"], pred["sonar_pred"])
    ct = ct.reindex(index=labels, columns=labels, fill_value=0)
    print("\nMatriks kebingungan (baris=label asli, kolom=prediksi SonarQube):")
    print(ct.to_string())

    print("\nRecall per kelas (berapa % sampel tiap kelas terdeteksi benar):")
    for lab in labels:
        sub = pred[pred["true_label"] == lab]
        rec = (sub["sonar_pred"] == lab).mean() if len(sub) else 0
        print(f"  {lab:<22}: {rec:.3f}  (n={len(sub)})")


if __name__ == "__main__":
    main()
