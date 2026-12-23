# DNPeng API di Postman

Impor **DNPeng API** dan pilih **dev** atau **prod** untuk menjalankan request satu per satu. Isi nilai lokal untuk kredensial, jalankan **Auth / Login User**, lalu gunakan akun dengan role yang sesuai. Untuk request Projects, isi ID dari respons terkait dan pilih file PDF pada field `files` bila request memerlukan upload. Isi project_id dari id proyek, project_document_id dari id dokumen, project_document_reference dari document_id dokumen untuk endpoint finish, dan project_member_user_id dari ID user yang akan ditambahkan atau dihapus.

Di **Monitoring → Get Monitoring Years**, cek daftar tahun yang tersedia. Untuk **Delete Data by Tahun**, isi variabel koleksi `monitoring_delete_year` dengan tahun yang ingin dihapus. Endpoint ini menghapus semua baris Monitoring untuk tahun tersebut. Upload workbook memakai field `file` dan menyimpan email admin dari sesi yang sedang login.

Untuk Register DNP, login sebagai admin, isi `register_role` dengan `dnp`, dan gunakan email baru. Pakai `user_role=dnp` di **Users → Get Users by Role** untuk mencari akun itu. Login lagi memakai akun Lapres atau DNP sebelum menguji akses file. Setel `file_category` ke kategori yang ingin dibuka. Gunakan `filename` dan `file_id` dari hasil daftar untuk pratinjau (aktifkan query `file_id` pada **View File**) atau unduhan.

Lapres dapat membaca seluruh kategori Insight, `pengeluaran`, `produksi`, `suplemen`, dan `lapres`. DNP dapat membaca `lapres`. Daftar, pratinjau, dan unduhan BRS mengembalikan `403` untuk kedua role.

## Pengujian otomatis dengan environment local test

### 1. Buat database kosong di PostgreSQL lokal

Di pgAdmin, buka **Databases → Create → Database**, beri nama `supleman_postman_test`, dan pilih user PostgreSQL lokal yang dipakai aplikasi sebagai **Owner**. Kamu bisa memakai server PostgreSQL, port, dan user PostgreSQL yang sudah ada. User PostgreSQL baru hanya diperlukan jika kamu ingin memakai kredensial khusus pengujian. Akun aplikasi yang dipakai di Postman tersimpan di tabel `users` dan berbeda dari user PostgreSQL.

Gunakan database uji kosong untuk setiap run lengkap. Suite mengisi data indikator dengan kode dan periode tetap, membuat akun aplikasi sintetis lewat Register, dan menghapus semua data Monitoring tahun 2094 di database yang dipakai API. Variabel koleksi `audit_monitoring_year` dipakai saat verifikasi dan penghapusan, sesuai tahun yang tertanam di fixture. Suite otomatis memakai bootstrap admin dan tidak menjalankan bulk seed akun.

### 2. Arahkan migrasi dan FastAPI ke database uji

Buka PowerShell dari root repo dengan virtual environment proyek dan konfigurasi lokal aplikasi yang sudah siap. Contoh ini memakai PostgreSQL di mesin yang sama pada port `5432`. User dan password PostgreSQL diambil dari konfigurasi lokal yang sudah ada. Pastikan user itu punya akses ke database yang dibuat di langkah 1.

```powershell
$env:ENV = 'dev'
$env:POSTGRES_SERVER = '127.0.0.1'
$env:POSTGRES_PORT = '5432'
$env:POSTGRES_DB = 'supleman_postman_test'
$env:BASE_PATH = 'postman-local-test/uploads'
```

Jika konfigurasi lokal memakai port atau user PostgreSQL yang berbeda, sesuaikan `POSTGRES_PORT`, `POSTGRES_USER`, dan `POSTGRES_PASSWORD` untuk proses PowerShell ini.

### 3. Buat tabel dengan Alembic dan isi fixture

Jalankan perintah berikut dari PowerShell yang sama. `upgrade head` menerapkan seluruh riwayat migrasi yang ada ke database kosong, termasuk pembuatan tabel, indeks, dan constraint. Kamu cukup menjalankan satu perintah untuk membuat skema.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
```

Di pgAdmin, buka **Query Tool** dari database **supleman_postman_test**, lalu jalankan SQL berikut satu kali. Data Master Wilayah ini dipakai oleh skenario filter wilayah dan indikator.

```sql
INSERT INTO master_wilayah (kode_wilayah, nama_wilayah, level, parent_kode, created_at) VALUES
  ('00', 'Indonesia', 'NASIONAL', NULL, CURRENT_TIMESTAMP),
  ('11', 'Aceh', 'PROVINSI', '00', CURRENT_TIMESTAMP),
  ('1101', 'Simeulue', 'KABKOT', '11', CURRENT_TIMESTAMP),
  ('110101', 'Teupah', 'KECAMATAN', '1101', CURRENT_TIMESTAMP),
  ('11010101', 'Latiung', 'DESA', '110101', CURRENT_TIMESTAMP);
