# DESIGN.md: Q-Cafe Clean Transit Board

Dial: ENERGY 1 / RHYTHM 2 / MOTION 1

## Identitas Visual

Q-Cafe mengadopsi bahasa visual papan informasi keberangkatan stasiun (*Clean Transit Board*). Fokus utama antarmuka adalah keterbacaan angka waktu tunggu, jarak tempuh jalan kaki, dan kepadatan kasir dalam sekali lihat tanpa ornamen dekoratif.

Motif identitas yang diulang di seluruh layar adalah blok pembacaan angka tabular (`tabular-nums`) berbingkai tegas 1px dengan penanda status berbentuk persegi tajam (`2px` radius) dan label sumber data eksplisit (`SIMULASI`, `KAMERA`, `PENGELOLA`).

## Palet Warna & Kontras Terverifikasi (WCAG AA)

Palet dibatasi pada permukaan monokrom arang dan kertas bersih dengan satu warna aksen sinyal (amber stasiun) serta tiga warna status fungsional yang selalu dipasangkan dengan label teks.

### Mode Terang (Light)

| Peran | Hex | Pasangan Latar | Rasio Kontras |
| :--- | :--- | :--- | :--- |
| Latar halaman | `#F7F8F9` | - | - |
| Permukaan panel | `#FFFFFF` | - | - |
| Permukaan sekunder | `#EEF0F2` | - | - |
| Teks utama | `#111315` | `#FFFFFF` / `#F7F8F9` | `18.62:1` / `17.51:1` |
| Teks sekunder & label | `#495057` | `#FFFFFF` / `#EEF0F2` | `8.18:1` / `7.16:1` |
| Garis batas kontrol | `#5C646D` | `#F7F8F9` | `5.64:1` |
| Aksen utama (tombol & fokus) | `#A63A00` | Teks `#FFFFFF` / Panel `#FFFFFF` | `6.51:1` |
| Status Lancar | Teks `#0F5132`, Latar `#E6F4EA`, Batas `#198754` | Panel `#FFFFFF` | Teks `8.24:1`, Batas `4.53:1` |
| Status Sedang | Teks `#5C3700`, Latar `#FFF3CD`, Batas `#B45309` | Panel `#FFFFFF` | Teks `9.47:1`, Batas `5.02:1` |
| Status Padat | Teks `#842029`, Latar `#FCE8E6`, Batas `#C92A2A` | Panel `#FFFFFF` | Teks `8.03:1`, Batas `5.46:1` |

### Mode Gelap (Dark)

| Peran | Hex | Pasangan Latar | Rasio Kontras |
| :--- | :--- | :--- | :--- |
| Latar halaman | `#101214` | - | - |
| Permukaan panel | `#181B1F` | - | - |
| Permukaan sekunder | `#22262C` | - | - |
| Teks utama | `#F1F3F5` | `#101214` / `#181B1F` | `16.88:1` / `15.53:1` |
| Teks sekunder & label | `#ADB5BD` | `#101214` / `#181B1F` | `9.05:1` / `8.33:1` |
| Garis batas kontrol | `#868E96` | `#181B1F` | `5.20:1` |
| Aksen utama (tombol & fokus) | `#FB923C` | Teks `#101214` / Panel `#181B1F` | `8.29:1` / `7.63:1` |
| Status Lancar | Teks `#A7F3D0`, Latar `#063626`, Batas `#34D399` | Panel `#181B1F` | Teks `10.47:1`, Batas `8.99:1` |
| Status Sedang | Teks `#FDE68A`, Latar `#3B2506`, Batas `#F59E0B` | Panel `#181B1F` | Teks `11.60:1`, Batas `8.05:1` |
| Status Padat | Teks `#FECACA`, Latar `#451215`, Batas `#F87171` | Panel `#181B1F` | Teks `10.75:1`, Batas `6.25:1` |

## Tipografi, Sudut, dan Ritme Tata Letak

- **Tipografi badan**: Sans-serif sistem (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`) untuk keterbacaan label antarmuka pada berbagai ukuran layar tanpa beban unduh font eksternal.
- **Tipografi angka & kode waktu**: Monospace sistem dengan `font-variant-numeric: tabular-nums` khusus untuk kolom menit tunggu, jarak meter, jumlah orang, rasio kasir, dan stempel waktu agar sejajar vertikal di dalam tabel.
- **Skala sudut (`border-radius`)**: `6px` untuk panel utama, `4px` untuk tombol dan kontrol formulir, serta `2px` untuk lencana status agar bentuk komponen membedakan fungsi kontainer, kontrol klik, dan penanda status.
- **Skala jarak & responsivitas**: Tiga rentang tata letak (`<= 640px` satu kolom bertumpuk dengan kartu baris jadwal, `641px - 1024px` kisi dua kolom, `> 1024px` tata letak penuh) dengan tinggi bidang sentuh minimal `44px`.

## Alasan Keputusan Desain (R-31)

- **Warna**: Monokrom arang-kertas dipilih agar warna hanya muncul ketika membawa arti tindakan utama (amber) atau tingkat antrean (hijau/kuning-tua/merah).
- **Tata letak**: Komposisi bervariasi (`RHYTHM 2`) antara panel sorotan keputusan tercepat dan tabel papan jadwal penuh agar pengguna langsung melihat satu rekomendasi utama sebelum membandingkan seluruh gerai.
- **Tipografi**: Angka tabular dipakai pada metrik waktu dan jarak supaya perbandingan angka puluhan dan satuan sejajar lurus dari atas ke bawah.
- **Spasi**: Jarak antarseksi (`24px` desktop, `16px` seluler) dipisahkan oleh garis struktural tipis untuk mengelompokkan kontrol filter dari papan data tanpa bayangan mengambang.
- **Tabel vs Kartu**: Daftar lima gerai ditampilkan sebagai papan jadwal terstruktur (dan berubah menjadi kartu baris bertumpuk di layar sempit), bukan lima kartu seragam berdampingan yang terjepit pada layar tablet.
- **Tanpa Emoji & Ikon Dekoratif**: Seluruh emoji pada judul, tombol, dan status dihapus supaya sinyal status dibaca lewat teks tegas dan kontras bentuk yang konsisten bagi pembaca layar.
