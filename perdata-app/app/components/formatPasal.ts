/**
 * Merapikan teks pasal hasil ekstraksi PDF untuk ditampilkan.
 *
 * Teks korpus masih membawa pindah baris dari tata letak PDF (setiap ujung baris cetak),
 * sehingga kalimat terpotong dan nomor butir ("1.", "a.", "(1)") berdiri di baris sendiri.
 * Fungsi ini hanya mengubah tampilan: data korpus dan hash SHA-256 tidak disentuh.
 *
 * Aturan:
 * - Baris lanjutan digabung dengan spasi.
 * - Baris yang diakhiri tanda hubung digabung tanpa spasi ("Perundang-" + "undangan").
 * - Penanda butir/ayat memulai baris baru, dan penanda yang berdiri sendiri digabung
 *   dengan teks sesudahnya ("1." + "tanah pekarangan…" -> "1. tanah pekarangan…").
 */
const ITEM_MARKER = /^(\(?\d{1,2}[.)]|\(\d{1,2}\)|\(?[a-z][.)]|\([a-z]\))(\s|$)/;
const BARE_MARKER = /^(\(?\d{1,2}[.)]|\(\d{1,2}\)|\(?[a-z][.)]|\([a-z]\))$/;

export function formatPasalLines(content: string): string[] {
  const rawLines = (content || '')
    .replace(/\r/g, '')
    .split('\n')
    .map((l) => l.replace(/\s+/g, ' ').trim())
    .filter((l) => l.length > 0);

  const out: string[] = [];
  let pendingMarker: string | null = null;

  for (const line of rawLines) {
    if (BARE_MARKER.test(line)) {
      // Penanda butir tanpa teks: tunggu baris berikutnya
      if (pendingMarker) out.push(pendingMarker);
      pendingMarker = line;
      continue;
    }
    if (pendingMarker) {
      out.push(`${pendingMarker} ${line}`);
      pendingMarker = null;
      continue;
    }
    if (out.length === 0 || ITEM_MARKER.test(line)) {
      out.push(line);
      continue;
    }
    const prev = out[out.length - 1];
    out[out.length - 1] = /[A-Za-z]-$/.test(prev) ? `${prev}${line}` : `${prev} ${line}`;
  }
  if (pendingMarker) out.push(pendingMarker);
  return out;
}

export function formatPasalText(content: string): string {
  return formatPasalLines(content).join('\n');
}
