"""
EduFuzzy Studio — Dynamic Mamdani Fuzzy Inference System (FIS) Engine
Mendukung banyak studi kasus bawaan (Beasiswa, Smart AC, Kredit UMKM, Risiko Burnout)
serta studi kasus kustom yang dibuat langsung oleh pengguna melalui antarmuka web.
"""

from __future__ import annotations

import json
import re
from itertools import product
from pathlib import Path
from typing import Any


def triangular(x: float, a: float, b: float, c: float) -> float:
    """Fungsi keanggotaan segitiga (Triangular)."""
    if x <= a or x >= c:
        return 0.0
    if x == b:
        return 1.0
    if x < b:
        return 1.0 if b == a else (x - a) / (b - a)
    return 1.0 if c == b else (c - x) / (c - b)


def trapezoidal(x: float, a: float, b: float, c: float, d: float) -> float:
    """Fungsi keanggotaan trapesium (Trapezoidal)."""
    if x < a or x > d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if a <= x < b:
        return 1.0 if b == a else (x - a) / (b - a)
    if c < x <= d:
        return 1.0 if d == c else (d - x) / (d - c)
    return 0.0


def evaluate_set(x: float, set_def: dict[str, Any]) -> float:
    """Menghitung derajat keanggotaan μ(x) untuk suatu himpunan fuzzy."""
    mf_type = set_def["type"]
    pts = set_def["points"]
    if mf_type == "triangular":
        return triangular(x, float(pts[0]), float(pts[1]), float(pts[2]))
    if mf_type == "trapezoidal":
        return trapezoidal(x, float(pts[0]), float(pts[1]), float(pts[2]), float(pts[3]))
    raise ValueError(f"Tipe fungsi keanggotaan tidak dikenal: {mf_type}")


def clamp(val: float, min_val: float, max_val: float) -> float:
    return min(max_val, max(min_val, val))


def slugify(text: str, fallback: str = "item") -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return slug or fallback


def generate_default_sets(min_val: float, max_val: float, labels: list[str] | None = None) -> list[dict[str, Any]]:
    """Membuat 2, 3, atau 4 himpunan fuzzy seimbang tanpa dead zone."""
    span = max_val - min_val
    if span <= 0:
        span = 1.0
    names = labels or ["Rendah", "Sedang", "Tinggi"]
    count = len(names)

    if count == 2:
        return [
            {
                "id": slugify(names[0], "rendah"),
                "label": names[0],
                "color": "#f43f5e",
                "type": "trapezoidal",
                "points": [round(min_val, 3), round(min_val, 3), round(min_val + 0.35 * span, 3), round(min_val + 0.65 * span, 3)],
            },
            {
                "id": slugify(names[1], "tinggi"),
                "label": names[1],
                "color": "#10b981",
                "type": "trapezoidal",
                "points": [round(min_val + 0.35 * span, 3), round(min_val + 0.65 * span, 3), round(max_val, 3), round(max_val, 3)],
            },
        ]

    if count >= 4:
        return [
            {
                "id": slugify(names[0], "kat_1"),
                "label": names[0],
                "color": "#f43f5e",
                "type": "trapezoidal",
                "points": [round(min_val, 3), round(min_val, 3), round(min_val + 0.20 * span, 3), round(min_val + 0.40 * span, 3)],
            },
            {
                "id": slugify(names[1], "kat_2"),
                "label": names[1],
                "color": "#f59e0b",
                "type": "triangular",
                "points": [round(min_val + 0.30 * span, 3), round(min_val + 0.50 * span, 3), round(min_val + 0.68 * span, 3)],
            },
            {
                "id": slugify(names[2], "kat_3"),
                "label": names[2],
                "color": "#3b82f6",
                "type": "triangular",
                "points": [round(min_val + 0.58 * span, 3), round(min_val + 0.75 * span, 3), round(min_val + 0.90 * span, 3)],
            },
            {
                "id": slugify(names[3], "kat_4"),
                "label": names[3],
                "color": "#10b981",
                "type": "trapezoidal",
                "points": [round(min_val + 0.80 * span, 3), round(min_val + 0.92 * span, 3), round(max_val, 3), round(max_val, 3)],
            },
        ]

    colors = ["#f43f5e", "#f59e0b", "#10b981"]
    return [
        {
            "id": slugify(names[0], "rendah"),
            "label": names[0],
            "color": colors[0],
            "type": "trapezoidal",
            "points": [
                round(min_val, 3),
                round(min_val, 3),
                round(min_val + 0.25 * span, 3),
                round(min_val + 0.45 * span, 3),
            ],
        },
        {
            "id": slugify(names[1], "sedang"),
            "label": names[1],
            "color": colors[1],
            "type": "triangular",
            "points": [
                round(min_val + 0.30 * span, 3),
                round(min_val + 0.50 * span, 3),
                round(min_val + 0.70 * span, 3),
            ],
        },
        {
            "id": slugify(names[2], "tinggi"),
            "label": names[2],
            "color": colors[2],
            "type": "trapezoidal",
            "points": [
                round(min_val + 0.55 * span, 3),
                round(min_val + 0.75 * span, 3),
                round(max_val, 3),
                round(max_val, 3),
            ],
        },
    ]


def _make_rule_list(inputs: list[dict[str, Any]], rules_tuples: list[tuple[tuple[str, ...], str]]) -> list[dict[str, Any]]:
    var_ids = [v["id"] for v in inputs]
    result = []
    for idx, (cond_vals, out_id) in enumerate(rules_tuples, start=1):
        result.append(
            {
                "id": f"R{idx}",
                "conditions": dict(zip(var_ids, cond_vals)),
                "output": out_id,
            }
        )
    return result


