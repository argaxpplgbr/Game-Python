# Python Game Collection

Project ini memiliki dashboard untuk memilih dua game berbasis Pygame:

1. **Tic Tac Toe AI** — Easy, Medium (Q-Learning), dan Hard (Minimax).
2. **SPBU Tycoon** — prototype simulasi pengelolaan SPBU dengan tampilan isometric 2D.

## Menjalankan

```bash
python -m pip install -r requirements.txt
python launcher.py
```

Dashboard menampilkan thumbnail kedua game. Klik kartu untuk menjalankan game yang dipilih.

Game juga bisa dijalankan langsung:

```bash
python play_gui.py
python spbu_game.py
```

Mode terminal Tic Tac Toe tetap tersedia melalui `python play.py`.

## SPBU Tycoon — fitur

- Scene isometric dengan siang-malam (lampu menyala), hujan, gedung kota, pohon, dan papan harga di tepi jalan.
- Tiap pompa punya antrean sendiri (maks. 3 kendaraan). Pelanggan memilih antrean terpendek.
- Kendaraan (motor, mobil, bus, truk) punya waktu isi sesuai jumlah liter dan kesabaran berbeda. Yang bosan menunggu pergi dengan marah.
- Harga terlalu tinggi mengurangi jumlah pelanggan yang mau mampir; stok habis atau antrean penuh menurunkan reputasi.
- Reputasi (bintang) dan jam sibuk (pagi dan sore) memengaruhi lalu lintas.
- Kejadian acak: Hujan Deras, Libur Panjang, Festival Kota, dan Harga Kulakan Naik.
- Event muncul sebagai notifikasi besar (judul, dampak, dan saran). Kadang ada kecelakaan: mobil menabrak pompa, SPBU berhenti total sampai pemain menelepon bantuan (`C` atau tombol), lalu derek datang dan pompa diperbaiki.
- Kendaraan bergerak dengan percepatan, mengerem sebelum tikungan/antrean, dan menjaga jarak. Truk bergaya Indonesia: kabin berwarna, bak kayu, muatan terpal.
- Investasi yang benar-benar berfungsi: tambah pompa (maks. 6), upgrade tangki, dan auto-restock.
- Laporan akhir hari, grafik pendapatan per jam, target saldo, dan layar bangkrut.
- Simulasi dipisah dari tampilan: `spbu_core.py` (tanpa Pygame, sudah diuji) dan `spbu_game.py` (render + input).

Kontrol SPBU:
- `SPACE`: jeda / lanjut. `1`, `2`, `4`: kecepatan.
- `↑` `↓` / `TAB`: pilih BBM. `+` / `-`: ubah harga (atau klik tombol di kartu BBM).
- `B`: beli stok. `T`: upgrade tangki. `P` (atau `K`): tambah pompa. `A`: auto-restock.
- `R`: mulai ulang saat bangkrut. `ESC`: keluar.
- Semua aksi juga bisa diklik di panel kanan.

## Tic Tac Toe (GUI)

Animasi coretan X/O, garis kemenangan, partikel, efek guncang saat kalah, streak menang, preview tanda saat hover, dan kontrol keyboard (`1-9`, `R`, `ESC`).

## Tic Tac Toe

Fitur dan training Tic Tac Toe yang sudah ada tetap dipertahankan. Jalankan `python train.py` untuk melatih Q-Table Tic Tac Toe.