```

### 4. Bootstrap admin uji dan jalankan FastAPI pada port 18080

Dari PowerShell yang sama, buat akun admin di database uji setelah migrasi.

```powershell
.\.venv\Scripts\python.exe -m app.db.bootstrap_admin --email postman-admin@example.com --name "Admin Postman Uji"
```

Masukkan dan konfirmasi password saat diminta. Untuk eksekusi noninteraktif, isi `BOOTSTRAP_ADMIN_PASSWORD` di environment proses. Akun admin yang sudah aktif dengan email tersebut tetap dipertahankan.

`18080` adalah port HTTP tempat Postman mengirim request ke FastAPI. Instance ini memakai database uji dari variabel PowerShell di atas. PostgreSQL tetap menerima koneksi pada port yang kamu atur di `POSTGRES_PORT`. Koleksi skenario memeriksa bahwa `base_url` menunjuk ke loopback pada port 18080 dan `isolated_test_db` bernilai `true`.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 18080
```

Biarkan terminal berjalan. Setelah startup selesai, buka [health check](http://127.0.0.1:18080/health) dan pastikan respons menunjukkan `status: ok`. Masukkan kredensial admin yang dibuat lewat bootstrap pada langkah berikutnya.

### 5. Isi environment Postman dan jalankan satu iterasi

Impor **DNPeng API - Automated Scenarios** dan **DNPeng API - local test** dari folder ini. Pilih environment **local test** dan isi nilai lokal berikut.

| Variabel | Nilai |
| --- | --- |
| `base_url` | `http://127.0.0.1:18080` |
| `isolated_test_db` | `true` setelah memastikan FastAPI berjalan dengan `POSTGRES_DB=supleman_postman_test` |
| `audit_admin_email` dan `audit_admin_password` | Kredensial admin uji dari langkah bootstrap |
| `audit_user_password` dan `audit_changed_password` | Dua password berbeda untuk akun aplikasi yang dibuat skenario |

Atur working directory Postman ke root repo, atau pilih file fixture dari folder `postman/fixtures` pada request berikut.

- **Files → Upload PDF fixture** dan **Akses dokumen Lapres dan DNP → Unggah fixture akses dokumen** memakai `postman.pdf`.
- **Monitoring → Upload workbook fixture** memakai `monitoring.xlsx`.
- **Projects dan Comments → Buat proyek** dan **Tambahkan dokumen** sama-sama memakai `postman.pdf`. Backend menyimpan salinan upload di direktori uji. Proyek memakai kategori `brs`.

Buka koleksi skenario, pilih **Run collection**, pastikan environment **local test** aktif, isi **Iterations** dengan **1**, lalu jalankan dari awal sampai akhir. Aplikasi Postman dapat menjalankannya langsung. Jalankan sebagai koleksi agar perulangan matriks kategori dan cleanup dieksekusi seluruhnya. Simpan `BASE_PATH` sebagai path relatif terhadap folder kerja API seperti pada langkah 2 untuk menguji hapus file. Untuk run berikutnya, siapkan kembali database uji kosong, jalankan migrasi dan fixture, lalu restart instance FastAPI pengujian.


## Cakupan pengujian

Suite memeriksa Register dan login DNP, filter daftar user, validasi password, serta pencabutan access token dan refresh token dari dua sesi setelah password berubah. Matriks akses dokumen memakai 20 kategori fixture dan menguji daftar, pratinjau dengan `file_id`, dan unduhan untuk Lapres serta DNP. Suite juga memeriksa daftar terbaru per role dan membersihkan akun serta fixture uji.

Untuk menjalankan Monitoring saja, pilih folder **Aplikasi**, **Auth dan Users**, **Monitoring**, dan **Akhiri sesi** agar akun uji disiapkan serta dibersihkan.

## Hasil verifikasi

Newman 6.2.1 menjalankan suite lengkap pada PostgreSQL sementara dengan 383 request, 665 assertion, dan 0 kegagalan. Matriks menjalankan 40 request daftar, 40 pratinjau, dan 40 unduhan untuk kombinasi kategori serta role.

Uji contoh koleksi manual juga lulus 8 request, mencakup Register DNP, filter role, login DNP, daftar dokumen, pratinjau dengan file_id, dan unduhan.
