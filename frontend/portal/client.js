// ApiError menyimpan status HTTP agar halaman dapat menampilkan pesan yang sesuai.
export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// Token CSRF berada di memori dan hanya dikirim kembali ke API aplikasi.
let csrfToken = "";

export function clearCSRFToken() {
  csrfToken = "";
}

const publicWrites = new Set([
  "/login",
  "/login/totp",
  "/signup",
  "/reset-password",
]);

// sendRequest menangani jaringan dan parsing response agar JSON dan upload berbagi perilaku error yang sama.
async function sendRequest(path, options) {
  let response;
  try {
    const headers = new Headers(options.headers);
    if (
      csrfToken &&
      !publicWrites.has(path) &&
      ["POST", "PUT", "PATCH", "DELETE"].includes(options.method)
    ) {
      headers.set("X-CSRF-Token", csrfToken);
    }
    response = await fetch(path, { ...options, headers });
  } catch {
    throw new ApiError(
      "Backend tidak dapat dihubungi. Pastikan backend berjalan.",
    );
  }

  // Baca response sebagai JSON bila tersedia; response kosong tetap diperbolehkan.
  const responseText = await response.text();
  let responseBody = {};
  if (responseText) {
    try {
      responseBody = JSON.parse(responseText);
    } catch {
      throw new ApiError(
        "Backend mengembalikan response yang tidak valid.",
        response.status,
      );
    }
  }

  // API backend mengirim pesan error pada properti `error`.
  if (!response.ok) {
    throw new ApiError(
      responseBody.error || `Request gagal (HTTP ${response.status}).`,
      response.status,
    );
  }

  if (path === "/session") csrfToken = responseBody.csrf_token || "";
  if (path === "/logout") clearCSRFToken();
  return responseBody;
}

// requestJson mengirim request JSON ke origin frontend agar Vite dapat meneruskannya ke backend.
export function requestJson(path, { method = "GET", body } = {}) {
  const headers = { Accept: "application/json" };

  // Header Content-Type hanya diperlukan saat request membawa body JSON.
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  return sendRequest(path, {
    method,
    headers,
    // Browser mengirim session cookie; frontend tidak membaca atau menyimpan token.
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}
