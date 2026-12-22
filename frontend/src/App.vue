<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import Network from "./Network.vue";
const h = ref<any>(null),
  page = ref("Beranda"),
  modal = ref(""),
  form = ref<any>({}),
  run = ref<any>(),
  error = ref(""),
  notice = ref(""),
  search = ref(""),
  filter = ref(""),
  index = ref(0),
  picked = ref(-1),
  busy = ref(false),
  status = ref(""),
  left = ref(0);
const copy = (x: any) => JSON.parse(JSON.stringify(x));
const menu = computed(() =>
  h.value?.admin
    ? ["Beranda", "Ujian", "Bank soal", "Peserta", "Hasil"]
    : ["Beranda", "Ujian", "Hasil"],
);
const rows = computed(
  () =>
    h.value?.bank?.filter(
      (q: any) =>
        (!filter.value ||
          q.kind === filter.value ||
          (!q.active && filter.value === "off")) &&
        (q.id + " " + q.prompt)
          .toLowerCase()
          .includes(search.value.toLowerCase()),
    ) || [],
);
const kinds: Record<string, string> = {
  choice: "Pilihan ganda",
  match: "Drag & drop",
  essay: "Esai",
};
const current = computed(() => run.value?.questions[index.value]);
const answered = (q: any) => {
  const a = run.value.answers[q.id];
  return q.kind === "essay"
    ? a?.trim()
    : q.kind === "match"
      ? a?.filter((x: number) => x >= 0).length === q.needed
      : a?.length === q.needed;
};
const done = computed(() => run.value.questions.filter(answered).length);
const attempts = (e: any) => h.value.runs.filter((r: any) => r.exam === e.id);
const assigned = (name: string, exam: number) =>
  h.value.assignments.some((a: any) => a.name === name && a.exam === exam);
const result = (r: any) =>
  !r.finished
    ? "Berlangsung"
    : r.pending
      ? "Perlu dinilai"
      : r.score >= r.config.passing
        ? "Lulus"
        : "Belum lulus";
const time = computed(() =>
  [
    Math.floor(left.value / 3600),
    Math.floor(left.value / 60) % 60,
    left.value % 60,
  ]
    .map((n) => String(n).padStart(2, "0"))
    .join(":"),
);
async function api(action: string, d: any = {}) {
  const res = await fetch("/api/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Exam": "1" },
    body: JSON.stringify(d),
  });
  if (!res.ok) {
    if (res.status === 401) {
      h.value = null;
      run.value = null;
      modal.value = "";
    }
    throw Error((await res.json()).detail || "Gagal memproses");
  }
  return res.json();
}
function reset() {
  search.value = filter.value = error.value = notice.value = modal.value = "";
  form.value = {};
  picked.value = -1;
  index.value = 0;
}
async function home(p = "Beranda") {
  h.value = await api("home");
  run.value = null;
  reset();
  page.value = p;
}
onMounted(() =>
  home().catch((e) => {
    if (!e.message.includes("masuk kembali")) error.value = e.message;
  }),
);
function open(m: string, data: any = {}) {
  reset();
  modal.value = m;
  form.value = copy(data);
}
function question(q?: any) {
  open(
    "question",
    q || {
      kind: "choice",
      active: true,
      prompt: "",
      items: ["", "", "", ""],
      key: [],
      groups: ["", ""],
    },
  );
}
function exam(e?: any) {
  open(
    "exam",
    e || {
      title: "",
      minutes: 60,
      passing: 75,
      count: 30,
      tries: 1,
      shuffle: true,
      review: true,
      ids: [],
    },
  );
}
function toggle(arr: any[], i: any) {
  arr.includes(i) ? arr.splice(arr.indexOf(i), 1) : arr.push(i);
}
function bulk(add: boolean) {
  const ids = rows.value.filter((q: any) => q.active).map((q: any) => q.id);
  form.value.ids = add
    ? [...new Set([...form.value.ids, ...ids])]
    : form.value.ids.filter((id: string) => !ids.includes(id));
}
let offset = 0,
  timer = 0,
  queue = Promise.resolve();
