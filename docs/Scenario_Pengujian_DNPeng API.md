# Skenario Pengujian API — Autentikasi & 7 Modul Data (`DNPeng API`)

Dokumen ini berisi rincian skenario pengujian lengkap untuk seluruh *endpoint* inti pada **DNPeng API**, mencakup **Autentikasi** serta **7 modul data**: **PKRT**, **PKP**, **PMTB**, **EKSIM**, **PDB**, **PKLNPRT**, dan **INVENTORI**.

Seluruh *endpoint* modul data dilindungi oleh mekanisme autentikasi **Bearer Token (JWT)** dan diuji menggunakan **Postman Collection Runner** dengan tiga kategori kasus pengujian:

* **Positive Case:** Alur normal dengan token otorisasi, parameter query, dan *payload* yang valid, termasuk operasi *upsert* (via file Excel) dan pembersihan data uji (`DELETE`).
* **Edge Case:** Kondisi batas seperti data kosong (*empty array/object*), pembaruan data melalui `POST .../upsert`, atau satu titik data / nilai `0` pada perhitungan pertumbuhan.
* **Negative Case:** Pengujian duplikasi data pada `POST .../data` (`kode_wilayah`, `kode`, `tahun`, `freq`, `period` yang sama), pelanggaran hak akses antar-peran (`403 Forbidden`), akses tanpa token/token tidak valid atau sudah di-*revoke* (`401 Unauthorized`), data tidak ditemukan saat `DELETE` (`404 Not Found`), serta kesalahan tipe/format parameter maupun *payload* (`400`/`409`/`422`).

---

## Ringkasan Daftar Endpoint & Skenario per Modul

### A. Modul Autentikasi (`Auth` — 9 Request)

Menguji siklus hidup penuh akun pengguna, pemisahan hak akses `admin` vs *non-admin*, rotasi token, hingga pembersihan akun uji.

| No | Nama Request | Method | Endpoint | Autentikasi |
| :---: | :--- | :---: | :--- | :---: |
| 1 | Login User (Admin) | `POST` | `/api/v1/auth/login` | No Auth (`x-www-form-urlencoded`) |
| 2 | Register User (Sukses) | `POST` | `/api/v1/auth/register` | Bearer Token (`admin`) |
| 3 | Register User (Duplicate - Expect Fail) | `POST` | `/api/v1/auth/register` | Bearer Token (`admin`) |
| 4 | Login User (Tester) | `POST` | `/api/v1/auth/login` | No Auth (`x-www-form-urlencoded`) |
| 5 | Login User (Wrong Password - Expect Fail) | `POST` | `/api/v1/auth/login` | No Auth (`x-www-form-urlencoded`) |
| 6 | Register User (Non-Admin - Expect Fail) | `POST` | `/api/v1/auth/register` | Bearer Token (`user` / non-admin) |
| 7 | Refresh Token | `POST` | `/api/v1/auth/refresh` | Bearer Token + Refresh Token Body |
| 8 | Logout User | `POST` | `/api/v1/auth/logout` | Bearer Token + Access & Refresh Token Body |
| 9 | Delete User (Cleanup) | `DELETE` | `/api/v1/auth/delete/{email}` | Bearer Token (`admin`) |

---

### B. Modul Berbasis Frekuensi Bulanan/Triwulanan (`PKRT`, `PKP`, `PMTB`, `EKSIM`, `PKLNPRT`, `INVENTORI` — 18 Request per Modul)

Setiap modul pada kelompok ini memiliki **18 *request*** (mencakup pengujian *CRUD*, validasi duplikat pada `POST .../data`, *timeseries*, perhitungan pertumbuhan, agregasi triwulanan/tahunan, struktur *chart*, *upsert* via Excel pada `POST .../upsert`, serta `DELETE .../data`) dengan pola *endpoint* sebagai berikut *(ganti `{modul}` dengan `pkrt`, `pkp`, `pmtb`, `eksim`, `pklnprt`, atau `inventori`)*:

