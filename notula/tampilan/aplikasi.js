// Tampilan Simak. Data diambil lewat jembatan Python (window.pywebview.api).
// Buka index.html?pratinjau untuk mencoba tampilan dengan data contoh (pratinjau.js).
(function () {
  'use strict';

  var api = null;
  var MINI = !!window.SIMAK_MINI;  // jendela mini saat merekam (mini.html)
  var keadaan = {
    layar: 'rapat', rekam: null, rekamAktif: false, modal: null, infoRekam: null, jenisRekam: 'campuran',
    info: { nama: 'Simak', pemilik: '' },
    daftar: [], pilih: null, rapat: null,
    tab: 'ringkasan', template: null, ringkasan: null,
    tanya: { teks: '', semua: false, fase: 'isi', hasil: null, galat: '' },  // teks yang diketik dan jawaban terakhir
    sunting: null, koreksi: null, riwayat: null,  // sunting/koreksi/riwayat ringkasan; masing-masing mencatat `kunci` (rapat|template)
    transkripBuka: false, sorot: -1,
    sidebar: 'buka', melayang: false, besar: false, cari: '', paksaBuka: false
  };
  var LEBAR_MINIMUM_BERDAMPINGAN = 1100;

  // Transkrip terbuka di jendela sempit: panel kiri mengecil sendiri supaya ringkasan tetap lega.
  // Pilihan pengguna (semat) tidak diubah; panel kembali seperti semula saat transkrip ditutup.
  function sempitOtomatis() {
    var lebar = window.innerWidth / skala;
    // Jendela sempit (misalnya di-Snap setengah layar): panel kiri jadi ikon saja
    if (lebar < LEBAR_SEMPIT && !keadaan.paksaBuka) return true;
    return keadaan.transkripBuka && !!keadaan.rapat && keadaan.rapat.ada_transkrip &&
      lebar < LEBAR_MINIMUM_BERDAMPINGAN && !keadaan.paksaBuka;
  }
  var LEBAR_SEMPIT = 900;

  // Ukuran tampilan: Ctrl +, Ctrl -, Ctrl 0, atau Ctrl sambil memutar roda mouse

  var TINGKAT_SKALA = [0.75, 0.8, 0.9, 1, 1.1, 1.25, 1.5];
  var skala = 1;

  function terapkanSkala(baru, simpan) {
    skala = Math.min(1.5, Math.max(0.75, Number(baru) || 1));
    document.documentElement.style.setProperty('--skala', skala);
    var angka = document.getElementById('angkaSkala');
    if (angka) {
      var persen = Math.round(skala * 100) + '%';
      angka.textContent = persen;
      angka.setAttribute('aria-label', 'Ukuran tampilan ' + persen + ', klik untuk kembali ke 100 persen');
      angka.parentNode.classList.toggle('bukan-asli', skala !== 1);
    }
    if (simpan && api && api.simpan_pengaturan) api.simpan_pengaturan({ skala_tampilan: skala });
    if (api && keadaan.info) gambarSidebar();  // panel kiri menyempit otomatis bila tampilan jadi lebih lebar dari layar
  }

  function geserSkala(arah) {
    var i = TINGKAT_SKALA.indexOf(skala);
    if (i < 0) i = TINGKAT_SKALA.indexOf(1);
    var baru = TINGKAT_SKALA[Math.min(TINGKAT_SKALA.length - 1, Math.max(0, i + arah))];
    if (baru !== skala) terapkanSkala(baru, true);
  }

  // Pembantu

  function aman(teks) {
    return String(teks == null ? '' : teks)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function keDetik(waktu) {
    var bagian = waktu.split(':').map(Number);
    return bagian.reduce(function (total, n) { return total * 60 + n; }, 0);
  }

  var ikon = {
    // Tanda Simak: huruf S tulisan tangan di kotak teal, dimuat dari simak-tanda.svg (satu sumber untuk aplikasi, tab, dan ikon exe)
    logo: '<img src="simak-tanda.svg" alt="" aria-hidden="true">',
    panel: function (d) { return '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/><path d="' + d + '"/></svg>'; },
    cari: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
    putar: '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4.5v15l13-7.5z"/></svg>',
    jeda: '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="4.5" width="4" height="15" rx="1"/><rect x="14" y="4.5" width="4" height="15" rx="1"/></svg>',
    turun: '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>',
    awan: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 18a4 4 0 0 1-.6-7.96A6 6 0 0 1 18 9.5a4.25 4.25 0 0 1-.5 8.5z"/></svg>',
    bulan: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>',
    matahari: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
    pensil: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/></svg>',
    impor: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5"/><path d="M4 17v3h16v-3"/></svg>',
    gir: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/></svg>',
    gembok: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>',
    centang: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>',
    silang: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    transkrip: function (buka) {
      return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>' +
        (buka ? '<path d="M15 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4z" fill="currentColor" stroke="none"/>' : '') + '</svg>';
    }
  };

  var pewaktuPemberitahuan = null;
  function beriTahu(teks) {
    var kotak = document.getElementById('pemberitahuan');
    kotak.innerHTML = '<span>' + aman(teks) + '</span><button type="button" data-aksi="tutupPemberitahuan">Tutup</button>';
    kotak.hidden = false;
    clearTimeout(pewaktuPemberitahuan);
    pewaktuPemberitahuan = setTimeout(function () { kotak.hidden = true; }, 6000);
  }

  // Cara lama lewat kotak teks tersembunyi; dipakai bila clipboard modern tidak ada atau menolak (misalnya jendela tidak fokus)
  function salinCadangan(teks) {
    var area = document.createElement('textarea');
    area.value = teks;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    var berhasil = false;
    try { berhasil = document.execCommand('copy'); } catch (e) { berhasil = false; }
    document.body.removeChild(area);
    return berhasil ? Promise.resolve() : Promise.reject(new Error('Penyalinan ditolak'));
  }

  // Hanya berhasil (resolve) bila benar-benar tersalin, jadi pesan "disalin" tidak muncul palsu. Bila gagal: pesan galat, lalu berhenti.
  function salinKeClipboard(teks) {
    var coba = navigator.clipboard && window.isSecureContext
      ? navigator.clipboard.writeText(teks).catch(function () { return salinCadangan(teks); })
      : salinCadangan(teks);
    return coba.catch(function () {
      beriTahu('Penyalinan ditolak. Klik di dalam Simak, lalu coba lagi.');
      return new Promise(function () {});
    });
  }

  function jumlahKata(teks) { return teks.split(/\s+/).filter(Boolean).length; }

  // Markdown ringkasan menjadi kartu per bagian

  function ubahBaris(teks) {
    return aman(teks)
      .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
      .replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s.,;:!?)]|$)/g, '$1<i>$2</i>')
      .replace(/\[(\d{1,2}:\d{2}(?::\d{2})?)\]/g,
        '<button type="button" class="waktu" data-aksi="lompat" data-waktu="$1" title="Lihat kalimat aslinya di transkrip">$1</button>')
      .replace(/BELUM DITENTUKAN/g, '<span class="belum-ditentukan">BELUM DITENTUKAN</span>');
  }

  function selTabel(baris) {
    return baris.trim().replace(/^\||\|$/g, '').split('|').map(function (s) { return s.trim(); });
  }

  // Sama dengan penyimpanan.kunci_tugas: centang dikenali dari teks tugas tanpa rujukan waktu
  function kunciTugas(teks) {
    return String(teks || '').replace(/\[\d{1,2}:\d{2}(?::\d{2})?\]/g, ' ').toLowerCase()
      .split(/\s+/).filter(Boolean).join(' ').replace(/^[\s.,;:-]+|[\s.,;:-]+$/g, '');
  }

  function kotakCentang(teks, selesai) {
    var sudah = selesai.has(kunciTugas(teks));
    return '<button type="button" class="kotak-centang' + (sudah ? ' sudah' : '') + '" data-aksi="centangTugas" data-teks="' +
      aman(teks) + '" aria-pressed="' + sudah + '" aria-label="' + (sudah ? 'Batalkan tanda selesai' : 'Tandai selesai') + '">' +
      (sudah ? '&#10003;' : '') + '</button>';
  }

  // opsi.tugasSelesai (Set kunci): bagian Tindak Lanjut diberi kotak centang
  function markdownKeKartu(md, opsi) {
    opsi = opsi || {};
    var kartu = [];
    var kini = { judul: '', isi: [] };
    var blok = null;  // {jenis: 'ul'|'ol'|'p'|'tabel', isi: []}

    function tutupBlok() {
      if (!blok) return;
      var tugas = opsi.tugasSelesai && /tindak lanjut|kesepakatan/i.test(kini.judul);
      if (blok.jenis === 'p') {
        kini.isi.push('<p>' + blok.isi.map(ubahBaris).join('<br>') + '</p>');
      } else if (blok.jenis === 'tabel') {
        var baris = blok.isi.filter(function (b) { return !/^\s*\|?\s*:?-{2,}/.test(b); });
        var kepala = selTabel(baris[0]);
        var kolomTugas = Math.max(0, kepala.findIndex(function (k) { return /tugas/i.test(k); }));
        var html = '<div class="tabel-gulir"><table><thead><tr>' + (tugas ? '<th><span class="sr">Selesai</span></th>' : '') +
          kepala.map(function (k) { return '<th>' + ubahBaris(k) + '</th>'; }).join('') + '</tr></thead><tbody>';
        baris.slice(1).forEach(function (b) {
          var sel = selTabel(b);
          var sudah = tugas && opsi.tugasSelesai.has(kunciTugas(sel[kolomTugas]));
          html += '<tr' + (sudah ? ' class="tugas-sudah"' : '') + '>' + (tugas ? '<td>' + kotakCentang(sel[kolomTugas], opsi.tugasSelesai) + '</td>' : '') +
            sel.map(function (s) { return '<td>' + ubahBaris(s) + '</td>'; }).join('') + '</tr>';
        });
        kini.isi.push(html + '</tbody></table></div>');
      } else {
        kini.isi.push('<' + blok.jenis + (tugas ? ' class="daftar-tugas"' : '') + '>' + blok.isi.map(function (b) {
          if (!tugas) return '<li>' + ubahBaris(b) + '</li>';
          var sudah = opsi.tugasSelesai.has(kunciTugas(b));
          return '<li class="tugas' + (sudah ? ' tugas-sudah' : '') + '">' + kotakCentang(b, opsi.tugasSelesai) + '<span>' + ubahBaris(b) + '</span></li>';
        }).join('') + '</' + blok.jenis + '>');
      }
      blok = null;
    }
    function tambah(jenis, teks) {
      if (!blok || blok.jenis !== jenis) { tutupBlok(); blok = { jenis: jenis, isi: [] }; }
      blok.isi.push(teks);
    }
    function tutupKartu() {
      tutupBlok();
      if (kini.judul || kini.isi.length) kartu.push(kini);
      kini = { judul: '', isi: [] };
    }

    md.split(/\r?\n/).forEach(function (baris) {
      var m;
      if (/^#\s/.test(baris)) { return; }  // judul dokumen sudah tampil di kepala halaman
      if ((m = baris.match(/^##\s+(.*)$/))) { tutupKartu(); kini.judul = m[1]; return; }
      if ((m = baris.match(/^###\s+(.*)$/))) { tutupBlok(); kini.isi.push('<h3>' + ubahBaris(m[1]) + '</h3>'); return; }
      if (/^\s*\|/.test(baris)) { tambah('tabel', baris); return; }
      if ((m = baris.match(/^\s*[-*]\s+(.*)$/))) { tambah('ul', m[1]); return; }
      if ((m = baris.match(/^\s*\d+[.)]\s+(.*)$/))) { tambah('ol', m[1]); return; }
      if (!baris.trim()) { tutupBlok(); return; }
      tambah('p', baris.trim());
    });
    tutupKartu();

    return kartu.map(function (k) {
      // Identitas mengulang yang sudah ada di kepala halaman: diciutkan, bisa dibuka bila perlu
      if (/^identitas/i.test(k.judul)) {
        return '<details class="kartu kartu-lipat"' + (keadaan.identitasBuka ? ' open' : '') + '><summary>' + ubahBaris(k.judul) +
          '<span class="keterangan">Judul, tanggal, peserta, durasi</span></summary>' + k.isi.join('') + '</details>';
      }
      var utama = /keputusan|kesepakatan|tindak lanjut/i.test(k.judul);
      return '<article class="kartu' + (utama ? ' kartu-utama' : '') + '">' + (k.judul ? '<h2>' + ubahBaris(k.judul) + '</h2>' : '') + k.isi.join('') + '</article>';
    }).join('');
  }

  // Panel kiri

  // Catatan di kaki panel kiri harus sesuai keadaan: AI laptop (bawaan) atau layanan awan yang dipilih
  function catatanPrivasi() {
    if (keadaan.awanAktif || keadaan.suaraNama) {
      var bagian = [];
      if (keadaan.awanAktif) bagian.push('ringkasan memakai ' + aman(keadaan.awanNama || 'layanan awan'));
      if (keadaan.suaraNama) bagian.push('suara dikirim ke ' + aman(keadaan.suaraNama));
      var teks = bagian.join(', ');
      return '<div class="catatan-privasi awan" title="Rapat bertanda Rahasia tidak pernah dikirim.">' +
        ikon.awan + '<span>' + teks.charAt(0).toUpperCase() + teks.slice(1) + '. Rapat Rahasia tetap di laptop</span></div>';
    }
    return '<div class="catatan-privasi">' + ikon.gembok + 'Data dan AI berjalan di laptop ini</div>';
  }

  function catatAwan(a) {
    var aktif = !!(a && a.awan && a.awan.aktif);
    var nama = aktif ? (a.awan.nama_penyedia || '') : '';
    var suara = a && a.awan && a.awan.suara && a.awan.suara.aktif ? a.awan.suara.nama : '';
    if (aktif === !!keadaan.awanAktif && nama === (keadaan.awanNama || '') && suara === (keadaan.suaraNama || '')) return;
    keadaan.awanAktif = aktif;
    keadaan.awanNama = nama;
    keadaan.suaraNama = suara;
    gambarSidebar();
  }

  // Rapat yang sedang menunggu "Urungkan" setelah dihapus tidak ditampilkan
  function daftarTampil() {
    var sembunyi = keadaan.disembunyikan || {};
    return keadaan.daftar.filter(function (r) { return !sembunyi[r.id]; });
  }

  // Cocok bila judul memuat kata yang dicari, atau transkripnya (hasil api.cari, lihat hasilCari)
  function daftarTersaring() {
    var cari = keadaan.cari.trim().toLowerCase();
    var daftar = daftarTampil();
    if (keadaan.saring === 'belum') daftar = daftar.filter(function (r) { return !r.siap; });
    if (!cari) return daftar;
    var isi = keadaan.hasilCari || {};
    return daftar.filter(function (r) { return r.judul.toLowerCase().indexOf(cari) >= 0 || isi[r.id]; });
  }

  // Kelompok waktu untuk daftar rapat: Hari ini, Kemarin, 7 hari terakhir, Bulan ini, lalu per bulan
  var NAMA_BULAN = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'];
  function kelompokWaktu(iso) {
    if (!iso) return 'Lainnya';
    var t = new Date(iso);
    var hariIni = new Date(); hariIni.setHours(0, 0, 0, 0);
    var selisih = Math.floor((hariIni - new Date(t.getFullYear(), t.getMonth(), t.getDate())) / 864e5);
    if (selisih <= 0) return 'Hari ini';
    if (selisih === 1) return 'Kemarin';
    if (selisih < 7) return '7 hari terakhir';
    if (t.getMonth() === hariIni.getMonth() && t.getFullYear() === hariIni.getFullYear()) return 'Bulan ini';
    return NAMA_BULAN[t.getMonth()] + ' ' + t.getFullYear();
  }

  var pewaktuCari = null;
  function cariIsi() {
    clearTimeout(pewaktuCari);
    var kata = keadaan.cari.trim();
    if (kata.length < 2) { keadaan.hasilCari = {}; return; }
    pewaktuCari = setTimeout(function () {
      api.cari(kata).then(function (hasil) {
        if (keadaan.cari.trim() !== kata) return;
        var peta = {};
        hasil.forEach(function (h) { peta[h.rapat_id] = h; });
        keadaan.hasilCari = peta;
        var isian = document.getElementById('cari');
        var posisi = isian ? isian.selectionStart : null;
        gambarSidebar();
        var baru = document.getElementById('cari');
        if (isian && baru) { baru.focus(); baru.setSelectionRange(posisi, posisi); }
      });
    }, 250);
  }

  // Panel kiri digambar ulang oleh pembaruan berkala: gulir daftar dan fokus kotak cari dijaga supaya tidak melompat
  function gambarSidebar() {
    var aktif = document.activeElement;
    var fokusCari = !!aktif && aktif.id === 'cari';
    var posisi = fokusCari ? aktif.selectionStart : 0;
    var daftarLama = document.querySelector('#sidebar .daftar-rapat');
    var gulir = daftarLama ? daftarLama.scrollTop : 0;
    gambarSidebarIsi();
    var daftarBaru = document.querySelector('#sidebar .daftar-rapat');
    if (daftarBaru && gulir) daftarBaru.scrollTop = gulir;
    if (fokusCari) {
      var c = document.getElementById('cari');
      if (c) { c.focus(); c.setSelectionRange(posisi, posisi); }
    }
  }

  function gambarSidebarIsi() {
    var el = document.getElementById('sidebar');
    var tertutup = keadaan.sidebar === 'tutup' || sempitOtomatis();
    var lebar = !tertutup || keadaan.melayang;
    el.className = 'sidebar' + (lebar ? '' : ' sempit') + (tertutup && keadaan.melayang ? ' melayang' : '');

    if (!lebar && keadaan.layar !== 'pengaturan') {
      el.innerHTML =
        '<button type="button" class="logo" data-aksi="beranda" aria-label="Beranda" title="Beranda">' + ikon.logo + '</button>' +
        '<button type="button" class="tombol-rekam" style="width:44px;height:44px;border-radius:50%;padding:0" data-aksi="rekam" aria-label="Rekam rapat" title="Rekam rapat"><span class="titik-putih" style="width:14px;height:14px"></span></button>' +
        '<button type="button" class="tombol-ikon" data-aksi="semat" aria-label="Cari rapat" title="Cari rapat">' + ikon.cari + '</button>' +
        '<div style="width:32px;height:1px;background:var(--garis)"></div>' +
        daftarTampil().map(function (r) {
          return '<button type="button" class="ikon-rapat' + (r.id === keadaan.pilih ? ' aktif' : '') + '" data-aksi="pilihRapat" data-id="' + r.id +
            '" aria-label="' + aman(r.judul) + '" title="' + aman(r.judul) + '">' + aman(r.judul.trim().charAt(0).toUpperCase() || '?') +
            (r.baru ? '<span class="titik-baru" aria-label="Baru selesai"></span>' : '') + '</button>';
        }).join('') +
        '<button type="button" class="tombol-ikon" style="margin-top:auto" data-aksi="pengaturan" aria-label="Pengaturan" title="Pengaturan">' + ikon.gir + '</button>';
      return;
    }

    var daftar = daftarTersaring();
    var labelSemat = keadaan.sidebar === 'buka' ? 'Kecilkan panel' : 'Sematkan panel terbuka';
    if (keadaan.layar === 'pengaturan') return gambarSidebarAtur(el);
    el.innerHTML =
      '<div class="merek"><button type="button" class="logo" data-aksi="beranda" aria-label="Beranda" title="Beranda">' + ikon.logo + '</button>' +
      '<div class="merek-teks"><b>' + aman(keadaan.info.nama) + '</b><span>Pencatat rapat</span></div>' +
      '<button type="button" class="tombol-ikon" data-aksi="semat" aria-label="' + labelSemat + '" title="' + labelSemat + '">' +
      ikon.panel(keadaan.sidebar === 'buka' ? 'M16 9l-3 3 3 3' : 'M13 9l3 3-3 3') + '</button></div>' +
      (keadaan.rekamAktif
        ? '<button type="button" class="tombol-rekam sedang" data-aksi="rekam"><span class="titik-putih titik-denyut-putih"></span>Kembali ke rekaman ' +
          aman((keadaan.rekam && keadaan.rekam.waktu) || '') + '</button>'
        : '<button type="button" class="tombol-rekam" data-aksi="rekam"><span class="titik-putih"></span>Rekam rapat</button>') +
      '<button type="button" class="tombol-kedua" style="margin-top:-8px" data-aksi="impor">' + ikon.impor + 'Impor rekaman</button>' +
      '<div class="cari"><label for="cari">Cari rapat</label>' +
      '<input id="cari" type="search" placeholder="Judul atau isi rapat" value="' + aman(keadaan.cari) + '" data-masukan="cari"></div>' +
      '<div class="baris-saring"><span class="judul-kelompok">Rapat</span><div class="saring" role="radiogroup" aria-label="Saring rapat">' +
      [['semua', 'Semua'], ['belum', 'Belum diringkas']].map(function (s) {
        var pilih = (keadaan.saring || 'semua') === s[0];
        return '<button type="button" role="radio" aria-checked="' + pilih + '" class="' + (pilih ? 'aktif' : '') + '" data-aksi="saring" data-saring="' + s[0] + '">' + s[1] + '</button>';
      }).join('') + '</div></div>' +
      '<div class="daftar-rapat">' +
      (daftar.length ? daftar.map(function (r, i) {
        var kelompok = kelompokWaktu(r.mulai_iso);
        var kepala = i === 0 || kelompokWaktu(daftar[i - 1].mulai_iso) !== kelompok ? '<span class="kepala-waktu">' + kelompok + '</span>' : '';
        var temu = keadaan.cari.trim() && (keadaan.hasilCari || {})[r.id];
        var aktif = r.id === keadaan.pilih && keadaan.layar !== 'pengaturan' && keadaan.layar !== 'beranda';
        return kepala + '<button type="button" class="kartu-rapat' + (aktif ? ' aktif' : '') + (temu ? ' ada-cuplikan' : '') + (r.diproses ? ' ada-bar' : '') +
          '" data-aksi="pilihRapat" data-id="' + r.id +
          '" title="' + aman(r.status) + '"><span class="titik-status' + (r.siap ? ' siap' : '') + (r.diproses ? ' proses' : '') +
          '"></span><span class="sr">' + aman(r.status) + '. </span><span class="judul">' + aman(r.judul) + '</span>' +
          (r.baru ? '<span class="titik-baru" role="img" aria-label="Baru selesai, belum dibuka"></span>' : '') +
          (r.diproses ? '<span class="status-kecil">' + aman(r.status) + '</span>' +
            '<span class="bar-kartu" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + r.persen +
            '" aria-label="Kemajuan proses"><span style="width:' + r.persen + '%"></span></span>' : '') +
          (temu && temu.cuplikan ? '<span class="cuplikan"><b>' + (temu.waktu || 'Ringkasan') + '</b> ' + aman(temu.cuplikan) +
            (temu.jumlah > 1 ? ' <i>(' + temu.jumlah + ' kalimat)</i>' : '') + '</span>' : '') + '</button>';
      }).join('') : '<span class="kosong-kecil">' + (daftarTampil().length ? (keadaan.saring === 'belum' && !keadaan.cari.trim()
        ? 'Semua rapat sudah diringkas.' : 'Tidak ada rapat yang cocok.') : 'Belum ada rapat. Rekaman dan impor akan muncul di sini.') + '</span>') +
      '</div>' +
      '<div class="kaki-sidebar">' +
      '<button type="button" class="tombol-kedua" style="justify-content:flex-start;font-weight:500" data-aksi="pengaturan">' + ikon.gir + 'Pengaturan</button>' +
      catatanPrivasi() + '</div>';
  }

  // Sambutan pertama kali: nama dan privasi, lalu coba mikrofon

  function gambarSambutan() {
    var s = keadaan.sambutan;
    var titik = [1, 2].map(function (n) {
      return '<span class="titik-langkah' + (n === s.langkah ? ' aktif' : '') + '"></span>';
    }).join('');
    var isi;
    if (s.langkah === 1) {
      isi = '<h1>Selamat datang di Simak</h1>' +
        '<p>Simak merekam rapat tanpa bot, membuat transkrip, lalu meringkasnya. Semuanya berjalan di laptop ini, tanpa internet. AI awan (misalnya Gemini atau DeepSeek) baru dipakai bila Anda sendiri menyalakannya di Pengaturan.</p>' +
        '<label class="label-isian" for="namaSambutan">Nama Anda</label>' +
        '<input id="namaSambutan" class="isian" maxlength="40" autocomplete="name" value="' + aman(s.nama) + '">' +
        '<span class="keterangan">Dipakai sebagai label suara Anda di transkrip. Bisa diubah kapan saja.</span>' +
        '<div class="kotak-privasi"><b>Privasi Anda</b><ul>' +
        '<li>Rekaman, transkrip, dan ringkasan tersimpan di laptop ini.</li>' +
        '<li>Tidak ada yang dikirim ke internet, kecuali Anda menyalakan AI awan di Pengaturan atau menyalinnya ke AI lain. Rapat bertanda Rahasia tidak pernah dikirim.</li>' +
        '<li>Sebelum merekam, Simak selalu mengingatkan agar peserta diberi tahu bahwa rapat direkam.</li></ul></div>' +
        '<div class="aksi-modal"><button type="button" class="tombol-utama" data-aksi="sambutanLanjut">Lanjut</button></div>';
    } else {
      var mik = s.mikrofon || [];
      isi = '<h1>Coba mikrofon</h1><p>Bicaralah sebentar. Bila bilah hijau bergerak, mikrofon siap dipakai.</p>' +
        (mik.length
          ? '<label class="label-isian" for="mikSambutan">Mikrofon</label><select id="mikSambutan" class="isian">' +
            mik.map(function (m) { return '<option value="' + m.indeks + '">' + aman(m.nama) + '</option>'; }).join('') + '</select>' +
            '<div class="bilah-meter"><div id="meterCoba" class="isi-meter hijau"></div></div>' +
            '<span id="statusCoba" class="keterangan" role="status">Menunggu suara...</span>'
          : '<div class="peringatan penting">' + aman(s.pesan || 'Mikrofon tidak ditemukan.') +
            ' Periksa tombol mute di keyboard, sambungan headset, atau izin mikrofon di Windows. Anda tetap bisa lanjut dan mencobanya lagi nanti.</div>') +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="sambutanKembali">Kembali</button>' +
        '<button type="button" class="tombol-utama" data-aksi="sambutanSelesai">Mulai memakai Simak</button></div>';
    }
    return '<div class="tengah muncul"><div class="kartu-sambutan">' +
      '<div class="titik-titik" role="img" aria-label="Langkah ' + s.langkah + ' dari 2">' + titik + '</div>' + isi + '</div></div>';
  }

  var pewaktuCoba = null;

  function mulaiCobaMik() {
    berhentiCobaMik();
    var pilih = document.getElementById('mikSambutan');
    if (!pilih) return;
    api.mulai_coba_mikrofon(Number(pilih.value)).then(function (h) {
      var st = document.getElementById('statusCoba');
      if (!h.ok) { if (st) st.textContent = h.pesan; return; }
      pewaktuCoba = setInterval(function () {
        api.level_coba_mikrofon().then(function (l) {
          var m = document.getElementById('meterCoba');
          var t = document.getElementById('statusCoba');
          if (m) m.style.width = Math.min(100, Math.round(l.level * 140)) + '%';
          if (t && l.terdengar && !t.classList.contains('berhasil')) {
            t.textContent = 'Suara terdengar. Mikrofon siap.';
            t.classList.add('berhasil');
          }
        });
      }, 150);
    });
  }

  function berhentiCobaMik() {
    if (!pewaktuCoba) return;
    clearInterval(pewaktuCoba);
    pewaktuCoba = null;
    api.berhenti_coba_mikrofon();
  }

  // Pesan singkat saat dibuka bila AI di laptop belum siap; rapat tetap bisa direkam dan ditranskrip
  function cekAI() {
    if (!api.periksa_ai) return;
    api.periksa_ai().then(function (h) {
      keadaan.ai = h;
      if (h.keadaan === 'mati') beriTahu('AI di laptop belum berjalan. Ringkasan menunggu sampai Ollama dibuka.');
      else if (h.keadaan === 'model') beriTahu('Model AI ' + h.model + ' belum diunduh. Ringkasan belum bisa dibuat.');
    });
  }

  // Model suara tidak ikut di pemasang: diunduh sendiri oleh pemakai, dan baru setelah menekan Unduh
  function cekUnduh() {
    if (!api || !api.status_unduh || MINI) return Promise.resolve();
    return api.status_unduh().then(function (h) { keadaan.unduh = h; });
  }

  function ukuranMb(mb) { return mb >= 1000 ? String(Math.round(mb / 100) / 10).replace('.', ',') + ' GB' : mb + ' MB'; }

  function kotakUnduh() {
    var u = keadaan.unduh;
    if (!u || u.lengkap) return '';
    var p = u.unduhan || {};
    if (p.aktif) {
      return '<section class="kotak-unduh" role="status" aria-live="polite"><b>Mengunduh model suara</b>' +
        '<span class="keterangan">' + aman(p.berkas) + ' (' + p.persen + '%). Simak tetap bisa dipakai selama unduhan berjalan.</span>' +
        '<div class="bilah-proses" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + p.persen + '"><div style="width:' + p.persen + '%"></div></div>' +
        '<button type="button" class="tombol-garis" data-aksi="batalUnduh">Hentikan</button></section>';
    }
    if (keadaan.unduhNanti && !p.galat) return '';
    return '<section class="kotak-unduh peringatan" role="alert"><b>Model suara belum diunduh</b>' +
      '<span>Rekaman belum bisa dijadikan transkrip. Yang diunduh: ' + u.kurang.map(function (k) { return aman(k.nama) + ' (' + ukuranMb(k.mb) + ')'; }).join(', ') +
      ', dari ' + u.alamat.map(aman).join(' dan ') + '. Tidak ada data Anda yang dikirim.</span>' +
      (p.galat ? '<span><b>' + aman(p.galat) + '</b></span>' : '') +
      '<div class="baris-tombol"><button type="button" class="tombol-utama" data-aksi="mulaiUnduh">Unduh sekarang</button>' +
      '<button type="button" class="tombol-garis" data-aksi="nantiUnduh">Nanti</button></div></section>';
  }

  // Selama unduhan berjalan, ambil kemajuannya setiap detik; saat selesai, rapat yang tertahan dilanjutkan Python
  var memantauUnduh = false;
  setInterval(function () {
    if (!api || memantauUnduh || !keadaan.unduh || !(keadaan.unduh.unduhan || {}).aktif) return;
    memantauUnduh = true;
    cekUnduh().then(function () {
      memantauUnduh = false;
      if (keadaan.unduh.lengkap) beriTahu('Model suara selesai diunduh. Rapat yang menunggu dilanjutkan.');
      if (keadaan.layar !== 'sambutan' && keadaan.layar !== 'pengaturan' && keadaan.ubahKalimat == null) gambarUtama();
    }, function () { memantauUnduh = false; });
  }, 1000);

  // Halaman Pengaturan: panel kiri berubah menjadi daftar bagian, klik Simak untuk kembali

  var BAGIAN_ATUR = [['umum', 'Umum'], ['tampilan', 'Tampilan'], ['rekam', 'Merekam'], ['ai', 'AI dan transkrip'], ['perangkat', 'Perangkat'],
    ['kamus', 'Kamus istilah'], ['integrasi', 'Obsidian dan Notion'], ['simpan', 'Penyimpanan']];

  function gambarSidebarAtur(el) {
    el.className = 'sidebar';
    var bagian = keadaan.bagianAtur || 'umum';
    el.innerHTML =
      '<div class="merek"><button type="button" class="logo" data-aksi="keluarPengaturan" aria-label="Kembali ke Simak" title="Kembali ke Simak">' + ikon.logo + '</button>' +
      '<button type="button" class="merek-teks tombol-merek" data-aksi="keluarPengaturan"><b>' + aman(keadaan.info.nama) + '</b><span>Klik untuk kembali</span></button></div>' +
      '<span class="judul-kelompok">Pengaturan</span>' +
      '<nav class="daftar-rapat" aria-label="Bagian pengaturan">' + BAGIAN_ATUR.map(function (b) {
        return '<button type="button" class="kartu-rapat' + (b[0] === bagian ? ' aktif' : '') + '" data-aksi="bagianAtur" data-bagian="' + b[0] + '"' +
          (b[0] === bagian ? ' aria-current="page"' : '') + '><span class="judul">' + b[1] + '</span></button>';
      }).join('') + '</nav>' +
      '<div class="kaki-sidebar">' + catatanPrivasi() + '</div>';
  }

  // Mode terang dan gelap

  var gelapWindows = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  var temaDipilih = 'ikut';

  function temaTerlihat() {
    return temaDipilih === 'ikut' ? (gelapWindows && gelapWindows.matches ? 'gelap' : 'terang') : temaDipilih;
  }

  function terapkanTema(tema) {
    temaDipilih = tema || 'ikut';
    var t = temaTerlihat();
    document.documentElement.dataset.tema = t;
    if (api && api.atur_bilah_gelap) api.atur_bilah_gelap(t === 'gelap');  // bilah judul Windows ikut gelap
    var tombol = document.getElementById('tombolTema');
    if (tombol) {
      var label = t === 'gelap' ? 'Ganti ke mode terang' : 'Ganti ke mode gelap';
      tombol.setAttribute('aria-label', label);
      tombol.title = label;
      tombol.innerHTML = t === 'gelap' ? ikon.matahari : ikon.bulan;
    }
  }

  terapkanTema('ikut');  // sebelum pengaturan terbaca: ikut Windows, supaya tidak berkedip putih

  if (gelapWindows && gelapWindows.addEventListener) {
    gelapWindows.addEventListener('change', function () { if (temaDipilih === 'ikut') terapkanTema('ikut'); });
  }

  // Pengaturan tampilan: ukuran huruf, kepadatan, warna aksen, gaya, efek, lebar transkrip (atribut data pada <html>)
  function terapkanTampilan(t) {
    if (!t) return;
    var d = document.documentElement.dataset;
    d.huruf = t.ukuran_huruf || 'normal';
    d.padat = t.kepadatan || 'nyaman';
    d.aksen = t.warna_aksen || 'biru';
    d.lebar = t.lebar_transkrip || 'normal';
    d.gaya = t.gaya || 'bersih';
    d.efek = t.kurangi_efek ? 'kurang' : 'normal';
  }

  function simpanTema(tema) {
    terapkanTema(tema);
    api.simpan_pengaturan({ tema: tema }).then(function (h) {
      if (h.ok && keadaan.layar === 'pengaturan') { keadaan.atur = h; gambarUtama(); }
    });
  }

  // Isi halaman Pengaturan dan kamus istilah

  function pilihan(kunci, daftar, nilai) {
    return '<select id="atur-' + kunci + '" class="isian" data-atur="' + kunci + '">' + daftar.map(function (d) {
      var kode = typeof d === 'string' ? d : d.kode;
      var nama = typeof d === 'string' ? d : d.nama;
      return '<option value="' + aman(kode) + '"' + (kode === nilai ? ' selected' : '') + '>' + aman(nama) + '</option>';
    }).join('') + '</select>';
  }

  // Biru bawaan. Hijau tidak lagi ditawarkan (bentrok dengan hijau 'siap'), tetapi pilihan lama tetap berlaku dan tampil bila dipakai.
  var DAFTAR_AKSEN = [['biru', 'Biru'], ['teal', 'Teal'], ['indigo', 'Indigo'], ['hitam', 'Grafit'], ['amber', 'Amber'], ['oranye', 'Oranye']];

  function grupTampilan(judul, kunci, daftar, nilai) {
    return '<span class="label-isian">' + judul + '</span><div class="chip-template" role="radiogroup" aria-label="' + judul + '">' +
      daftar.map(function (t) {
        var dipilih = nilai === t[0];
        return '<button type="button" role="radio" aria-checked="' + dipilih + '" class="' + (dipilih ? 'aktif' : '') +
          '" data-aksi="pilihTampilan" data-kunci="' + kunci + '" data-nilai="' + t[0] + '">' + t[1] + '</button>';
      }).join('') + '</div>';
  }

  function saklar(kunci, judul, keterangan, nilai) {
    return '<label class="baris-atur saklar"><span><b>' + judul + '</b><span class="keterangan">' + keterangan + '</span></span>' +
      '<input type="checkbox" data-atur="' + kunci + '"' + (nilai ? ' checked' : '') + '></label>';
  }

﻿  function gambarPengaturan() {
    var a = keadaan.atur;
    if (!a) return '<div class="memuat">Memuat…</div>';
    var n = a.nilai;
    var bagian = keadaan.bagianAtur || 'umum';
    var judul = BAGIAN_ATUR.filter(function (b) { return b[0] === bagian; })[0][1];
    var isi;
    if (bagian === 'umum') {
      isi = '<label class="label-isian" for="atur-nama_pemilik">Nama Anda</label>' +
        '<input id="atur-nama_pemilik" class="isian" maxlength="40" data-atur="nama_pemilik" value="' + aman(n.nama_pemilik) + '">' +
        '<span class="keterangan">Label suara Anda di transkrip rapat berikutnya.</span>' +
        '<div class="blok-penyedia"><h3>Notifikasi</h3><div class="baris-kelola"><div><b>Uji notifikasi</b><span class="keterangan">Simak memberi tahu lewat Windows saat ringkasan selesai. Judul rapat Rahasia tidak ditampilkan.</span></div>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="ujiNotifikasi">Uji notifikasi</button></div></div>' +
        '<div class="tentang"><b>Tentang Simak</b><span>Pencatat rapat yang berjalan di laptop Anda. Versi ' + aman(keadaan.info.versi || '') + '.</span>' +
        '<span>Pembuat dan penulis aplikasi: <b>YSB.OAA</b></span></div>';
    } else if (bagian === 'tampilan') {
      isi = '<span class="label-isian">Tema</span><div class="chip-template" role="radiogroup" aria-label="Tema">' +
        [['terang', 'Terang'], ['gelap', 'Gelap'], ['ikut', 'Ikuti Windows']].map(function (t) {
          var dipilih = (n.tema || 'ikut') === t[0];
          return '<button type="button" role="radio" aria-checked="' + dipilih + '" class="' + (dipilih ? 'aktif' : '') +
            '" data-aksi="pilihTema" data-tema="' + t[0] + '">' + t[1] + '</button>';
        }).join('') + '</div>' +
        '<span class="keterangan">Bisa juga lewat tombol bulan atau matahari di kanan atas.</span>' +
        grupTampilan('Gaya', 'gaya', [['bersih', 'Bersih'], ['gradien', 'Gradien']], n.gaya || 'bersih') +
        '<span class="keterangan">Bersih: datar dan tenang. Gradien: tombol utama dan bilah kemajuan berwarna dua tingkat satu warna, plus semburat halus di pojok.</span>' +
        grupTampilan('Warna aksen', 'warna_aksen', DAFTAR_AKSEN.concat(n.warna_aksen === 'hijau' ? [['hijau', 'Hijau']] : []), n.warna_aksen || 'biru') +
        grupTampilan('Ukuran huruf bacaan', 'ukuran_huruf', [['kecil', 'Kecil'], ['normal', 'Normal'], ['besar', 'Besar']], n.ukuran_huruf || 'normal') +
        '<span class="keterangan">Hanya teks ringkasan dan transkrip. Untuk membesarkan semuanya pakai Ctrl +.</span>' +
        grupTampilan('Kepadatan', 'kepadatan', [['nyaman', 'Nyaman'], ['ringkas', 'Ringkas']], n.kepadatan || 'nyaman') +
        grupTampilan('Lebar transkrip', 'lebar_transkrip', [['normal', 'Normal'], ['lebar', 'Lebar']], n.lebar_transkrip || 'normal') +
        saklar('kurangi_efek', 'Kurangi efek', 'Matikan kabur, bayangan kartu, dan gerak. Cocok bila laptop terasa berat.', n.kurangi_efek) +
        '<span class="label-isian">Ukuran tampilan: ' + Math.round(skala * 100) + '%</span>' +
        '<span class="keterangan">Ctrl + memperbesar, Ctrl − memperkecil, Ctrl 0 kembali ke 100%. Bisa juga dengan tombol − 100% + di kanan atas.</span>';
    } else if (bagian === 'rekam') {
      isi = saklar('proses_otomatis', 'Proses otomatis setelah Stop', 'Transkrip dan ringkasan langsung dibuat di latar belakang.', n.proses_otomatis) +
        saklar('jendela_mini', 'Jendela mini saat merekam', 'Tombol kecilkan membuka jendela kecil yang selalu di atas Zoom.', n.jendela_mini);
    } else if (bagian === 'ai') {
      isi = '<label class="label-isian" for="atur-template_bawaan">Tipe notulen bawaan</label>' + pilihan('template_bawaan', a.pilihan.template_bawaan, n.template_bawaan) +
        keteranganTipe(a.pilihan.template_bawaan, n.template_bawaan) +
        '<label class="label-isian" for="atur-model_ai">Model AI di laptop (Ollama)</label>' + pilihan('model_ai', a.pilihan.model_ai, n.model_ai) +
        '<div class="baris-lepas"><button type="button" class="tombol-garis" data-aksi="lepaskanAI">Lepaskan AI dari memori</button>' +
        '<span class="keterangan">Model AI dimuat ke RAM dan GPU saat dipakai dan dibuang sendiri setelah 20 menit. Tekan ini bila laptop perlu dilegakan sekarang.</span></div>' +
        '<label class="label-isian" for="atur-model_whisper">Model transkrip (Whisper)</label>' + pilihan('model_whisper', a.pilihan.model_whisper, n.model_whisper) +
        saklar('mode_cepat', 'Mode cepat untuk transkrip', 'Sekitar 30% lebih cepat, tetapi sekitar satu kata lebih banyak salah dengar per seratus kata. Cocok untuk rapat biasa.', n.mode_cepat) + gambarMesin() + gambarSuara(a) + gambarPenyedia(a);
    } else if (bagian === 'perangkat') {
      isi = gambarPerangkat();
    } else if (bagian === 'kamus') {
      isi = gambarKamus(a);
    } else if (bagian === 'integrasi') {
      isi = gambarIntegrasi();
    } else {
      isi = gambarPenyimpanan(a);
    }
    return '<div class="tengah muncul"><div class="lebar-sedang halaman-atur">' +
      '<h1 class="judul-halaman">' + judul + '</h1>' +
      '<section class="kartu-atur">' + isi + '</section></div></div>';
  }

  function muatIntegrasi() {
    return api.status_integrasi().then(function (h) {
      keadaan.integrasi = h;
      if (keadaan.layar === 'pengaturan' && keadaan.bagianAtur === 'integrasi') gambarUtama();
    });
  }

  function gambarIntegrasi() {
    var t = keadaan.integrasi;
    if (!t) { muatIntegrasi(); return '<div class="memuat">Memuat…</div>'; }
    var o = t.obsidian, n = t.notion;
    return '<div class="blok-penyedia pertama"><h3>Obsidian</h3>' +
      '<span class="keterangan">Catatan rapat ditulis sebagai berkas Markdown ke folder vault Anda, lewat tombol Ekspor di halaman rapat. Tidak ada yang dikirim ke internet oleh Simak. Bila vault itu disinkronkan, catatannya ikut tersinkron.</span>' +
      (o.folder ? '<p class="keterangan">Folder: <code>' + aman(o.folder) + '</code></p>' : '') +
      (o.folder && !o.ada ? '<div class="peringatan penting">Folder ini tidak ditemukan. Mungkin dipindah, atau drive-nya belum tersambung.</div>' : '') +
      '<div class="baris-aksi"><button type="button" class="tombol-garis" data-aksi="pilihFolderObsidian">' + (o.folder ? 'Ganti folder' : 'Pilih folder vault') + '</button>' +
      (o.folder ? '<button type="button" class="tombol-garis" data-aksi="lupakanFolderObsidian">Lupakan folder</button>' : '') + '</div></div>' +
      '<div class="blok-penyedia"><h3>Notion</h3>' +
      '<span class="keterangan">Ringkasan dan transkrip dikirim ke server Notion hanya saat Anda menekan Kirim ke Notion. Rekaman suara tidak pernah dikirim. Rapat bertanda Rahasia ditolak.</span>' +
      (n.terhubung
        ? '<p class="keterangan">Halaman tujuan: <b>' + aman(n.judul) + '</b>. Token tersimpan di Windows Credential Manager.</p>' +
          '<div class="baris-aksi"><button type="button" class="tombol-garis" data-aksi="putuskanNotion">Putuskan Notion</button></div>'
        : '<ol class="langkah-layanan"><li>Buka <b>notion.so/my-integrations</b>, buat integrasi internal, lalu salin tokennya.</li>' +
          '<li>Di Notion, buka halaman tujuan. Lewat menu titik tiga, pilih Connections, lalu tambahkan integrasi itu.</li>' +
          '<li>Salin tautan halaman itu.</li></ol>' +
          '<label class="label-isian" for="tokenNotion">Token integrasi</label>' +
          '<input id="tokenNotion" type="password" class="isian" autocomplete="off" spellcheck="false">' +
          '<label class="label-isian" for="tautanNotion">Tautan halaman tujuan</label>' +
          '<input id="tautanNotion" class="isian" autocomplete="off" spellcheck="false">' +
          '<div class="baris-aksi"><button type="button" class="tombol-utama" data-aksi="hubungkanNotion">Uji dan hubungkan</button></div>') + '</div>';
  }

  function keteranganTipe(daftar, kode) {
    var t = daftar.filter(function (x) { return x.kode === kode; })[0];
    if (!t || !t.deskripsi) return '';
    return '<span class="keterangan">' + aman(t.deskripsi) + (t.cocok_untuk && t.cocok_untuk.length ? '. Biasanya untuk: ' + t.cocok_untuk.map(aman).join('; ') + '.' : '.') + '</span>';
  }

  function teksMB(x) {
    return x >= 1000 ? String(Math.round(x / 100) / 10).replace('.', ',') + ' GB' : String(x).replace('.', ',') + ' MB';
  }

  function gambarPenyimpanan(a) {
    var p = a.penyimpanan;
    var d = a.disk;
    var hari = keadaan.hariAudio || 90;
    var calon = keadaan.calonAudio;
    var labelHapus = !calon ? 'Memeriksa…' : !calon.jumlah ? 'Tidak ada'
      : keadaan.yakinAudio ? 'Yakin? Klik lagi' : 'Hapus audio ' + calon.jumlah + ' rapat (' + teksMB(calon.mb) + ')';
    return '<p' + (d.kurang ? ' class="peringatan penting"' : '') + '>Sisa disk ' + String(d.gb).replace('.', ',') + ' GB, cukup untuk sekitar ' +
      d.jam_rekam + ' jam rekaman.</p>' +
      '<p class="keterangan">Rekaman tersimpan di <code>' + aman(a.folder_rekaman) + '</code></p>' +
      '<div class="baris-kelola"><div><b>Rekaman audio</b><span class="keterangan">' + p.audio.length + ' rapat, ' + teksMB(p.audio_mb) + '</span></div></div>' +
      '<div class="baris-kelola"><div><b>File sementara</b><span class="keterangan">Salinan uji dan file sisa: ' + teksMB(p.sementara.mb) +
        (p.cadangan.lebih ? ', ditambah ' + p.cadangan.lebih + ' cadangan database lama' : '') + '.</span></div>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="bersihkanSementara"' + (p.sementara.jumlah || p.cadangan.lebih ? '' : ' disabled') + '>Bersihkan</button></div>' +
      '<div class="baris-kelola"><div><b>Cadangan database</b><span class="keterangan">' + p.cadangan.jumlah + ' file. Tiga cadangan terbaru selalu disimpan.</span></div></div>' +
      '<div class="baris-kelola"><div><b>Hapus audio rapat lama</b><span class="keterangan">Hanya rapat yang transkripnya sudah jadi. Transkrip dan ringkasan tetap ada.</span></div>' +
        '<div style="display:flex;gap:8px;align-items:center;flex:0 0 auto"><select id="hariAudio" class="isian kecil" aria-label="Umur rapat">' +
        [30, 90, 180].map(function (h) { return '<option value="' + h + '"' + (h === hari ? ' selected' : '') + '>Lebih dari ' + h + ' hari</option>'; }).join('') +
        '</select><button type="button" class="tombol-bahaya kecil" data-aksi="hapusAudioLama"' + (calon && calon.jumlah ? '' : ' disabled') + '>' + labelHapus + '</button></div></div>' +
      '<span class="keterangan">Semua yang dibersihkan masuk Recycle Bin, jadi masih bisa dipulihkan.</span>' +
      '<div class="blok-penyedia"><h3>Cadangan dan pemindahan data</h3>' +
      '<div class="baris-kelola"><div><b>Buat cadangan</b><span class="keterangan">Satu berkas zip berisi rapat, ringkasan, pengaturan, kamus, dan template. Rekaman suara dan kunci layanan tidak ikut.</span></div>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="buatCadangan">Buat cadangan...</button></div>' +
      '<div class="baris-kelola"><div><b>Pulihkan dari cadangan</b><span class="keterangan">Mengganti data sekarang dengan isi cadangan. Salinan data sekarang disimpan dulu.</span></div>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="pilihCadangan">Pilih berkas...</button></div>' +
      '<div class="baris-kelola"><div><b>Pindahkan rapat dari data lama</b><span class="keterangan">Menyalin rapat dari <code>notula.db</code> lama (misalnya dari versi Python, folder <code>data</code>), termasuk rekaman suaranya. Data lama tidak diubah.</span></div>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="pilihDataLama">Pilih notula.db...</button></div></div>';
  }

  // Mesin transkrip: Standar (CPU) atau cepat lewat GPU Intel. CPU selalu jadi cadangan bila mesin cepat tidak siap atau gagal.
  function muatMesin() {
    api.info_mesin().then(function (h) {
      keadaan.mesin = h;
      if (keadaan.layar === 'pengaturan' && keadaan.bagianAtur === 'ai') gambarUtama();
    });
  }

  function gambarMesin() {
    var m = keadaan.mesin;
    if (!m) return '<div class="blok-penyedia"><h3>Mesin transkrip</h3><div class="memuat">Membaca perangkat…</div></div>';
    var u = m.unduhan || {};
    function chip(kode, label) {
      var dipilih = m.pilihan === kode;
      return '<button type="button" role="radio" aria-checked="' + dipilih + '" class="' + (dipilih ? 'aktif' : '') +
        '" data-aksi="pilihMesin" data-kode="' + kode + '">' + label + '</button>';
    }
    var gpu = m.perangkat.filter(function (x) { return x.kode === 'GPU'; })[0];
    var penjelasan = {
      cpu: 'Standar: faster-whisper di prosesor. Paling teruji dan jalan di semua laptop.',
      otomatis: 'Otomatis: memakai GPU Intel bila siap, bila tidak memakai Standar.',
      'openvino-gpu': 'Cepat: transkrip dikerjakan di GPU Intel. Pada uji 12-11-2026 sekitar 4,5 kali lebih cepat dengan ketepatan setara. Bila gagal, otomatis kembali ke Standar.'
    }[m.pilihan] || '';
    function baris(nama, nilai) { return '<div class="baris-kelola"><div><b>' + nama + '</b></div><span class="keterangan">' + nilai + '</span></div>'; }
    var status = baris('GPU yang didukung', gpu ? aman(gpu.nama) : 'Tidak ditemukan. Mesin cepat hanya untuk GPU Intel.') +
      baris('Komponen mesin cepat', m.paket ? 'Terpasang' : 'Belum terpasang di Simak ini (ikut pemasang edisi lengkap)') +
      baris('Model mesin cepat', m.model_ada ? 'Sudah ada' : 'Belum diunduh (' + ukuranMb(m.model_mb) + ')');
    var unduh = '';
    if (m.paket && m.ada_gpu && !m.model_ada) {
      unduh = u.aktif
        ? '<div role="status" aria-live="polite"><span class="keterangan">Mengunduh ' + aman(u.berkas) + ' (' + u.persen + '%). Simak tetap bisa dipakai selama unduhan berjalan.</span>' +
          '<div class="bilah-proses" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + u.persen + '"><div style="width:' + u.persen + '%"></div></div>' +
          '<button type="button" class="tombol-garis" data-aksi="batalUnduhMesin">Hentikan</button></div>'
        : '<span class="keterangan">Yang diunduh hanya model, dari ' + aman(m.alamat) + '. Tidak ada data Anda yang dikirim.' + (u.galat ? ' <b>' + aman(u.galat) + '</b>' : '') + '</span>' +
          '<div class="baris-tombol"><button type="button" class="tombol-utama" data-aksi="unduhMesin">Unduh model (' + ukuranMb(m.model_mb) + ')</button></div>';
    }
    var uji = m.uji || {}, barisUji = '';
    if (uji.aktif) {
      barisUji = '<div role="status" aria-live="polite"><span class="keterangan">' + aman(uji.tahap) + '… Prosesor dan GPU bekerja beberapa detik.</span></div>';
    } else if (uji.galat) {
      barisUji = '<span class="keterangan"><b>' + aman(uji.galat) + '</b></span>';
    } else if (uji.hasil) {
      barisUji = '<span class="keterangan">Diuji pada ' + teksAngka(uji.durasi) + ' detik suara dari rekaman terbaru:</span>' + uji.hasil.map(function (x) {
        return baris(aman(x.nama), 'memuat ' + teksAngka(x.muat) + ' dtk, memproses ' + teksAngka(x.proses) + ' dtk, ' + teksAngka(x.kali) + ' kali lebih cepat dari waktu nyata' +
          (x.beda != null ? '. Hasilnya berbeda dari Standar di sekitar ' + teksAngka(x.beda) + '% kata. Itu tidak berarti salah: dua pengaturan dari mesin yang sama pun bisa berbeda belasan persen di percakapan.' : ''));
      }).join('');
    }
    var tombolUji = '<div class="baris-tombol"><button type="button" class="tombol-garis" data-aksi="ujiMesin"' + (uji.aktif ? ' disabled' : '') + '>Uji kecepatan</button></div>' +
      '<span class="keterangan">Memakai potongan ucapan dari rekaman terbaru di laptop ini. Tidak ada yang dikirim keluar' +
      (m.siap_gpu ? '.' : ', dan hanya Standar yang bisa diuji sampai mesin cepat siap.') + '</span>';
    return '<div class="blok-penyedia" id="blokMesin"><h3>Mesin transkrip</h3>' +
      '<div class="chip-template" role="radiogroup" aria-label="Mesin transkrip">' + chip('cpu', 'Standar (CPU)') + chip('otomatis', 'Otomatis') +
      chip('openvino-gpu', 'Cepat (GPU Intel)') + '</div>' +
      '<p class="keterangan">' + penjelasan + '</p>' + status + unduh + tombolUji + barisUji +
      '<span class="keterangan">Hasil bisa sedikit berbeda dari Standar, terutama di rekaman yang kurang jernih. Rapat yang penting sebaiknya tetap Standar.</span></div>';
  }

  // Selama model mesin cepat diunduh, ambil kemajuannya setiap detik
  var memantauMesin = false;
  setInterval(function () {
    if (!api || memantauMesin || !keadaan.mesin || !((keadaan.mesin.unduhan || {}).aktif || (keadaan.mesin.uji || {}).aktif)) return;
    memantauMesin = true;
    api.status_unduh_mesin().then(function (h) {
      memantauMesin = false;
      var sebelum = keadaan.mesin;
      keadaan.mesin = h;
      if (h.model_ada && !sebelum.model_ada) beriTahu('Model mesin cepat selesai diunduh. Pilih Cepat (GPU Intel) untuk memakainya.');
      if ((sebelum.uji || {}).aktif && !(h.uji || {}).aktif) beriTahu('Uji kecepatan selesai.');
      // Hanya blok mesin yang digambar ulang. Menggambar ulang seluruh halaman akan menghapus apa yang sedang diketik atau
      // ditempel di kolom lain (misalnya kunci API), karena unduhan dipantau setiap detik.
      var blok = document.getElementById('blokMesin');
      if (keadaan.layar === 'pengaturan' && keadaan.bagianAtur === 'ai' && blok) blok.outerHTML = gambarMesin();
    }, function () { memantauMesin = false; });
  }, 1000);

  // Perangkat: spesifikasi laptop, saran, dan pemakaian AI. Hanya membaca; saran baru diterapkan bila pemakai menekan tombolnya.
  var TINGKAT_SARAN = { peringatan: 'Perlu perhatian', saran: 'Saran', info: 'Info' };  // dibaca pembaca layar lewat aria-label titik

  function teksAngka(x) { return String(x).replace('.', ','); }

  function muatPerangkat() {
    keadaan.perangkat = null;
    api.info_perangkat().then(function (h) {
      keadaan.perangkat = h;
      if (keadaan.layar === 'pengaturan' && keadaan.bagianAtur === 'perangkat') gambarUtama();
    });
  }

  function gambarPerangkat() {
    var p = keadaan.perangkat;
    if (!p) return '<div class="memuat">Membaca perangkat…</div>';
    var s = p.spek;
    var gpu = s.gpu.length ? s.gpu.map(function (g) { return aman(g.nama) + (g.vram_gb ? ' (' + teksAngka(g.vram_gb) + ' GB)' : ''); }).join(', ') : 'Tidak terdeteksi';
    function baris(nama, nilai) { return '<div class="baris-kelola"><div><b>' + nama + '</b></div><span class="keterangan">' + nilai + '</span></div>'; }
    var spek = baris('Sistem', aman(s.sistem)) + baris('Prosesor', (s.cpu_logis ? s.cpu_logis + ' inti logis' : 'Tidak terbaca') + (s.cpu ? ', ' + aman(s.cpu) : '')) +
      baris('RAM', s.ram_gb ? teksAngka(s.ram_gb) + ' GB (kosong sekarang ' + teksAngka(s.ram_tersedia_gb) + ' GB)' : 'Tidak terbaca') +
      baris('GPU', gpu) + baris('Sisa disk', s.disk_bebas_gb != null ? teksAngka(s.disk_bebas_gb) + ' GB' : 'Tidak terbaca') +
      baris('Transkrip (Whisper)', p.thread_whisper + ' thread, diatur otomatis dari jumlah inti') +
      baris('Kecepatan AI di laptop', p.kecepatan_lokal ? teksAngka(p.kecepatan_lokal) + ' token per detik (diukur dari ringkasan terakhir)' : 'Belum terukur. Muncul setelah tiga ringkasan.');
    var saran = p.saran.length ? p.saran.map(function (x, i) {
      return '<div class="baris-kelola"><div><b><span class="titik-tingkat ' + aman(x.tingkat) + '" role="img" aria-label="' + TINGKAT_SARAN[x.tingkat] + '"></span>' + aman(x.judul) + '</b><span class="keterangan">' + aman(x.isi) + '</span></div>' +
        (x.atur ? '<button type="button" class="tombol-garis kecil" data-aksi="terapkanSaran" data-i="' + i + '">Aktifkan</button>' : '') + '</div>';
    }).join('') : '<span class="keterangan">Tidak ada saran.</span>';
    var pakai = p.pemakaian.length ? p.pemakaian.map(function (u) {
      var nama = u.sumber === 'awan' ? aman(u.layanan) + ' (awan)' : 'AI di laptop';
      return '<div class="baris-kelola"><div><b>' + nama + ': ' + aman(u.model) + '</b><span class="keterangan">' + u.panggilan + ' panggilan, ' +
        u.token_masuk.toLocaleString('id-ID') + ' token masuk, ' + u.token_keluar.toLocaleString('id-ID') + ' token keluar' +
        (u.token_per_detik ? ', ' + teksAngka(u.token_per_detik) + ' token per detik' : '') + '</span></div></div>';
    }).join('') : '<span class="keterangan">Belum ada pemakaian bulan ini.</span>';
    return '<p class="keterangan">Hanya dibaca di laptop ini. Tidak ada yang dikirim ke internet dan tidak ada pengaturan yang berubah sendiri. Saran adalah aturan praktis, bukan keharusan.</p>' +
      '<div class="blok-penyedia"><h3>Laptop ini</h3>' + spek + '</div>' +
      '<div class="blok-penyedia"><h3>Saran untuk laptop ini</h3>' + saran + '</div>' +
      '<div class="blok-penyedia"><h3>Pemakaian AI bulan ini</h3>' + pakai +
      '<span class="keterangan">Hanya angka dan nama model, tanpa isi rapat. Harga berbeda tiap layanan, cek di situs layanan.</span></div>';
  }

  function periksaAudioLama() {
    keadaan.calonAudio = null;
    keadaan.yakinAudio = false;
    api.hapus_audio_lama(keadaan.hariAudio || 90, true).then(function (h) {
      keadaan.calonAudio = h.ok ? h : { jumlah: 0, mb: 0 };
      if (keadaan.layar === 'pengaturan' && keadaan.bagianAtur === 'simpan') gambarUtama();
    });
  }
  // Transkrip suara: di laptop (bawaan) atau lewat layanan awan yang punya transkripsi. Yang dikirim adalah rekaman suara.
  function gambarSuara(a) {
    var s = a.awan.suara, dipakai = s.aktif ? s.pilihan : 'lokal';
    var buka = keadaan.suaraBuka || (s.aktif ? s.pilihan : '');
    var d = s.layanan.filter(function (x) { return x.kode === buka; })[0];
    function chip(kode, label) {
      var aktif = dipakai === kode;
      return '<button type="button" role="radio" aria-checked="' + aktif + '" class="' + (aktif ? 'aktif' : (d && kode === d.kode ? 'dilihat' : '')) +
        '" data-aksi="' + (kode === 'lokal' ? 'suaraLokal' : 'lihatSuara') + '" data-kode="' + kode + '">' + aman(label) + '</button>';
    }
    var panel = '';
    if (d) {
      var nama = aman(d.nama);
      // Layanan khusus suara (Deepgram) bukan penyedia ringkasan: kuncinya dimasukkan di sini, bahasanya dipilih di sini.
      var tentang = d.khusus_suara ? '<span class="keterangan">' + aman(d.harga) + ' ' + aman(d.catatan) + '</span>' : '';
      var kunciDi = d.khusus_suara
        ? '<span class="keterangan">Buka <b>' + aman(d.situs) + '</b>, masuk, lalu buat kunci (API key). ' +
          '<button type="button" class="tombol-garis kecil" data-aksi="bukaSitus" data-kode="' + d.kode + '">Buka situs</button></span>' +
          '<label class="label-isian" for="kunciSuara">Kunci ' + nama + '</label><div class="baris-kunci">' +
          '<input id="kunciSuara" data-kode="' + d.kode + '" type="password" class="isian kecil" autocomplete="off" spellcheck="false" placeholder="Tempel kunci, lalu tekan Simpan">' +
          '<button type="button" class="tombol-utama kecil" data-aksi="simpanKunciSuara">Simpan</button></div>' +
          '<span class="keterangan">Kunci disimpan terenkripsi di Windows dan tidak bisa dilihat lagi di sini.</span>' + tentang
        : '<span class="keterangan">Simpan kunci ' + nama + ' dulu di Penyedia ringkasan (di bawah), lalu kembali ke sini.</span>';
      var bahasaDg = d.kode === 'deepgram'
        ? '<span class="label-isian" id="labelBahasaSuara">Bahasa rapat</span><div class="chip-template" role="radiogroup" aria-labelledby="labelBahasaSuara">' +
          [['id', 'Indonesia'], ['multi', 'Campur bahasa']].map(function (b) {
            var aktifB = s.bahasa_deepgram === b[0];
            return '<button type="button" role="radio" aria-checked="' + aktifB + '" class="' + (aktifB ? 'aktif' : '') + '" data-aksi="bahasaSuara" data-nilai="' + b[0] + '">' + b[1] + '</button>';
          }).join('') + '</div><span class="keterangan">Indonesia paling akurat untuk rapat berbahasa Indonesia. Pilih Campur bahasa bila banyak kalimat berbahasa Inggris.</span>'
        : '';
      var hapusKunci = d.khusus_suara
        ? '<div class="baris-kunci"><span class="lencana lulus">' + ikon.centang + 'Kunci tersimpan di Windows Credential Manager</span>' +
          '<button type="button" class="tombol-garis kecil" data-aksi="hapusKunci" data-kode="' + d.kode + '">Hapus kunci</button></div>' + tentang
        : '';
      panel = '<div class="panel-layanan"><b>Transkrip lewat ' + nama + '</b>' + (!d.ada_kunci
        ? kunciDi
        : hapusKunci + bahasaDg + '<label class="label-isian" for="modelSuara">Nama model transkrip</label>' +
          '<input id="modelSuara" class="isian kecil" spellcheck="false" data-model-suara="' + d.kode + '" value="' + aman(d.model) + '">' +
          '<span class="keterangan">Bawaan: ' + aman(d.model_bawaan) + '. Bila ditolak, salin nama model terbaru dari situs layanan.</span>' +
          '<div class="baris-tombol"><button type="button" class="tombol-garis" data-aksi="ujiSuara" data-kode="' + d.kode + '">Uji koneksi</button>' +
          (dipakai === d.kode ? '<span class="lencana lulus">' + ikon.centang + 'Sedang dipakai</span>'
            : '<button type="button" class="tombol-utama" data-aksi="pakaiSuara" data-kode="' + d.kode + '">Pakai ' + nama + '</button>') + '</div>') + '</div>';
    }
    return '<div class="blok-penyedia"><h3>Transkrip suara</h3>' +
      '<div class="chip-template" role="radiogroup" aria-label="Transkrip suara">' + chip('lokal', 'Di laptop (Whisper)') +
      s.layanan.map(function (x) { return chip(x.kode, x.nama); }).join('') + '</div>' +
      '<p class="keterangan">' + (dipakai === 'lokal'
        ? 'Rekaman diproses di laptop ini. Transkrip lewat awan jauh lebih cepat, tetapi rekaman suara rapat dikirim ke layanan itu. DeepSeek dan Qwen belum menyediakan transkripsi; keduanya tetap bisa dipakai untuk ringkasan.'
        : 'Rekaman suara rapat dikirim ke ' + aman(s.nama) + ' untuk ditranskrip. Rapat bertanda Rahasia tidak pernah dikirim. Bila gagal, otomatis dikerjakan di laptop. Pemisahan pembicara tetap di laptop.') + '</p>' +
      panel + '</div>';
  }

  // Penyedia ringkasan: AI di laptop (bawaan) atau salah satu layanan awan. Kunci hanya bisa ditulis, tidak pernah ditampilkan.
  function namaPendek(d) { return d.nama.split(' (')[0]; }

  function gambarPenyedia(a) {
    var w = a.awan, daftar = w.layanan;
    var dipakai = w.aktif ? w.penyedia : 'lokal';
    var buka = keadaan.layananBuka || (w.aktif ? w.penyedia : 'gemini');
    var d = daftar.filter(function (x) { return x.kode === buka; })[0] || daftar[0];
    function chip(kode, label) {
      var aktif = dipakai === kode;
      return '<button type="button" role="radio" aria-checked="' + aktif + '" class="' + (aktif ? 'aktif' : (kode === d.kode ? 'dilihat' : '')) +
        '" data-aksi="' + (kode === 'lokal' ? 'pilihPenyedia' : 'lihatLayanan') + '" data-penyedia="' + kode + '" data-kode="' + kode + '">' + aman(label) + '</button>';
    }
    return '<div class="blok-penyedia"><h3>Penyedia ringkasan</h3>' +
      '<div class="chip-template" role="radiogroup" aria-label="Penyedia ringkasan">' + chip('lokal', 'AI di laptop') +
      daftar.map(function (x) { return chip(x.kode, namaPendek(x)); }).join('') + '</div>' +
      '<p class="keterangan">' + (dipakai === 'lokal'
        ? 'Semua diproses di laptop ini. Tidak ada yang dikirim ke internet.'
        : 'Isi rapat dikirim ke ' + aman(w.nama_penyedia) + ' untuk diringkas. Rapat bertanda Rahasia tidak pernah dikirim. Bila gagal, otomatis memakai AI di laptop.') + '</p>' +
      panelLayanan(d, dipakai) + '</div>';
  }

  function panelLayanan(d, dipakai) {
    var kode = d.kode, nama = aman(namaPendek(d)), lainnya = kode === 'lainnya';
    var langkah1 = lainnya
      ? '<li>Isi alamat layanan (diawali https://) dan nama model dari penyedia Anda.</li>'
      : '<li>Buka <b>' + aman(d.situs) + '</b>, masuk, lalu buat kunci (API key). ' +
        '<button type="button" class="tombol-garis kecil" data-aksi="bukaSitus" data-kode="' + kode + '">Buka situs</button></li>';
    var alamat = lainnya
      ? '<label class="label-isian" for="alamatLainnya">Alamat layanan</label><div class="baris-kunci">' +
        '<input id="alamatLainnya" class="isian kecil" spellcheck="false" placeholder="https://" value="' + aman(d.alamat) + '">' +
        '<button type="button" class="tombol-garis kecil" data-aksi="simpanAlamat">Simpan alamat</button></div>'
      : '';
    var kunci = d.ada_kunci
      ? '<div class="baris-kunci"><span class="lencana lulus">' + ikon.centang + 'Kunci tersimpan di Windows Credential Manager</span>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="hapusKunci" data-kode="' + kode + '">Hapus kunci</button></div>'
      : '<label class="label-isian" for="kunciLayanan">Kunci ' + nama + '</label><div class="baris-kunci">' +
        '<input id="kunciLayanan" data-kode="' + kode + '" type="password" class="isian kecil" autocomplete="off" spellcheck="false" placeholder="Tempel kunci, lalu tekan Simpan">' +
        '<button type="button" class="tombol-utama kecil" data-aksi="simpanKunci">Simpan</button></div>' +
        '<span class="keterangan">Kunci disimpan terenkripsi di Windows dan tidak bisa dilihat lagi di sini.</span>';
    var model = d.ada_kunci
      ? '<label class="label-isian" for="modelLayanan">Nama model</label>' +
        '<input id="modelLayanan" class="isian kecil" spellcheck="false" ' + (kode === 'gemini' ? 'data-atur="model_gemini"' : 'data-model-layanan="' + kode + '"') +
        ' value="' + aman(d.model) + '"><span class="keterangan">Bawaan: ' + aman(d.model_bawaan || 'isi sendiri') +
        '. Bila ditolak, salin nama model terbaru dari situs layanan.</span>'
      : '';
    var usang = d.model_usang
      ? '<div class="peringatan"><b>Model ' + aman(d.model_usang.model) + ' sudah usang.</b> ' + aman(d.model_usang.alasan) +
        ' Disarankan <b>' + aman(d.model_usang.pengganti) + '</b>. Tidak diganti sebelum Anda memilih.' +
        '<div class="baris-tombol"><button type="button" class="tombol-utama kecil" data-aksi="gantiModelUsang" data-kode="' + kode + '">Ganti ke ' + aman(d.model_usang.pengganti) + '</button>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="abaikanModelUsang" data-kode="' + kode + '">Biarkan</button></div></div>'
      : '';
    var bawah = d.ada_kunci
      ? '<div class="baris-tombol"><button type="button" class="tombol-garis" data-aksi="ujiKoneksi" data-kode="' + kode + '">Uji koneksi</button>' +
        (dipakai === kode ? '<span class="lencana lulus">' + ikon.centang + 'Sedang dipakai</span>'
          : '<button type="button" class="tombol-utama" data-aksi="pakaiLayanan" data-kode="' + kode + '">Pakai ' + nama + '</button>') + '</div>'
      : '';
    return '<div class="panel-layanan"><b>' + aman(d.nama) + '</b><span class="keterangan">' + aman(d.harga) + '</span>' +
      '<ol class="langkah-layanan">' + langkah1 + '<li>Tempel kunci di bawah, tekan <b>Simpan</b>.</li>' +
      '<li>Tekan <b>Pakai ' + nama + '</b>. Peringatan privasi muncul sekali.</li></ol>' + alamat + kunci + model + usang + bawah + '</div>';
  }

  function segarkanAtur(pesan) {
    return api.ambil_pengaturan().then(function (a) {
      keadaan.atur = a;
      catatAwan(a);
      gambarUtama();
      if (pesan) beriTahu(pesan);
    });
  }

  // Kamus ringkas: satu baris per istilah, isian tambah dalam satu baris
  function gambarKamus(a) {
    var ubah = keadaan.ubahIstilah || { benar: '', arti: '', salah: '' };
    return '<p class="keterangan">Nama dan istilah yang sering salah dengar. Dipakai Whisper sebagai petunjuk dan AI untuk membetulkan ejaan.</p>' +
      '<div class="form-istilah">' +
      '<input id="istilahBenar" class="isian kecil" placeholder="Istilah, misalnya notulensi" aria-label="Penulisan benar" value="' + aman(ubah.benar) + '">' +
      '<input id="istilahArti" class="isian kecil" placeholder="Arti (boleh kosong)" aria-label="Arti" value="' + aman(ubah.arti) + '">' +
      '<input id="istilahSalah" class="isian kecil" placeholder="Salah dengar, pisahkan koma" aria-label="Salah dengar" value="' + aman(ubah.salah) + '">' +
      '<button type="button" class="tombol-utama kecil" data-aksi="simpanIstilah">' + (keadaan.ubahIstilah ? 'Simpan' : 'Tambah') + '</button>' +
      (keadaan.ubahIstilah ? '<button type="button" class="tombol-garis kecil" data-aksi="batalIstilah">Batal</button>' : '') + '</div>' +
      '<div class="tabel-kamus" role="table" aria-label="Kamus istilah, ' + a.kamus.length + ' istilah">' +
      '<div class="baris-kamus kepala-kamus" role="row"><span role="columnheader">Istilah</span><span role="columnheader">Arti</span>' +
      '<span role="columnheader">Salah dengar</span><span></span></div>' +
      (a.kamus.length ? a.kamus.map(function (i, k) {
        return '<div class="baris-kamus" role="row"><span role="cell"><b>' + aman(i.benar) + '</b></span><span role="cell">' + aman(i.arti) +
          '</span><span role="cell">' + aman(i.salah) + '</span><span role="cell" class="aksi-kamus">' +
          '<button type="button" data-aksi="ubahIstilah" data-i="' + k + '" aria-label="Ubah ' + aman(i.benar) + '" title="Ubah">' + ikon.pensil + '</button>' +
          '<button type="button" data-aksi="hapusIstilah" data-i="' + k + '" aria-label="Hapus ' + aman(i.benar) + '" title="Hapus">&times;</button></span></div>';
      }).join('') : '<div class="baris-kamus"><span class="keterangan">Kamus masih kosong.</span></div>') + '</div>' +
      '<span class="keterangan">' + a.kamus.length + ' istilah</span>';
  }

  function terimaPengaturan(h, pesan) {
    if (!h.ok) { beriTahu(h.pesan); return false; }
    keadaan.atur = h;
    if (h.nilai) { keadaan.info.pemilik = h.nilai.nama_pemilik; terapkanTampilan(h.nilai); }
    if (pesan) beriTahu(pesan);
    return true;
  }

  // Beranda: semua rapat dan catatan yang sudah tersedia

  var kunciLayarLalu = '';

  function gambarBeranda() {
    if (!daftarTampil().length) return gambarBerandaKosong();
    var d = daftarTampil();
    // Perlu perhatian: tertahan atau gagal, lalu yang baru selesai dan belum dibuka
    var perlu = d.filter(function (r) { return r.perhatian || r.baru; });
    function baris(r, tanda) {
      var info = [r.tanggal + ' · ' + r.jam_mulai, r.durasi].filter(Boolean).join(' · ');
      return '<button type="button" class="baris-beranda" data-aksi="pilihRapat" data-id="' + r.id + '">' +
        '<span class="isi-baris"><span class="judul">' + aman(r.judul) + '</span>' +
        (r.kalimat ? '<span class="kalimat">' + aman(r.kalimat) + '</span>' : '') + '</span>' +
        '<span class="sisi-baris">' + (tanda || '') + '<span class="keterangan">' + aman(info) + '</span></span></button>';
    }
    var kelompokPerlu = perlu.length
      ? '<section aria-labelledby="judulPerlu"><h2 id="judulPerlu" class="judul-bagian">Perlu perhatian</h2><div class="daftar-beranda">' +
        perlu.map(function (r) {
          var tanda = r.perhatian === 'gagal' ? '<span class="pil bahaya">Gagal</span>'
            : r.perhatian === 'tertahan' ? '<span class="pil tahan">Tertahan</span>'
            : '<span class="pil baru">Baru selesai</span>';
          return baris(r, tanda);
        }).join('') + '</div></section>'
      : '';
    var sisa = d.filter(function (r) { return perlu.indexOf(r) < 0; });
    var batas = 12;
    var kelompokTerbaru = sisa.length
      ? '<section aria-labelledby="judulTerbaru"><h2 id="judulTerbaru" class="judul-bagian">Terbaru</h2><div class="daftar-beranda">' +
        sisa.slice(0, batas).map(function (r) {
          return baris(r, r.diproses ? '<span class="pil">' + aman(r.status) + '</span>' : (!r.siap ? '<span class="pil">' + aman(r.status) + '</span>' : ''));
        }).join('') + '</div>' +
        (sisa.length > batas ? '<p class="keterangan">' + (sisa.length - batas) + ' rapat lain ada di daftar kiri.</p>' : '') + '</section>'
      : '';
    return '<div class="tengah muncul"><div class="lebar-sedang" style="max-width:820px">' +
      '<div><h1 class="judul-halaman">Rapat</h1></div>' + kotakUnduh() +
      kelompokPerlu + kelompokTerbaru + '</div></div>';
  }

  // Menu klik kanan pada daftar rapat

  var MENU_RAPAT = [['buka', 'Buka'], ['judul', 'Ganti judul'], ['ekspor', 'Ekspor'], ['folder', 'Buka folder audio'],
    ['hapus', 'Hapus audio atau rapat', true]];

  function tutupMenu() {
    var m = document.getElementById('menuKonteks');
    if (m) m.remove();
    document.querySelectorAll('[data-aksi="menuLainnya"]').forEach(function (b) { b.setAttribute('aria-expanded', 'false'); });
  }

  // Menu kecil di luar jendela utama (klik kanan di daftar, tombol Lainnya): diperbesar sendiri mengikuti Ctrl +/-.
  // butir: [{aksi, pilih, id, teks, bahaya, mati}]. rataKanan: sisi kanan menu sejajar dengan x (untuk tombol di pojok kanan).
  function tampilMenu(butir, x, y, rataKanan) {
    tutupMenu();
    var menu = document.createElement('div');
    menu.id = 'menuKonteks';
    menu.className = 'menu-konteks';
    menu.setAttribute('role', 'menu');
    menu.innerHTML = butir.map(function (b) {
      return '<button type="button" role="menuitem" data-aksi="' + b.aksi + '" data-pilih="' + b.pilih + '"' +
        (b.id != null ? ' data-id="' + b.id + '"' : '') + (b.mati ? ' disabled' : '') + (b.bahaya ? ' class="bahaya"' : '') + '>' + b.teks + '</button>';
    }).join('');
    menu.style.zoom = skala;
    document.body.appendChild(menu);
    var lebar = menu.offsetWidth * skala, tinggi = menu.offsetHeight * skala;
    var kiri = rataKanan ? x - lebar : x;
    menu.style.left = Math.max(8, Math.min(kiri, innerWidth - lebar - 8)) / skala + 'px';
    menu.style.top = Math.min(y, innerHeight - tinggi - 8) / skala + 'px';
    var pertama = menu.querySelector('button:not([disabled])');
    if (pertama) pertama.focus();
    return menu;
  }

  // Ingat apakah kartu Identitas Rapat sedang dibuka, supaya tidak menutup sendiri saat halaman digambar ulang
  document.addEventListener('toggle', function (e) {
    if (e.target.classList && e.target.classList.contains('kartu-lipat')) keadaan.identitasBuka = e.target.open;
  }, true);

  document.addEventListener('contextmenu', function (e) {
    var kartu = e.target.closest('[data-aksi="pilihRapat"]');
    if (!kartu || MINI) return;
    e.preventDefault();
    // Tombol Menu di keyboard tidak membawa posisi kursor: menu dibuka di bawah kartunya
    var kotak = kartu.getBoundingClientRect();
    tampilMenu(MENU_RAPAT.map(function (m) { return { aksi: 'menuRapat', pilih: m[0], id: kartu.dataset.id, teks: m[1], bahaya: m[2] }; }),
      e.clientX || kotak.left + 16, e.clientY || kotak.bottom, false);
  });

  document.addEventListener('mousedown', function (e) {
    if (!e.target.closest('#menuKonteks') && !e.target.closest('[data-aksi="menuLainnya"]')) tutupMenu();
  });
  window.addEventListener('wheel', function (e) {
    if (!e.ctrlKey || MINI) return;
    e.preventDefault();
    geserSkala(e.deltaY < 0 ? 1 : -1);
  }, { passive: false });
  window.addEventListener('blur', tutupMenu);

  // Halaman utama

  function gambarBerandaKosong() {
    return '<div class="tengah muncul"><div class="lebar-sedang">' +
      '<div><h1 class="judul-halaman">Belum ada rapat</h1>' +
      '<p style="margin-top:8px;color:var(--redup)">Mulai dengan merekam, atau impor rekaman yang sudah ada.</p></div>' + kotakUnduh() +
      '<div class="kisi-dua">' +
      '<button type="button" class="kartu-pilihan" data-aksi="rekam"><span style="width:44px;height:44px;border-radius:50%;background:var(--rekam);display:flex;align-items:center;justify-content:center"><span class="titik-putih" style="width:14px;height:14px"></span></span>' +
      '<b>Rekam rapat pertama</b><span>Mikrofon dan suara peserta Zoom, Meet, atau Teams terekam bersama. Tanpa bot.</span></button>' +
      '<button type="button" class="kartu-pilihan putus" data-aksi="impor"><span style="width:44px;height:44px;border-radius:12px;background:var(--nila-muda);color:var(--nila);display:flex;align-items:center;justify-content:center">' + ikon.impor + '</span>' +
      '<b>Impor rekaman</b><span>MP3, M4A, WAV, MP4, OGG, termasuk rekaman Zoom dan Fathom, dan paket .simak dari Simak Android.</span></button>' +
      '</div></div></div>';
  }

  // Katalog tipe notulen: tiap tipe dijelaskan (untuk apa, apa isinya), seperti pemilih template di Fathom.
  // Urutan sudah dikelompokkan per kategori oleh Python; label kategori tampil di tiap kartu supaya kisinya padat.
  function gambarKatalog(r) {
    return '<div class="katalog-tipe muncul kisi-tipe" role="group" aria-label="Pilih tipe notulen">' + r.templates.map(function (t) {
      var dipilih = t.kode === keadaan.template;
      return '<div class="kartu-tipe' + (dipilih ? ' dipilih' : '') + '">' +
        '<span class="kategori-tipe">' + aman(t.kategori || 'Lainnya') + '</span>' +
        '<div class="kepala-tipe"><b>' + aman(t.nama) + '</b>' +
        (t.disarankan ? '<span class="label-saran">disarankan</span>' : '') +
        (t.ada ? '<span class="lencana lulus kecil">Sudah dibuat</span>' : '') + '</div>' +
        '<p>' + aman(t.deskripsi) + '</p>' +
        (t.cocok_untuk && t.cocok_untuk.length ? '<span class="label-isian">Biasanya untuk</span><ul>' + t.cocok_untuk.map(function (c) { return '<li>' + aman(c) + '</li>'; }).join('') + '</ul>' : '') +
        '<span class="label-isian">Isi notulen</span><span class="keterangan">' + t.bagian.map(aman).join(', ') + '</span>' +
        '<button type="button" class="tombol-garis kecil" data-aksi="pilihTemplate" data-kode="' + aman(t.kode) + '"' + (dipilih ? ' aria-current="true"' : '') + '>' +
        (dipilih ? 'Tipe yang dipakai' : 'Pilih tipe ini') + '</button></div>';
    }).join('') + '</div>';
  }

  function gambarRingkasan(r) {
    var terpilih = r.templates.filter(function (t) { return t.kode === keadaan.template; })[0];
    // Barisan tombol hanya memuat yang relevan; sisanya ada di katalog, supaya baris tidak penuh bila tipenya banyak
    var terlihat = r.templates.filter(function (t) { return t.ada || t.disarankan || t.kode === keadaan.template; });
    var chip = '<div class="chip-template" role="tablist" aria-label="Template ringkasan">' + terlihat.map(function (t) {
      return '<button type="button" role="tab" aria-selected="' + (t.kode === keadaan.template) + '" class="' + (t.kode === keadaan.template ? 'aktif' : '') +
        '" data-aksi="pilihTemplate" data-kode="' + aman(t.kode) + '" title="' + aman(t.deskripsi) + '">' + aman(t.nama) +
        (t.disarankan ? '<span class="label-saran">disarankan</span>' : '') +
        (t.ada ? '<span class="titik-ada" aria-label="sudah dibuat"></span>' : '') + '</button>';
    }).join('') + '<button type="button" class="tombol-garis kecil" data-aksi="ubahKatalog" aria-expanded="' + !!keadaan.katalogBuka + '">' +
      (keadaan.katalogBuka ? 'Tutup daftar tipe' : 'Semua tipe notulen (' + r.templates.length + ')') + '</button></div>' +
      (terpilih && !keadaan.katalogBuka ? '<div class="info-tipe"><p><b>' + aman(terpilih.nama) + '</b>: ' + aman(terpilih.deskripsi) + '</p>' +
        (terpilih.cocok_untuk && terpilih.cocok_untuk.length ? '<p class="keterangan">Biasanya untuk: ' + terpilih.cocok_untuk.map(aman).join('; ') + '.</p>' : '') + '</div>' : '') +
      (keadaan.katalogBuka ? gambarKatalog(r) : '');

    var ring = keadaan.ringkasan;
    var namaTemplate = (r.templates.filter(function (t) { return t.kode === keadaan.template; })[0] || {}).nama || '';
    if (!ring) return chip + '<div class="keterangan">Memuat ringkasan…</div>';
    if (!r.ada_transkrip) return gambarBelumDiproses(r);
    var p = r.proses;
    var menulis = p && p.aktif && p.langkah === 'ringkas';
    var tambahan = gambarBab(r) + gambarUsulan(r);
    if (menulis) {
      // AI sedang menulis: tampilkan teksnya sambil ditulis
      var namaDitulis = (r.templates.filter(function (t) { return t.kode === p.template; })[0] || {}).nama || 'template yang disarankan';
      return chip + '<div class="kotak-menulis muncul" aria-live="polite"><div class="baris-menulis"><span class="titik-denyut nila"></span>' +
        '<b>AI sedang menulis ringkasan ' + aman(namaDitulis) + '</b><span class="keterangan">' + p.persen + '%' +
        (sisaWaktu(r) ? ' · ' + sisaWaktu(r).toLowerCase() : '') + '</span>' +
        '<button type="button" class="tombol-kecil" data-aksi="batalkanProses">Batalkan</button></div>' +
        '<div id="teksMengalir" class="teks-mengalir">' + (keadaan.teksMengalir ? markdownKeKartu(keadaan.teksMengalir) : '<span class="keterangan">Menunggu kata pertama dari AI…</span>') +
        '</div></div>' + tambahan;
    }
    if (!ring.ada) {
      return chip + '<div class="belum-dibuat"><span>Ringkasan dengan template <b>' + aman(namaTemplate) + '</b> belum dibuat untuk rapat ini.</span>' +
        '<button type="button" class="tombol-utama" data-aksi="buatRingkasan">Buat ringkasan dengan AI di laptop</button>' +
        '<span class="keterangan">Teks muncul langsung saat AI menulis. Template dengan titik hijau sudah punya ringkasan.</span></div>' + tambahan;
    }
    var status = ring.masalah.length
      ? '<span class="lencana masalah">Pemeriksa: ' + ring.masalah.length + ' masalah</span>'
      : '<span class="lencana lulus">' + ikon.centang + 'Diperiksa otomatis: LULUS</span>';
    var kunci = kunciRingkasan();
    var menyunting = keadaan.sunting && keadaan.sunting.kunci === kunci;
    var tombolRiwayat = ring.jumlah_riwayat
      ? '<button type="button" class="tombol-kecil" data-aksi="ubahRiwayat" aria-expanded="' + !!(keadaan.riwayat && keadaan.riwayat.kunci === kunci) +
        '" title="Versi ringkasan sebelumnya, bisa dikembalikan">Riwayat (' + ring.jumlah_riwayat + ')</button>' : '';
    return chip +
      '<div class="status-periksa">' + status +
      (ring.diubah ? '<span class="lencana disunting" title="Ringkasan ini sudah diubah dari hasil asli AI">Disunting ' + aman(waktuUbah(ring.diubah)) + '</span>' : '') +
      '<span class="keterangan">' + aman(ring.sumber) + (ring.lama ? ', ' + aman(ring.lama) : '') + '.' +
        (r.transkrip_info ? ' Transkrip: ' + aman(r.transkrip_info.label) + (r.transkrip_info.lama ? ', ' + aman(r.transkrip_info.lama) : '') + '.' : '') +
        ' Klik waktu untuk melihat kalimat aslinya.</span>' +
      '<span class="aksi-ringkasan">' +
      (menyunting ? '' :
        '<button type="button" class="tombol-kecil" data-aksi="mulaiSunting" title="Ubah teks ringkasan sendiri. Versi lama tersimpan di Riwayat.">Sunting</button>' +
        '<button type="button" class="tombol-kecil" data-aksi="bukaKoreksi" title="Tulis koreksinya, AI memperbaiki bagian yang berkaitan. Anda memeriksa dulu sebelum disimpan.">Koreksi dengan AI</button>' + tombolRiwayat) +
      '<button type="button" class="tombol-kecil" data-aksi="salinNotulen" title="Salin notulen lengkap: peserta, ringkasan, bab, tindak lanjut, dan transkrip. Nama dan lembaga diperiksa dulu.">Salin notulen</button>' +
      '<button type="button" class="tombol-kecil" data-aksi="buatRingkasan" title="Buat ulang ringkasan dengan template ini. Versi yang sekarang tetap tersimpan di Riwayat.">Buat ulang</button></span></div>' +
      '<div id="blokKoreksi">' + gambarKoreksi(r) + '</div>' + gambarRiwayat(r) +
      (ring.masalah.length ? '<ul class="daftar-masalah">' + ring.masalah.map(function (m) { return '<li>' + aman(m) + '</li>'; }).join('') + '</ul>' : '') +
      (ring.nama_berubah ? '<div class="peringatan"><b>Nama pembicara sudah diganti sejak ringkasan ini dibuat.</b> Ringkasan masih memakai nama lama.</div>' : '') +
      (r.catatan_awan ? '<div class="peringatan dengan-tutup"><span><b>Catatan AI awan.</b> ' + aman(r.catatan_awan) +
        (r.bab.length ? '' : ' Bab rapat belum dibuat; tekan Buat ulang bila ingin mencobanya lagi.') + '</span>' +
        '<button type="button" class="tutup-peringatan" data-aksi="tutupCatatanAwan" aria-label="Tutup catatan ini" title="Tutup">&times;</button></div>' : '') +
      (jumlahTebakan(r) ? '<div class="peringatan" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap"><span><b>Simak menebak nama ' + jumlahTebakan(r) +
        ' pembicara</b> dari isi pembicaraan. Periksa dulu sebelum dipakai.</span><button type="button" class="tombol-garis kecil" data-aksi="tab" data-tab="pembicara">Lihat tebakan</button></div>' : '') +
      gambarBab(r) +
      (menyunting ? gambarEditor() :
        '<div class="muncul" style="display:flex;flex-direction:column;gap:16px">' +
        markdownKeKartu(ring.isi, { tugasSelesai: new Set(r.tugas_selesai || []) }) + '</div>') + gambarUsulan(r);
  }

  // Sunting, koreksi, dan riwayat ringkasan

  function kunciRingkasan() { return (keadaan.rapat ? keadaan.rapat.id : '') + '|' + keadaan.template; }

  function waktuUbah(iso) {
    var d = new Date(iso);
    return isNaN(d) ? '' : d.toLocaleString('id-ID', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  }

  function gambarEditor() {
    return '<article class="kartu kartu-sunting"><h2>Sunting ringkasan</h2>' +
      '<span class="keterangan">Ubah teks langsung. Format: judul bagian diawali ##, daftar diawali tanda -, rujukan waktu seperti [12:30]. ' +
      'Versi sebelumnya tersimpan di Riwayat, jadi bisa dikembalikan.</span>' +
      '<textarea id="teksSunting" class="isian-panjang" rows="20" spellcheck="true" aria-label="Isi ringkasan" data-masukan="sunting">' + aman(keadaan.sunting.teks) + '</textarea>' +
      '<div class="baris-aksi"><button type="button" class="tombol-utama" data-aksi="simpanSunting">Simpan suntingan</button>' +
      '<button type="button" class="tombol-garis" data-aksi="batalSunting">Batal</button></div></article>';
  }

  function gambarKoreksi(r) {
    var k = keadaan.koreksi;
    if (!k || k.kunci !== kunciRingkasan()) return '';
    var aksiTutup = '<button type="button" class="tombol-garis kecil" data-aksi="tutupKoreksi">Tutup</button>';
    if (k.fase === 'kerja') {
      return '<div class="kotak-menulis muncul" aria-live="polite"><div class="baris-menulis"><span class="titik-denyut nila"></span>' +
        '<b>AI sedang memperbaiki ringkasan</b><span class="keterangan">Hanya bagian yang berkaitan dengan koreksi Anda. Belum ada yang disimpan.</span>' +
        '<button type="button" class="tombol-kecil" data-aksi="batalkanKoreksi">Batalkan</button></div></div>';
    }
    if (k.fase === 'usulan') {
      var perubahan = (k.perubahan || []).map(function (p) {
        return '<div class="perubahan">' +
          (p.sebelum ? '<div class="sebelum"><span class="penanda">Sebelum</span>' + aman(p.sebelum) + '</div>' : '') +
          (p.sesudah ? '<div class="sesudah"><span class="penanda">Sesudah</span>' + aman(p.sesudah) + '</div>' : '') + '</div>';
      }).join('');
      return '<article class="kartu kartu-koreksi"><h2>Usulan perbaikan</h2>' +
        '<span class="keterangan">Periksa perubahan di bawah. Ringkasan baru disimpan hanya bila Anda menekan Terapkan; versi lama tetap ada di Riwayat.</span>' +
        perubahan +
        (k.masalah_baru && k.masalah_baru.length ? '<div class="peringatan"><b>Pemeriksa otomatis menemukan hal baru pada usulan ini:</b><ul>' +
          k.masalah_baru.map(function (m) { return '<li>' + aman(m) + '</li>'; }).join('') + '</ul></div>' : '') +
        '<div class="baris-aksi"><button type="button" class="tombol-utama" data-aksi="terapkanKoreksi">Terapkan perbaikan</button>' +
        '<button type="button" class="tombol-garis" data-aksi="buangKoreksi">Buang usulan</button></div></article>';
    }
    return '<article class="kartu kartu-koreksi"><h2>Koreksi dengan AI</h2>' +
      '<span class="keterangan">Tulis apa yang salah dan yang benar, dengan bahasa biasa. Contoh: Kegiatan berlangsung 29 November sampai 20 Desember, bukan hanya 6 Desember.' +
      (r.rahasia ? ' Rapat ini Rahasia, jadi hanya AI di laptop yang dipakai.' : '') + '</span>' +
      (k.galat ? '<div class="peringatan penting">' + aman(k.galat) + '</div>' : '') +
      '<textarea id="teksKoreksi" class="isian-panjang" rows="3" maxlength="600" placeholder="Tulis koreksinya di sini" aria-label="Koreksi untuk ringkasan" data-masukan="koreksi">' +
      aman(k.teks || '') + '</textarea>' +
      '<div class="baris-aksi"><button type="button" class="tombol-utama" data-aksi="kirimKoreksi">Minta AI memperbaiki</button>' + aksiTutup + '</div></article>';
  }

  function gambarRiwayat(r) {
    var h = keadaan.riwayat;
    if (!h || h.kunci !== kunciRingkasan()) return '';
    if (!h.daftar) return '<div class="keterangan">Memuat riwayat…</div>';
    if (!h.daftar.length) return '<article class="kartu"><h2>Riwayat ringkasan</h2><span class="keterangan">Belum ada versi lama.</span></article>';
    return '<article class="kartu kartu-riwayat"><h2>Riwayat ringkasan</h2>' +
      '<span class="keterangan">Versi lama, terbaru di atas. Mengembalikan tidak menghapus apa pun: versi yang sekarang ikut masuk riwayat.</span>' +
      '<ul class="daftar-riwayat">' + h.daftar.map(function (v) {
        return '<li><div><b>' + aman(waktuUbah(v.diganti)) + '</b> <span class="keterangan">' + aman(v.alasan) + '</span>' +
          '<div class="awal-riwayat">' + aman(v.awal) + '</div></div>' +
          '<button type="button" class="tombol-kecil" data-aksi="kembalikanRingkasan" data-id="' + v.id + '">Kembalikan</button></li>';
      }).join('') + '</ul></article>';
  }

  function gambarBab(r) {
    if (!r.bab || !r.bab.length) return '';
    return '<article class="kartu"><h2>Bab rapat</h2><ol class="daftar-bab">' + r.bab.map(function (b) {
      return '<li><button type="button" class="waktu" data-aksi="lompat" data-waktu="' + b.waktu + '" title="Lihat di transkrip">' + b.waktu + '</button>' +
        '<div><b>' + aman(b.judul) + '</b>' + (b.ringkas ? '<span class="keterangan">' + aman(b.ringkas) + '</span>' : '') + '</div></li>';
    }).join('') + '</ol></article>';
  }

  function gambarUsulan(r) {
    if (!r.usulan_istilah || !r.usulan_istilah.length) return '';
    return '<article class="kartu kartu-usulan"><h2>Usulan istilah untuk kamus</h2>' +
      '<span class="keterangan">Istilah ini muncul di rapat. Masukkan ke kamus supaya tertulis benar di rapat berikutnya.</span>' +
      '<div class="chip-template">' + r.usulan_istilah.map(function (u) {
        return '<button type="button" data-aksi="tambahIstilah" data-teks="' + aman(u) + '">+ ' + aman(u) + '</button>';
      }).join('') + '</div></article>';
  }

  // Antrean kerja: belum diproses, sedang diproses, tertahan atau gagal

  var JENIS = [['online', 'Online (Zoom, Meet, Teams)'], ['tatap_muka', 'Tatap muka'], ['campuran', 'Campuran']];
  // Label langkah transkrip mengikuti mesin yang benar-benar dipakai (dicatat antrean); rapat lama tanpa catatan tidak ditebak
  function langkahProses(p) {
    var mesin = p && p.mesin_transkrip;
    return [['transkrip', 'Mentranskrip suara' + (mesin ? ' (' + mesin + ')' : '')], ['pisah', 'Memisahkan pembicara'],
      ['ringkas', 'Membuat ringkasan dengan template yang disarankan']];
  }

  function gambarBelumDiproses(r) {
    if (!r.bisa_diproses) {
      return '<div class="belum-dibuat">Rekaman ini belum ditranskrip, jadi ringkasan belum bisa dibuat.</div>';
    }
    var jenis = keadaan.jenisProses || r.jenis || 'campuran';
    return '<div class="belum-dibuat muncul"><b style="font-size:16px">Rekaman ini belum diproses</b>' +
      '<span>Simak akan mentranskrip, memisahkan pembicara, lalu membuat ringkasan. ' + (keadaan.awanAktif || keadaan.suaraNama
          ? 'Pemisahan pembicara di laptop ini; transkrip ' + (keadaan.suaraNama ? 'lewat ' + aman(keadaan.suaraNama) + ' (awan)' : 'di laptop ini') +
            '; ringkasan ' + (keadaan.awanAktif ? 'memakai ' + aman(keadaan.awanNama || 'layanan awan') + ' (awan)' : 'di laptop ini') + ', kecuali rapat Rahasia.'
          : 'Semuanya di laptop ini, berjalan sendiri satu per satu.') + '</span>' +
      '<span class="keterangan" style="font-weight:600">Jenis rapat (membantu memisahkan pembicara)</span>' +
      '<div class="chip-template" role="radiogroup" aria-label="Jenis rapat">' + JENIS.map(function (j) {
        return '<button type="button" role="radio" aria-checked="' + (j[0] === jenis) + '" class="' + (j[0] === jenis ? 'aktif' : '') +
          '" data-aksi="pilihJenis" data-jenis="' + j[0] + '">' + j[1] + '</button>';
      }).join('') + '</div>' +
      '<button type="button" class="tombol-utama" data-aksi="prosesSekarang">Proses sekarang</button></div>';
  }

  function gambarSedangDiproses(r) {
    var p = r.proses;
    var LANGKAH_PROSES = langkahProses(p);
    var urutan = LANGKAH_PROSES.map(function (l) { return l[0]; });
    var posisi = urutan.indexOf(p.langkah);
    var eta = sisaWaktu(r);
    return '<section class="kartu-proses muncul" aria-live="polite">' +
      '<div style="display:flex;flex-direction:column;gap:4px"><h2>' + (p.status === 'menunggu' ? 'Menunggu giliran' : 'Sedang diproses') + '</h2>' +
      (eta ? '<span class="sisa-waktu">' + eta + '</span>' : '') +
      '<span class="keterangan">' + (p.status === 'menunggu'
        ? 'Rapat lain sedang dikerjakan. Rapat ini menyusul otomatis.'
        : 'Anda boleh membuka rapat lain atau menutup Simak; proses dilanjutkan saat dibuka lagi.') + '</span></div>' +
      '<div class="bilah-proses" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + p.persen + '">' +
      '<div style="width:' + p.persen + '%"></div></div>' +
      '<ol class="langkah-proses">' + LANGKAH_PROSES.map(function (l, i) {
        var keadaanLangkah = i < posisi ? 'beres' : (i === posisi && p.status === 'berjalan' ? 'jalan' : 'nanti');
        return '<li class="' + keadaanLangkah + '"><span class="tanda-langkah" aria-hidden="true">' +
          (keadaanLangkah === 'beres' ? '&#10003;' : (keadaanLangkah === 'jalan' ? '&bull;' : '')) + '</span>' +
          '<span>' + l[1] + '</span>' + (keadaanLangkah === 'jalan' ? '<span class="keterangan">' + p.persen + '%</span>' : '') + '</li>';
      }).join('') + '</ol>' +
      (p.pesan ? '<span class="keterangan">' + aman(p.pesan) + '</span>' : '') +
      '<button type="button" class="tombol-garis" style="align-self:flex-start" data-aksi="batalkanProses">Batalkan</button></section>';
  }

  function gambarProsesTerhenti(r) {
    var p = r.proses;
    if (!p || p.aktif || p.status === 'selesai') return '';
    var judul = { tertahan: 'Ringkasan tertahan: AI belum siap', gagal: 'Proses gagal di langkah: ' + p.nama_langkah,
      dibatalkan: 'Proses dibatalkan di langkah: ' + p.nama_langkah }[p.status] || p.status;
    var tanpaModel = /belum diunduh/.test(p.pesan || '');
    var tanpaSuara = /Model suara belum ada/.test(p.pesan || '');
    var tombol = tanpaSuara
      ? '<button type="button" class="tombol-utama" data-aksi="mulaiUnduh">Unduh model suara</button>'
      : p.status === 'tertahan' && !tanpaModel
      ? '<button type="button" class="tombol-utama" data-aksi="jalankanOllama">Jalankan Ollama</button>' +
        '<button type="button" class="tombol-garis" data-aksi="ulangiProses">Coba lagi</button>'
      : '<button type="button" class="tombol-utama" data-aksi="ulangiProses">Coba lagi dari langkah ini</button>';
    return '<div class="peringatan penting" role="alert" style="display:flex;flex-direction:column;gap:10px;align-items:flex-start">' +
      '<span><b>' + aman(judul) + '</b>' + (p.pesan ? '<br>' + aman(p.pesan) : '') +
      (tanpaModel ? '<br>Unduh model sekali lewat Terminal dengan perintah <code>ollama pull</code>, lalu tekan Coba lagi.' : '') +
      (r.ada_transkrip ? '<br>Transkrip yang sudah jadi tetap tersimpan.' : '') + '</span>' +
      '<div style="display:flex;gap:8px;flex-wrap:wrap">' + tombol + '</div></div>';
  }

  // Peta pikiran: dihitung di laptop dari bab, pembicara, dan ringkasan; gambarnya SVG berlatar putih (sama di layar dan PNG)
  function gambarPeta(r) {
    if (!r.ada_transkrip) return '<div class="belum-dibuat">Peta pikiran dibuat sesudah rekaman ditranskrip.</div>';
    // Tanda bahan peta: berubah bila ringkasan, bab, atau nama pembicara berubah, sehingga peta lama tidak bertahan
    var ring = keadaan.ringkasan;
    var tanda = [r.id, keadaan.template, ring && ring.ada ? (ring.isi || '').length + ':' + (ring.diubah || '') : '-',
      JSON.stringify(r.bab || []), (r.peserta || []).map(function (x) { return x.nama || x.label; }).join('|')].join('#');
    var p = keadaan.peta;
    if (!p || p.tanda !== tanda) {
      if (!keadaan.petaMuat || keadaan.petaMuat !== tanda) {
        keadaan.petaMuat = tanda;
        var id = r.id, kode = keadaan.template;
        api.peta_pikiran(id, kode).then(function (h) {
          if (keadaan.petaMuat === tanda) keadaan.petaMuat = false;
          keadaan.peta = Object.assign({ id: id, kode: kode, tanda: tanda }, h);
          if (keadaan.tab === 'peta') gambarUtama();
        }).catch(function () {
          if (keadaan.petaMuat === tanda) keadaan.petaMuat = false;
          keadaan.peta = { id: id, kode: kode, tanda: tanda, ada: false, galat: true };
          if (keadaan.tab === 'peta') gambarUtama();
        });
      }
      return '<div class="memuat">Menyusun peta…</div>';
    }
    if (p.galat) return '<div class="belum-dibuat">Peta belum bisa disusun. Tutup rapat ini lalu buka lagi.</div>';
    if (!p.ada) return '<div class="belum-dibuat">Belum ada bahan untuk peta. Peta disusun dari bab rapat dan ringkasan; buat ringkasan dulu di tab Ringkasan.</div>';
    return '<div class="muncul" style="display:flex;flex-direction:column;gap:12px">' +
      '<div class="saran-nama" style="margin-left:0"><span>Peta dari ' + p.cabang + ' topik, disusun dari bab rapat, siapa yang bicara, dan ringkasan. Tanpa AI tambahan.</span>' +
      '<button type="button" class="tombol-garis kecil" data-aksi="simpanPeta" data-format="png">Simpan gambar (PNG)</button>' +
      '<button type="button" class="tombol-garis kecil" data-aksi="simpanPeta" data-format="md">Simpan teks (Markdown)</button></div>' +
      '<div class="peta-bungkus" tabindex="0" aria-label="Peta pikiran, bisa digulir">' + p.svg + '</div></div>';
  }

  // SVG diubah menjadi PNG di tampilan (kanvas), lalu dikirim ke Python untuk disimpan lewat dialog Windows
  function svgKePng(svg, lebar, tinggi) {
    return new Promise(function (selesai, gagal) {
      var gambar = new Image();
      gambar.onload = function () {
        var skala = 2, kanvas = document.createElement('canvas');
        kanvas.width = lebar * skala; kanvas.height = tinggi * skala;
        var c = kanvas.getContext('2d');
        c.fillStyle = '#FFFFFF'; c.fillRect(0, 0, kanvas.width, kanvas.height);
        c.drawImage(gambar, 0, 0, kanvas.width, kanvas.height);
        selesai(kanvas.toDataURL('image/png').split(',')[1]);
      };
      gambar.onerror = function () { gagal(new Error('gambar')); };
      gambar.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    });
  }

  var SUMBER_TEBAKAN = { panggil: 'dipersilakan bicara', terima_kasih: 'diberi ucapan terima kasih sesudah bicara', perkenalan: 'memperkenalkan diri' };

  function jumlahTebakan(r) {
    return (r.peserta || []).filter(function (p) { return p.tebakan && p.nama === p.label; }).length;
  }

  function gambarPembicara(r) {
    if (!r.peserta.length) return '<div class="belum-dibuat">Belum ada pembicara: rekaman ini belum ditranskrip.</div>';
    return '<div class="panel-pembicara muncul">' +
      '<span class="keterangan" style="font-weight:600">Nama pembicara (berlaku untuk transkrip dan ringkasan berikutnya)</span>' +
      '<div class="saran-nama" style="margin-left:0"><span>Simak menebak nama dari isi pembicaraan, misalnya saat seseorang dipersilakan bicara atau memperkenalkan diri. Tebakan hanya dipasang bila Anda setuju.</span>' +
      '<button type="button" class="tombol-garis kecil" data-aksi="tebakNama">Tebak ulang nama</button></div>' +
      r.peserta.map(function (p, i) {
        return '<div class="baris-nama"><span class="inisial" style="background:' + p.warna + '">' + aman(p.inisial) + '</span>' +
          '<label for="nama' + i + '">' + aman(p.label) + '</label>' +
          '<input id="nama' + i + '" value="' + aman(p.nama === p.label ? '' : p.nama) + '" placeholder="' + aman(p.label) + '" data-masukan="nama" data-label="' + aman(p.label) + '">' +
          '<span class="keterangan">' + p.jumlah + ' kalimat</span></div>' +
          (p.tebakan && p.nama === p.label
            ? '<div class="saran-nama"><span>Simak menebak <b>' + aman(p.tebakan.nama) + '</b> (' + aman(SUMBER_TEBAKAN[p.tebakan.sumber] || p.tebakan.sumber) +
              ' pukul ' + aman(p.tebakan.jam) + ': "' + aman(p.tebakan.bukti) + '")</span>' +
              '<button type="button" class="tombol-garis kecil" data-aksi="pakaiSaran" data-label="' + aman(p.label) + '" data-nama="' + aman(p.tebakan.nama) + '">Pakai nama ini</button>' +
              '<button type="button" class="tombol-garis kecil" data-aksi="abaikanTebakan" data-label="' + aman(p.label) + '">Abaikan</button></div>' : '') +
          (p.saran && p.nama === p.label
            ? '<div class="saran-nama"><span>Mungkin <b>' + aman(p.saran.nama) + '</b> (' + p.saran.persen + '% mirip suaranya di rapat lain)</span>' +
              '<button type="button" class="tombol-garis kecil" data-aksi="pakaiSaran" data-label="' + aman(p.label) + '" data-nama="' + aman(p.saran.nama) + '">Pakai nama ini</button></div>' : '');
      }).join('') + '</div>';
  }

  // Kata yang dicari diberi stabilo di transkrip (setelah membuka hasil pencarian)
  function tandaiKata(teksAman) {
    var kata = keadaan.kataSorot;
    if (!kata) return teksAman;
    // Sama dengan penyimpanan.pecah_kata_cari: tiap kata ditandai sendiri, teks dalam kutip sebagai frasa
    var bagian = (kata.match(/"[^"]+"|[^\s"]+/g) || []).map(function (k) { return aman(k.replace(/"/g, '').trim()); }).filter(Boolean);
    if (!bagian.length) return teksAman;
    var pola = new RegExp(bagian.map(function (k) { return k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }).join('|'), 'gi');
    return teksAman.replace(pola, function (k) { return '<mark>' + k + '</mark>'; });
  }

  // Transkrip panjang digambar bertahap: hanya sebagian kalimat, sisanya lewat tombol "Tampilkan lagi".
  var LANGKAH_SEGMEN = 200;

  function jendelaSegmen(r) {
    var n = r.segmen.length;
    if (!keadaan.jendela || keadaan.jendela.id !== r.id) keadaan.jendela = { id: r.id, dari: 0, sampai: Math.min(n, LANGKAH_SEGMEN) };
    keadaan.jendela.sampai = Math.min(keadaan.jendela.sampai, n);
    return keadaan.jendela;
  }

  // Pastikan kalimat ke-i ikut digambar (untuk lompat dari ringkasan, pencarian, atau pemutar)
  function pastikanTampil(i) {
    var w = jendelaSegmen(keadaan.rapat);
    if (i >= w.dari && i < w.sampai) return false;
    var n = keadaan.rapat.segmen.length;
    w.dari = Math.max(0, i - LANGKAH_SEGMEN / 2);
    w.sampai = Math.min(n, i + LANGKAH_SEGMEN / 2);
    return true;
  }

  function gambarTranskrip(r) {
    var w = jendelaSegmen(r);
    var sebelum = w.dari > 0 ? '<button type="button" class="tombol-garis kecil lagi-segmen" data-aksi="segmenSebelum">Tampilkan ' + w.dari + ' kalimat sebelumnya</button>' : '';
    var sesudah = w.sampai < r.segmen.length ? '<button type="button" class="tombol-garis kecil lagi-segmen" data-aksi="segmenLagi">Tampilkan lagi (' + (r.segmen.length - w.sampai) + ' kalimat tersisa)</button>' : '';
    return '<section id="panelTranskrip" class="transkrip panel-geser" aria-label="Transkrip">' +
      '<div class="transkrip-kepala"><h2>Transkrip</h2><div style="display:flex;gap:6px">' +
      '<button type="button" class="tombol-kecil" data-aksi="salinTranskrip">Salin</button>' +
      '<button type="button" class="tombol-kecil" style="width:34px;padding:0" data-aksi="ubahTranskrip" aria-label="Tutup transkrip" title="Tutup transkrip">' + ikon.silang + '</button></div></div>' +
      '<span class="keterangan" style="font-size:12px">Klik waktu untuk mendengarkan. Klik kalimat untuk membetulkannya.</span>' +
      '<div class="daftar-segmen" id="daftarSegmen">' + sebelum + r.segmen.slice(w.dari, w.sampai).map(function (s, k) {
        var i = w.dari + k;
        var isi;
        if (keadaan.ubahKalimat === i) {
          isi = '<span class="ubah-kalimat"><textarea id="isianKalimat" class="isian" rows="3" aria-label="Betulkan kalimat">' + aman(s.teks) + '</textarea>' +
            '<span style="display:flex;gap:6px"><button type="button" class="tombol-utama kecil" data-aksi="simpanKalimat" data-i="' + i + '">Simpan</button>' +
            '<button type="button" class="tombol-garis kecil" data-aksi="batalKalimat">Batal</button></span></span>';
        } else {
          isi = '<span class="teks" data-aksi="ubahKalimat" data-i="' + i + '" title="Klik untuk membetulkan">' + tandaiKata(aman(s.teks)) + '</span>';
        }
        var usul = keadaan.usulKamus && keadaan.usulKamus.i === i ? keadaan.usulKamus : null;
        return '<div class="segmen' + (i === keadaan.sorot ? ' sorot' : '') + '" id="seg' + i + '">' +
          '<button type="button" class="waktu-segmen" data-aksi="putarSegmen" data-i="' + i + '" title="Dengarkan dari sini" aria-label="Dengarkan dari ' + s.waktu + '">' + s.waktu + '</button>' +
          '<span class="nama" style="color:' + s.warna + '">' + aman(s.nama) + '</span>' + isi +
          (usul ? '<span class="usul-kamus">Tambahkan <b>' + aman(usul.benar) + '</b> ke kamus (salah dengar: ' + aman(usul.salah) + ')?' +
            '<button type="button" class="tombol-utama kecil" data-aksi="usulKeKamus">Tambahkan</button>' +
            '<button type="button" class="tombol-garis kecil" data-aksi="abaikanUsul">Abaikan</button></span>' : '') + '</div>';
      }).join('') + sesudah + '</div></section>';
  }

  // Pemutar suara: potongan 20 detik disambung terus sampai dihentikan

  var pemutar = { main: false, rapat: null, audio: null, detik: 0, segmen: -1 };

  function gambarPemutar() {
    var el = document.getElementById('pemutar');
    if (!el) {
      el = document.createElement('div');
      el.id = 'pemutar';
      el.className = 'pemutar';
      el.setAttribute('role', 'region');
      el.setAttribute('aria-label', 'Pemutar suara rapat');
      (document.getElementById('jendela') || document.body).appendChild(el);
    }
    if (!pemutar.rapat) { el.hidden = true; return; }
    el.hidden = false;
    var jedaLabel = pemutar.main ? 'Jeda' : 'Lanjutkan';
    el.innerHTML = '<button type="button" class="tombol-putar" data-aksi="jedaPutar" aria-label="' + jedaLabel + '" title="' + jedaLabel + '">' +
      (pemutar.main ? ikon.jeda : ikon.putar) + '</button>' +
      '<span class="waktu-putar" id="waktuPutar">' + jamDari(pemutar.detik) + '</span>' +
      '<span class="keterangan">' + (pemutar.memuat ? 'Memuat suara…' : 'Suara rapat') + '</span>' +
      '<button type="button" class="tombol-ikon kecil" data-aksi="hentikanPutar" aria-label="Tutup pemutar" title="Tutup pemutar">' + ikon.silang + '</button>';
  }

  function jamDari(detik) {
    detik = Math.max(0, Math.floor(detik));
    var dua = function (n) { return (n < 10 ? '0' : '') + n; };
    var j = Math.floor(detik / 3600);
    return (j ? dua(j) + ':' : '') + dua(Math.floor(detik % 3600 / 60)) + ':' + dua(detik % 60);
  }

  function putarDari(detik) {
    var r = keadaan.rapat;
    if (!r) return;
    hentikanPutar();
    pemutar = { main: true, rapat: r.id, audio: null, detik: detik, segmen: -1, memuat: true };
    gambarPemutar();
    muatPotongan(api.potong_audio(r.id, detik, 20), r.id);
  }

  function muatPotongan(janji, id) {
    janji.then(function (h) {
      if (pemutar.rapat !== id) return;
      if (!h.ok) { beriTahu(h.pesan); hentikanPutar(); return; }
      var a = new Audio(h.data);
      pemutar.audio = a;
      pemutar.memuat = false;
      // Potongan berikutnya diambil sekarang, supaya sambungannya hampir tanpa jeda
      var berikut = h.habis ? null : api.potong_audio(id, h.mulai + h.lama, 20);
      a.ontimeupdate = function () { pemutar.detik = h.mulai + a.currentTime; perbaruiPemutar(); };
      a.onended = function () {
        if (pemutar.rapat !== id) return;
        if (berikut) { pemutar.memuat = true; muatPotongan(berikut, id); } else hentikanPutar();
      };
      if (pemutar.main) a.play().catch(function () {});
      gambarPemutar();
    });
  }

  // Waktu di pemutar dan kalimat yang sedang terdengar, tanpa menggambar ulang halaman
  function perbaruiPemutar() {
    var w = document.getElementById('waktuPutar');
    if (w) w.textContent = jamDari(pemutar.detik);
    var r = keadaan.rapat;
    if (!r || r.id !== pemutar.rapat) return;
    var i = -1;
    r.segmen.forEach(function (s, j) { if (s.detik <= pemutar.detik + 0.2) i = j; });
    if (i === pemutar.segmen) return;
    var lama = document.getElementById('seg' + pemutar.segmen);
    if (lama) lama.classList.remove('diputar');
    pemutar.segmen = i;
    var baru = document.getElementById('seg' + i);
    if (!baru && i >= 0 && keadaan.transkripBuka && pastikanTampil(i)) { gambarUtama(); baru = document.getElementById('seg' + i); }
    if (baru) { baru.classList.add('diputar'); baru.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
  }

  function hentikanPutar() {
    if (pemutar.audio) { pemutar.audio.pause(); pemutar.audio.onended = null; }
    var lama = document.getElementById('seg' + pemutar.segmen);
    if (lama) lama.classList.remove('diputar');
    pemutar = { main: false, rapat: null, audio: null, detik: 0, segmen: -1 };
    gambarPemutar();
  }

  // Perkiraan sisa waktu: dari kecepatan kemajuan yang teramati

  var catatanWaktu = {};
  function sisaWaktu(r) {
    var p = r.proses;
    if (!p || p.status !== 'berjalan') { delete catatanWaktu[r.id]; return ''; }
    var c = catatanWaktu[r.id];
    var kini = Date.now();
    if (!c || p.persen < c.persen) { catatanWaktu[r.id] = { t: kini, persen: p.persen }; return 'Menghitung perkiraan waktu…'; }
    var naik = p.persen - c.persen, detik = (kini - c.t) / 1000;
    if (naik < 2 || detik < 20) return 'Menghitung perkiraan waktu…';
    var sisa = detik * (100 - p.persen) / naik;
    return sisa < 90 ? 'Sekitar 1 menit lagi' : 'Sekitar ' + Math.round(sisa / 60) + ' menit lagi';
  }

  // Salin ringkasan sebagai teks rapi (WhatsApp, email)

  function markdownKeTeks(md) {
    return md.split('\n').map(function (b) {
      var t = b.replace(/\s*\[\d{2}:\d{2}(?::\d{2})?\]/g, '').replace(/\*\*([^*]+)\*\*/g, '*$1*').trimEnd();
      if (/^#{1,3}\s/.test(t)) return '\n*' + t.replace(/^#{1,3}\s+/, '') + '*';
      if (/^\s*[-*]\s+/.test(t)) return '• ' + t.replace(/^\s*[-*]\s+/, '');
      if (/^\|[\s:-]+\|/.test(t) && !/[A-Za-z0-9]/.test(t)) return null;  // garis pemisah tabel
      if (/^\|/.test(t)) return t.replace(/^\||\|$/g, '').split('|').map(function (s) { return s.trim(); }).join(' | ');
      return t;
    }).filter(function (b) { return b !== null; }).join('\n').replace(/\n{3,}/g, '\n\n').trim();
  }

  // Pemberitahuan dengan tombol (Urungkan)

  function beriTahuAksi(teks, label, saatDiklik, saatHabis, lama) {
    var kotak = document.getElementById('pemberitahuan');
    var selesai = false;
    kotak.innerHTML = '<span>' + aman(teks) + '</span><button type="button" id="tombolAksiPemberitahuan">' + aman(label) + '</button>';
    kotak.hidden = false;
    clearTimeout(pewaktuPemberitahuan);
    document.getElementById('tombolAksiPemberitahuan').onclick = function () {
      if (selesai) return;
      selesai = true;
      kotak.hidden = true;
      saatDiklik();
    };
    pewaktuPemberitahuan = setTimeout(function () {
      kotak.hidden = true;
      if (!selesai) { selesai = true; saatHabis(); }
    }, lama || 7000);
  }

  function gambarRapat() {
    var r = keadaan.rapat;
    var meta = [r.tanggal + ' · ' + r.jam_mulai, r.durasi].filter(Boolean).join(' · ');
    var html = '<div class="muncul">' +
      '<header class="kepala"><div style="min-width:0"><h1>' + aman(r.judul) + '</h1>' +
      '<div class="meta"><span>' + aman(meta) + '</span><span class="pil">' + aman(r.status) + '</span></div></div>' +
      '<div class="aksi-kepala">' +
      '<button type="button" class="tombol-utama" data-aksi="ekspor"' + (r.ada_transkrip ? '' : ' disabled') + '>Ekspor</button>' +
      '<button type="button" class="tombol-garis" data-aksi="menuLainnya" aria-haspopup="menu" aria-expanded="false">Lainnya ' + ikon.turun + '</button></div></header>';

    if (r.ada_transkrip) {
      html += '<div class="baris-peserta"><div class="peserta">' + r.peserta.map(function (p) {
        return '<span class="chip-peserta"><span class="inisial" style="background:' + p.warna + '">' + aman(p.inisial) + '</span>' + aman(p.nama) + '</span>';
      }).join('') + '</div>' +
        '<button type="button" class="tombol-transkrip' + (keadaan.transkripBuka ? ' buka' : '') + '" data-aksi="ubahTranskrip" aria-pressed="' + keadaan.transkripBuka +
        '" aria-controls="panelTranskrip">' + ikon.transkrip(keadaan.transkripBuka) + (keadaan.transkripBuka ? 'Tutup transkrip' : 'Buka transkrip') + '</button></div>';
    }

    // Hanya membuat ringkasan untuk rapat yang sudah ditranskrip: halaman tetap biasa, teks AI mengalir di tab Ringkasan
    if (r.proses && r.proses.aktif && !(r.ada_transkrip && r.proses.langkah === 'ringkas')) {
      return html + '<div class="isi-rapat"><section class="kolom-utama">' + gambarSedangDiproses(r) + '</section></div></div>';
    }

    html += '<div class="isi-rapat"><section class="kolom-utama">' + gambarProsesTerhenti(r) +
      '<div class="tab" role="tablist">' +
      '<button type="button" role="tab" aria-selected="' + (keadaan.tab === 'ringkasan') + '" class="' + (keadaan.tab === 'ringkasan' ? 'aktif' : '') + '" data-aksi="tab" data-tab="ringkasan">Ringkasan</button>' +
      '<button type="button" role="tab" aria-selected="' + (keadaan.tab === 'pembicara') + '" class="' + (keadaan.tab === 'pembicara' ? 'aktif' : '') + '" data-aksi="tab" data-tab="pembicara">Pembicara</button>' +
      '<button type="button" role="tab" aria-selected="' + (keadaan.tab === 'peta') + '" class="' + (keadaan.tab === 'peta' ? 'aktif' : '') + '" data-aksi="tab" data-tab="peta">Peta pikiran</button>' +
      '<button type="button" role="tab" aria-selected="' + (keadaan.tab === 'tanya') + '" class="' + (keadaan.tab === 'tanya' ? 'aktif' : '') + '" data-aksi="tab" data-tab="tanya">Tanya</button></div>' +
      (keadaan.tab === 'ringkasan' ? gambarRingkasan(r) : (keadaan.tab === 'peta' ? gambarPeta(r) : (keadaan.tab === 'tanya' ? '<div id="blokTanya">' + gambarTanya(r) + '</div>' : gambarPembicara(r)))) +
      '</section>' +
      (keadaan.transkripBuka && r.ada_transkrip ? gambarTranskrip(r) : '') +
      '</div></div>';
    return html;
  }

  function gambarUtama() {
    if (MINI) return;
    var utama = document.getElementById('utama');
    var judul = document.getElementById('judulJendela');
    // Animasi muncul hanya saat pindah layar. Layar yang digambar ulang karena pembaruan berkala
    // (antrean berjalan, AI menulis) tidak diberi animasi lagi, supaya tidak berkedip.
    var kunci = [keadaan.layar, keadaan.pilih, keadaan.tab, keadaan.template, keadaan.transkripBuka].join('|');
    var samaLayar = kunci === kunciLayarLalu;
    utama.classList.toggle('tanpa-animasi', samaLayar);
    kunciLayarLalu = kunci;
    // Posisi gulir transkrip dijaga saat halaman digambar ulang di layar yang sama (kalau tidak, melompat ke atas)
    var daftarSeg = document.getElementById('daftarSegmen');
    var gulirSeg = samaLayar && daftarSeg ? daftarSeg.scrollTop : 0;
    if (keadaan.layar === 'beranda') {
      utama.innerHTML = gambarBeranda();
      judul.textContent = 'Beranda';
    } else if (keadaan.layar === 'sambutan') {
      utama.innerHTML = gambarSambutan();
      judul.textContent = 'Selamat datang';
    } else if (keadaan.layar === 'pengaturan') {
      utama.innerHTML = gambarPengaturan();
      judul.textContent = 'Pengaturan';
    } else if (keadaan.layar === 'rekam' && keadaan.rekamAktif) {
      utama.innerHTML = gambarLayarRekam();
      judul.textContent = 'Merekam ' + ((keadaan.rekam && keadaan.rekam.waktu) || '00:00');
      if (keadaan.rekam) perbaruiRekam(keadaan.rekam, true);
    } else if (!keadaan.daftar.length) {
      utama.innerHTML = gambarBerandaKosong();
      judul.textContent = 'Beranda';
    } else if (keadaan.rapat) {
      utama.innerHTML = gambarRapat();
      judul.textContent = keadaan.rapat.judul;
    } else {
      utama.innerHTML = '<div class="memuat">Memuat…</div>';
    }
    if (gulirSeg) {
      var daftarBaru = document.getElementById('daftarSegmen');
      if (daftarBaru) daftarBaru.scrollTop = gulirSeg;
    }
    kirimJudulJendela();
  }

  // Judul di bilah Windows: "Simak · Beranda", "Simak · Persiapan PRK", dan seterusnya
  var judulTerkirim = '';
  function kirimJudulJendela() {
    var el = document.getElementById('judulJendela');
    var teks = el && el.textContent ? 'Simak · ' + el.textContent : 'Simak';
    if (teks === judulTerkirim || !api || !api.atur_judul) return;
    judulTerkirim = teks;
    api.atur_judul(teks);
  }

  function gambar() {
    if (MINI) return;
    document.body.classList.toggle('sambutan', keadaan.layar === 'sambutan');
    gambarSidebar();
    gambarUtama();
  }

  // Memuat data

  function muatDaftar() {
    return api.daftar_rapat().then(function (daftar) {
      keadaan.daftar = daftar || [];
      if (!daftarTampil().some(function (r) { return r.id === keadaan.pilih; })) {
        keadaan.pilih = daftarTampil().length ? daftarTampil()[0].id : null;
      }
    });
  }

  function muatRingkasan() {
    var r = keadaan.rapat;
    keadaan.ringkasan = null;
    if (!r || !r.ada_transkrip) { keadaan.ringkasan = { ada: false }; return Promise.resolve(); }
    var kode = keadaan.template;
    return api.ambil_ringkasan(r.id, kode).then(function (hasil) {
      if (keadaan.rapat && keadaan.rapat.id === r.id && keadaan.template === kode) keadaan.ringkasan = hasil;
    });
  }

  // Rapat yang sedang dibuka dianggap sudah dilihat: titik "baru" di daftar kiri hilang
  function tandaiDilihat(id) {
    var k = keadaan.daftar.filter(function (x) { return x.id === id; })[0];
    if (k && k.baru) { k.baru = false; api.tandai_dilihat(id); }
  }

  function bukaRapat(id) {
    keadaan.pilih = id;
    keadaan.sorot = -1;
    keadaan.jendela = null;
    tandaiDilihat(id);
    return api.ambil_rapat(id).then(function (r) {
      if (keadaan.pilih !== id) return;
      keadaan.rapat = r;
      keadaan.template = r ? r.template_awal : null;
      gambar();
      return muatRingkasan().then(gambarUtama);
    });
  }

  // Muat ulang daftar dan rapat yang sedang dibuka (dipakai setelah aksi dan saat antrean berjalan)
  var tandaTerakhir = '', tandaDaftarTerakhir = '';
  // `diam` (pembaruan berkala): bila tidak ada yang berubah sejak terakhir, layar tidak digambar ulang sama sekali
  function segarkan(diam) {
    var id = keadaan.pilih;
    return muatDaftar().then(function () {
      if (id == null) { gambar(); return; }
      return api.ambil_rapat(id).then(function (r) {
        if (keadaan.pilih !== id || !r) return;
        var tadinyaAktif = keadaan.rapat && keadaan.rapat.proses && keadaan.rapat.proses.aktif;
        keadaan.rapat = r;
        if (keadaan.layar === 'rapat') tandaiDilihat(id);  // ringkasan selesai saat rapatnya terbuka: tidak perlu titik
        // Proses baru selesai: buka template hasilnya
        if (tadinyaAktif && !(r.proses && r.proses.aktif)) keadaan.template = r.template_awal;
        var tanda = JSON.stringify([r.proses, r.status, r.templates, r.bab, r.catatan_awan, r.usulan_istilah,
          r.peserta, r.segmen.length, r.tugas_selesai, keadaan.template]);
        var tandaDaftar = JSON.stringify(keadaan.daftar);
        if (diam && tanda === tandaTerakhir) {
          // Rapat yang terbuka tidak berubah: halaman utama dibiarkan. Panel kiri saja yang diperbarui (bar rapat lain).
          if (tandaDaftar !== tandaDaftarTerakhir) { tandaDaftarTerakhir = tandaDaftar; gambarSidebar(); }
          return;
        }
        tandaTerakhir = tanda;
        tandaDaftarTerakhir = tandaDaftar;
        gambar();
        return muatRingkasan().then(gambarUtama);
      });
    });
  }

  // Selama ada rapat di antrean, perbarui layar setiap 1,5 detik
  var sedangMemantau = false;
  setInterval(function () {
    if (!api || sedangMemantau || keadaan.layar === 'sambutan' || keadaan.layar === 'pengaturan' || keadaan.ubahKalimat != null) return;
    var adaAktif = keadaan.daftar.some(function (r) { return r.diproses; }) ||
      (keadaan.rapat && keadaan.rapat.proses && keadaan.rapat.proses.aktif);
    if (!adaAktif) return;
    sedangMemantau = true;
    segarkan(true).then(function () { sedangMemantau = false; }, function () { sedangMemantau = false; });
  }, 1500);

  // Selama AI menulis ringkasan, ambil teksnya setiap 0,7 detik dan tampilkan sebagai kartu
  var memintaTeks = false;
  setInterval(function () {
    var r = keadaan.rapat;
    if (!api || MINI || memintaTeks || !r || !(r.proses && r.proses.aktif && r.proses.langkah === 'ringkas')) return;
    memintaTeks = true;
    api.teks_sementara(r.id).then(function (teks) {
      memintaTeks = false;
      if (teks === keadaan.teksMengalir) return;
      keadaan.teksMengalir = teks;
      var el = document.getElementById('teksMengalir');
      if (el && teks) el.innerHTML = markdownKeKartu(teks);
    }, function () { memintaTeks = false; });
  }, 700);

  function gambarTanya(r) {
    var t = keadaan.tanya;
    if (!r.ada_transkrip && !t.semua && t.fase !== 'kerja') {
      return '<div class="belum-dibuat">Rapat ini belum ditranskrip, jadi belum ada yang bisa ditanyakan.</div>';
    }
    var kerja = t.fase === 'kerja';
    var html = '<article class="kartu kartu-tanya"><label class="label-isian" for="teksTanya">Pertanyaan</label>' +
      '<textarea id="teksTanya" class="isian-panjang" rows="2" maxlength="400" placeholder="Contoh: berapa anggaran konsumsi yang disepakati?" data-masukan="tanya"' + (kerja ? ' disabled' : '') + '>' + aman(t.teks) + '</textarea>' +
      '<div class="baris-tanya"><div class="chip-template" role="radiogroup" aria-label="Cari jawaban di">' +
      [[false, 'Rapat ini'], [true, 'Semua rapat']].map(function (p) {
        return '<button type="button" role="radio" aria-checked="' + (t.semua === p[0]) + '" class="' + (t.semua === p[0] ? 'aktif' : '') + '" data-aksi="cakupanTanya" data-semua="' + (p[0] ? '1' : '') + '"' + (kerja ? ' disabled' : '') + '>' + p[1] + '</button>';
      }).join('') + '</div>' +
      (kerja ? '<button type="button" class="tombol-garis" data-aksi="batalkanTanya">Batalkan</button>'
        : '<button type="button" class="tombol-utama" data-aksi="kirimTanya">Tanyakan</button>') + '</div>' +
      '<span class="keterangan">' + (r.rahasia && !t.semua ? 'Rapat ini Rahasia, jadi hanya AI di laptop yang dipakai.'
        : keadaan.awanAktif ? 'Potongan rapat yang berkaitan dikirim ke ' + aman(keadaan.awanNama || 'layanan awan') + '. Rapat Rahasia tidak ikut.'
        : 'Dijawab oleh AI di laptop ini.') + '</span></article>';
    if (kerja) {
      return html + '<div class="kotak-menulis" aria-live="polite"><div class="baris-menulis"><span class="titik-denyut nila"></span><b>Mencari jawaban</b></div>' +
        (t.alir ? '<p class="alir-tanya">' + aman(t.alir) + '</p>' : '') + '</div>';
    }
    if (!t.hasilSemua && t.untuk && t.untuk !== r.id) return html;  // jawaban untuk rapat lain tidak ditampilkan di sini
    if (t.galat) return html + '<div class="peringatan penting" role="alert">' + aman(t.galat) + '</div>';
    if (!t.hasil) return html;
    var h = t.hasil, sumber = {};
    h.sumber.forEach(function (s) { sumber[s.nomor] = s; });
    function tombolSumber(s, isi) {
      return '<button type="button" class="waktu" data-aksi="bukaSumber" data-id="' + s.rapat_id + '" data-waktu="' + s.waktu + '" title="Buka ' + aman(s.judul) + '">' + isi + '</button>';
    }
    var jawaban = h.jawaban.split(/\n+/).map(function (b) {
      return '<p>' + aman(b).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\[S(\d+)\]/g, function (m, n) {
        var s = sumber[n];
        return s ? tombolSumber(s, s.waktu || 'ringkasan') : '';
      }) + '</p>';
    }).join('');
    return html + '<article class="kartu kartu-jawaban" aria-live="polite"><h2>' + aman(t.ditanya) + '</h2>' + jawaban +
      (h.tanpa_rujukan ? '<div class="peringatan penting">Jawaban ini tidak menyebut sumbernya. Periksa sendiri di transkrip sebelum dipakai.</div>' : '') +
      (t.hasilSemua && h.sumber.length ? '<ul class="daftar-sumber">' + h.sumber.map(function (s) {
        return '<li>' + tombolSumber(s, s.waktu || 'ringkasan') + ' ' + aman(s.judul) + '</li>';
      }).join('') + '</ul>' : '') +
      (h.rahasia_dilewati ? '<span class="keterangan">' + h.rahasia_dilewati + ' rapat Rahasia tidak ikut dicari karena AI awan sedang dipakai.</span>' : '') + '</article>';
  }

  function segarkanTanya() {
    var el = document.getElementById('blokTanya');
    if (el && keadaan.rapat) el.innerHTML = gambarTanya(keadaan.rapat);
  }

  var memantauTanya = false;
  setInterval(function () {
    var t = keadaan.tanya;
    if (!api || MINI || memantauTanya || t.fase !== 'kerja') return;
    memantauTanya = true;
    api.status_tanya().then(function (st) {
      memantauTanya = false;
      if (st.aktif) {
        if (t.alir !== st.teks) { t.alir = st.teks; segarkanTanya(); }
        return;
      }
      t.fase = 'isi'; t.alir = ''; t.hasil = st.hasil; t.galat = st.galat; t.ditanya = st.pertanyaan;
      segarkanTanya();
    }, function () { memantauTanya = false; });
  }, 600);

  // Kotak koreksi digambar sendiri (tanpa menggambar ulang halaman), supaya ketikan di isian lain tidak hilang
  function segarkanKoreksi() {
    var el = document.getElementById('blokKoreksi');
    if (el) el.innerHTML = gambarKoreksi(keadaan.rapat);
  }

  // Selama AI memperbaiki ringkasan, tanyakan keadaannya setiap 0,8 detik
  var memantauKoreksi = false;
  setInterval(function () {
    var k = keadaan.koreksi;
    if (!api || MINI || memantauKoreksi || !k || k.fase !== 'kerja') return;
    memantauKoreksi = true;
    api.status_koreksi_ringkasan().then(function (st) {
      memantauKoreksi = false;
      if (!keadaan.koreksi || keadaan.koreksi !== k || k.fase !== 'kerja' || st.aktif) return;
      if (st.ada_usulan) { k.fase = 'usulan'; k.perubahan = st.perubahan; k.masalah_baru = st.masalah_baru; k.galat = ''; }
      else { k.fase = 'isi'; k.galat = st.galat || ''; }
      segarkanKoreksi();
    }, function () { memantauKoreksi = false; });
  }, 800);

  // Aksi

  function lompatKe(waktu) {
    var r = keadaan.rapat;
    if (!r || !r.segmen.length) return;
    var t = keDetik(waktu);
    // Kalimat terakhir yang mulai sebelum (atau tepat pada) waktu rujukan
    var i = 0;
    r.segmen.forEach(function (s, j) { if (s.detik <= t + 0.5) i = j; });
    keadaan.sorot = i;
    keadaan.transkripBuka = true;
    pastikanTampil(i);
    gambar();
    var el = document.getElementById('seg' + i);
    if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }

  // Dua kolom kunci (Penyedia ringkasan dan Transkrip suara) punya id sendiri; keduanya disimpan lewat fungsi ini.
  function kirimKunci(isian) {
    if (!isian) return;
    var nilai = isian.value, kode = isian.dataset.kode;
    isian.value = '';  // kunci tidak dibiarkan di halaman
    api.simpan_kunci(kode, nilai).then(function (h) {
      if (!h.ok) { beriTahu(h.pesan); return; }
      return segarkanAtur('Kunci tersimpan. Tekan Uji koneksi, lalu Pakai.');
    });
  }

  var aksi = {
    // Saat merekam, Python mengganti jendela utama dengan jendela mini (lihat Jembatan.kecilkan)
    kecilkan: function () { api.kecilkan(); },
    perbesar: function () {
      keadaan.besar = !keadaan.besar;
      api.perbesar(keadaan.besar);
      var label = keadaan.besar ? 'Kembalikan ukuran' : 'Perbesar';
      var tombol = document.getElementById('tombolPerbesar');
      tombol.setAttribute('aria-label', label);
      tombol.dataset.tip = label;  // label kecil saat kursor di atas tombol
      document.getElementById('ikonPerbesar').setAttribute('d', keadaan.besar ? 'M5 1v4H1zM5 9V5h4z' : 'M1 1h4L1 5zM9 9H5l4-4z');
    },
    tutupJendela: function () { api.tutup(); },
    tutupPemberitahuan: function () { document.getElementById('pemberitahuan').hidden = true; },
    semat: function () {
      if (sempitOtomatis()) {
        keadaan.paksaBuka = true;  // pengguna ingin panel kiri terbuka walau transkrip juga terbuka
      } else if (keadaan.sidebar === 'buka' && keadaan.paksaBuka && keadaan.transkripBuka) {
        keadaan.paksaBuka = false;
      } else {
        keadaan.sidebar = keadaan.sidebar === 'buka' ? 'tutup' : 'buka';
      }
      keadaan.melayang = false;
      gambarSidebar();
    },
    // Saat merekam pun rapat lain boleh dibuka; rekaman tetap berjalan, tombol merah membawa kembali
    pilihRapat: function (el) {
      var id = Number(el.dataset.id);
      var temu = keadaan.cari.trim() && (keadaan.hasilCari || {})[id];
      keadaan.layar = 'rapat';
      keadaan.kataSorot = temu ? keadaan.cari.trim() : '';
      keadaan.ubahKalimat = null;
      keadaan.usulKamus = null;
      if (pemutar.rapat && pemutar.rapat !== id) hentikanPutar();
      // Dari hasil pencarian: buka transkrip di kalimat yang cocok
      bukaRapat(id).then(function () { if (temu && temu.waktu) lompatKe(temu.waktu); });
    },
    tab: function (el) { keadaan.tab = el.dataset.tab; gambarUtama(); },
    ubahKatalog: function () { keadaan.katalogBuka = !keadaan.katalogBuka; gambarUtama(); },
    pilihTemplate: function (el) {
      keadaan.katalogBuka = false;
      keadaan.template = el.dataset.kode;
      muatRingkasan().then(gambarUtama);
      gambarUtama();
    },
    ubahTranskrip: function () {
      keadaan.transkripBuka = !keadaan.transkripBuka;
      if (!keadaan.transkripBuka) keadaan.paksaBuka = false;
      gambar();
    },
    lompat: function (el) { lompatKe(el.dataset.waktu); putarDari(keDetik(el.dataset.waktu)); },
    segmenLagi: function () { jendelaSegmen(keadaan.rapat).sampai += LANGKAH_SEGMEN; gambarUtama(); },
    segmenSebelum: function () { var w = jendelaSegmen(keadaan.rapat); w.dari = Math.max(0, w.dari - LANGKAH_SEGMEN); gambarUtama(); },
    sorotSegmen: function (el) { keadaan.sorot = Number(el.dataset.i); gambarUtama(); },
    putarSegmen: function (el) {
      var i = Number(el.dataset.i);
      keadaan.sorot = i;
      gambarUtama();
      putarDari(keadaan.rapat.segmen[i].detik);
    },
    jedaPutar: function () {
      if (!pemutar.audio) return;
      pemutar.main = !pemutar.main;
      if (pemutar.main) pemutar.audio.play().catch(function () {}); else pemutar.audio.pause();
      gambarPemutar();
    },
    hentikanPutar: function () { hentikanPutar(); },
    ubahKalimat: function (el) {
      keadaan.ubahKalimat = Number(el.dataset.i);
      keadaan.usulKamus = null;
      gambarUtama();
      var isian = document.getElementById('isianKalimat');
      if (isian) { isian.focus(); isian.setSelectionRange(isian.value.length, isian.value.length); }
    },
    batalKalimat: function () { keadaan.ubahKalimat = null; gambarUtama(); },
    simpanKalimat: function (el) {
      var i = Number(el.dataset.i);
      api.ubah_teks_segmen(keadaan.rapat.id, i, document.getElementById('isianKalimat').value).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.rapat = h.rapat;
        keadaan.ubahKalimat = null;
        keadaan.usulKamus = h.usul ? { i: i, benar: h.usul.benar, salah: h.usul.salah } : null;
        gambarUtama();
        beriTahu('Kalimat dibetulkan.');
      });
    },
    usulKeKamus: function () {
      var u = keadaan.usulKamus;
      api.simpan_istilah(u.benar, '', u.salah, null).then(function (h) {
        keadaan.usulKamus = null;
        gambarUtama();
        beriTahu(h.ok ? u.benar + ' masuk kamus. Rapat berikutnya akan ditulis benar.' : h.pesan);
      });
    },
    abaikanUsul: function () { keadaan.usulKamus = null; gambarUtama(); },
    salinNotulen: function () {
      var r = keadaan.rapat;
      api.periksa_nama(r.id, keadaan.template).then(function (h) {
        keadaan.modalPeriksa = { kandidat: h.kandidat || [] };
        if (!keadaan.modalPeriksa.kandidat.length) { aksi.jalankanSalin(true); return; }  // tidak ada nama untuk dipastikan
        keadaan.modal = 'periksa';
        gambarModal();
      });
    },
    salinTanpaPeriksa: function () { aksi.jalankanSalin(true); },
    isiSaran: function (el) {
      var kolom = [].filter.call(document.querySelectorAll('[data-periksa]'), function (i) { return i.dataset.periksa === el.dataset.untuk; })[0];
      if (kolom) { kolom.value = el.dataset.nilai; kolom.focus(); }
    },
    jalankanSalin: function (lewati) {
      var r = keadaan.rapat, koreksi = {};
      if (lewati !== true) {
        document.querySelectorAll('[data-periksa]').forEach(function (i) {
          var baru = i.value.trim();
          if (baru && baru !== i.dataset.periksa) koreksi[i.dataset.periksa] = baru;
        });
      }
      var cekTranskrip = document.getElementById('periksaTranskrip'), cekSimpan = document.getElementById('periksaSimpan');
      var dengan = cekTranskrip ? cekTranskrip.checked : true, simpan = cekSimpan ? cekSimpan.checked : false;
      keadaan.modal = null;
      gambarModal();
      api.salin_lengkap(r.id, keadaan.template, koreksi, dengan, simpan).then(function (h) {
        return salinKeClipboard(h.teks).then(function () {
          beriTahu('Notulen lengkap disalin (' + h.kata + ' kata)' + (h.dikoreksi ? ', ' + h.dikoreksi + ' nama diperbaiki' : '') + '.');
          if (simpan && h.dikoreksi) {
            return api.ambil_rapat(r.id).then(function (baru) { keadaan.rapat = baru; return muatRingkasan(); }).then(gambarUtama);
          }
        });
      });
    },
    salinRingkasan: function () {
      var r = keadaan.rapat;
      var teks = '*' + r.judul + '*\n' + r.tanggal + (r.durasi ? ' · ' + r.durasi : '') + '\n\n' + markdownKeTeks(keadaan.ringkasan.isi);
      salinKeClipboard(teks).then(function () { beriTahu('Ringkasan disalin. Tempel di WhatsApp atau email.'); });
    },
    tutupCatatanAwan: function () {
      var r = keadaan.rapat;
      r.catatan_awan = '';
      gambarUtama();
      api.tutup_catatan_awan(r.id);
    },
    saring: function (el) { keadaan.saring = el.dataset.saring; gambarSidebar(); },
    salinTranskrip: function () {
      api.teks_transkrip(keadaan.rapat.id).then(function (teks) {
        return salinKeClipboard(teks).then(function () { beriTahu('Transkrip disalin (' + jumlahKata(teks) + ' kata).'); });
      });
    },
    salinPaket: function () {
      api.teks_paket(keadaan.rapat.id, keadaan.template).then(function (teks) {
        return salinKeClipboard(teks).then(function () {
          beriTahu('Paket ' + jumlahKata(teks) + ' kata disalin. Tempel di AI pilihan Anda. Ingat: isi rapat akan terkirim ke layanan itu.');
        });
      });
    },
    menuLainnya: function (el) {
      var ada = document.getElementById('menuKonteks');
      if (ada && ada.dataset.dari === 'lainnya') { tutupMenu(); return; }  // klik lagi: menutup
      var r = keadaan.rapat, k = el.getBoundingClientRect();
      var menu = tampilMenu([
        { aksi: 'itemLainnya', pilih: 'ringkas', teks: 'Salin ringkasan saja' },
        { aksi: 'itemLainnya', pilih: 'paket', teks: 'Salin untuk AI lain', mati: !r.ada_transkrip },
        { aksi: 'itemLainnya', pilih: 'folder', teks: 'Buka folder audio' },
        { aksi: 'itemLainnya', pilih: 'kelola', teks: 'Kelola rapat' }], k.right, k.bottom + 4, true);
      menu.dataset.dari = 'lainnya';
      el.setAttribute('aria-expanded', 'true');
    },
    itemLainnya: function (el) {
      var pilih = el.dataset.pilih;
      tutupMenu();
      if (pilih === 'paket') aksi.salinPaket();
      else if (pilih === 'ringkas') aksi.salinRingkasan();
      else if (pilih === 'folder') aksi.bukaFolder();
      else aksi.kelola();
    },
    skalaKecil: function () { geserSkala(-1); },
    skalaBesar: function () { geserSkala(1); },
    skalaAsli: function () { if (skala !== 1) terapkanSkala(1, true); },
    beranda: function () {
      keadaan.layar = 'beranda';
      keadaan.melayang = false;
      gambar();
    },
    menuRapat: function (el) {
      var id = Number(el.dataset.id);
      var pilih = el.dataset.pilih;
      tutupMenu();
      keadaan.layar = 'rapat';
      bukaRapat(id).then(function () {
        if (!keadaan.rapat) return;
        if (pilih === 'judul' || pilih === 'hapus') {
          aksi.kelola();
          var isian = document.getElementById('judulBaru');
          if (pilih === 'judul' && isian) { isian.focus(); isian.select(); }
        } else if (pilih === 'ekspor') {
          if (keadaan.rapat.ada_transkrip) aksi.ekspor(); else beriTahu('Rapat ini belum punya transkrip untuk diekspor.');
        } else if (pilih === 'folder') {
          aksi.bukaFolder();
        }
      });
    },
    bukaFolder: function () {
      api.buka_folder(keadaan.rapat.id).then(function (ok) { if (!ok) beriTahu('Folder audio rapat ini tidak ditemukan.'); });
    },
    pilihJenis: function (el) { keadaan.jenisProses = el.dataset.jenis; gambarUtama(); },
    prosesSekarang: function () {
      var r = keadaan.rapat;
      api.proses_rapat(r.id, keadaan.jenisProses || r.jenis || 'campuran').then(function () {
        keadaan.jenisProses = null;
        beriTahu('Rapat masuk antrean. Simak memprosesnya di latar belakang.');
        return segarkan();
      });
    },
    batalkanProses: function () {
      api.batalkan_proses(keadaan.rapat.id).then(function () { beriTahu('Membatalkan proses...'); return segarkan(); });
    },
    ulangiProses: function () {
      api.ulangi_proses(keadaan.rapat.id).then(function () { beriTahu('Dicoba lagi dari langkah yang belum selesai.'); return segarkan(); });
    },
    ujiNotifikasi: function (el) {
      el.disabled = true;
      api.uji_notifikasi().then(function (h) { el.disabled = false; beriTahu(h.pesan); });
    },
    lepaskanAI: function (el) {
      el.disabled = true;
      api.lepaskan_ai().then(function (h) { el.disabled = false; beriTahu(h.pesan); });
    },
    mulaiUnduh: function () {
      keadaan.unduhNanti = false;
      api.mulai_unduh().then(function () { return cekUnduh(); }).then(function () { gambarUtama(); });
    },
    batalUnduh: function () { api.batal_unduh().then(function () { beriTahu('Unduhan dihentikan. Tekan Unduh sekarang untuk melanjutkan.'); }); },
    nantiUnduh: function () { keadaan.unduhNanti = true; gambarUtama(); },
    pilihMesin: function (el) {
      api.pilih_mesin(el.dataset.kode).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.mesin = h;
        beriTahu('Mesin transkrip diubah. Berlaku untuk rapat berikutnya.');
        gambarUtama();
      });
    },
    unduhMesin: function () {
      api.mulai_unduh_mesin().then(function () { return api.status_unduh_mesin(); }).then(function (h) { keadaan.mesin = h; gambarUtama(); });
    },
    ujiMesin: function () {
      api.mulai_uji_mesin().then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.mesin.uji = { aktif: true, tahap: 'Menyiapkan potongan suara' };
        gambarUtama();
      });
    },
    batalUnduhMesin: function () {
      api.batal_unduh_mesin().then(function () { beriTahu('Unduhan dihentikan. Tekan Unduh lagi untuk melanjutkan.'); });
    },
    jalankanOllama: function (el) {
      el.disabled = true;
      el.textContent = 'Menjalankan Ollama...';
      api.jalankan_ollama().then(function (h) {
        keadaan.ai = h;
        if (h.keadaan === 'siap') beriTahu('AI di laptop sudah berjalan. Rapat yang tertahan dilanjutkan.');
        else if (h.keadaan === 'model') beriTahu('Ollama berjalan, tetapi model ' + h.model + ' belum diunduh.');
        else beriTahu('Ollama belum bisa dijalankan. Buka Ollama dari menu Start.');
        return segarkan();
      });
    },
    sambutanLanjut: function () {
      var isian = document.getElementById('namaSambutan');
      var nama = isian.value.trim();
      if (!nama) { beriTahu('Isi nama Anda dulu.'); isian.focus(); return; }
      keadaan.sambutan.nama = nama;
      if (keadaan.unduh && !keadaan.unduh.lengkap) beriTahu('Model suara belum diunduh. Rekaman tetap tersimpan, transkripnya dibuat setelah unduhan selesai.');
      api.info_rekam().then(function (info) {
        keadaan.sambutan.langkah = 2;
        keadaan.sambutan.mikrofon = info.mikrofon;
        keadaan.sambutan.pesan = info.pesan;
        gambarUtama();
        mulaiCobaMik();
      });
    },
    sambutanKembali: function () {
      berhentiCobaMik();
      keadaan.sambutan.langkah = 1;
      gambarUtama();
    },
    sambutanSelesai: function () {
      berhentiCobaMik();
      api.selesaikan_sambutan(keadaan.sambutan.nama).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.info = h;
        keadaan.layar = 'rapat';
        gambar();
        beriTahu('Selamat datang, ' + h.pemilik + '.');
        cekAI();
        cekUnduh().then(function () { gambarUtama(); });
      });
    },
    rekam: function () {
      if (keadaan.rekamAktif) { keadaan.layar = 'rekam'; gambar(); return; }
      api.info_rekam().then(function (info) {
        keadaan.infoRekam = info;
        keadaan.modal = 'izin';
        gambarModal();
        var isian = document.getElementById('judulRekam');
        if (isian) { isian.focus(); isian.select(); }
      });
    },
    tutupModal: function () { keadaan.modal = null; gambarModal(); },
    simpanPeta: function (el) {
      var r = keadaan.rapat, p = keadaan.peta, format = el.dataset.format;
      if (!r || !p || !p.ada) return;
      var kirim = function (png) {
        return api.simpan_peta(r.id, keadaan.template, format, png).then(function (h) {
          if (h.ok) beriTahu('Peta disimpan: ' + h.nama);
          else if (!h.batal) beriTahu(h.pesan || 'Peta tidak bisa disimpan.');
        });
      };
      if (format === 'png') svgKePng(p.svg, p.lebar, p.tinggi).then(kirim, function () { beriTahu('Gambar peta tidak bisa dibuat. Coba simpan sebagai teks.'); });
      else kirim(null);
    },
    abaikanTebakan: function (el) {
      var r = keadaan.rapat;
      api.abaikan_tebakan(r.id, el.dataset.label).then(function (baru) { keadaan.rapat = baru; gambarUtama(); });
    },
    tebakNama: function () {
      var r = keadaan.rapat;
      api.tebak_nama(r.id).then(function (baru) {
        keadaan.rapat = baru;
        gambarUtama();
        var n = jumlahTebakan(baru);
        beriTahu(n ? 'Simak menebak nama ' + n + ' pembicara. Periksa dulu sebelum dipakai.' : 'Belum ada nama yang bisa ditebak dari isi pembicaraan.');
      });
    },
    pakaiSaran: function (el) {
      var r = keadaan.rapat;
      api.atur_nama(r.id, el.dataset.label, el.dataset.nama).then(function (baru) {
        keadaan.rapat = baru;
        return muatRingkasan();
      }).then(function () {
        gambarUtama();
        beriTahu('Nama disimpan. Transkrip memakai nama baru.');
      });
    },
    buatCadangan: function (el) {
      el.disabled = true;
      api.buat_cadangan_data().then(function (h) {
        el.disabled = false;
        if (h.batal) return;
        beriTahu(h.ok ? 'Cadangan tersimpan: ' + h.nama + ' (' + h.jumlah_rapat + ' rapat, ' + h.ukuran_mb + ' MB).' : h.pesan);
      });
    },
    pilihCadangan: function () {
      api.pilih_cadangan().then(function (h) {
        if (h.batal) return;
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.modalData = { jenis: 'pulihkan', jumlah_rapat: h.jumlah_rapat, dibuat: h.dibuat };
        keadaan.modal = 'data';
        gambarModal();
      });
    },
    pilihDataLama: function () {
      api.pilih_data_lama().then(function (h) {
        if (h.batal) return;
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.modalData = { jenis: 'pindah', baru: h.baru, dilewati: h.dilewati, audio_mb: h.audio_mb };
        keadaan.modal = 'data';
        gambarModal();
      });
    },
    jalankanData: function () {
      var pulihkan = keadaan.modalData.jenis === 'pulihkan';
      keadaan.modal = null;
      gambarModal();
      beriTahu(pulihkan ? 'Memulihkan data...' : 'Memindahkan rapat...');
      (pulihkan ? api.pulihkan_cadangan() : api.pindahkan_data_lama()).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        beriTahu(pulihkan ? 'Data dipulihkan (' + h.jumlah_rapat + ' rapat).' : h.baru + ' rapat dipindahkan.');
        return Promise.all([muatDaftar(), api.ambil_pengaturan()]).then(function (hasil) {
          keadaan.atur = hasil[1]; terapkanTampilan(hasil[1].nilai); keadaan.rapat = null; keadaan.pilih = null;
          gambar();
        });
      });
    },
    pilihJenisRekam: function (el) {
      keadaan.jenisRekam = el.dataset.jenis;
      document.querySelectorAll('[data-aksi="pilihJenisRekam"]').forEach(function (b) {
        var aktif = b.dataset.jenis === keadaan.jenisRekam;
        b.classList.toggle('aktif', aktif);
        b.setAttribute('aria-checked', String(aktif));
      });
    },
    mulaiRekam: function (el) {
      var judul = document.getElementById('judulRekam').value;
      var pilihan = document.getElementById('mikRekam');
      var indeks = pilihan && pilihan.value !== '' ? Number(pilihan.value) : null;
      el.disabled = true;
      api.mulai_rekam(judul, indeks, keadaan.jenisRekam).then(function (h) {
        if (!h.ok) { el.disabled = false; beriTahu(h.pesan); return; }
        keadaan.modal = null;
        keadaan.rekamAktif = true;
        keadaan.layar = 'rekam';
        keadaan.rekam = { merekam: true, rapat_id: h.rapat_id, judul: judul, waktu: '00:00', detik: 0, momen: [],
          level_mikrofon: 0, level_sistem: 0, mikrofon_diam: false };
        gambarModal();
        gambar();
      });
    },
    tandaiMomen: function () {
      api.tandai_momen().then(function (h) { if (h.ok) beriTahu('Momen ditandai di ' + h.waktu + '.'); });
    },
    simpanCatatan: function () {
      var isian = document.getElementById('catatanRekam');
      if (!isian || !isian.value.trim()) return;
      api.catatan_cepat(isian.value).then(function (h) {
        if (h.ok) { isian.value = ''; beriTahu('Catatan tersimpan di ' + h.waktu + '.'); }
      });
    },
    hapusMomen: function (el) { api.hapus_momen(Number(el.dataset.id)); },
    stopRekam: function (el) {
      if (el) el.disabled = true;
      api.berhenti_rekam().then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        if (MINI) return;  // jendela mini ditutup dari Python; jendela utama yang melanjutkan
        beriTahu('Rekaman ' + h.durasi + ' tersimpan.' + (h.diproses ? ' Simak mulai memprosesnya.' : ''));
        selesaiRekam(h.rapat_id);
      });
    },
    jedaRekam: function () {
      var dijeda = document.body.classList.contains('dijeda');
      (dijeda ? api.lanjut_rekam() : api.jeda_rekam()).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        terapkanJeda(h.dijeda);
        if (!MINI) beriTahu(h.dijeda ? 'Rekaman dijeda.' : 'Merekam lagi.');
      });
    },
    bukaMini: function () { api.buka_mini(); },
    ciutkanMini: function () {
      modeMini = 'pil';
      document.getElementById('mini').innerHTML = '';
      api.ciutkan_mini();
    },
    lebarkanMini: function () {
      modeMini = 'mini';
      document.getElementById('mini').innerHTML = '';
      api.lebarkan_mini();
    },
    kembaliPenuh: function () { api.tutup_mini(); },
    stopLaluTutup: function () {
      api.berhenti_rekam().then(function () { return api.tutup(); });
    },
    impor: function () {
      beriTahu(keadaan.unduh && !keadaan.unduh.lengkap ? 'Model suara belum diunduh, jadi transkrip dibuat setelah unduhan selesai. Pilih file rekaman...' : 'Pilih file rekaman...');
      api.impor_rekaman().then(function (h) {
        if (h.batal) return;
        if (!h.ok) { beriTahu(h.pesan); return; }
        beriTahu('Rekaman diimpor (' + h.durasi + ').' + (h.momen ? ' ' + h.momen + ' catatan dan tanda ikut.' : '') + (h.diproses ? ' Simak memprosesnya di latar belakang.' : ''));
        keadaan.pilih = h.rapat_id;
        return muatDaftar().then(function () { return bukaRapat(h.rapat_id); });
      });
    },
    ekspor: function () {
      keadaan.konfirmasiObsidian = null;
      api.status_integrasi().then(function (h) { keadaan.integrasi = h; keadaan.modal = 'ekspor'; gambarModal(); });
    },
    eksporSebagai: function (el) {
      var r = keadaan.rapat;
      keadaan.modal = null;
      gambarModal();
      api.ekspor(r.id, keadaan.template, el.dataset.bentuk).then(function (h) {
        if (h.batal) return;
        beriTahu(h.ok ? 'Tersimpan: ' + h.nama : h.pesan);
      });
    },
    kelola: function () {
      keadaan.modal = 'kelola';
      keadaan.yakinHapus = false;
      gambarModal();
    },
    simpanJudul: function () {
      var r = keadaan.rapat;
      api.ganti_judul(r.id, document.getElementById('judulBaru').value).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.rapat = h.rapat;
        keadaan.modal = null;
        gambarModal();
        beriTahu('Judul disimpan.');
        return segarkan();
      });
    },
    hapusAudio: function () {
      api.hapus_audio(keadaan.rapat.id).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.rapat = h.rapat;
        keadaan.modal = null;
        gambarModal();
        gambarUtama();
        beriTahu('Audio dipindahkan ke Recycle Bin. Transkrip dan ringkasan tetap ada.');
      });
    },
    padatkanAudio: function (el) {
      el.disabled = true;
      el.textContent = 'Memadatkan…';
      api.padatkan_audio(keadaan.rapat.id).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); gambarModal(); return; }
        keadaan.rapat = h.rapat;
        gambarModal();
        beriTahu('Audio dipadatkan: ' + teksMB(h.sebelum_mb) + ' menjadi ' + teksMB(h.sesudah_mb) + '. WAV aslinya ada di Recycle Bin.');
      });
    },
    hapusRapat: function () {
      // Rapat langsung hilang dari layar; baru benar-benar dihapus setelah 7 detik bila tidak diurungkan
      var r = keadaan.rapat;
      keadaan.disembunyikan = keadaan.disembunyikan || {};
      keadaan.disembunyikan[r.id] = true;
      keadaan.modal = null;
      keadaan.rapat = null;
      keadaan.pilih = null;
      if (pemutar.rapat === r.id) hentikanPutar();
      gambarModal();
      function tampilkanLagi() {
        delete keadaan.disembunyikan[r.id];
        return muatDaftar().then(function () { keadaan.layar = 'rapat'; return bukaRapat(r.id); });
      }
      muatDaftar().then(function () {
        if (keadaan.pilih != null) return bukaRapat(keadaan.pilih);
        keadaan.layar = 'beranda';
        gambar();
      });
      beriTahuAksi('"' + r.judul + '" dihapus.', 'Urungkan', tampilkanLagi, function () {
        api.hapus_rapat(r.id).then(function (h) {
          if (!h.ok) { beriTahu(h.pesan); tampilkanLagi(); return; }
          delete keadaan.disembunyikan[r.id];
          muatDaftar().then(gambarSidebar);
        });
      });
    },
    pengaturan: function () {
      if (keadaan.layar !== 'pengaturan') keadaan.layarSebelum = keadaan.layar;
      keadaan.layar = 'pengaturan';
      keadaan.bagianAtur = keadaan.bagianAtur || 'umum';
      keadaan.ubahIstilah = null;
      keadaan.melayang = false;
      gambar();
      api.ambil_pengaturan().then(function (a) { keadaan.atur = a; catatAwan(a); gambarUtama(); });
      if (keadaan.bagianAtur === 'simpan') periksaAudioLama();
      if (keadaan.bagianAtur === 'perangkat') muatPerangkat();
      if (keadaan.bagianAtur === 'ai') muatMesin();
    },
    keluarPengaturan: function () {
      keadaan.layar = keadaan.layarSebelum && keadaan.layarSebelum !== 'pengaturan' ? keadaan.layarSebelum : 'beranda';
      if (keadaan.layar === 'rapat' && !keadaan.rapat) keadaan.layar = 'beranda';
      gambar();
    },
    bagianAtur: function (el) {
      keadaan.bagianAtur = el.dataset.bagian;
      keadaan.ubahIstilah = null;
      gambar();
      if (keadaan.bagianAtur === 'simpan') periksaAudioLama();
      if (keadaan.bagianAtur === 'perangkat') muatPerangkat();
      if (keadaan.bagianAtur === 'ai') muatMesin();
    },
    terapkanSaran: function (el) {
      var x = keadaan.perangkat && keadaan.perangkat.saran[Number(el.dataset.i)];
      if (!x || !x.atur) return;
      el.disabled = true;
      api.simpan_pengaturan(x.atur).then(function (h) {
        if (terimaPengaturan(h, 'Pengaturan diubah: ' + x.judul + '.')) muatPerangkat();
      });
    },
    gantiModelUsang: function (el) {
      api.ganti_model_usang(el.dataset.kode).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Model diganti.');
      });
    },
    abaikanModelUsang: function (el) {
      api.abaikan_model_usang(el.dataset.kode).then(function () { return segarkanAtur('Model dibiarkan. Spanduk ini tidak muncul lagi.'); });
    },
    bersihkanSementara: function (el) {
      el.disabled = true;
      api.bersihkan_sementara().then(function (h) {
        if (terimaPengaturan(h, h.dibuang ? teksMB(h.dibuang_mb) + ' dipindahkan ke Recycle Bin.' : 'Tidak ada yang perlu dibersihkan.')) gambarUtama();
      });
    },
    hapusAudioLama: function (el) {
      if (!keadaan.yakinAudio) { keadaan.yakinAudio = true; gambarUtama(); return; }
      el.disabled = true;
      api.hapus_audio_lama(keadaan.hariAudio || 90, false).then(function (h) {
        var c = keadaan.calonAudio;
        if (!terimaPengaturan(h, 'Audio ' + c.jumlah + ' rapat (' + teksMB(c.mb) + ') dipindahkan ke Recycle Bin.')) return;
        periksaAudioLama();
        return muatDaftar().then(gambar);
      });
    },
    pilihPenyedia: function () {  // hanya 'lokal': layanan awan dipilih lewat Pakai
      api.pilih_penyedia('lokal', false).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Ringkasan memakai AI di laptop.');
      });
    },
    suaraLokal: function () {
      api.pilih_transkrip('lokal', false).then(function () { return segarkanAtur('Transkrip dikerjakan di laptop.'); });
    },
    lihatSuara: function (el) { keadaan.suaraBuka = el.dataset.kode; gambarUtama(); },
    pakaiSuara: function (el) {
      var kode = el.dataset.kode;
      api.pilih_transkrip(kode, false).then(function (h) {
        if (h.perlu_konfirmasi) { keadaan.modal = 'suara'; keadaan.modalLayanan = { kode: kode, nama: h.nama }; gambarModal(); return; }
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Transkrip memakai ' + h.suara.nama + '. Rapat Rahasia tetap di laptop.');
      });
    },
    setujuSuara: function () {
      var m = keadaan.modalLayanan;
      keadaan.modal = null;
      gambarModal();
      api.pilih_transkrip(m.kode, true).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Transkrip memakai ' + h.suara.nama + '. Rapat Rahasia tetap di laptop.');
      });
    },
    bahasaSuara: function (el) {
      api.atur_bahasa_suara(el.dataset.nilai).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Bahasa transkrip disimpan.');
      });
    },
    ujiSuara: function (el) {
      el.disabled = true;
      el.textContent = 'Menguji...';
      api.uji_suara(el.dataset.kode).then(function (h) { beriTahu(h.pesan); gambarUtama(); });
    },
    lihatLayanan: function (el) { keadaan.layananBuka = el.dataset.kode; gambarUtama(); },
    pakaiLayanan: function (el) {
      var kode = el.dataset.kode;
      api.pilih_penyedia(kode, false).then(function (h) {
        if (h.perlu_konfirmasi) { keadaan.modal = 'awan'; keadaan.modalLayanan = { kode: kode, nama: h.nama }; gambarModal(); return; }
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Ringkasan memakai ' + h.nama_penyedia + '. Rapat Rahasia tetap di laptop.');
      });
    },
    setujuAwan: function () {
      var m = keadaan.modalLayanan;
      keadaan.modal = null;
      gambarModal();
      api.pilih_penyedia(m.kode, true).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Ringkasan memakai ' + h.nama_penyedia + '. Rapat Rahasia tetap di laptop.');
      });
    },
    simpanKunci: function () { kirimKunci(document.getElementById('kunciLayanan')); },
    simpanKunciSuara: function () { kirimKunci(document.getElementById('kunciSuara')); },
    hapusKunci: function (el) {
      api.hapus_kunci(el.dataset.kode).then(function () { return segarkanAtur('Kunci dihapus.'); });
    },
    bukaSitus: function (el) { api.buka_situs(el.dataset.kode); },
    ujiKoneksi: function (el) {
      el.disabled = true;
      el.textContent = 'Menguji...';
      api.uji_koneksi(el.dataset.kode).then(function (h) { beriTahu(h.pesan); gambarUtama(); });
    },
    simpanAlamat: function () {
      api.atur_alamat_lainnya(document.getElementById('alamatLainnya').value).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        return segarkanAtur('Alamat tersimpan. Simpan kunci, lalu tekan Pakai.');
      });
    },
    pilihTampilan: function (el) {
      var ubah = {};
      ubah[el.dataset.kunci] = el.dataset.nilai;
      api.simpan_pengaturan(ubah).then(function (h) {
        if (terimaPengaturan(h)) gambarUtama();
      });
    },
    pilihTema: function (el) { simpanTema(el.dataset.tema); },
    gantiTema: function () { simpanTema(temaTerlihat() === 'gelap' ? 'terang' : 'gelap'); },
    simpanIstilah: function () {
      var lama = keadaan.ubahIstilah ? keadaan.ubahIstilah.benar : null;
      api.simpan_istilah(document.getElementById('istilahBenar').value, document.getElementById('istilahArti').value,
        document.getElementById('istilahSalah').value, lama).then(function (h) {
        if (!terimaPengaturan(h, lama ? 'Istilah diubah.' : 'Istilah ditambahkan ke kamus.')) return;
        keadaan.ubahIstilah = null;
        gambarUtama();
      });
    },
    ubahIstilah: function (el) {
      keadaan.ubahIstilah = keadaan.atur.kamus[Number(el.dataset.i)];
      gambarUtama();
      document.getElementById('istilahBenar').focus();
    },
    batalIstilah: function () { keadaan.ubahIstilah = null; gambarUtama(); },
    hapusIstilah: function (el) {
      var i = keadaan.atur.kamus[Number(el.dataset.i)];
      api.hapus_istilah(i.benar).then(function (h) {
        if (terimaPengaturan(h, i.benar + ' dihapus dari kamus.')) gambarUtama();
      });
    },
    buatRingkasan: function () {
      keadaan.teksMengalir = '';
      api.buat_ringkasan(keadaan.rapat.id, keadaan.template).then(function () {
        keadaan.tab = 'ringkasan';
        return segarkan();
      });
    },
    // Sunting manual
    mulaiSunting: function () {
      keadaan.koreksi = null;
      keadaan.sunting = { kunci: kunciRingkasan(), teks: keadaan.ringkasan.isi };
      gambarUtama();
      var el = document.getElementById('teksSunting');
      if (el) el.focus();
    },
    batalSunting: function () { keadaan.sunting = null; gambarUtama(); },
    simpanSunting: function () {
      var r = keadaan.rapat, s = keadaan.sunting;
      if (!s) return;
      api.sunting_ringkasan(r.id, keadaan.template, s.teks).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.sunting = null;
        keadaan.ringkasan = h;
        keadaan.riwayat = null;
        beriTahu(h.berubah ? 'Suntingan disimpan. Versi sebelumnya ada di Riwayat.' : 'Tidak ada yang berubah.');
        gambarUtama();
      });
    },
    cakupanTanya: function (el) { keadaan.tanya.semua = !!el.dataset.semua; segarkanTanya(); },
    kirimTanya: function () {
      var t = keadaan.tanya;
      api.mulai_tanya(keadaan.rapat.id, t.teks, t.semua).then(function (h) {
        if (!h.ok) { t.galat = h.pesan; t.hasil = null; t.untuk = keadaan.rapat.id; segarkanTanya(); return; }
        t.galat = ''; t.hasil = null; t.alir = ''; t.fase = 'kerja'; t.hasilSemua = t.semua; t.untuk = keadaan.rapat.id;
        segarkanTanya();
      });
    },
    batalkanTanya: function () { api.batalkan_tanya(); },
    bukaSumber: function (el) {
      var id = Number(el.dataset.id), waktu = el.dataset.waktu;
      if (keadaan.rapat && keadaan.rapat.id === id) {
        if (waktu) lompatKe(waktu); else { keadaan.tab = 'ringkasan'; gambarUtama(); }
        return;
      }
      if (!waktu) keadaan.tab = 'ringkasan';
      bukaRapat(id).then(function () { if (waktu) lompatKe(waktu); });
    },

    pilihFolderObsidian: function () {
      api.pilih_folder_obsidian().then(function (h) { if (h.ok) { keadaan.integrasi = h; gambarUtama(); beriTahu('Folder Obsidian dipilih.'); } });
    },
    lupakanFolderObsidian: function () {
      api.lupakan_folder_obsidian().then(function (h) { keadaan.integrasi = h; gambarUtama(); beriTahu('Folder dilupakan. Catatan di dalamnya tidak dihapus.'); });
    },
    hubungkanNotion: function (el) {
      var token = document.getElementById('tokenNotion'), tautan = document.getElementById('tautanNotion');
      el.disabled = true;
      api.hubungkan_notion(token.value, tautan.value).then(function (h) {
        el.disabled = false;
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.integrasi = h;
        gambarUtama();
        beriTahu('Terhubung ke halaman ' + h.notion.judul + '.');
      });
    },
    putuskanNotion: function () {
      api.putuskan_notion().then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.integrasi = h; gambarUtama(); beriTahu('Token Notion dihapus. Halaman di Notion tidak berubah.');
      });
    },
    simpanObsidian: function (el) {
      var r = keadaan.rapat, k = keadaan.konfirmasiObsidian || {};
      var cara = (el && el.dataset.cara) || k.cara || '', setuju = !!(el && el.dataset.rahasia) || !!k.setuju;
      api.simpan_obsidian(r.id, keadaan.template, cara, setuju).then(function (h) {
        if (h.konfirmasi) {
          keadaan.konfirmasiObsidian = { jenis: h.konfirmasi, nama: h.nama, cara: cara, setuju: setuju };
          keadaan.modal = 'obsidian';
          gambarModal();
          return;
        }
        aksi.tutupModal();
        if (h.perlu_folder) { keadaan.integrasi = null; keadaan.bagianAtur = 'integrasi'; aksi.pengaturan(); }
        beriTahu(h.ok ? 'Tersimpan di Obsidian: ' + h.nama : h.pesan);
      });
    },
    kirimNotion: function () {
      var r = keadaan.rapat, centang = document.getElementById('notionTranskrip');
      var dengan = !centang || centang.checked;
      aksi.tutupModal();
      beriTahu('Mengirim ke Notion...');
      api.kirim_notion(r.id, keadaan.template, dengan).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        beriTahuAksi('Halaman Notion dibuat.', 'Buka', function () { api.buka_halaman_notion(); }, function () {});
      });
    },

    // Koreksi dengan AI: hasilnya usulan dulu, baru disimpan saat Terapkan
    bukaKoreksi: function () {
      keadaan.sunting = null;
      keadaan.koreksi = { kunci: kunciRingkasan(), fase: 'isi', teks: '', galat: '' };
      gambarUtama();
      var el = document.getElementById('teksKoreksi');
      if (el) el.focus();
    },
    tutupKoreksi: function () { keadaan.koreksi = null; gambarUtama(); },
    kirimKoreksi: function () {
      var k = keadaan.koreksi, r = keadaan.rapat;
      if (!k) return;
      api.mulai_koreksi_ringkasan(r.id, keadaan.template, k.teks).then(function (h) {
        if (!h.ok) { k.galat = h.pesan; segarkanKoreksi(); return; }
        k.galat = ''; k.fase = 'kerja';
        segarkanKoreksi();
      });
    },
    batalkanKoreksi: function () {
      api.batalkan_koreksi_ringkasan();  // pemantau mengubah tampilan saat AI berhenti
    },
    buangKoreksi: function () {
      api.batalkan_koreksi_ringkasan().then(function () {
        if (keadaan.koreksi) { keadaan.koreksi.fase = 'isi'; keadaan.koreksi.perubahan = []; }
        segarkanKoreksi();
      });
    },
    terapkanKoreksi: function () {
      var k = keadaan.koreksi, r = keadaan.rapat;
      if (!k) return;
      api.terapkan_koreksi_ringkasan(r.id, keadaan.template, k.teks).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.koreksi = null;
        keadaan.ringkasan = h;
        keadaan.riwayat = null;
        beriTahu('Perbaikan diterapkan. Versi sebelumnya ada di Riwayat.');
        gambarUtama();
      });
    },
    // Riwayat versi
    ubahRiwayat: function () {
      var kunci = kunciRingkasan();
      if (keadaan.riwayat && keadaan.riwayat.kunci === kunci) { keadaan.riwayat = null; gambarUtama(); return; }
      var r = keadaan.rapat, kode = keadaan.template;
      keadaan.riwayat = { kunci: kunci, daftar: null };
      gambarUtama();
      api.riwayat_ringkasan(r.id, kode).then(function (h) {
        if (keadaan.riwayat && keadaan.riwayat.kunci === kunci) { keadaan.riwayat.daftar = h.riwayat || []; gambarUtama(); }
      });
    },
    kembalikanRingkasan: function (el) {
      var r = keadaan.rapat;
      api.kembalikan_ringkasan(r.id, keadaan.template, Number(el.dataset.id)).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        keadaan.ringkasan = h;
        keadaan.riwayat = null;
        beriTahu('Ringkasan dikembalikan ke versi lama. Versi sebelumnya ada di Riwayat.');
        gambarUtama();
      });
    },
    centangTugas: function (el) {
      var r = keadaan.rapat;
      var selesai = el.getAttribute('aria-pressed') !== 'true';
      api.tandai_tugas(r.id, el.dataset.teks, selesai).then(function (daftar) {
        r.tugas_selesai = daftar;
        gambarUtama();
      });
    },
    tambahIstilah: function (el) {
      api.tambah_istilah(keadaan.rapat.id, el.dataset.teks).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return; }
        beriTahu(h.ditambah ? '"' + h.istilah + '" masuk kamus. Dipakai mulai transkrip berikutnya.' : '"' + h.istilah + '" sudah ada di kamus.');
        return segarkan();
      });
    }
  };

  document.addEventListener('click', function (e) {
    var el = e.target.closest('[data-aksi]');
    if (!el || el.disabled || !aksi[el.dataset.aksi]) return;
    aksi[el.dataset.aksi](el);
  });

  // Klik dua kali bilah judul: perbesar atau kembalikan, seperti jendela Windows biasa
  document.addEventListener('dblclick', function (e) {
    if (e.target.closest('.pywebview-drag-region')) aksi.perbesar();
  });

  document.addEventListener('input', function (e) {
    // Isian sunting dan koreksi hanya dicatat; layar tidak digambar ulang supaya ketikan tidak hilang
    if (e.target.dataset.masukan === 'sunting' && keadaan.sunting) keadaan.sunting.teks = e.target.value;
    if (e.target.dataset.masukan === 'tanya') keadaan.tanya.teks = e.target.value;
    if (e.target.dataset.masukan === 'koreksi' && keadaan.koreksi) keadaan.koreksi.teks = e.target.value;
    if (e.target.dataset.masukan === 'cari') {
      keadaan.cari = e.target.value;
      cariIsi();
      var posisi = e.target.selectionStart;
      gambarSidebar();
      var baru = document.getElementById('cari');
      baru.focus();
      baru.setSelectionRange(posisi, posisi);
    }
  });

  document.addEventListener('change', function (e) {
    if (e.target.id === 'mikSambutan') mulaiCobaMik();
    if (e.target.id === 'hariAudio') { keadaan.hariAudio = Number(e.target.value); periksaAudioLama(); gambarUtama(); }
    // Setiap isian di halaman Pengaturan langsung tersimpan
    var kunci = e.target.dataset.atur;
    if (kunci) {
      var ubah = {};
      ubah[kunci] = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
      api.simpan_pengaturan(ubah).then(function (h) {
        if (!terimaPengaturan(h, 'Pengaturan disimpan.')) { gambarUtama(); return; }
        gambarSidebar();
      });
    }
    if (e.target.dataset.modelSuara) {
      api.atur_model_suara(e.target.dataset.modelSuara, e.target.value).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return segarkanAtur(); }
        return segarkanAtur('Nama model disimpan.');
      });
    }
    if (e.target.dataset.modelLayanan) {
      api.atur_model_layanan(e.target.dataset.modelLayanan, e.target.value).then(function (h) {
        if (!h.ok) { beriTahu(h.pesan); return segarkanAtur(); }
        return segarkanAtur('Nama model disimpan.');
      });
    }
    if (e.target.dataset.masukan === 'nama') {
      var r = keadaan.rapat;
      api.atur_nama(r.id, e.target.dataset.label, e.target.value).then(function (baru) {
        keadaan.rapat = baru;
        return muatRingkasan();
      }).then(function () {
        gambarUtama();
        beriTahu('Nama disimpan. Transkrip memakai nama baru.');
      });
    }
  });

  document.addEventListener('keydown', function (e) {
    // Enter di kotak catatan cepat menyimpan catatan
    if (e.key === 'Enter' && e.target.id === 'catatanRekam') { e.preventDefault(); aksi.simpanCatatan(); }
    if ((e.ctrlKey || e.metaKey) && !MINI) {
      var arah = { '+': 1, '=': 1, 'Add': 1, '-': -1, '_': -1, 'Subtract': -1 }[e.key];
      if (arah) { e.preventDefault(); geserSkala(arah); return; }
      if (e.key === '0' || e.code === 'Numpad0') { e.preventDefault(); aksi.skalaAsli(); return; }
    }
    if (e.key === 'Enter' && !e.shiftKey && e.target.id === 'teksTanya') { e.preventDefault(); aksi.kirimTanya(); return; }
    if (e.key === 'Enter' && e.target.id === 'kunciLayanan') { e.preventDefault(); aksi.simpanKunci(); return; }
    if (e.key === 'Enter' && e.target.id === 'kunciSuara') { e.preventDefault(); aksi.simpanKunciSuara(); return; }
    if (e.target.id === 'isianKalimat') {
      // Enter menyimpan pembetulan, Shift+Enter baris baru, Escape batal
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); document.querySelector('[data-aksi="simpanKalimat"]').click(); }
      if (e.key === 'Escape') aksi.batalKalimat();
      return;
    }
    var menuBuka = document.getElementById('menuKonteks');
    if (menuBuka && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      e.preventDefault();
      var butir = Array.prototype.slice.call(menuBuka.querySelectorAll('button:not([disabled])'));
      var i = butir.indexOf(document.activeElement);
      butir[(i + (e.key === 'ArrowDown' ? 1 : -1) + butir.length) % butir.length].focus();
      return;
    }
    if (e.key === 'Escape' && menuBuka) {
      var dari = menuBuka.dataset.dari;
      tutupMenu();
      var tombolLainnya = document.querySelector('[data-aksi="menuLainnya"]');
      if (dari === 'lainnya' && tombolLainnya) tombolLainnya.focus();
      return;
    }
    if (e.key === 'Escape' && keadaan.modal) aksi.tutupModal();
  });

  function gambarTujuanEkspor(r) {
    var t = keadaan.integrasi;
    if (!t) return '';
    return '<div class="baris-kelola"><div><b>Obsidian</b><span class="keterangan">' + (t.obsidian.folder ? aman(t.obsidian.folder) : 'Folder vault belum dipilih') + '</span></div>' +
      '<button type="button" class="tombol-garis kecil" data-aksi="simpanObsidian">' + (t.obsidian.folder ? 'Simpan ke Obsidian' : 'Pilih folder') + '</button></div>' +
      '<div class="baris-kelola"><div><b>Notion</b>' + (r.rahasia ? '<span class="keterangan">Rapat Rahasia tidak dikirim ke Notion.</span></div></div>'
        : !t.notion.terhubung ? '<span class="keterangan">Belum dihubungkan. Atur di Pengaturan, bagian Obsidian dan Notion.</span></div></div>'
        : '<span class="keterangan">Halaman baru di bawah ' + aman(t.notion.judul) + '</span>' +
          '<label class="centang-kecil"><input type="checkbox" id="notionTranskrip" checked> Sertakan transkrip</label></div>' +
          '<button type="button" class="tombol-garis kecil" data-aksi="kirimNotion">Kirim ke Notion</button></div>');
  }

  var pewaktuUkuran = null;
  window.addEventListener('resize', function () {
    if (MINI) return;
    clearTimeout(pewaktuUkuran);
    pewaktuUkuran = setTimeout(gambarSidebar, 120);
  });

  // Panel kiri yang dikecilkan terbuka sementara saat kursor di atasnya
  var sidebar = document.getElementById('sidebar');
  if (sidebar) {
    sidebar.addEventListener('mouseenter', function () {
      if ((keadaan.sidebar === 'tutup' || sempitOtomatis()) && !keadaan.melayang) { keadaan.melayang = true; gambarSidebar(); }
    });
    sidebar.addEventListener('mouseleave', function () {
      if (keadaan.melayang) { keadaan.melayang = false; gambarSidebar(); }
    });
  }

  // Merekam: kotak persetujuan, layar merekam, jendela mini

  var ikonMini = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M14 4h6v6M10 20H4v-6M20 4l-7 7M4 20l7-7"/></svg>';
  var ikonTanda = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z"/></svg>';

  function lapisan() {
    var el = document.getElementById('lapisan');
    if (!el) {
      el = document.createElement('div');
      el.id = 'lapisan';
      (document.getElementById('jendela') || document.body).appendChild(el);
    }
    return el;
  }

  function gambarModal() {
    var el = lapisan();
    if (!keadaan.modal) { el.innerHTML = ''; return; }
    var isi;
    if (keadaan.modal === 'izin') {
      var info = keadaan.infoRekam || { mikrofon: [], judul_bawaan: '', pesan: '' };
      var jenis = keadaan.jenisRekam;
      isi = '<h2 id="judulModal">Sebelum merekam</h2>' +
        '<p>Sudahkah peserta diberi tahu bahwa rapat direkam?</p>' +
        '<label class="label-isian" for="judulRekam">Judul rapat</label>' +
        '<input id="judulRekam" class="isian" value="' + aman(info.judul_bawaan) + '">' +
        '<label class="label-isian" for="mikRekam">Mikrofon</label>' +
        (info.mikrofon.length
          ? '<select id="mikRekam" class="isian">' + info.mikrofon.map(function (m) {
            return '<option value="' + m.indeks + '">' + aman(m.nama) + '</option>';
          }).join('') + '</select>'
          : '<div class="peringatan">' + aman(info.pesan || 'Mikrofon tidak ditemukan.') +
            ' Periksa tombol mute di keyboard, sambungan headset, atau izin mikrofon di Windows.</div>') +
        (info.disk && info.disk.kurang
          ? '<div class="peringatan">Ruang disk tinggal ' + String(info.disk.gb).replace('.', ',') +
            ' GB. Rekaman 1 jam butuh sekitar 1,4 GB, jadi rekaman bisa berhenti di tengah rapat. ' +
            'Hapus audio rapat lama lewat Kelola rapat.</div>' : '') +
        '<span class="label-isian">Jenis rapat</span><div class="chip-template" role="radiogroup" aria-label="Jenis rapat">' +
        JENIS.map(function (j) {
          return '<button type="button" role="radio" aria-checked="' + (j[0] === jenis) + '" class="' + (j[0] === jenis ? 'aktif' : '') +
            '" data-aksi="pilihJenisRekam" data-jenis="' + j[0] + '">' + j[1] + '</button>';
        }).join('') + '</div>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Belum, batalkan</button>' +
        '<button type="button" class="tombol-rekam kecil" data-aksi="mulaiRekam"' + (info.mikrofon.length ? '' : ' disabled') +
        '><span class="titik-putih"></span>Sudah, mulai rekam</button></div>';
    } else if (keadaan.modal === 'ekspor') {
      var t = (keadaan.rapat.templates || []).filter(function (x) { return x.kode === keadaan.template; })[0];
      isi = '<h2 id="judulModal">Ekspor notulen</h2>' +
        '<p>' + (t && t.ada ? 'Ringkasan ' + aman(t.nama) + ' dan transkrip lengkap' : 'Transkrip lengkap') +
        ' disimpan sebagai file di laptop ini.</p>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
        '<button type="button" class="tombol-garis" data-aksi="eksporSebagai" data-bentuk="md">Markdown (.md)</button>' +
        '<button type="button" class="tombol-utama" data-aksi="eksporSebagai" data-bentuk="docx">Word (.docx)</button></div>' +
        gambarTujuanEkspor(keadaan.rapat);
    } else if (keadaan.modal === 'obsidian') {
      var kf = keadaan.konfirmasiObsidian;
      isi = kf.jenis === 'rahasia'
        ? '<h2 id="judulModal">Simpan rapat Rahasia ke Obsidian?</h2><p>Catatan ditulis ke folder di laptop ini. Bila folder itu disinkronkan (iCloud, OneDrive, atau Obsidian Sync), isinya ikut keluar dari laptop.</p>' +
          '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
          '<button type="button" class="tombol-utama" data-aksi="simpanObsidian" data-rahasia="1">Simpan ke Obsidian</button></div>'
        : '<h2 id="judulModal">Catatan ini sudah ada</h2><p><b>' + aman(kf.nama) + '</b> sudah ada di folder Obsidian. Menimpanya menghapus semua yang Anda tambahkan di catatan itu.</p>' +
          '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
          '<button type="button" class="tombol-garis" data-aksi="simpanObsidian" data-cara="timpa">Timpa</button>' +
          '<button type="button" class="tombol-utama" data-aksi="simpanObsidian" data-cara="salinan">Simpan salinan baru</button></div>';
    } else if (keadaan.modal === 'awan') {
      var ml = keadaan.modalLayanan || { kode: '', nama: 'layanan awan' };
      var nl = aman(ml.nama.split(' (')[0]);
      var dl = ((keadaan.atur && keadaan.atur.awan && keadaan.atur.awan.layanan) || []).filter(function (x) { return x.kode === ml.kode; })[0];
      isi = '<h2 id="judulModal">Kirim isi rapat ke ' + nl + '?</h2>' +
        '<p>Transkrip rapat dikirim ke server ' + nl + ' untuk diringkas. Rapat bertanda <b>Rahasia</b> tidak pernah dikirim. ' +
        'Bila ' + nl + ' gagal, Simak otomatis memakai AI di laptop.</p>' +
        (dl && dl.catatan ? '<p class="keterangan">' + aman(dl.catatan) + '</p>' : '') +
        '<p class="keterangan">Baca syarat dan kebijakan privasi ' + nl + ' sebelum mengirim rapat yang sensitif. ' +
        'Pada jalur gratis, banyak layanan boleh memakai isi yang dikirim untuk meningkatkan produknya.</p>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
        '<button type="button" class="tombol-utama" data-aksi="setujuAwan">Saya mengerti, pakai ' + nl + '</button></div>';
    } else if (keadaan.modal === 'suara') {
      var ms = keadaan.modalLayanan || { kode: '', nama: 'layanan awan' };
      var ns = aman(ms.nama.split(' (')[0]);
      isi = '<h2 id="judulModal">Kirim rekaman suara ke ' + ns + '?</h2>' +
        '<p>Rekaman suara rapat (bukan hanya teksnya) dikirim ke server ' + ns + ' untuk ditranskrip. Rapat bertanda <b>Rahasia</b> tidak pernah dikirim. ' +
        'Bila ' + ns + ' gagal, Simak otomatis mentranskrip di laptop.</p>' +
        '<p class="keterangan">Suara bisa memuat identitas pembicara. Baca syarat dan kebijakan privasi ' + ns + ' sebelum mengirim rapat yang sensitif. ' +
        'Persetujuan ini terpisah dari persetujuan ringkasan.</p>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
        '<button type="button" class="tombol-utama" data-aksi="setujuSuara">Saya mengerti, kirim suara ke ' + ns + '</button></div>';
    } else if (keadaan.modal === 'periksa') {
      var mp = keadaan.modalPeriksa || { kandidat: [] };
      isi = '<div class="isi-periksa"><h2 id="judulModal">Pastikan nama dan lembaga</h2>' +
        '<p>Hasil dengar suara masih bisa keliru. Periksa dulu: ubah penulisan yang salah, biarkan yang sudah benar.</p>' +
        '<div class="daftar-periksa">' + mp.kandidat.map(function (k) {
          return '<div class="baris-periksa"><div><b>' + aman(k.teks) + '</b> <span class="keterangan">' + k.jumlah + 'x &middot; ' + aman(k.alasan.join(', ')) + '</span>' +
            '<span class="cuplikan-periksa">&hellip;' + aman(k.cuplikan) + '&hellip;</span>' +
            (k.saran && k.saran.length ? '<span class="saran-periksa">Mungkin: ' + k.saran.map(function (sr) {
              return '<button type="button" class="tombol-garis kecil" data-aksi="isiSaran" data-untuk="' + aman(k.teks) + '" data-nilai="' + aman(sr) + '">' + aman(sr) + '</button>';
            }).join(' ') + '</span>' : '') + '</div>' +
            '<input class="isian kecil" data-periksa="' + aman(k.teks) + '" value="' + aman(k.teks) + '" aria-label="Penulisan yang benar untuk ' + aman(k.teks) + '"></div>';
        }).join('') + '</div>' +
        '<label class="baris-cek"><input type="checkbox" id="periksaSimpan" checked> Simpan perbaikan ke ringkasan, transkrip, dan kamus istilah</label>' +
        '<label class="baris-cek"><input type="checkbox" id="periksaTranskrip" checked> Sertakan transkrip lengkap</label>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
        '<button type="button" class="tombol-garis" data-aksi="salinTanpaPeriksa">Salin tanpa perbaikan</button>' +
        '<button type="button" class="tombol-utama" data-aksi="jalankanSalin">Salin notulen</button></div></div>';
    } else if (keadaan.modal === 'data') {
      var dm = keadaan.modalData || {};
      isi = dm.jenis === 'pulihkan'
        ? '<h2 id="judulModal">Ganti data dengan cadangan?</h2>' +
          '<p>Cadangan berisi <b>' + dm.jumlah_rapat + ' rapat</b>' + (dm.dibuat ? ' (dibuat ' + aman(dm.dibuat.replace('T', ' ')) + ')' : '') + '. Data Simak sekarang diganti isi cadangan itu.</p>' +
          '<p class="keterangan">Salinan data sekarang disimpan dulu di folder cadangan, jadi bisa dikembalikan. Rekaman suara tidak ikut cadangan. Persetujuan privasi layanan awan tidak dipulihkan.</p>' +
          '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
          '<button type="button" class="tombol-utama" data-aksi="jalankanData">Ganti data</button></div>'
        : '<h2 id="judulModal">Pindahkan rapat dari data lama?</h2>' +
          '<p><b>' + dm.baru + ' rapat baru</b> akan disalin' + (dm.dilewati ? ' (' + dm.dilewati + ' sudah ada dan dilewati)' : '') + ', termasuk rekaman suara sekitar ' + teksMB(dm.audio_mb) + '.</p>' +
          '<p class="keterangan">Data lama tidak diubah. Salinan data Simak sekarang disimpan dulu di folder cadangan. Proses bisa beberapa menit bila rekamannya besar.</p>' +
          '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Batal</button>' +
          '<button type="button" class="tombol-utama"' + (dm.baru ? '' : ' disabled') + ' data-aksi="jalankanData">Pindahkan</button></div>';
    } else if (keadaan.modal === 'kelola') {
      var r = keadaan.rapat;
      isi = '<h2 id="judulModal">Kelola rapat</h2>' +
        '<label class="label-isian" for="judulBaru">Judul rapat</label>' +
        '<div style="display:flex;gap:8px"><input id="judulBaru" class="isian" maxlength="120" value="' + aman(r.judul) + '">' +
        '<button type="button" class="tombol-utama" data-aksi="simpanJudul">Simpan</button></div>' +
        '<div class="baris-kelola"><div><b>Hapus audio saja</b><span class="keterangan">Transkrip dan ringkasan tetap ada. File suara dipindahkan ke Recycle Bin.</span></div>' +
        '<button type="button" class="tombol-garis" data-aksi="hapusAudio"' + (r.ada_transkrip && r.ada_audio ? '' : ' disabled') + '>Hapus audio</button></div>' +
        '<div class="baris-kelola"><div><b>Padatkan audio</b><span class="keterangan">' + (r.audio_padat
          ? 'Audio sudah dipadatkan (' + teksMB(r.audio_mb) + ').'
          : r.ada_audio ? 'Ubah WAV (' + teksMB(r.audio_mb) + ') menjadi Opus, sekitar ' + teksMB(r.perkiraan_padat_mb) +
            '. Suara tetap jelas untuk didengar ulang. WAV aslinya ke Recycle Bin.' : 'Rapat ini tidak punya audio.') + '</span></div>' +
        '<button type="button" class="tombol-garis" data-aksi="padatkanAudio"' + (r.ada_audio && !r.audio_padat ? '' : ' disabled') + '>Padatkan</button></div>' +
        '<div class="baris-kelola"><div><b>Hapus rapat</b><span class="keterangan">Transkrip, ringkasan, dan momen dihapus dari Simak. Folder audionya dipindahkan ke Recycle Bin.</span></div>' +
        '<button type="button" class="tombol-bahaya" data-aksi="hapusRapat">Hapus rapat</button></div>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Tutup</button></div>';
    } else {
      isi = '<h2 id="judulModal">Rekaman masih berjalan</h2>' +
        '<p>Stop dan simpan rekaman, lalu tutup Simak? Rekaman yang tersimpan akan diproses saat Simak dibuka lagi.</p>' +
        '<div class="aksi-modal"><button type="button" class="tombol-garis" data-aksi="tutupModal">Lanjut merekam</button>' +
        '<button type="button" class="tombol-gelap" data-aksi="stopLaluTutup">Stop, simpan, lalu tutup</button></div>';
    }
    el.innerHTML = '<div class="latar-modal"><div class="kotak-modal" role="dialog" aria-modal="true" aria-labelledby="judulModal">' + isi + '</div></div>';
  }

  function gambarLayarRekam() {
    var s = keadaan.rekam || {};
    var bisaMini = !keadaan.infoRekam || keadaan.infoRekam.jendela_mini;
    return '<div class="layar-rekam muncul">' +
      // Judul dan kontrol rekam satu baris di atas, menempel saat halaman digulir
      '<div class="bar-rekam"><div class="judul-rekam"><span class="lencana-rekam"><span class="titik-denyut"></span><span class="teks-rec" data-pesan="1">Merekam</span></span>' +
      '<h1 id="judulSedangRekam" title="' + aman(s.judul || '') + '">' + aman(s.judul || '') + '</h1></div>' +
      '<div class="kendali-rekam"><button type="button" class="tombol-garis" data-aksi="jedaRekam" data-label="1">' + ikon.jeda + 'Jeda</button>' +
      '<button type="button" class="tombol-gelap" data-aksi="stopRekam"><span class="kotak-stop"></span>Stop dan simpan</button>' +
      (bisaMini ? '<button type="button" class="tombol-garis ikon-saja" data-aksi="bukaMini" aria-label="Jendela mini, tetap di atas Zoom" title="Jendela mini, tetap di atas Zoom">' + ikonMini + '</button>' : '') +
      '</div></div>' +
      '<section class="kartu kartu-rekam"><span class="keterangan">Mikrofon dan audio sistem direkam. Tanpa bot, peserta Zoom tidak melihat apa pun</span>' +
      '<div class="timer" id="timer" aria-live="off">' + aman(s.waktu || '00:00') + '</div>' +
      '<div class="dua-meter">' +
      '<div><span class="keterangan">Mikrofon (suara Anda)</span><div class="bilah-meter"><div id="meterMik" class="isi-meter hijau"></div></div></div>' +
      '<div><span class="keterangan">Audio sistem (peserta Zoom, Meet)</span><div class="bilah-meter"><div id="meterSistem" class="isi-meter"></div></div></div></div>' +
      '<div id="peringatanMik" class="peringatan" role="alert" hidden><b>20 detik pertama belum ada ucapan yang tertangkap mikrofon.</b> ' +
      'Periksa tombol mute di keyboard atau pilihan mikrofon. Rekaman tetap berjalan.</div></section>' +
      '<section class="kartu"><div class="baris-tandai"><button type="button" class="tombol-utama besar" data-aksi="tandaiMomen">' + ikonTanda + 'Tandai momen</button>' +
      '<span class="keterangan">Tekan saat ada keputusan atau hal penting. Waktunya tercatat dan dipakai saat meringkas.</span></div>' +
      '<div class="baris-catatan"><div class="kolom-isian"><label class="label-isian" for="catatanRekam">Catatan cepat</label>' +
      '<input id="catatanRekam" class="isian" placeholder="Misalnya: data dikirim hari Jumat"></div>' +
      '<button type="button" class="tombol-garis" data-aksi="simpanCatatan">Simpan catatan</button></div>' +
      '<div id="daftarMomen" class="daftar-momen"></div></section></div>';
  }

  var jumlahMomenTergambar = -1;
  function gambarDaftarMomen(momen) {
    var el = document.getElementById('daftarMomen');
    if (!el) return;
    jumlahMomenTergambar = momen.length;
    el.innerHTML = momen.length ? '<span class="label-isian">MOMEN DAN CATATAN</span>' + momen.map(function (m) {
      return '<div class="baris-momen"><span class="waktu">' + m.waktu + '</span><span>' +
        (m.jenis === 'tanda' ? 'Momen ditandai' : aman(m.teks)) + '</span>' +
        '<button type="button" class="hapus-momen" data-aksi="hapusMomen" data-id="' + m.id + '" aria-label="Hapus" title="Hapus">&times;</button></div>';
    }).join('') : '';
  }

  // Tampilan saat rekaman dijeda: titik berhenti berdenyut, tulisan "Dijeda", tombol berganti menjadi Lanjutkan
  function terapkanJeda(dijeda) {
    document.body.classList.toggle('dijeda', dijeda);
    Array.prototype.forEach.call(document.querySelectorAll('.teks-rec'), function (el) {
      el.textContent = el.dataset.pesan
        ? (dijeda ? 'Dijeda, suara tidak direkam' : 'Merekam')
        : (dijeda ? 'JEDA' : 'REC');
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-aksi="jedaRekam"]'), function (b) {
      if (b.dataset.status === String(dijeda)) return;  // jangan menggambar ulang tombol setiap 0,3 detik
      b.dataset.status = String(dijeda);
      var nama = dijeda ? 'Lanjutkan merekam' : 'Jeda rekaman';
      b.innerHTML = (dijeda ? ikon.putar : ikon.jeda) + (b.dataset.label ? (dijeda ? 'Lanjutkan' : 'Jeda') : '');
      b.setAttribute('aria-label', nama);
      b.title = nama;
    });
  }

  // Perbarui angka dan meter tanpa menggambar ulang halaman, supaya ketikan catatan tidak terganggu
  function perbaruiRekam(s, paksa) {
    var timer = document.getElementById('timer');
    if (timer) timer.textContent = s.waktu;
    var mik = document.getElementById('meterMik');
    if (mik) mik.style.width = Math.round(s.level_mikrofon * 100) + '%';
    var sis = document.getElementById('meterSistem');
    if (sis) sis.style.width = Math.round(s.level_sistem * 100) + '%';
    var p = document.getElementById('peringatanMik');
    if (p) p.hidden = !s.mikrofon_diam;
    var judul = document.getElementById('judulJendela');
    if (judul && keadaan.layar === 'rekam') { judul.textContent = (s.dijeda ? 'Dijeda ' : 'Merekam ') + s.waktu; kirimJudulJendela(); }
    terapkanJeda(!!s.dijeda);
    var tombolTanda = document.getElementById('jumlahTanda');
    if (tombolTanda) tombolTanda.textContent = s.momen.length;
    if (paksa || s.momen.length !== jumlahMomenTergambar) gambarDaftarMomen(s.momen);
    var tombolKembali = document.querySelector('.tombol-rekam.sedang');
    if (tombolKembali) tombolKembali.lastChild.textContent = 'Kembali ke rekaman ' + s.waktu;
  }

  var ikonCiut = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M5 12h14"/></svg>';
  var modeMini = 'mini';  // 'mini' atau 'pil'

  function gambarMini(s) {
    var el = document.getElementById('mini');
    document.body.classList.toggle('mode-kotak', modeMini === 'pil' && s.merekam);
    if (!s.merekam) {
      document.body.classList.remove('dijeda');
      el.innerHTML = '<div class="mini-selesai">Rekaman selesai. Simak sedang memprosesnya.</div>';
      return;
    }
    if (modeMini === 'pil') {
      // Kotak kecil berisi logo Simak. Titik di sudut tetap menandakan rekaman berjalan (merah) atau dijeda (abu-abu);
      // waktu ada di tooltip dan label aksesibilitas. Klik membuka jendela mini lagi.
      if (!document.querySelector('.tombol-pil')) {
        el.innerHTML = '<button type="button" class="tombol-pil" data-aksi="lebarkanMini">' +
          '<img src="simak-tanda.svg" alt="" aria-hidden="true"><span class="titik-denyut titik-sudut"></span></button>';
      }
      var kotak = document.querySelector('.tombol-pil');
      var kabar = (s.dijeda ? 'Rekaman dijeda ' : 'Sedang merekam ') + s.waktu + '. Klik untuk membuka jendela mini';
      if (kotak.dataset.kabar !== kabar) {
        kotak.dataset.kabar = kabar;
        kotak.title = kabar;
        kotak.setAttribute('aria-label', kabar);
      }
      terapkanJeda(!!s.dijeda);
      return;
    }
    if (!document.querySelector('.mini-aksi')) {
      el.innerHTML = '<div class="mini-atas"><span class="lencana-rec pywebview-drag-region"><span class="titik-denyut"></span><span class="teks-rec">REC</span></span>' +
        '<b id="timer" class="timer-mini pywebview-drag-region">00:00</b>' +
        '<span class="judul-mini pywebview-drag-region">' + aman(s.judul) + '</span>' +
        '<button type="button" class="tombol-kecil ikon" data-aksi="ciutkanMini" aria-label="Kecilkan menjadi tanda REC" title="Kecilkan menjadi tanda REC">' + ikonCiut + '</button>' +
        '<button type="button" class="tombol-kecil ikon" data-aksi="kembaliPenuh" aria-label="Kembalikan ke jendela penuh" title="Kembalikan ke jendela penuh">' + ikonMini + '</button></div>' +
        '<div class="mini-meter"><div class="bilah-meter"><div id="meterMik" class="isi-meter hijau"></div></div>' +
        '<div class="bilah-meter"><div id="meterSistem" class="isi-meter"></div></div></div>' +
        '<div class="mini-aksi"><button type="button" class="tombol-utama" data-aksi="tandaiMomen">' + ikonTanda + 'Tandai (<span id="jumlahTanda">0</span>)</button>' +
        '<button type="button" class="tombol-garis stop-mini" data-aksi="jedaRekam" aria-label="Jeda rekaman" title="Jeda rekaman">' + ikon.jeda + '</button>' +
        '<button type="button" class="tombol-gelap stop-mini" data-aksi="stopRekam" aria-label="Stop dan simpan" title="Stop dan simpan"><span class="kotak-stop"></span></button></div>' +
        '<div id="peringatanMik" class="mini-peringatan" hidden>Mikrofon belum menangkap suara</div>';
    }
    perbaruiRekam(s);
  }

  function selesaiRekam(rapatId) {
    document.body.classList.remove('dijeda');
    keadaan.rekamAktif = false;
    keadaan.rekam = null;
    keadaan.layar = 'rapat';
    jumlahMomenTergambar = -1;
    return muatDaftar().then(function () { return bukaRapat(rapatId); });
  }

  // Selama merekam, minta waktu dan meter setiap 0,3 detik
  var memintaRekam = false;
  setInterval(function () {
    if (!api || memintaRekam || !(keadaan.rekamAktif || MINI)) return;
    memintaRekam = true;
    api.status_rekam().then(function (s) {
      memintaRekam = false;
      if (MINI) { gambarMini(s); return; }
      if (s.merekam) {
        keadaan.rekam = s;
        if (keadaan.layar === 'rekam') perbaruiRekam(s);
        else {
          var tombol = document.querySelector('.tombol-rekam.sedang');
          if (tombol) tombol.lastChild.textContent = 'Kembali ke rekaman ' + s.waktu;
        }
      } else if (keadaan.rekamAktif) {
        // Dihentikan dari jendela mini
        selesaiRekam(keadaan.rekam && keadaan.rekam.rapat_id);
      }
    }, function () { memintaRekam = false; });
  }, 300);

  // Dipanggil Python saat jendela ditutup ketika masih merekam
  function tanyaTutupSaatMerekam() {
    keadaan.modal = 'tutup';
    gambarModal();
  }

  // Mulai

  function mulai(apiDipakai) {
    if (api) return;
    api = apiDipakai;
    if (MINI) {  // jendela mini hanya memantau rekaman, dengan tema yang sama
      api.info_aplikasi().then(function (info) { terapkanTema(info.tema); terapkanTampilan(info.tampilan); });
      return;
    }
    api.info_aplikasi().then(function (info) {
      keadaan.info = info;
      document.title = info.nama;
      terapkanSkala(info.skala || 1, false);
      terapkanTema(info.tema);
      terapkanTampilan(info.tampilan);
      if (api.status_awan) api.status_awan().then(function (s) { catatAwan({ awan: s }); });
      if (info.sambutan) {
        keadaan.layar = 'sambutan';
        keadaan.sambutan = { langkah: 1, nama: info.pemilik === 'Pengguna 1' ? '' : info.pemilik };
      }
      return Promise.all([muatDaftar(), api.status_rekam()]);
    }).then(function (hasil) {
      if (keadaan.layar === 'sambutan') { gambar(); return; }
      cekAI();
      cekUnduh().then(function () { gambarUtama(); });
      var s = hasil[1];
      if (s && s.merekam) {  // halaman dimuat ulang saat merekam
        keadaan.rekamAktif = true;
        keadaan.layar = 'rekam';
        keadaan.rekam = s;
        gambar();
        return;
      }
      if (keadaan.pilih != null) return bukaRapat(keadaan.pilih);
      gambar();
    }).catch(function (err) {
      document.getElementById('utama').innerHTML = '<div class="kotak-info">Simak gagal memuat data: ' + aman(err && err.message || err) + '</div>';
    });
  }

  window.Simak = { mulai: mulai, markdownKeKartu: markdownKeKartu, keadaan: keadaan, tanyaTutupSaatMerekam: tanyaTutupSaatMerekam };

  if (/[?&]pratinjau/.test(location.search)) {
    var skrip = document.createElement('script');
    skrip.src = 'pratinjau.js';
    skrip.onload = function () { mulai(window.apiPratinjau); };
    document.body.appendChild(skrip);
  } else if (window.pywebview && window.pywebview.api) {
    mulai(window.pywebview.api);
  } else {
    window.addEventListener('pywebviewready', function () { mulai(window.pywebview.api); });
  }
})();
