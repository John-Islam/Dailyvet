// DailyVet multi-page JS (no SPA router)

(() => {
  'use strict';

  // -------- i18n --------
  const translations = {
    en: {
      heroTitle: "DailyVet: AI-Powered Veterinary Assistant",
      heroSubtitle: "Helping farmers care for their animals with AI.",
      tryNowBtn: "Try Now",
      introText: "DailyVet brings advanced AI to rural farmers, offering disease detection, feeding advice, and more.",
      demoTitle: "Live Demo Coming Soon!",
      demoSubtitle: "Experience the power of AI in animal care.",
      featuresTitle: "Our Features",
      featuresBackBtn: "Back",
      howTitle: "How DailyVet Works",
      howStep1: "Upload a photo or scan of your animal.",
      howStep2: "AI analyzes for diseases and health insights.",
      howStep3: "Get recommendations and alerts instantly.",
      howBackBtn: "Back",
      aboutTitle: "About DailyVet",
      aboutText: "DailyVet is dedicated to improving animal health in rural communities using AI technology.",
      aboutBackBtn: "Back",
    },
    bn: {
      heroTitle: "ডেইলি ভেট: এআই-চালিত পশুচিকিত্সা সহকারী",
      heroSubtitle: "কৃষকদের পশুদের যত্নে সহায়তা করে এআই-এর মাধ্যমে।",
      tryNowBtn: "এখনই চেষ্টা করুন",
      introText: "ডেইলি ভেট উন্নত এআই প্রযুক্তি নিয়ে এসেছে, যা গ্রামীণ কৃষকদের রোগ সনাক্তকরণ, খাদ্য পরামর্শ ইত্যাদি প্রদান করে।",
      demoTitle: "লাইভ ডেমো শীঘ্রই আসছে!",
      demoSubtitle: "পশু পরিচর্যায় এআই-এর শক্তি অনুভব করুন।",
      featuresTitle: "আমাদের বৈশিষ্ট্যসমূহ",
      featuresBackBtn: "ফিরে যান",
      howTitle: "ডেইলি ভেট কীভাবে কাজ করে",
      howStep1: "১. আপনার পশুর ছবি বা স্ক্যান আপলোড করুন।",
      howStep2: "২. এআই রোগ এবং স্বাস্থ্য তথ্য বিশ্লেষণ করে।",
      howStep3: "৩. পরামর্শ এবং সতর্কতা পান তাত্ক্ষণিকভাবে।",
      howBackBtn: "ফিরে যান",
      aboutTitle: "ডেইলি ভেট সম্পর্কে",
      aboutText: "ডেইলি ভেট গ্রামীণ সম্প্রদায়ের পশুস্বাস্থ্য উন্নত করার জন্য এআই প্রযুক্তি ব্যবহার করে।",
      aboutBackBtn: "ফিরে যান",
    },
  };

  const elementsMap = {
    heroTitle: document.getElementById("heroTitle"),
    heroSubtitle: document.getElementById("heroSubtitle"),
    tryNowBtn: document.getElementById("tryNowBtn"),
    introText: document.getElementById("introText"),
    demoTitle: document.getElementById("demoTitle"),
    demoSubtitle: document.getElementById("demoSubtitle"),
    featuresTitle: document.getElementById("featuresTitle"),
    featuresBackBtn: document.getElementById("featuresBackBtn"),
    howTitle: document.getElementById("howTitle"),
    howStep1: document.getElementById("howStep1"),
    howStep2: document.getElementById("howStep2"),
    howStep3: document.getElementById("howStep3"),
    howBackBtn: document.getElementById("howBackBtn"),
    aboutTitle: document.getElementById("aboutTitle"),
    aboutText: document.getElementById("aboutText"),
    aboutBackBtn: document.getElementById("aboutBackBtn"),
  };

  function changeLanguage() {
    const sel = document.getElementById("languageSelect");
    const lang = sel ? sel.value : "en";
    const t = translations[lang] || translations.en;
    for (const key in t) {
      if (Object.prototype.hasOwnProperty.call(t, key) && elementsMap[key]) {
        elementsMap[key].textContent = t[key];
      }
    }
    try { localStorage.setItem('dv_lang', lang); } catch {}
  }
  window.changeLanguage = changeLanguage;

  // -------- QR (works on both QR page and optional features preview) --------
  function refreshQR() {
    const img =
      document.getElementById("qrImage") ||      // QR page
      document.getElementById("qrFeatureImage"); // optional features preview
    if (img) img.src = "/api/qr-unique?ts=" + Date.now(); // cache-buster
  }
  window.refreshQR = refreshQR;

  // -------- Messenger --------
  async function sendMessage() {
    const input = document.getElementById("chatInput");
    const chatBox = document.getElementById("chatBox");
    if (!input || !chatBox) return;

    const text = (input.value || "").trim();
    if (!text) return;

    const me = document.createElement("div");
    me.className = "msg me";
    me.textContent = text;
    chatBox.appendChild(me);
    chatBox.scrollTop = chatBox.scrollHeight;
    input.value = "";

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text })
      });
      const data = await res.json();

      const them = document.createElement("div");
      them.className = "msg them";
      them.textContent = data.ok ? data.reply : "(Server error)";
      chatBox.appendChild(them);
      chatBox.scrollTop = chatBox.scrollHeight;
    } catch {
      const them = document.createElement("div");
      them.className = "msg them";
      them.textContent = "(Couldn’t reach server)";
      chatBox.appendChild(them);
      chatBox.scrollTop = chatBox.scrollHeight;
    }
  }
  window.sendMessage = sendMessage;

  // -------- Feeding advisor --------
  async function calculateFeed() {
    const animal    = document.getElementById("animalType")?.value;
    const ageVal    = document.getElementById("age")?.value;
    const weightVal = document.getElementById("weight")?.value;
    const activity  = document.getElementById("activity")?.value || "Low";
    const resultDiv = document.getElementById("feedingResult");

    if (!animal || ageVal === "" || weightVal === "" || !resultDiv) return;

    const age = parseFloat(ageVal);
    const weight = parseFloat(weightVal);
    if (isNaN(age) || isNaN(weight)) {
      resultDiv.textContent = "Please fill all fields correctly.";
      return;
    }

    try {
      const res = await fetch("/api/feeding", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ animal, age, weight, activity })
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "Server error");
      resultDiv.textContent =
        `Recommended daily feed for ${data.animal}: ${data.recommended_kg.toFixed(2)} kg.`;
    } catch (e) {
      resultDiv.textContent = "Error calculating feed. Please try again.";
      console.error(e);
    }
  }
  window.calculateFeed = calculateFeed;

 // -------- Theme (data-theme + checkbox switch) --------
