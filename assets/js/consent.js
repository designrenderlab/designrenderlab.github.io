/* DesignRenderLab — Google Consent Mode v2 + GA4 bootstrap, and the cookie banner.
 *
 * Loaded (not deferred) in <head> before gtag.js, so the consent defaults are in
 * place before Google Analytics reads them. Lives in a file instead of an inline
 * <script> because the Content-Security-Policy allows no inline scripts.
 *
 *  - EEA, UK and Switzerland (by Google's own IP lookup): analytics and ads storage
 *    start "denied" until the visitor presses Accept.
 *  - Everywhere else: "granted", as before.
 *  - The banner is shown to visitors whose time zone is in Europe and who have not
 *    chosen yet. "Cookie settings" in the footer reopens it for anyone.
 *  - The choice is kept in localStorage under "drl-consent" (no cookie).
 */
(function () {
  "use strict";

  var script = document.currentScript;
  var GA_ID = script && script.getAttribute("data-ga");
  var KEY = "drl-consent";

  var REGIONS = [
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE",
    "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
    "IS", "LI", "NO", "GB", "CH"
  ];

  function state(v) {
    return { ad_storage: v, ad_user_data: v, ad_personalization: v, analytics_storage: v };
  }

  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  window.gtag = gtag;

  var regional = state("denied");
  regional.region = REGIONS;
  regional.wait_for_update = 500;
  gtag("consent", "default", regional);
  gtag("consent", "default", state("granted"));

  function saved() {
    try { return window.localStorage.getItem(KEY); } catch (e) { return null; }
  }

  var choice = saved();
  if (choice === "granted" || choice === "denied") gtag("consent", "update", state(choice));

  gtag("js", new Date());
  if (GA_ID) gtag("config", GA_ID);

  /* ---------------------------------------------------------------- banner */
  function inEurope() {
    try {
      var tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
      return /^Europe\//.test(tz) || /^Atlantic\/(Reykjavik|Canary|Madeira|Azores|Faroe)$/.test(tz);
    } catch (e) {
      return false;
    }
  }

  var banner = null;

  function choose(v) {
    try { window.localStorage.setItem(KEY, v); } catch (e) {}
    gtag("consent", "update", state(v));
    if (banner) banner.hidden = true;
  }

  function button(label, cls, value) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = cls;
    b.textContent = label;
    b.addEventListener("click", function () { choose(value); });
    return b;
  }

  function show() {
    if (!banner) {
      banner = document.createElement("div");
      banner.className = "consent-banner";
      banner.setAttribute("role", "region");
      banner.setAttribute("aria-label", "Cookie choices");

      var p = document.createElement("p");
      p.appendChild(document.createTextNode(
        "We use Google Analytics cookies to count visits and see which tests are read. " +
        "No ads, and nothing is sold. Accept to allow them, or decline and the site works the same. "));
      var a = document.createElement("a");
      a.href = "/privacy-policy.html";
      a.textContent = "Privacy policy";
      p.appendChild(a);
      banner.appendChild(p);

      var row = document.createElement("div");
      row.className = "consent-actions";
      row.appendChild(button("Decline", "btn btn-ghost", "denied"));
      row.appendChild(button("Accept", "btn", "granted"));
      banner.appendChild(row);
      document.body.appendChild(banner);
    }
    banner.hidden = false;
  }

  function boot() {
    var openers = document.querySelectorAll("[data-consent-open]");
    for (var i = 0; i < openers.length; i++) {
      openers[i].addEventListener("click", show);
    }
    if (!saved() && inEurope()) show();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
