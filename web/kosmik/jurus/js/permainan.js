// Kerangka permainan bersama: menu, HUD, bidikan, mode BEBAS & TANTANGAN, kamera, pengaturan. Tiap game mengisi lewat objek `game`.
import { Mesin, MUTU, tinggi, tinggiAsli, THREE } from './mesin.js';
import { segelBentuk, menyeret, Pemain, V, jepit, halus } from './pemain.js';
import { Pelacak } from './pelacak.js';
import { Suara } from './suara.js';
import { gambarTangan } from './pose.js';
import { Gerak } from './gerak.js';
import { Awan } from './awan.js';
import { NAMA_BANGUNAN } from './rancangan.js';

const $ = id => document.getElementById(id), aman = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const IKON = {
  jeda: '<path d="M8 5v14M16 5v14"/>', mata: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>', bahu: '<circle cx="9" cy="7" r="3.4"/><path d="M3 20c0-4 2.6-7 6-7s6 3 6 7M17 8l4 0M19 6l0 4"/>',
  suara: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M16.5 8.5a5 5 0 010 7M19 6a8.5 8.5 0 010 12"/>', bisu: '<path d="M4 9v6h4l5 4V5L8 9z"/><path d="M17 9l5 6M22 9l-5 6"/>', kamera: '<path d="M3 7h12v10H3zM15 11l6-3v8l-6-3z"/>', penuh: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>', bintang: '<path d="M12 2.5l2.9 6.3 6.8.8-5 4.7 1.3 6.8L12 17.7 6 21.1l1.3-6.8-5-4.7 6.8-.8z"/>', gembok: '<path d="M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 017 0v3"/>',
};
const ikon = (n, isi = false) => `<svg viewBox="0 0 24 24" class="ik${isi ? ' isi' : ''}" aria-hidden="true">${IKON[n]}</svg>`;
const SENTUH = matchMedia('(pointer:coarse)').matches, sentuhkan = l => !SENTUH ? l.tikus : l.sentuh || l.tikus.replace(/tahan tombol \d/g, 'pilih jurusnya di bawah, tahan layar');
const nomor = e => { const k = /^(?:Digit|Numpad)(\d)$/.exec(e.code || ''); return k ? +k[1] || 10 : NaN; };   // dibaca dari letak tombolnya, jadi tetap terbaca selagi Shift ditahan
const KULIT = [['#f2cfae', 'Terang'], ['#d9a27e', 'Kuning langsat'], ['#b57a52', 'Sawo matang'], ['#7a4c33', 'Gelap']];

export class Permainan {
  constructor(game) {
    this.game = game; this.keadaan = 'memuat'; this.skor = 0; this.kombo = 0; this.tKombo = 0; this.waktu = 0; this.apung = []; this.kunciHal = null;
    this.simpan = { bintang: {}, rekor: 0, atur: { mutu: 'megah', suara: true, musik: true, ucap: true, pandang: 1, kulit: 1 } }; try { const s = JSON.parse(localStorage.getItem('jurus-' + game.id) || 'null'); if (s) { Object.assign(this.simpan, s); this.simpan.atur = { mutu: 'megah', suara: true, musik: true, ucap: true, pandang: 1, kulit: 1, ...s.atur }; } } catch (e) { /* penyimpanan tidak tersedia */ }
    if (!MUTU[this.simpan.atur.mutu]) this.simpan.atur.mutu = 'megah'; this._dom();
  }
  catat() { try { localStorage.setItem('jurus-' + this.game.id, JSON.stringify({ bintang: this.simpan.bintang, rekor: this.simpan.rekor, atur: this.simpan.atur })); } catch (e) { /* abaikan */ } }

  async mulai() {
    const g = this.game, A = this.simpan.atur; await Mesin.siapkan(); this.mesin = new Mesin($('kanvas'), g.tema, A.mutu); this.suara = new Suara(g.id === 'ninja' ? 'ninja' : 'kosmik', g.suara); this.suara.on = A.suara; this.suara.musikOn = A.musik; this.suara.ucapOn = A.ucap; this.pelacak = new Pelacak();
    this.pemain = new Pemain(this.mesin, { gaya: g.gaya, warna: { ...g.warna, kulit: KULIT[A.kulit][0] }, alias: g.alias, aktif: g.segel, logo: g.logo, geser: g.geser }); if (g.geser) this.mesin.batasPitch = [-1.25, 1.25]; this.batasPutar = BATAS_PUTAR; if (g.jelajah) { const M = this.mesin; this.batasPutar = M.batasYaw = Infinity; M.jauhBidik = 300; M.efek.u.uLembut.value = 1; this.gerak = this.pemain.jelajah = new Gerak(this); this.awan = new Awan(M.scene, M.dunia); M.tiap.push(dt => this.awan.langkah(dt, M.kamera)); }
    this.mesin.pandang = A.pandang; this.mesin._campur = A.pandang === 2 ? 1 : 0; this.kendali = g.buat(this); this._kotaSaat(); this._masukan(); this.mesin.tiap.push((dt, dtN) => this._langkah(dt, dtN)); this.mesin.langkah(1 / 60); this.mesin.gambar(); const gs = getComputedStyle($('spanduk').children[0]); for (const [f, t] of [[`${gs.fontWeight} 40px ${gs.fontFamily}`, g.huruf], ['700 20px "M PLUS 1p"', 'ōū']]) document.fonts?.load(f, t).catch(() => { /* memakai huruf bawaan */ }); await this.kendali.siapkan?.(); await this._hangatkan(); this.keMenu(); this.mesin.langkah(1 / 60); this.mesin.gambar(); this.mesin.mulai(); document.body.classList.add('siap');
  }

  // Semua jurus dijalankan sekali di balik layar muat, supaya shadernya sudah siap dan jurus pertama pemain tidak tersendat.
  // Bahan yang dibuang selama itu disimpan: selama masih ada, three.js tidak menyusun ulang program yang sama.
  async _hangatkan() {
    const M = this.mesin, E = M.efek, K = this.kendali, on = this.suara.on, P = THREE.Material.prototype, buang = P.dispose, simpan = this.bahan = [], t0 = performance.now(), nafas = () => new Promise(r => setTimeout(r, 0)); this.suara.on = false; P.dispose = function () { simpan.push(this); };
    try {
      M.scalaPiksel = 0.35; M.ukur(); this.mulaiBebas(); M.kota.kosongkan(); M.kota.tambah({ jenis: 'rumah', x: 0, z: -30, tumbuh: false }); M.simulasi(0.3); const L = K.daftarHangat();   // satu rumah saja sebagai sasaran: yang lama di sini hitungan puingnya, bukan shadernya
      $('muat-teks').textContent = 'Menyiapkan jurus...';
      for (let i = 0; i < L.length && performance.now() - t0 < 6000; i++) { const [isi, lepas, lama] = L[i]; $('muat').querySelector('i').style.width = Math.round((i + 0.5) / L.length * 100) + '%'; await nafas(); isi(); for (let k = 0; k < 2; k++) { M.simulasi(0.1, null, 30); M.gambar(); } lepas(); for (let k = 0; k < 9; k++) { M.simulasi(lama / 9, null, 30); M.gambar(); } K.hentikanAktif(); this.hangat = { selesai: i + 1, dari: L.length, ms: Math.round(performance.now() - t0) }; }
    } catch (e) { console.warn('Pemanasan dilewati:', e); }
    P.dispose = buang; this._reset(); this.suara.on = on; $('spanduk').classList.remove('main'); $('petunjuk').classList.remove('ada'); this._tP = 0; this.noTata = -1;
    Object.assign(M, { guncang: 0, bentur: 0, garis: 0, gelap: 0, gelapMau: 0, lambatSisa: 0, skala: 1, fovDorong: 0, scalaPiksel: 1 }); E.kilat = 0; M.ukur();
  }

