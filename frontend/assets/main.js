(function () {
  const $ = (id) => document.getElementById(id);
  const form = $("form"), msg = $("msg"), go = $("go"), eventBox = $("event"), phone = $("phone");
  let last = null, token = "";

  // A random id for this browser, only used to count the 3 tries.
  let device = "";
  try { device = localStorage.getItem("tf_device") || ""; } catch {}
  if (!device) {
    device = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("tf_device", device); } catch {}
  }

  function say(kind, text) { msg.className = "msg " + kind; msg.textContent = text; msg.hidden = !text; }
  function busy(on, text) { go.disabled = on; go.textContent = text || "Download certificate"; }

  async function loadEvents(tryNo = 1) {
    busy(true, "Connecting server, it might take a few seconds.");
    try {
      const { events } = await (await api("/api/events")).json();
      eventBox.length = 1;
      eventBox.options[0].textContent = "Select your event";
      events.forEach((e) => eventBox.add(new Option(e, e)));
      busy(false);
      say("info", events.length ? "" : "Certificates are not open yet. Please check back soon.");
    } catch (e) {
      if (tryNo < 5) {
        say("info", "The server is starting. This can take up to a minute.");
        setTimeout(() => loadEvents(tryNo + 1), 4000);
      } else { busy(false); say("bad", e.message + " Refresh the page to retry."); }
    }
  }

  phone.addEventListener("input", () => {
    let d = phone.value.replace(/\D/g, "");
    if (d.length > 10) d = d.slice(-10);  // pasted with +91
    phone.value = d;
  });

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = { name: $("name").value.trim(), email: $("email").value.trim(), phone: phone.value, event: eventBox.value, device };
    if (!body.name) return say("bad", "Please enter your full name."), $("name").focus();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(body.email)) return say("bad", "Please enter a valid email address."), $("email").focus();
    if (body.phone.length !== 10) return say("bad", "Please enter your 10-digit mobile number."), phone.focus();
    if (!body.event) return say("bad", "Please select your event."), eventBox.focus();
    busy(true, "Preparing your certificate…"); say("info", "");
    try {
      const res = await sendJSON("/api/certificate", body);
      last = { blob: await res.blob(), name: fileName(res, "Certificate.pdf") };
      token = res.headers.get("X-Thanks-Token") || "";
      $("who").textContent = decodeURIComponent(res.headers.get("X-Name") || body.name);
      $("contact").hidden = true;
      saveFile(last.blob, last.name);
      setTimeout(openWish, 900);
    } catch (e) {
      const d = e.data || {};
      if (d.saved) {
        say("bad", e.message + " We have saved your details, so your coordinator can give you access. After that, download it from this same page.");
        $("contact").hidden = false;
      } else if (d.tries) {
        const left = 3 - d.tries;
        say("bad", `${e.message} Check your spelling, number and event. ${left} ${left === 1 ? "try" : "tries"} left.`);
      } else say("bad", e.message);
      msg.scrollIntoView({ block: "nearest" });
    } finally { busy(false); }
  });

  $("contact").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const out = $("contactMsg");
    try {
      await sendJSON("/api/contact", { device, college: $("college").value });
      out.className = "msg good"; out.textContent = "Sent. Your coordinator can now see your college.";
    } catch (e) { out.className = "msg bad"; out.textContent = e.message; }
    out.hidden = false;
  });

  function openWish() {
    orbit.stop();
    $("page").inert = true; $("wish").hidden = false; document.body.style.overflow = "hidden";
    newYear.start($("sky")); $("thanks").focus({ preventScroll: true });
  }
  $("again").addEventListener("click", () => last && saveFile(last.blob, last.name));
  $("thanks").addEventListener("click", async () => {
    $("thanks").disabled = true;
    try { await sendJSON("/api/thanks", { token }); } catch {}
    newYear.stop(); window.close(); // browsers only allow this for some tabs, so also go back to the form
    $("wish").hidden = true; $("page").inert = false; document.body.style.overflow = "";
    $("thanks").disabled = false; form.reset(); orbit.start();
    say("good", "Thank you! Your certificate is downloaded. You can close this page now.");
  });

  loadEvents();
})();