| No | Nama Request | Method | Endpoint | Autentikasi |
| :---: | :--- | :---: | :--- | :---: |
| 1 | Add Data | `POST` | `/api/v1/{modul}/data` | Bearer Token |
| 2 | Add Data (Duplicate - Expect Fail) | `POST` | `/api/v1/{modul}/data` | Bearer Token |
| 3 | Get Data | `GET` | `/api/v1/{modul}/data` | Bearer Token |
| 4 | Get Data by Kode | `GET` | `/api/v1/{modul}/kode` | Bearer Token |
| 5 | Get Data by Periode | `GET` | `/api/v1/{modul}/periode` | Bearer Token |
| 6 | Get Timeseries Data by Kode | `GET` | `/api/v1/{modul}/timeseries` | Bearer Token |
| 7 | Get Indikator | `GET` | `/api/v1/{modul}/indikator` | Bearer Token |
| 8 | Get Latest Data | `GET` | `/api/v1/{modul}/latest` | Bearer Token |
| 9 | Get Growth Data by Kode and Type | `GET` | `/api/v1/{modul}/growth` | Bearer Token |
| 10 | Get Quarter Data by Kode | `GET` | `/api/v1/{modul}/quarter` | Bearer Token |
| 11 | Get Annual Data by Kode | `GET` | `/api/v1/{modul}/annual` | Bearer Token |
| 12 | Get Chart Data by Kode | `GET` | `/api/v1/{modul}/chart` | Bearer Token |
| 13 | Get Growth Chart Data by Kode and Type | `GET` | `/api/v1/{modul}/growth/chart` | Bearer Token |
| 14 | Get Quarter Chart Data by Kode | `GET` | `/api/v1/{modul}/quarter/chart` | Bearer Token |
| 15 | Get Annual Chart Data by Kode | `GET` | `/api/v1/{modul}/annual/chart` | Bearer Token |
| 16 | Get Aggregated Data | `GET` | `/api/v1/{modul}/aggregated` | Bearer Token |
| 17 | Upsert Data (Excel) | `POST` | `/api/v1/{modul}/upsert` | Bearer Token (`multipart/form-data`) |
| 18 | Delete Data | `DELETE` | `/api/v1/{modul}/data` | Bearer Token |

---

### C. Modul Produk Domestik Bruto (`PDB` — 15 Request)

Modul **PDB** memiliki struktur data berbasis triwulanan dengan parameter wajib `jenis` (`ADHB` / `ADHK`) dan tipe `kode` berupa bilangan bulat (`integer`), terdiri dari **15 *request***:

| No | Nama Request | Method | Endpoint | Autentikasi |
| :---: | :--- | :---: | :--- | :---: |
| 1 | Add Data | `POST` | `/api/v1/pdb/data` | Bearer Token |
| 2 | Add Data (Duplicate - Expect Fail) | `POST` | `/api/v1/pdb/data` | Bearer Token |
| 3 | Get Data | `GET` | `/api/v1/pdb/data` | Bearer Token |
| 4 | Get Data by Kode | `GET` | `/api/v1/pdb/kode` | Bearer Token |
| 5 | Get Data by Periode | `GET` | `/api/v1/pdb/periode` | Bearer Token |
| 6 | Get Timeseries Data by Kode | `GET` | `/api/v1/pdb/timeseries` | Bearer Token |
| 7 | Get Indikator | `GET` | `/api/v1/pdb/indikator` | Bearer Token |
| 8 | Get Latest Data | `GET` | `/api/v1/pdb/latest` | Bearer Token |
| 9 | Get Growth Data by Kode and Type | `GET` | `/api/v1/pdb/growth` | Bearer Token |
| 10 | Get Annual Data by Kode | `GET` | `/api/v1/pdb/annual` | Bearer Token |
| 11 | Get Chart Data by Kode | `GET` | `/api/v1/pdb/chart` | Bearer Token |
| 12 | Get Growth Chart Data by Kode and Type | `GET` | `/api/v1/pdb/growth/chart` | Bearer Token |
| 13 | Get Annual Chart Data by Kode | `GET` | `/api/v1/pdb/annual/chart` | Bearer Token |
| 14 | Upsert Data (Excel) | `POST` | `/api/v1/pdb/upsert` | Bearer Token (`multipart/form-data`) |
| 15 | Delete Data | `DELETE` | `/api/v1/pdb/data` | Bearer Token |

---

## Rincian Skenario Pengujian per Endpoint

### 1. Autentikasi — `Auth` (`/api/v1/auth/...`)

