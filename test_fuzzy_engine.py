import unittest

from fuzzy_engine import (
    BUILTIN_CASE_STUDIES,
    evaluate_set,
    normalize_custom_case,
    run_case_inference,
)


class TestEduFuzzyStudio(unittest.TestCase):
    def test_all_builtin_cases_have_no_dead_zones(self) -> None:
        for case in BUILTIN_CASE_STUDIES:
            for inp in case["inputs"]:
                steps = 150
                for i in range(steps + 1):
                    x = inp["min"] + ((inp["max"] - inp["min"]) * i) / steps
                    total_mu = sum(evaluate_set(x, s) for s in inp["sets"])
                    self.assertGreater(
                        total_mu,
                        0.0,
                        f"Dead zone pada {case['id']}.{inp['id']} di x={x:.3f}",
                    )

            out = case["output"]
            for i in range(101):
                z = out["min"] + ((out["max"] - out["min"]) * i) / 100
                total_mu = sum(evaluate_set(z, s) for s in out["sets"])
                self.assertGreater(total_mu, 0.0, f"Dead zone output pada {case['id']} di z={z}")

    def test_beasiswa_case_ideal_vs_weak(self) -> None:
        beasiswa = next(c for c in BUILTIN_CASE_STUDIES if c["id"] == "beasiswa")
        ideal = run_case_inference(beasiswa, {"ipk": 3.9, "penghasilan": 1.5, "prestasi": 92})
        weak = run_case_inference(beasiswa, {"ipk": 1.8, "penghasilan": 13.0, "prestasi": 20})
        self.assertGreaterEqual(ideal["centroid"], 88.0)
        self.assertEqual(ideal["decision"]["id"], "sangat_layak")
        self.assertLessEqual(weak["centroid"], 25.0)
        self.assertEqual(weak["decision"]["id"], "tidak_layak")

    def test_smart_ac_case_hot_crowded(self) -> None:
        ac = next(c for c in BUILTIN_CASE_STUDIES if c["id"] == "smart_ac")
        res = run_case_inference(ac, {"suhu": 35.0, "kelembapan": 85, "okupansi": 26})
        self.assertGreaterEqual(res["centroid"], 85.0)
        self.assertEqual(res["decision"]["id"], "turbo")

    def test_custom_case_builder_and_inference(self) -> None:
        custom = normalize_custom_case(
            {
                "name": "Penentuan Bonus Karyawan",
                "inputs": [
                    {"label": "Target Penjualan", "unit": "%", "min": 0, "max": 120, "direction": "positive", "set_labels": ["Kurang", "Cukup", "Melampaui"]},
                    {"label": "Absensi Terlambat", "unit": "kali", "min": 0, "max": 20, "direction": "inverse", "set_labels": ["Jarang", "Sedang", "Sering"]},
                ],
                "output": {
                    "label": "Persentase Bonus",
                    "unit": "%",
                    "min": 0,
                    "max": 100,
                    "set_labels": ["Tidak Ada", "Standar", "Tinggi", "Maksimal"],
                },
            }
        )
        self.assertEqual(len(custom["rules"]), 9)
        self.assertEqual(len(custom["output"]["sets"]), 4)
        res = run_case_inference(custom, {"target_penjualan": 110, "absensi_terlambat": 1})
        self.assertGreater(res["centroid"], 75.0)


if __name__ == "__main__":
    unittest.main()
