# BUKTI-SUBMIT — 0-1 Knapsack Blitz (CORE-BBX v2)

Bounty: https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313
Pot $2, top 3 dibayar. Deadline patokan 11 Des 2026 05:00 WIB.
Repo (rencana parent): https://github.com/Junior-Coding-ID/0-1-knapsack-blitz

## File + sha256

- main.py (611 baris): `ec101554a3036ced824885c2db883fcab43a6eea257ff9ac496962227fa107be`
- README.md: `7da3043b1143dd7e571536e754611c85ebfcca605189ab3e6416d1b09c5722fe`
- LICENSE (MIT, baris pertama SPDX): `376c0e73a274e9dc3d43dda6ccfe0b21e707cd192150b93f4793509d9d0cf326`

main.py ditulis fresh dalam sesi ini (4 pesan tulis/append terpisah). BUKAN salinan
kode referensi organizer / kode sesi lain. Python 3.13 stdlib saja.

## Desain

CORE-BBX v2 — FASE 2 Gemini REPLACE (42/50 vs AEHS v1.1 23/50).
Arsip: `~/workspace/bounty-21h00-09des/knapsack-fase2-gemini.txt`
Share: https://share.gemini.google/krmda8XvJK0H (agungbuyuang Pro, Neon Tinggi).
FASE 1 ChatGPT (AEHS v1.1, DITOLAK): `~/workspace/bounty-21h00-09des/knapsack-fase1-chatgpt.txt`,
share https://chatgpt.com/share/6b196b54-abac-83ec-b5f2-5377257a6c9f.
Kit: `~/workspace/bounty-21h00-09des/kit-knapsack/` (RULES.txt dibaca penuh).

## Verifikasi (semua lokal, Python 3.12.3; Python 3.13.18 via uv untuk grade-local)

| Uji | Hasil |
|---|---|
| Kit ex1/ex2/ex3/p1 vs reference (byte-exact) | COCOK semua; p1 87 ms end-to-end via /input + /output sungguhan |
| 500 kasus acak kecil (n≤18) vs brute-force enumerasi | 0 gagal |
| 60 kasus medium (n≤200, W≤5000) vs slow-DP textbook | 0 gagal |
| 10 bentuk hidden test (f01–f10) disintesis dari RULES.txt vs oracle independen | COCOK semua; file terlama 63 ms lokal (cap 1.600 ms) |
| Worst-case 20 kasus × (n=1.000, W=2.000) = 40 jt sel | 81 ms; memori puncak 4,8 MB (limit 1.024 MB) |
| N=20.000, W=100 | 21 ms |
| 2× byte-identik (semua contoh + stress) | YA |
| grade-local --driver process | TIDAK BISA jalan: harness menyatakan python3.13 hanya jalan di Docker ("a python3.13 entry runs only inside Docker"); hasilnya 0/100 "no output" adalah artefak driver, BUKAN entry — end-to-end CLI manual byte-exact. Docker sedang di-install saat build (apt-get docker.io, background) — parent bisa ulangi grade-local --driver docker bila install selesai. |

## Dua bug yang ditemukan & diperbaiki saat pengujian (bukan dari desain)

1. **Fixing Lagrangean off-by-one** — ambang desain `(LB+1)·w_b` salah: bound
   terpaksa = LB masih mengizinkan solusi optimal ke arah yang "salah", sehingga
   item yang dibutuhkan optimum unik ikut ter-fix (random kecil: 3/300 gagal,
   underestimate). Perbaikan: ambang ketat `LB·w_b` (hanya fix bila bound
   terpaksa < LB secara strict). Setelah perbaikan: 0/500.
2. **U2 cabang take-b tidak valid bila `bar_W < w_b`** — `max(u2a, u2b)` dengan
   u2b=-1 membatasi optimum oleh cabang tanpa-b (trial 285: LB=291 diklaim
   "exact" padahal optimum 329 memakai b). Perbaikan: u2b hanya dipakai bila
   `bar_W ≥ w_b`; bila tidak, U2 = U0 saja.
3. **Slice DP-W growing-window** — posisi baru di-extend dengan 0 padahal
   tabel non-decreasing (nilai benar = dp[cur]); underestimate 2 poin pada
   kasus strongly correlated. Perbaikan: extend dengan `dp[cur]`.

Ketiga perbaikan sudah masuk main.py final (sha di atas) dan SELURUH suite
uji diulang setelah perbaikan terakhir (0 gagal di semua suite).

## Catatan risiko (jujur)

- Soft deadline file 0,70 dtk: hanya memotong kasus di luar 4 bound kontrak
  kit; semua kasus dalam kontrak selesai eksak jauh sebelum deadline
  (terlama 63 ms lokal vs cap 1.600 ms; grader ~4–5× lebih lambat → ~300 ms).
- Dua run harus byte-identik: preemption berbasis waktu secara teori bisa
  membuat run ke-2 berbeda bila satu run tepat menyentuh deadline — tidak
  terjadi pada kasus dalam kontrak (margin ≥5×); risiko residual dicatat di
  sini, bukan disembunyikan.
- Kecepatan final (cpu_us) diukur server pada heat; tidak ada klaim peringkat
  kecepatan — hanya klaim kebenaran eksak + margin waktu besar.
- grade-local docker BELUM berhasil dijalankan (Docker belum ter-install saat
  build selesai); parent: coba `grade-local --driver docker` setelah install
  selesai sebelum submit.

## AI yang dipakai

- FASE 1 ChatGPT Plus Belajae, GPT-6.2, upaya High (desain AEHS v1.1 — ditolak).
- FASE 2 Gemini agungbuyuang Pro, Neon Tinggi (desain CORE-BBX v2 — dipakai).
- Build + semua uji oleh subagent Muse sesi ini (main.py fresh, ≥2 pesan tulis).