#### 1.1 `POST Login User` (`{{base_url}}/api/v1/auth/login`)
* **Body (`x-www-form-urlencoded`):** `username`, `password`
* **Skenario Pengujian:**
  1. **\[Positive\] Login dengan kredensial valid (Admin & Tester):**
     * **Ekspektasi:** Status kode `200 OK`, `Content-Type` `application/json`, dan waktu respons di bawah `1000 ms`.
     * **Validasi Struktur:** *Response body* memiliki *key* `access_token`, `refresh_token`, `token_type` (`bearer`), dan objek `user` (`id`, `name`, `email`, `role`).
     * **Aksi Lanjutan:** Menyimpan nilai `access_token` / `admin_token` (untuk admin) serta `user_access_token` dan `user_refresh_token` (untuk tester) ke dalam *environment variable* Postman untuk seluruh *request* berikutnya.
  2. **\[Edge Case\] Input username mengandung spasi di awal/akhir atau perbedaan huruf kapital:**
     * **Ekspektasi:** Sistem menolak dengan bersih (`401` / `422`) tanpa memicu `500 Internal Server Error`.
  3. **\[Negative\] Login dengan password salah, user tidak terdaftar, atau field wajib kosong:**
     * **Ekspektasi:** Mengembalikan status `401 Unauthorized` atau `422 Unprocessable Entity` dalam format JSON valid.

#### 1.2 `POST Register User` (`{{base_url}}/api/v1/auth/register`)
* **Header:** `Authorization: Bearer {{admin_token}}`
* **Body (`application/json`):** `name`, `email`, `password`, `role`
* **Skenario Pengujian:**
  1. **\[Positive\] Registrasi user baru oleh role `admin`:**
     * **Ekspektasi:** Mengembalikan status `201 Created` (atau `200 OK`) dengan data user yang baru terdaftar (`email`, `name`, `role`).
  2. **\[Negative\] Registrasi dengan email yang sudah terdaftar (Duplikat):**
     * **Ekspektasi:** Mengembalikan status `409 Conflict` (atau `400 Bad Request` — `Email already registered`).
  3. **\[Negative\] Registrasi oleh user non-admin (`user_access_token`):**
     * **Ekspektasi:** Mengembalikan status `403 Forbidden` (`Not authorized`), memastikan kontrol akses berbasis peran (*RBAC*) berjalan.

#### 1.3 `POST Refresh Token` (`{{base_url}}/api/v1/auth/refresh`)
* **Header:** `Authorization: Bearer {{user_refresh_token}}`
* **Body (`application/json`):** `{"refresh_token": "{{user_refresh_token}}"}`
* **Skenario Pengujian:**
  1. **\[Positive\] Pembaruan token dengan `refresh_token` aktif:**
     * **Ekspektasi:** Mengembalikan `200 OK` beserta pasangan `access_token` baru (dan `refresh_token` jika rotasi diaktifkan), sekaligus memasukkan token lama ke `token_blacklist`.
  2. **\[Negative\] Menggunakan `refresh_token` yang sudah di-*revoke* atau tidak valid:**
     * **Ekspektasi:** Mengembalikan `401 Unauthorized` (`Token has been revoked` / `Invalid or expired refresh token`).

#### 1.4 `POST Logout User` (`{{base_url}}/api/v1/auth/logout`)
* **Header:** `Authorization: Bearer {{user_access_token}}`
* **Body (`application/json`):** `{"access_token": "{{user_access_token}}", "refresh_token": "{{user_refresh_token}}"}`
* **Skenario Pengujian:**
  1. **\[Positive\] Logout dengan pasangan token aktif:**
     * **Ekspektasi:** Memasukkan `access_token` dan `refresh_token` ke `token_blacklist` secara idempoten (aman jika salah satu token sudah lebih dulu ter-blacklist) dan mengembalikan `200 OK` (`{"message": "Successfully logged out"}`).
  2. **\[Negative\] Token memiliki format/signature tidak valid atau sudah logout sebelumnya:**
     * **Ekspektasi:** Mengembalikan `401 Unauthorized` tanpa memicu `500 Internal Server Error`.