# ==============================================================================
# KOLEKSI STUDI KASUS BAWAAN (BUILT-IN CASE STUDIES)
# ==============================================================================

_BEASISWA_INPUTS = [
    {
        "id": "ipk",
        "label": "IPK Mahasiswa",
        "unit": "",
        "min": 0.0,
        "max": 4.0,
        "step": 0.01,
        "decimals": 2,
        "default": 3.35,
        "sets": [
            {"id": "rendah", "label": "Rendah", "color": "#f43f5e", "type": "trapezoidal", "points": [0.0, 0.0, 2.2, 2.8]},
            {"id": "sedang", "label": "Sedang", "color": "#f59e0b", "type": "triangular", "points": [2.4, 3.0, 3.5]},
            {"id": "tinggi", "label": "Tinggi", "color": "#10b981", "type": "trapezoidal", "points": [3.2, 3.6, 4.0, 4.0]},
        ],
    },
    {
        "id": "penghasilan",
        "label": "Penghasilan Orang Tua",
        "unit": "Jt/bln",
        "min": 0.0,
        "max": 15.0,
        "step": 0.1,
        "decimals": 1,
        "default": 4.0,
        "sets": [
            {"id": "kecil", "label": "Kecil", "color": "#10b981", "type": "trapezoidal", "points": [0.0, 0.0, 2.0, 4.5]},
            {"id": "sedang", "label": "Sedang", "color": "#f59e0b", "type": "triangular", "points": [3.0, 6.0, 9.5]},
            {"id": "besar", "label": "Besar", "color": "#f43f5e", "type": "trapezoidal", "points": [7.5, 10.5, 15.0, 15.0]},
        ],
    },
    {
        "id": "prestasi",
        "label": "Skor Prestasi & Keaktifan",
        "unit": "poin",
        "min": 0.0,
        "max": 100.0,
        "step": 1.0,
        "decimals": 0,
        "default": 72.0,
        "sets": [
            {"id": "kurang", "label": "Kurang", "color": "#f43f5e", "type": "trapezoidal", "points": [0.0, 0.0, 25.0, 50.0]},
            {"id": "cukup", "label": "Cukup", "color": "#f59e0b", "type": "triangular", "points": [35.0, 60.0, 80.0]},
            {"id": "unggul", "label": "Unggul", "color": "#10b981", "type": "trapezoidal", "points": [68.0, 85.0, 100.0, 100.0]},
        ],
    },
]

_SMART_AC_INPUTS = [
    {
        "id": "suhu",
        "label": "Suhu Ruangan",
        "unit": "°C",
        "min": 16.0,
        "max": 40.0,
        "step": 0.5,
        "decimals": 1,
        "default": 29.0,
        "sets": [
            {"id": "sejuk", "label": "Sejuk", "color": "#38bdf8", "type": "trapezoidal", "points": [16.0, 16.0, 21.0, 25.0]},
            {"id": "nyaman", "label": "Normal", "color": "#10b981", "type": "triangular", "points": [22.0, 26.5, 31.0]},
            {"id": "panas", "label": "Panas", "color": "#f43f5e", "type": "trapezoidal", "points": [28.0, 32.5, 40.0, 40.0]},
        ],
    },
    {
        "id": "kelembapan",
        "label": "Kelembapan Udara",
        "unit": "%",
        "min": 20.0,
        "max": 95.0,
        "step": 1.0,
        "decimals": 0,
        "default": 68.0,
        "sets": [
            {"id": "kering", "label": "Kering", "color": "#f59e0b", "type": "trapezoidal", "points": [20.0, 20.0, 35.0, 50.0]},
            {"id": "ideal", "label": "Ideal", "color": "#10b981", "type": "triangular", "points": [40.0, 58.0, 75.0]},
            {"id": "lembap", "label": "Lembap", "color": "#6366f1", "type": "trapezoidal", "points": [65.0, 80.0, 95.0, 95.0]},
        ],
    },
    {
        "id": "okupansi",
        "label": "Jumlah Penghuni",
        "unit": "orang",
        "min": 0.0,
        "max": 30.0,
        "step": 1.0,
        "decimals": 0,
        "default": 14.0,
        "sets": [
            {"id": "sepi", "label": "Sepi", "color": "#10b981", "type": "trapezoidal", "points": [0.0, 0.0, 4.0, 10.0]},
            {"id": "sedang", "label": "Sedang", "color": "#f59e0b", "type": "triangular", "points": [6.0, 14.0, 22.0]},
            {"id": "padat", "label": "Padat", "color": "#f43f5e", "type": "trapezoidal", "points": [18.0, 24.0, 30.0, 30.0]},
        ],
    },
]