(function initTheme() {
  const root = document.documentElement;               // <html>
  const switchEl = document.getElementById('themeSwitch');

  // Decide initial theme: saved -> system -> light
  const saved = (() => {
    try { return localStorage.getItem('dv-theme'); } catch { return null; }
  })();

  const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  const initialTheme = saved || (prefersDark ? 'dark' : 'light');

  applyTheme(initialTheme);

  // Reflect initial state in the checkbox
  if (switchEl) switchEl.checked = (initialTheme === 'dark');

  // Toggle on change
  if (switchEl) {
    switchEl.addEventListener('change', () => {
      const next = switchEl.checked ? 'dark' : 'light';
      applyTheme(next);
      try { localStorage.setItem('dv-theme', next); } catch {}
    });
  }

  // Helper
  function applyTheme(mode) {
    if (mode === 'dark') root.setAttribute('data-theme', 'dark');
    else root.removeAttribute('data-theme'); // light default
  }
})();


  // -------- Copilot-style spotlight (Home only) --------
  (function initSpotlight() {
    const hero = document.querySelector('.copilot-hero');
    const spot = document.querySelector('.copilot-spotlight');
    if (!hero || !spot) return;
    function move(e) {
      const r = hero.getBoundingClientRect();
      const x = ((e.clientX - r.left) / r.width) * 100;
      const y = ((e.clientY - r.top) / r.height) * 100;
      spot.style.setProperty('--mx', x + '%');
      spot.style.setProperty('--my', y + '%');
    }
    hero.addEventListener('mousemove', move);
    hero.addEventListener('touchmove', (e) => {
      const t = e.touches[0]; if (!t) return;
      move({ clientX: t.clientX, clientY: t.clientY });
    }, { passive: true });
  })();

  // -------- Init (per page) --------
  window.addEventListener("load", () => {
    // Language
    const sel = document.getElementById("languageSelect");
    try {
      const savedLang = localStorage.getItem('dv_lang') || 'en';
      if (sel) sel.value = savedLang;
    } catch { if (sel) sel.value = 'en'; }
    changeLanguage();
    if (sel) sel.addEventListener("change", changeLanguage);

    // QR page: auto-refresh on load + wire the button
    const qrBtn = document.getElementById("refreshQrBtn");
    const qrImg = document.getElementById("qrImage");
    if (qrImg) refreshQR();                 // ensure cache-busted image initially
    if (qrBtn) qrBtn.addEventListener("click", refreshQR);

    // (Optional) If you keep a features preview image, you can prefill it:
    // const preview = document.getElementById("qrFeatureImage");
    // if (preview) refreshQR();
  });

})();
