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
      var current = targets[0];
      for (var i = 0; i < targets.length; i++) {
        if (targets[i].el.getBoundingClientRect().top - 110 <= 0) current = targets[i];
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
})();