_KREDIT_INPUTS = [
    {
        "id": "omzet",
        "label": "Omzet Usaha / Bulan",
        "unit": "Jt",
        "min": 0.0,
        "max": 100.0,
        "step": 1.0,
        "decimals": 0,
        "default": 42.0,
        "sets": [
            {"id": "kecil", "label": "Kecil", "color": "#f43f5e", "type": "trapezoidal", "points": [0.0, 0.0, 15.0, 30.0]},
            {"id": "menengah", "label": "Menengah", "color": "#f59e0b", "type": "triangular", "points": [20.0, 45.0, 70.0]},
            {"id": "tinggi", "label": "Tinggi", "color": "#10b981", "type": "trapezoidal", "points": [55.0, 75.0, 100.0, 100.0]},
        ],
    },
    {
        "id": "riwayat",
        "label": "Skor Riwayat Kredit",
        "unit": "poin",
        "min": 0.0,
        "max": 100.0,
        "step": 1.0,
        "decimals": 0,
        "default": 76.0,
        "sets": [
            {"id": "buruk", "label": "Buruk", "color": "#f43f5e", "type": "trapezoidal", "points": [0.0, 0.0, 35.0, 55.0]},
            {"id": "cukup", "label": "Cukup", "color": "#f59e0b", "type": "triangular", "points": [45.0, 65.0, 82.0]},
            {"id": "prima", "label": "Prima", "color": "#10b981", "type": "trapezoidal", "points": [72.0, 86.0, 100.0, 100.0]},
        ],
    },
    {
        "id": "rasio_utang",
        "label": "Rasio Cicilan vs Pendapatan",
        "unit": "%",
        "min": 0.0,
        "max": 80.0,
        "step": 1.0,
        "decimals": 0,
        "default": 28.0,
        "sets": [
            {"id": "aman", "label": "Aman", "color": "#10b981", "type": "trapezoidal", "points": [0.0, 0.0, 20.0, 35.0]},
            {"id": "moderat", "label": "Moderat", "color": "#f59e0b", "type": "triangular", "points": [25.0, 42.0, 58.0]},
            {"id": "berat", "label": "Berat", "color": "#f43f5e", "type": "trapezoidal", "points": [50.0, 64.0, 80.0, 80.0]},
        ],
    },
]

_BURNOUT_INPUTS = [
    {
        "id": "jam_kerja",
        "label": "Jam Kerja per Minggu",
        "unit": "jam",
        "min": 20.0,
        "max": 80.0,
        "step": 1.0,
        "decimals": 0,
        "default": 52.0,
        "sets": [
            {"id": "ringan", "label": "Ringan", "color": "#10b981", "type": "trapezoidal", "points": [20.0, 20.0, 35.0, 44.0]},
            {"id": "normal", "label": "Normal", "color": "#f59e0b", "type": "triangular", "points": [38.0, 48.0, 58.0]},
            {"id": "berlebih", "label": "Berlebih", "color": "#f43f5e", "type": "trapezoidal", "points": [52.0, 62.0, 80.0, 80.0]},
        ],
    },
    {
        "id": "stres",
        "label": "Tingkat Tekanan / Stres",
        "unit": "skor",
        "min": 0.0,
        "max": 100.0,
        "step": 1.0,
        "decimals": 0,
        "default": 62.0,
        "sets": [
            {"id": "rendah", "label": "Rendah", "color": "#10b981", "type": "trapezoidal", "points": [0.0, 0.0, 25.0, 45.0]},
            {"id": "sedang", "label": "Sedang", "color": "#f59e0b", "type": "triangular", "points": [35.0, 55.0, 75.0]},
            {"id": "tinggi", "label": "Tinggi", "color": "#f43f5e", "type": "trapezoidal", "points": [65.0, 82.0, 100.0, 100.0]},
        ],
    },
    {
        "id": "tidur",
        "label": "Rata-rata Jam Tidur",
        "unit": "jam/hr",
        "min": 3.0,
        "max": 10.0,
        "step": 0.5,
        "decimals": 1,
        "default": 6.0,
        "sets": [
            {"id": "kurang", "label": "Kurang", "color": "#f43f5e", "type": "trapezoidal", "points": [3.0, 3.0, 5.0, 6.2]},
            {"id": "cukup", "label": "Cukup", "color": "#f59e0b", "type": "triangular", "points": [5.5, 6.8, 8.0]},
            {"id": "optimal", "label": "Optimal", "color": "#10b981", "type": "trapezoidal", "points": [7.4, 8.3, 10.0, 10.0]},
        ],
    },
]