async function act(action: string, data = form.value) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    if (["start", "run", "submit", "grade"].includes(action)) {
      await queue;
      const r = await api(action, data);
      offset =
        (await (await fetch("/api/time/now", { cache: "no-store" })).json()) -
        Date.now() / 1000;
      reset();
      run.value = r;
      status.value = "Tersimpan";
      tick();
    } else {
      await api(action, data);
      if (action === "logout") {
        h.value = null;
        reset();
        return;
      }
      await home(action === "login" ? "Beranda" : page.value);
      if (action !== "login") notice.value = "Perubahan tersimpan";
    }
  } catch (e: any) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
function payload() {
  const { id, answers, marks } = run.value;
  return copy({ id, answers, marks });
}
function save() {
  status.value = "Menyimpan…";
  clearTimeout(timer);
  timer = window.setTimeout(() => {
    const d = payload();
    queue = queue
      .then(async () => {
        const res = await api("save", d);
        if (res !== true) {
          run.value = res;
          reset();
        }
        status.value = "Tersimpan";
      })
      .catch(() => {
        status.value = "Gagal menyimpan. Coba lagi";
      });
  }, 250);
}
function submit() {
  clearTimeout(timer);
  act("submit", payload());
}
function tick() {
  if (!run.value || run.value.finished) return;
  left.value = Math.max(
    0,
    Math.ceil(run.value.deadline - Date.now() / 1000 - offset),
  );
  if (!left.value && !busy.value) submit();
}
setInterval(tick, 1000);
function choose(i: number) {
  const q = current.value,
    a = run.value.answers;
  if (q.needed === 1) a[q.id] = [i];
  else {
    const values = (a[q.id] ??= []);
    if (values.length >= q.needed && !values.includes(i)) {
      error.value = "Pilih maksimal " + q.needed + " jawaban";
      return;
    }
    error.value = "";
    toggle(values, i);
  }
  save();
}
function drop(g: number) {
  const q = current.value;
  if (picked.value < 0 || run.value.finished) return;
  const a = (run.value.answers[q.id] ??= q.items.map(() => -1));
  a[picked.value] = g;
  picked.value = -1;
  save();
}
function move(i: number) {
  error.value = "";
  index.value = i;
  picked.value = -1;
  window.scrollTo(0, 0);
}
function label(q: any, i: number) {
  return q.kind === "match"
    ? q.groups[i] || "Tidak dipakai"
    : String.fromCharCode(65 + i);
}
</script>
<template>
  <div v-if="error" class="error" role="alert" @click="error = ''">
    {{ error }} ×
  </div>
  <main v-if="!h" class="login">
    <section class="intro">
      <strong class="brand"><i>✓</i> Ruang Uji</strong>
      <div>
        <Network />
        <h1>Latihan terarah.<br /><em>Siap menghadapi ujian.</em></h1>
        <p>
          Kerjakan simulasi, tinjau jawaban, dan pantau perkembanganmu di satu
          tempat.
        </p>
      </div>
      <small>RUANG UJI　 /　 PLATFORM LATIHAN</small>
    </section>
    <form @submit.prevent="act('login')">
      <small>PORTAL UJIAN</small>
      <h1>Selamat datang</h1>
      <p>Masuk dengan akun admin atau peserta.</p>
      <label
        >Nama pengguna<input
          required
          autocomplete="username"
          placeholder="Masukkan nama pengguna"
          v-model="form.name" /></label
      ><label
        >Kata sandi<input
          type="password"
          required
          autocomplete="current-password"
          placeholder="Masukkan kata sandi"
          v-model="form.password" /></label
      ><button :disabled="busy">Masuk　 →</button>
    </form>
  </main>
  <template v-else-if="!run">
    <header>
      <strong class="brand"><i>✓</i> Ruang Uji</strong>
      <nav>
        <button v-for="m in menu" :class="{ on: m === page }" @click="home(m)">
          {{ m }}
        </button>
      </nav>
      <button @click="open('password')" title="Ubah kata sandi">
        ◎ {{ h.name }}</button
      ><button @click="act('logout')">Keluar</button>
    </header>
    <main class="wrap">
      <div class="row">
        <div>
          <small>{{ h.admin ? "ADMINISTRATOR" : "PESERTA" }}</small>
          <h1>{{ page === "Beranda" ? "Halo, " + h.name : page }}</h1>
        </div>
        <button v-if="h.admin && page === 'Ujian'" @click="exam()">
          ＋ Buat ujian
        </button>
        <button v-if="page === 'Peserta'" @click="open('user')">
          ＋ Tambah peserta
        </button>
        <button v-if="page === 'Bank soal'" @click="question()">
          ＋ Buat soal
        </button>
      </div>
      <p v-if="notice" class="success">{{ notice }}</p>
      <template v-if="page === 'Beranda'">
        <section class="hero">
          <div>
            <small>{{ h.admin ? "PENGELOLAAN UJIAN" : "RUANG LATIHAN" }}</small>
            <h2>{{ h.admin ? "Atur sesi ujian" : "Ujian untukmu" }}</h2>
            <p>
              {{
                h.admin
                  ? "Pilih soal, atur durasi, lalu tugaskan ujian ke peserta."
                  : "Pilih ujian yang ditugaskan dan lanjutkan progresmu."
              }}
            </p>
            <button @click="home(h.admin ? 'Peserta' : 'Ujian')">
              {{ h.admin ? "Kelola peserta" : "Lihat ujian" }}　→
            </button>
          </div>
          <Network />
        </section>
        <div class="grid">
          <button
            class="card"
            v-for="[m, n] in [
              ['Ujian', h.exams.length],
              h.admin
                ? ['Bank soal', h.bank.length]
                : ['Hasil', h.runs.filter((r: any) => r.finished).length],
              h.admin
                ? ['Peserta', h.users.length]
                : [
                    'Berlangsung',
                    h.runs.filter((r: any) => !r.finished).length,
                  ],
            ]"
            @click="home(m === 'Berlangsung' ? 'Hasil' : String(m))"
          >
            {{ m }}
            <h2>{{ n }}</h2>
          </button>
        </div>
        <h2>Daftar ujian</h2></template
      >
      <template v-if="['Beranda', 'Ujian'].includes(page)">
        <section class="card row" v-for="e in h.exams">
          <div>
            <h3>{{ e.title }}</h3>
            <p>
              {{ e.size }} soal　·　{{ e.minutes }} menit　·　Nilai lulus
              {{ e.passing }}　·　{{ h.admin ? "" : attempts(e).length + " / "
              }}{{ e.tries }} percobaan
            </p>
          </div>
          <button v-if="h.admin" class="light" @click="exam(e)">
            Pengaturan
          </button>
          <button
            v-else-if="attempts(e)[0]?.finished === null"
            @click="act('start', { id: e.id })"
          >
            Lanjutkan
          </button>
          <button
            v-else
            :disabled="attempts(e).length >= e.tries || !e.size"
            @click="open('start', e)"
          >
            {{
              attempts(e).length >= e.tries ? "Batas tercapai" : "Mulai ujian"
            }}
          </button>
        </section>
        <p v-if="!h.exams.length">Belum ada ujian yang ditugaskan.</p></template
      >
      <template v-if="page === 'Peserta'"
        ><p>
          Centang ujian untuk memberikan akses. Mencabut akses mencegah
          percobaan baru.
        </p>
        <section v-for="n in h.users" class="card">
          <h3>{{ n }}</h3>
          <label v-for="e in h.exams"
            ><input
              type="checkbox"
              :checked="assigned(n, e.id)"
              @change="
                act('assign', { name: n, exam: e.id, on: !assigned(n, e.id) })
              "
            />{{ e.title }}</label
          >
        </section>
        <p v-if="!h.users.length">
          Tambahkan peserta pertama untuk memberikan akses ujian.
        </p></template
      >
      <template v-if="page === 'Hasil'"
        ><p v-if="!h.runs.length">Belum ada percobaan.</p>
        <section v-for="r in h.runs" class="card row">
          <div>
            <h3>{{ r.config.title }}</h3>
            <p>
              {{ r.name }}　·　#{{ r.id }}　·　{{
                new Date((r.finished || r.deadline) * 1000).toLocaleString(
                  "id-ID",
                )
              }}
            </p>
          </div>
          <b>{{ result(r) }}　{{ r.score ?? "—" }}</b
          ><button
            v-if="r.finished || !h.admin"
            @click="act('run', { id: r.id })"
          >
            {{ r.finished ? "Detail" : "Lanjutkan" }}
          </button>
        </section></template
      >
      <template v-if="page === 'Bank soal' || modal === 'exam'">
        <Teleport
          :disabled="!modal"
          to="body"
          v-if="!modal || modal === 'exam'"
        >
          <div :class="{ veil: modal }">
            <div :class="{ panel: modal }">
              <template v-if="modal === 'exam'"
                ><div class="row">
                  <h2>Pengaturan ujian</h2>
                  <button class="light" @click="reset">Tutup</button>
                </div>
                <label>Judul<input v-model="form.title" /></label>
                <div class="grid">
                  <label
                    v-for="[key, title, max] in [
                      ['minutes', 'Menit', 720],
                      ['count', 'Jumlah soal', 5000],
                      ['passing', 'Nilai lulus', 100],
                      ['tries', 'Percobaan', 100],
                    ]"
                    >{{ title
                    }}<input
                      type="number"
                      min="1"
                      :max="max"
                      v-model.number="form[key]"
                  /></label>
                </div>
                <label
                  ><input type="checkbox" v-model="form.shuffle" />Acak
                  soal</label
                ><label
                  ><input type="checkbox" v-model="form.review" />Tampilkan
                  kunci setelah selesai</label
                >
                <p>
                  {{ form.ids.length }} soal dipilih. Jumlah soal dibatasi oleh
                  soal aktif yang dipilih.
                </p></template
              >
              <div class="row">
                <input
                  placeholder="Cari nomor atau isi soal…"
                  v-model="search"
                /><select v-model="filter">
                  <option value="">Semua tipe</option>
                  <option v-for="(v, k) in kinds" :value="k">{{ v }}</option>
                  <option value="off">Nonaktif</option></select
                ><b>{{ rows.length }}</b>
              </div>
              <div v-if="modal" class="row">
                <button class="light" @click="bulk(true)">
                  Pilih hasil aktif</button
                ><button class="light" @click="bulk(false)">Lepas hasil</button>
              </div>
              <div :class="{ scroll: modal }">
                <button
                  v-for="q in rows"
                  class="item"
                  @click="modal ? toggle(form.ids, q.id) : question(q)"
                >
                  <input
                    v-if="modal"
                    type="checkbox"
                    :checked="form.ids.includes(q.id)"
                    tabindex="-1"
                  /><small
                    >{{ q.id }} · {{ kinds[q.kind] }}
                    {{ q.active ? "" : " · NONAKTIF" }}</small
                  >
                  <div>{{ q.prompt.slice(0, 140) }}</div>
                </button>
              </div>
              <button v-if="modal" @click="act('exam')">Simpan ujian</button>
            </div>
          </div></Teleport
        ></template
      >
    </main>
  </template>
  <main v-else class="wrap">
    <div class="row">
      <strong class="brand"><i>✓</i> Ruang Uji</strong
      ><b>{{ run.config.title }}</b
      ><button v-if="run.finished" @click="home('Hasil')">Kembali</button
      ><b v-else class="clock">{{ time }}</b>
    </div>
    <section v-if="run.finished" class="card row">
      <h2>{{ result(run) }}　{{ run.score ?? "—" }} / 100</h2>
      <span>{{ run.name }} · Nilai lulus {{ run.config.passing }}</span
      ><button
        v-if="h.admin && run.questions.some((q: any) => q.kind === 'essay')"
        @click="act('grade', { id: run.id, grades: run.grades })"
      >
        Simpan nilai esai
      </button>
    </section>
    <div class="exam">
      <section class="card">
        <div class="row">
          <small
            >SOAL {{ index + 1 }} / {{ run.questions.length }}　·　{{
              kinds[current.kind]
            }}</small
          ><button
            v-if="!run.finished"
            class="light"
            @click="
              toggle(run.marks, current.id);
              save();
            "
          >
            {{ run.marks.includes(current.id) ? "★ Ditandai" : "☆ Tandai" }}
          </button>
        </div>
        <img
          v-for="src in current.images"
          :src="'/images/' + src"
          alt="Diagram soal"
        />
        <article>{{ current.prompt }}</article>
        <template v-if="current.kind === 'choice'"
          ><p>Pilih {{ current.needed }} jawaban.</p>
          <button
            v-for="(item, i) in current.items as string[]"
            class="option"
            :class="{ chosen: run.answers[current.id]?.includes(i) }"
            :disabled="!!run.finished"
            @click="choose(i)"
          >
            <b>{{ label(current, i) }}</b
            >{{ item }}
          </button></template
        >
        <template v-if="current.kind === 'match'">
          <p>
            Seret atau pilih kartu lalu ketuk kelompok tujuan. Tempatkan
            {{ current.needed }} kartu.
          </p>
          <div class="matches">
            <section
              v-for="(group, g) in ['Belum dipasangkan', ...current.groups]"
              @dragover.prevent
              @drop.prevent="drop(g - 1)"
            >
              <button class="light" @click="drop(g - 1)">{{ group }}</button>
              <template v-for="(item, i) in current.items as string[]"
                ><button
                  v-if="(run.answers[current.id]?.[i] ?? -1) === g - 1"
                  :draggable="!run.finished"
                  @dragstart="picked = i"
                  @click="picked = i"
                  class="option"
                  :class="{ chosen: picked === i }"
                >
                  {{ item }}
                </button></template
              >
            </section>
          </div></template
        >
        <template v-if="current.kind === 'essay'">
          <textarea
            rows="8"
            maxlength="10000"
            :disabled="!!run.finished"
            v-model="run.answers[current.id]"
            @input="save"
          />
          <select v-if="h.admin" v-model="run.grades[current.id]">
            <option disabled :value="undefined">Nilai esai</option>
            <option :value="1">Benar</option>
            <option :value="0">Salah</option>
          </select></template
        >
        <section v-if="run.scores" class="review">
          <b>{{
            ["Salah", "Benar"][run.scores[index]] || "Menunggu penilaian"
          }}</b>
          <p v-if="current.kind === 'choice'">
            Kunci
            {{ current.key.map((i: number) => label(current, i)).join(", ") }}
          </p>
          <p v-if="current.kind === 'match'" v-for="(v, i) in current.key">
            {{ current.items[i] }} → {{ label(current, v) }}
          </p>
        </section>
        <div class="row">
          <button class="light" :disabled="!index" @click="move(index - 1)">
            ← Kembali</button
          ><button
            v-if="index + 1 < run.questions.length"
            @click="move(index + 1)"
          >
            Berikutnya →
          </button>
        </div>
      </section>
      <aside class="card">
        <h3>Navigasi soal</h3>
        <p>{{ done }} dari {{ run.questions.length }} terjawab</p>
        <progress :value="done" :max="run.questions.length" />
        <div class="numbers">
          <button
            v-for="(q, i) in run.questions as any[]"
            :class="{
              chosen: answered(q),
              marked: run.marks.includes(q.id),
              here: i === index,
            }"
            @click="move(i)"
          >
            {{ i + 1 }}
          </button>
        </div>
        <template v-if="!run.finished"
          ><p>{{ status }}</p>
          <button v-if="status.startsWith('Gagal')" @click="save">
            Coba lagi</button
          ><button class="wide" @click="modal = 'submit'">
            Akhiri ujian
          </button></template
        >
      </aside>
    </div>
  </main>
  <div v-if="modal && modal !== 'exam'" class="veil">
    <form
      class="panel"
      @submit.prevent="modal === 'submit' ? submit() : act(modal)"
    >
      <div class="row">
        <h2>
          {{
            (
              {
                start: "Mulai ujian?",
                submit: "Kumpulkan jawaban?",
                user: "Tambah peserta",
                password: "Ubah kata sandi",
                question: "Editor soal",
              } as any
            )[modal]
          }}
        </h2>
        <button
          class="light"
          type="button"
          @click="
            modal = '';
            error = '';
          "
        >
          Tutup
        </button>
      </div>
      <template v-if="modal === 'user' || modal === 'password'"
        ><label v-if="modal === 'user'"
          >Nama pengguna<input required v-model="form.name" /></label
        ><label v-else
          >Kata sandi lama<input
            required
            type="password"
            v-model="form.old" /></label
        ><label
          >Kata sandi baru<input
            required
            minlength="8"
            type="password"
            v-model="form.password" /></label
      ></template>
      <p v-if="modal === 'start'">
        {{ form.title }} · {{ form.size }} soal · {{ form.minutes }} menit.
        Waktu tetap berjalan meskipun halaman ditutup. Jawaban yang tersimpan
        dikumpulkan otomatis saat waktu habis.
      </p>
      <p v-if="modal === 'submit'">
        {{ done }} dari {{ run.questions.length }} soal terjawab.
        {{ run.marks.length }} ditandai. Jawaban tidak bisa diubah setelah
        dikumpulkan.
      </p>
      <template v-if="modal === 'question'">
        <p>{{ form.id }} {{ form.page ? "· PDF hal. " + form.page : "" }}</p>
        <select
          v-model="form.kind"
          @change="
            form.key = form.kind === 'match' ? form.items.map(() => -1) : [];
            form.groups = ['', ''];
          "
        >
          <option v-for="(v, k) in kinds" :value="k">{{ v }}</option>
        </select>
        <label><input type="checkbox" v-model="form.active" />Aktif</label>
        <img v-for="src in form.images" :src="'/images/' + src" />
        <textarea
          required
          rows="5"
          placeholder="Tulis pertanyaan"
          v-model="form.prompt"
        />
        <template v-if="form.kind === 'match'"
          ><label v-for="(_, i) in form.groups"
            >Kelompok {{ Number(i) + 1
            }}<input required v-model="form.groups[i]" /></label
          ><button type="button" class="light" @click="form.groups.push('')">
            ＋ Kelompok
          </button></template
        >
        <template v-if="form.kind !== 'essay'"
          ><p>
            {{
              form.kind === "choice"
                ? "Centang semua opsi yang benar."
                : "Pilih pasangan untuk setiap kartu."
            }}
          </p>
          <div class="row" v-for="(_, i) in form.items as string[]">
            <input
              v-if="form.kind === 'choice'"
              type="checkbox"
              v-model="form.key"
              :value="i"
            /><select v-else v-model="form.key[i]">
              <option :value="-1">Tidak dipakai</option>
              <option v-for="(g, j) in form.groups" :value="j">
                {{ g }}
              </option></select
            ><textarea required v-model="form.items[i]" />
          </div>
          <button
            type="button"
            class="light"
            @click="
              form.items.push('');
              if (form.kind === 'match') form.key.push(-1);
            "
          >
            ＋ Opsi
          </button>
          <button
            type="button"
            class="light"
            :disabled="form.items.length <= 2"
            @click="
              form.items.pop();
              form.key =
                form.kind === 'match'
                  ? form.key.slice(0, -1)
                  : form.key.filter((v: number) => v < form.items.length);
            "
          >
            Kurangi
          </button></template
        ></template
      >
      <button class="wide" :disabled="busy">
        {{
          modal === "submit"
            ? "Kumpulkan"
            : modal === "start"
              ? "Mulai sekarang"
              : "Simpan"
        }}
      </button>
    </form>
  </div>
</template>
