(function () {
  const $ = (id) => document.getElementById(id), all = (q, el = document) => [...el.querySelectorAll(q)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  let token = sessionStorage.getItem("tf_admin") || "", data = {}, info = {};
  const auth = () => ({ Authorization: "Bearer " + token });

  function toast(t) { const e = $("toast"); e.textContent = t; e.hidden = false; clearTimeout(e.t); e.t = setTimeout(() => (e.hidden = true), 3500); }
  function view(inside) { $("loginView").hidden = inside; $("app").hidden = !inside; }
  function logout() { token = ""; sessionStorage.removeItem("tf_admin"); view(false); }
  async function call(path, opt = {}) {
    try { return await api("/api/admin" + path, { ...opt, headers: { ...auth(), ...(opt.headers || {}) } }); }
    catch (e) { if (e.status === 401) logout(); toast(e.message); throw e; }
  }
  const json = (path, body) => call(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const upload = (path, files, field, event) => {
    const f = new FormData(); [...files].forEach((x) => f.append(field, x)); f.append("event", event);
    return call(path, { method: "POST", body: f });
  };

  $("login").addEventListener("submit", async (ev) => {
    ev.preventDefault(); $("loginMsg").hidden = true;
    try {
      token = (await (await sendJSON("/api/admin/login", { password: $("password").value })).json()).token;
      sessionStorage.setItem("tf_admin", token); $("password").value = ""; open();
    } catch (e) { $("loginMsg").textContent = e.message; $("loginMsg").hidden = false; }
  });
  $("logout").onclick = logout;

  async function summary() {
    info = await (await call("/summary")).json();
    $("nParticipants").textContent = info.participants; $("nRequests").textContent = info.requests;
    $("nDownloads").textContent = info.downloads; $("nThanks").textContent = info.thanks;
    const keep = $("tplEvent").value;
    $("tplEvent").innerHTML = '<option value="">All events</option>' + info.events.map((e) => `<option>${esc(e)}</option>`).join("");
    $("tplEvent").value = info.events.includes(keep) ? keep : "";
    $("events").innerHTML = info.events.map((e) => `<option value="${esc(e)}">`).join("");
    $("tplList").innerHTML = info.templates.map((t) => `<li>${esc(t.event || "All events")} <small>(${esc(t.updated)})</small><button class="link" data-del="${esc(t.event)}">Remove</button></li>`).join("")
      || "<li>Nothing uploaded yet, so the sample design is used.</li>";
  }
  async function open() { view(true); try { await summary(); show(location.hash.slice(1) || "template"); } catch {} }
  function show(name) {
    if (!document.querySelector(`[data-view="${name}"]`)) name = "template";
    all("[data-view]").forEach((s) => (s.hidden = s.dataset.view !== name));
    all("[data-tab]").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === name));
    history.replaceState(null, "", "#" + name);
    if (name === "template") preview(); else if (name === "requests") requests(); else list(name);
  }
  all("[data-tab]").forEach((b) => (b.onclick = () => { show(b.dataset.tab); summary().catch(() => {}); }));

  // ---------- template
  const sample = () => new URLSearchParams({ name: $("pName").value, college: $("pCollege").value, event: $("pEvent").value });
  let wait, imgNo = 0;
  async function preview() {
    const n = ++imgNo;
    try { const b = await (await call("/preview?" + sample())).blob(); if (n !== imgNo) return; URL.revokeObjectURL($("pImg").src); $("pImg").src = URL.createObjectURL(b); } catch {}
  }
  ["pName", "pCollege", "pEvent"].forEach((i) => ($(i).oninput = () => { clearTimeout(wait); wait = setTimeout(preview, 500); }));
  $("pPdf").onclick = async () => { const w = window.open("", "_blank"); try { w.location = URL.createObjectURL(await (await call("/preview?pdf=true&" + sample())).blob()); } catch { w.close(); } };
  $("tplFile").onchange = async (ev) => {
    if (!ev.target.files[0]) return;
    toast("Uploading…");
    try {
      const e = $("tplEvent").value; await upload("/template", ev.target.files, "file", e);
      if (e) $("pEvent").value = e;
      toast("Template saved"); await summary(); preview();
    } catch {} ev.target.value = "";
  };
  $("tplList").onclick = async (ev) => {
    const e = ev.target.dataset.del; if (e === undefined || !confirm("Remove this template?")) return;
    await call("/template?event=" + encodeURIComponent(e), { method: "DELETE" }); await summary(); preview();
  };

  // ---------- lists
  const HEAD = { name: "Name", email: "Email", phone: "Phone", college: "College", event: "Event", downloaded: "Downloaded", first_at: "First download", last_at: "Last download", times: "Times", clicked_at: "Clicked at" };
  const COLS = { participants: ["name", "email", "phone", "college", "event", "downloaded"], downloads: ["name", "email", "event", "first_at", "last_at", "times"], thanks: ["name", "event", "clicked_at"] };
  async function list(kind) {
    const box = document.querySelector(`[data-list="${kind}"]`);
    if (!box.firstChild) {
      box.innerHTML = `<div class="bar"><input type="search" placeholder="Search" aria-label="Search"><select aria-label="Event"></select><button class="small" data-export="${kind}">Export Excel</button></div><div class="scroll"></div>`;
      box.querySelector("input").oninput = box.querySelector("select").onchange = () => draw(kind);
    }
    const sel = box.querySelector("select"), keep = sel.value;
    sel.innerHTML = '<option value="">All events</option>' + info.events.map((e) => `<option>${esc(e)}</option>`).join(""); sel.value = info.events.includes(keep) ? keep : "";
    try { data[kind] = (await (await call("/list/" + kind)).json()).rows; draw(kind); } catch {}
  }
  function draw(kind) {
    const box = document.querySelector(`[data-list="${kind}"]`), q = box.querySelector("input").value.toLowerCase(), e = box.querySelector("select").value;
    const rows = data[kind].filter((r) => (!e || r.event === e) && COLS[kind].some((c) => String(r[c]).toLowerCase().includes(q)));
    const del = kind === "participants";
    box.querySelector(".scroll").innerHTML = rows.length
      ? `<table><thead><tr><th>#</th>${COLS[kind].map((c) => `<th>${HEAD[c]}</th>`).join("")}${del ? "<th></th>" : ""}</tr></thead><tbody>` +
        rows.map((r, i) => `<tr><td>${i + 1}</td>${COLS[kind].map((c) => `<td>${esc(r[c])}</td>`).join("")}${del ? `<td><button class="link" data-remove="${r.id}">Delete</button></td>` : ""}</tr>`).join("") + "</tbody></table>"
      : '<p style="padding:20px">Nothing here yet.</p>';
  }
  document.addEventListener("click", async (ev) => {
    const d = ev.target.dataset || {};
    try {
      if (d.export) { const r = await call("/export/" + d.export); saveFile(await r.blob(), d.export + ".xlsx"); }
      if (d.remove) {
        const p = data.participants.find((x) => x.id == d.remove);
        if (confirm(`Delete ${p.name} from ${p.event}?`)) { await call("/participants/" + d.remove, { method: "DELETE" }); await summary(); list("participants"); }
      }
    } catch {}
  });

  // ---------- participants
  const fields = (v = {}) => ["name", "phone", "email", "event", "college"].map((k) =>
    `<label class="${k === "college" ? "wide" : ""}">${HEAD[k]}<input name="${k}" value="${esc(v[k])}" ${k === "event" ? 'list="events"' : ""} ${["name", "phone", "event"].includes(k) ? "required" : ""}></label>`).join("");
  const values = (f) => Object.fromEntries(new FormData(f));
  $("addFields").innerHTML = fields();
  $("addForm").onsubmit = async (ev) => {
    ev.preventDefault();
    try { const r = await (await json("/participants", values(ev.target))).json(); toast(r.added ? "Person added" : "Details updated"); ev.target.reset(); await summary(); list("participants"); } catch {}
  };
  $("impFile").onchange = async (ev) => {
    if (!ev.target.files.length) return;
    $("impOut").innerHTML = "<li>Importing…</li>";
    try {
      const { results } = await (await upload("/import", ev.target.files, "files", $("impEvent").value)).json();
      $("impOut").innerHTML = results.map((r) => `<li><strong>${esc(r.file)}</strong>: ${r.error ? esc(r.error) : `${r.added} added, ${r.updated} already stored` +
        (r.bad_rows.length ? `. Not imported, check phone or name in row ${r.bad_rows.slice(0, 15).join(", ")}` : "")}</li>`).join("");
      await summary(); list("participants");
    } catch { $("impOut").innerHTML = ""; }
    ev.target.value = "";
  };

  // ---------- access requests
  async function requests() {
    let rows; try { rows = (await (await call("/list/requests")).json()).rows; } catch { return; }
    $("reqs").innerHTML = rows.length ? "" : '<p style="padding:14px 0">No requests yet.</p>';
    rows.forEach((r) => {
      const el = document.createElement(r.status === "pending" ? "form" : "div");
      if (r.status !== "pending") {
        el.className = "req done";
        el.innerHTML = `<span>${esc(r.name)}, ${esc(r.phone)}, ${esc(r.event)}</span><span>${{ granted: "Access given", dismissed: "Dismissed", solved: "Downloaded by themselves" }[r.status]}, ${esc(r.updated_at)}</span>`;
        return $("reqs").append(el);
      }
      el.className = "req";
      el.innerHTML = `<div class="tries"><strong>${r.tries} failed tries</strong>, last on ${esc(r.updated_at)}. They typed:<br>${r.entries.map((e) => `${esc(e.name)}, ${esc(e.phone)}, ${esc(e.event)}`).join("<br>")}</div>` +
        (r.matches.length ? `<div class="match">Similar in your list: ${r.matches.map((m, i) => `<button type="button" class="link" data-use="${i}">${esc(m.name)}, ${esc(m.phone)}, ${esc(m.event)}</button>`).join(" ")}</div>` : "") +
        `<div class="grid">${fields(r)}</div><div class="row"><button class="small main">Give access</button><button type="button" class="small" data-no>Dismiss</button></div>`;
      el.onclick = async (ev) => {
        if (ev.target.dataset.use) { const m = r.matches[ev.target.dataset.use]; Object.keys(m).forEach((k) => { if (m[k]) el.elements[k].value = m[k]; }); }
        if ("no" in ev.target.dataset) try { await json(`/requests/${r.id}/dismiss`); await summary(); requests(); } catch {}
      };
      el.onsubmit = async (ev) => { ev.preventDefault(); try { await json(`/requests/${r.id}/grant`, values(el)); toast("Access given. They can download now."); await summary(); requests(); } catch {} };
      $("reqs").append(el);
    });
  }

  if (token) open(); else view(false);
})();