BUILTIN_CASE_STUDIES: list[dict[str, Any]] = [
    {
        "id": "beasiswa",
        "name": "Kelayakan Beasiswa Mahasiswa",
        "icon": "🎓",
        "category": "Pendidikan",
        "description": "Menentukan prioritas penerima beasiswa berdasarkan IPK, penghasilan orang tua, dan skor prestasi.",
        "is_custom": False,
        "entity_label": "Kandidat",
        "inputs": _BEASISWA_INPUTS,
        "output": {
            "id": "kelayakan",
            "label": "Skor Kelayakan Beasiswa",
            "unit": "poin",
            "min": 0.0,
            "max": 100.0,
            "sets": [
                {
                    "id": "tidak_layak",
                    "label": "Tidak Layak",
                    "color": "#f43f5e",
                    "type": "trapezoidal",
                    "points": [0.0, 0.0, 20.0, 40.0],
                    "description": "Belum memenuhi kriteria prioritas beasiswa berdasarkan aturan Mamdani saat ini.",
                },
                {
                    "id": "dipertimbangkan",
                    "label": "Dipertimbangkan",
                    "color": "#f59e0b",
                    "type": "triangular",
                    "points": [30.0, 50.0, 68.0],
                    "description": "Berada di area transisi; disarankan melalui wawancara atau verifikasi berkas tambahan.",
                },
                {
                    "id": "layak",
                    "label": "Layak",
                    "color": "#3b82f6",
                    "type": "triangular",
                    "points": [58.0, 75.0, 90.0],
                    "description": "Direkomendasikan menerima beasiswa sesuai kuota program yang tersedia.",
                },
                {
                    "id": "sangat_layak",
                    "label": "Sangat Layak",
                    "color": "#10b981",
                    "type": "trapezoidal",
                    "points": [80.0, 92.0, 100.0, 100.0],
                    "description": "Prioritas utama penerima beasiswa dengan kombinasi prestasi & kebutuhan ekonomi kuat.",
                },
            ],
        },
        "rules": _make_rule_list(
            _BEASISWA_INPUTS,
            [
                (("tinggi", "kecil", "unggul"), "sangat_layak"),
                (("tinggi", "kecil", "cukup"), "sangat_layak"),
                (("tinggi", "kecil", "kurang"), "layak"),
                (("tinggi", "sedang", "unggul"), "sangat_layak"),
                (("tinggi", "sedang", "cukup"), "layak"),
                (("tinggi", "sedang", "kurang"), "dipertimbangkan"),
                (("tinggi", "besar", "unggul"), "layak"),
                (("tinggi", "besar", "cukup"), "dipertimbangkan"),
                (("tinggi", "besar", "kurang"), "tidak_layak"),
                (("sedang", "kecil", "unggul"), "sangat_layak"),
                (("sedang", "kecil", "cukup"), "layak"),
                (("sedang", "kecil", "kurang"), "dipertimbangkan"),
                (("sedang", "sedang", "unggul"), "layak"),
                (("sedang", "sedang", "cukup"), "dipertimbangkan"),
                (("sedang", "sedang", "kurang"), "tidak_layak"),
                (("sedang", "besar", "unggul"), "dipertimbangkan"),
                (("sedang", "besar", "cukup"), "tidak_layak"),
                (("sedang", "besar", "kurang"), "tidak_layak"),
                (("rendah", "kecil", "unggul"), "dipertimbangkan"),
                (("rendah", "kecil", "cukup"), "dipertimbangkan"),
                (("rendah", "kecil", "kurang"), "tidak_layak"),
                (("rendah", "sedang", "unggul"), "dipertimbangkan"),
                (("rendah", "sedang", "cukup"), "tidak_layak"),
                (("rendah", "sedang", "kurang"), "tidak_layak"),
                (("rendah", "besar", "unggul"), "tidak_layak"),
                (("rendah", "besar", "cukup"), "tidak_layak"),
                (("rendah", "besar", "kurang"), "tidak_layak"),
            ],
        ),
        "presets": [
            {"name": "Berprestasi & Kurang Mampu", "values": {"ipk": 3.82, "penghasilan": 1.8, "prestasi": 88}},
            {"name": "Kasus Perbatasan (Ambigu)", "values": {"ipk": 3.35, "penghasilan": 4.0, "prestasi": 72}},
            {"name": "IPK Tinggi, Ekonomi Mapan", "values": {"ipk": 3.75, "penghasilan": 12.0, "prestasi": 65}},
            {"name": "Ekonomi Sulit, Prestasi Aktif", "values": {"ipk": 2.95, "penghasilan": 1.5, "prestasi": 84}},
        ],
    },
    {
        "id": "smart_ac",
        "name": "Kontroler AC Cerdas (Smart HVAC)",
        "icon": "❄️",
        "category": "IoT & Otomasi",
        "description": "Mengatur daya kompresor & kecepatan kipas AC secara otomatis berdasarkan suhu, kelembapan, dan okupansi.",
        "is_custom": False,
        "entity_label": "Ruangan",
        "inputs": _SMART_AC_INPUTS,
        "output": {
            "id": "daya_ac",
            "label": "Intensitas Daya & Kipas AC",
            "unit": "%",
            "min": 0.0,
            "max": 100.0,
            "sets": [
                {
                    "id": "hemat",
                    "label": "Mode Eco / Standby",
                    "color": "#10b981",
                    "type": "trapezoidal",
                    "points": [0.0, 0.0, 18.0, 35.0],
                    "description": "Ruangan sudah sejuk atau minim penghuni. Kipas bekerja pelan untuk menghemat listrik.",
                },
                {
                    "id": "sedang",
                    "label": "Pendinginan Normal",
                    "color": "#3b82f6",
                    "type": "triangular",
                    "points": [25.0, 50.0, 72.0],
                    "description": "Kapasitas pendinginan seimbang untuk menjaga kenyamanan termal ruangan.",
                },
                {
                    "id": "tinggi",
                    "label": "Pendinginan Cepat",
                    "color": "#f59e0b",
                    "type": "triangular",
                    "points": [60.0, 78.0, 92.0],
                    "description": "Beban panas mulai tinggi; daya kompresor dinaikkan untuk menstabilkan suhu.",
                },
                {
                    "id": "turbo",
                    "label": "Mode Turbo Maksimal",
                    "color": "#f43f5e",
                    "type": "trapezoidal",
                    "points": [82.0, 92.0, 100.0, 100.0],
                    "description": "Ruangan panas/lembap/padat. Kipas dan kompresor beroperasi penuh.",
                },
            ],
        },
        "rules": _make_rule_list(
            _SMART_AC_INPUTS,
            [
                (("sejuk", "kering", "sepi"), "hemat"),
                (("sejuk", "kering", "sedang"), "hemat"),
                (("sejuk", "kering", "padat"), "sedang"),
                (("sejuk", "ideal", "sepi"), "hemat"),
                (("sejuk", "ideal", "sedang"), "hemat"),
                (("sejuk", "ideal", "padat"), "sedang"),
                (("sejuk", "lembap", "sepi"), "hemat"),
                (("sejuk", "lembap", "sedang"), "sedang"),
                (("sejuk", "lembap", "padat"), "tinggi"),
                (("nyaman", "kering", "sepi"), "hemat"),
                (("nyaman", "kering", "sedang"), "sedang"),
                (("nyaman", "kering", "padat"), "tinggi"),
                (("nyaman", "ideal", "sepi"), "hemat"),
                (("nyaman", "ideal", "sedang"), "sedang"),
                (("nyaman", "ideal", "padat"), "tinggi"),
                (("nyaman", "lembap", "sepi"), "sedang"),
                (("nyaman", "lembap", "sedang"), "tinggi"),
                (("nyaman", "lembap", "padat"), "turbo"),
                (("panas", "kering", "sepi"), "sedang"),
                (("panas", "kering", "sedang"), "tinggi"),
                (("panas", "kering", "padat"), "turbo"),
                (("panas", "ideal", "sepi"), "tinggi"),
                (("panas", "ideal", "sedang"), "turbo"),
                (("panas", "ideal", "padat"), "turbo"),
                (("panas", "lembap", "sepi"), "tinggi"),
                (("panas", "lembap", "sedang"), "turbo"),
                (("panas", "lembap", "padat"), "turbo"),
            ],
        ),
        "presets": [
            {"name": "Ruang Rapat Penuh & Panas", "values": {"suhu": 34.0, "kelembapan": 82, "okupansi": 26}},
            {"name": "Ruang Kerja Sore Hari", "values": {"suhu": 27.5, "kelembapan": 60, "okupansi": 11}},
            {"name": "Malam Hari Sepi", "values": {"suhu": 21.0, "kelembapan": 52, "okupansi": 2}},
            {"name": "Cuaca Hujan Lembap", "values": {"suhu": 24.5, "kelembapan": 88, "okupansi": 15}},
        ],
    },
    {
        "id": "kredit_umkm",
        "name": "Kelayakan Kredit UMKM",
        "icon": "💼",
        "category": "Keuangan",
        "description": "Menilai kelayakan pembiayaan usaha mikro/kecil dari omzet bulanan, skor riwayat kredit, dan rasio utang.",
        "is_custom": False,
        "entity_label": "Pemohon",
        "inputs": _KREDIT_INPUTS,
        "output": {
            "id": "kelayakan_kredit",
            "label": "Skor Persetujuan Kredit",
            "unit": "poin",
            "min": 0.0,
            "max": 100.0,
            "sets": [
                {
                    "id": "ditolak",
                    "label": "Risiko Tinggi (Tolak)",
                    "color": "#f43f5e",
                    "type": "trapezoidal",
                    "points": [0.0, 0.0, 20.0, 40.0],
                    "description": "Profil risiko terlalu tinggi karena beban cicilan atau riwayat kredit kurang baik.",
                },
                {
                    "id": "tinjau",
                    "label": "Perlu Survei Lanjut",
                    "color": "#f59e0b",
                    "type": "triangular",
                    "points": [30.0, 50.0, 68.0],
                    "description": "Layak dipertimbangkan dengan jaminan tambahan atau penyesuaian plafon pinjaman.",
                },
                {
                    "id": "disetujui",
                    "label": "Disetujui Standar",
                    "color": "#3b82f6",
                    "type": "triangular",
                    "points": [58.0, 75.0, 90.0],
                    "description": "Arus kas dan riwayat kredit sehat; direkomendasikan disetujui sesuai pengajuan.",
                },
                {
                    "id": "prioritas",
                    "label": "Fast-Track Disetujui",
                    "color": "#10b981",
                    "type": "trapezoidal",
                    "points": [80.0, 92.0, 100.0, 100.0],
                    "description": "Profil kredit prima dengan omzet kuat dan rasio utang sangat aman.",
                },
            ],
        },
        "rules": _make_rule_list(
            _KREDIT_INPUTS,
            [
                (("tinggi", "prima", "aman"), "prioritas"),
                (("tinggi", "prima", "moderat"), "prioritas"),
                (("tinggi", "prima", "berat"), "disetujui"),
                (("tinggi", "cukup", "aman"), "prioritas"),
                (("tinggi", "cukup", "moderat"), "disetujui"),
                (("tinggi", "cukup", "berat"), "tinjau"),
                (("tinggi", "buruk", "aman"), "tinjau"),
                (("tinggi", "buruk", "moderat"), "ditolak"),
                (("tinggi", "buruk", "berat"), "ditolak"),
                (("menengah", "prima", "aman"), "prioritas"),
                (("menengah", "prima", "moderat"), "disetujui"),
                (("menengah", "prima", "berat"), "tinjau"),
                (("menengah", "cukup", "aman"), "disetujui"),
                (("menengah", "cukup", "moderat"), "tinjau"),
                (("menengah", "cukup", "berat"), "ditolak"),
                (("menengah", "buruk", "aman"), "tinjau"),
                (("menengah", "buruk", "moderat"), "ditolak"),
                (("menengah", "buruk", "berat"), "ditolak"),
                (("kecil", "prima", "aman"), "disetujui"),
                (("kecil", "prima", "moderat"), "tinjau"),
                (("kecil", "prima", "berat"), "ditolak"),
                (("kecil", "cukup", "aman"), "tinjau"),
                (("kecil", "cukup", "moderat"), "ditolak"),
                (("kecil", "cukup", "berat"), "ditolak"),
                (("kecil", "buruk", "aman"), "ditolak"),
                (("kecil", "buruk", "moderat"), "ditolak"),
                (("kecil", "buruk", "berat"), "ditolak"),
            ],
        ),
        "presets": [
            {"name": "UMKM Kuliner Berkembang", "values": {"omzet": 68, "riwayat": 88, "rasio_utang": 18}},
            {"name": "Usaha Rintisan Baru", "values": {"omzet": 24, "riwayat": 72, "rasio_utang": 32}},
            {"name": "Beban Cicilan Tinggi", "values": {"omzet": 50, "riwayat": 60, "rasio_utang": 65}},
            {"name": "Usaha Mikro Sehat", "values": {"omzet": 18, "riwayat": 91, "rasio_utang": 14}},
        ],
    },
    {
        "id": "risiko_burnout",
        "name": "Deteksi Risiko Burnout Kerja",
        "icon": "🧠",
        "category": "Kesehatan & HR",
        "description": "Mengevaluasi tingkat kelelahan kerja dari total jam kerja mingguan, tekanan stres, dan durasi tidur.",
        "is_custom": False,
        "entity_label": "Karyawan",
        "inputs": _BURNOUT_INPUTS,
        "output": {
            "id": "tingkat_risiko",
            "label": "Indeks Risiko Burnout",
            "unit": "%",
            "min": 0.0,
            "max": 100.0,
            "sets": [
                {
                    "id": "sehat",
                    "label": "Seimbang (Aman)",
                    "color": "#10b981",
                    "type": "trapezoidal",
                    "points": [0.0, 0.0, 20.0, 38.0],
                    "description": "Keseimbangan kerja dan istirahat terjaga dengan baik.",
                },
                {
                    "id": "waspada",
                    "label": "Kelelahan Ringan",
                    "color": "#3b82f6",
                    "type": "triangular",
                    "points": [28.0, 48.0, 66.0],
                    "description": "Mulai terlihat tanda kelelahan; perlu jeda istirahat atau penataan jadwal.",
                },
                {
                    "id": "tinggi",
                    "label": "Risiko Tinggi",
                    "color": "#f59e0b",
                    "type": "triangular",
                    "points": [56.0, 74.0, 88.0],
                    "description": "Beban kerja dan stres berlebih; kurangi lembur dan perbaiki kualitas tidur.",
                },
                {
                    "id": "kritis",
                    "label": "Burnout Kritis",
                    "color": "#f43f5e",
                    "type": "trapezoidal",
                    "points": [80.0, 90.0, 100.0, 100.0],
                    "description": "Sangat berisiko mengalami burnout berat; dibutuhkan cuti pemulihan & redistribusi tugas.",
                },
            ],
        },
        "rules": _make_rule_list(
            _BURNOUT_INPUTS,
            [
                (("ringan", "rendah", "optimal"), "sehat"),
                (("ringan", "rendah", "cukup"), "sehat"),
                (("ringan", "rendah", "kurang"), "waspada"),
                (("ringan", "sedang", "optimal"), "sehat"),
                (("ringan", "sedang", "cukup"), "waspada"),
                (("ringan", "sedang", "kurang"), "tinggi"),
                (("ringan", "tinggi", "optimal"), "waspada"),
                (("ringan", "tinggi", "cukup"), "tinggi"),
                (("ringan", "tinggi", "kurang"), "kritis"),
                (("normal", "rendah", "optimal"), "sehat"),
                (("normal", "rendah", "cukup"), "waspada"),
                (("normal", "rendah", "kurang"), "tinggi"),
                (("normal", "sedang", "optimal"), "waspada"),
                (("normal", "sedang", "cukup"), "waspada"),
                (("normal", "sedang", "kurang"), "tinggi"),
                (("normal", "tinggi", "optimal"), "tinggi"),
                (("normal", "tinggi", "cukup"), "tinggi"),
                (("normal", "tinggi", "kurang"), "kritis"),
                (("berlebih", "rendah", "optimal"), "waspada"),
                (("berlebih", "rendah", "cukup"), "tinggi"),
                (("berlebih", "rendah", "kurang"), "kritis"),
                (("berlebih", "sedang", "optimal"), "tinggi"),
                (("berlebih", "sedang", "cukup"), "tinggi"),
                (("berlebih", "sedang", "kurang"), "kritis"),
                (("berlebih", "tinggi", "optimal"), "tinggi"),
                (("berlebih", "tinggi", "cukup"), "kritis"),
                (("berlebih", "tinggi", "kurang"), "kritis"),
            ],
        ),
        "presets": [
            {"name": "Lembur Berat & Kurang Tidur", "values": {"jam_kerja": 68, "stres": 85, "tidur": 4.5}},
            {"name": "Jadwal Padat Terkendali", "values": {"jam_kerja": 48, "stres": 52, "tidur": 7.0}},
            {"name": "Work-Life Balance Ideal", "values": {"jam_kerja": 38, "stres": 22, "tidur": 8.0}},
            {"name": "Jam Normal Tapi Stres Tinggi", "values": {"jam_kerja": 42, "stres": 80, "tidur": 5.5}},
        ],
    },
]