#### 1.5 `DELETE Delete User` (`{{base_url}}/api/v1/auth/delete/{email}`)
* **Header:** `Authorization: Bearer {{admin_token}}`
* **Skenario Pengujian:**
  1. **\[Positive\] Menghapus akun uji berdasarkan `email` oleh admin:**
     * **Ekspektasi:** Mengembalikan `200 OK` (`{"message": "User deleted successfully"}`).
  2. **\[Negative\] Menghapus `email` yang tidak terdaftar atau tanpa otorisasi admin:**
     * **Ekspektasi:** Mengembalikan `404 Not Found` (`User not found`) atau `403 Forbidden`.

---

### 2. Insert Data — `POST /api/v1/{modul}/data` (`Add Data`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Header:** `Authorization: Bearer {{access_token}}`
* **Contoh Parameter Khusus:**
  * `pkrt`, `pkp`, `pmtb`, `eksim`, `pklnprt`, `inventori`: `kode` bertipe `string` (contoh: `"MX999"`, `"MX9999"`, `"QP999"`, `"MI99999"`), `periode` format `YYYYM1-12` atau `YYYYQ1-4`.
  * `pdb`: `kode` bertipe `integer` (contoh: `50000`, `10000`), `jenis` (`"ADHB"` atau `"ADHK"`), `periode` format `YYYYQ1-4`.
* **Skenario Pengujian:**
  1. **\[Positive\] Tambah data baru dengan payload dan token valid:**
     * **Ekspektasi:** Status kode `200 OK` (atau `201 Created`) dengan *response body* JSON yang sesuai skema modul.
  2. **\[Edge Case\] Pengiriman nilai angka `0` atau nilai negatif pada komponen tertentu (misal perubahan inventori / net ekspor):**
     * **Ekspektasi:** Sistem menerima angka *floating-point* valid dan menyimpannya dengan benar tanpa *error* validasi.
  3. **\[Negative\] Akses tanpa token atau token kedaluwarsa:**
     * **Ekspektasi:** Mengembalikan status `401 Unauthorized` atau `403 Forbidden`.
  4. **\[Negative\] Format payload tidak valid (misal format `periode` salah, `jenis` selain `ADHB`/`ADHK` pada PDB, atau tipe data salah):**
     * **Ekspektasi:** Mengembalikan status `400 Bad Request` atau `422 Unprocessable Entity`.

---

### 3. Validasi Duplikasi Insert Data — `POST /api/v1/{modul}/data` (`Add Data (Duplicate - Expect Fail)`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Header:** `Authorization: Bearer {{access_token}}`
* **Skenario Pengujian:**
  1. **\[Negative\] Insert ulang data dengan kunci unik yang sama (`kode_wilayah`, `kode`, `tahun`, `freq`, dan `period` identik — serta `jenis` yang sama untuk PDB):**
     * **Ekspektasi:** Sistem menolak proses penyimpanan ganda (*IntegrityError* ditangani dengan baik), melakukan *rollback* transaksi database, dan mengembalikan status `409 Conflict` (atau `400`/`422`) dalam format JSON valid tanpa memicu `500 Internal Server Error`.

---

### 4. Ambil Semua Data Wilayah — `GET /api/v1/{modul}/data` (`Get Data`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00` (opsional: `kode`, `periode`, serta `jenis` khusus PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil daftar data berdasarkan `kode_wilayah` valid dengan token aktif:**
     * **Ekspektasi:** Status `200 OK`, waktu respons `< 1000 ms`, dan *body* berupa *array* JSON valid.
  2. **\[Edge Case\] Wilayah belum memiliki data pada tabel modul terkait:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong `[]`.
  3. **\[Negative\] Akses tanpa Bearer Token atau tanpa parameter wajib `kode_wilayah`:**
     * **Ekspektasi:** Mengembalikan `401 Unauthorized` atau `422 Unprocessable Entity`.

---

