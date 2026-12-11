/* DesignRenderLab — small enhancements: mobile nav, reading progress, TOC. */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    /* mobile navigation */
    var toggle = document.getElementById("nav-toggle");
    var nav = document.getElementById("site-nav");
    if (toggle && nav) {
      toggle.addEventListener("click", function () {
        var open = nav.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", String(open));
      });
      nav.addEventListener("click", function (e) {
        if (e.target.tagName === "A") {
          nav.classList.remove("is-open");
          toggle.setAttribute("aria-expanded", "false");
        }
      });
    }

    /* reading progress */
    var bar = document.getElementById("progress-bar");
    if (bar) {
      var paint = function () {
        var doc = document.documentElement;
        var max = doc.scrollHeight - doc.clientHeight;
        bar.style.width = max > 120 ? ((doc.scrollTop / max) * 100).toFixed(1) + "%" : "0%";
      };
      window.addEventListener("scroll", paint, { passive: true });
      window.addEventListener("resize", paint);
      paint();
    }

    /* TOC: collapse on small screens, highlight the current section */
    var toc = document.querySelector(".toc");
    var tocTitle = document.querySelector(".toc-title");
    if (toc && tocTitle && tocTitle.tagName === "BUTTON") {
      tocTitle.addEventListener("click", function () {
        var open = toc.classList.toggle("is-open");
        tocTitle.setAttribute("aria-expanded", String(open));
      });
    }

    var links = Array.prototype.slice.call(document.querySelectorAll(".toc a[href^='#']"));
    if (!links.length) return;
    var targets = links
      .map(function (a) {
        return { link: a, el: document.getElementById(a.getAttribute("href").slice(1)) };
      })
      .filter(function (t) {
        return t.el;
      });

    if (!targets.length) return;

    var setActive = function () {
      /* A section counts as current once its heading is in the top third
         of the window, so the highlight moves when the reader reaches it,
         not only after the heading has scrolled under the header. */
      var line = Math.max(110, window.innerHeight * 0.33);
      var current = targets[0];
      for (var i = 0; i < targets.length; i++) {
        if (targets[i].el.getBoundingClientRect().top - line <= 0) current = targets[i];
      }
      links.forEach(function (a) {
        a.classList.remove("is-active");
        a.removeAttribute("aria-current");
      });
      if (current) {
        current.link.classList.add("is-active");
        current.link.setAttribute("aria-current", "true");
      }
    };

    var ticking = false;
    window.addEventListener(
      "scroll",
      function () {
        if (!ticking) {
          window.requestAnimationFrame(function () {
            setActive();
            ticking = false;
          });
          ticking = true;
        }
      },
      { passive: true }
    );
    setActive();
  });

  /* Affiliate click event for GA4: which tool, and where on the page the link sat.
     Listens on the document so links the calculator adds later are counted too.
     In GA4: Reports > Engagement > Events > affiliate_click; register "tool" and
     "placement" as custom dimensions to break the count down by them. */
  var TOOLS = { "collov.ai": "Collov AI", "virtualstagingai.app": "Virtual Staging AI" };

  function toolName(host) {
    host = host.replace(/^www\./, "");
    return TOOLS[host] || host;
  }

  function placement(a) {
    if (a.closest(".calc")) return "calculator";
    if (a.closest(".end-cta")) return "end_cta";
    if (a.closest(".cta-row")) return "cta_button";
    if (a.closest("table")) return "table";
    if (a.closest("figure")) return "figure";
    if (a.closest(".box")) return "box";
    return "text";
  }

  function trackAffiliate(e) {
    if (e.type === "auxclick" && e.button !== 1) return;
    var a = e.target.closest && e.target.closest('a[rel~="sponsored"]');
    if (!a || typeof window.gtag !== "function") return;
    var url;
    try { url = new URL(a.href); } catch (err) { return; }
    window.gtag("event", "affiliate_click", {
      tool: toolName(url.hostname),
      placement: placement(a),
      link_url: url.origin + url.pathname,
      link_text: (a.textContent || "").trim().slice(0, 100),
      transport_type: "beacon"
    });
  }

  document.addEventListener("click", trackAffiliate);
  document.addEventListener("auxclick", trackAffiliate);

  /* Contact address, kept out of the HTML source so address-harvesting bots that
     read raw pages do not find a working address. build.py writes
       <a class="js-email" data-u="(user, reversed)" data-d="(domain, reversed)"
          data-label="(optional label)" href="…/contact.html">user at domain</a>
     and this turns it back into a normal mailto: link showing the address. With
     JavaScript off the link still goes to the contact page and its text is
     already the address in words (“user at domain”), which a reader can retype,
     so the contact route is never only a button that does nothing. */
  function rev(s) { return (s || "").split("").reverse().join(""); }
  var mails = document.querySelectorAll("a.js-email[data-u][data-d]");
  for (var m = 0; m < mails.length; m++) {
    var addr = rev(mails[m].getAttribute("data-u")) + "@" + rev(mails[m].getAttribute("data-d"));
    var label = mails[m].getAttribute("data-label") || "";
    mails[m].href = "mailto:" + addr;
    mails[m].textContent = label ? label + " (" + addr + ")" : addr;
  }
})();