  // ------------------------------------------------------------------ DOM
  _dom() {
    const g = this.game, D = document.createElement('div'); D.id = 'antar'; document.body.append(D);
    D.innerHTML = `
      <div id="tepi" aria-hidden="true"><i><svg viewBox="0 0 24 24"><path d="M15 4 7 12l8 8"/></svg></i><i><svg viewBox="0 0 24 24"><path d="m9 4 8 8-8 8"/></svg></i></div>
      <div id="bidikan" aria-hidden="true"><div class="bidik kanan"><svg viewBox="0 0 64 64"><circle class="alas" cx="32" cy="32" r="22"/><circle class="isi" cx="32" cy="32" r="22" pathLength="100"/><circle class="titik" cx="32" cy="32" r="2.4"/><path class="toleh a" d="M4 23l-9 9 9 9"/><path class="toleh b" d="M60 23l9 9-9 9"/><path class="toleh c" d="M23 4l9-9 9 9"/><path class="toleh d" d="M23 60l9 9 9-9"/></svg></div><div class="bidik kiri"><svg viewBox="0 0 64 64"><circle class="alas" cx="32" cy="32" r="22"/><circle class="isi" cx="32" cy="32" r="22" pathLength="100"/><circle class="titik" cx="32" cy="32" r="2.4"/><path class="toleh a" d="M4 23l-9 9 9 9"/><path class="toleh b" d="M60 23l9 9-9 9"/><path class="toleh c" d="M23 4l9-9 9 9"/><path class="toleh d" d="M23 60l9 9 9-9"/></svg></div>
        <div id="kunci"><i></i><i></i><i></i><i></i><b></b><span><em></em></span></div></div>
      <div id="apung" aria-hidden="true"></div>
      <div id="spanduk" aria-live="polite"><strong lang="ja"></strong><span></span></div>
      <header id="hud"><div class="kiri"><p id="tujuan"></p><p id="subtujuan"></p></div><div class="tengah"><span id="waktu"></span><span id="ketinggian"></span></div><div class="kanan"><span id="skor">0</span><span id="kombo"></span></div></header>
      <nav id="alat"><button id="a-jeda" title="Jeda (Esc)" aria-label="Jeda">${ikon('jeda')}</button><button id="a-pandang" title="Ganti sudut pandang (V)" aria-label="Ganti sudut pandang">${ikon('mata')}</button><button id="a-suara" title="Suara (M)" aria-label="Suara">${ikon('suara')}</button><button id="a-penuh" title="Layar penuh (F)" aria-label="Layar penuh">${ikon('penuh')}</button></nav>
      ${g.jelajah && SENTUH ? `<div id="gerak" role="group" aria-label="Bergerak"><div>${[['maju', 'Maju', 'M12 19V5M5 12l7-7 7 7'], ['mundur', 'Mundur', 'M12 5v14M5 12l7 7 7-7']].map(tombolGerak).join('')}</div><div>${[['naik', 'Naik', 'M5 4h14M12 20V9M6 14l6-6 6 6'], ['turun', 'Turun', 'M5 20h14M12 4v11M6 10l6 6 6-6']].map(tombolGerak).join('')}</div></div>` : ''}
      <div id="bilah" role="toolbar" aria-label="Jurus"></div><p id="petunjuk" aria-live="polite"></p>
      <figure id="pratinjau" hidden><canvas width="208" height="156"></canvas><figcaption><i></i><span>Kamera menyala</span><button id="k-mati">Matikan</button></figcaption></figure>
      <video id="video" playsinline muted hidden></video>
      <section id="menu" class="layar"><div class="judul"><h1>${g.judul}</h1><p>${aman(g.sub)}</p></div>
        <div class="mode" role="radiogroup" aria-label="Mode"><button data-mode="tantangan" role="radio"><b>Tantangan</b><span>${g.level.length} babak, waktu dan bintang</span></button><button data-mode="bebas" role="radio"><b>Bebas</b><span>Hancurkan sesukamu, bangunan tumbuh lagi</span></button></div>
        <div class="mulai"><button id="m-kamera" class="utama">${ikon('kamera')}Main dengan tangan</button><button id="m-tikus">${SENTUH ? 'Main dengan sentuhan' : 'Main dengan tetikus'}</button></div>
        <p id="m-kabar" role="status"></p><div class="baris"><button id="m-cara">Cara main</button><button id="m-atur">Pengaturan</button><claude-share></claude-share></div></section>
      <section id="cara" class="layar gulir"><h2>${aman(g.judulCara)}</h2><p class="pengantar">${aman(g.pengantar)}</p><div class="kartu">${g.kartu(gambarTangan)}</div><div class="catatan">${g.catatan}</div><div class="baris"><button class="utama kembali">Mengerti</button></div></section>
      <section id="atur" class="layar gulir"><h2>Pengaturan</h2><div class="opsi" id="opsi"></div><div class="baris"><button class="utama kembali">Selesai</button></div></section>
      <section id="babak" class="layar gulir"><h2>Pilih babak</h2><div id="daftar"></div><div class="baris"><button class="kembali">Kembali</button></div></section>
      <section id="jeda" class="layar"><h2>Jeda</h2><div class="tumpuk"><button id="j-lanjut" class="utama">Lanjut</button><button id="j-ulang">Ulangi</button><button id="j-cara">Cara main</button><button id="j-atur">Pengaturan</button><button id="j-menu">Ke menu</button></div></section>
      <section id="hasil" class="layar"><h2 id="h-judul"></h2><div id="h-bintang"></div><dl id="h-rinci"></dl><div class="baris"><button id="h-lanjut" class="utama"></button><button id="h-ulang">Ulangi</button><button id="h-menu">Ke menu</button></div></section>
      <section id="hitung" aria-live="assertive"><span></span><p></p></section>
      <section id="muat" class="layar tipis"><p id="muat-teks">Menyiapkan padang rumput...</p><div class="garis"><i></i></div><button id="muat-batal" hidden>Pakai tetikus saja</button></section>`;
    this.$b = { kanan: D.querySelector('.bidik.kanan'), kiri: D.querySelector('.bidik.kiri') }; this.mode = 'tantangan'; this._modeUI(); const klik = (id, f) => $(id).addEventListener('click', e => { this.suara?.mulai(); this.suara?.main('klik'); f(e); });
    D.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => { this.mode = b.dataset.mode; this._modeUI(); this.suara?.mulai(); this.suara?.main('klik'); }));
    klik('m-kamera', () => this.pakaiKamera()); klik('m-tikus', () => { this.pemain.sumber = 'tikus'; this.lanjutMode(); }); klik('m-cara', () => this.buka('cara')); klik('m-atur', () => this.buka('atur')); klik('muat-batal', () => { this._batalKamera = true; this.matikanKamera(); $('muat').classList.remove('buka'); this.pemain.sumber = 'tikus'; this.lanjutMode(); });
    D.querySelectorAll('.kembali').forEach(b => b.addEventListener('click', () => { this.suara?.main('klik'); this.tutup(); })); klik('a-jeda', () => this.jeda()); klik('j-lanjut', () => this.lanjut()); klik('j-ulang', () => this.ulang()); klik('j-cara', () => this.buka('cara')); klik('j-atur', () => this.buka('atur')); klik('j-menu', () => this.keMenu()); klik('h-menu', () => this.keMenu()); klik('h-ulang', () => this.ulang()); klik('h-lanjut', () => this.babakLanjut()); klik('a-pandang', () => this.gantiPandang()); klik('a-suara', () => { this.atur('suara', !this.simpan.atur.suara); }); klik('a-penuh', () => this.layarPenuh()); klik('k-mati', () => { this.matikanKamera(); this.pemain.sumber = 'tikus'; this.petunjuk('Kamera dimatikan. Sekarang pakai tetikus.', 4); });
    if (!document.fullscreenEnabled) $('a-penuh').hidden = true; this._opsi();
  }
  _modeUI() { document.querySelectorAll('[data-mode]').forEach(b => { const y = b.dataset.mode === this.mode; b.classList.toggle('pilih', y); b.setAttribute('aria-checked', y); }); }
  _opsi() {
    const A = this.simpan.atur, kel = (nama, kunci, pil) => `<fieldset><legend>${nama}</legend><div class="segmen">${pil.map(([v, t, w]) => `<button data-k="${kunci}" data-v='${JSON.stringify(v)}' class="${A[kunci] === v ? 'pilih' : ''}" aria-pressed="${A[kunci] === v}">${w ? `<i style="background:${w}"></i>` : ''}${t}</button>`).join('')}</div></fieldset>`;
    $('opsi').innerHTML = kel('Grafis', 'mutu', [['megah', 'Megah'], ['sedang', 'Sedang'], ['hemat', 'Hemat']]) + kel('Sudut pandang', 'pandang', [[1, 'Dari mata'], [2, 'Dari belakang bahu']]) + kel('Efek suara', 'suara', [[true, 'Nyala'], [false, 'Mati']]) + kel('Musik', 'musik', [[true, 'Nyala'], [false, 'Mati']]) + kel('Suara nama jurus', 'ucap', [[true, 'Nyala'], [false, 'Mati']]) + kel('Warna kulit tangan', 'kulit', KULIT.map(([w, t], i) => [i, t, w]));
    $('opsi').onclick = e => { const b = e.target.closest('[data-k]'); if (!b) return; this.atur(b.dataset.k, JSON.parse(b.dataset.v)); this.suara?.mulai(); this.suara?.main('klik'); };
  }
  atur(k, v) { const A = this.simpan.atur; A[k] = v; if (this.mesin) { if (k === 'mutu') this.mesin.setMutu(v); if (k === 'pandang') this.mesin.pandang = v; if (k === 'suara') this.suara.setOn(v); if (k === 'musik') this.suara.setMusik(v); if (k === 'ucap') this.suara.ucapOn = v; if (k === 'kulit') this.pemain.setWarna('uKulit', KULIT[v][0]); } this._opsi(); $('a-suara').innerHTML = ikon(A.suara ? 'suara' : 'bisu'); $('a-pandang').innerHTML = ikon(A.pandang === 1 ? 'mata' : 'bahu'); this.catat(); }
  gantiPandang() { this.atur('pandang', this.simpan.atur.pandang === 1 ? 2 : 1); this.petunjuk(this.simpan.atur.pandang === 1 ? 'Pandangan dari mata' : 'Pandangan dari belakang bahu', 1.6); }
  layarPenuh() { try { const p = document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); p?.catch?.(() => this.petunjuk('Layar penuh tidak diizinkan di sini', 2)); } catch (e) { this.petunjuk('Layar penuh tidak diizinkan di sini', 2); } }

  // ------------------------------------------------------------------ pindah layar
  ke(k) { this.keadaan = k; document.body.dataset.keadaan = k; for (const id of ['menu', 'cara', 'atur', 'babak', 'jeda', 'hasil']) $(id).classList.toggle('buka', id === k); this._atasnya = []; if (this.mesin) this.mesin.jeda = k === 'jeda'; if (k !== 'main') this.suara?.diam(); }
  buka(id) { (this._atasnya ||= []).push(id); $(id).classList.add('buka', 'atas'); $(id).scrollTop = 0; if (id === 'babak') this._babakUI(); }
  tutup() { const id = this._atasnya?.pop(); if (id) $(id).classList.remove('buka', 'atas'); }
  jeda() { if (this.keadaan !== 'main') return; this.ke('jeda'); }
  lanjut() { this.ke('main'); }
  keMenu() { this.kendali.bersih(); this.gerak?.awal(); this._tataMenu(); this.ke('menu'); this.suara.tegang = 0; this.bilah([]); $('petunjuk').textContent = ''; this.babak = null; this.permainanMode = null; }
  ulang() { if (this.permainanMode === 'bebas') this.mulaiBebas(); else this.mulaiBabak(this.noBabak); }
  get urut() { return this.game.urutan || this.game.level.map((l, i) => i); }   // urutan tampil babak; bintang tetap disimpan menurut nomor aslinya
  _berikut(i) { const U = this.urut; return U[U.indexOf(i) + 1]; }
  babakLanjut() { const n = this._berikut(this.noBabak); if (this.hasilMenang && n !== undefined) this.mulaiBabak(n); else if (this.hasilMenang) this.keMenu(); else this.ulang(); }
  lanjutMode() { if (this.mode === 'bebas') this.mulaiBebas(); else if (!Object.keys(this.simpan.bintang).length) this.mulaiBabak(0); else this.buka('babak'); }
  _babakUI() {
    $('daftar').innerHTML = this.urut.map((i, no) => { const l = this.game.level[i], b = this.simpan.bintang[i] || 0, buka = i === 0 || l.terbuka || this.simpan.bintang[i - 1] || b; return `<button data-i="${i}" ${buka ? '' : 'disabled'}><span class="no">${no}</span><b>${aman(l.nama)}</b><small>${aman(l.ringkas)}</small><span class="bt">${buka ? [0, 1, 2].map(k => `<svg viewBox="0 0 24 24" class="ik isi ${k < b ? 'dapat' : ''}">${IKON.bintang}</svg>`).join('') : ikon('gembok')}</span></button>`; }).join('');
    $('daftar').onclick = e => { const b = e.target.closest('[data-i]'); if (b && !b.disabled) { this.suara.main('klik'); this.mulaiBabak(+b.dataset.i); } };
  }

  // ------------------------------------------------------------------ kamera
  async pakaiKamera() {
    if (this.video?.srcObject && this.pelacak.lm) { this.pemain.sumber = 'kamera'; return this.lanjutMode(); }
    const kabar = t => { $('m-kabar').textContent = t; }; kabar(''); this._batalKamera = false; const m = $('muat'), maju = (t, k) => { $('muat-teks').textContent = t; m.querySelector('i').style.width = Math.round(k * 100) + '%'; }; maju('Meminta izin kamera...', 0.02); $('muat-batal').hidden = false; m.classList.add('buka', 'atas');
    const gagal = t => { m.classList.remove('buka', 'atas'); this.matikanKamera(); kabar(t); };
    let aliran; try { if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error(), { name: 'NotAllowedError' }); aliran = await navigator.mediaDevices.getUserMedia({ audio: false, video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 }, facingMode: 'user' } }); }
    catch (e) { return gagal(e.name === 'NotFoundError' ? 'Tidak ada kamera di perangkat ini. Kamu tetap bisa main dengan tetikus.' : e.name === 'NotReadableError' ? 'Kamera sedang dipakai aplikasi lain. Tutup dulu, lalu coba lagi.' : 'Kamera belum diizinkan. Kalau muncul pertanyaan izin, pilih Izinkan (halaman bisa dimuat ulang sendiri), lalu tekan tombol ini lagi. Main dengan tetikus selalu bisa.'); }
    if (this._batalKamera) { aliran.getTracks().forEach(t => t.stop()); return; }
    this.video = $('video'); this.video.srcObject = aliran; $('pratinjau').hidden = false; aliran.getVideoTracks()[0].addEventListener('ended', () => { this.matikanKamera(); this.pemain.sumber = 'tikus'; this.petunjuk('Kamera terputus. Sekarang pakai tetikus.', 5); });
    try { await this.video.play(); await this.pelacak.siapkan(maju); } catch (e) { console.error(e); return gagal('Pelacak tangan gagal dimuat di sini (' + (e.message || e) + '). Coba lagi, atau main dengan tetikus.'); }
    if (this._batalKamera) return; m.classList.remove('buka', 'atas'); this.pemain.sumber = 'kamera'; this.lanjutMode();
  }
  matikanKamera() { this.video?.srcObject?.getTracks().forEach(t => t.stop()); if (this.video) this.video.srcObject = null; $('pratinjau').hidden = true; }
  _pratinjau() {
    const c = $('pratinjau').querySelector('canvas'), x = c.getContext('2d'), w = c.width, h = c.height; x.save(); x.translate(w, 0); x.scale(-1, 1); x.globalAlpha = 0.85; x.drawImage(this.video, 0, 0, w, h); x.restore(); const J = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 10, 11, 12], [9, 13, 14, 15, 16], [13, 17, 18, 19, 20], [0, 17]];
    for (const d of this.pelacak.tangan) { const H = this.pemain.tangan[d.sisi]; x.strokeStyle = '#' + H.warna.getHexString(); x.lineWidth = 2.4; x.lineCap = 'round'; for (const j of J) { x.beginPath(); j.forEach((i, k) => x[k ? 'lineTo' : 'moveTo'](d.lm[i].x * w, d.lm[i].y * h)); x.stroke(); } const n = this.game.namaSegel[H.segel]; if (n) { x.font = '700 12px sans-serif'; x.fillStyle = '#fff'; x.strokeStyle = 'rgba(0,0,0,.7)'; x.lineWidth = 3; x.textAlign = 'center'; const px = jepit(d.lm[0].x * w, 34, w - 34), py = Math.min(h - 6, d.lm[0].y * h + 15); x.strokeText(n, px, py); x.fillText(n, px, py); x.textAlign = 'left'; } }
  }

  // ------------------------------------------------------------------ masukan tetikus, sentuh, papan ketik
  _masukan() {
    const K = this.pemain.tikus, k = $('kanvas'), W = this.gerak; const pos = e => { K.x = jepit(e.clientX / innerWidth, 0.01, 0.99); K.y = jepit(e.clientY / innerHeight, 0.02, 0.95); };
    addEventListener('pointermove', e => {
      const main = this.keadaan === 'main'; if (main && e.buttons & 2 && e.pointerType !== 'touch') { this.seret ||= { x: e.clientX, y: e.clientY, a: this.arahK || 0, b: this.arahP || 0 }; this.arahK = jepit(this.seret.a - (e.clientX - this.seret.x) / innerWidth * 4.2, -this.batasPutar, this.batasPutar); if (W) this.arahP = jepit(this.seret.b - (e.clientY - this.seret.y) / innerHeight * 2.4, ...this.mesin.batasPitch); return; } if (e.target.closest?.('#gerak')) return; this.seret = null;
      K.sentuh = e.pointerType === 'touch'; K.diam = !!e.target.closest?.('#alat'); K.diBilah = !!e.target.closest?.('#bilah'); if (this.pemain.sumber === 'tikus' && (main || this.keadaan === 'menu')) pos(e);
    }); document.documentElement.addEventListener('pointerleave', () => { K.diam = true; }); k.addEventListener('pointerdown', e => { if (this.keadaan !== 'main' || this.pemain.sumber !== 'tikus') return; if (e.button === 2) return; K.sentuh = e.pointerType === 'touch'; K.turun = true; K.diam = false; pos(e); this.suara.mulai(); try { k.setPointerCapture(e.pointerId); } catch (x) { /* abaikan */ } this.kendali.tekan(true); }); for (const n of ['pointerup', 'pointercancel']) addEventListener(n, e => { if (e.target.closest?.('#gerak')) return; K.turun = false; this.seret = null; if (e.button !== 2 && this.keadaan === 'main') this.kendali.tekan(false); }); k.addEventListener('contextmenu', e => e.preventDefault());
    for (const b of document.querySelectorAll('#gerak button')) { b.addEventListener('pointerdown', e => { e.preventDefault(); this.suara.mulai(); W.tekan.add(b.dataset.g); b.classList.add('tekan'); }); for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(n, () => { W.tekan.delete(b.dataset.g); b.classList.remove('tekan'); }); b.addEventListener('contextmenu', e => e.preventDefault()); }
    addEventListener('keydown', e => {
      if (W && this.keadaan === 'main' && !e.ctrlKey && !e.metaKey && !e.altKey && W.tombol(e.code, true)) { e.preventDefault(); this.suara.mulai(); return; }
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return; const n = W ? nomor(e) : +e.key; if (this.keadaan === 'main' && n >= 1 && n <= (W ? 10 : 9)) { this.suara.mulai(); if (this.pemain.sumber !== 'tikus') { this.pemain.sumber = 'tikus'; this.petunjuk('Pindah ke papan ketik dan tetikus', 2); } this.kendali.tombol(n - 1, true); return; }
      const t = e.key.toLowerCase(), pt = PUTAR[t]; if (pt && this.keadaan === 'main') { this.putarTombol = pt; if (t.length > 1) e.preventDefault(); return; } if (t === 'escape') { if (this._atasnya?.length) this.tutup(); else if (this.keadaan === 'main') this.jeda(); else if (this.keadaan === 'jeda') this.lanjut(); } else if (t === 'v') this.gantiPandang(); else if (t === 'm') this.atur('suara', !this.simpan.atur.suara); else if (t === 'f') this.layarPenuh(); else if (t === 'r' && this.keadaan === 'main') this.ulang(); else if (t === ' ' && this.keadaan === 'main') { e.preventDefault(); this.kendali.tekan(true); } else if (t === 'x' && this.keadaan === 'main') this.kendali.batal?.();
    }); addEventListener('keyup', e => { if (W) { if (e.key === 'Meta' || e.key === 'Control' || e.key === 'Alt') W.tekan.clear(); else if (W.tombol(e.code, false) && this.keadaan === 'main') { e.preventDefault(); return; } } const n = W ? nomor(e) : +e.key; if (PUTAR[e.key.toLowerCase()] === this.putarTombol) this.putarTombol = 0; if (this.keadaan === 'main' && n >= 1 && n <= (W ? 10 : 9)) this.kendali.tombol(n - 1, false); if (e.key === ' ' && this.keadaan === 'main') this.kendali.tekan(false); }); addEventListener('blur', () => { W?.tekan.clear(); K.tahan = null; this.putarTombol = 0; this.seret = null; }); document.addEventListener('visibilitychange', () => { if (document.hidden) this.jeda(); });
  }

  // ------------------------------------------------------------------ kota: skor & kejadian
  _kotaSaat() {
    const S = this.mesin.kota.saat, E = this.mesin.efek, C = this.suara, jauh = p => p.distanceTo(this.mesin.kamera.position);
    S.lepas = (b, n) => { if (this.keadaan !== 'main') return; if (b.lindungi) return; this.tambahSkor(n * 10, null); this.potongan = (this.potongan || 0) + n; this.kendali.tenaga?.(n); };
    S.runtuh = b => { const p = b.pusat.clone(); C.main('runtuh', { vol: 1 - Math.min(0.6, jauh(p) / 220) }); this.mesin.getar(0.55); E.debu(V(b.x, b.pos.y + 0.5, b.z), 22, b.jari * 0.8, '#b9a380', { ukuran: 5.5, umur: 4.5, laju: 8, atas: 0.3 }); if (this.keadaan === 'main') this._runtuh(b); };
    S.hantam = (p, dv, vol, keras) => { const j = jauh(p), v = Math.min(1, Math.sqrt(vol) * dv * 0.022) * (1 - Math.min(0.8, j / 170)); if (v > 0.05) C.main('hantam', { vol: v }); if (vol * dv > 7) { const y = tinggi(p.x, p.z); if (p.y - y < 4) { const s = Math.min(3, 0.5 + Math.cbrt(vol) * 0.55); E.debu(V(p.x, y + 0.2, p.z), 2 + s * 1.6, s * 0.7, '#b9a380', { ukuran: 1.5 * s, umur: 2.2, laju: 3.5 * s, atas: 0.25, alfa: 0.5 }); E.serpihan(p, 3 * s, 5, '#9a8b74', 0.16); this.mesin.dunia.bakar(p.x, p.z, s * 0.8, 0, 0.9); } } if (vol > 14) { this.mesin.getar(Math.min(0.75, 0.10 * Math.cbrt(vol) * Math.min(1.4, dv / 9))); this.mesin.dunia.kejut(p.x, p.z, 0.5, 26, 16); } if (keras) E.percik(p, 8, 9, '#ffd9a0', { umur: 0.5 }); };
    // gedung tinggi menghantam tanah: dinding debu menyapu ke segala arah
    S.ambruk = (p, dv, vol) => { const y = tinggi(p.x, p.z), d = V(p.x, y + 0.3, p.z), r = Math.min(13, Math.cbrt(vol) * 1.1), k = 1 - Math.min(0.8, jauh(p) / 260), M = this.mesin; E.dindingDebu(d, r * 0.7, '#a8977b', { laju: 15 + r, n: 14 + r * 1.4, ukuran: 4.5 + r * 0.3, umur: 3.4, atas: 0.34 }); E.debu(d, 4 + r * 0.8, r, '#b5a283', { ukuran: 4 + r * 0.35, umur: 4.5, laju: 8, atas: 0.8 }); E.serpihan(d, 8 + r * 1.5, 12, '#9a8b74', 0.3); E.cincinTanah(d, r * 3.4, '#ffe6c4', 0.9, 0.06, 0.6); M.getar(0.35 + 0.5 * k); M.dunia.kejut(p.x, p.z, 1.3, 36, 30); if (!(this.mesin.nyata - this._tAmbruk < 0.12)) { this._tAmbruk = this.mesin.nyata; C.main('roboh', { vol: 0.5 + 0.5 * k }); C.main('runtuh', { vol: 0.4 + 0.4 * k }); } };
    S.pecah = (p, vol) => { C.main('pecah', { vol: Math.min(1, 0.25 + vol * 0.012) * (1 - Math.min(0.8, jauh(p) / 170)) }); if (vol > 5) { E.debu(p, Math.min(12, 3 + vol * 0.12), Math.cbrt(vol) * 0.6, '#c0ab88', { ukuran: 2.2 + Math.cbrt(vol) * 0.5, umur: 2.8, laju: 5, atas: 0.5 }); E.serpihan(p, Math.min(26, 5 + vol * 0.3), 7, '#a99a82', 0.2); } };
  }
  tambahSkor(n, di) { const k = 1 + Math.min(2, Math.max(0, this.kombo - 1) * 0.25); n = Math.round(n * k); this.skor += n; if (di) this.apungkan('+' + n, di); }
  _runtuh(b) {
    if (b.lindungi) { this.apungkan('Dilindungi!', b.pusat, 'salah'); return this.selesai(false, `${b.nama} yang dilindungi ikut hancur`); }
    this.kombo++; this.tKombo = 5; this.runtuhan = (this.runtuhan || 0) + 1; this.tambahSkor(500, b.pusat); if (b.sebab) { const n = b.sebab.n = (b.sebab.n || 0) + 1; this.serentak = Math.max(this.serentak || 0, n); if (n > 1) { this.petunjuk(`Serentak ${n} bangunan!`, 2); this.skor += 250 * n; } }
    if (this.permainanMode === 'bebas') this.antreTumbuh.push({ b, t: 8 });
  }
  apungkan(teks, p, kelas = '') { const e = document.createElement('b'); e.textContent = teks; e.className = kelas; $('apung').append(e); this.apung.push({ e, p: p.clone(), t: 0 }); if (this.apung.length > 10) this.apung.shift().e.remove(); }
  // j = jurus: serunya ditulis besar dengan huruf Jepang, cara bacanya di bawah
  spanduk(j, sub, warna) { const s = $('spanduk'); s.classList.remove('main'); s.style.setProperty('--w', warna); s.children[0].textContent = j.kanji; s.style.setProperty('--n', j.kanji.length); s.children[1].textContent = sub || ''; void s.offsetWidth; s.classList.add('main'); }
  petunjuk(t, lama = 3) { const p = $('petunjuk'); p.textContent = t; p.classList.add('ada'); this._tP = lama; }
  bilah(isi) { const b = $('bilah'); if (this._bilah !== isi.join('')) { this._bilah = isi.join(''); b.innerHTML = this._bilah; } }

  // ------------------------------------------------------------------ mode
  _reset() { this.pemain.kosongkan(); this.kendali.bersih(); this.mesin.kota.kosongkan(); this.mesin.efek.bersih(); this.mesin.dunia.bersihkan(); this.gerak?.awal(); this.skor = 0; this.kombo = 0; this.tKombo = 0; this.potongan = 0; this.runtuhan = 0; this.serentak = 0; this.antreTumbuh = []; this.waktu = 0; for (const a of this.apung) a.e.remove(); this.apung = []; this.tujuan('', ''); $('waktu').textContent = ''; this.mesin.sudutMau.yaw = 0; this.arahK = this.vK = this.arahP = 0; this.seret = null; this.putarTombol = 0; this.bantu = null; this.tSepi = 0; }
  _bangun(list) { for (const d of list) { const [jenis, x, z, o = {}] = d; this.mesin.kota.tambah({ jenis, x, z, rot: o.rot ?? -Math.atan2(x, -z + 2) * 0.75 + (o.putar || 0), ...o }); } this.suara.main('muncul'); }
  _tataMenu() { this.mesin.kota.kosongkan(); this.mesin.dunia.bersihkan(); this.mesin.efek.bersih(); for (const [jenis, x, z] of this.game.tataMenu) this.mesin.kota.tambah({ jenis, x, z, rot: -Math.atan2(x, -z + 2) * 0.75, tumbuh: false }); }
  mulaiBebas() { this._reset(); this.permainanMode = 'bebas'; this.babak = null; this.noTata = ((this.noTata ?? -1) + 1) % this.game.tataBebas.length; this._bangun(this.game.tataBebas[this.noTata]); this.kendali.mulai(null); this.tujuan('Mode bebas', SENTUH ? 'Jeda, lalu Ulangi, untuk tata letak lain' : 'Tekan R untuk tata letak lain'); this.ke('main'); this.suara.tegang = 0.35; this.petunjuk(this.pemain.sumber === 'kamera' ? this.game.ajakanKamera : SENTUH ? this.game.ajakanSentuh : this.game.ajakanTikus, 7); }
  mulaiBabak(i) {
    this._reset(); this.permainanMode = 'tantangan'; this.noBabak = i; const L = this.babak = this.game.level[i]; this.mesin.kota.kosongkan(); this._bangun(L.bangunan); this.kendali.mulai(L.jurus || null); this.sisa = L.waktu || 0; this.langkahLatih = 0; this.tLatih = 0; this._latihTeks = null; this.awalHitung = L.latihan ? 0 : 3.6; this.tujuan(L.nama, L.tujuan); this.ke('main'); this.suara.tegang = L.latihan ? 0.1 : 0.45; this.kunciMain = this.awalHitung > 0; if (!L.latihan) { $('hitung').querySelector('p').textContent = L.tujuan; $('hitung').classList.add('buka'); } else $('hitung').classList.remove('buka'); this._detikLalu = -1;
  }
  tujuan(a, b) { $('tujuan').textContent = a; $('subtujuan').textContent = b; }
  selesai(menang, sebab = '') {
    if (this._akhir) return; this._akhir = { t: menang ? 2.2 : 1.6, menang, sebab }; if (menang) { this.mesin.lambat(0.35, 1.1); this.suara.main('menang'); } else this.suara.main('kalah');
  }
  _hasil(menang, sebab) {
    const L = this.babak, i = this.noBabak; let b = 0; if (menang) { const r = L.waktu ? this.sisa / L.waktu : 1; b = L.latihan ? 3 : r > 0.5 ? 3 : r > 0.25 ? 2 : 1; const bonus = Math.round((this.sisa || 0) * 25); this.skor += bonus; this.simpan.bintang[i] = Math.max(this.simpan.bintang[i] || 0, b); } this.simpan.rekor = Math.max(this.simpan.rekor || 0, this.skor); this.catat(); this.hasilMenang = menang;
    $('h-judul').textContent = menang ? (L.latihan ? 'Latihan selesai' : 'Babak selesai') : 'Belum berhasil'; $('h-bintang').innerHTML = [0, 1, 2].map(k => `<svg viewBox="0 0 24 24" class="ik isi ${k < b ? 'dapat' : ''}" style="animation-delay:${0.25 + k * 0.28}s">${IKON.bintang}</svg>`).join(''); for (let k = 0; k < b; k++) setTimeout(() => this.keadaan === 'hasil' && this.suara.main('bintang', { i: k }), 330 + k * 280);
    const baris = [...(sebab ? [['Sebab', sebab]] : []), ['Skor', this.skor.toLocaleString('id-ID')], ...(L.waktu ? [['Sisa waktu', Math.max(0, Math.ceil(this.sisa)) + ' detik']] : []), ['Bangunan runtuh', this.runtuhan], ['Rekor', this.simpan.rekor.toLocaleString('id-ID')]]; $('h-rinci').innerHTML = baris.map(([a, c]) => `<div><dt>${aman(a)}</dt><dd>${aman(c)}</dd></div>`).join(''); $('h-lanjut').textContent = menang ? (this._berikut(i) !== undefined ? 'Babak berikutnya' : 'Ke menu') : 'Coba lagi'; $('h-ulang').hidden = !menang; $('h-menu').hidden = $('h-lanjut').textContent === 'Ke menu'; this.ke('hasil');
  }

  // ------------------------------------------------------------------ tiap frame
  _langkah(dt, dtN) {
    const P = this.pemain, M = this.mesin; if (P.sumber === 'kamera' && this.video?.srcObject) { const v = this.video; if (v.currentTime !== this._vt) { this._vt = v.currentTime; const n = performance.now(); try { this.pelacak.deteksi(v, n); } catch (e) { console.warn(e); } this._pratinjau(); } P.dariKamera(this.pelacak.tangan, dtN); } else if (P.sumber === 'uji') P.dariKamera(this.pelacak.tangan, dtN); else P.dariTikus(dtN);
    const main = this.keadaan === 'main'; if (main) this._aturan(dt, dtN); this.kendali.boleh = main && !this.kunciMain && !this._akhir; if (main) this.kendali.langkah(dt, dtN); else this.kendali.demo?.(dt, dtN, this.keadaan); P.langkah(dt, dtN);
    this._putarKamera(dtN, main); this._gambarUI(dtN, main);
  }
  // Dengan telapak kamera (game.geser), pandangan memutar persis sebanyak telapaknya bergeser, ke samping maupun ke atas dan ke bawah, lalu terus berputar selama telapaknya ditahan di tepi gambar.
  // Tanpa itu: di tengah layar bidikan bebas dan pandangan tenang; bidikan yang didorong ke tepi kiri atau kanan memutar pandangan. Tangan yang sedang naik, turun, atau hilang tidak pernah memutar.
  _putarKamera(dt, main) {
    const P = this.pemain, M = this.mesin, K = P.tikus, h = this.kendali.utama?.() || P.tangan.kanan, S = M.sudutMau; if (!main) { this.arahK = this.vK = this.arahP = 0; S.yaw = -Math.sin(M.nyata * 0.13) * 0.083; S.pitch = -0.045; this._tepi(0); return; }
    const bx = h.bidik.x, by = h.bidik.y, tikus = P.sumber === 'tikus', q = P.putaran, geser = menyeret(P.tangan.kanan) || menyeret(P.tangan.kiri), angguk = () => (by - 0.45) * 0.30 * (P.geser && !tikus ? this.ikutB ?? 1 : 1); let v = 0; if (geser && !this.menggeser && menyeret(h)) { this.arahK -= (bx - 0.5) * 0.14 * (this.ikutB ?? 1); this.arahP = (this.arahP || 0) - angguk(); h.bidik.x = 0.5; h.bidik.y = 0.45; this.ikutB = 0; } this.menggeser = geser; M.wSudut = geser || q.x || q.y ? q.laju : 0;   // letak bidikan terakhir dibawa ke arah pandang, jadi pandangan tidak tersentak saat mulai menggeser
    if (q.x || q.y) { this.arahK = jepit((this.arahK || 0) - q.x, -this.batasPutar, this.batasPutar); this.arahP = jepit((this.arahP || 0) - q.y, M.batasPitch[0], M.batasPitch[1]); q.x = q.y = 0; }
    const arahP0 = this.arahP; if (tikus) { const mati = K.sentuh ? 0.36 : 0.25, u = jepit((Math.abs(bx - 0.5) - mati) / (0.46 - mati), 0, 1); if (!this.seret && !K.diam && (!K.sentuh || K.turun)) v = -Math.sign(bx - 0.5) * Math.pow(u, 1.3) * 1.9; if (this.kunciHal && h.segel && u < 0.8) v *= h.segel === 'telapak' || h.segel === 'telepon' ? 0.3 : 0;
      if (this.gerak && !this.seret && !K.diam && !K.sentuh && !K.diBilah) { const a = jepit((0.10 - by) / 0.07, 0, 1), b = jepit((by - 0.89) / 0.05, 0, 1); this.arahP = jepit((this.arahP || 0) + (a - b) * 0.95 * dt, ...M.batasPitch); } }   // sasaran yang terkunci tidak boleh lari selagi jurus diisi
    else if (P.geser) { for (const t of [P.tangan.kanan, P.tangan.kiri]) { const S = t.seret; if (S?.tepi) v -= S.tepi * Math.pow(S.dalam, 0.8) * this._lajuPutar(-S.tepi, t, dt) * jepit((t.tTepi - 0.05) / 0.20, 0, 1); } }
    else for (const t of [P.tangan.kanan, P.tangan.kiri]) {   // telapak mana pun boleh mendorong; dua telapak yang membuka ke arah berlawanan saling meniadakan. Tangan yang membentuk segel tidak pernah memutar
      const dorong = t.hilang < 0.12 && t.dorongK && t.segel !== 'mekar'; t.tTepi = dorong ? Math.min(9, (t.tTepi || 0) + dt) : Math.max(0, Math.min(0.13, t.tTepi || 0) - dt); if (!dorong) { if (t.tTepi && t.lihat && t.lebihK) continue; t.ujungT = 0; t.tarik = false; continue; }
      // tangan lebih lambat berhenti daripada tetikus: mulai pelan, makin cepat kalau didorong lama, dan berhenti begitu tangan mulai ditarik kembali
      const j = Math.abs(t.jk); if (t.tarik) { t.ujungT = Math.min(t.ujungT, j); if (j > t.ujungT + TARIK) { t.tarik = false; t.ujungT = j; } } else { t.ujungT = Math.max(t.ujungT || 0, j); if (j < t.ujungT - TARIK) t.tarik = true; }
      if (!t.tarik) v -= t.dorongK * Math.pow(jepit(t.lebihK / 0.20, 0, 1), 0.8) * this._lajuPutar(-t.dorongK, t, dt) * jepit((t.tTepi - 0.03) / 0.10, 0, 1);
    }
    if (tikus && this.kendali.diamPandang) { v = 0; this.arahP = arahP0; } if (this.putarTombol) v = -this.putarTombol * 1.6; v = this._bantuToleh(dt, v);   // selagi garis digambar dengan tetikus, tepi layar tidak memutar pandangan
    this.vK = (this.vK || 0) + (v - (this.vK || 0)) * (1 - Math.exp(-dt * (!v || (!tikus && Math.abs(v) < Math.abs(this.vK)) ? 13 : 6.5))); this.arahK = jepit((this.arahK || 0) + this.vK * dt, -this.batasPutar, this.batasPutar);
    const ikut = tikus || segelBentuk(h.segel) ? 1 : 0; this.ikutB = (this.ikutB ?? 1) + (ikut - (this.ikutB ?? 1)) * (1 - Math.exp(-dt * 5)); S.yaw = this.arahK - (h.bidik.x - 0.5) * 0.14 * this.ikutB; S.pitch = -0.045 + (this.arahP || 0) - (h.bidik.y - 0.45) * 0.30 * (P.geser && !tikus ? this.ikutB : 1) + (this.gerak?.miring || 0) + (this.kendali.dongak || 0); this._tepi(Math.abs(this.arahK) >= this.batasPutar ? 0 : this.vK / 1.9);
  }
  // layar sudah kosong dari sasaran dan efek jurus sudah selesai: pandangan pelan-pelan menoleh ke bangunan terdekat. Berhenti begitu pemain menggeser sendiri atau mulai mengisi jurus
  _bantuToleh(dt, v) {
    const M = this.mesin, J = this.kendali, T = Object.values(this.pemain.tangan); if (v || this.seret || this.menggeser || this.gerak?.bergerak) { this.tSepi = this.menggeser ? -4 : -1.5; this.bantu = null; if (this.pemain.geser) J.baruLepas = false; return v; } if (this.pemain.geser && !J.baruLepas) { this.tSepi = 0; this.bantu = null; return 0; }   // dengan gestur kamera: hanya sesudah sebuah jurus, tidak pernah melawan pilihan pemain
    if (this.kunciMain || this._akhir || J.aktif.length || J.wil || J.siap || T.some(h => h.isi > 0.05 || segelBentuk(h.segel))) { this.tSepi = 0; this.bantu = null; return 0; }
    const lipat = a => this.gerak ? Math.atan2(Math.sin(a), Math.cos(a)) : a, arah = b => lipat(-Math.atan2(b.pos.x - M.pihak.x, M.pihak.z - b.pos.z) - (this.arahK || 0)), L = M.kota.bangunan.filter(b => !b.runtuh && !b.mati && !b.lindungi && Math.abs(arah(b) + (this.arahK || 0)) < this.batasPutar); if (!L.length) { this.bantu = null; return 0; }
    if (!this.bantu || !L.includes(this.bantu)) { this.bantu = null; const tampak = L.some(b => { const q = M.layar(b.pusat); return q.depan && q.x > 0.06 && q.x < 0.94; }); this.tSepi = tampak ? 0 : (this.tSepi || 0) + dt; if (this.tSepi < 1.2) return 0; this.bantu = L.sort((a, b) => Math.abs(arah(a)) - Math.abs(arah(b)))[0]; }
    const d = arah(this.bantu); if (Math.abs(d) < 0.06) { this.bantu = null; this.tSepi = 0; return 0; } return jepit(d * 2.2, -0.75, 0.75);
  }
  // laju menoleh dengan tangan (radian per detik). Saat bangunan yang masih berdiri lewat di tengah pandangan, laju turun supaya mudah berhenti di sana
  _lajuPutar(arah, t, dt) {
    const M = this.mesin, y = M.sudut.yaw; let dekat = 9; for (const b of M.kota.bangunan) if (!b.runtuh && !b.mati) { const d = (-Math.atan2(b.pos.x - M.pihak.x, M.pihak.z - b.pos.z) - y) * arah; if (d > -0.05 && d < dekat) dekat = d; }
    const singgah = jepit(1.35 - dekat / (0.16 + 0.13 * Math.abs(this.vK || 0)), 0, 1); t.tLaju = t.tTepi <= dt * 1.5 ? 0 : Math.max(0, (t.tLaju || 0) + dt * (1 - 3 * singgah)); const v = 1.00 + 0.90 * jepit((t.tLaju - 0.5) / 1.1, 0, 1); return v + (0.5 - v) * singgah;
  }
  _tepi(v) { const [a, b] = $('tepi').children, x = Math.round(jepit(v, 0, 1) * 20) / 20, y = Math.round(jepit(-v, 0, 1) * 20) / 20; if (this._tx !== x) { this._tx = x; a.style.opacity = x; } if (this._ty !== y) { this._ty = y; b.style.opacity = y; } }
  _aturan(dt, dtN) {
    const L = this.babak, S = $('hitung'); this.tKombo -= dt; if (this.tKombo <= 0) this.kombo = 0;
    if (this._akhir) { this._akhir.t -= dtN; if (this._akhir.t <= 0) { const a = this._akhir; this._akhir = null; this._hasil(a.menang, a.sebab); } return; }
    if (this.permainanMode === 'bebas') { for (const a of [...this.antreTumbuh]) { a.t -= dt; if (a.t <= 0) { this.antreTumbuh.splice(this.antreTumbuh.indexOf(a), 1); const b = a.b, J = this.game.jenisBebas; if (!b.mati) this.mesin.kota.buang(b); this.mesin.kota.tambah({ jenis: b.melayang ? 'pulau' : this.game.tataTetap?.includes(this.noTata) ? b.jenis : J[Math.floor(Math.random() * J.length)], x: b.x, z: b.z, rot: b.rot, skala: this.game.tataTetap?.includes(this.noTata) ? b.skala : 1 }); this.suara.main('muncul'); } } return; }
    if (!L) return; if (this.awalHitung > 0) { const k = Math.ceil(this.awalHitung - 0.6); this.awalHitung -= dtN; const n = Math.ceil(this.awalHitung - 0.6); if (n !== k || this._detikLalu < 0) { this._detikLalu = n; S.querySelector('span').textContent = n > 0 ? n : 'Mulai'; this.suara.main(n > 0 ? 'hitung' : 'mulai'); } if (this.awalHitung <= 0.6) this.kunciMain = false; if (this.awalHitung <= 0) S.classList.remove('buka'); return; }
    if (L.latihan) { this.tLatih += dtN; const l = L.latihan[this.langkahLatih]; if (!l) return this.selesai(true); const teks = P => SENTUH && P.layar ? P.layar : this.pemain.sumber === 'kamera' ? P.kamera : sentuhkan(P); if (this._latihTeks !== teks(l)) { this._latihTeks = teks(l); this.tujuan(`Latihan ${this.langkahLatih + 1} dari ${L.latihan.length}`, teks(l)); } if (l.cek(this)) { this.langkahLatih++; this.tLatih = 0; this.suara.main('bintang', { i: this.langkahLatih % 4 }); this.petunjuk('Bagus!', 1.4); for (const b of [...this.mesin.kota.bangunan]) if (b.runtuh) { this.mesin.kota.buang(b); this.mesin.kota.tambah({ jenis: b.jenis, x: b.x, z: b.z, rot: b.rot }); } this.kendali.lupaLatih?.(); } return; }
    this.sisa -= dt; const d = Math.ceil(this.sisa); if (d <= 10 && d !== this._detikLalu && d > 0) { this._detikLalu = d; this.suara.main('waktu'); } this.suara.tegang = 0.45 + (this.sisa < 20 ? 0.45 : 0) + Math.min(0.3, this.kombo * 0.1);
    const s = L.syarat(this); this.tujuan(L.nama, s.teks); if (s.beres) this.selesai(true); else if (this.sisa <= 0) { this.sisa = 0; this.selesai(false, 'Waktu habis'); }
  }
  _gambarUI(dtN, main) {
    const W = innerWidth, H = innerHeight, P = this.pemain; $('skor').textContent = this.skor.toLocaleString('id-ID'); $('kombo').textContent = this.kombo > 1 ? `kombo ${this.kombo}` : ''; const w = $('waktu'); if (main && this.babak?.waktu) { const s = Math.max(0, Math.ceil(this.sisa)); w.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; w.classList.toggle('genting', s <= 10); } else w.textContent = ''; if (this.gerak) { const n = main && this.gerak.atasTanah > 4 ? Math.round(this.gerak.atasTanah) : 0; if (n !== this._tT2) { this._tT2 = n; $('ketinggian').textContent = n ? `${n} m di atas tanah` : ''; } }
    for (const s of ['kanan', 'kiri']) { const h = P.tangan[s], e = this.$b[s], t = main && this.kendali.tampilBidik(h); e.classList.toggle('ada', !!t); if (t) { e.style.transform = `translate(${h.bidik.x * W}px,${h.bidik.y * H}px)`; e.style.color = '#' + h.warna.getHexString(); e.querySelector('.isi').style.strokeDashoffset = 100 - h.isi * 100; e.classList.toggle('penuh', h.isi >= 0.995); e.classList.toggle('kurang', P.sumber !== 'tikus' && h.isi < P.batasIsi); const S = h.seret, sr = menyeret(h), l = P.sumber !== 'tikus' && (P.geser ? !!S && !sr : !segelBentuk(h.segel)) && h.isi < 0.05; e.classList.toggle('geser', sr); if (sr) for (const [n, k] of [['kiri', S.tepi < 0 ? 1 : -S.vx], ['kanan', S.tepi > 0 ? 1 : S.vx], ['atas', -S.vy], ['bawah', S.vy]]) e.classList.toggle('geser-' + n, k > 0.12); e.classList.toggle('lihat', l); e.classList.toggle('ke-kiri', l && h.dorongK < 0); e.classList.toggle('ke-kanan', l && h.dorongK > 0); } }
    const K = $('kunci'), b = main ? this.kunciHal : null; if (b && !b.runtuh && !b.mati) { const M = this.mesin; let x0 = 1, x1 = 0, y0 = 1, y1 = 0; const j = b.jari * 0.85, t = b.tinggi; for (const [x, y] of [[-j, 0], [j, 0], [-j, t], [j, t]]) { _p.set(b.pos.x + x * Math.cos(M.sudut.yaw), b.pos.y + y - (b.melayang ? 4 : 0), b.pos.z - x * Math.sin(M.sudut.yaw)); const q = M.layar(_p); x0 = Math.min(x0, q.x); x1 = Math.max(x1, q.x); y0 = Math.min(y0, 1 - q.y); y1 = Math.max(y1, 1 - q.y); } { const tx = (x0 + x1) / 2 * W, atas = tx < (W < 760 ? W * 0.86 : W * 0.38) ? (W < 760 ? 152 : 112) : 50; y0 = Math.max(y0, Math.min(atas / H, 0.45)); y1 = Math.max(y1, y0 + 0.04); } K.classList.add('ada'); K.classList.toggle('lindung', b.lindungi); K.style.transform = `translate(${x0 * W}px,${y0 * H}px)`; K.style.width = (x1 - x0) * W + 'px'; K.style.height = (y1 - y0) * H + 'px'; const n = b.lindungi ? b.nama + ' (lindungi!)' : b.nama; if (this._nk !== n) { this._nk = n; K.querySelector('b').textContent = n; } K.querySelector('em').style.width = jepit((b.berdiri / b.awal - 0.4) / 0.6, 0, 1) * 100 + '%'; } else K.classList.remove('ada');
    for (const a of [...this.apung]) { a.t += dtN; const q = this.mesin.layar(_p.copy(a.p).setY(a.p.y + a.t * 5)); if (a.t > 1.5 || !q.depan) { a.e.remove(); this.apung.splice(this.apung.indexOf(a), 1); continue; } a.e.style.transform = `translate(${q.x * W}px,${(1 - q.y) * H}px) translate(-50%,-50%) scale(${1 + 0.5 * Math.max(0, 0.18 - a.t) / 0.18})`; a.e.style.opacity = Math.min(1, (1.5 - a.t) * 2.5); } if (this._tP > 0) { this._tP -= dtN; if (this._tP <= 0) $('petunjuk').classList.remove('ada'); }
    if (P.sumber === 'kamera' && main) { const a = P.tangan.kanan.ada || P.tangan.kiri.ada; this._tT = a ? 0 : (this._tT || 0) + dtN; if (this._tT > 2.5) { this.petunjuk('Tangan belum terlihat. Angkat satu tangan ke arah kamera.', 1); } }
  }

  // ------------------------------------------------------------------ alat uji
  uji() { return { simulasi: (d, f, hz) => this.mesin.simulasi(d, f, hz), gambar: () => this.mesin.gambar() }; }
}
const tombolGerak = ([g, nama, d]) => `<button data-g="${g}" aria-label="${nama}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg></button>`;
const _p = new THREE.Vector3(), BATAS_PUTAR = 1.75, TARIK = 0.07, PUTAR = { a: -1, arrowleft: -1, d: 1, arrowright: 1 };   // radian ke tiap sisi; tombol untuk menoleh
export { V, jepit, halus, tinggi, tinggiAsli, THREE, gambarTangan, NAMA_BANGUNAN, aman };