### 5. Ambil Data Berdasarkan Kode — `GET /api/v1/{modul}/kode` (`Get Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode_indikator}` (ditambah `&jenis=ADHK` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil seluruh histori data untuk kombinasi `kode_wilayah` dan `kode` tertentu:**
     * **Ekspektasi:** Status `200 OK` dan respons *array* JSON valid sesuai tipe data `kode` masing-masing modul (`string` untuk 6 modul, `number` untuk PDB).
  2. **\[Edge Case\] `kode` indikator tidak ditemukan pada wilayah yang diminta:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong `[]`.
  3. **\[Negative\] Parameter wajib `kode` tidak dikirim atau tipe parameter tidak sesuai (misal `kode=abc` pada PDB):**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` (atau `401` jika tanpa token).

---

### 6. Ambil Data Berdasarkan Periode — `GET /api/v1/{modul}/periode` (`Get Data by Periode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&periode={periode}` (ditambah `&jenis=ADHB` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil seluruh indikator pada `kode_wilayah` dan `periode` tertentu:**
     * **Ekspektasi:** Status `200 OK`, `Content-Type` `application/json`, dan *body* JSON valid.
  2. **\[Edge Case\] Periode memiliki format valid namun belum memiliki data:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong `[]`.
  3. **\[Negative\] Format `periode` salah (misal `2025-12`) atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `400`/`422` atau `401 Unauthorized`.

---

### 7. Ambil Data Deret Waktu — `GET /api/v1/{modul}/timeseries` (`Get Timeseries Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}&start={start}&end={end}` (ditambah `&jenis=ADHB` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil data *timeseries* dalam rentang periode `start` hingga `end`:**
     * **Ekspektasi:** Status `200 OK`, properti `kode` sesuai parameter query, dan properti `data` berisi *array* objek `{ periode, nilai }`.
  2. **\[Edge Case\] `start` sama dengan `end` atau rentang periode kosong:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan `data` berisi 1 elemen atau *array* kosong `[]`.
  3. **\[Negative\] `start` lebih besar dari `end`, frekuensi `start` dan `end` berbeda, parameter wajib hilang, atau tanpa token:**
     * **Ekspektasi:** Mengembalikan `400`/`422` atau `401 Unauthorized`.

---

### 8. Ambil Daftar Indikator — `GET /api/v1/{modul}/indikator` (`Get Indikator`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00`
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil daftar kode dan deskripsi indikator unik pada suatu wilayah:**
     * **Ekspektasi:** Status `200 OK`, respons bertipe *array*, setiap item memiliki `kode` dan `deskripsi` yang tidak kosong.
  2. **\[Edge Case\] Wilayah belum memiliki indikator terdaftar:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong `[]`.
  3. **\[Negative\] Parameter `kode_wilayah` hilang atau token tidak valid:**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` atau `401 Unauthorized`.

---

### 9. Ambil Data Periode Terbaru — `GET /api/v1/{modul}/latest` (`Get Latest Data`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00` (opsional: `&jenis=ADHB` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil seluruh data pada periode paling mutakhir yang tersedia di database:**
     * **Ekspektasi:** Status `200 OK`, waktu respons `< 1000 ms`, dan *body* JSON berupa *list* valid.
  2. **\[Edge Case\] Tabel modul kosong untuk wilayah tersebut:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong `[]` (bukan `null`) tanpa *error* validasi maupun `500`.
  3. **\[Negative\] Akses tanpa token atau parameter `kode_wilayah` tidak dikirim:**
     * **Ekspektasi:** Mengembalikan `401 Unauthorized` atau `422 Unprocessable Entity`.

---

### 10. Ambil Data Pertumbuhan — `GET /api/v1/{modul}/growth` (`Get Growth Data by Kode and Type`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}&type={type}` (ditambah `&jenis=ADHK` untuk PDB; opsi `type`: `qtoq`, `mtom`, `yony_m`, `ytod`, `yony`, `ctoc`, `annual`)
* **Skenario Pengujian:**
  1. **\[Positive\] Hitung pertumbuhan berdasarkan `kode` dan `type`:**
     * **Ekspektasi:** Status `200 OK`, respons objek JSON dengan `kode` dan `type` yang cocok dengan query, serta `data` berisi objek `{ periode, nilai, growth }`.
  2. **\[Edge Case\] Periode awal yang tidak memiliki periode pembanding atau nilai pembanding bernilai `0`:**
     * **Ekspektasi:** Status `200 OK` dengan nilai `growth: null` pada titik tersebut tanpa memicu `ZeroDivisionError` (`500`).
  3. **\[Negative\] Nilai `type` di luar opsi yang didukung atau tanpa token:**
     * **Ekspektasi:** Mengembalikan `400`/`422` atau `401 Unauthorized`.

---

### 11. Ambil Agregasi Triwulanan — `GET /api/v1/{modul}/quarter` (`Get Quarter Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}`
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil data hasil konversi/agregasi triwulanan berdasarkan `kode`:
     * **Ekspektasi:** Status `200 OK`, objek JSON valid dengan `kode` sesuai query dan `data` bertipe *array*.
  2. **\[Edge Case\] Data bulanan belum lengkap untuk membentuk triwulan atau `kode` tidak ditemukan:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan `data: []`.
  3. **\[Negative\] Parameter wajib hilang atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` atau `401 Unauthorized`.

---

### 12. Ambil Agregasi Tahunan — `GET /api/v1/{modul}/annual` (`Get Annual Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}` (ditambah `&jenis=ADHK` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil data hasil agregasi tahunan berdasarkan `kode`:
     * **Ekspektasi:** Status `200 OK`, objek JSON valid dengan `kode` sesuai query dan `data` bertipe *array*.
  2. **\[Edge Case\] Data tahunan belum tersedia untuk `kode` tersebut:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan `data: []`.
  3. **\[Negative\] Parameter wajib kosong atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` atau `401 Unauthorized`.

