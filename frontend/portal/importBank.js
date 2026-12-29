// Hanya kirim soal dan diagram yang dirujuk. Nama file lokal tidak menjadi URL publik.
function readImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(new Error("Diagram tidak terbaca"));
    reader.readAsDataURL(file);
  });
}
export async function uploadBank(files, api, progress) {
  const sources = files.filter((f) =>
    /^[^/]+\.json$/i.test(f.webkitRelativePath.split("/").slice(1).join("/")),
  );
  if (sources.length !== 1 || sources[0].size > 950000)
    throw new Error(
      "Pilih folder dengan satu berkas JSON dan subfolder images bila diperlukan.",
    );
  const source = sources[0];
  const subject = source.name.slice(0, -5).toUpperCase();
  const questions = JSON.parse(await source.text());
  if (!Array.isArray(questions) || !questions.length || questions.length > 500)
    throw new Error("Pilih bank berisi 1–500 soal.");
  const images = new Map();
  for (const q of questions) {
    q.subject ||= subject;
    if (q.id != null) q.id = String(q.id);
    if (subject !== "CCNA" && q.id)
      q.id = subject.replace(/[^A-Z0-9_-]/g, "_") + "-" + q.id;
    for (const name of q.images || []) {
      const file = files.find(
        (f) =>
          f.webkitRelativePath ===
          source.webkitRelativePath.replace(/[^/]+$/, "images/" + name),
      );
      if (!file || file.size > 740000 || !name.endsWith(".png"))
        throw new Error("Periksa diagram " + name);
      images.set(name, file);
    }
  }
  const digests = new Map();
  for (const [name, file] of images) {
    progress(
      "Mengimpor diagram " + (digests.size + 1) + " dari " + images.size,
    );
    digests.set(name, await api("image", await readImage(file)));
  }
  for (const q of questions)
    q.images = (q.images || []).map((name) => digests.get(name));
  return api("import", questions);
}
