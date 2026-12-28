// Jembatan palsu untuk mode pratinjau (index.html?pratinjau). Data contoh, bukan rapat sungguhan.
// index.html?pratinjau=kosong menampilkan keadaan tanpa rapat.
(function () {
  'use strict';

  var kosong = /pratinjau=kosong/.test(location.search);
  var sambutan = /pratinjau=sambutan/.test(location.search);
  var aiMati = /pratinjau=aimati/.test(location.search);
  var pemilik = 'Pengguna 1';
  var mulaiCoba = 0;
  var diskPenuh = /pratinjau=diskpenuh/.test(location.search);
  var tanpaModel = /pratinjau=tanpamodel/.test(location.search);
  var unduhan = { aktif: false, selesai: false, galat: '', persen: 0, berkas: '' };
  var atur = { nama_pemilik: 'Pengguna 1', model_ai: 'qwen3.5:4b', model_whisper: 'large-v3-turbo-int8',
    template_bawaan: 'ringkasan-umum', proses_otomatis: true, jendela_mini: true,
    tema: /pratinjau=gelap/.test(location.search) ? 'gelap' : 'terang' };
  var sementaraMB = 141.7;
  var audioLamaDibuang = false;
  var kamus = [{ benar: 'PRK', arti: 'Pekan Raya Komunitas', salah: 'pe er ka' }, { benar: 'Dania', arti: '', salah: '' }];

  var DAFTAR_LAYANAN = [
    ['gemini', 'Gemini (Google)', 'aistudio.google.com/apikey', 'Ada jalur gratis dengan batas harian.', 'gemini-3.6-flash', 'Pada jalur gratis Google AI Studio, isi yang dikirim bisa dipakai Google untuk meningkatkan produknya.'],
    ['openai', 'OpenAI', 'platform.openai.com/api-keys', 'Berbayar sesuai pemakaian.', 'gpt-6.1-terra', ''],
    ['claude', 'Claude (Anthropic)', 'console.anthropic.com/settings/keys', 'Berbayar sesuai pemakaian.', 'claude-haiku-5-5', ''],
    ['deepseek', 'DeepSeek', 'platform.deepseek.com/api_keys', 'Berbayar, umumnya murah.', 'deepseek-flash', 'Server DeepSeek berada di Tiongkok.'],
    ['qwen', 'Qwen (Alibaba Cloud)', 'modelstudio.console.alibabacloud.com', 'Berbayar; akun baru kadang dapat kuota gratis.', 'qwen-plus', 'Alibaba Cloud memproses data di luar Indonesia.'],
    ['openrouter', 'OpenRouter', 'openrouter.ai/keys', 'Satu kunci untuk banyak model, bayar sesuai pemakaian.', 'deepseek/deepseek-chat', 'OpenRouter meneruskan isi rapat ke penyedia model yang Anda pilih.'],
    ['groq', 'Groq', 'console.groq.com/keys', 'Ada jalur gratis dengan batas.', 'llama-3.3-70b-versatile', ''],
    ['mistral', 'Mistral', 'console.mistral.ai/api-keys', 'Berbayar; ada jalur gratis terbatas.', 'mistral-small-latest', ''],
    ['lainnya', 'Layanan lain (kompatibel OpenAI)', '', 'Isi alamat dan nama model dari layanan Anda.', '', '']
  ];
  var awan = { kunci: {}, penyedia: 'lokal', setuju: {}, model: /pratinjau=modelusang/.test(location.search) ? { gemini: 'gemini-2.5-flash' } : {}, diabaikan: false, alamat: '', suara: 'lokal', suaraSetuju: {}, modelSuara: {} };
  var SUARA = [['groq', 'Groq', 'whisper-large-v3-turbo'], ['openai', 'OpenAI', 'whisper-1'], ['deepgram', 'Deepgram', 'nova-3']];
  var DEEPGRAM = { situs: 'console.deepgram.com', harga: 'Berbayar sesuai pemakaian, sekitar US$0,5 sampai 0,8 per jam rapat dua jalur (dibaca 5-12-2026). Cek harga di situs.',
    catatan: 'Simak meminta Deepgram tidak menyimpan suara dan tidak memakainya melatih model, tetapi Deepgram tetap mencatat pemakaian sekitar 90 hari. Server berada di Amerika Serikat.' };
  awan.bahasaDeepgram = 'id';
  function statusAwan() {
    var layanan = DAFTAR_LAYANAN.map(function (d) {
      return { kode: d[0], nama: d[1], situs: d[2], harga: d[3], model: awan.model[d[0]] || d[4], model_bawaan: d[4], catatan: d[5],
        ada_kunci: !!awan.kunci[d[0]], dipilih: awan.penyedia === d[0], disetujui: !!awan.setuju[d[0]], alamat: d[0] === 'lainnya' ? awan.alamat : '',
        model_usang: d[0] === 'gemini' && awan.model.gemini === 'gemini-2.5-flash' && !awan.diabaikan ? { model: 'gemini-2.5-flash', pengganti: 'gemini-3.6-flash', alasan: 'Google menghentikan model ini. Mulai 1 Desember 2026 permintaan dialihkan otomatis ke gemini-3.5-flash-lite.' } : null };
    });
    var dipilih = layanan.filter(function (x) { return x.kode === awan.penyedia; })[0];
    return { penyedia: awan.penyedia, nama_penyedia: dipilih ? dipilih.nama : 'AI di laptop', ada_kunci: !!(dipilih && dipilih.ada_kunci),
      dikonfirmasi: !!(dipilih && dipilih.disetujui), aktif: !!(dipilih && dipilih.disetujui && dipilih.ada_kunci), layanan: layanan,
      suara: { pilihan: awan.suara, aktif: awan.suara !== 'lokal' && !!awan.suaraSetuju[awan.suara] && !!awan.kunci[awan.suara],
        nama: (SUARA.filter(function (x) { return x[0] === awan.suara; })[0] || [0, 'Whisper di laptop'])[1],
        bahasa_deepgram: awan.bahasaDeepgram,
        layanan: SUARA.map(function (x) { var dg = x[0] === 'deepgram'; return { kode: x[0], nama: x[1], ada_kunci: !!awan.kunci[x[0]], disetujui: !!awan.suaraSetuju[x[0]],
          model: awan.modelSuara[x[0]] || x[2], model_bawaan: x[2], khusus_suara: dg, situs: dg ? DEEPGRAM.situs : '', harga: dg ? DEEPGRAM.harga : '', catatan: dg ? DEEPGRAM.catatan : '' }; }) } };
  }

  function isiPengaturan() {
    atur.nama_pemilik = pemilik;
    return { ok: true, nilai: Object.assign({ model_gemini: 'gemini-3.6-flash', ukuran_huruf: 'normal', kepadatan: 'nyaman', warna_aksen: 'biru', lebar_transkrip: 'normal', gaya: 'bersih', kurangi_efek: false }, atur), awan: statusAwan(), kamus: kamus.slice(), folder_rekaman: 'data\\rekaman',
      disk: diskPenuh ? { gb: 1.2, jam_rekam: 0, kurang: true } : { gb: 182.4, jam_rekam: 130, kurang: false },
      penyimpanan: { audio: audioLamaDibuang ? [] : [{ rapat_id: 1, judul: 'Persiapan PRK', tanggal: '23 Okt 2026', mb: 167.3 }],
        audio_mb: audioLamaDibuang ? 0 : 167.3, cadangan: { jumlah: 2, mb: 0.1, lebih: 0 }, sementara: { jumlah: sementaraMB ? 6 : 0, mb: sementaraMB } },
      pilihan: { template_bawaan: TEMPLATE.map(function (t) { return { kode: t[0], nama: t[1], deskripsi: t[3], cocok_untuk: t[4] }; }),
        model_ai: ['qwen3.5:4b'], model_whisper: ['large-v3-turbo-int8'] } };
  }
  var WARNA = { 'Pengguna 1': '#1F2937', 'Pembicara 1': '#9A4507' };
  var nama = { 'Pembicara 1': 'Hendro' };
  var integrasi = { obsidian: { folder: '', ada: false }, notion: { terhubung: false, judul: '' } }, obsidianAda = {}, tanyaPalsu = {};
  var SEGMEN = [
    [1, 'Pengguna 1', 'Selamat siang, hari ini kita cek persiapan acara PRK bulan depan.'],
    [6, 'Pengguna 1', 'Bagaimana kabar undangannya?'],
    [11, 'Pembicara 1', 'Undangan untuk gereja dan mitra sudah dikirim minggu lalu.'],
    [15, 'Pembicara 1', 'Sampai sekarang sudah ada 30 konfirmasi.'],
    [20, 'Pengguna 1', 'Bagus, lalu untuk materi presentasi tentang Dana Sentosa, siapa yang menyiapkan?'],
    [28, 'Pembicara 1', 'Saya yang siapkan, tetapi saya butuh data terbaru dari bagian keuangan.'],
    [34, 'Pengguna 1', 'Baik, nanti saya minta Dania mengirim datanya paling lambat hari Jumat.'],
    [42, 'Pembicara 1', 'Terima kasih, satu lagi, apakah konsumsi sudah dipesan?'],
    [47, 'Pengguna 1', 'Belum, itu kita bahas di rapat berikutnya saja.'],
    [54, 'Pembicara 1', 'Siap, saya catat sebagai hal yang belum selesai.']
  ];
  // [kode, nama, kategori, deskripsi, cocok untuk, bagian]; mengikuti konfigurasi/template/*.md
  var TEMPLATE = [
    ['ringkasan-umum', 'Ringkasan umum', 'Umum', 'Ringkasan singkat untuk rapat apa pun: inti pembicaraan, poin penting, dan tindak lanjut', ['Rapat apa pun yang butuh ringkasan cepat', 'Bila ragu memilih tipe, mulai dari sini'], ['Ringkasan', 'Poin Penting', 'Tindak Lanjut']],
    ['notulen', 'Notulen', 'Resmi', 'Notulen resmi untuk organisasi mana pun: agenda, keputusan bernomor, tabel tindak lanjut, hal yang belum jelas, dan catatan kerahasiaan', ['Rapat organisasi, yayasan, atau pengurus', 'Rapat yang notulennya diarsipkan atau ditandatangani'], ['Identitas Rapat', 'Ringkasan per Agenda', 'Keputusan', 'Tindak Lanjut', 'Hal yang Belum Jelas', 'Catatan Kerahasiaan']],
    ['rapat-proyek', 'Rapat proyek', 'Kerja tim', 'Rapat kemajuan proyek atau tim: apa yang sudah selesai, hambatan, keputusan, dan tugas berikutnya', ['Rapat mingguan tim', 'Pantauan kemajuan program atau proyek'], ['Kemajuan', 'Hambatan', 'Keputusan', 'Tindak Lanjut']],
    ['rapat-keputusan', 'Rapat pengambilan keputusan', 'Kerja tim', 'Rapat untuk memilih satu jalan dari beberapa opsi: masalahnya, opsi dan pertimbangannya, keputusan akhir, dan tugas', ['Memilih vendor, lokasi, atau tanggal acara', 'Menentukan anggaran atau jadwal'], ['Masalah yang Diputuskan', 'Opsi dan Pertimbangan', 'Keputusan', 'Tindak Lanjut']],
    ['evaluasi-retrospektif', 'Evaluasi dan retrospektif', 'Kerja tim', 'Melihat ke belakang setelah kegiatan atau periode kerja: yang berjalan baik, yang perlu diperbaiki, pelajaran, dan perbaikan berikutnya', ['Evaluasi setelah acara atau kegiatan', 'Retrospektif bulanan atau akhir proyek'], ['Berjalan Baik', 'Perlu Diperbaiki', 'Pelajaran', 'Tindak Lanjut']],
    ['curah-gagasan', 'Curah gagasan', 'Kerja tim', 'Sesi mengumpulkan ide: tujuan sesi, gagasan per tema, gagasan yang dipilih, dan langkah berikutnya', ['Merancang acara, kampanye, atau program baru', 'Mencari solusi masalah'], ['Tujuan', 'Gagasan', 'Gagasan Terpilih', 'Tindak Lanjut']],
    ['mitra-donatur', 'Pertemuan dengan mitra atau donatur', 'Hubungan eksternal', 'Pertemuan dengan pihak luar yang mendukung atau bekerja sama: minat dan kebutuhan mereka, komitmen yang disebut, pertanyaan yang harus dijawab, dan langkah berikutnya', ['Pertemuan dengan donatur atau calon donatur', 'Presentasi proposal ke pemberi dana'], ['Minat dan Kebutuhan Pihak Luar', 'Komitmen yang Disebut', 'Pertanyaan yang Perlu Dijawab', 'Tindak Lanjut']],
    ['satu-lawan-satu', 'Rapat satu lawan satu', 'Percakapan dan belajar', 'Percakapan dua orang, misalnya atasan dan staf: topik, umpan balik, dan kesepakatan', ['Percakapan atasan dengan staf', 'Sesi pendampingan atau mentoring'], ['Topik', 'Umpan Balik', 'Kesepakatan']],
    ['wawancara', 'Wawancara atau diskusi', 'Percakapan dan belajar', 'Wawancara, diskusi kelompok, atau seminar: tema utama, kutipan penting, dan tindak lanjut', ['Wawancara narasumber', 'Diskusi kelompok terarah'], ['Tema Utama', 'Kutipan Penting', 'Tindak Lanjut']],
    ['seminar-pelatihan', 'Seminar atau pelatihan', 'Percakapan dan belajar', 'Sesi belajar satu arah: materi pokok, istilah dan konsep, tanya jawab, dan hal yang perlu dipelajari sesudahnya', ['Webinar, seminar, atau kuliah umum', 'Pelatihan internal'], ['Materi Pokok', 'Istilah dan Konsep', 'Tanya Jawab', 'Tindak Lanjut']]
  ];
  var RINGKASAN = {
    notulen: [
      '# Notulen: Persiapan PRK', '',
      '## Identitas Rapat', '- Judul: Persiapan PRK', '- Tanggal: 23-10-2026', '- Peserta: Pengguna 1, Hendro', '- Durasi rekaman: 01:30', '',
      '## Ringkasan per Agenda', '### 1. Undangan', 'Undangan untuk gereja dan mitra sudah dikirim; **30 konfirmasi** masuk. [00:11]', '',
      '### 2. Materi presentasi Dana Sentosa', 'Hendro menyiapkan materi, menunggu data dari bagian keuangan. [00:28]', '',
      '## Keputusan', '1. Pembahasan konsumsi ditunda ke rapat berikutnya. [00:47]', '',
      '## Tindak Lanjut', '| No | Tugas | PIC | Tenggat | Rujukan |', '|---|---|---|---|---|',
      '| 1 | Kirim data terbaru bagian keuangan | Dania | Jumat | [00:34] |',
      '| 2 | Siapkan materi presentasi Dana Sentosa | Hendro | BELUM DITENTUKAN | [00:28] |', '',
      '## Hal yang Belum Jelas', '- Pemesanan konsumsi acara. [00:42]', '',
      '## Catatan Kerahasiaan', 'Tidak ada informasi sensitif yang teridentifikasi.'
    ].join('\n'),
    'ringkasan-umum': [
      '# Persiapan PRK', '', '## Ringkasan', 'Rapat memeriksa persiapan acara PRK: undangan, materi presentasi, dan konsumsi.', '',
      '## Poin Penting', '- Undangan sudah dikirim dengan 30 konfirmasi. [00:15]', '- Materi Dana Sentosa menunggu data keuangan. [00:28]', '',
      '## Tindak Lanjut', '- Dania: kirim data keuangan, Jumat. [00:34]'
    ].join('\n')
  };
  var MASALAH = { 'ringkasan-umum': ['Bagian "Tindak Lanjut": PIC tidak ditulis dalam format tabel.'] };

  var RAPAT = kosong ? [] : [
    { id: 2, judul: 'Rapat belum ditranskrip', tanggal: '24 Okt 2026', jam_mulai: '08.00', durasi: '00:30', status: 'Belum ditranskrip', siap: false },
    { id: 3, judul: 'Rapat mingguan (AI tertahan)', tanggal: '23 Okt 2026', jam_mulai: '14.00', durasi: '00:58', status: 'Ringkasan tertahan', siap: false },
    { id: 1, judul: 'Persiapan PRK', tanggal: '23 Okt 2026', jam_mulai: '09.30', durasi: '01:30', status: 'Ringkasan siap', siap: true }
  ];
  // Antrean palsu: rapat yang diproses selesai sekitar 8 detik (transkrip 70%, pisah 10%, ringkasan 20%)
  var LAMA_PROSES = 8000;
  var proses = { 3: { status: 'tertahan', langkah: 'ringkas', persen: 80, pesan: 'AI di laptop belum berjalan. Buka aplikasi Ollama.' } };
  var mulaiProses = {};
  var sudahDiproses = { 1: true, 3: true };

  function jam(d) { return (d < 600 ? '0' : '') + Math.floor(d / 60) + ':' + (d % 60 < 10 ? '0' : '') + (d % 60); }
  function keDetikPratinjau(waktu) {
    return String(waktu || '0').split(':').reduce(function (n, x) { return n * 60 + Number(x); }, 0);
  }
  function janji(nilai) { return new Promise(function (ok) { setTimeout(function () { ok(nilai); }, 60); }); }
  function namaDari(label) { return nama[label] || label; }
  var NAMA_LANGKAH = { transkrip: 'Mentranskrip suara', pisah: 'Memisahkan pembicara', ringkas: 'Membuat ringkasan', selesai: 'Selesai' };

  // Ringkasan dari tampilan (Tahap 5e): AI palsu "menulis" sekitar 6 detik
  var LAMA_TULIS = 6000;
  var menulis = {};  // id -> {mulai, kode}
  var dibuat = { 1: { notulen: true, 'ringkasan-umum': true } };
  var tugasSelesai = [];
  var usulan = { 1: ['Sinode Kupang', 'Dana Sentosa'] };
  var BAB = [
    { waktu: '00:01', detik: 1, judul: 'Undangan', ringkas: 'Undangan sudah dikirim; 30 konfirmasi.' },
    { waktu: '00:20', detik: 20, judul: 'Materi Dana Sentosa', ringkas: 'Hendro menyiapkan materi, menunggu data keuangan.' },
    { waktu: '00:42', detik: 42, judul: 'Konsumsi acara', ringkas: 'Belum dipesan, dibahas di rapat berikutnya.' }
  ];
  var teksUbah = {}, waktuUbah = {}, riwayatMock = {}, koreksiMock = null, urutRiwayat = 0;
  function isiMock(id, kode) { return teksUbah[id + '|' + kode] || isiRingkasan(kode); }
  function simpanRiwayat(id, kode, alasan) {
    var k = id + '|' + kode;
    (riwayatMock[k] = riwayatMock[k] || []).push({ id: ++urutRiwayat, isi: isiMock(id, kode), alasan: alasan, diganti: new Date().toISOString() });
  }
  function ringkasanMock(id, kode) {
    var ada = (dibuat[id] && dibuat[id][kode]) || (id === 2 && sudahDiproses[2] && RINGKASAN[kode]);
    if (!ada) return { ada: false };
    var k = id + '|' + kode;
    return { ada: true, isi: isiMock(id, kode), masalah: teksUbah[k] ? [] : (MASALAH[kode] || []), sumber: 'AI di laptop: qwen3.5:4b', lama: '1 menit 20 detik',
      nama_berubah: nama['Pembicara 1'] !== 'Hendro', diubah: waktuUbah[k] || '', jumlah_riwayat: (riwayatMock[k] || []).length };
  }
  function isiRingkasan(kode) {
    return RINGKASAN[kode] || ('## Ringkasan\nContoh ringkasan template ' + kode + '. [00:01]\n\n## Tindak Lanjut\n- Kirim data keuangan, PIC: Dania, tenggat: Jumat [00:34]');
  }
  function kunci(t) { return String(t).replace(/\[\d{1,2}:\d{2}(?::\d{2})?\]/g, ' ').toLowerCase().split(/\s+/).filter(Boolean).join(' ').replace(/^[\s.,;:-]+|[\s.,;:-]+$/g, ''); }

  function keadaanProses(id) {
    if (menulis[id]) {
      var g = (Date.now() - menulis[id].mulai) / LAMA_TULIS;
      if (g >= 1) {
        dibuat[id] = dibuat[id] || {};
        dibuat[id][menulis[id].kode] = true;
        delete menulis[id];
        proses[id] = { status: 'selesai', langkah: 'selesai', persen: 100, pesan: '' };
      } else {
        proses[id] = { status: 'berjalan', langkah: 'ringkas', persen: 80 + Math.round(g * 20), pesan: '', template: menulis[id].kode };
      }
    }
    if (mulaiProses[id] != null) {
      var f = Math.min(1, (Date.now() - mulaiProses[id]) / LAMA_PROSES);
      if (f >= 1) {
        delete mulaiProses[id];
        sudahDiproses[id] = true;
        proses[id] = { status: 'selesai', langkah: 'selesai', persen: 100, pesan: '' };
        RAPAT.forEach(function (r) { if (r.id === id) { r.status = 'Ringkasan siap'; r.siap = true; } });
      } else {
        var langkah = f < 0.7 ? 'transkrip' : (f < 0.8 ? 'pisah' : 'ringkas');
        proses[id] = { status: 'berjalan', langkah: langkah, persen: Math.round(f * 100), pesan: '' };
      }
    }
    var p = proses[id];
    if (!p) return null;
    return Object.assign({}, p, { mesin_transkrip: DEEPGRAM_AKTIF ? 'Deepgram (awan)' : 'Whisper (laptop)', nama_langkah: NAMA_LANGKAH[p.langkah], aktif: p.status === 'menunggu' || p.status === 'berjalan' });
  }

  var DEEPGRAM_AKTIF = true;
  var tebakanDiabaikan = {};
  var tanpaAudio = {};
  var baruSet = { 1: true };  // rapat 1 baru selesai dan belum dibuka: titik hijau di daftar
  var catatanAwan = { 1: 'Gemini gagal (Kuota harian jalur gratis Gemini habis (20 permintaan per hari untuk gemini-3.6-flash). Coba lagi sekitar 17 jam 47 menit lagi). Dipakai AI di laptop.' };

  function rapat(id) {
    var r = RAPAT.filter(function (x) { return x.id === id; })[0];
    if (!r) return null;
    var p = keadaanProses(id);
    var ada = !!sudahDiproses[id];
    var urutan = ada ? ['Pengguna 1', 'Pembicara 1'] : [];
    return Object.assign({}, r, {
      ada_transkrip: ada, jenis: '', rahasia: false, asal: 'rekam', momen: [], bab: id === 1 ? BAB : [],
      tugas_selesai: id === 1 ? tugasSelesai.slice() : [],
      bisa_diproses: true, proses: p, usulan_istilah: usulan[id] || [], ada_audio: !tanpaAudio[id],
      catatan_awan: catatanAwan[id] || '',
      transkrip_info: ada ? { label: 'Deepgram (awan)', lama: '2 menit 10 detik' } : null,
      status: p && p.aktif ? 'Diproses ' + p.persen + '%' : r.status,
      peserta: urutan.map(function (l) {
        return { label: l, nama: namaDari(l), inisial: namaDari(l).charAt(0).toUpperCase(), warna: WARNA[l],
          jumlah: SEGMEN.filter(function (s) { return s[1] === l; }).length,
          saran: l === 'Pembicara 1' && namaDari(l) === l ? { nama: 'Budi', persen: 84 } : null,
          tebakan: l === 'Pembicara 1' && !tebakanDiabaikan[id] ? { nama: 'Pak Rangga', sumber: 'panggil', bukti: 'Baik, silakan Pak Rangga.', waktu: 12, jam: '00:12', yakin: 55 } : null };
      }),
      segmen: ada ? SEGMEN.map(function (s) { return { waktu: jam(s[0]), detik: s[0], label: s[1], nama: namaDari(s[1]), warna: WARNA[s[1]], teks: s[2] }; }) : [],
      templates: TEMPLATE.map(function (t) {
        var sudahDibuat = (id === 2 && ada && !!RINGKASAN[t[0]]) || !!(dibuat[id] && dibuat[id][t[0]]);
        return { kode: t[0], nama: t[1], kategori: t[2], deskripsi: t[3], cocok_untuk: t[4], bagian: t[5], ada: sudahDibuat, disarankan: id === 2 && t[0] === 'notulen' };
      }),
      template_awal: ada && id !== 3 ? 'notulen' : 'ringkasan-umum'
    });
  }

  // Perekam palsu: waktu berjalan sungguhan, meter naik turun. ?pratinjau=tanpamik: tidak ada mikrofon
  var tanpaMik = /pratinjau=tanpamik/.test(location.search);
  var rekam = null;
  var nomorMomen = 1;
  function statusRekam() {
    if (!rekam) return { merekam: false };
    var sampai = rekam.jedaSejak || Date.now();  // waktu jeda tidak dihitung, seperti perekam asli
    var detik = (sampai - rekam.mulai - rekam.jedaTotal) / 1000;
    return { merekam: true, dijeda: !!rekam.jedaSejak, rapat_id: rekam.id, judul: rekam.judul, detik: detik, waktu: jam(Math.floor(detik)),
      level_mikrofon: rekam.jedaSejak ? 0 : 0.3 + 0.3 * Math.abs(Math.sin(detik * 2.1)),
      level_sistem: rekam.jedaSejak ? 0 : 0.2 + 0.5 * Math.abs(Math.sin(detik * 1.3)),
      mikrofon_diam: false, momen: rekam.momen.slice() };
  }

  var apiRekam = {
    info_rekam: function () {
      return janji({ judul_bawaan: 'Rapat 24-10-2026 22.30', bisa_rekam: true, jendela_mini: true, proses_otomatis: true,
        mikrofon: tanpaMik ? [] : [{ indeks: 3, nama: 'Microphone Array (bawaan laptop)' }, { indeks: 7, nama: 'Headset USB' }],
        pesan: tanpaMik ? 'Mikrofon tidak ditemukan.' : '',
        disk: diskPenuh ? { gb: 1.2, jam_rekam: 0, kurang: true } : { gb: 182.4, jam_rekam: 130, kurang: false } });
    },
    mulai_rekam: function (judul) {
      if (rekam) return janji({ ok: false, pesan: 'Rekaman lain masih berjalan' });
      rekam = { id: 4, judul: judul || 'Rapat baru', mulai: Date.now(), momen: [], jedaSejak: 0, jedaTotal: 0 };
      return janji({ ok: true, rapat_id: 4 });
    },
    jeda_rekam: function () {
      if (!rekam) return janji({ ok: false, pesan: 'Tidak sedang merekam' });
      if (!rekam.jedaSejak) rekam.jedaSejak = Date.now();
      return janji({ ok: true, dijeda: true });
    },
    lanjut_rekam: function () {
      if (!rekam) return janji({ ok: false, pesan: 'Tidak sedang merekam' });
      if (rekam.jedaSejak) { rekam.jedaTotal += Date.now() - rekam.jedaSejak; rekam.jedaSejak = 0; }
      return janji({ ok: true, dijeda: false });
    },
    status_rekam: function () { return janji(statusRekam()); },
    tandai_momen: function () {
      var s = statusRekam();
      if (!s.merekam) return janji({ ok: false, pesan: 'Tidak sedang merekam' });
      rekam.momen.push({ id: nomorMomen++, waktu: s.waktu, detik: s.detik, jenis: 'tanda', teks: '' });
      return janji({ ok: true, waktu: s.waktu, detik: s.detik });
    },
    catatan_cepat: function (teks) {
      var s = statusRekam();
      if (!s.merekam || !teks.trim()) return janji({ ok: false, pesan: 'Catatan kosong' });
      rekam.momen.push({ id: nomorMomen++, waktu: s.waktu, detik: s.detik, jenis: 'catatan', teks: teks.trim() });
      return janji({ ok: true, waktu: s.waktu, detik: s.detik });
    },
    hapus_momen: function (id) {
      if (rekam) rekam.momen = rekam.momen.filter(function (m) { return m.id !== id; });
      return janji(true);
    },
    berhenti_rekam: function () {
      if (!rekam) return janji({ ok: false, pesan: 'Tidak sedang merekam' });
      var s = statusRekam();
      RAPAT.unshift({ id: 4, judul: rekam.judul, tanggal: '24 Okt 2026', jam_mulai: '22.30', durasi: s.waktu, status: 'Belum ditranskrip', siap: false });
      rekam = null;
      mulaiProses[4] = Date.now();
      return janji({ ok: true, rapat_id: 4, durasi: s.waktu, diproses: true });
    },
    sedang_merekam: function () { return janji(!!rekam); },
    buka_mini: function () { return janji(true); },
    tutup_mini: function () { return janji(true); },
    ciutkan_mini: function () { return janji(true); },
    lebarkan_mini: function () { return janji(true); }
  };

  window.apiPratinjau = {
    // ?pratinjau=sambutan: sambutan pertama kali; ?pratinjau=aimati: Ollama mati sampai tombol Jalankan Ollama ditekan
    info_aplikasi: function () { return janji({ nama: 'Simak', versi: '0.17.0', pemilik: pemilik, sambutan: sambutan, tema: atur.tema, tampilan: atur }); },
    selesaikan_sambutan: function (baru) {
      if (!String(baru || '').trim()) return janji({ ok: false, pesan: 'Nama belum diisi.' });
      pemilik = String(baru).trim();
      sambutan = false;
      return janji({ ok: true, nama: 'Simak', versi: '0.17.0', pemilik: pemilik, sambutan: false });
    },
    mulai_coba_mikrofon: function () { mulaiCoba = Date.now(); return janji(tanpaMik ? { ok: false, pesan: 'Mikrofon tidak bisa dibuka.' } : { ok: true }); },
    level_coba_mikrofon: function () {
      var t = (Date.now() - mulaiCoba) / 1000;
      return janji({ level: t > 1 ? 0.2 + 0.3 * Math.abs(Math.sin(t * 3)) : 0, terdengar: t > 1.5 });
    },
    berhenti_coba_mikrofon: function () { return janji(null); },
    periksa_ai: function () { return janji({ keadaan: aiMati ? 'mati' : 'siap', model: 'qwen3.5:4b' }); },
    status_unduh: function () {
      return janji({ lengkap: !tanpaModel, kurang: tanpaModel ? [{ nama: 'Transkrip (Whisper)', mb: 785 }, { nama: 'Pemisah pembicara', mb: 28 }] : [],
        total_mb: 813, alamat: ['github.com', 'huggingface.co'], unduhan: Object.assign({}, unduhan) });
    },
    mulai_unduh: function () {
      unduhan = { aktif: true, selesai: false, galat: '', persen: 0, berkas: 'model.bin' };
      var t = setInterval(function () {
        unduhan.persen += 10;
        if (unduhan.persen >= 100) { clearInterval(t); unduhan = { aktif: false, selesai: true, galat: '', persen: 100, berkas: '' }; tanpaModel = false; }
      }, 300);
      return janji({ ok: true });
    },
    batal_unduh: function () { unduhan = { aktif: false, selesai: false, galat: 'Unduhan dihentikan. Tekan Unduh lagi untuk melanjutkan.', persen: unduhan.persen, berkas: '' }; return janji({ ok: true }); },
    lepaskan_ai: function () { return janji({ ok: true, pesan: 'AI dilepas dari memori.' }); },
    jalankan_ollama: function () {
      aiMati = false;
      delete proses[3];  // rapat yang tertahan dilanjutkan
      RAPAT.forEach(function (r) { if (r.id === 3) r.status = 'Belum diringkas'; });
      return new Promise(function (ok) { setTimeout(function () { ok({ keadaan: 'siap', model: 'qwen3.5:4b' }); }, 800); });
    },
    daftar_rapat: function () {
      return janji(RAPAT.map(function (r) {
        var p = keadaanProses(r.id);
        return Object.assign({}, r, { diproses: !!(p && p.aktif), status: p && p.aktif ? 'Diproses ' + p.persen + '%' : r.status,
          ringkasan: r.siap ? ['Ringkasan umum', 'Notulen'] : [], detik: keDetikPratinjau(r.durasi),
          persen: p ? p.persen : 0, baru: !!baruSet[r.id],
          perhatian: p && !p.aktif ? p.status : '',
          kalimat: r.siap ? 'Rapat sepakat memulai persiapan PRK bulan depan dan membagi tugas panitia.' : '',
          mulai_iso: r.id === 2 ? new Date().toISOString().slice(0, 16) : '2026-10-' + (20 + r.id) + 'T09:30' });
      }));
    },
    ambil_rapat: function (id) { return janji(rapat(id)); },
    ambil_ringkasan: function (id, kode) {
      var ada = (dibuat[id] && dibuat[id][kode]) || (id === 2 && sudahDiproses[2] && RINGKASAN[kode]);
      if (!ada) return janji({ ada: false });
      return janji(ringkasanMock(id, kode));
    },
    // Sunting dan koreksi ringkasan palsu: semua di memori
    sunting_ringkasan: function (id, kode, isi) {
      isi = String(isi || '').trim();
      if (!isi) return janji({ ok: false, pesan: 'Ringkasan tidak boleh kosong. Untuk membuang suntingan, pakai Riwayat.' });
      var lama = isiMock(id, kode);
      if (isi === lama) return janji(Object.assign({ ok: true, berubah: false }, ringkasanMock(id, kode)));
      simpanRiwayat(id, kode, 'sebelum disunting');
      teksUbah[id + '|' + kode] = isi; waktuUbah[id + '|' + kode] = new Date().toISOString();
      return janji(Object.assign({ ok: true, berubah: true }, ringkasanMock(id, kode)));
    },
    riwayat_ringkasan: function (id, kode) { return janji({ ok: true, riwayat: (riwayatMock[id + '|' + kode] || []).slice().reverse().map(function (v) {
      return { id: v.id, alasan: v.alasan, diganti: v.diganti, awal: v.isi.replace(/\s+/g, ' ').slice(0, 140) }; }) }); },
    kembalikan_ringkasan: function (id, kode, rid) {
      var v = (riwayatMock[id + '|' + kode] || []).filter(function (x) { return x.id === rid; })[0];
      if (!v) return janji({ ok: false, pesan: 'Versi itu tidak ditemukan.' });
      simpanRiwayat(id, kode, 'sebelum dikembalikan ke versi lama');
      teksUbah[id + '|' + kode] = v.isi; waktuUbah[id + '|' + kode] = new Date().toISOString();
      return janji(Object.assign({ ok: true }, ringkasanMock(id, kode)));
    },
    mulai_koreksi_ringkasan: function (id, kode, instruksi) {
      instruksi = String(instruksi || '').trim();
      if (instruksi.length < 8) return janji({ ok: false, pesan: 'Tulis koreksinya dengan kalimat yang jelas, misalnya: Kegiatan berlangsung 29 November sampai 20 Desember.' });
      koreksiMock = { mulai: Date.now(), id: id, kode: kode, instruksi: instruksi, usulan: null };
      return janji({ ok: true });
    },
    status_koreksi_ringkasan: function () {
      var k = koreksiMock;
      if (!k) return janji({ aktif: false, rapat_id: null, kode: null, teks: '', galat: '', ada_usulan: false, perubahan: [], masalah_baru: [] });
      if (!k.dibatalkan && Date.now() - k.mulai < 2500) return janji({ aktif: true, rapat_id: k.id, kode: k.kode, teks: '', galat: '', ada_usulan: false, perubahan: [], masalah_baru: [] });
      if (k.dibatalkan) return janji({ aktif: false, rapat_id: k.id, kode: k.kode, teks: '', galat: 'Koreksi dibatalkan.', ada_usulan: false, perubahan: [], masalah_baru: [] });
      var lama = isiMock(k.id, k.kode), baru = lama.replace(/Tindak Lanjut/, 'Tindak Lanjut').replace(/\[(\d\d:\d\d)\]/, '[$1] (diperbaiki sesuai koreksi)');
      k.usulan = baru;
      return janji({ aktif: false, rapat_id: k.id, kode: k.kode, teks: '', galat: '', ada_usulan: true,
        perubahan: [{ jenis: 'ubah', sebelum: lama.split('\n').filter(function (b) { return /\[\d\d:\d\d\]/.test(b); })[0] || lama.split('\n')[0],
          sesudah: baru.split('\n').filter(function (b) { return /diperbaiki/.test(b); })[0] || baru.split('\n')[0] }],
        masalah_baru: [] });
    },
    batalkan_koreksi_ringkasan: function () { if (koreksiMock) { if (koreksiMock.usulan) koreksiMock = null; else koreksiMock.dibatalkan = true; } return janji(true); },
    terapkan_koreksi_ringkasan: function (id, kode, instruksi) {
      if (!koreksiMock || !koreksiMock.usulan) return janji({ ok: false, pesan: 'Tidak ada usulan koreksi untuk ringkasan ini.' });
      simpanRiwayat(id, kode, 'sebelum koreksi AI: ' + instruksi);
      teksUbah[id + '|' + kode] = koreksiMock.usulan; waktuUbah[id + '|' + kode] = new Date().toISOString();
      koreksiMock = null;
      return janji(Object.assign({ ok: true }, ringkasanMock(id, kode)));
    },
    proses_rapat: function (id) { mulaiProses[id] = Date.now(); return janji(keadaanProses(id)); },
    buat_ringkasan: function (id, kode) { menulis[id] = { mulai: Date.now(), kode: kode }; return janji(keadaanProses(id)); },
    teks_sementara: function (id) {
      if (!menulis[id]) return janji('');
      var isi = isiRingkasan(menulis[id].kode);
      var g = Math.min(1, (Date.now() - menulis[id].mulai) / LAMA_TULIS);
      return janji(isi.slice(0, Math.floor(isi.length * g)));
    },
    tandai_tugas: function (id, teks, selesai) {
      var k = kunci(teks);
      tugasSelesai = tugasSelesai.filter(function (x) { return x !== k; });
      if (selesai) tugasSelesai.push(k);
      return janji(tugasSelesai.slice().sort());
    },
    tambah_istilah: function (id, teks) {
      usulan[id] = (usulan[id] || []).filter(function (u) { return u !== teks; });
      return janji({ ok: true, ditambah: true, istilah: teks });
    },
    status_proses: function (id) { return janji(id == null ? [] : keadaanProses(id)); },
    batalkan_proses: function (id) {
      delete mulaiProses[id];
      proses[id] = Object.assign({}, proses[id], { status: 'dibatalkan', pesan: 'Dibatalkan pengguna' });
      return janji(keadaanProses(id));
    },
    ulangi_proses: function (id) {
      if (id === 3) { delete proses[3]; RAPAT.forEach(function (r) { if (r.id === 3) r.status = 'Belum diringkas'; }); }
      else mulaiProses[id] = Date.now();
      return janji(keadaanProses(id));
    },
    peta_pikiran: function (id) {
      var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 140" width="640" height="140" font-family="Arial" font-size="13"><rect width="640" height="140" fill="#FFFFFF"/><rect x="24" y="50" width="190" height="40" rx="8" fill="#1D4ED8"/><text x="36" y="75" fill="#FFFFFF" font-weight="600">Rapat contoh</text><path d="M214,70 C260,70 260,70 304,70" stroke="#9AA5B8" fill="none"/><rect x="304" y="50" width="230" height="40" rx="8" fill="#E8EEFD" stroke="#1D4ED8"/><text x="316" y="75" font-weight="600">Pembukaan  [00:00]</text></svg>';
      return janji({ ada: !!sudahDiproses[id], svg: svg, lebar: 640, tinggi: 140, cabang: 1 });
    },
    simpan_peta: function () { return janji({ ok: true, nama: 'Peta-contoh.png' }); },
    abaikan_tebakan: function (id) { tebakanDiabaikan[id] = true; return janji(rapat(id)); },
    tebak_nama: function (id) { delete tebakanDiabaikan[id]; return janji(rapat(id)); },
    atur_nama: function (id, label, baru) { nama[label] = baru.trim() || label; return janji(rapat(id)); },
    teks_transkrip: function () { return janji(SEGMEN.map(function (s) { return '[' + jam(s[0]) + '] ' + namaDari(s[1]) + ': ' + s[2]; }).join('\n')); },
    teks_paket: function () { return janji('PERINTAH TEMPLATE\n\nTRANSKRIP\n...'); },
    buka_folder: function () { return janji(false); },
    cari: function (kata) {
      var istilah = String(kata || '').toLowerCase().split(/\s+/).filter(Boolean);
      var semua = SEGMEN.map(function (s) { return s[2].toLowerCase(); }).join('\n') + '\ntindak lanjut';
      if (!sudahDiproses[1] || String(kata || '').trim().length < 2 || !istilah.every(function (k) { return semua.indexOf(k) >= 0; })) return janji([]);
      var cocok = SEGMEN.filter(function (s) { return istilah.some(function (k) { return s[2].toLowerCase().indexOf(k) >= 0; }); });
      if (!cocok.length) return janji([{ rapat_id: 1, jumlah: 0, waktu: '', cuplikan: 'Tindak lanjut' }]);
      return janji([{ rapat_id: 1, jumlah: cocok.length, waktu: jam(cocok[0][0]), cuplikan: cocok[0][2] }]);
    },
    status_awan: function () { return janji(statusAwan()); },
    status_integrasi: function () { return janji(JSON.parse(JSON.stringify(integrasi))); },
    pilih_folder_obsidian: function () { integrasi.obsidian = { folder: 'D:\\Catatan\\Vault', ada: true }; return janji(Object.assign({ ok: true }, integrasi)); },
    lupakan_folder_obsidian: function () { integrasi.obsidian = { folder: '', ada: false }; return janji(Object.assign({ ok: true }, integrasi)); },
    hubungkan_notion: function (token) {
      if (String(token || '').length < 20) return janji({ ok: false, pesan: 'Token tampak tidak lengkap. Salin ulang seluruhnya dari Notion.' });
      integrasi.notion = { terhubung: true, judul: 'Notulen Contoh' };
      return janji(Object.assign({ ok: true }, integrasi));
    },
    putuskan_notion: function () { integrasi.notion = { terhubung: false, judul: '' }; return janji(Object.assign({ ok: true }, integrasi)); },
    simpan_obsidian: function (id, kode, cara) {
      if (!integrasi.obsidian.folder) return janji({ ok: false, perlu_folder: true, pesan: 'Pilih folder Obsidian dulu di Pengaturan, bagian Obsidian dan Notion.' });
      if (obsidianAda[id] && !cara) return janji({ ok: false, konfirmasi: 'ada', nama: 'Rapat contoh.md' });
      obsidianAda[id] = true;
      return janji({ ok: true, nama: cara === 'salinan' ? 'Rapat contoh (2).md' : 'Rapat contoh.md' });
    },
    kirim_notion: function () { return janji({ ok: true }); },
    buka_halaman_notion: function () { return janji({ ok: true }); },
    mulai_tanya: function (id, teks, semua) {
      if (String(teks || '').trim().length < 4) return janji({ ok: false, pesan: 'Tulis pertanyaannya dulu.' });
      tanyaPalsu = { mulai: Date.now(), teks: teks, semua: semua, id: id, batal: false };
      return janji({ ok: true });
    },
    batalkan_tanya: function () { tanyaPalsu.batal = true; return janji(true); },
    status_tanya: function () {
      var aktif = !tanyaPalsu.batal && Date.now() - tanyaPalsu.mulai < 1500;
      return janji({ aktif: aktif, pertanyaan: tanyaPalsu.teks, teks: aktif ? 'Jawaban contoh sedang ditulis' : '', galat: tanyaPalsu.batal ? 'Dibatalkan.' : '',
        hasil: aktif || tanyaPalsu.batal ? null : { jawaban: 'Ini jawaban contoh dari data pratinjau [S1]. Bagian kedua diambil dari ringkasan [S2].', rujukan: [1, 2], tanpa_rujukan: false,
          rahasia_dilewati: tanyaPalsu.semua ? 1 : 0, awan: false,
          sumber: [{ nomor: 1, rapat_id: 1, judul: 'Persiapan PRK', waktu: jam(SEGMEN[1][0]) }, { nomor: 2, rapat_id: 1, judul: 'Persiapan PRK', waktu: '' }] } });
    },
    uji_notifikasi: function () { return janji({ ok: true, pesan: 'Notifikasi uji dikirim ke Windows.' }); },
    ganti_model_usang: function (kode) { awan.model[kode] = 'gemini-3.6-flash'; return janji(Object.assign({ ok: true }, statusAwan())); },
    abaikan_model_usang: function () { awan.diabaikan = true; return janji(Object.assign({ ok: true }, statusAwan())); },
    info_perangkat: function () {
      return janji({ ok: true, kecepatan_lokal: 11.4, thread_whisper: 4,
        spek: { sistem: 'Windows 11', cpu: 'Prosesor Contoh', cpu_logis: 8, ram_gb: 16, ram_tersedia_gb: 7.2, gpu: [{ nama: 'Grafis Terpadu Contoh', vram_gb: null }], disk_bebas_gb: 182.4 },
        saran: [{ kode: 'mode_cepat', tingkat: 'saran', judul: 'Aktifkan mode cepat untuk transkrip', isi: 'RAM laptop ini terbatas. Mode cepat sekitar 30% lebih cepat dengan sekitar satu kata lebih banyak salah per seratus kata.', atur: { mode_cepat: true } },
          { kode: 'ai_cepat', tingkat: 'info', judul: 'AI laptop cukup cepat: 11,4 token per detik', isi: 'Satu ringkasan sekitar satu menit.' }],
        pemakaian: [{ sumber: 'lokal', layanan: 'lokal', model: 'qwen3.5:4b', panggilan: 12, token_masuk: 61200, token_keluar: 8400, detik: 740, token_per_detik: 11.4 },
          { sumber: 'awan', layanan: 'gemini', model: 'gemini-3.6-flash', panggilan: 3, token_masuk: 18100, token_keluar: 2100, detik: 38, token_per_detik: 55.3 }] });
    },
    tandai_dilihat: function (id) { delete baruSet[id]; return janji(true); },
    tutup_catatan_awan: function (id) { delete catatanAwan[id]; return janji(true); },
    ambil_pengaturan: function () { return janji(isiPengaturan()); },
    // Penyedia awan palsu: kunci hanya di variabel ini (tidak ke mana-mana)
    simpan_kunci: function (kode, nilai) {
      if (String(nilai || '').length < 20) return janji({ ok: false, pesan: 'Kunci tampak tidak lengkap. Salin ulang seluruhnya dari situs layanan.' });
      awan.kunci[kode] = true;
      return janji(Object.assign({ ok: true }, statusAwan()));
    },
    hapus_kunci: function (kode) {
      delete awan.kunci[kode];
      if (awan.penyedia === kode) awan.penyedia = 'lokal';
      if (awan.suara === kode) awan.suara = 'lokal';
      return janji(Object.assign({ ok: true }, statusAwan()));
    },
    pilih_penyedia: function (kode, konfirmasi) {
      if (kode === 'lokal') { awan.penyedia = 'lokal'; return janji(Object.assign({ ok: true }, statusAwan())); }
      var d = statusAwan().layanan.filter(function (x) { return x.kode === kode; })[0];
      if (!awan.kunci[kode]) return janji({ ok: false, pesan: 'Simpan kunci ' + d.nama + ' dulu.' });
      if (!konfirmasi && !awan.setuju[kode]) return janji({ ok: false, perlu_konfirmasi: true, nama: d.nama });
      awan.penyedia = kode; awan.setuju[kode] = true;
      return janji(Object.assign({ ok: true }, statusAwan()));
    },
    atur_model_layanan: function (kode, model) { awan.model[kode] = model; return janji(Object.assign({ ok: true }, statusAwan())); },
    atur_alamat_lainnya: function (alamat) {
      if (!/^https:\/\/[a-z0-9.-]+\.[a-z]{2,}/i.test(alamat || '')) return janji({ ok: false, pesan: 'Alamat harus diawali https:// dan berupa nama situs, bukan alamat IP atau komputer lokal.' });
      awan.alamat = alamat; delete awan.setuju.lainnya; if (awan.penyedia === 'lainnya') awan.penyedia = 'lokal';
      return janji(Object.assign({ ok: true }, statusAwan()));
    },
    pilih_transkrip: function (kode, konfirmasi) {
      if (kode === 'lokal') { awan.suara = 'lokal'; return janji(Object.assign({ ok: true }, statusAwan())); }
      var d = SUARA.filter(function (x) { return x[0] === kode; })[0];
      if (!awan.kunci[kode]) return janji({ ok: false, pesan: 'Simpan kunci ' + d[1] + ' dulu (' + (kode === 'deepgram' ? 'di kolom kunci pada blok ini' : 'di Penyedia ringkasan') + ').' });
      if (!konfirmasi && !awan.suaraSetuju[kode]) return janji({ ok: false, perlu_konfirmasi: true, nama: d[1] });
      awan.suara = kode; awan.suaraSetuju[kode] = true;
      return janji(Object.assign({ ok: true }, statusAwan()));
    },
    atur_bahasa_suara: function (bahasa) {
      if (bahasa !== 'id' && bahasa !== 'multi') return janji({ ok: false, pesan: 'Bahasa tidak dikenal.' });
      awan.bahasaDeepgram = bahasa;
      return janji(Object.assign({ ok: true }, statusAwan()));
    },
    atur_model_suara: function (kode, model) { awan.modelSuara[kode] = model; return janji(Object.assign({ ok: true }, statusAwan())); },
    uji_suara: function (kode) { return new Promise(function (ok) { setTimeout(function () { ok({ ok: true, pesan: 'Terhubung ke ' + kode + ' untuk transkrip.' }); }, 600); }); },
    buat_cadangan_data: function () { return janji({ ok: true, nama: 'Cadangan-Simak.zip', jumlah_rapat: 3, ukuran_mb: 0.4 }); },
    pilih_cadangan: function () { return janji({ ok: true, jumlah_rapat: 3, dibuat: '2026-11-05T18:00:00' }); },
    pulihkan_cadangan: function () { return janji({ ok: true, jumlah_rapat: 3 }); },
    pilih_data_lama: function () { return janji({ ok: true, baru: 4, dilewati: 0, audio_mb: 1480 }); },
    pindahkan_data_lama: function () { return janji({ ok: true, baru: 4, dilewati: 0, audio_mb: 1480 }); },
    periksa_nama: function () {
      return janji({ ok: true, kandidat: [
        { teks: 'Sinot Kupang', jumlah: 2, alasan: ['mirip kamus: Sinode Kupang'], cuplikan: 'sepakat mengundang Sinot Kupang untuk rapat berikutnya', saran: [] },
        { teks: 'Yayasan Karya Nusantara', jumlah: 3, alasan: ['belum ada di kamus'], cuplikan: 'Dana dari Yayasan Karya Nusantara diserahkan bulan depan', saran: [] },
        { teks: 'Marlinie Rumengan', jumlah: 1, alasan: ['belum ada di kamus'], cuplikan: 'dihubungi oleh Marlinie Rumengan kemarin', saran: ['Marlini Rumengan'] }] });
    },
    salin_lengkap: function (id, kode, koreksi) {
      var n = Object.keys(koreksi || {}).length;
      return janji({ ok: true, teks: '*Persiapan PRK*\n23 Okt 2026 · 09.30 · 01:30\nPeserta: Hendro\n\n*Keputusan*\n• Contoh\n', kata: 1240, dikoreksi: n });
    },
    buka_situs: function () { return janji(true); },
    uji_koneksi: function (kode) {
      return new Promise(function (ok) { setTimeout(function () { ok({ ok: true, pesan: 'Terhubung ke ' + kode + '. Model menjawab: siap' }); }, 600); });
    },
    // Potongan suara palsu: nada pendek 2 detik, supaya pemutar bisa dicoba tanpa rekaman
    potong_audio: function (id, detik) {
      var laju = 8000, n = laju * 2, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
      function teks(o, s) { for (var i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); }
      teks(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); teks(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true);
      v.setUint16(22, 1, true); v.setUint32(24, laju, true); v.setUint32(28, laju * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
      teks(36, 'data'); v.setUint32(40, n * 2, true);
      for (var i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.sin(i / 8) * 3000, true);
      var biner = ''; new Uint8Array(buf).forEach(function (b) { biner += String.fromCharCode(b); });
      return janji({ ok: true, mulai: detik, lama: 2, habis: detik > 60, data: 'data:audio/wav;base64,' + btoa(biner) });
    },
    ubah_teks_segmen: function (id, i, teks) {
      teks = String(teks || '').trim();
      if (!teks) return janji({ ok: false, pesan: 'Kalimat tidak boleh kosong.' });
      var lama = SEGMEN[i][2];
      SEGMEN[i][2] = teks;
      return janji({ ok: true, rapat: rapat(id), usul: /Dania/.test(teks) && !/Dania/.test(lama) ? { benar: 'Dania', salah: 'Danya' } : null });
    },
    bersihkan_sementara: function () {
      var mb = sementaraMB;
      sementaraMB = 0;
      return janji(Object.assign(isiPengaturan(), { dibuang: mb ? 6 : 0, dibuang_mb: mb }));
    },
    hapus_audio_lama: function (hari, coba) {
      var calon = hari <= 90 && !audioLamaDibuang ? { jumlah: 1, mb: 167.3 } : { jumlah: 0, mb: 0 };
      if (!coba) audioLamaDibuang = true;
      return janji(Object.assign(coba ? { ok: true } : isiPengaturan(), calon));
    },
    simpan_pengaturan: function (ubah) {
      if ('nama_pemilik' in ubah) {
        if (!String(ubah.nama_pemilik).trim()) return janji({ ok: false, pesan: 'Isian tidak boleh kosong.' });
        pemilik = String(ubah.nama_pemilik).trim();
      }
      Object.assign(atur, ubah);
      return janji(isiPengaturan());
    },
    simpan_istilah: function (benar, arti, salah, lama) {
      benar = String(benar || '').trim();
      if (!benar) return janji({ ok: false, pesan: 'Penulisan yang benar belum diisi.' });
      var lain = kamus.filter(function (i) { return !lama || i.benar !== lama; });
      if (lain.some(function (i) { return i.benar.toLowerCase() === benar.toLowerCase(); })) return janji({ ok: false, pesan: "'" + benar + "' sudah ada di kamus." });
      var baru = { benar: benar, arti: String(arti || '').trim(), salah: String(salah || '').trim() };
      var i = lama ? kamus.findIndex(function (x) { return x.benar === lama; }) : -1;
      if (i >= 0) kamus[i] = baru; else kamus.push(baru);
      return janji(isiPengaturan());
    },
    hapus_istilah: function (benar) {
      kamus = kamus.filter(function (i) { return i.benar !== benar; });
      return janji(isiPengaturan());
    },
    // Impor dan ekspor palsu: tanpa jendela pilih file
    impor_rekaman: function () {
      var id = Math.max.apply(null, RAPAT.map(function (r) { return r.id; }).concat([0])) + 1;
      RAPAT.unshift({ id: id, judul: 'Rapat mitra 21 10', tanggal: '21 Okt 2026', jam_mulai: '10.00', durasi: '42:10', status: 'Belum ditranskrip', siap: false });
      return janji({ ok: true, rapat_id: id, durasi: '42:10', diproses: false, momen: 2 });
    },
    ekspor: function (id, kode, bentuk) {
      var r = RAPAT.filter(function (x) { return x.id === id; })[0];
      return janji({ ok: true, nama: 'Notulen-' + r.judul.replace(/[^\w]+/g, '-') + '-23-10-2026.' + bentuk });
    },
    ganti_judul: function (id, judul) {
      judul = String(judul || '').trim();
      if (!judul) return janji({ ok: false, pesan: 'Judul belum diisi.' });
      RAPAT.forEach(function (r) { if (r.id === id) r.judul = judul; });
      return janji({ ok: true, rapat: rapat(id) });
    },
    hapus_audio: function (id) { tanpaAudio[id] = true; return janji({ ok: true, rapat: rapat(id) }); },
    hapus_rapat: function (id) {
      RAPAT = RAPAT.filter(function (r) { return r.id !== id; });
      return janji({ ok: true });
    },
    kecilkan: function () { return janji(null); },
    perbesar: function () { return janji(null); },
    tutup: function () { return janji(null); }
  };
  Object.assign(window.apiPratinjau, apiRekam);

  // Mesin transkrip tiruan. ?pratinjau=mesinsiap: model sudah ada; ?pratinjau=tanpagpu: tanpa GPU Intel; ?pratinjau=tanpapaket: komponen belum terpasang
  var adaGpu = !/pratinjau=tanpagpu/.test(location.search), adaPaket = !/pratinjau=tanpapaket/.test(location.search);
  var mesin = { pilihan: 'cpu', model_ada: /pratinjau=mesinsiap/.test(location.search), unduhan: { aktif: false, persen: 0, berkas: '', galat: '' }, timer: null, uji: { aktif: false, tahap: '', hasil: null, durasi: 0, galat: '' } };
  function infoMesin() {
    return { ok: true, pilihan: mesin.pilihan, paket: adaPaket, model_ada: mesin.model_ada, model_mb: 828, alamat: 'huggingface.co',
      perangkat: adaPaket ? [{ kode: 'CPU', nama: 'Intel(R) Core(TM) Ultra 7 155H' }].concat(adaGpu ? [{ kode: 'GPU', nama: 'Intel(R) Arc(TM) Graphics' }] : []) : [],
      unduhan: Object.assign({}, mesin.unduhan), ada_gpu: adaPaket && adaGpu, siap_gpu: adaPaket && adaGpu && mesin.model_ada, uji: Object.assign({}, mesin.uji) };
  }
  Object.assign(window.apiPratinjau, {
    info_mesin: function () { return janji(infoMesin()); },
    status_unduh_mesin: function () { return janji(infoMesin()); },
    pilih_mesin: function (kode) {
      var i = infoMesin();
      if (kode === 'openvino-gpu' && !i.siap_gpu) return janji({ ok: false, pesan: !i.paket ? 'Komponen mesin cepat belum terpasang di Simak ini.' : !i.ada_gpu ? 'GPU yang didukung tidak ditemukan di laptop ini.' : 'Unduh modelnya dulu.' });
      mesin.pilihan = kode;
      return janji(infoMesin());
    },
    mulai_unduh_mesin: function () {
      if (mesin.unduhan.aktif) return janji({ ok: false });
      mesin.unduhan = { aktif: true, persen: 0, berkas: 'openvino_encoder_model.bin', galat: '' };
      mesin.timer = setInterval(function () {
        mesin.unduhan.persen += 7;
        if (mesin.unduhan.persen >= 100) { clearInterval(mesin.timer); mesin.unduhan = { aktif: false, persen: 100, berkas: '', galat: '' }; mesin.model_ada = true; }
      }, 500);
      return janji({ ok: true });
    },
    mulai_uji_mesin: function () {
      if (mesin.uji.aktif) return janji({ ok: false, pesan: 'Pengujian sedang berjalan.' });
      mesin.uji = { aktif: true, tahap: 'Menguji Standar (CPU)', hasil: null, durasi: 0, galat: '' };
      setTimeout(function () { mesin.uji.tahap = 'Menguji Cepat (GPU Intel)'; }, 1500);
      setTimeout(function () {
        var siap = adaPaket && adaGpu && mesin.model_ada;
        mesin.uji = { aktif: false, tahap: '', durasi: 44.8, galat: '', hasil: [{ mesin: 'cpu', nama: 'Standar (CPU)', muat: 1.4, proses: 13.2, kali: 3.4, beda: null }].concat(
          siap ? [{ mesin: 'openvino-gpu', nama: 'Cepat (GPU Intel)', muat: 6.1, proses: 3.9, kali: 11.5, beda: 11.2 }] : []) };
      }, 3500);
      return janji({ ok: true });
    },
    batal_unduh_mesin: function () {
      clearInterval(mesin.timer);
      mesin.unduhan = { aktif: false, persen: 0, berkas: '', galat: 'Unduhan dihentikan. Tekan Unduh lagi untuk melanjutkan.' };
      return janji(true);
    }
  });
})();