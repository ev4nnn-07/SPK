# EduFuzzy Studio — Multi-Studi Kasus & Pembuat Studi Kasus Fuzzy Logic (Python)

Aplikasi web interaktif berbasis **Python (Flask)** dengan metode **Fuzzy Logic Mamdani** yang mendukung **pemilihan berbagai studi kasus** sekaligus **pembuatan studi kasus sendiri** langsung dari browser.

---

## Fitur Utama

1. **4 Studi Kasus Bawaan Siap Pakai**:
   - 🎓 **Kelayakan Beasiswa Mahasiswa** (IPK, Penghasilan Orang Tua, Skor Prestasi)
   - ❄️ **Kontroler AC Cerdas / Smart HVAC** (Suhu, Kelembapan, Jumlah Penghuni)
   - 💼 **Kelayakan Kredit UMKM** (Omzet Bulanan, Riwayat Kredit, Rasio Cicilan)
   - 🧠 **Deteksi Risiko Burnout Kerja** (Jam Kerja, Tekanan Stres, Durasi Tidur)
2. **Pembuat Studi Kasus Sendiri (`+ Buat Studi Kasus Sendiri`)**:
   - Definisikan judul, ikon, 2–3 variabel input (rentang min–max, satuan, arah pengaruh, label himpunan), dan 1 variabel output (3–4 kategori keputusan).
   - Generate otomatis seluruh kombinasi aturan Mamdani (`9` atau `27` aturan) lalu edit konsekuennya sesuai kebutuhan.
   - Tersimpan otomatis ke `custom_cases.json` dan langsung aktif di dashboard.
3. **Visualisasi & Desain Interaktif**:
   - *Aurora Glass UI* dengan tombol ganti **Mode Gelap / Mode Terang**.
   - Gauge setengah lingkaran animasi untuk skor **Centroid (`Z*`)**.
   - Grafik SVG interaktif dengan *hover inspection* untuk kurva agregasi output & kurva fuzzifikasi input.
   - Tabel evaluasi aturan Mamdani (`MIN`), tabel peringkat data uji dinamis, serta ekspor CSV.

---

## Cara Menjalankan (Windows)

Buka **PowerShell** dan jalankan perintah berikut satu per satu:

```powershell
cd "C:\Users\ACER NITRO\.gemini\antigravity\scratch\fuzzy-beasiswa-python"
pip install -r requirements.txt
python app.py
```

Setelah muncul tulisan `Running on http://127.0.0.1:5000`, biarkan PowerShell tetap terbuka lalu buka browser dan kunjungi:

```text
http://127.0.0.1:5000
```

Untuk menjalankan unit test:

```powershell
python -m unittest test_fuzzy_engine.py -v
```