---

### 13. Ambil Data Grafik Standar — `GET /api/v1/{modul}/chart` (`Get Chart Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}` (ditambah `&jenis=ADHK` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil struktur data siap pakai untuk visualisasi grafik (`kode`, `xAxis`, `series`):**
     * **Ekspektasi:** Status `200 OK`, waktu respons `< 1000 ms`, dan properti `xAxis` serta `series` bertipe *array*.
  2. **\[Edge Case\] Data indikator kosong pada wilayah yang diminta:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan `xAxis: []` dan `series` berisi `data: []`.
  3. **\[Negative\] Parameter wajib tidak dikirim atau tanpa token:**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` atau `401 Unauthorized`.

---

### 14. Ambil Data Grafik Pertumbuhan — `GET /api/v1/{modul}/growth/chart` (`Get Growth Chart Data by Kode and Type`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}&type={type}` (ditambah `&jenis=ADHK` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil data visualisasi grafik pertumbuhan (`kode`, `type`, `xAxis`, `series`):**
     * **Ekspektasi:** Status `200 OK` dan seluruh properti grafik memiliki tipe data yang sesuai.
  2. **\[Edge Case\] Data pertumbuhan kosong atau hanya memiliki 1 titik periode:**
     * **Ekspektasi:** Mengembalikan `200 OK` tanpa *server error*.
  3. **\[Negative\] Parameter `type` tidak valid atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `400`/`422` atau `401 Unauthorized`.

---

### 15. Ambil Data Grafik Triwulanan — `GET /api/v1/{modul}/quarter/chart` (`Get Quarter Chart Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}`
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil data visualisasi grafik triwulanan (`kode`, `xAxis`, `series`):**
     * **Ekspektasi:** Status `200 OK` dengan struktur `xAxis` dan `series` bertipe *array*.
  2. **\[Edge Case\] Data triwulanan kosong:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong.
  3. **\[Negative\] Parameter wajib kosong atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` atau `401 Unauthorized`.

---

### 16. Ambil Data Grafik Tahunan — `GET /api/v1/{modul}/annual/chart` (`Get Annual Chart Data by Kode`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00&kode={kode}` (ditambah `&jenis=ADHK` untuk PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil data visualisasi grafik tahunan (`kode`, `xAxis`, `series`):**
     * **Ekspektasi:** Status `200 OK` dan JSON valid.
  2. **\[Edge Case\] Data tahunan kosong:**
     * **Ekspektasi:** Mengembalikan `200 OK` dengan *array* kosong.
  3. **\[Negative\] Parameter wajib kosong atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `422 Unprocessable Entity` atau `401 Unauthorized`.

---

### 17. Ambil Data Teragregasi Wilayah — `GET /api/v1/{modul}/aggregated` (`Get Aggregated Data`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pklnprt`, `inventori`
* **Parameter Query:** `kode_wilayah=00`
* **Skenario Pengujian:**
  1. **\[Positive\] Ambil seluruh paket data indikator dan seri waktu teragregasi pada suatu wilayah:**
     * **Ekspektasi:** Status `200 OK`, memiliki properti tingkat atas `data` bertipe *object*, setiap entri memuat `indikator` (`kode`, `deskripsi`, `satuan`, `freq`, `konversi`) dan `series` dengan panjang *array* `periods` dan `data` yang sama persis.
  2. **\[Negative\] Wilayah belum memiliki data teragregasi atau parameter `kode_wilayah` tidak dikirim / tanpa token:**
     * **Ekspektasi:** Mengembalikan `404 Not Found` (`Data {MODUL} tidak ditemukan`), `422 Unprocessable Entity`, atau `401 Unauthorized` tanpa memicu `500 Internal Server Error`.

---

### 18. Insert atau Update Data (Excel) — `POST /api/v1/{modul}/upsert` (`Upsert Data (Excel)`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Header:** `Authorization: Bearer {{access_token}}`
* **Body (`multipart/form-data`):** `file` (berkas `.xlsx`), `kode_wilayah` (contoh: `00`)
* **Skenario Pengujian:**
  1. **\[Positive — Insert & Update\] Mengunggah berkas `.xlsx` berformat template resmi berisi kombinasi baris baru dan baris yang sudah ada di database:**
     * **Ekspektasi:** Status `200 OK`, sistem menyisipkan baris baru sekaligus memperbarui nilai baris eksisting tanpa menimbulkan duplikasi maupun `409 Conflict`.
  2. **\[Edge Case\] Mengunggah berkas Excel kosong (hanya *header* tanpa baris data) atau nilai angka `0`:**
     * **Ekspektasi:** Sistem memproses dengan aman (`200 OK` atau `400 Bad Request` terstruktur) tanpa memicu `500 Internal Server Error`.
  3. **\[Negative\] Ekstensi file bukan `.xlsx`/`.xls`, struktur kolom tidak sesuai template, `kode_wilayah` kosong, atau akses tanpa token:**
     * **Ekspektasi:** Mengembalikan `400 Bad Request`, `422 Unprocessable Entity`, atau `401 Unauthorized`.

---

### 19. Hapus Data Uji — `DELETE /api/v1/{modul}/data` (`Delete Data`)

* **Berlaku untuk:** `pkrt`, `pkp`, `pmtb`, `eksim`, `pdb`, `pklnprt`, `inventori`
* **Header:** `Authorization: Bearer {{access_token}}`
* **Parameter Query:** `kode_wilayah`, `kode`, `periode` (ditambah `jenis` khusus PDB)
* **Skenario Pengujian:**
  1. **\[Positive\] Menghapus data berdasarkan kombinasi parameter yang ada di database:**
     * **Ekspektasi:** Status `200 OK` dan mengembalikan pesan konfirmasi penghapusan dalam format JSON valid.
  2. **\[Negative\] Menghapus kombinasi `kode_wilayah`, `kode`, dan `periode` yang tidak ditemukan:**
     * **Ekspektasi:** Mengembalikan `404 Not Found` dalam format JSON valid tanpa memicu `500 Internal Server Error`.

---

## Rekapitulasi Jumlah Request per Modul

| No | Folder / Modul | Jumlah Request | Keterangan |
| :---: | :--- | :---: | :--- |
| 1 | `Auth` | 9 | Login (Admin/Tester/Salah), Register (Sukses/Duplikat/Non-Admin), Refresh, Logout, Delete User |
| 2 | `PKRT` | 18 | Termasuk `POST Add Data` (normal & duplikat), `POST Upsert (Excel)`, dan `DELETE Data` |
| 3 | `PKP` | 18 | Termasuk `POST Add Data` (normal & duplikat), `POST Upsert (Excel)`, dan `DELETE Data` |
| 4 | `PMTB` | 18 | Termasuk `POST Add Data` (normal & duplikat), `POST Upsert (Excel)`, dan `DELETE Data` |
| 5 | `EKSIM` | 18 | Termasuk `POST Add Data` (normal & duplikat), `POST Upsert (Excel)`, dan `DELETE Data` |
| 6 | `PDB` | 15 | Tanpa `/quarter`, `/quarter/chart`, dan `/aggregated`; termasuk `upsert` Excel & `delete` |
| 7 | `PKLNPRT` | 18 | Termasuk `POST Add Data` (normal & duplikat), `POST Upsert (Excel)`, dan `DELETE Data` |
| 8 | `INVENTORI` | 18 | Termasuk `POST Add Data` (normal & duplikat), `POST Upsert (Excel)`, dan `DELETE Data` |
| **Total** | **Seluruh Koleksi** | **132** | **Mencakup Positive Case, Edge Case, dan Negative Case pada Auth & 7 Modul Data** |