/* DesignRenderLab — AI virtual staging cost calculator.
 *
 * Vanilla JS, no dependencies. Every price and credit rule below is copied from
 * the site's own reviews, which quote the vendors' pages on the dates given:
 *   Collov AI            /posts/collov-ai-review/            (checked 10 Dec 2026)
 *   Virtual Staging AI   /posts/virtual-staging-ai-pricing/  (checked 10 Dec 2026)
 *   Both, head to head   /posts/collov-ai-vs-virtual-staging-ai/  (checked 10 Dec 2026)
 *   HomeDesignsAI        /posts/best-ai-virtual-staging-software/ (support reply 10 Dec 2026)
 * When a review is re-checked, update the numbers here in the same commit.
 */
(function () {
  "use strict";

  var COMPARE = { label: "Collov AI vs Virtual Staging AI, tested on one room", href: "collov-ai-vs-virtual-staging-ai/" };

  var TOOLS = {
    collov: {
      name: "Collov AI",
      checked: "10 December 2026",
      review: { label: "Collov AI review 2027", href: "collov-ai-review/" },
      // Affiliate link (same one the reviews use); see the affiliate disclosure page
      visit: "https://collov.ai/pricing?via=min-soo",
      // price per month: yearly billing (y) and month to month (m); credits reset monthly
      plans: [
        { name: "Standard", y: 19, m: 27, units: 60, tier: 1 },
        { name: "Advanced", y: 49, m: 59, units: 150, tier: 2 },
        { name: "Premium", y: 79, m: 99, units: 263, tier: 3 },
        { name: "Enterprise", y: 127, m: 170, units: 526, tier: 4 }
      ],
      // Enterprise-only "slide to add more photos" add-on, per photo
      addon: { y: 0.24, m: 0.32 },
      unit: "credits"
    },
    vsai: {
      name: "Virtual Staging AI",
      checked: "10 December 2026",
      review: { label: "Virtual Staging AI pricing 2027", href: "virtual-staging-ai-pricing/" },
      // Affiliate link (same one the reviews use); see the affiliate disclosure page
      visit: "https://www.virtualstagingai.app/prices?via=min-soo",
      // Enterprise is a slider from 150 to 10,000 photos a month. The steps below
      // are the ones read off that slider on 7 December 2026 and re-read on
      // 10 December 2026: 151-500 photos is priced at the 500 step, 501-1,000 at
      // 1,000, 1,001-2,000 at 2,000, 2,001-5,000 at 5,000, 5,001-7,500 at 7,500
      // and 7,501-10,000 at 10,000. Every step is all-or-nothing.
      plans: [
        { name: "Basic", y: 16, m: 25, units: 6, breakeven: 7.7 },
        { name: "Standard", y: 19, m: 35, units: 20, breakeven: 6.5 },
        { name: "Professional", y: 39, m: 79, units: 60, breakeven: 5.9 },
        { name: "Enterprise", label: "Enterprise (150 photos)", y: 79, m: 139, units: 150, breakeven: 6.8 },
        { name: "Enterprise", label: "Enterprise (500 photos)", y: 229, m: 249, units: 500, breakeven: 11.0 },
        { name: "Enterprise", label: "Enterprise (1,000 photos)", y: 439, m: 499, units: 1000, breakeven: 10.6 },
        { name: "Enterprise", label: "Enterprise (2,000 photos)", y: 879, m: 979, units: 2000, breakeven: 10.8 },
        { name: "Enterprise", label: "Enterprise (5,000 photos)", y: 1999, m: 2299, units: 5000, breakeven: 10.4 },
        { name: "Enterprise", label: "Enterprise (7,500 photos)", y: 2999, m: 3299, units: 7500, breakeven: 10.9 },
        { name: "Enterprise", label: "Enterprise (10,000 photos)", y: 3999, m: 4199, units: 10000, breakeven: 11.4 }
      ],
      unit: "photos"
    }
  };

  // Not ranked against the two above: its free tier showed no staged render on
  // 10 December 2026 and no plan was bought, so credits per staged photo and the
  // output itself are unverified. The tier question is settled — HomeDesigns AI
  // support confirmed in writing on 10 December 2026 that Virtual Staging and
  // 3D Floorplans are Expert-only, and that a card line reading "Stage empty
  // rooms in one click" is the staging screen, not a plan inclusion. It is shown
  // as a priced alternative with those caveats, never as a pick.
  // Source: /posts/best-ai-virtual-staging-software/ (support reply, 10 Dec 2026).
  var HDA = {
    name: "HomeDesignsAI",
    checked: "10 December 2026",
    review: { label: "Six staging tools on one listing", href: "best-ai-virtual-staging-software/" },
    visit: "https://homedesigns.ai?fpr=minsu-0566a6",
    // y = yearly price per month (first-year discount; renewal price not printed)
    // staging = Virtual Staging and 3D Floorplans, Expert only (support, 10 Dec 2026)
    plans: [
      { name: "Standard", y: 9, m: 22, units: 100, staging: false },
      { name: "Pro", y: 11, m: 29, units: 1000, staging: false },
      { name: "Expert", y: 14, m: 37, units: 2000, staging: true }
    ],
    unit: "credits"
  };

  var MULTI_ANGLE_PAGE = 3; // Collov pricing page: AI multi-angle, credits per image
  var MULTI_ANGLE_TERMS = 20; // Collov terms: credits per image, three-image minimum

  /* ---------------------------------------------------------------- helpers */
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }

  function money(v) {
    if (v >= 100 || Math.round(v) === v) {
      return "$" + v.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
    }
    return "$" + v.toFixed(2);
  }

  function perPhoto(v) {
    return "$" + v.toFixed(2);
  }

  function link(base, item) {
    var a = el("a", null, item.label + " →");
    a.href = base + item.href;
    return a;
  }

  // Outbound button to the vendor's pricing page. Affiliate: rel="sponsored".
  function visitButton(tool, first) {
    var a = el("a", "btn calc-visit" + (first ? "" : " btn-ghost"), "See " + tool.name + " plans \u2197");
    a.href = tool.visit;
    a.target = "_blank";
    a.rel = "sponsored noopener";
    return a;
  }

  function read(form) {
    var photos = parseInt(form.querySelector("#calc-photos-num").value, 10);
    if (!isFinite(photos) || photos < 1) photos = 1;
    if (photos > 10000) photos = 10000;
    return {
      photos: photos,
      room: form.querySelector('input[name="room"]:checked').value,
      feature: form.querySelector('input[name="feature"]:checked').value,
      billing: form.querySelector('input[name="billing"]:checked').value
    };
  }

  /* ------------------------------------------------- shareable result URL */
  // ?photos=40&room=kitchen&feature=remove&billing=monthly reproduces a result.
  var CHOICES = ["room", "feature", "billing"];

  function applyQuery(form, range, num) {
    var q;
    try { q = new URLSearchParams(window.location.search); } catch (e) { return; }
    var p = parseInt(q.get("photos"), 10);
    if (isFinite(p) && p >= 1) {
      p = Math.min(p, 10000);
      num.value = String(p);
      range.value = String(Math.min(p, parseInt(range.max, 10)));
    }
    CHOICES.forEach(function (name) {
      var v = q.get(name);
      if (!v) return;
      var opt = form.querySelector('input[name="' + name + '"][value="' + v.replace(/[^a-z]/g, "") + '"]');
      if (opt) opt.checked = true;
    });
  }

  function shareUrl(input) {
    var q = "?photos=" + input.photos + "&room=" + input.room + "&feature=" + input.feature + "&billing=" + input.billing;
    return window.location.origin + window.location.pathname + q;
  }

  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
    return new Promise(function (resolve, reject) {
      var t = document.createElement("textarea");
      t.value = text;
      t.setAttribute("readonly", "");
      t.style.position = "fixed";
      t.style.opacity = "0";
      document.body.appendChild(t);
      t.select();
      try { document.execCommand("copy") ? resolve() : reject(new Error("copy failed")); }
      catch (e) { reject(e); }
      document.body.removeChild(t);
    });
  }

  /* ----------------------------------------------------------- calculators */
  function collov(input) {
    var t = TOOLS.collov;
    var b = input.billing === "yearly" ? "y" : "m";
    var advanced = input.feature === "advanced";
    var perImage = advanced ? MULTI_ANGLE_PAGE : 1;
    var need = input.photos * perImage;
    var minTier = advanced ? 2 : 1;
    var plan = null;
    for (var i = 0; i < t.plans.length; i++) {
      if (t.plans[i].tier >= minTier && t.plans[i].units >= need) {
        plan = t.plans[i];
        break;
      }
    }
    var top = t.plans[t.plans.length - 1];
    var extra = 0;
    if (!plan) {
      plan = top;
      extra = need - top.units;
    }
    var monthly = plan[b] + extra * t.addon[b];
    var res = {
      key: "collov",
      tool: t,
      ok: true,
      plan: plan,
      planLabel: plan.name + (extra ? " + " + extra.toLocaleString("en-US") + " add-on photos" : ""),
      monthly: monthly,
      yearlyTotal: b === "y" ? monthly * 12 : null,
      perPhoto: monthly / input.photos,
      capacity: plan.units + extra,
      used: need,
      unitLabel: perImage === 1 ? "credits (1 per photo)" : "credits (" + perImage + " per image)",
      notes: [],
      warnings: []
    };

    res.notes.push("One credit is one uploaded photo; it returns four renders, and re-running the same photo in another style is free.");
    if (extra) {
      res.notes.push("Above 526 credits only Enterprise can add photos: " + money(t.addon[b]) + " each " + (b === "y" ? "on yearly billing" : "month to month") + ". There is no overage pack below Enterprise.");
    }
    if (input.billing === "yearly") {
      res.notes.push("Yearly billing is " + money(plan.y) + "/mo, " + money(plan.y * 12) + " a year. Month to month, the same plan is " + money(plan.m) + ".");
    } else {
      res.notes.push("Month to month is " + money(plan.m) + "; billed yearly the same plan is " + money(plan.y) + "/mo (" + money(plan.y * 12) + " a year).");
    }

    // where the entry plan / free trial stops
    if (advanced) {
      res.warnings.push("Standard ($19) cannot do this: multi-angle staging and wall, floor, ceiling, countertop or cabinet finish changes start on Advanced ($49).");
      var termsNeed = Math.max(input.photos, 3) * MULTI_ANGLE_TERMS;
      var termsPlan = null;
      for (var j = 0; j < t.plans.length; j++) {
        if (t.plans[j].tier >= 2 && t.plans[j].units >= termsNeed) { termsPlan = t.plans[j]; break; }
      }
      res.warnings.push(
        "Multi-angle is two products. AI multi-angle (instant, from Advanced) is " + MULTI_ANGLE_PAGE +
        " credits per image, which is what the total above uses. Human-assisted multi-angle (from Premium, delivered in about 3 business days) is " +
        MULTI_ANGLE_TERMS + " credits per image with a three-image minimum — the only multi-angle price the terms name. At " +
        MULTI_ANGLE_TERMS + " credits, " + input.photos + " images need " + termsNeed.toLocaleString("en-US") + " credits — " +
        (termsPlan ? termsPlan.name + " (" + money(termsPlan[b]) + "/mo)." : "more than Enterprise's 526, so add-on photos on top.") +
        " Finish changes alone are not given a separate credit price."
      );
    } else if (input.photos > 60) {
      res.warnings.push("Standard's 60 credits do not cover " + input.photos + " photos, and there is no overage pack below Enterprise. For one busy month, upgrade that month and downgrade after.");
    }
    if (input.feature === "remove") {
      res.warnings.push("Furniture removal is on Standard. Adding or editing furniture beyond the removal tool starts on Advanced ($49).");
    }
    if (input.room === "kitchen") {
      res.warnings.push("Free trial: Kitchen and Bathroom are locked. Every paid plan includes all room types, so the first paid month is your kitchen test.");
      res.warnings.push("The furniture detector defaults to “Remove all items” and flagged built-in cabinets, the hood and the refrigerator as furniture in our test. Switch it off before you generate.");
    }
    res.warnings.push("Free trial: five photo credits — five uploads, four watermarked renders each — with Kitchen, Bathroom, Outdoor and Kids Room locked, two styles, no account or card needed.");
    res.warnings.push("Credits reset every month and do not roll over. Refund: within 7 days and 10 photo generations — four renders from one upload count as four. The trial allowance (5) and the refund limit (10 generations) are different numbers.");
    return res;
  }

  function vsai(input) {
    var t = TOOLS.vsai;
    var b = input.billing === "yearly" ? "y" : "m";
    var res = { key: "vsai", tool: t, notes: [], warnings: [] };

    if (input.feature === "advanced") {
      res.ok = false;
      res.reason = "Not sold on its plans. Virtual Staging AI lists no wall, floor, countertop or cabinet finish editing, and multi-angle (“multi-view”) exists only as an unpriced API type. Each extra angle you upload is a separate photo with its own furniture arrangement.";
      return res;
    }

    var plan = null;
    for (var i = 0; i < t.plans.length; i++) {
      if (t.plans[i].units >= input.photos) { plan = t.plans[i]; break; }
    }

    if (!plan) {
      // Above 10,000 photos the slider ends; the review quotes the top step only
      res.ok = true;
      res.quote = true;
      res.plan = t.plans[t.plans.length - 1];
      res.planLabel = "Enterprise, above the 10,000-photo step";
      res.monthly = null;
      res.notes.push("Enterprise slides from 150 to 10,000 photos a month, and 10,000 photos is the top step ($3,999/mo yearly, $4,199 month to month). Above that, ask the vendor for a quote.");
    } else {
      res.ok = true;
      res.plan = plan;
      res.planLabel = plan.label || plan.name;
      res.monthly = plan[b];
      res.yearlyTotal = b === "y" ? plan.y * 12 : null;
      res.perPhoto = plan[b] / input.photos;
      res.capacity = plan.units;
      res.used = input.photos;
      res.unitLabel = "photos (1 credit per upload)";
      if (plan.units > 150) {
        res.notes.push("Enterprise is a slider from 150 to 10,000 photos, and the slider sets the step: any month just over the last step pays for the whole next one. The steps, re-read on 10 December 2026: 500 photos at $229/mo yearly ($249 monthly), 1,000 at $439 ($499), 2,000 at $879 ($979), 5,000 at $1,999 ($2,299), 7,500 at $2,999 ($3,299); 10,000 is $3,999/mo yearly ($4,199 monthly).");
      }
      if (input.billing === "yearly") {
        res.notes.push("Yearly billing is " + money(plan.y) + "/mo, " + money(plan.y * 12) + " paid up front. Month to month, the same plan is " + money(plan.m) + ".");
      } else {
        res.notes.push("Month to month is " + money(plan.m) + "; yearly the same plan is " + money(plan.y) + "/mo, and it starts paying for itself after month " + plan.breakeven + ".");
      }
    }
    res.notes.push("One upload is one credit and returns several renders, but a second angle of the same room is a second upload.");

    if (input.photos > 6 && input.photos <= 60) {
      res.warnings.push("Basic ($16) covers only 6 photos a month. From 7 photos, Standard ($19, 20 photos) is the smallest plan that fits.");
    }
    if (input.billing === "yearly") {
      res.warnings.push("A yearly plan is a 12-month commitment: “Cancel anytime” stops renewal, with no refund for unused months.");
    }
    if (input.feature === "remove") {
      res.warnings.push("Furniture removal is on the paid plans, but a second removal of the same room is another upload and another credit.");
    }
    if (input.room === "kitchen") {
      res.warnings.push("No free demo since 9 December 2026: the no-account upload we used on 4 December had gone, and the site now leads to “Go to my photos”, which asks for an account. Paid plans list all room types.");
    }
    res.warnings.push("The free no-account upload stopped between 4 and 9 December 2026: on 4 December it returned three watermarked outputs; on 9 December the guest library was empty with no upload control. The first paid month is now the test.");
    res.warnings.push("Day-to-dusk and enhancement are a separate Image Editing subscription whose price is not published.");
    res.warnings.push("Credits do not roll over and there is no overage pack. Refund: within 7 days, and void once you upload 10 or more images.");
    return res;
  }

  /* ---------------------------------------------------------------- ranking */
  function rank(results) {
    var fit = results.filter(function (r) { return r.ok; });
    fit.sort(function (a, b) {
      if (a.monthly === null && b.monthly === null) return 0;
      if (a.monthly === null) return 1;
      if (b.monthly === null) return -1;
      if (a.monthly !== b.monthly) return a.monthly - b.monthly;
      return (b.capacity || 0) - (a.capacity || 0); // same price: more headroom first
    });
    return fit.slice(0, 2);
  }

  function why(r, input, other) {
    if (r.monthly === null) {
      return "Above 150 photos its price depends on the Enterprise slider; check it against the figure here.";
    }
    var s = "Covers " + input.photos.toLocaleString("en-US") + " photo" + (input.photos === 1 ? "" : "s") + " a month for " + money(r.monthly) + "/mo";
    if (other && other.monthly !== null && other.monthly !== undefined) {
      var diff = other.monthly - r.monthly;
      if (diff > 0) s += ", " + money(diff) + " less than " + other.tool.name;
      else if (diff === 0) {
        // Same price: say which way the allowance differs instead of claiming headroom both ways
        s += ", the same price as " + other.tool.name;
        if (r.capacity > other.capacity) s += " with more headroom (" + r.capacity + " " + r.tool.unit + ")";
        else if (r.capacity < other.capacity) s += " for fewer " + r.tool.unit + " (" + r.capacity + " " + r.tool.unit + ")";
      }
    } else if (other && other.monthly === null) {
      s += "; " + other.tool.name + " would need its Enterprise slider";
    }
    s += ".";
    if (input.feature === "advanced" && r.key === "collov") s = "The only one of the two that sells multi-angle staging and finish changes on a plan. " + s;
    return s;
  }

  /* -------------------------------------------------------------- rendering */
  function stat(label, value, sub) {
    var d = el("div", "calc-stat");
    d.appendChild(el("span", "calc-stat-label", label));
    d.appendChild(el("span", "calc-stat-value", value));
    if (sub) d.appendChild(el("span", "calc-stat-sub", sub));
    return d;
  }

  function toolCard(r, base) {
    var card = el("article", "calc-tool" + (r.ok ? "" : " is-out"));
    var head = el("div", "calc-tool-head");
    head.appendChild(el("h3", "calc-tool-name", r.tool.name));
    head.appendChild(el("span", "calc-tool-plan", r.ok ? r.planLabel : "Not available"));
    card.appendChild(head);

    if (!r.ok) {
      card.appendChild(el("p", "calc-tool-reason", r.reason));
    } else {
      var stats = el("div", "calc-stats");
      if (r.monthly === null) {
        stats.appendChild(stat("Monthly cost", "See slider", "from $79/mo yearly"));
        stats.appendChild(stat("Per photo", "$0.40–$0.53", "150 to 10,000 photos"));
      } else {
        stats.appendChild(stat("Monthly cost", money(r.monthly), r.yearlyTotal ? money(r.yearlyTotal) + " billed yearly" : "billed monthly"));
        stats.appendChild(stat("Per photo", perPhoto(r.perPhoto), "at your volume"));
        stats.appendChild(stat("Plan used", Math.min(100, Math.round((r.used / r.capacity) * 100)) + "%", r.used.toLocaleString("en-US") + " of " + r.capacity.toLocaleString("en-US") + " " + r.unitLabel));
      }
      card.appendChild(stats);
      if (r.monthly !== null && r.used / r.capacity < 0.5) {
        card.appendChild(el("p", "calc-tool-idle", "Over half this plan goes unused at your volume, and unused " + r.tool.unit + " expire at the end of the month."));
      }
      var ul = el("ul", "calc-notes");
      r.notes.forEach(function (n) { ul.appendChild(el("li", null, n)); });
      card.appendChild(ul);
    }

    if (r.warnings.length) {
      var w = el("div", "calc-warn");
      w.appendChild(el("p", "calc-warn-label", "Where the free tier or entry plan stops you"));
      var wl = el("ul");
      r.warnings.forEach(function (n) { wl.appendChild(el("li", null, n)); });
      w.appendChild(wl);
      card.appendChild(w);
    }

    var foot = el("p", "calc-tool-foot");
    foot.appendChild(el("span", null, "Prices checked " + r.tool.checked + ". "));
    foot.appendChild(link(base, r.tool.review));
    card.appendChild(foot);
    return card;
  }

  // Priced alternative, outside the ranking (see the HDA comment at the top).
  function altCard(input, base) {
    var b = input.billing === "yearly" ? "y" : "m";
    var plan = HDA.plans[HDA.plans.length - 1]; // staging is Expert-only
    var c = el("article", "calc-pick is-alt");
    c.appendChild(el("p", "calc-pick-rank", "Also worth pricing · not ranked"));
    if (input.photos <= plan.units) {
      c.appendChild(el("h2", "calc-pick-name", HDA.name + " — " + plan.name));
      c.appendChild(el("p", "calc-pick-price",
        money(plan[b]) + "/mo · " + plan.units.toLocaleString("en-US") + " credits · " +
        perPhoto(plan[b] / plan.units) + " a credit" + (b === "y" ? " (first-year price)" : "")));
    } else {
      c.appendChild(el("h2", "calc-pick-name", HDA.name));
      c.appendChild(el("p", "calc-pick-price", "Above its largest plan (" + plan.units.toLocaleString("en-US") + " credits)"));
    }
    c.appendChild(el("p", "calc-pick-why",
      "The widest toolkit in our six-tool test (redesign, declutter, material swap, video, floor plans). Virtual Staging and 3D Floorplans are Expert-only — its support confirmed in writing on " +
      HDA.checked + " that the “Stage empty rooms in one click” line on all three cards is the staging screen, not a plan inclusion — so staging starts at " +
      money(plan.m) + "/mo month to month (" + money(plan.y) + "/mo yearly), not the " + money(HDA.plans[0].m) + "/mo Standard card. Its free tier still showed no staged render that day, so how many credits one staged photo uses is unconfirmed: at one credit a photo, as a redesign is, that is " +
      perPhoto(plan[b] / plan.units) + " a photo. " +
      (b === "y" ? "The yearly price is a first-year discount and the renewal price is not printed. " : "") +
      "No render from us either, so treat its output as unverified."));
    var links = el("p", "calc-pick-links");
    links.appendChild(link(base, HDA.review));
    c.appendChild(links);
    var cta = el("p", "calc-pick-cta");
    cta.appendChild(visitButton(HDA, false));
    c.appendChild(cta);
    return c;
  }

  function render(root, input, base) {
    var results = [collov(input), vsai(input)];
    var picks = rank(results);

    var picksBox = root.querySelector("#calc-picks");
    var toolsBox = root.querySelector("#calc-tools");
    var summary = root.querySelector("#calc-summary");
    picksBox.textContent = "";
    toolsBox.textContent = "";

    summary.textContent =
      input.photos.toLocaleString("en-US") + " photo" + (input.photos === 1 ? "" : "s") + " a month · " +
      (input.room === "kitchen" ? "kitchen or bathroom" : "living room or bedroom") + " · " +
      { place: "furniture on an empty room", remove: "remove existing furniture", advanced: "multi-angle or finish changes" }[input.feature] + " · " +
      (input.billing === "yearly" ? "yearly subscription" : "pay monthly");

    picks.forEach(function (r, i) {
      var other = results.filter(function (x) { return x !== r && x.ok; })[0];
      var c = el("article", "calc-pick" + (i === 0 ? " is-first" : ""));
      c.appendChild(el("p", "calc-pick-rank", i === 0 ? "#1 pick" : "#2 pick"));
      c.appendChild(el("h2", "calc-pick-name", r.tool.name + " — " + r.planLabel));
      c.appendChild(el("p", "calc-pick-price", r.monthly === null ? "Price on the vendor's slider" : money(r.monthly) + "/mo · " + perPhoto(r.perPhoto) + " a photo"));
      c.appendChild(el("p", "calc-pick-why", why(r, input, other)));
      var links = el("p", "calc-pick-links");
      links.appendChild(link(base, r.tool.review));
      c.appendChild(links);
      var cta = el("p", "calc-pick-cta");
      cta.appendChild(visitButton(r.tool, i === 0));
      c.appendChild(cta);
      picksBox.appendChild(c);
    });

    var out = results.filter(function (r) { return !r.ok; });
    if (out.length) {
      out.forEach(function (r) {
        var c = el("article", "calc-pick is-out");
        c.appendChild(el("p", "calc-pick-rank", "Not a fit"));
        c.appendChild(el("h2", "calc-pick-name", r.tool.name));
        c.appendChild(el("p", "calc-pick-why", r.reason));
        var links = el("p", "calc-pick-links");
        links.appendChild(link(base, r.tool.review));
        c.appendChild(links);
        picksBox.appendChild(c);
      });
    }

    picksBox.appendChild(altCard(input, base));

    // The HomeDesignsAI card always carries a plan button, so the disclosure always shows.
    var disc = el("p", "calc-disclosure");
    disc.appendChild(document.createTextNode("Plan buttons are affiliate links: we may earn a commission at no extra cost to you, and it never changes the ranking. "));
    var d = el("a", null, "How we earn");
    d.href = root.getAttribute("data-disclosure") || "/affiliate-disclosure.html";
    disc.appendChild(d);
    picksBox.appendChild(disc);

    var cmp = el("p", "calc-compare");
    cmp.appendChild(el("span", null, "Same room, both tools: "));
    cmp.appendChild(link(base, COMPARE));
    picksBox.appendChild(cmp);

    results.forEach(function (r) { toolsBox.appendChild(toolCard(r, base)); });
  }

  /* ------------------------------------------------------------------ boot */
  function boot() {
    var root = document.getElementById("staging-calc");
    if (!root) return;
    var form = root.querySelector("form");
    var range = root.querySelector("#calc-photos");
    var num = root.querySelector("#calc-photos-num");
    var base = root.getAttribute("data-posts") || "/posts/";

    applyQuery(form, range, num);

    var touched = false;
    function update() {
      var input = read(form);
      render(root, input, base);
      // Keep the address bar in step once the visitor changes something (or
      // arrived with a shared link), so copying the URL also shares the result.
      if ((touched || window.location.search) && window.history && history.replaceState) {
        try { history.replaceState(null, "", shareUrl(input)); } catch (e) {}
      }
    }

    var shareBtn = root.querySelector("#calc-share");
    var shareStatus = root.querySelector("#calc-share-status");
    if (shareBtn) {
      shareBtn.hidden = false;
      shareBtn.addEventListener("click", function () {
        var url = shareUrl(read(form));
        copyText(url).then(function () {
          if (shareStatus) shareStatus.textContent = "Link copied. Anyone who opens it sees this result.";
        }, function () {
          if (shareStatus) shareStatus.textContent = url;
        });
        if (typeof window.gtag === "function") window.gtag("event", "calculator_share", { photos: read(form).photos });
      });
    }

    range.addEventListener("input", function () {
      num.value = range.value;
      update();
    });
    num.addEventListener("input", function () {
      var v = parseInt(num.value, 10);
      if (isFinite(v) && v >= 1) {
        range.value = String(Math.min(v, parseInt(range.max, 10)));
        update();
      }
    });
    num.addEventListener("change", function () {
      var v = parseInt(num.value, 10);
      if (!isFinite(v) || v < 1) v = 1;
      if (v > 10000) v = 10000;
      num.value = String(v);
      range.value = String(Math.min(v, parseInt(range.max, 10)));
      update();
    });
    form.addEventListener("change", function () { touched = true; update(); });
    form.addEventListener("input", function () { touched = true; }, true);
    form.addEventListener("submit", function (e) { e.preventDefault(); update(); });

    root.classList.add("is-ready");
    update();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
