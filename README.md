# Mini Hackathon Automation Testing

Bot untuk [The Automation Challenge V2.0](https://www.theautomationchallenge.com/) dan [OCR Challenge](https://rpachallengeocr.azurewebsites.net/). Python mengatur alur kerja, Selenium menjalankan Chrome, dan Windows OCR membaca tulisan pada gambar.

## Demo di Windows

Pilih **Code → Download ZIP**, lalu ekstrak seluruh isinya. Jika menggunakan Git, jalankan `git clone https://github.com/mintlip/automation-testing-challenge.git` dan buka folder `automation-testing-challenge`.

Gunakan Chrome, Python 3.10 atau lebih baru, dan Windows 10/11 dengan pengenalan teks bahasa Inggris. Pastikan perintah `python` tersedia. Klik dua kali salah satu file berikut.

| File | Fungsi |
| --- | --- |
| `01-OCR.cmd` | Menjalankan OCR sekali dan membuka hasilnya. |
| `02-Form.cmd` | Mengisi form dengan progres per baris di terminal. |
| `03-OCR-2x.cmd` | Menjalankan OCR dua kali dan mencetak waktu terbaik. |
| `04-Uji-Cepat.cmd` | Menjalankan OCR dua kali, lalu form sekali dalam mode cepat. |
| `05-Form-Cepat.cmd` | Menjalankan form sekali dalam mode cepat tanpa menjalankan OCR. |

Launcher memeriksa Selenium dan Pillow. Jika belum tersedia, launcher menjalankan pip dengan daftar di `requirements.txt`. Siapkan koneksi internet. Selenium Manager dapat mengunduh ChromeDriver saat pertama dipakai.

Untuk demo kedua situs, pilih **04-Uji-Cepat.cmd**. Sebelum mulai, tutup jendela bot sebelumnya dengan menekan Enter di terminalnya. Chrome pribadi boleh tetap terbuka. Browser OCR akan tertutup sendiri sesudah screenshot tersimpan. Saat form terbuka, login atau daftar di situs bila diperlukan. Bot menangani kotak latihan yang muncul di tengah ronde V2. Jika muncul verifikasi eksternal, selesaikan di browser. Biarkan tab bot aktif dan jangan klik Submit sendiri.

Setiap percobaan punya folder baru di `hasil`. Buka `hasil.txt` dan screenshot dari folder yang sama. Untuk form, `Form-Hasil.png` menyimpan tampilan lengkap dan `Form-Skor.png` menyimpan bagian skor jika terlihat. Untuk OCR, gunakan `OCR-Lulus.png` yang memuat konfirmasi dari situs. Gunakan waktu pada situs sebagai hasil resmi. Kecepatan dapat berubah tergantung koneksi dan kondisi browser.

## Cara kerja form

1. `form_challenge.py` mengunduh spreadsheet sebelum menekan Start. `excel_data.py` membuka isi XML di dalam XLSX dan menghubungkan tujuh header dengan nama kolom form. Nilai dibaca sebagai teks sehingga `n/a`, tanda dolar, dan nol di belakang desimal tetap utuh.
2. `fields.js` mencari tujuh input yang terlihat berdasarkan label dan awalan ID. Contohnya, `employer_identification_number` dipasangkan dengan `EIN`. Jika posisi kolom berpindah, pasangannya tetap sama.
3. Bot mengisi nilai, mengirim peristiwa `input` dan `change` agar situs mencatatnya, lalu memeriksa ulang tujuh nilai sebelum Submit. Sebelum baris berikutnya, bot menunggu form kosong.
4. Mode biasa mengulang proses dari Python. Mode cepat menjalankan pengulangan yang sama di tab Chrome melalui `fast_rows.js` sehingga komunikasi bolak-balik ke Selenium lebih sedikit. Keduanya memproses 50 × 7 = 350 isian.

### Checklist latihan V2

Bot hanya mengklik kontrol latihan di dialog “Get through this reCAPTCHA to continue” saat ronde form aktif. Setelah satu klik, bot menunggu dialog hilang. Jika tujuh kolom sudah terisi, bot memeriksa nilainya lagi sebelum Submit. Jika belum, bot melanjutkan pengisian baris yang sama. Widget verifikasi eksternal dan dialog yang tidak dikenali dibiarkan untuk pengguna.

Jumlah checklist yang diklik otomatis tercatat di `progres.txt` dalam folder hasil setiap percobaan. Jika jumlahnya nol, tidak ada klik otomatis yang tercatat pada percobaan itu.

## Cara kerja OCR

1. `ocr_challenge.py` membaca header contoh CSV dan menyiapkan Windows OCR. Setelah Start, ID pertama harus berubah. Bot membaca ulang tiga halaman beserta ID, tanggal jatuh tempo, dan tautan gambar untuk setiap baris.
2. Browser mengunduh 12 JPG secara paralel. `Promise.all` mempertahankan urutan permintaan meskipun unduhan selesai pada waktu berbeda.
3. `invoices.py` memotong enam bagian penting dari tiap gambar memakai Pillow. Bagian itu disusun seperti tabel, satu baris per invoice. `windows_ocr.ps1` memanggil pengenalan teks bawaan Windows dan mengembalikan kata beserta posisi masing-masing.
4. Python mengambil nama perusahaan, nomor invoice, tanggal invoice, dan total dari teks hasil OCR. Subtotal dan pajak dipakai untuk memeriksa nominal. Bila pembacaan meragukan, program mencoba skala gambar lain. Jika tetap gagal, unggahan dibatalkan.
5. Hanya baris dengan `DueDate <= hari ini` yang ditulis ke CSV. `DueDate` berasal dari tabel, sedangkan `InvoiceDate` berasal dari gambar. CSV memakai tanggal `DD-MM-YYYY`, dua desimal tanpa simbol mata uang, serta urutan kolom dan baris sesuai contoh. Selenium memilih CSV melalui input file situs, lalu menyimpan hasil resmi.

Misalnya, tanggal hari ini 21 Desember. Tagihan jatuh tempo 20 dan 21 Desember ikut dikirim. Tagihan jatuh tempo 22 Desember dikeluarkan walaupun tanggal penerbitannya sudah lama.

## Validasi data

- **Mengapa tidak pakai koordinat layar untuk form?** Seperti mencari buku berdasarkan judul saat raknya diacak, label dan awalan ID membantu menentukan kolom yang benar.
- **Kenapa hasil unduhan yang paralel tidak tertukar?** Setiap gambar tetap menempati urutan baris saat permintaan dibuat. Setelah OCR, posisi baris yang sama dipakai untuk memasangkan ID.
- **Bagaimana jika titik desimal hilang?** Kedua template selalu mencetak dua angka sen. Program membandingkan total dengan subtotal ditambah pajak sebelum mengizinkan unggahan.
- **Bagaimana memastikan hasil bisa diulang?** Jalankan lagi dan periksa `audit.json` serta `submission.csv`. Bandingkan ID, tanggal, dan urutan dengan tabel baru. Tidak ada daftar jawaban invoice yang disimpan dalam kode.

## Menjalankan dari terminal

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python ocr_challenge.py
python form_challenge.py --fast
```

Jika unduhan Excel gagal, gunakan file asli dari situs melalui `python form_challenge.py --excel "C:\lokasi\challenge.xlsx"`. Jika form lambat merespons, gunakan `python form_challenge.py --delay 0.10`. Jika mode cepat gagal, tutup browser bot lalu jalankan kembali mode biasa dari awal.

## Batas dan privasi

Pembaca Excel mengikuti format teks workbook resmi. OCR mengikuti dua tata letak JPG berukuran 816 × 1056 dan 793 × 1122 dengan pajak 20%. Bila format situs berubah, tinjau kembali pemetaan kolom atau area potongan gambar. Pastikan jam dan tanggal Windows benar.

Sesi login form disimpan oleh Chrome di profil khusus `%LOCALAPPDATA%\MiniHackathon\Chrome`. Folder `hasil` dan profil browser tidak disertakan di repositori ini.
