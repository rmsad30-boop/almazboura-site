/* Al Mazboura site v3. Small progressive enhancements; every page works without this file. */
(function () {
  "use strict";
  var doc = document;
  var rtl = doc.documentElement.dir === "rtl";

  /* ---------- mobile menu (a <details> element; this only adds Esc and outside click) ---------- */
  var menu = doc.querySelector(".mnav");
  if (menu) {
    var closeMenu = function (focusSummary) {
      if (!menu.open) return;
      menu.open = false;
      if (focusSummary) menu.querySelector("summary").focus();
    };
    doc.addEventListener("keydown", function (e) {
      if (e.key === "Escape") closeMenu(true);
    });
    doc.addEventListener("click", function (e) {
      if (menu.open && !menu.contains(e.target)) closeMenu(false);
    });
    menu.querySelectorAll(".mnav-panel a").forEach(function (a) {
      a.addEventListener("click", function () { closeMenu(false); });
    });
  }

  /* ---------- photo viewer (native <dialog>; without it the links open the full image) ---------- */
  var lb = doc.getElementById("lb");
  var links = Array.prototype.slice.call(doc.querySelectorAll(".gal-a"));
  if (lb && links.length && typeof lb.showModal === "function") {
    var img = doc.getElementById("lbImg");
    var cap = doc.getElementById("lbCap");
    var count = doc.getElementById("lbCount");
    var current = 0;
    var opener = null;
    var show = function (i) {
      current = (i + links.length) % links.length;
      var a = links[current];
      img.src = a.getAttribute("href");
      img.alt = a.getAttribute("data-cap") || "";
      cap.textContent = a.getAttribute("data-cap") || "";
      count.textContent = (current + 1) + " / " + links.length;
    };
    links.forEach(function (a, i) {
      a.addEventListener("click", function (e) {
        if (e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
        e.preventDefault();
        opener = a;
        show(i);
        lb.showModal();
      });
    });
    doc.getElementById("lbPrev").addEventListener("click", function () { show(current - 1); });
    doc.getElementById("lbNext").addEventListener("click", function () { show(current + 1); });
    doc.getElementById("lbClose").addEventListener("click", function () { lb.close(); });
    lb.addEventListener("click", function (e) {
      if (e.target === lb || e.target.classList.contains("lb-in")) lb.close();
    });
    lb.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") { e.preventDefault(); show(current + (rtl ? 1 : -1)); }
      if (e.key === "ArrowRight") { e.preventDefault(); show(current + (rtl ? -1 : 1)); }
    });
    lb.addEventListener("close", function () {
      img.removeAttribute("src");
      if (opener) opener.focus();
    });
  }

  /* ---------- video loads only when asked ---------- */
  doc.querySelectorAll(".vid-box").forEach(function (box) {
    var play = box.querySelector(".vid-play");
    if (!play) return;
    play.addEventListener("click", function (e) {
      e.preventDefault();
      var poster = box.querySelector("img");
      var v = doc.createElement("video");
      v.src = box.getAttribute("data-src");
      v.controls = true;
      v.playsInline = true;
      v.preload = "auto";
      if (poster) {
        v.poster = poster.currentSrc || poster.src;
        v.setAttribute("aria-label", poster.alt);
        v.width = 1080;
        v.height = 1920;
      }
      box.replaceChildren(v);
      v.focus();
      var p = v.play();
      if (p && p.catch) p.catch(function () { /* autoplay refused; controls stay available */ });
    });
  });

  /* ---------- quote request: validate, then build a WhatsApp or email message ---------- */
  var form = doc.getElementById("quote-form");
  var textEl = doc.getElementById("qf-text");
  if (!form || !textEl) return;
  var T = JSON.parse(textEl.textContent);
  form.noValidate = true;
  var summary = doc.getElementById("qf-summary");
  var status = doc.getElementById("qf-status");
  var order = ["cargo", "desc", "dims", "weight", "qty", "from", "to", "date", "name", "company", "phone", "email", "notes"];
  var field = function (name) { return form.elements[name]; };
  var labelText = function (el) {
    var l = form.querySelector('label[for="' + el.id + '"]');
    if (!l) return el.name;
    var c = l.cloneNode(true);
    c.querySelectorAll(".req, .opt").forEach(function (s) { s.remove(); });
    return c.textContent.trim();
  };
  var digitsOnly = function (s) {
    return s.replace(/[٠-٩]/g, function (d) { return String(d.charCodeAt(0) - 0x0660); })
            .replace(/[۰-۹]/g, function (d) { return String(d.charCodeAt(0) - 0x06F0); });
  };
  var check = function (el) {
    var v = el.value.trim();
    if (el.required && !v) return T.required;
    if (el.name === "phone" && v) {
      var d = digitsOnly(v).replace(/[\s()+\-.]/g, "");
      if (!/^\d{9,15}$/.test(d)) return T.phone_bad;
    }
    if (el.name === "email" && v && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) return T.email_bad;
    return "";
  };
  var setError = function (el, msg) {
    var err = doc.getElementById(el.id + "-err");
    if (msg) {
      el.setAttribute("aria-invalid", "true");
      if (err) { err.textContent = msg; err.hidden = false; }
    } else {
      el.removeAttribute("aria-invalid");
      if (err) { err.textContent = ""; err.hidden = true; }
    }
  };
  order.forEach(function (n) {
    var el = field(n);
    if (!el) return;
    var recheck = function () { if (el.getAttribute("aria-invalid") === "true") setError(el, check(el)); };
    el.addEventListener("input", recheck);
    el.addEventListener("change", recheck);
  });

  /* preselect the cargo type when the visitor comes from a service page (?cargo=pipes) */
  var wanted = new URLSearchParams(location.search).get("cargo");
  if (wanted && field("cargo") && field("cargo").querySelector('option[value="' + wanted.replace(/[^a-z]/g, "") + '"]')) {
    field("cargo").value = wanted;
  }

  var lastVia = "wa";
  form.querySelectorAll('button[name="via"]').forEach(function (b) {
    b.addEventListener("click", function () { lastVia = b.value; });
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var via = (e.submitter && e.submitter.value) || lastVia;
    var bad = [];
    order.forEach(function (n) {
      var el = field(n);
      if (!el) return;
      var msg = check(el);
      setError(el, msg);
      if (msg) bad.push({ el: el, msg: msg });
    });
    status.textContent = "";
    if (bad.length) {
      summary.replaceChildren();
      var p = doc.createElement("p");
      p.textContent = T.summary;
      var ul = doc.createElement("ul");
      bad.forEach(function (b) {
        var li = doc.createElement("li");
        var a = doc.createElement("a");
        a.href = "#" + b.el.id;
        a.textContent = labelText(b.el) + ": " + b.msg;
        a.addEventListener("click", function (ev) { ev.preventDefault(); b.el.focus(); });
        li.appendChild(a);
        ul.appendChild(li);
      });
      summary.append(p, ul);
      summary.hidden = false;
      summary.focus();
      return;
    }
    summary.hidden = true;
    summary.replaceChildren();

    var lines = [T.greeting, ""];
    order.forEach(function (n) {
      var el = field(n);
      if (!el) return;
      var v = el.value.trim();
      if (!v) return;
      if (el.tagName === "SELECT") v = el.options[el.selectedIndex].text.trim();
      if (n === "phone") v = digitsOnly(v);  /* Arabic-Indic digits -> 0-9, easier to dial and copy */
      lines.push((T["l_" + n] || n) + ": " + v.replace(/\s*\n\s*/g, " / "));
    });
    var url;
    if (via === "email") {
      url = "mailto:" + form.getAttribute("data-email") +
            "?subject=" + encodeURIComponent(T.subject + (field("name").value.trim() ? " - " + field("name").value.trim() : "")) +
            "&body=" + encodeURIComponent(lines.join("\r\n"));
      status.textContent = T.opened_email;
      location.href = url;
    } else {
      url = "https://wa.me/" + form.getAttribute("data-wa") + "?text=" + encodeURIComponent(lines.join("\n"));
      status.textContent = T.opened_wa;
      var w = window.open(url, "_blank");
      if (w) { try { w.opener = null; } catch (x) { /* cross-origin */ } } else { location.href = url; }
    }
  });
})();
