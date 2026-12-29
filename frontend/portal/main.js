import { createApp } from "vue";
import ExamPage from "./ExamPage.vue";
import { requestJson } from "./client.js";

async function launch() {
  try {
    await requestJson("/session");
    createApp(ExamPage).mount("#app");
    window.parent.postMessage("exam-ready", location.origin);
  } catch {
    document.querySelector("#app").textContent =
      "Sesi tidak tersedia. Masuk kembali ke KevInside.";
  }
}
launch();
