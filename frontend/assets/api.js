// Small helpers used by the public page and the admin panel.
window.api = async function (path, options = {}) {
  const stop = new AbortController();
  const timer = setTimeout(() => stop.abort(), 75000); // a sleeping Render server needs up to a minute
  let res;
  try {
    res = await fetch(window.API_URL + path, { ...options, signal: stop.signal });
  } catch {
    throw Object.assign(new Error("The server could not be reached. Check your internet and try again."), { status: 0 });
  } finally { clearTimeout(timer); }
  if (res.ok) return res;
  const data = await res.json().catch(() => ({}));
  throw Object.assign(new Error(data.error || "Something went wrong. Please try again."), { status: res.status, data });
};
window.sendJSON = (path, body, headers = {}) =>
  api(path, { method: "POST", headers: { "Content-Type": "application/json", ...headers }, body: JSON.stringify(body) });
window.saveFile = function (blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = name;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
};
window.fileName = (res, other) => (/filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") || "") || [])[1] || other;
