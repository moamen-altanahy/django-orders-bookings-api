/* The guided demo page's client script, in TypeScript.
 *
 * Compiled to ui/dist/demo.js by `npm run build` and inlined into config/templates/demo.html by
 * config/demo.py, so the browser runs this file's output and nothing else. The payload shapes below
 * are the ones this deployment returns from /api/demo/sample/, /api/demo/audit/ and the auth routes,
 * so a change on either side breaks the typecheck instead of the page.
 */

type Lang = "en" | "ar";

interface SampleRow {
  id: number | string;
  title?: string | null;
  status?: string | null;
  created_at?: string | null;
}

interface SamplePayload {
  rows?: SampleRow[];
  [key: string]: unknown;
}

interface AuditPayload {
  count?: number;
  rows?: Array<Record<string, unknown>>;
}

interface CallResult {
  status: number;
  ms: number;
  retryAfter: string | null;
  body: string;
}

/* The page opens in English. Arabic is one click away, in the page itself, and then the whole page
   is Arabic: every line below carries its own Arabic in data-ar, and the switch swaps them. Values
   the API returns are left exactly as the API wrote them, in either language. */
const AR: Record<string, string> = {
  loading: "جارٍ التحميل…",
  none: "لا صفوف تجريبية في هذه النسخة",
  id: "المعرّف",
  order: "الطلب",
  status: "الحالة",
  created: "تاريخ الإنشاء",
};
const EN: Record<string, string> = {
  loading: "loading…",
  none: "no demo rows in this deployment",
  id: "id",
  order: "order",
  status: "status",
  created: "created",
};

function byId<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (node === null) throw new Error("the demo page is missing #" + id);
  return node as T;
}

function cookie(name: string): string {
  const m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : "";
}

let LANG: Lang = ((new URLSearchParams(location.search).get("lang") ?? cookie("erp_lang") ?? "en").toLowerCase() === "ar") ? "ar" : "en";

function T(): Record<string, string> {
  return LANG === "ar" ? AR : EN;
}

function paint(): void {
  document.documentElement.lang = LANG;
  document.documentElement.dir = LANG === "ar" ? "rtl" : "ltr";
  const btn = byId<HTMLButtonElement>("lang");
  btn.textContent = LANG === "ar" ? "English" : "العربية";
  btn.setAttribute("aria-label", LANG === "ar" ? "Switch the interface to English" : "Switch the interface to Arabic");
  document.querySelectorAll<HTMLElement>("[data-ar]").forEach(function (el) {
    if (!el.hasAttribute("data-en")) el.setAttribute("data-en", el.textContent ?? "");
    el.textContent = LANG === "ar" ? el.getAttribute("data-ar") : el.getAttribute("data-en");
  });
  const cells = document.querySelectorAll<HTMLElement>("#sample-table thead th");
  ["id", "order", "status", "created"].forEach(function (key, i) {
    const cell = cells[i];
    if (cell) cell.textContent = T()[key];
  });
  const empty = document.querySelector<HTMLElement>("#sample-rows td[colspan]");
  if (empty) empty.textContent = T().loading;
}

byId<HTMLButtonElement>("lang").addEventListener("click", function () {
  LANG = LANG === "ar" ? "en" : "ar";
  document.cookie = "erp_lang=" + LANG + ";path=/;max-age=31536000;samesite=lax";
  paint();
});

async function loadSample(): Promise<void> {
  const res = await fetch("/api/demo/sample/");
  const data = (await res.json()) as SamplePayload;
  /* A long note is cut to one line in the table, with the whole row still in the JSON below it, so
     a phone gets a table it can read instead of ten-line rows. */
  const clip = function (text: string | null | undefined): string {
    const t = String(text ?? "").replace(/[<>&]/g, "");
    return t.length > 46 ? t.slice(0, 45) + "…" : t;
  };
  const rows = (data.rows ?? [])
    .map(function (r: SampleRow) {
      return (
        '<tr><td style="padding:6px 8px;border-bottom:1px solid #eef2f3">' + r.id +
        '</td><td style="padding:6px 8px;border-bottom:1px solid #eef2f3" title="' + String(r.title ?? "").replace(/"/g, "") + '">' + clip(r.title) +
        '</td><td style="padding:6px 8px;border-bottom:1px solid #eef2f3">' + (r.status ?? "") +
        '</td><td style="padding:6px 8px;border-bottom:1px solid #eef2f3">' + String(r.created_at ?? "").slice(0, 16).replace("T", " ") + "</td></tr>"
      );
    })
    .join("");
  byId<HTMLElement>("sample-rows").innerHTML =
    rows || '<tr><td colspan="4" style="padding:8px;color:var(--muted)">' + T().none + "</td></tr>";
  byId<HTMLElement>("sample").textContent = JSON.stringify(data, null, 2);
}

document.addEventListener("DOMContentLoaded", function () {
  paint();
  loadSample().catch(function () {
    /* the sample table is a demonstration; a refused fetch leaves the page readable */
  });
});

async function call(method: string, url: string, body?: unknown): Promise<CallResult> {
  const t0 = performance.now();
  const res = await fetch(url, {
    method: method,
    headers: { "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  return { status: res.status, ms: Math.round(performance.now() - t0), retryAfter: res.headers.get("retry-after"), body: text.slice(0, 1200) };
}

function show(id: string, data: unknown): void {
  byId<HTMLElement>(id).textContent = JSON.stringify(data, null, 2);
}

async function go(kind: "refuse" | "invalid" | "limit" | "audit"): Promise<void> {
  if (kind === "refuse") return show("refuse", await call("GET", "/api/users/"));
  if (kind === "invalid") return show("invalid", await call("POST", "/api/auth/login/", { email: "demo@example.com" }));
  if (kind === "limit") {
    const out: CallResult[] = [];
    for (let i = 1; i <= 8; i++) out.push(await call("POST", "/api/auth/login/", { email: "demo@example.com", password: "wrong-on-purpose" }));
    return show("limit", out);
  }
  if (kind === "audit") return show("audit", (await call("GET", "/api/demo/audit/?limit=5")) as CallResult | AuditPayload);
}