CUSTOM_CASES_FILE = Path(__file__).resolve().parent / "custom_cases.json"


def load_custom_cases() -> list[dict[str, Any]]:
    if not CUSTOM_CASES_FILE.is_file():
        return []
    try:
        data = json.loads(CUSTOM_CASES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_custom_cases(cases: list[dict[str, Any]]) -> None:
    CUSTOM_CASES_FILE.write_text(
        json.dumps(cases, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def get_all_case_studies() -> list[dict[str, Any]]:
    return [*BUILTIN_CASE_STUDIES, *load_custom_cases()]


def get_case_study(case_id: str) -> dict[str, Any] | None:
    for case in get_all_case_studies():
        if case["id"] == case_id:
            return case
    return None


def normalize_custom_case(payload: dict[str, Any]) -> dict[str, Any]:
    """Memvalidasi & menormalkan payload studi kasus buatan pengguna."""
    name = str(payload.get("name", "")).strip()
    if not name:
        raise ValueError("Nama studi kasus wajib diisi.")

    raw_inputs = payload.get("inputs", [])
    if not isinstance(raw_inputs, list) or not (2 <= len(raw_inputs) <= 3):
        raise ValueError("Studi kasus kustom harus memiliki 2 atau 3 variabel input.")

    inputs: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for idx, inp in enumerate(raw_inputs, start=1):
        label = str(inp.get("label", f"Variabel {idx}")).strip() or f"Variabel {idx}"
        var_id = slugify(str(inp.get("id") or label), f"var_{idx}")
        if var_id in used_ids:
            var_id = f"{var_id}_{idx}"
        used_ids.add(var_id)

        min_v = float(inp.get("min", 0))
        max_v = float(inp.get("max", 100))
        if max_v <= min_v:
            raise ValueError(f"Nilai maksimum '{label}' harus lebih besar dari nilai minimum.")

        span = max_v - min_v
        step = float(inp.get("step", round(span / 100, 3) or 1))
        if step <= 0:
            step = 1.0
        decimals = int(inp.get("decimals", 2 if step < 1 else 0))
        default_v = clamp(float(inp.get("default", (min_v + max_v) / 2)), min_v, max_v)

        raw_sets = inp.get("sets")
        if isinstance(raw_sets, list) and len(raw_sets) == 3:
            sets = []
            for s_idx, s in enumerate(raw_sets):
                s_label = str(s.get("label", f"Set {s_idx + 1}")).strip() or f"Set {s_idx + 1}"
                s_id = slugify(str(s.get("id") or s_label), f"set_{s_idx + 1}")
                s_type = s.get("type", "triangular")
                pts = [float(p) for p in s.get("points", [])]
                sets.append(
                    {
                        "id": s_id,
                        "label": s_label,
                        "color": s.get("color", ["#f43f5e", "#f59e0b", "#10b981"][s_idx]),
                        "type": s_type,
                        "points": pts,
                    }
                )
        else:
            labels = inp.get("set_labels") or ["Rendah", "Sedang", "Tinggi"]
            sets = generate_default_sets(min_v, max_v, [str(x) for x in labels[:3]])

        inputs.append(
            {
                "id": var_id,
                "label": label,
                "unit": str(inp.get("unit", "")).strip(),
                "min": min_v,
                "max": max_v,
                "step": step,
                "decimals": decimals,
                "default": default_v,
                "direction": str(inp.get("direction", "positive")),
                "sets": sets,
            }
        )

    raw_output = payload.get("output", {})
    out_label = str(raw_output.get("label", "Skor Keputusan")).strip() or "Skor Keputusan"
    out_min = float(raw_output.get("min", 0))
    out_max = float(raw_output.get("max", 100))
    if out_max <= out_min:
        raise ValueError("Nilai maksimum output harus lebih besar dari nilai minimum.")

    raw_out_sets = raw_output.get("sets")
    if isinstance(raw_out_sets, list) and len(raw_out_sets) >= 2:
        out_sets = []
        default_colors = ["#f43f5e", "#f59e0b", "#3b82f6", "#10b981"]
        for idx, s in enumerate(raw_out_sets):
            s_label = str(s.get("label", f"Kategori {idx + 1}")).strip() or f"Kategori {idx + 1}"
            s_id = slugify(str(s.get("id") or s_label), f"out_{idx + 1}")
            out_sets.append(
                {
                    "id": s_id,
                    "label": s_label,
                    "color": s.get("color", default_colors[idx % len(default_colors)]),
                    "type": s.get("type", "triangular"),
                    "points": [float(p) for p in s.get("points", [])],
                    "description": str(s.get("description", f"Kategori keputusan: {s_label}.")),
                }
            )
    else:
        out_labels = raw_output.get("set_labels") or ["Rendah", "Cukup", "Tinggi"]
        out_sets = generate_default_sets(out_min, out_max, [str(x) for x in out_labels[:4]])
        for s in out_sets:
            s["description"] = f"Hasil evaluasi masuk ke kategori {s['label']}."

    output_def = {
        "id": slugify(str(raw_output.get("id") or out_label), "output"),
        "label": out_label,
        "unit": str(raw_output.get("unit", "poin")).strip(),
        "min": out_min,
        "max": out_max,
        "sets": out_sets,
    }

    # Validasi atau generate aturan otomatis jika belum disediakan
    valid_out_ids = {s["id"] for s in out_sets}
    raw_rules = payload.get("rules")
    if isinstance(raw_rules, list) and len(raw_rules) > 0:
        rules = []
        for idx, r in enumerate(raw_rules, start=1):
            conds = r.get("conditions", {})
            out_id = r.get("output")
            if out_id not in valid_out_ids:
                out_id = out_sets[0]["id"]
            rules.append(
                {
                    "id": str(r.get("id") or f"R{idx}"),
                    "conditions": {str(k): str(v) for k, v in conds.items()},
                    "output": out_id,
                }
            )
    else:
        rules = generate_auto_rules(inputs, out_sets)

    case_id = slugify(str(payload.get("id") or name), "custom_case")
    builtin_ids = {c["id"] for c in BUILTIN_CASE_STUDIES}
    if case_id in builtin_ids:
        case_id = f"custom_{case_id}"

    default_vals = {inp["id"]: inp["default"] for inp in inputs}
    low_vals = {
        inp["id"]: round(inp["min"] + 0.2 * (inp["max"] - inp["min"]), inp["decimals"])
        for inp in inputs
    }
    high_vals = {
        inp["id"]: round(inp["min"] + 0.85 * (inp["max"] - inp["min"]), inp["decimals"])
        for inp in inputs
    }

    return {
        "id": case_id,
        "name": name,
        "icon": str(payload.get("icon", "✨")).strip() or "✨",
        "category": str(payload.get("category", "Studi Kasus Kustom")).strip() or "Studi Kasus Kustom",
        "description": str(payload.get("description", "Studi kasus Fuzzy Logic Mamdani buatan pengguna.")).strip(),
        "is_custom": True,
        "entity_label": str(payload.get("entity_label", "Sampel")).strip() or "Sampel",
        "inputs": inputs,
        "output": output_def,
        "rules": rules,
        "presets": [
            {"name": "Kondisi Minimum", "values": low_vals},
            {"name": "Kondisi Tengah", "values": default_vals},
            {"name": "Kondisi Maksimum", "values": high_vals},
        ],
    }


def generate_auto_rules(inputs: list[dict[str, Any]], out_sets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Men-generate aturan Mamdani lengkap berdasarkan posisi himpunan (Rendah->Sedang->Tinggi)."""
    combos = list(product(*[[(inp["id"], s_idx, s["id"]) for s_idx, s in enumerate(inp["sets"])] for inp in inputs]))
    rules = []
    max_score = 2 * len(inputs)
    for idx, combo in enumerate(combos, start=1):
        conditions = {}
        total_score = 0
        for var_id, s_idx, set_id in combo:
            conditions[var_id] = set_id
            inp_def = next(v for v in inputs if v["id"] == var_id)
            direction = inp_def.get("direction", "positive")
            total_score += (2 - s_idx) if direction == "inverse" else s_idx

        ratio = total_score / max_score if max_score > 0 else 0.0
        out_idx = min(len(out_sets) - 1, round(ratio * (len(out_sets) - 1)))
        rules.append(
            {
                "id": f"R{idx}",
                "conditions": conditions,
                "output": out_sets[out_idx]["id"],
            }
        )
    return rules


def run_case_inference(
    case_study: dict[str, Any],
    input_values: dict[str, Any],
    sample_count: int = 400,
) -> dict[str, Any]:
    """Menjalankan pipeline Mamdani lengkap untuk studi kasus apa pun (bawaan maupun kustom)."""
    inputs_def = case_study["inputs"]
    output_def = case_study["output"]
    rules_def = case_study["rules"]

    # 1. Fuzzifikasi
    safe_inputs: dict[str, float] = {}
    memberships: dict[str, dict[str, float]] = {}

    for var_def in inputs_def:
        var_id = var_def["id"]
        raw_val = input_values.get(var_id, var_def.get("default", var_def["min"]))
        val = clamp(float(raw_val), float(var_def["min"]), float(var_def["max"]))
        safe_inputs[var_id] = val
        memberships[var_id] = {
            s["id"]: round(evaluate_set(val, s), 6)
            for s in var_def["sets"]
        }

    # 2. Evaluasi Aturan (MIN)
    evaluated_rules: list[dict[str, Any]] = []
    for rule in rules_def:
        conds = rule["conditions"]
        cond_mus: dict[str, float] = {}
        for var_id, set_id in conds.items():
            cond_mus[var_id] = memberships.get(var_id, {}).get(set_id, 0.0)
        alpha = min(cond_mus.values()) if cond_mus else 0.0
        evaluated_rules.append(
            {
                "id": rule["id"],
                "conditions": conds,
                "condition_mus": cond_mus,
                "output": rule["output"],
                "alpha": round(alpha, 6),
                "active": alpha > 0.0,
            }
        )

    active_rules = sorted(
        (r for r in evaluated_rules if r["active"]),
        key=lambda r: r["alpha"],
        reverse=True,
    )

    # 3. Agregasi MAX & 4. Defuzzifikasi Centroid + MOM
    z_min = float(output_def["min"])
    z_max = float(output_def["max"])
    out_sets = output_def["sets"]
    step = (z_max - z_min) / sample_count

    max_alpha_by_output: dict[str, float] = {s["id"]: 0.0 for s in out_sets}
    for r in evaluated_rules:
        out_id = r["output"]
        if out_id in max_alpha_by_output and r["alpha"] > max_alpha_by_output[out_id]:
            max_alpha_by_output[out_id] = r["alpha"]

    curve: list[dict[str, float]] = []
    numerator = 0.0
    denominator = 0.0
    max_mu = 0.0
    max_points: list[float] = []

    for i in range(sample_count + 1):
        z = z_min + i * step
        agg_mu = 0.0
        for s in out_sets:
            alpha = max_alpha_by_output[s["id"]]
            if alpha > 0.0:
                clipped = min(alpha, evaluate_set(z, s))
                if clipped > agg_mu:
                    agg_mu = clipped

        curve.append({"z": round(z, 3), "mu": round(agg_mu, 5)})

        weight = 0.5 if (i == 0 or i == sample_count) else 1.0
        numerator += z * agg_mu * weight
        denominator += agg_mu * weight

        if agg_mu > max_mu + 1e-9:
            max_mu = agg_mu
            max_points = [z]
        elif agg_mu > 0.0 and abs(agg_mu - max_mu) <= 1e-9:
            max_points.append(z)

    centroid = (numerator / denominator) if denominator > 0.0 else (z_min + z_max) / 2.0
    mom = (sum(max_points) / len(max_points)) if max_points else centroid

    output_memberships: dict[str, float] = {}
    best_set = out_sets[0]
    best_mu = -1.0
    for s in out_sets:
        mu = evaluate_set(centroid, s)
        output_memberships[s["id"]] = round(mu, 6)
        if mu > best_mu:
            best_mu = mu
            best_set = s

    return {
        "case_id": case_study["id"],
        "inputs": safe_inputs,
        "memberships": memberships,
        "rules": evaluated_rules,
        "active_rules": active_rules,
        "centroid": round(centroid, 2),
        "mom": round(mom, 2),
        "numerator": round(numerator * step, 4),
        "denominator": round(denominator * step, 4),
        "max_alpha_by_output": max_alpha_by_output,
        "output_memberships": output_memberships,
        "decision": {
            "id": best_set["id"],
            "label": best_set["label"],
            "color": best_set["color"],
            "description": best_set.get("description", f"Kategori hasil: {best_set['label']}"),
        },
        "curve": curve,
    }
