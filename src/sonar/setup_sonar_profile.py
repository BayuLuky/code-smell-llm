# =====================================================================
# src/sonar/setup_sonar_profile.py  —  QUALITY PROFILE KHUSUS (via API)
# ---------------------------------------------------------------------
# Membuat Quality Profile "CodeSmellLM" untuk Java & Python yang HANYA
# berisi aturan yang relevan dengan keenam kelas kita, lalu menugaskannya
# ke proyek. Dengan begitu pindai berikutnya hanya menyalakan aturan yang
# kita petakan -> prediksi bersih, tanpa kebisingan aturan umum.
#
# Pemetaan (Tabel 3.6):
#   long_method          -> S138  (ambang diselaraskan ke 50 baris)
#   long_parameter_list  -> S107  (ambang 7 parameter = bawaan = definisi kita)
#   god_class            -> S1448 (terlalu banyak method) + S6539 (Monster Class)
#   data_class           -> tidak ada aturan SonarQube
#   feature_envy         -> tidak ada aturan SonarQube
#
# Menemukan sendiri nama parameter ambang tiap aturan, dan melewati
# aturan yang tidak tersedia di instance (mis. padanan Python tertentu).
#
# Jalankan dari folder utama proyek (server SonarQube harus hidup):
#     python src\sonar\setup_sonar_profile.py TOKEN_ANDA
# =====================================================================

import sys
import requests

BASE = "http://localhost:9000"
PROJECT = "code-smell-llm"
PROFILE_NAME = "CodeSmellLM"

# (rule_key, ambang)  ambang None = pakai bawaan SonarQube (untuk proxy God Class)
# Kunci kamus = kunci BAHASA SonarQube ('java', 'py'). Kode aturan tetap
# berawalan 'java:' / 'python:'.
TARGETS = {
    "java": [("java:S138", 50), ("java:S107", 7),
             ("java:S1448", None), ("java:S6539", None)],
    "py": [("python:S138", 50), ("python:S107", 7),
           ("python:S1448", None)],
}


def get_token():
    if len(sys.argv) > 1:
        return sys.argv[1]
    return input("Tempel token SonarQube Anda: ").strip()


def main():
    AUTH = (get_token(), "")

    # cek koneksi
    try:
        ping = requests.get(f"{BASE}/api/system/status", timeout=10)
        if ping.status_code != 200:
            print(f"Server membalas {ping.status_code}. Pastikan SonarQube hidup di {BASE}.")
            return
    except Exception as e:
        print(f"Tidak bisa menghubungi {BASE}: {e}\nPastikan StartSonar.bat masih jalan.")
        return

    def rule_info(rule):
        r = requests.get(f"{BASE}/api/rules/show", params={"key": rule}, auth=AUTH)
        if r.status_code != 200:
            return None
        return r.json().get("rule")

    def get_or_create_profile(lang):
        r = requests.get(f"{BASE}/api/qualityprofiles/search",
                         params={"language": lang}, auth=AUTH)
        for p in r.json().get("profiles", []):
            if p["name"] == PROFILE_NAME:
                return p["key"]
        r = requests.post(f"{BASE}/api/qualityprofiles/create",
                          data={"name": PROFILE_NAME, "language": lang}, auth=AUTH)
        if r.status_code not in (200, 201):
            r2 = requests.get(f"{BASE}/api/qualityprofiles/search",
                              params={"language": lang}, auth=AUTH)
            for p in r2.json().get("profiles", []):
                if p["name"] == PROFILE_NAME:
                    return p["key"]
            raise RuntimeError(f"create gagal ({r.status_code}): {r.text[:200]}")
        return r.json()["profile"]["key"]

    def activate(profile_key, rule, threshold):
        info = rule_info(rule)
        if info is None:
            return "tidak ada"
        data = {"key": profile_key, "rule": rule}
        if threshold is not None:
            params = info.get("params", [])
            if params:
                pkey = params[0]["key"]            # parameter ambang (numerik)
                data["params"] = f"{pkey}={threshold}"
        r = requests.post(f"{BASE}/api/qualityprofiles/activate_rule",
                          data=data, auth=AUTH)
        if r.status_code in (200, 204):
            return f"aktif (ambang={threshold})" if threshold is not None else "aktif (bawaan)"
        return f"GAGAL {r.status_code}: {r.text[:80]}"

    def assign(lang):
        r = requests.post(f"{BASE}/api/qualityprofiles/add_project",
                          data={"project": PROJECT, "qualityProfile": PROFILE_NAME,
                                "language": lang}, auth=AUTH)
        return r.status_code in (200, 204), r.text[:80]

    for lang, rules in TARGETS.items():
        print(f"\n=== Profil {lang.upper()} ===")
        key = get_or_create_profile(lang)
        for rule, thr in rules:
            print(f"  {rule:<14} -> {activate(key, rule, thr)}")
        ok, msg = assign(lang)
        print(f"  tugaskan ke proyek '{PROJECT}': {'OK' if ok else 'GAGAL ' + msg}")

    print("\nSelesai. Langkah berikutnya: PINDAI ULANG agar profil baru dipakai:")
    print('  C:\\sonar-scanner\\bin\\sonar-scanner.bat -D"sonar.token=TOKEN_ANDA"')


if __name__ == "__main__":
    main()
