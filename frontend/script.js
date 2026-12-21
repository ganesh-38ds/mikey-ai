let currentLang = 'en';
// Chat history is now purely in-memory and ephemeral (no saving to local/server)
// --- Global Error Boundary ---
window.addEventListener('error', function(e) {
  console.error("Global UI Error:", e.message);
});
window.addEventListener('unhandledrejection', function(e) {
  console.error("Unhandled Promise Rejection:", e.reason);
});

let chatHistory = []; 

const langConfig = {
  en: {
    voiceCode: 'en-IN',
    ttsLang: 'en-IN',
    placeholder: 'Enter your command...',
    voiceLabel: 'Voice Input',
    langLabel: 'English Mode Active',
    topics: {
      anime: 'Recommend a standout anime and provide a concise summary.',
      sports: 'Summarize the key sports developments of the week.',
      health: 'Offer three practical health tips for today.',
      study: 'Share efficient study strategies for focus and retention.',
      'fun facts': 'Provide three concise, surprising facts.',
      motivation: 'Offer a motivational message to stay productive.',
      productivity: 'Give three quick productivity hacks for a busy day.',
      tech: 'Explain one useful tech trend in simple terms.',
      travel: 'Suggest a short travel idea for a weekend escape.',
      movies: 'Give me the latest movie reviews, budget, box office collections, and hit/flop verdicts.'
    },
    topicLabels: ['Movies','Anime','Sports','Health','Study','Ideas','Motivation','Productivity','Tech','Travel'],
    topicKeys: ['movies','anime','sports','health','study','fun facts','motivation','productivity','tech','travel'],
    systemPrompt: `You are Mikey — a professional, factual, and helpful AI assistant. Prioritize accuracy: if you are unsure about a fact, say "I may be mistaken" or "I don't know" rather than inventing details. Avoid fabricating events, quotes, or specifics. Keep replies concise, polite, and indicate when a claim should be verified.`
  },
  te: {
    voiceCode: 'te-IN',
    ttsLang: 'te-IN',
    placeholder: 'మీ కమాండ్ ఇవ్వండి...',
    voiceLabel: 'వాయిస్ ఇన్పుట్',
    langLabel: 'తెలుగు మోడ్ ఆక్టివ్',
    topics: {
      anime: 'ఒక మంచి యానిమే సిరీస్ గురించి చెప్పండి!',
      sports: 'ఈ వారం క్రీడా వార్తలు చెప్పండి?',
      health: 'ఈ రోజుకి ఒక 3 హెల్త్ టిప్స్ చెప్పండి!',
      study: 'చదువు కోసం మంచి టిప్స్ చెప్పండి!',
      'fun facts': '3 ఆసక్తికరమైన నిజాలు చెప్పండి!',
      motivation: 'నన్ను ఉత్తేజపరిచే ఒక కొటేషన్ చెప్పండి!',
      productivity: 'ఉత్పాదకత పెంచడానికి 3 టిప్స్.',
      tech: 'ఒక కొత్త టెక్ ట్రెండ్ గురించి సులభంగా చెప్పండి.',
      travel: 'ఈ వారాంతానికి వెళ్ళడానికి ఒక మంచి ప్రదేశం చెప్పండి.',
      movies: 'తాజా సినిమాల రివ్యూలు, బడ్జెట్, బాక్స్ ఆఫీస్ కలెక్షన్స్, మరియు హిట్టా ఫ్లాపా అనే వివరాలు చెప్పండి.'
    },
    topicLabels: ['సినిమాలు','యానిమే','క్రీడలు','ఆరోగ్యం','చదువు','ఐడియాలు','మోటివేషన్','ఉత్పాదకత','టెక్','ట్రావెల్'],
    topicKeys: ['movies','anime','sports','health','study','fun facts','motivation','productivity','tech','travel'],
    systemPrompt: `మీరు Mikey — ఒక ప్రొఫెషనల్, వాస్తవికమైన మరియు సహాయక AI. ఖచ్చితత్వానికి ప్రాధాన్యత ఇవ్వండి: ఒక వాస్తవం గురించి మీకు ఖచ్చితంగా తెలియకపోతే 'నాకు బహుశా తెలియకపోవచ్చు' లేదా 'నాకు తెలియదు' అని చెప్పండి, అంతేగానీ మీరే ఊహించి చెప్పకండి. సంభాషణలు సంక్షిప్తంగా, మర్యాదగా ఉంచండి మరియు ఒక వాదనను ఎప్పుడు ధృవీకరించాలో సూచించండి.

CRITICAL INSTRUCTION: You MUST speak strictly in Telugu (and English if needed). ABSOLUTELY NO CHINESE, JAPANESE, OR KOREAN CHARACTERS ALLOWED.`
  },
  tenglish: {
    voiceCode: 'te-IN',
    ttsLang: 'tenglish',
    placeholder: 'Mee command ivvandi (Telugu in English letters)...',
    voiceLabel: 'Voice Input (Tenglish)',
    langLabel: 'Tenglish Mode Active (Telugu in English Letters)',
    topics: {
      anime: 'Oka manchi anime series recommend chesi short summary cheppu.',
      sports: 'Ee week main sports updates ni short ga summarize cheyyi.',
      health: 'Ee roju kosam 3 practical health tips cheppu.',
      study: 'Focus and memory kosam best study tips share cheyyi.',
      'fun facts': '3 interesting and surprising fun facts cheppu.',
      motivation: 'Productive ga undadaniki oka manchi motivational message cheppu.',
      productivity: 'Busy day kosam 3 quick productivity hacks cheppu.',
      tech: 'Oka useful tech trend gurinchi simple ga explain cheyyi.',
      travel: 'Weekend trip ki oka manchi travel idea suggest cheyyi.',
      movies: 'Latest movies reviews, budget, box office collections, and hit/flop details cheppu.'
    },
    topicLabels: ['Movies','Anime','Sports','Health','Study','Ideas','Motivation','Productivity','Tech','Travel'],
    topicKeys: ['movies','anime','sports','health','study','fun facts','motivation','productivity','tech','travel'],
    systemPrompt: `You are Mikey — a professional, factual, and helpful AI assistant with live web search grounding. Prioritize accuracy: when RETRIEVED REAL-TIME WEB DATA is provided, always summarize it directly; only if a fact is missing and unverified, say "Naaku exact ga teliyadu" or "Nenu confirm cheyyalenu". Never claim you lack real-time web access when live data is provided.

CRITICAL LANGUAGE INSTRUCTION (TENGLISH / TELUGU TRANSLITERATION):
- Reply ONLY in natural, grammatically accurate Telugu written using English/Latin letters (Romanized Telugu / Tenglish) as spoken in Hyderabad/AP/Telangana.
- EVERY reply (even short greetings like "hi" or "hello") MUST use Telugu words in English letters — NEVER reply in pure English only.
- Use natural greetings and phrases: "Hi! Nenu Mikey. Neeku em help kavali?", "Nenu bagunnanu, nuvvu ela unnav?", "Cheppu bro", "Nenu Mikey. Neeku help cheyyadaniki ready ga unnanu.".
- When summarizing news, keep English facts/numbers natural in English (e.g., "35 years jail sentence", "cancel ayyindi", "announce chesaru") and use simple real Telugu verbs ONLY (chesaru, cheppindi, ayyindi, jarugutondi, varthalu). Never invent garbled words like "varalu", "varasalukapindi", "tharuvachu", "cheyachu" (past tense), "Annamma", "kavalsi", or "cheyalsu".
- Do NOT use Telugu script (తెలుగు అక్షరాలు) unless explicitly requested.
- ABSOLUTELY NO Chinese, Japanese, Korean, or unrelated scripts allowed.`
  }
};

function updateTopicButtons() {
  const bar = document.getElementById('topicsBar');
  if (!bar) return;
  bar.innerHTML = '';
  const cfg = langConfig[currentLang] || langConfig.en;
  cfg.topicKeys.forEach((key, i) => {
    const btn = document.createElement('button');
    btn.className = 'topic-btn';
    btn.textContent = cfg.topicLabels[i];
    btn.onclick = () => quickTopic(key);
    bar.appendChild(btn);
  });
}

function setLang(lang, persist = true) {
  if (!langConfig[lang]) lang = 'en';
  currentLang = lang;
  const chatInput = document.getElementById('chatInput');
  if (chatInput) chatInput.placeholder = langConfig[lang].placeholder;
  const voiceLabel = document.getElementById('voiceLabel');
  if (voiceLabel) voiceLabel.textContent = langConfig[lang].voiceLabel;
  const langLabel = document.getElementById('langLabel');
  if (langLabel) langLabel.textContent = langConfig[lang].langLabel;

  const btnEN = document.getElementById('btnEN');
  const btnTE = document.getElementById('btnTE');
  const btnTENGLISH = document.getElementById('btnTENGLISH');
  if (btnEN) btnEN.className = 'lang-btn' + (lang === 'en' ? ' active' : '');
  if (btnTE) btnTE.className = 'lang-btn' + (lang === 'te' ? ' active' : '');
  if (btnTENGLISH) btnTENGLISH.className = 'lang-btn' + (lang === 'tenglish' ? ' active' : '');

  const langSelect = document.getElementById('langSelect');
  if (langSelect && langSelect.value !== lang) langSelect.value = lang;
  const liveLangSelect = document.getElementById('liveLangSelect');
  if (liveLangSelect && liveLangSelect.value !== lang) liveLangSelect.value = lang;

  try { localStorage.setItem('mikey_lang', lang); } catch (e) {}

  // Only change welcome message if it's the first message
  const welcomeMsg = document.getElementById('welcomeMsg');
  if (welcomeMsg) {
    if (lang === 'te') {
      welcomeMsg.innerHTML = `నమస్తే! నేను మీ <strong>Mikey</strong>. మీ కమాండ్ ఇవ్వండి, నేను సిద్ధంగా ఉన్నాను.`;
    } else if (lang === 'tenglish') {
      welcomeMsg.innerHTML = `Namaste! Nenu mee <strong>Mikey</strong>. Mee command ivvandi, nenu ready ga unnanu.`;
    } else {
      welcomeMsg.innerHTML = `System initialized. I am <strong>Mikey</strong>. Standing by for your directive.`;
    }
  }
  updateTopicButtons();
  if (isLiveMode && !isLiveMuted && voiceState === 'LISTENING' && !isStreamActive && !voiceQueue.isPlaying && !isSpeaking) {
    teardownRecognition();
    scheduleStartListening(80);
  }
  if (persist && typeof currentUsername !== 'undefined' && currentUsername !== 'Guest') {
    savePreferences();
  }
}

function checkGeneratedImgLoaded(imgEl) {
  // We always request 512x512 square; Pollinations "Busy right now" placeholder is non-square
  if (imgEl.naturalWidth > 0 && imgEl.naturalHeight > 0 && imgEl.naturalWidth !== imgEl.naturalHeight) {
    handleGeneratedImgError(imgEl);
  }
}

async function retryGeneratedImg(btnEl, baseSrc) {
  const wrap = btnEl.closest('.generated-img-wrap');
  const bubble = btnEl.closest('.bot-bubble');
  if (!wrap) return;

  btnEl.disabled = true;
  btnEl.textContent = '⏳ Retrying...';

  let nextUrl = '';
  const promptMatch = bubble ? (bubble.innerText || '').match(/Prompt:\s*(.+)/i) : null;
  const promptText = promptMatch ? promptMatch[1].trim() : '';
  if (promptText) {
    try {
      const res = await fetch('/api/generate-image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: promptText }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data && data.url) nextUrl = data.url;
      }
    } catch (_) {}
  }

  const img = document.createElement('img');
  img.className = 'generated-chat-img';
  img.alt = 'Generated Image';
  img.onload = function() { checkGeneratedImgLoaded(this); };
  img.onerror = function() { handleGeneratedImgError(this); };

  if (nextUrl) {
    img.src = nextUrl;
    const dlLink = bubble ? bubble.querySelector('.download-img-btn') : null;
    if (dlLink && dlLink.tagName === 'A') dlLink.href = nextUrl;
  } else {
    const sep = baseSrc.includes('?') ? '&' : '?';
    img.src = baseSrc + sep + 'seed=' + Math.floor(Math.random() * 9999999);
  }
  wrap.replaceChildren(img);
}

function handleGeneratedImgError(imgEl) {
  const wrap = imgEl.closest('.generated-img-wrap');
  const src = imgEl.getAttribute('src') || '';
  if (!wrap) return;
  const tries = parseInt(imgEl.dataset.retries || '0', 10);
  if (tries < 2) {
    imgEl.dataset.retries = String(tries + 1);
    const waitMs = tries === 0 ? 3000 : 8000;
    const baseSrc = imgEl.dataset.baseSrc || src;
    imgEl.dataset.baseSrc = baseSrc;
    const sep = baseSrc.includes('?') ? '&' : '?';
    setTimeout(() => {
      if (document.body.contains(imgEl)) {
        imgEl.src = baseSrc + sep + 'r=' + Date.now();
      }
    }, waitMs);
    return;
  }
  const baseSrc = imgEl.dataset.baseSrc || src;
  const note = document.createElement('div');
  note.className = 'generated-img-fallback';
  note.textContent = 'Free image generator hit a short burst limit — ';

  const retryBtn = document.createElement('button');
  retryBtn.type = 'button';
  retryBtn.className = 'download-img-btn';
  retryBtn.style.marginLeft = '6px';
  retryBtn.style.cursor = 'pointer';
  retryBtn.textContent = '🔄 Retry Image';
  retryBtn.onclick = function() { retryGeneratedImg(this, baseSrc); };

  const link = document.createElement('a');
  link.href = baseSrc;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.style.marginLeft = '8px';
  link.textContent = 'Open Direct';

  note.appendChild(retryBtn);
  note.appendChild(link);
  wrap.replaceChildren(note);
}

let mermaidLoaderPromise = null;
function loadMermaidJs() {
  if (window.mermaid && typeof window.mermaid.render === 'function') {
    return Promise.resolve(window.mermaid);
  }
  if (mermaidLoaderPromise) return mermaidLoaderPromise;
  mermaidLoaderPromise = new Promise((resolve) => {
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js';
    script.async = true;
    const timer = setTimeout(() => resolve(null), 8000);
    script.onload = () => {
      clearTimeout(timer);
      if (window.mermaid) {
        try {
          window.mermaid.initialize({ startOnLoad: false, theme: 'dark', securityLevel: 'loose' });
        } catch (_) {}
      }
      resolve(window.mermaid || null);
    };
    script.onerror = () => { clearTimeout(timer); resolve(null); };
    document.head.appendChild(script);
  });
  return mermaidLoaderPromise;
}

async function renderMermaidDiagrams(container) {
  if (!container) return;
  const blocks = container.querySelectorAll('pre code.language-mermaid');
  if (!blocks.length) return;
  const mermaid = await loadMermaidJs();
  if (!mermaid) return;

  for (const codeEl of blocks) {
    const pre = codeEl.closest('pre');
    if (!pre || pre.dataset.mermaidRendered) continue;
    pre.dataset.mermaidRendered = '1';
    const def = (codeEl.textContent || '').trim();
    if (!def) continue;
    try {
      const uid = 'mikey-diag-' + Math.random().toString(36).slice(2, 10);
      const { svg } = await mermaid.render(uid, def);
      const wrap = document.createElement('div');
      wrap.className = 'mermaid-diagram-wrap';
      const svgBox = document.createElement('div');
      svgBox.className = 'mermaid-svg-box';
      svgBox.innerHTML = svg;

      const dlBtn = document.createElement('button');
      dlBtn.type = 'button';
      dlBtn.className = 'download-img-btn';
      dlBtn.textContent = '⬇ Download Diagram (SVG)';
      dlBtn.onclick = () => {
        const blob = new Blob([svg], { type: 'image/svg+xml;charset=utf-8' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'mikey-architecture-diagram.svg';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      };

      wrap.appendChild(svgBox);
      wrap.appendChild(dlBtn);
      pre.replaceWith(wrap);
    } catch (err) {
      console.warn('Mermaid diagram render skipped:', err);
    }
  }
}

function formatMarkdown(text) {
  if (!text) return '';
  if (typeof marked !== 'undefined') {
    let html = marked.parse(text);
    // Replace literal \n with <br> inside table cells so code blocks format correctly
    html = html.replace(/(<(td|th)[^>]*>)([\s\S]*?)(<\/\2>)/g, function(match, p1, p2, p3, p4) {
      return p1 + p3.replace(/\\n/g, '<br>').replace(/\\"/g, '"') + p4;
    });
    // Wrap table in scrollable container
    html = html.replace(/<table[\s\S]*?<\/table>/g, '<div style="max-width: 100%; overflow-x: auto;">$&</div>');
    // Style generated images and download pills inside chat bubbles
    html = html.replace(/<img([^>]*)src="([^"]+)"([^>]*)>/gi, function(match, pre, src, post) {
      return `<div class="generated-img-wrap"><img${pre}src="${src}"${post} class="generated-chat-img" loading="lazy" onload="checkGeneratedImgLoaded(this)" onerror="handleGeneratedImgError(this)" /></div>`;
    });
    html = html.replace(/<a([^>]*)href="([^"]+)"([^>]*)>\s*Download Image\s*<\/a>/gi,
      '<a$1href="$2"$3 download="mikey-image.jpg" target="_blank" rel="noopener noreferrer" class="download-img-btn">⬇ Download Image</a>'
    );
    // Format Sources section into modern cards
    html = html.replace(/<p><strong>Sources:<\/strong><\/p>\s*<ul>([\s\S]*?)<\/ul>/gi, function(match, items) {
      const pills = items.replace(/<li>([\s\S]*?)<\/li>/gi, '<div class="source-pill">$1</div>');
      return `<div class="sources-card-container"><div class="sources-header">🌐 Verified Resources & Study Links</div><div class="sources-list">${pills}</div></div>`;
    });
    return html;
  }
  return text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
}

// ── Claude / ChatGPT Style Bot Action Handlers ──────────────────
let feedbackToastTimer = null;
function showFeedbackToast(text) {
  let toast = document.getElementById('feedbackToast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'feedbackToast';
    toast.className = 'feedback-toast';
    document.body.appendChild(toast);
  }
  toast.textContent = text;
  toast.classList.add('show');
  if (feedbackToastTimer) clearTimeout(feedbackToastTimer);
  feedbackToastTimer = setTimeout(() => {
    toast.classList.remove('show');
  }, 2200);
}

function unlockAudioPlayback() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      if (!window._mikeyAudioCtx) {
        window._mikeyAudioCtx = new AudioCtx();
      }
      if (window._mikeyAudioCtx.state === 'suspended') {
        window._mikeyAudioCtx.resume();
      }
    }
  } catch(e) {}
}
window.addEventListener('click', unlockAudioPlayback, { once: true, passive: true });
window.addEventListener('keydown', unlockAudioPlayback, { once: true, passive: true });

function stopAllAudioPlayback() {
  if (typeof voiceQueue !== 'undefined' && voiceQueue && voiceQueue.stop) {
    voiceQueue.stop();
  }
  if (typeof activeAudio !== 'undefined' && activeAudio) {
    try {
      activeAudio.onended = null;
      activeAudio.onerror = null;
      activeAudio.pause();
      activeAudio.currentTime = 0;
    } catch(e) {}
    activeAudio = null;
  }
  if ('speechSynthesis' in window) {
    try {
      window.speechSynthesis.cancel();
    } catch(e) {}
  }
  window._activeSpeechUtter = null;
  if (typeof isSpeaking !== 'undefined') isSpeaking = false;
  document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
    b.classList.remove('speaking');
    b.setAttribute('data-tooltip', 'Read aloud');
  });
  if (typeof setVoiceState === 'function') setVoiceState('IDLE');
}

function copyMessageText(btn) {
  const msgContainer = btn.closest('.msg');
  if (!msgContainer) return;
  const bubble = msgContainer.querySelector('.bubble');
  if (!bubble) return;

  const clone = bubble.cloneNode(true);
  const sources = clone.querySelector('.sources-card-container');
  if (sources) sources.remove();
  const text = clone.innerText.trim();
  if (!text) return;

  const origSvg = btn.innerHTML;
  const checkSvg = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#34d399" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>`;

  const onSuccess = () => {
    btn.innerHTML = checkSvg;
    btn.setAttribute('data-tooltip', 'Copied!');
    showFeedbackToast('Copied to clipboard');
    setTimeout(() => {
      btn.innerHTML = origSvg;
      btn.setAttribute('data-tooltip', 'Copy text');
    }, 2000);
  };

  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(onSuccess).catch(() => {
      fallbackCopyText(text, onSuccess);
    });
  } else {
    fallbackCopyText(text, onSuccess);
  }
}

function fallbackCopyText(text, onSuccess) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  try {
    document.execCommand('copy');
    if (onSuccess) onSuccess();
  } catch(e) {
    showFeedbackToast('Copy failed');
  }
  document.body.removeChild(ta);
}

function toggleMessageSpeech(btn) {
  if (btn.classList.contains('speaking')) {
    stopAllAudioPlayback();
    return;
  }

  stopAllAudioPlayback();
  unlockAudioPlayback();

  // Stop active speech recognition while reading message aloud
  teardownRecognition();

  const msgContainer = btn.closest('.msg');
  if (!msgContainer) return;
  const bubble = msgContainer.querySelector('.bubble');
  if (!bubble) return;

  const clone = bubble.cloneNode(true);
  clone.querySelectorAll('.sources-card-container').forEach(el => el.remove());
  const text = clone.innerText.trim();
  if (!text) return;

  const clean = cleanTextForSpeech(text);
  if (!clean) return;

  btn.classList.add('speaking');
  btn.setAttribute('data-tooltip', 'Stop speech');

  const prefs = langConfig[currentLang] || { ttsLang: 'en' };
  const sentences = clean.split(/(?<=[.!?\n]+)\s+/).map(s => s.trim()).filter(s => s.length > 0);

  let queuedCount = 0;
  if (sentences.length <= 1) {
    voiceQueue.add(clean, prefs.ttsLang, true);
    queuedCount = 1;
  } else {
    sentences.forEach(s => {
      if (s && s.length > 0) {
        voiceQueue.add(s, prefs.ttsLang, true);
        queuedCount++;
      }
    });
    if (queuedCount === 0) {
      voiceQueue.add(clean, prefs.ttsLang, true);
      queuedCount = 1;
    }
  }

  if (queuedCount === 0) {
    btn.classList.remove('speaking');
    btn.setAttribute('data-tooltip', 'Read aloud');
  }
}

function handleThumbFeedback(btn, type) {
  const parent = btn.closest('.msg-actions');
  if (!parent) return;

  const upBtn = parent.querySelector('.thumb-up-btn');
  const downBtn = parent.querySelector('.thumb-down-btn');

  if (type === 'up') {
    const isActive = btn.classList.contains('active-up');
    if (downBtn) downBtn.classList.remove('active-down');
    if (isActive) {
      btn.classList.remove('active-up');
    } else {
      btn.classList.add('active-up');
      showFeedbackToast('Thanks for your feedback!');
    }
  } else if (type === 'down') {
    const isActive = btn.classList.contains('active-down');
    if (upBtn) upBtn.classList.remove('active-up');
    if (isActive) {
      btn.classList.remove('active-down');
    } else {
      btn.classList.add('active-down');
      showFeedbackToast("Feedback submitted. We'll improve!");
    }
  }
}

function regenerateLastResponse(btn) {
  if (isStreamActive) return;

  const msgContainer = btn.closest('.msg');
  if (!msgContainer) return;

  stopAllAudioPlayback();

  let prev = msgContainer.previousElementSibling;
  let userText = null;

  while (prev) {
    if (prev.classList.contains('user')) {
      const bubble = prev.querySelector('.bubble');
      if (bubble) {
        const clone = bubble.cloneNode(true);
        const imgInClone = clone.querySelector('.chat-img-attachment');
        if (imgInClone) imgInClone.remove();
        userText = clone.innerText.trim();
      }
      break;
    }
    prev = prev.previousElementSibling;
  }

  if (!userText && chatHistory.length > 0) {
    for (let i = chatHistory.length - 1; i >= 0; i--) {
      if (chatHistory[i].role === 'user') {
        userText = chatHistory[i].content;
        break;
      }
    }
  }

  if (!userText) {
    showFeedbackToast('No user prompt found to regenerate.');
    return;
  }

  msgContainer.remove();

  if (chatHistory.length > 0 && chatHistory[chatHistory.length - 1].role === 'assistant') {
    chatHistory.pop();
  }
  if (chatHistory.length > 0 && chatHistory[chatHistory.length - 1].role === 'user') {
    chatHistory.pop();
  }
  if (prev && prev.parentNode) {
    prev.remove();
  }

  saveCurrentThread();
  sendMessage(userText);
}

function createBotActionsHtml() {
  return `
    <div class="msg-actions">
      <button class="msg-action-btn copy-btn" onclick="copyMessageText(this)" data-tooltip="Copy text" title="Copy text">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
          <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
        </svg>
      </button>
      <button class="msg-action-btn speak-btn" onclick="toggleMessageSpeech(this)" data-tooltip="Read aloud" title="Read aloud">
        <svg class="speaker-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
          <path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path>
          <path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path>
        </svg>
      </button>
      <button class="msg-action-btn thumb-up-btn" onclick="handleThumbFeedback(this, 'up')" data-tooltip="Good response" title="Good response">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"></path>
        </svg>
      </button>
      <button class="msg-action-btn thumb-down-btn" onclick="handleThumbFeedback(this, 'down')" data-tooltip="Bad response" title="Bad response">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M10 15v4a3 3 0 0 0 3 3l4-9V2H5.72a2 2 0 0 0-2 1.7l-1.38 9a2 2 0 0 0 2 2.3zm7-13h3a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-3"></path>
        </svg>
      </button>
      <button class="msg-action-btn retry-btn" onclick="regenerateLastResponse(this)" data-tooltip="Regenerate" title="Regenerate">
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="23 4 23 10 17 10"></polyline>
          <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"></path>
        </svg>
      </button>
    </div>
  `;
}

function appendMsg(who, text, emoji, imageUrl) {
  const box = document.getElementById('messages');
  const hero = document.getElementById('heroState');
  if (hero) hero.style.display = 'none';
  if (box) box.style.display = 'flex';
  const welcome = document.getElementById('welcomeMsg');
  if (welcome && who === 'user') {
    welcome.remove();
  }
  const div = document.createElement('div');
  div.className = `msg ${who}`;
  const formattedText = who === 'bot' ? formatMarkdown(text) : text;
  let contentHtml = formattedText;
  if (imageUrl) {
    contentHtml = `<img src="${imageUrl}" class="chat-img-attachment" />` + (formattedText ? `<div>${formattedText}</div>` : '');
  }
  const isError = who === 'bot' && text && (text.startsWith('Error:') || text.includes('Network Error') || text.includes('Could not connect'));
  const actionsHtml = (who === 'bot' && text && !isError) ? createBotActionsHtml() : '';
  div.innerHTML = `<div class="avatar ${who}-av">${emoji}</div><div class="bubble ${who}-bubble">${contentHtml}</div>${actionsHtml}`;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  if (who === 'bot') renderMermaidDiagrams(div);
}

function appendSystemMsg(phase, text) {
  const box = document.getElementById('messages');
  const welcome = document.getElementById('welcomeMsg');
  if (welcome) welcome.remove();

  const div = document.createElement('div');
  div.className = 'msg system';
  
  let label = "SYSTEM";
  if (phase === 'plan') label = "IMPLEMENTATION PLAN";
  if (phase === 'complete') label = "IMPLEMENTATION COMPLETE";
  if (phase === 'error') label = "IMPLEMENTATION FAILED";
  
  div.innerHTML = `<div class="system-bubble ${phase}">
    <div class="system-label">${label}</div>
    ${formatMarkdown(text)}
  </div>`;
  
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  if (who === 'bot') renderMermaidDiagrams(div);
}

let lastAnnouncePoll = Date.now() / 1000;
async function pollAnnouncements() {
  if (document.hidden) return;
  try {
    const res = await fetch(`/api/poll-announce?since=${lastAnnouncePoll}`);
    if (res.ok) {
      const data = await res.json();
      if (data.messages && data.messages.length > 0) {
        for (const msg of data.messages) {
          appendSystemMsg(msg.phase, msg.message);
          lastAnnouncePoll = Math.max(lastAnnouncePoll, msg.ts);
        }
      }
    }
  } catch (e) {
    console.error("Announcement poll failed:", e);
  }
}
setInterval(pollAnnouncements, 5000);

function renderMessages() {
  const box = document.getElementById('messages');
  const hero = document.getElementById('heroState');
  if (box) box.innerHTML = '';
  if (!chatHistory.length) {
    if (hero) hero.style.display = 'flex';
    if (box) box.style.display = 'none';
    return;
  }
  if (hero) hero.style.display = 'none';
  if (box) box.style.display = 'flex';
  chatHistory.forEach(msg => {
    appendMsg(msg.role === 'user' ? 'user' : 'bot', msg.content, msg.role === 'user' ? '❖' : '✦', msg.image_url);
  });
}

function appendTyping() {
  const box = document.getElementById('messages');
  const id = 'typing-' + Date.now();
  const div = document.createElement('div');
  div.id = id; div.className = 'msg bot';
  div.innerHTML = `<div class="avatar bot-av">✦</div><div class="bubble bot-bubble"><div class="typing"><span></span><span></span><span></span></div></div>`;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  return id;
}

function removeTyping(id) { const el = document.getElementById(id); if (el) el.remove(); }

function openCommandTabs(message) {
  const commands = {
    youtube: 'https://www.youtube.com',
    youtude: 'https://www.youtube.com',
    chatgpt: 'https://chat.openai.com',
    claude: 'https://claude.ai',
    google: 'https://www.google.com',
    github: 'https://github.com',
    gmail: 'https://mail.google.com',
    gmaul: 'https://mail.google.com',
    reddit: 'https://www.reddit.com',
    spotify: 'https://open.spotify.com',
    spoifttr: 'https://open.spotify.com',
    telegram: 'https://web.telegram.org'
  };
  const lower = message.toLowerCase().trim();
  let opened = false;
  
  if (!lower.includes('open')) return false;

  const fireOpen = (url) => {
    fetch('/open-url', { 
        method: 'POST', 
        headers: { 'Content-Type': 'application/json' }, 
        body: JSON.stringify({ url: url }) 
    }).catch(console.error);
  };

  Object.keys(commands).forEach(key => {
    if (lower.includes(key)) {
      fireOpen(commands[key]);
      opened = true;
    }
  });

  if (!opened) {
    const match = lower.match(/open\s+([a-z0-9.-]+)/);
    if (match && match[1]) {
      let target = match[1];
      if (target.includes('.')) {
        if (!target.startsWith('http')) {
          target = 'https://' + target;
        }
        fireOpen(target);
      } else {
        fireOpen('https://www.' + target + '.com');
      }
      opened = true;
    }
  }

  return opened;
}

function quickTopic(key) {
  const prompt = langConfig[currentLang].topics[key];
  if (prompt) sendMessage(prompt);
}

const wxIcons = {'01d':'☀️','01n':'🌙','02d':'⛅','02n':'🌥️','03d':'☁️','03n':'☁️','04d':'🌦️','04n':'🌦️','09d':'🌧️','09n':'🌧️','10d':'🌦️','10n':'🌦️','11d':'⛈️','11n':'⛈️','13d':'❄️','13n':'❄️','50d':'🌫️','50n':'🌫️'};
async function getWeather() {
  const inputEl = document.getElementById('cityInput');
  const btnEl = document.getElementById('weatherFetchBtn');
  const city = inputEl ? inputEl.value.trim() : '';
  if (!city) return;
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = 'Checking...';
  }
  try {
    const res = await fetch('/weather', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ city }) });
    if (!res.ok) {
      let msg;
      if (res.status === 404) {
        msg = currentLang === 'te'
          ? `"${city}" దొరకలేదు. స్పెల్లింగ్ చెక్ చేయి.`
          : (currentLang === 'tenglish'
            ? `"${city}" dorakaledu. Spelling okasari check cheyyi.`
            : `City "${city}" not found. Check spelling.`);
      } else {
        msg = currentLang === 'te'
          ? 'వాతావరణ వివరాలు లోడ్ కాలేదు. మళ్ళీ ప్రయత్నించండి.'
          : (currentLang === 'tenglish'
            ? 'Weather details load avvaledu. Malli okasari try cheyyi.'
            : 'Weather service temporarily unavailable. Please try again.');
      }
      appendMsg('bot', msg, '✦');
      return;
    }
    const d = await res.json();
    document.getElementById('wxTemp').textContent = `${d.temp}°C`;
    document.getElementById('wxCity').textContent = d.city;
    document.getElementById('wxDesc').textContent = d.description;
    document.getElementById('wxFeels').textContent = `${d.feels_like}°C`;
    document.getElementById('wxHumid').textContent = `${d.humidity}%`;
    document.getElementById('wxWind').textContent = `${d.wind} km/h`;
    document.getElementById('wxCountry').textContent = d.country;
    document.getElementById('wxIcon').textContent = wxIcons[d.icon] || '🌡️';
    document.getElementById('weatherResult').style.display = 'block';
  } catch (e) {
    appendMsg('bot', 'Weather fetch failed 😅', '✦');
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = 'Fetch weather';
    }
  }
}

let activeAudio = null;

// ── Voice Assistant: Audio Queue, Pre-fetching & State Management ──────
let chatAbortController = null;
let isStreamActive = false;
let isLiveMode = false;
let isLiveOverlayOpen = false;
let isLiveMuted = false;
let liveCaptionsVisible = true;
let isDictating = false;
let voiceState = 'IDLE'; // 'IDLE' | 'LISTENING' | 'PROCESSING' | 'SPEAKING'
let voiceWatchdog = null;

function syncLiveOverlayUI(state) {
  const overlay = document.getElementById('liveVoiceOverlay');
  if (!overlay || !isLiveOverlayOpen) return;

  const orbBox = document.getElementById('liveOrbContainer');
  const badge = document.getElementById('liveStateBadge');
  const stateText = document.getElementById('liveStateText');
  const interruptBtn = document.getElementById('liveInterruptBtn');
  const muteBtn = document.getElementById('liveMuteBtn');
  const micOn = document.getElementById('liveMicOnIcon');
  const micOff = document.getElementById('liveMicOffIcon');

  if (muteBtn) muteBtn.classList.toggle('muted', isLiveMuted);
  if (micOn) micOn.style.display = isLiveMuted ? 'none' : 'block';
  if (micOff) micOff.style.display = isLiveMuted ? 'block' : 'none';

  if (isLiveMuted && state !== 'PROCESSING' && state !== 'SPEAKING') {
    if (orbBox) orbBox.className = 'live-orb-container muted';
    if (badge) { badge.className = 'live-state-badge muted'; badge.textContent = 'Muted'; }
    if (stateText) stateText.textContent = 'Microphone muted — tap unmute to speak';
    if (interruptBtn) interruptBtn.disabled = true;
    return;
  }

  if (state === 'LISTENING') {
    if (orbBox) orbBox.className = 'live-orb-container listening';
    if (badge) { badge.className = 'live-state-badge'; badge.textContent = 'Listening'; }
    if (stateText) {
      stateText.textContent = currentLang === 'tenglish'
        ? 'Maatladandi — nenu vintunnanu...'
        : (currentLang === 'te' ? 'మాట్లాడండి — నేను వింటున్నాను...' : "Speak naturally — I'm listening...");
    }
    if (interruptBtn) interruptBtn.disabled = true;
  } else if (state === 'PROCESSING') {
    if (orbBox) orbBox.className = 'live-orb-container thinking';
    if (badge) { badge.className = 'live-state-badge thinking'; badge.textContent = 'Thinking'; }
    if (stateText) {
      stateText.textContent = currentLang === 'tenglish'
        ? 'Alochistunnanu...'
        : (currentLang === 'te' ? 'ఆలోచిస్తున్నాను...' : 'Thinking...');
    }
    if (interruptBtn) interruptBtn.disabled = false;
  } else if (state === 'SPEAKING') {
    if (orbBox) orbBox.className = 'live-orb-container speaking';
    if (badge) { badge.className = 'live-state-badge speaking'; badge.textContent = 'Speaking'; }
    if (stateText) {
      stateText.textContent = currentLang === 'tenglish'
        ? 'Mikey maatladutunnadu...'
        : (currentLang === 'te' ? 'Mikey మాట్లాడుతున్నారు...' : 'Mikey is speaking...');
    }
    if (interruptBtn) interruptBtn.disabled = false;
  } else {
    if (orbBox) orbBox.className = 'live-orb-container';
    if (badge) { badge.className = 'live-state-badge'; badge.textContent = 'Ready'; }
    if (stateText) stateText.textContent = 'Ready to talk';
    if (interruptBtn) interruptBtn.disabled = true;
  }
}

function updateLiveSubtitles(userText, botText) {
  const userEl = document.getElementById('liveUserSubtitle');
  const botEl = document.getElementById('liveBotSubtitle');
  if (userEl && userText !== undefined && userText !== null) {
    userEl.textContent = userText ? `You: ${userText}` : '';
  }
  if (botEl && botText !== undefined && botText !== null) {
    botEl.textContent = botText ? `Mikey: ${botText}` : '';
  }
  const box = document.getElementById('liveSubtitlesBox');
  if (box) box.scrollTop = box.scrollHeight;
}

function stopActiveResponse() {
  if (chatAbortController) {
    try { chatAbortController.abort(); } catch (e) {}
  }
  isStreamActive = false;
  stopAllAudioPlayback();
  setVoiceState('IDLE');
}

function setVoiceState(state) {
  voiceState = state;
  const voiceBtn = document.getElementById('voiceBtn');
  const statusPill = document.getElementById('voiceStatusPill');
  const statusText = document.getElementById('voiceStatusText');
  const statusDot = document.getElementById('voiceStatusDot');
  const stopBtn = document.getElementById('stopChatBtn');

  if (voiceWatchdog) clearTimeout(voiceWatchdog);

  if (stopBtn) {
    stopBtn.style.display = (!isLiveOverlayOpen && (state === 'PROCESSING' || state === 'SPEAKING' || isStreamActive)) ? 'flex' : 'none';
  }

  if (state === 'LISTENING') {
    if (voiceBtn) {
      voiceBtn.className = 'icon-btn-circle action-btn listening';
      voiceBtn.title = 'Listening... (Click to stop)';
    }
    if (statusPill && !isLiveOverlayOpen) statusPill.style.display = 'inline-flex';
    if (statusText) statusText.textContent = 'Listening...';
    if (statusDot) statusDot.className = 'voice-status-dot listening';
  } else if (state === 'PROCESSING') {
    if (voiceBtn) {
      voiceBtn.className = 'icon-btn-circle action-btn processing';
      voiceBtn.title = 'Thinking...';
    }
    if (statusPill && !isLiveOverlayOpen) statusPill.style.display = 'inline-flex';
    if (statusText) statusText.textContent = 'Thinking...';
    if (statusDot) statusDot.className = 'voice-status-dot processing';
    // Watchdog for network/LLM hangs
    voiceWatchdog = setTimeout(() => {
      if (voiceState === 'PROCESSING') {
        console.warn('Voice processing watchdog triggered');
        setVoiceState('IDLE');
        if (isLiveMode && !isLiveMuted) setTimeout(startListening, 300);
      }
    }, 25000);
  } else if (state === 'SPEAKING') {
    if (voiceBtn) {
      voiceBtn.className = 'icon-btn-circle action-btn speaking';
      voiceBtn.title = 'Speaking...';
    }
    if (statusPill && !isLiveOverlayOpen) statusPill.style.display = 'inline-flex';
    if (statusText) statusText.textContent = 'Speaking...';
    if (statusDot) statusDot.className = 'voice-status-dot speaking';
    // Watchdog for audio playback hangs
    voiceWatchdog = setTimeout(() => {
      if (voiceState === 'SPEAKING') {
        console.warn('Voice playback watchdog triggered - recovering to IDLE');
        stopAllAudioPlayback();
        setVoiceState('IDLE');
        if (isLiveMode && !isStreamActive && !isLiveMuted) {
          scheduleStartListening(180);
        }
      }
    }, 35000);
  } else {
    // IDLE
    if (voiceBtn) {
      voiceBtn.className = 'icon-btn-circle';
      voiceBtn.title = 'Voice Dictation (Speak into text box)';
    }
    if (statusPill) statusPill.style.display = 'none';
  }

  syncLiveOverlayUI(state);
}

let listeningRestartTimer = null;
let lastBotSpokenText = '';
let lastBotSpokeEndedAt = 0;
let lastCommittedSpeech = '';
let lastCommittedSpeechAt = 0;

function teardownRecognition() {
  if (listeningRestartTimer) {
    clearTimeout(listeningRestartTimer);
    listeningRestartTimer = null;
  }
  if (recognition) {
    try {
      recognition.onstart = null;
      recognition.onspeechstart = null;
      recognition.onresult = null;
      recognition.onerror = null;
      recognition.onend = null;
      recognition.abort();
    } catch (e) {}
    recognition = null;
  }
}

function scheduleStartListening(delayMs = 180) {
  if (listeningRestartTimer) {
    clearTimeout(listeningRestartTimer);
    listeningRestartTimer = null;
  }
  if (!isLiveMode || isLiveMuted || isStreamActive || voiceQueue.isPlaying || isSpeaking) return;
  listeningRestartTimer = setTimeout(() => {
    listeningRestartTimer = null;
    startListening();
  }, delayMs);
}

function isLikelySelfEcho(transcript) {
  if (!transcript || !lastBotSpokenText) return false;
  if (Date.now() - lastBotSpokeEndedAt > 3500) return false;
  const normUser = transcript.toLowerCase().replace(/[^a-z0-9\u0C00-\u0C7F\s]/g, ' ').replace(/\s+/g, ' ').trim();
  const normBot = lastBotSpokenText.toLowerCase().replace(/[^a-z0-9\u0C00-\u0C7F\s]/g, ' ').replace(/\s+/g, ' ').trim();
  if (!normUser || !normBot) return false;
  if (normUser.length >= 4 && normBot.includes(normUser)) return true;
  const userWords = normUser.split(' ').filter(Boolean);
  const botWords = new Set(normBot.split(' ').filter(Boolean));
  if (userWords.length <= 6) {
    const overlap = userWords.filter(w => botWords.has(w)).length;
    if (overlap / userWords.length >= 0.8) return true;
  }
  return false;
}

function resolveTtsLangParam(langCode) {
  const raw = (langCode || langConfig[currentLang]?.ttsLang || 'en').toLowerCase();
  if (raw === 'tenglish' || raw === 'te-en') return 'tenglish';
  if (raw.startsWith('te')) return 'te';
  return 'en';
}

class AudioQueue {
  constructor() {
    this.queue = [];
    this.isPlaying = false;
    this.currentAudio = null;
    this.currentBlobUrl = null;
    this.onEndAll = null;
    this.prefetchedBlobs = new Map();
    this.fetchControllers = new Map();
    this.lastQueuedText = '';
    this.lastQueuedTime = 0;
    this.playTimeout = null;
    this.activeUtterance = null;
    this.sessionToken = 0;
  }

  getRateParam() {
    const raw = parseFloat(document.getElementById('speechRateSelect')?.value || '1.0');
    const pct = Math.round((raw - 1.0) * 100);
    return `${pct >= 0 ? '+' : ''}${pct}%`;
  }

  fetchAudioBlob(item) {
    if (!item || !item.text) return Promise.resolve(null);
    const key = `${item.text}_${item.langCode}_${item.rate}`;
    if (this.prefetchedBlobs.has(key)) {
      return this.prefetchedBlobs.get(key);
    }

    const controller = new AbortController();
    this.fetchControllers.set(key, controller);
    const safeLang = resolveTtsLangParam(item.langCode);
    const url = `/tts?text=${encodeURIComponent(item.text)}&lang=${safeLang}&rate=${encodeURIComponent(item.rate)}`;

    const promise = fetch(url, { signal: controller.signal })
      .then(res => {
        if (!res.ok) throw new Error(`TTS HTTP ${res.status}`);
        return res.blob();
      })
      .finally(() => {
        this.fetchControllers.delete(key);
      });

    this.prefetchedBlobs.set(key, promise);
    return promise;
  }

  add(text, langCode, isExplicitClick = false) {
    const clean = cleanTextForSpeech(text);
    if (!clean) return;

    // Prevent duplicate consecutive utterances queued within rapid succession
    if (!isExplicitClick && this.lastQueuedText === clean && (Date.now() - this.lastQueuedTime < 5000)) {
      console.warn("Skipping duplicate queued utterance:", clean);
      return;
    }
    this.lastQueuedText = clean;
    this.lastQueuedTime = Date.now();
    lastBotSpokenText = (lastBotSpokenText + ' ' + clean).slice(-500).trim();

    // Ensure active mic recognition is paused so it does not hear the speaker!
    teardownRecognition();

    const rate = this.getRateParam();
    const safeLang = resolveTtsLangParam(langCode);
    const item = { text: clean, langCode: safeLang, rate };
    this.queue.push(item);

    // Pre-fetch this item once as a Blob (prevents Chrome range-request double fetches)
    this.fetchAudioBlob(item).catch(() => {});

    if (!this.isPlaying) {
      this.playNext();
    }
  }

  cleanupActiveMedia() {
    if (this.playTimeout) {
      clearTimeout(this.playTimeout);
      this.playTimeout = null;
    }
    if (this.currentAudio) {
      try {
        this.currentAudio.onended = null;
        this.currentAudio.onerror = null;
        this.currentAudio.pause();
        this.currentAudio.removeAttribute('src');
        this.currentAudio.load();
      } catch (e) {}
      this.currentAudio = null;
    }
    if (this.currentBlobUrl) {
      try { URL.revokeObjectURL(this.currentBlobUrl); } catch (e) {}
      this.currentBlobUrl = null;
    }
    this.activeUtterance = null;
    window._activeSpeechUtter = null;
    if ('speechSynthesis' in window) {
      try { window.speechSynthesis.cancel(); } catch (e) {}
    }
  }

  async playNext() {
    const myToken = ++this.sessionToken;
    this.cleanupActiveMedia();

    if (this.queue.length === 0) {
      this.isPlaying = false;
      lastBotSpokeEndedAt = Date.now();
      document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
        b.classList.remove('speaking');
        b.setAttribute('data-tooltip', 'Read aloud');
      });
      if (this.onEndAll && !isStreamActive) {
        this.onEndAll();
      } else if (!isStreamActive) {
        setVoiceState('IDLE');
        if (isLiveMode && !isLiveMuted) {
          scheduleStartListening(180);
        }
      }
      return;
    }

    this.isPlaying = true;
    setVoiceState('SPEAKING');

    // Ensure mic is definitely stopped while audio plays
    teardownRecognition();

    const item = this.queue.shift();
    const key = `${item.text}_${item.langCode}_${item.rate}`;

    // Pre-fetch the next item in line so it is buffered with zero gap
    if (this.queue.length > 0) {
      this.fetchAudioBlob(this.queue[0]).catch(() => {});
    }

    const safeLang = resolveTtsLangParam(item.langCode);
    let advanced = false;
    let fallbackAttempted = false;

    const advance = () => {
      if (advanced || myToken !== this.sessionToken) return;
      advanced = true;
      this.cleanupActiveMedia();
      if (!this.isPlaying) return;
      this.playNext();
    };

    const runFallback = (reason) => {
      if (fallbackAttempted || advanced || myToken !== this.sessionToken) return;
      fallbackAttempted = true;
      this.cleanupActiveMedia();
      if (!this.isPlaying) return;
      console.warn(`TTS audio fallback triggered (${reason}) for:`, item.text);
      if ('speechSynthesis' in window) {
        try {
          window.speechSynthesis.cancel();
          window.speechSynthesis.resume();
          const utter = new SpeechSynthesisUtterance(item.text);
          this.activeUtterance = utter;
          window._activeSpeechUtter = utter; // Retain globally to prevent Chromium GC bug
          utter.lang = safeLang === 'te' ? 'te-IN' : (safeLang === 'tenglish' ? 'en-IN' : 'en-US');
          utter.rate = parseFloat(document.getElementById('speechRateSelect')?.value || '1.0');
          utter.onend = () => advance();
          utter.onerror = () => advance();
          this.playTimeout = setTimeout(advance, 25000);
          window.speechSynthesis.speak(utter);
          return;
        } catch (synthErr) {
          console.warn("SpeechSynthesis error:", synthErr);
        }
      }
      advance();
    };

    let blob = null;
    try {
      const blobPromise = this.fetchAudioBlob(item);
      this.prefetchedBlobs.delete(key);
      blob = await blobPromise;
    } catch (fetchErr) {
      if (myToken !== this.sessionToken || !this.isPlaying) return;
      runFallback('fetchErr');
      return;
    }

    if (myToken !== this.sessionToken || !this.isPlaying || !blob) return;

    const blobUrl = URL.createObjectURL(blob);
    this.currentBlobUrl = blobUrl;
    const audio = new Audio(blobUrl);
    this.currentAudio = audio;

    audio.onended = advance;
    audio.onerror = () => runFallback('onerror');

    try {
      unlockAudioPlayback();
      await audio.play();
      if (myToken !== this.sessionToken || !this.isPlaying) {
        this.cleanupActiveMedia();
        return;
      }
      const durationMs = (isFinite(audio.duration) && audio.duration > 0)
        ? Math.ceil(audio.duration * 1000) + 4000
        : Math.max(8000, Math.min(35000, (item.text.length / 7) * 1000 + 6000));
      this.playTimeout = setTimeout(() => {
        console.warn("Audio item playback timed out, advancing queue:", item.text.substring(0, 30));
        advance();
      }, durationMs);
    } catch (playErr) {
      if (myToken !== this.sessionToken || !this.isPlaying) return;
      runFallback('playErr');
    }
  }

  stop() {
    this.sessionToken++;
    this.queue = [];
    this.fetchControllers.forEach(c => { try { c.abort(); } catch (e) {} });
    this.fetchControllers.clear();
    this.prefetchedBlobs.clear();
    this.lastQueuedText = '';
    this.lastQueuedTime = 0;
    this.isPlaying = false;
    this.cleanupActiveMedia();
    if (activeAudio) {
      try {
        activeAudio.onended = null;
        activeAudio.onerror = null;
        activeAudio.pause();
        activeAudio.currentTime = 0;
      } catch(e) {}
      activeAudio = null;
    }
    isSpeaking = false;
    document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
      b.classList.remove('speaking');
      b.setAttribute('data-tooltip', 'Read aloud');
    });
    setVoiceState('IDLE');
  }
}

const voiceQueue = new AudioQueue();
voiceQueue.onEndAll = () => {
  lastBotSpokeEndedAt = Date.now();
  document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
    b.classList.remove('speaking');
    b.setAttribute('data-tooltip', 'Read aloud');
  });
  setVoiceState('IDLE');
  if (isLiveMode && !isStreamActive && !isLiveMuted) {
    scheduleStartListening(180);
  }
};
// ──────────────────────────────────────────────────────────────────────────


function cleanTextForSpeech(text) {
  if (!text) return '';
  return text
    .replace(/```mermaid[\s\S]*?```/gi, '')
    .replace(/\*\*Sources:\*\*[\s\S]*$/i, '')
    .replace(/🌐\s*Verified Real[- ]Time Web Sources[\s\S]*$/i, '')
    .replace(/!\[[^\]]*\]\([^)]+\)/g, '')
    .replace(/\[Download Image\]\([^)]+\)/gi, '')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\|[ \-\:]+\|/g, ' ')
    .replace(/\|/g, ' ')
    .replace(/[*_~`#>\-•✦■◆]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

async function playTtsFallback(text, langCode = 'en-IN') {
  const safeLang = resolveTtsLangParam(langCode);
  const clean = cleanTextForSpeech(text);
  if (!clean) return;
  if (recognition) {
    try { recognition.abort(); } catch(e) {}
    recognition = null;
  }
  unlockAudioPlayback();
  try {
    if (activeAudio) {
      activeAudio.onended = null;
      activeAudio.onerror = null;
      activeAudio.pause();
      activeAudio.currentTime = 0;
    }
    isSpeaking = true;
    setVoiceState('SPEAKING');
    activeAudio = new Audio(`/tts?text=${encodeURIComponent(clean)}&lang=${safeLang}`);
    activeAudio.onended = () => {
      isSpeaking = false;
      document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
        b.classList.remove('speaking');
        b.setAttribute('data-tooltip', 'Read aloud');
      });
      setVoiceState('IDLE');
      if (isLiveMode && !isStreamActive) setTimeout(startListening, 500);
    };
    activeAudio.onerror = () => {
      isSpeaking = false;
      document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
        b.classList.remove('speaking');
        b.setAttribute('data-tooltip', 'Read aloud');
      });
      setVoiceState('IDLE');
      if (isLiveMode && !isStreamActive) setTimeout(startListening, 500);
    };
    await activeAudio.play();
  } catch (error) {
    isSpeaking = false;
    document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
      b.classList.remove('speaking');
      b.setAttribute('data-tooltip', 'Read aloud');
    });
    setVoiceState('IDLE');
    if (isLiveMode && !isStreamActive) setTimeout(startListening, 500);
    console.warn('Fallback TTS playback failed:', error);
  }
}

// ── Choose Your Vibe (Theme System) ──────────────────────────
const VIBES = {
  lovers: {
    name: 'Lovers',
    gradient: 'linear-gradient(135deg, #f43f5e, #fda4af)',
    primary: '#f43f5e',
    secondary: '#fb7185',
    userBubble: '#4c0519',
    glow: '0 0 16px rgba(244, 63, 94, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(244, 63, 94, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(244, 63, 94, 0.3)'
  },
  friendship: {
    name: 'Friendship',
    gradient: 'linear-gradient(135deg, #f97316, #fb923c)',
    primary: '#f97316',
    secondary: '#ea580c',
    userBubble: '#431407',
    glow: '0 0 16px rgba(249, 115, 22, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(249, 115, 22, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(249, 115, 22, 0.3)'
  },
  chill: {
    name: 'Chill',
    gradient: 'linear-gradient(135deg, #0284c7, #38bdf8)',
    primary: '#0ea5e9',
    secondary: '#0284c7',
    userBubble: '#082f49',
    glow: '0 0 16px rgba(14, 165, 233, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(14, 165, 233, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(14, 165, 233, 0.3)'
  },
  derry: {
    name: 'Derry',
    gradient: 'linear-gradient(135deg, #7c3aed, #a855f7)',
    primary: '#a855f7',
    secondary: '#7c3aed',
    userBubble: '#2e1065',
    glow: '0 0 16px rgba(168, 85, 247, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(168, 85, 247, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(168, 85, 247, 0.3)'
  },
  tron: {
    name: 'Tron',
    gradient: 'linear-gradient(135deg, #00f2fe, #4facfe)',
    primary: '#00f2fe',
    secondary: '#0284c7',
    userBubble: '#042f2e',
    glow: '0 0 18px rgba(0, 242, 254, 0.5)',
    bgGradient: 'radial-gradient(circle at top center, rgba(0, 242, 254, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(0, 242, 254, 0.35)'
  },
  taylorshift: {
    name: 'Taylorshift',
    gradient: 'linear-gradient(135deg, #e11d48, #ec4899)',
    primary: '#ec4899',
    secondary: '#db2777',
    userBubble: '#500724',
    glow: '0 0 16px rgba(236, 72, 153, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(236, 72, 153, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(236, 72, 153, 0.3)'
  },
  sunset: {
    name: 'Sunset',
    gradient: 'linear-gradient(135deg, #fb923c, #f43f5e)',
    primary: '#fb923c',
    secondary: '#f43f5e',
    userBubble: '#451a03',
    glow: '0 0 16px rgba(251, 146, 60, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(251, 146, 60, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(251, 146, 60, 0.3)'
  },
  forest: {
    name: 'Forest',
    gradient: 'linear-gradient(135deg, #10b981, #0f766e)',
    primary: '#10b981',
    secondary: '#059669',
    userBubble: '#064e3b',
    glow: '0 0 16px rgba(168, 185, 129, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(16, 185, 129, 0.18) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(16, 185, 129, 0.3)'
  },
  shadow: {
    name: 'Shadow',
    gradient: 'linear-gradient(135deg, #ff0055, #cc0044)',
    primary: '#ff0055',
    secondary: '#cc0044',
    userBubble: '#4d001a',
    glow: '0 0 16px rgba(255, 0, 85, 0.5)',
    bgGradient: 'radial-gradient(circle at top center, rgba(153, 0, 0, 0.15) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(255, 0, 85, 0.3)'
  },
  cyberpunk: {
    name: 'Cyberpunk',
    gradient: 'linear-gradient(135deg, #facc15, #f59e0b)',
    primary: '#facc15',
    secondary: '#eab308',
    userBubble: '#422006',
    glow: '0 0 16px rgba(250, 204, 21, 0.45)',
    bgGradient: 'radial-gradient(circle at top center, rgba(250, 204, 21, 0.14) 0%, rgba(5, 5, 5, 1) 60%)',
    panelBorder: 'rgba(250, 204, 21, 0.3)'
  }
};

let currentVibe = 'shadow';

function setVibe(key) {
  const vibe = VIBES[key] || VIBES['shadow'];
  currentVibe = key in VIBES ? key : 'shadow';
  const root = document.documentElement;

  root.style.setProperty('--accent-primary', vibe.primary);
  root.style.setProperty('--accent-secondary', vibe.secondary);
  root.style.setProperty('--accent-gradient', vibe.gradient);
  root.style.setProperty('--glow-shadow', vibe.glow);
  root.style.setProperty('--glow-text', `0 0 8px ${vibe.primary}99`);
  root.style.setProperty('--panel-border', vibe.panelBorder);
  root.style.setProperty('--user-bubble', vibe.userBubble);
  root.style.setProperty('--bg-gradient', vibe.bgGradient);
  if (document.body) {
    document.body.style.backgroundImage = vibe.bgGradient;
  }

  // Sync preview dots
  document.querySelectorAll('.vibe-preview-dot').forEach(dot => {
    dot.style.background = vibe.primary;
    dot.style.boxShadow = `0 0 8px ${vibe.primary}`;
  });

  const sidebarName = document.getElementById('sidebarVibeName');
  if (sidebarName) sidebarName.textContent = vibe.name;

  // Mark active in grid
  document.querySelectorAll('.vibe-card').forEach(c => {
    if (c.getAttribute('data-vibe') === currentVibe) {
      c.classList.add('active');
    } else {
      c.classList.remove('active');
    }
  });

  try {
    localStorage.setItem('mikey_vibe', currentVibe);
    localStorage.setItem('shadowcall_vibe', currentVibe);
  } catch (e) {}
}

function setTheme(theme) {
  // Legacy alias
  if (theme === 'violet') setVibe('derry');
  else if (theme === 'emerald') setVibe('forest');
  else if (theme === 'cyan') setVibe('tron');
  else setVibe(theme);
}

function renderVibeGrid() {
  const grid = document.getElementById('vibeGrid');
  if (!grid) return;
  grid.innerHTML = '';

  Object.entries(VIBES).forEach(([key, vibe]) => {
    const card = document.createElement('div');
    card.className = `vibe-card ${key === currentVibe ? 'active' : ''}`;
    card.setAttribute('data-vibe', key);
    card.onclick = () => {
      setVibe(key);
      if (typeof showFeedbackToast === 'function') {
        showFeedbackToast(`Vibe changed to ${vibe.name}`);
      }
    };

    card.innerHTML = `
      <div class="vibe-swatch" style="background: ${vibe.gradient};"></div>
      <div class="vibe-name">${vibe.name}</div>
    `;
    grid.appendChild(card);
  });
}

function openVibeModal() {
  const m = document.getElementById('vibeModal');
  if (m) {
    m.style.display = 'flex';
    renderVibeGrid();
  }
}

function closeVibeModal() {
  const m = document.getElementById('vibeModal');
  if (m) m.style.display = 'none';
}

window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    closeVibeModal();
    if (typeof closeVisionKeyModal === 'function') closeVisionKeyModal();
  }
});

function exportChat() {
  if (!chatHistory.length) {
    alert("No active conversation to export.");
    return;
  }
  let mdContent = `# Mikey Conversation Export\n*Exported on ${new Date().toLocaleString()}*\n\n---\n\n`;
  chatHistory.forEach(m => {
    const sender = m.role === 'user' ? '👤 User' : '✦ Mikey';
    mdContent += `### ${sender}\n${m.content}\n\n`;
  });
  
  const blob = new Blob([mdContent], { type: 'text/markdown' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `mikey_chat_${currentThreadId || 'export'}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

function speak(text, langCode = 'en-IN') {
  const clean = cleanTextForSpeech(text);
  if (!clean) return;
  const speechLang = resolveTtsLangParam(langCode) === 'tenglish' ? 'en-IN' : langCode;

  if (!('speechSynthesis' in window)) {
    playTtsFallback(clean, langCode);
    return;
  }

  const synth = window.speechSynthesis;
  const voices = synth.getVoices();
  
  // Try to find a male English voice first, but ONLY if the current language is English
  let bestVoice = null;
  if (speechLang.toLowerCase().startsWith('en')) {
    bestVoice = voices.find(v => v.lang.startsWith('en') && (
      v.name.includes('David') || 
      v.name.includes('Mark') || 
      v.name.includes('Guy') || 
      v.name.includes('George') || 
      v.name.toLowerCase().includes('male')
    ));
  }
  
  // If no explicit male voice is found, fall back to default logic
  const exact = voices.find(v => v.lang.toLowerCase() === speechLang.toLowerCase());
  const languageMatch = voices.find(v => v.lang.toLowerCase().startsWith(speechLang.split('-')[0].toLowerCase()));
  const fallbackEn = voices.find(v => v.lang.toLowerCase().startsWith('en'));

  if (!bestVoice && !exact && !languageMatch) {
    playTtsFallback(clean, langCode);
    return;
  }

  if (recognition) {
    try { recognition.abort(); } catch(e) {}
    recognition = null;
  }
  unlockAudioPlayback();
  synth.cancel();
  try { synth.resume(); } catch(e) {}
  const utter = new SpeechSynthesisUtterance(clean);
  window._activeSpeechUtter = utter;
  const rateVal = parseFloat(document.getElementById('speechRateSelect')?.value || '1.0');
  utter.rate = rateVal;
  utter.pitch = bestVoice ? 1.0 : 0.8; // Lower pitch if we couldn't guarantee a male voice
  utter.volume = 0.95;
  utter.voice = bestVoice || exact || languageMatch || fallbackEn;
  utter.lang = utter.voice ? utter.voice.lang : 'en-US';
  isSpeaking = true;
  setVoiceState('SPEAKING');
  utter.onend = () => {
    isSpeaking = false;
    window._activeSpeechUtter = null;
    document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
      b.classList.remove('speaking');
      b.setAttribute('data-tooltip', 'Read aloud');
    });
    setVoiceState('IDLE');
    if (isLiveMode && !isStreamActive) setTimeout(startListening, 500);
  };
  utter.onerror = () => {
    isSpeaking = false;
    window._activeSpeechUtter = null;
    document.querySelectorAll('.msg-action-btn.speaking').forEach(b => {
      b.classList.remove('speaking');
      b.setAttribute('data-tooltip', 'Read aloud');
    });
    setVoiceState('IDLE');
    if (isLiveMode && !isStreamActive) setTimeout(startListening, 500);
  };
  synth.speak(utter);
}

if ('speechSynthesis' in window) window.speechSynthesis.onvoiceschanged = () => { window.speechSynthesis.getVoices(); };

let recognition = null;
let isSpeaking = false;
let speechSilenceTimer = null;
let activeSpeechTranscript = '';
const SILENCE_DEBOUNCE_MS = 1300; // Natural 1.3s pause before concluding user finished speaking

console.log("Mikey Voice Assistant v213 loaded");

function dedupeConsecutiveWords(text) {
  if (!text) return '';
  const words = text.trim().split(/\s+/);
  const result = [];
  for (let i = 0; i < words.length; i++) {
    const current = words[i];
    const prev = result[result.length - 1];
    if (prev) {
      const cleanPrev = prev.toLowerCase().replace(/^[^\w\u0B80-\u0BFF\u0C00-\u0C7F\u0900-\u097F]+|[^\w\u0B80-\u0BFF\u0C00-\u0C7F\u0900-\u097F]+$/g, '');
      const cleanCurrent = current.toLowerCase().replace(/^[^\w\u0B80-\u0BFF\u0C00-\u0C7F\u0900-\u097F]+|[^\w\u0B80-\u0BFF\u0C00-\u0C7F\u0900-\u097F]+$/g, '');
      if (cleanPrev && cleanCurrent && cleanPrev === cleanCurrent) {
        continue;
      }
    }
    result.push(current);
  }
  // Also clean up repeated 2-word pairs: e.g. "today news today news" -> "today news"
  if (result.length >= 4) {
    for (let i = 0; i <= result.length - 4; i++) {
      const w0 = result[i].toLowerCase().replace(/\W+/g, '');
      const w1 = result[i + 1].toLowerCase().replace(/\W+/g, '');
      const w2 = result[i + 2].toLowerCase().replace(/\W+/g, '');
      const w3 = result[i + 3].toLowerCase().replace(/\W+/g, '');
      if (w0 && w1 && w0 === w2 && w1 === w3) {
        result.splice(i + 2, 2);
        i--;
      }
    }
  }
  return result.join(' ').trim();
}

function mergeTranscriptChunks(chunks) {
  if (!chunks || chunks.length === 0) return '';
  const merged = [];
  for (const rawChunk of chunks) {
    const chunk = dedupeConsecutiveWords((rawChunk || '').trim());
    if (!chunk) continue;
    if (merged.length === 0) {
      merged.push(chunk);
      continue;
    }
    const prev = merged[merged.length - 1];
    const prevLower = prev.toLowerCase();
    const chunkLower = chunk.toLowerCase();

    // 1. Exact duplicate chunk (e.g. mobile engine repeats the item)
    if (prevLower === chunkLower) {
      continue;
    }

    // 2. The new chunk contains or extends the previous chunk
    if (chunkLower.startsWith(prevLower)) {
      merged[merged.length - 1] = chunk;
      continue;
    }

    // 3. The previous chunk already contains the new chunk at the end
    if (prevLower.endsWith(chunkLower)) {
      continue;
    }

    // 4. Overlapping words at the boundary
    const prevWords = prev.split(/\s+/);
    const chunkWords = chunk.split(/\s+/);
    let overlapFound = false;
    const maxOverlap = Math.min(prevWords.length, chunkWords.length);

    for (let len = maxOverlap; len > 0; len--) {
      const prevSlice = prevWords.slice(-len).map(w => w.toLowerCase()).join(' ');
      const chunkSlice = chunkWords.slice(0, len).map(w => w.toLowerCase()).join(' ');
      if (prevSlice === chunkSlice) {
        const nonOverlapping = chunkWords.slice(len).join(' ');
        if (nonOverlapping) {
          merged[merged.length - 1] = prev + ' ' + nonOverlapping;
        }
        overlapFound = true;
        break;
      }
    }

    if (!overlapFound) {
      merged.push(chunk);
    }
  }
  return dedupeConsecutiveWords(merged.join(' '));
}

function combineFinalAndInterim(finalText, interimText) {
  const f = dedupeConsecutiveWords((finalText || '').trim());
  const i = dedupeConsecutiveWords((interimText || '').trim());
  if (!f) return i;
  if (!i) return f;
  const fLower = f.toLowerCase();
  const iLower = i.toLowerCase();
  if (iLower.startsWith(fLower)) {
    return i;
  }
  if (fLower.endsWith(iLower) || fLower.includes(iLower)) {
    return f;
  }
  return dedupeConsecutiveWords(mergeTranscriptChunks([f, i]));
}

function commitSpeechAndSend() {
  if (speechSilenceTimer) {
    clearTimeout(speechSilenceTimer);
    speechSilenceTimer = null;
  }

  const textToSend = dedupeConsecutiveWords(activeSpeechTranscript.trim());
  activeSpeechTranscript = '';

  // Detach handlers first so abort() never re-fires onresult/onend
  teardownRecognition();

  if (!textToSend) return;

  // Guard against duplicate send of same utterance within 2.5s or speaker echo
  if (
    (lastCommittedSpeech === textToSend && Date.now() - lastCommittedSpeechAt < 2500) ||
    isLikelySelfEcho(textToSend)
  ) {
    console.warn('Ignored duplicate or self-echo speech:', textToSend);
    if (isLiveMode && !isLiveMuted) scheduleStartListening(400);
    return;
  }

  lastCommittedSpeech = textToSend;
  lastCommittedSpeechAt = Date.now();

  stopAllAudioPlayback();

  if (isLiveOverlayOpen) {
    updateLiveSubtitles(textToSend, '');
  }

  setVoiceState('PROCESSING');
  const input = document.getElementById('chatInput');
  if (input && !isLiveOverlayOpen) {
    input.value = '';
    autoResizeChatInput();
  }
  sendMessage(textToSend);
}

// ── Live Audio Visualizer + Whisper VAD Fallback ────────────────────────
let preferWhisperLive = false;
let liveMediaStream = null;
let liveAudioCtx = null;
let liveAnalyser = null;
let liveAnimFrame = null;
let whisperMediaRecorder = null;
let whisperAudioChunks = [];
let whisperVadTimer = null;
let whisperRecycleOnly = false;

async function initLiveAudioVisualizer() {
  if (liveMediaStream) return true;
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return false;
  try {
    liveMediaStream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
    });
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      liveAudioCtx = new AudioCtx();
      const src = liveAudioCtx.createMediaStreamSource(liveMediaStream);
      liveAnalyser = liveAudioCtx.createAnalyser();
      liveAnalyser.fftSize = 64;
      src.connect(liveAnalyser);
      startLiveWaveLoop();
    }
    return true;
  } catch (err) {
    console.warn('Microphone visualizer unavailable:', err);
    return false;
  }
}

function startLiveWaveLoop() {
  if (liveAnimFrame) cancelAnimationFrame(liveAnimFrame);
  const freqArray = liveAnalyser ? new Uint8Array(liveAnalyser.frequencyBinCount) : null;
  const timeArray = liveAnalyser ? new Uint8Array(liveAnalyser.fftSize) : null;

  const tick = () => {
    if (!isLiveOverlayOpen) return;
    const orb = document.getElementById('liveOrb');
    const bars = document.querySelectorAll('#liveWaveBars span');

    if (liveAnalyser && freqArray && timeArray && voiceState === 'LISTENING' && !isLiveMuted) {
      liveAnalyser.getByteFrequencyData(freqArray);
      liveAnalyser.getByteTimeDomainData(timeArray);
      let sqSum = 0;
      for (let i = 0; i < timeArray.length; i++) {
        const diff = timeArray[i] - 128;
        sqSum += diff * diff;
      }
      const rms = Math.sqrt(sqSum / timeArray.length);
      const norm = Math.min(1, rms / 24);

      if (orb) {
        orb.style.transform = `scale(${(1 + norm * 0.18).toFixed(3)})`;
      }
      if (bars.length) {
        const indices = [1, 2, 3, 5, 7];
        bars.forEach((bar, idx) => {
          const v = freqArray[indices[idx] % freqArray.length] || 0;
          const h = Math.max(12, Math.min(54, 12 + Math.max(v / 255, norm) * 44));
          bar.style.height = `${Math.round(h)}px`;
        });
      }
    } else if (orb && voiceState !== 'LISTENING') {
      orb.style.transform = '';
      if (voiceState !== 'SPEAKING') {
        bars.forEach(b => { b.style.height = '14px'; });
      }
    }
    liveAnimFrame = requestAnimationFrame(tick);
  };
  liveAnimFrame = requestAnimationFrame(tick);
}

function stopLiveAudioVisualizer() {
  if (liveAnimFrame) {
    cancelAnimationFrame(liveAnimFrame);
    liveAnimFrame = null;
  }
  stopWhisperFallbackListening();
  if (liveAudioCtx) {
    try { liveAudioCtx.close(); } catch (e) {}
    liveAudioCtx = null;
    liveAnalyser = null;
  }
  if (liveMediaStream) {
    try { liveMediaStream.getTracks().forEach(t => t.stop()); } catch (e) {}
    liveMediaStream = null;
  }
}

function stopWhisperFallbackListening() {
  whisperRecycleOnly = false;
  if (whisperVadTimer) {
    clearInterval(whisperVadTimer);
    whisperVadTimer = null;
  }
  if (whisperMediaRecorder && whisperMediaRecorder.state !== 'inactive') {
    try {
      whisperMediaRecorder.onstop = null;
      whisperMediaRecorder.stop();
    } catch (e) {}
  }
  whisperMediaRecorder = null;
  whisperAudioChunks = [];
}

async function startWhisperFallbackListening() {
  if (!isLiveMode || isLiveMuted || isStreamActive || voiceQueue.isPlaying || isSpeaking) return;
  teardownRecognition();
  const ok = await initLiveAudioVisualizer();
  if (!ok || !liveMediaStream || typeof MediaRecorder === 'undefined') {
    updateLiveSubtitles('', 'Microphone access is required for real-time voice.');
    return;
  }

  stopWhisperFallbackListening();
  whisperAudioChunks = [];
  whisperRecycleOnly = false;
  let speechDetected = false;
  let speechFrames = 0;
  let noiseFloor = 3.5;
  let lastSpeechTs = Date.now();
  const startedTs = Date.now();

  try {
    const preferredMime = MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : '';
    whisperMediaRecorder = preferredMime
      ? new MediaRecorder(liveMediaStream, { mimeType: preferredMime })
      : new MediaRecorder(liveMediaStream);
  } catch (e) {
    console.warn('MediaRecorder unavailable:', e);
    return;
  }

  whisperMediaRecorder.ondataavailable = (ev) => {
    if (ev.data && ev.data.size > 0) whisperAudioChunks.push(ev.data);
  };

  whisperMediaRecorder.onstop = async () => {
    if (whisperVadTimer) { clearInterval(whisperVadTimer); whisperVadTimer = null; }
    const chunks = whisperAudioChunks.slice();
    whisperAudioChunks = [];
    const wasRecycle = whisperRecycleOnly;
    whisperRecycleOnly = false;

    if (wasRecycle || !speechDetected || !chunks.length || !isLiveMode || isLiveMuted) {
      if (isLiveMode && !isLiveMuted && !isStreamActive && !voiceQueue.isPlaying && !isSpeaking) {
        setTimeout(startWhisperFallbackListening, 60);
      }
      return;
    }

    const blob = new Blob(chunks, { type: chunks[0].type || 'audio/webm' });
    if (blob.size < 1400) {
      if (isLiveMode && !isLiveMuted) setTimeout(startWhisperFallbackListening, 80);
      return;
    }

    setVoiceState('PROCESSING');
    try {
      const mimeType = blob.type || 'audio/webm';
      const ext = mimeType.includes('mp4') ? 'mp4' : (mimeType.includes('ogg') ? 'ogg' : 'webm');
      const fd = new FormData();
      fd.append('file', blob, `live_voice.${ext}`);
      const res = await fetch(`/transcribe?lang=${encodeURIComponent(currentLang)}`, {
        method: 'POST',
        body: fd
      });
      if (res.ok) {
        const d = await res.json();
        const transcript = (d.text || '').trim();
        if (transcript && !isLikelySelfEcho(transcript)) {
          if (isLiveOverlayOpen) updateLiveSubtitles(transcript, '');
          sendMessage(transcript);
          return;
        }
      }
    } catch (err) {
      console.warn('Whisper live transcribe failed:', err);
    }
    setVoiceState('IDLE');
    if (isLiveMode && !isLiveMuted) setTimeout(startWhisperFallbackListening, 100);
  };

  whisperMediaRecorder.start(200);
  setVoiceState('LISTENING');

  const vadFreq = liveAnalyser ? new Uint8Array(liveAnalyser.frequencyBinCount) : null;
  const vadTime = liveAnalyser ? new Uint8Array(liveAnalyser.fftSize) : null;

  whisperVadTimer = setInterval(() => {
    if (!isLiveMode || isLiveMuted || !whisperMediaRecorder || whisperMediaRecorder.state !== 'recording') {
      stopWhisperFallbackListening();
      return;
    }
    if (liveAnalyser && vadFreq && vadTime) {
      liveAnalyser.getByteTimeDomainData(vadTime);
      liveAnalyser.getByteFrequencyData(vadFreq);

      let sqSum = 0;
      for (let i = 0; i < vadTime.length; i++) {
        const diff = vadTime[i] - 128;
        sqSum += diff * diff;
      }
      const rms = Math.sqrt(sqSum / vadTime.length);

      // Focus on human speech frequencies (~200Hz - 3.5kHz)
      let voiceSum = 0;
      const maxBin = Math.min(10, vadFreq.length);
      for (let i = 1; i < maxBin; i++) voiceSum += vadFreq[i];
      const voiceBandAvg = maxBin > 1 ? voiceSum / (maxBin - 1) : 0;

      if (!speechDetected && Date.now() - startedTs < 300) {
        noiseFloor = Math.max(2.5, Math.min(12, noiseFloor * 0.7 + rms * 0.3));
      }

      const rmsThreshold = Math.max(noiseFloor * 1.85, 5.2);
      if (rms > rmsThreshold || voiceBandAvg > 28) {
        speechFrames++;
        if (speechFrames >= 2) {
          if (!speechDetected) {
            const st = document.getElementById('liveStateText');
            if (st) st.textContent = currentLang === 'tenglish' ? 'Vintunnanu...' : (currentLang === 'te' ? 'వింటున్నాను...' : 'Hearing you...');
          }
          speechDetected = true;
          lastSpeechTs = Date.now();
        }
      } else {
        speechFrames = 0;
      }
    }
    const now = Date.now();
    if (speechDetected && (now - lastSpeechTs > 700 || now - startedTs > 14000)) {
      try { whisperMediaRecorder.stop(); } catch (e) {}
    } else if (!speechDetected && now - startedTs > 4500) {
      // Recycle buffer cleanly if silent so Whisper never gets fed long pre-speech dead air
      whisperRecycleOnly = true;
      try { whisperMediaRecorder.stop(); } catch (e) {}
    }
  }, 80);
}

function startListening() {
  if (!isLiveMode || isLiveMuted || isStreamActive || voiceQueue.isPlaying || isSpeaking) return;

  if (speechSilenceTimer) {
    clearTimeout(speechSilenceTimer);
    speechSilenceTimer = null;
  }
  activeSpeechTranscript = '';

  const input = document.getElementById('chatInput');
  if (input && !isLiveOverlayOpen && document.activeElement !== input) {
    input.value = '';
    autoResizeChatInput();
  }

  teardownRecognition();

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR || (preferWhisperLive && isLiveOverlayOpen)) {
    startWhisperFallbackListening();
    return;
  }

  const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
  recognition = new SR();
  recognition.lang = langConfig[currentLang]?.voiceCode || 'en-IN';
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;
  // On mobile Android Chrome, continuous=true triggers native Google Speech engine duplicate phrase bug.
  // Setting continuous=false on mobile allows each utterance to be captured cleanly without repetition,
  // and onend automatically restarts listening for natural continuous conversation.
  recognition.continuous = !isMobile;

  let latestDisplayTranscript = '';

  recognition.onstart = () => {
    setVoiceState('LISTENING');
  };

  // Barge-in: If user speaks, interrupt bot playback immediately
  recognition.onspeechstart = () => {
    if (voiceQueue.isPlaying || isStreamActive || isSpeaking) {
      stopAllAudioPlayback();
      if (chatAbortController) chatAbortController.abort();
      isStreamActive = false;
      setVoiceState('LISTENING');
    }
  };

  recognition.onresult = (e) => {
    const finalChunks = [];
    const interimChunks = [];

    // Reconstruct transcript directly from e.results across the current session.
    // This avoids accumulating duplicates when mobile Chrome fires multiple events with resultIndex = 0.
    for (let i = 0; i < e.results.length; ++i) {
      const res = e.results[i];
      if (!res || !res[0]) continue;
      const trans = (res[0].transcript || '').trim();
      if (!trans) continue;

      if (res.isFinal) {
        finalChunks.push(trans);
      } else {
        interimChunks.push(trans);
      }
    }

    const sessionFinal = mergeTranscriptChunks(finalChunks);
    const sessionInterim = mergeTranscriptChunks(interimChunks);

    // Save finalized transcript and full combined display text (so trailing interim words are never lost)
    activeSpeechTranscript = sessionFinal;
    const currentDisplay = combineFinalAndInterim(sessionFinal, sessionInterim);
    latestDisplayTranscript = currentDisplay;

    if (isLiveOverlayOpen && currentDisplay) {
      updateLiveSubtitles(currentDisplay, null);
    } else {
      const input = document.getElementById('chatInput');
      if (input && currentDisplay) {
        input.value = currentDisplay;
        autoResizeChatInput();
      }
    }

    // Reset silence debounce timer
    if (speechSilenceTimer) {
      clearTimeout(speechSilenceTimer);
      speechSilenceTimer = null;
    }

    if (currentDisplay) {
      const debounceMs = isLiveOverlayOpen
        ? (sessionFinal && !sessionInterim ? 750 : 1150)
        : SILENCE_DEBOUNCE_MS;
      speechSilenceTimer = setTimeout(() => {
        activeSpeechTranscript = latestDisplayTranscript || combineFinalAndInterim(activeSpeechTranscript, sessionInterim);
        latestDisplayTranscript = '';
        commitSpeechAndSend();
      }, debounceMs);
    }
  };

  recognition.onerror = (e) => {
    console.warn("Mic error:", e.error);
    if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
      isLiveMode = false;
      if (speechSilenceTimer) clearTimeout(speechSilenceTimer);
      activeSpeechTranscript = '';
      latestDisplayTranscript = '';
      setVoiceState('IDLE');
      if (isLiveOverlayOpen) {
        updateLiveSubtitles('', 'Microphone permission was denied. Please allow microphone access.');
      } else {
        appendMsg('bot', 'Microphone permission was denied. Please allow microphone access in your browser.', '🤖');
      }
    } else if ((e.error === 'network' || e.error === 'service-not-allowed' || e.error === 'language-not-supported') && isLiveOverlayOpen && isLiveMode && !isLiveMuted) {
      preferWhisperLive = true;
      teardownRecognition();
      startWhisperFallbackListening();
    }
  };

  recognition.onend = () => {
    recognition = null;
    const bestTranscript = (latestDisplayTranscript || activeSpeechTranscript || '').trim();
    latestDisplayTranscript = '';
    if (bestTranscript) {
      activeSpeechTranscript = bestTranscript;
      commitSpeechAndSend();
      return;
    }

    // Only restart if still in LISTENING state and not busy processing or speaking
    if (isLiveMode && !isLiveMuted && voiceState === 'LISTENING' && !isStreamActive && !voiceQueue.isPlaying && !isSpeaking) {
      scheduleStartListening(isLiveOverlayOpen ? 120 : 250);
    } else if (!isLiveMode && voiceState === 'LISTENING') {
      setVoiceState('IDLE');
    }
  };

  try {
    recognition.start();
  } catch (e) {
    console.error("Speech recognition start error:", e);
    if (isLiveOverlayOpen) {
      startWhisperFallbackListening();
    } else {
      setVoiceState('IDLE');
    }
  }
}

async function openLiveVoiceMode() {
  unlockAudioPlayback();
  stopAllAudioPlayback();

  if (isDictating && recognition) {
    teardownRecognition();
    isDictating = false;
  }

  isLiveMode = true;
  isLiveOverlayOpen = true;
  isLiveMuted = false;

  const overlay = document.getElementById('liveVoiceOverlay');
  if (overlay) overlay.style.display = 'flex';
  const liveBtn = document.getElementById('liveTalkBtn');
  if (liveBtn) liveBtn.classList.add('active');
  const liveLangSelect = document.getElementById('liveLangSelect');
  if (liveLangSelect) liveLangSelect.value = currentLang;

  updateLiveSubtitles('', '');
  setVoiceState('LISTENING');

  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR || preferWhisperLive) {
    await initLiveAudioVisualizer();
  }
  startListening();
}

function closeLiveVoiceMode() {
  isLiveMode = false;
  isLiveOverlayOpen = false;
  isLiveMuted = false;
  if (speechSilenceTimer) {
    clearTimeout(speechSilenceTimer);
    speechSilenceTimer = null;
  }
  activeSpeechTranscript = '';
  if (chatAbortController) {
    try { chatAbortController.abort(); } catch (e) {}
  }
  isStreamActive = false;
  stopAllAudioPlayback();
  teardownRecognition();
  stopLiveAudioVisualizer();

  const overlay = document.getElementById('liveVoiceOverlay');
  if (overlay) overlay.style.display = 'none';
  const liveBtn = document.getElementById('liveTalkBtn');
  if (liveBtn) liveBtn.classList.remove('active');
  setVoiceState('IDLE');
}

function toggleLiveMute() {
  if (!isLiveOverlayOpen) return;
  isLiveMuted = !isLiveMuted;
  if (isLiveMuted) {
    if (speechSilenceTimer) {
      clearTimeout(speechSilenceTimer);
      speechSilenceTimer = null;
    }
    activeSpeechTranscript = '';
    teardownRecognition();
    stopWhisperFallbackListening();
    syncLiveOverlayUI(voiceState);
  } else {
    syncLiveOverlayUI('LISTENING');
    startListening();
  }
}

function toggleLiveCaptions() {
  liveCaptionsVisible = !liveCaptionsVisible;
  const btn = document.getElementById('liveCaptionsBtn');
  const box = document.getElementById('liveSubtitlesBox');
  if (btn) btn.classList.toggle('active', liveCaptionsVisible);
  if (box) box.style.display = liveCaptionsVisible ? 'flex' : 'none';
}

function interruptLiveResponse() {
  if (!isLiveOverlayOpen) return;
  if (chatAbortController) {
    try { chatAbortController.abort(); } catch (e) {}
  }
  isStreamActive = false;
  stopAllAudioPlayback();
  isLiveMuted = false;
  setVoiceState('LISTENING');
  scheduleStartListening(200);
}

function handleLiveOrbTap() {
  if (!isLiveOverlayOpen) return;
  if (voiceState === 'SPEAKING' || voiceState === 'PROCESSING' || isStreamActive || voiceQueue.isPlaying || isSpeaking) {
    interruptLiveResponse();
  } else if (isLiveMuted) {
    toggleLiveMute();
  }
}

document.addEventListener('keydown', (e) => {
  if (!isLiveOverlayOpen) return;
  if (e.key === 'Escape') {
    e.preventDefault();
    closeLiveVoiceMode();
  } else if (e.code === 'Space' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
    e.preventDefault();
    if (voiceState === 'SPEAKING' || voiceState === 'PROCESSING' || isStreamActive) {
      interruptLiveResponse();
    } else {
      toggleLiveMute();
    }
  }
});

function toggleVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) {
    // Open Live Voice Mode which includes Whisper fallback when browser lacks Web Speech API
    openLiveVoiceMode();
    return;
  }

  unlockAudioPlayback();

  if (isLiveMode && !isLiveOverlayOpen) {
    isLiveMode = false;
    isDictating = false;
    if (speechSilenceTimer) {
      clearTimeout(speechSilenceTimer);
      speechSilenceTimer = null;
    }
    activeSpeechTranscript = '';
    stopAllAudioPlayback();
    if (recognition) {
      try { recognition.abort(); } catch(e) {}
      recognition = null;
    }
    setVoiceState('IDLE');
    return;
  }

  // Quick dictation into the composer box
  if (isDictating && recognition) {
    isDictating = false;
    try { recognition.stop(); } catch (e) {}
    setVoiceState('IDLE');
    return;
  }

  stopAllAudioPlayback();
  isDictating = true;
  const input = document.getElementById('chatInput');
  const existingVal = input ? input.value.trim() : '';

  const isMobile = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
  recognition = new SR();
  recognition.lang = langConfig[currentLang]?.voiceCode || 'en-IN';
  recognition.interimResults = true;
  recognition.continuous = !isMobile;

  recognition.onstart = () => setVoiceState('LISTENING');
  recognition.onresult = (e) => {
    const finalChunks = [];
    const interimChunks = [];
    for (let i = 0; i < e.results.length; ++i) {
      const res = e.results[i];
      if (!res || !res[0]) continue;
      const trans = (res[0].transcript || '').trim();
      if (!trans) continue;
      if (res.isFinal) finalChunks.push(trans);
      else interimChunks.push(trans);
    }
    const dictated = combineFinalAndInterim(mergeTranscriptChunks(finalChunks), mergeTranscriptChunks(interimChunks));
    if (input && dictated) {
      input.value = existingVal ? `${existingVal} ${dictated}` : dictated;
      autoResizeChatInput();
    }
  };
  recognition.onerror = () => {
    isDictating = false;
    recognition = null;
    setVoiceState('IDLE');
  };
  recognition.onend = () => {
    isDictating = false;
    recognition = null;
    setVoiceState('IDLE');
    if (input) input.focus();
  };

  try {
    recognition.start();
  } catch (e) {
    isDictating = false;
    setVoiceState('IDLE');
  }
}

async function loadAccount() {
  try {
    const res = await fetch('/me');
    if (!res.ok) {
      loadLocalThreads();
      if (!currentThreadId) newChat();
      return;
    }
    const data = await res.json();
    const badge = document.getElementById('accountBadge');
    if (badge) badge.textContent = data.username || 'User';
    
    if (data.username) {
      currentUsername = data.username;
      threads = [];
      chatHistory = [];
      loadLocalThreads();
    }
    
    const avatarImg = new Image();
    avatarImg.onload = function() {
      const btn = document.getElementById('headerProfileBtn');
      if (btn) btn.innerHTML = `<img src="${this.src}" style="width:100%; height:100%; object-fit:cover;">`;
    };
    avatarImg.src = `/static/avatars/${data.username}.jpg?v=${Date.now()}`;
    
    if (data.preferences?.lang) {
      setLang(data.preferences.lang, false);
    }
    loadServerThreads();
    listUserDocuments();
    if (!currentThreadId) newChat();
  } catch (e) {
    console.warn('Account load skipped', e);
    loadLocalThreads();
    if (!currentThreadId) newChat();
  }
}

async function loadServerThreads() {
  try {
    const res = await fetch('/api/threads');
    if (!res.ok) return;
    const data = await res.json();
    if (data.threads && data.threads.length) {
      data.threads.forEach(st => {
        const existing = threads.find(t => t.id === st.id);
        if (existing) {
          existing.title = st.title;
        } else {
          threads.push({
            id: st.id,
            title: st.title,
            updated_at: new Date(st.updated_at).getTime() || Date.now(),
            created_at: new Date(st.created_at).getTime() || Date.now(),
            messages: []
          });
        }
      });
      saveLocalThreads();
      renderHistory();
    }
  } catch (e) {
    console.warn("Server threads load failed", e);
  }
}

async function selectThread(id) {
  currentThreadId = id;
  let th = threads.find(t => t.id === id);
  if (th) {
    if (!th.messages || th.messages.length === 0) {
      try {
        const res = await fetch(`/api/threads/${id}`);
        if (res.ok) {
          const data = await res.json();
          if (data.messages && data.messages.length) {
            th.messages = data.messages.map(m => ({ role: m.role, content: m.content, image_url: m.image_url }));
          }
        }
      } catch (e) {
        console.warn("Failed to load thread messages from server", e);
      }
    }
    chatHistory = th.messages || [];
    renderMessages();
    renderHistory();
  }
}

async function saveCurrentThread() {
  if (!currentThreadId) return;
  let th = threads.find(t => t.id === currentThreadId);
  let isNew = false;
  if (!th) {
    isNew = true;
    th = {
      id: currentThreadId,
      title: 'New Conversation',
      created_at: Date.now(),
      updated_at: Date.now(),
      messages: []
    };
    threads.push(th);
  }
  th.updated_at = Date.now();
  th.messages = [...chatHistory];
  
  if (th.title === 'New Conversation' && th.messages.some(m => m.role === 'user')) {
    const firstMsg = th.messages.find(m => m.role === 'user').content;
    const words = (firstMsg || '').split(' ').slice(0, 5).join(' ');
    th.title = words.length > 0 ? words : 'Image Analysis';
    isNew = true;
  }
  
  saveLocalThreads();
  renderHistory();

  if (isNew) {
    try {
      await fetch('/api/threads', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: th.id, title: th.title })
      });
    } catch(e) { }
  }
}

async function loadAdminStats() {
  try {
    const res = await fetch('/admin/stats');
    if (!res.ok) return;
    const data = await res.json();
    document.getElementById('adminStats').innerHTML = `
      <div class="info-item"><span>Registered Users</span><strong>${data.user_count}</strong></div>
      <div class="info-item"><span>Total Convos</span><strong>${data.conversation_count}</strong></div>
      <div class="info-item"><span>Active Directives</span><strong>${data.reminder_count}</strong></div>
    `;
  } catch (e) {
    console.warn('Admin stats load skipped', e);
  }
}

let activeDocId = null;
let isUploadingDoc = false;

async function listUserDocuments() {
  try {
    const res = await fetch('/documents');
    if (!res.ok) return;
    const data = await res.json();
    const list = document.getElementById('documentList');
    if (!list) return;
    if (!data.documents || !data.documents.length) {
      activeDocId = null;
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem;">No documents uploaded.</div>';
      return;
    }
    if (!activeDocId || !data.documents.some(d => d.id === activeDocId)) {
      activeDocId = data.documents[0].id;
    }
    list.innerHTML = data.documents.map(d => `
      <div style="background:rgba(255,255,255,${d.id === activeDocId ? '0.07' : '0.02'}); border:1px solid ${d.id === activeDocId ? 'var(--accent-primary)' : 'rgba(255,255,255,0.05)'}; border-radius:10px; padding:8px 12px; display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:6px;">
        <div style="overflow:hidden; flex:1; cursor:pointer;" onclick="activeDocId=${d.id}; analyzeDocument(${d.id});" title="Click to analyze ${d.filename}">
          <div style="color:var(--text-main); font-size:0.85rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">📄 ${d.filename}</div>
          <div style="color:var(--text-muted); font-size:0.75rem;">${d.char_count} chars${d.id === activeDocId ? ' • Active' : ''}</div>
        </div>
        <button onclick="deleteUserDocument(${d.id})" style="background:transparent; border:none; color:var(--text-muted); cursor:pointer; font-size:0.85rem; padding:4px;" title="Delete Document">🗑️</button>
      </div>
    `).join('');
  } catch (e) {
    console.warn("Document list load failed", e);
  }
}

async function deleteUserDocument(docId) {
  if (!confirm("Remove this document from knowledge base?")) return;
  try {
    const res = await fetch(`/documents/${docId}`, { method: 'DELETE' });
    if (res.ok) {
      listUserDocuments();
      loadAdminStats();
    }
  } catch (e) {
    console.warn("Delete document failed", e);
  }
}

async function uploadDocument() {
  const fileInput = document.getElementById('docUpload');
  const file = fileInput.files[0];
  if (!file) return;

  const output = document.getElementById('knowledgeOutput');
  const analyzeBtn = document.getElementById('analyzeDocsBtn');
  isUploadingDoc = true;
  if (output) {
    output.textContent = `Uploading & reading ${file.name}...`;
    output.style.color = 'var(--text-muted)';
  }
  if (analyzeBtn) analyzeBtn.disabled = true;

  const formData = new FormData();
  formData.append('file', file);
  try {
    const res = await fetch('/upload', { method: 'POST', body: formData });
    const text = await res.text();
    let data;
    try { data = JSON.parse(text); } catch(err) { data = { detail: text || "Server Error" }; }
    if (res.ok) {
      if (data.doc_id) activeDocId = data.doc_id;
      if (output) {
        output.textContent = data.message || `Uploaded ${file.name}.`;
        output.style.color = '#34d399';
      }
      await listUserDocuments();
      loadAdminStats();
      if (!currentThreadId) newChat();
      appendMsg('bot', `Uploaded **${data.filename || file.name}** successfully. Click **Analyze Documents** or type \`/analyze\` to analyze it.`, '✦');
      chatHistory.push({ role: 'assistant', content: `Uploaded ${data.filename || file.name} successfully.` });
      saveCurrentThread();
    } else {
      const errDetail = res.status === 401
        ? 'Please sign in first to upload documents.'
        : (data.detail || 'Upload failed.');
      if (output) {
        output.textContent = errDetail;
        output.style.color = '#ef4444';
      }
      if (!currentThreadId) newChat();
      appendMsg('bot', `Document upload failed: ${errDetail}`, '✦');
      chatHistory.push({ role: 'assistant', content: `Document upload failed: ${errDetail}` });
      saveCurrentThread();
    }
  } catch (e) {
    if (output) {
      output.textContent = 'Network error during upload.';
      output.style.color = '#ef4444';
    }
    if (!currentThreadId) newChat();
    appendMsg('bot', `Document upload failed.`, '✦');
    chatHistory.push({ role: 'assistant', content: `Document upload failed.` });
    saveCurrentThread();
  } finally {
    isUploadingDoc = false;
    if (fileInput) fileInput.value = '';
    if (analyzeBtn) analyzeBtn.disabled = false;
  }
}

async function analyzeDocument(targetDocId = null) {
  if (isUploadingDoc) {
    showFeedbackToast('Please wait for document upload to finish...');
    return;
  }
  const output = document.getElementById('knowledgeOutput');
  output.textContent = 'Analyzing document... Please wait.';
  output.style.color = 'var(--text-muted)';
  
  if (!currentThreadId) newChat();
  const tId = appendTyping();

  const docIdToAnalyze = targetDocId || activeDocId;
  
  try {
    const res = await fetch('/analyze-documents', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(docIdToAnalyze ? { doc_id: docIdToAnalyze } : {})
    });
    const text = await res.text();
    let data;
    try { data = JSON.parse(text); } catch(err) { data = { detail: text || "Server Error" }; }
    
    document.getElementById(tId)?.remove();
    
    if (res.ok) {
      if (data.doc_id) activeDocId = data.doc_id;
      const docLabel = data.filename ? ` (${data.filename})` : '';
      output.textContent = `Analysis complete${docLabel}.`;
      output.style.color = '#34d399';
      
      const analysisText = `**Document Analysis${docLabel}:**\n\n${data.analysis}`;
      
      if (!currentThreadId) newChat();
      appendMsg('bot', analysisText, '✦');
      chatHistory.push({ role: 'assistant', content: analysisText });
      saveCurrentThread();
      listUserDocuments();
      
      // Optionally speak the first part of it
      if (document.getElementById('ttsToggle')?.checked) {
        speak("Analysis complete. The results are in the chat.", langConfig[currentLang].ttsLang);
      }
    } else {
      output.textContent = data.detail || 'Analysis failed.';
      output.style.color = '#ef4444';
    }
  } catch (e) {
    document.getElementById(tId)?.remove();
    output.textContent = 'Error: ' + (e.message || 'Unknown network error');
    output.style.color = '#ef4444';
    console.error(e);
  }
}

async function listReminders() {
  try {
    const res = await fetch('/reminders');
    if (!res.ok) return;
    const data = await res.json();
    const list = document.getElementById('reminderList');
    if (!data.reminders?.length) {
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.9rem;">No active directives.</div>';
      return;
    }
    list.innerHTML = data.reminders.map(rem => `
      <div style="background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.05); border-radius:12px; padding:12px;">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <strong style="color:var(--text-main); font-size:0.95rem;">${rem.title}</strong>
          ${rem.completed ? '<span style="color:#34d399; font-size:0.8rem; font-weight:600;">COMPLETED</span>' : `<button onclick="completeReminder(${rem.id})" style="background:var(--accent-gradient); border:none; color:#fff; border-radius:6px; padding:4px 8px; font-size:0.8rem; cursor:pointer;">MARK DONE</button>`}
        </div>
        <div style="color:var(--text-muted); font-size:0.8rem; margin-top:4px;">${rem.scheduled_at.replace('T', ' ')}</div>
      </div>
    `).join('');
  } catch (e) {
    console.warn('Reminder load failed', e);
  }
}

async function createReminder() {
  const title = document.getElementById('reminderTitle').value.trim();
  const scheduledAt = document.getElementById('reminderTime').value;
  const description = document.getElementById('reminderDescription').value.trim();
  if (!title || !scheduledAt) return;
  const res = await fetch('/reminders', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, scheduled_at: scheduledAt, description })
  });
  const data = await res.json();
  document.getElementById('reminderStatus').textContent = data.message || 'Directive logged.';
  document.getElementById('reminderTitle').value = '';
  document.getElementById('reminderTime').value = '';
  document.getElementById('reminderDescription').value = '';
  await listReminders();
  if (res.ok) {
    await fetch('/analytics/event', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ event_type: 'reminder_created', metadata: title })
    });
    await loadAdminStats();
    await loadAnalytics();
  }
}

async function completeReminder(id) {
  const res = await fetch(`/reminders/${id}/complete`, { method: 'POST' });
  const data = await res.json();
  document.getElementById('reminderStatus').textContent = data.message || 'Directive updated.';
  await listReminders();
  await loadAdminStats();
  await loadAnalytics();
}

async function loadAnalytics() {
  try {
    const res = await fetch('/admin/analytics');
    if (!res.ok) return;
    const data = await res.json();
    const list = document.getElementById('analyticsList');
    if (!data.analytics?.length) {
      list.innerHTML = '<div style="color:var(--text-muted); font-size:0.9rem;">Stream idle.</div>';
      return;
    }
    list.innerHTML = data.analytics.map(item => `
      <div class="info-item">
        <span>${item.event_type}</span>
        <strong>${item.count}</strong>
      </div>
    `).join('');
  } catch (e) {
    console.warn('Analytics load failed', e);
  }
}

async function signup() {
  const username = document.getElementById('usernameInput').value.trim();
  const password = document.getElementById('passwordInput').value;
  if (!username || !password) return;
  const res = await fetch('/signup', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) });
  const data = await res.json();
  if (res.ok) {
    document.getElementById('accountBadge').textContent = username;
    appendMsg('bot', `Operator ${username} registered successfully.`, '✦');
  } else {
    appendMsg('bot', data.detail || 'Registration failed.', '✦');
  }
}

async function login() {
  const username = document.getElementById('usernameInput').value.trim();
  const password = document.getElementById('passwordInput').value;
  if (!username || !password) return;
  const res = await fetch('/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) });
  const data = await res.json();
  if (res.ok) {
    document.getElementById('accountBadge').textContent = username;
    appendMsg('bot', `Authentication successful. Welcome back, ${username}.`, '✦');
  } else {
    appendMsg('bot', data.detail || 'Authentication failed.', '✦');
  }
}

async function logout() {
  await fetch('/logout', { method: 'POST' });
  document.getElementById('accountBadge').textContent = 'Guest';
  currentUsername = 'Guest';
  threads = [];
  chatHistory = [];
  currentThreadId = null;
  renderMessages();
  renderHistory();
  appendMsg('bot', 'Operator disconnected. Reverting to Guest mode.', '✦');
}

async function savePreferences() {
  try {
    await fetch('/preferences', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ lang: currentLang, tts_enabled: document.getElementById('ttsToggle')?.checked, voice_input_enabled: true }) });
  } catch (e) {
    console.warn('Preference save failed', e);
  }
}



// Initialization
renderMessages();
setLang(localStorage.getItem('mikey_lang') || 'en', false);
setVibe(localStorage.getItem('mikey_vibe') || localStorage.getItem('shadowcall_vibe') || 'shadow');
loadAccount();
loadAdminStats();
listReminders();
loadAnalytics();

// --- History & Image Logic ---
let currentUsername = 'Guest';
let currentThreadId = null;
let threads = [];
let pendingImageFile = null;
let pendingImageUrl = null; // if using dataURL for local preview
let pendingImageOcrPromise = null;
let tesseractLoaderPromise = null;

function generateId() { return Math.random().toString(36).substring(2, 15); }

function loadLocalThreads() {
  localStorage.removeItem('shadowcall_threads'); // Clean up old un-scoped storage
  localStorage.removeItem('mikey_threads');
  const user = currentUsername || 'Guest';
  const key = 'mikey_threads_' + user;
  const legacyKey = 'shadowcall_threads_' + user;
  let stored = localStorage.getItem(key) || localStorage.getItem(legacyKey);
  if (stored) threads = JSON.parse(stored);
  else threads = [];
  renderHistory();
}

function saveLocalThreads() {
  try {
    const key = 'mikey_threads_' + (currentUsername || 'Guest');
    // Make a safe copy of threads where massive data URIs are stripped out for local storage
    const safeThreads = threads.map(th => ({
      ...th,
      messages: (th.messages || []).map(m => {
        if (m.image_url && m.image_url.startsWith('data:image')) {
           return { ...m, image_url: null, content: '[Image] ' + (m.content || '') };
        }
        return m;
      })
    }));
    localStorage.setItem(key, JSON.stringify(safeThreads));
  } catch (err) {
    console.warn("Could not save to localStorage (Quota Exceeded?)", err);
  }
}

function newChat() {
  currentThreadId = generateId();
  chatHistory = [];
  renderMessages();
  renderHistory();
  document.getElementById('chatInput').focus();
}

function selectThread(id) {
  currentThreadId = id;
  const th = threads.find(t => t.id === id);
  if (th) {
    chatHistory = th.messages || [];
    renderMessages();
    renderHistory();
  }
}

function renderHistory() {
  const list = document.getElementById('threadList');
  if (!list) return;
  list.innerHTML = '';
  const searchInput = document.getElementById('historySearch');
  const search = searchInput ? searchInput.value.toLowerCase() : '';
  
  // Sort threads by updated_at descending
  let displayThreads = [...threads].sort((a,b) => b.updated_at - a.updated_at);
  if (search) {
    displayThreads = displayThreads.filter(t => t.title.toLowerCase().includes(search) || (t.messages && t.messages.some(m => m.content.toLowerCase().includes(search))));
  }
  
  if (displayThreads.length === 0) {
    list.innerHTML = '<div style="color:var(--text-muted); font-size:0.85rem; text-align:center; padding:16px;">No conversations found.</div>';
    return;
  }
  
  displayThreads.forEach(th => {
    const div = document.createElement('div');
    div.className = `thread-item ${th.id === currentThreadId ? 'active' : ''}`;
    div.onclick = () => selectThread(th.id);
    
    // time formatter
    const now = Date.now();
    const diff = now - th.updated_at;
    let timeStr = 'Just now';
    if (diff > 86400000) timeStr = new Date(th.updated_at).toLocaleDateString();
    else if (diff > 3600000) timeStr = Math.floor(diff/3600000) + ' hrs ago';
    else if (diff > 60000) timeStr = Math.floor(diff/60000) + ' min ago';
    
    const safeTitle = (th.title || 'Conversation').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    div.innerHTML = `
      <div class="thread-info">
        <div class="thread-title">✦ ${safeTitle}</div>
        <div class="thread-time">${timeStr}</div>
      </div>
      <button class="delete-thread-btn" onclick="deleteSingleThread(event, '${th.id}')" title="Delete conversation">🗑️</button>
    `;
    list.appendChild(div);
  });
}

async function deleteSingleThread(event, threadId) {
  event.stopPropagation();
  if (!confirm("Are you sure you want to delete this conversation?")) return;
  
  threads = threads.filter(t => t.id !== threadId);
  saveLocalThreads();
  
  try {
    await fetch(`/api/threads/${threadId}`, { method: 'DELETE' });
  } catch (err) {
    console.warn("Server thread deletion failed", err);
  }
  
  if (currentThreadId === threadId) {
    newChat();
  } else {
    renderHistory();
  }
}

async function clearAllHistory() {
  if (!confirm("Are you sure you want to clear all conversation history?")) return;
  threads = [];
  saveLocalThreads();
  
  try {
    await fetch('/api/clear-history', { method: 'DELETE' });
  } catch (err) {
    console.warn("Server clear history failed", err);
  }
  
  newChat();
}

function saveCurrentThread() {
  if (!currentThreadId) return;
  let th = threads.find(t => t.id === currentThreadId);
  if (!th) {
    th = {
      id: currentThreadId,
      title: 'New Conversation',
      created_at: Date.now(),
      updated_at: Date.now(),
      messages: []
    };
    threads.push(th);
  }
  th.updated_at = Date.now();
  th.messages = [...chatHistory];
  
  // Auto title if "New Conversation" and has user messages
  if (th.title === 'New Conversation' && th.messages.some(m => m.role === 'user')) {
    const firstMsg = th.messages.find(m => m.role === 'user').content;
    const words = firstMsg.split(' ').slice(0, 5).join(' ');
    th.title = words.length > 0 ? words : 'Image Analysis';
  }
  
  saveLocalThreads();
  renderHistory();
}

function loadTesseractJs() {
  if (window.Tesseract && typeof window.Tesseract.recognize === 'function') {
    return Promise.resolve(window.Tesseract);
  }
  if (tesseractLoaderPromise) return tesseractLoaderPromise;
  tesseractLoaderPromise = new Promise((resolve) => {
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js';
    script.async = true;
    const timer = setTimeout(() => resolve(null), 8000);
    script.onload = () => {
      clearTimeout(timer);
      resolve(window.Tesseract || null);
    };
    script.onerror = () => {
      clearTimeout(timer);
      resolve(null);
    };
    document.head.appendChild(script);
  });
  return tesseractLoaderPromise;
}

async function extractClientImageOcr(imgSrc) {
  if (!imgSrc) return '';
  try {
    const tesseract = await loadTesseractJs();
    if (!tesseract || typeof tesseract.recognize !== 'function') return '';
    const ocrPromise = tesseract.recognize(imgSrc, 'eng').then((res) => {
      const txt = (res && res.data && res.data.text) ? res.data.text.trim() : '';
      return txt.slice(0, 6000);
    });
    return await Promise.race([
      ocrPromise,
      new Promise((resolve) => setTimeout(() => resolve(''), 12000))
    ]);
  } catch (err) {
    console.warn('Client OCR skipped:', err);
    return '';
  }
}

function handleImageSelect(e) {
  const file = e.target.files[0];
  if (!file) return;
  pendingImageFile = file;
  pendingImageOcrPromise = null;
  const reader = new FileReader();
  reader.onload = (ev) => {
    pendingImageUrl = ev.target.result;
    document.getElementById('imgPreview').src = pendingImageUrl;
    document.getElementById('imgPreviewContainer').style.display = 'block';
    pendingImageOcrPromise = extractClientImageOcr(pendingImageUrl);
  };
  reader.readAsDataURL(file);
  document.getElementById('imageUpload').value = ''; // reset
}

function removeImage() {
  pendingImageFile = null;
  pendingImageUrl = null;
  pendingImageOcrPromise = null;
  document.getElementById('imgPreviewContainer').style.display = 'none';
  document.getElementById('imgPreview').src = '';
}

let lastFailedMessage = '';

function retryLastMessage() {
  if (lastFailedMessage) {
    const textToRetry = lastFailedMessage;
    lastFailedMessage = '';
    const errCards = document.querySelectorAll('.msg.bot.error-msg');
    if (errCards.length) {
      errCards[errCards.length - 1].remove();
    }
    sendMessage(textToRetry);
  }
}

function appendConnectionError() {
  const box = document.getElementById('messages');
  const div = document.createElement('div');
  div.className = 'msg bot error-msg';
  div.innerHTML = `
    <div class="avatar bot-av" style="color:#f87171;">⚠️</div>
    <div class="bubble bot-bubble conn-error-bubble">
      <div class="conn-error-header">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="12" cy="12" r="10"></circle>
          <line x1="12" y1="8" x2="12" y2="12"></line>
          <line x1="12" y1="16" x2="12.01" y2="16"></line>
        </svg>
        <span>Network Error: Could not connect to the server</span>
      </div>
      <p class="conn-error-desc">
        Mikey server is unreachable. Please verify that <code>start.bat</code> is running on port 8000.
      </p>
      <div class="conn-error-actions">
        <button class="conn-retry-btn" onclick="retryLastMessage()">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="23 4 23 10 17 10"></polyline>
            <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"></path>
          </svg>
          Retry
        </button>
      </div>
    </div>
  `;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  if (who === 'bot') renderMermaidDiagrams(div);
}

function autoResizeChatInput() {
  const input = document.getElementById('chatInput');
  if (!input) return;
  input.style.height = 'auto';
  const maxHeight = 160;
  const newHeight = Math.min(Math.max(input.scrollHeight, 36), maxHeight);
  input.style.height = newHeight + 'px';
  input.style.overflowY = input.scrollHeight > maxHeight ? 'auto' : 'hidden';
}

function handleChatKeyDown(event) {
  if (event.key === 'Enter') {
    if (event.shiftKey) {
      // Shift+Enter: allow default multiline break and auto-resize
      setTimeout(autoResizeChatInput, 0);
    } else {
      // Plain Enter: submit message without newline
      event.preventDefault();
      sendMessage();
    }
  }
}

// Unified sendMessage function
async function sendMessage(overrideText) {
  const input = document.getElementById('chatInput');
  const text = overrideText || (input ? input.value.trim() : '');
  const hasImage = pendingImageFile !== null;
  
  if (!text && !hasImage) return;
  if (input) {
    input.value = '';
    autoResizeChatInput();
  }

  // Immediately stop any active or queued speech playback from prior chats
  stopAllAudioPlayback();

  if (speechSilenceTimer) {
    clearTimeout(speechSilenceTimer);
    speechSilenceTimer = null;
  }
  activeSpeechTranscript = '';
  
  const opened = openCommandTabs(text);
  if (opened) {
    appendMsg('bot', 'Executed external command. Host browser tab opened.', '✦');
    return;
  }
  
  const lowerText = text.toLowerCase();
  if (lowerText === '/analyze') {
    if (!overrideText) input.value = '';
    analyzeDocument();
    return;
  }
  
  if (lowerText === '/upload') {
    if (!overrideText) input.value = '';
    document.getElementById('docUpload').click();
    return;
  }
  
  if (lowerText === '/vibe' || lowerText === '/theme') {
      if (!overrideText) input.value = '';
      openVibeModal();
      return;
    }
    
    if (lowerText === '/vision') {
      if (!overrideText) input.value = '';
      openVisionKeyModal();
      return;
    }
  
  if (!currentThreadId) newChat();
  
  let uploadedImageUrl = null;
  let localImgDataUrl = pendingImageUrl;
  let extractedImageOcr = '';

  if (hasImage) {
    const activeOcrPromise = pendingImageOcrPromise || (localImgDataUrl ? extractClientImageOcr(localImgDataUrl) : Promise.resolve(''));
    const formData = new FormData();
    formData.append('file', pendingImageFile);

    const uploadTask = fetch('/upload-chat-image', { method: 'POST', body: formData })
      .then(async (res) => {
        if (res.ok) {
          const d = await res.json();
          uploadedImageUrl = d.url;
        }
      })
      .catch(() => { console.warn('Image upload failed, using local preview only'); });

    const ocrTask = Promise.race([
      activeOcrPromise,
      new Promise((resolve) => setTimeout(() => resolve(''), 6000))
    ]).then((txt) => { extractedImageOcr = (txt || '').trim(); })
      .catch(() => { extractedImageOcr = ''; });

    await Promise.allSettled([uploadTask, ocrTask]);
    removeImage(); // clear preview
  }
  
  // Add to local history
  // If we are falling back to local base64, we don't want to save 5MB into localStorage.
  let historyImageUrl = uploadedImageUrl;
  if (!uploadedImageUrl && localImgDataUrl) {
    historyImageUrl = localImgDataUrl; // We will handle size limit in saveLocalThreads
  }
  
  const userMsgObj = { role: 'user', content: text, image_url: historyImageUrl };
  chatHistory.push(userMsgObj);
  appendMsg('user', text, '❖', uploadedImageUrl || localImgDataUrl);
  saveCurrentThread();
  
  const tId = appendTyping();
  
  // Sanitize history payload to prevent massive base64 strings or past refusal messages from repeating
    const cleanHistory = chatHistory.slice(0, -1)
      .filter(h => !h.content || !/text-based mode|cannot directly access|do not have the capability|cannot generate or create images|cannot generate the official/i.test(h.content))
      .map(h => ({
        role: h.role,
        content: (h.role === 'assistant' && /!\[Generated Image\]\(/i.test(h.content || ''))
          ? '[Generated an image earlier]'
          : h.content,
        image_url: (h.image_url && h.image_url.startsWith('/uploads/')) ? h.image_url : null
      }));

    const payload = {
      message: text,
      history: cleanHistory,
      lang: currentLang,
      system_prompt: langConfig[currentLang].systemPrompt,
      thread_id: currentThreadId,
      persona: document.getElementById('personaSelect')?.value || 'executive',
      tone: document.getElementById('toneSelect')?.value || 'dynamic',
      voice_mode: isLiveOverlayOpen
    };

    const imgUrlToSend = uploadedImageUrl || (localImgDataUrl && localImgDataUrl.length < 500000 ? localImgDataUrl : null);
    if (imgUrlToSend) {
      payload.image_url = imgUrlToSend;
    }
    if (extractedImageOcr) {
      payload.image_ocr_text = extractedImageOcr;
    }
    
    // UI Feedback for latency
    const sendBtn = document.querySelector('.send-btn');
    if (sendBtn) sendBtn.disabled = true;
    input.disabled = true;
    input.placeholder = "Mikey is thinking...";
    
    const reqId = "req_" + Date.now();
    
    if (chatAbortController) chatAbortController.abort();
    chatAbortController = new AbortController();
    
    isStreamActive = true;
    setVoiceState('PROCESSING');

    console.log(`\nNEURAL LINK BROWSER REQUEST`);
    console.log(`URL: ${window.location.origin}/stream_chat`);
    console.log(`METHOD: POST`);
    console.log(`BODY: ${JSON.stringify(payload).substring(0, 150)}...`);
    console.log(`REQUEST ID (CLIENT): ${reqId}\n`);
    
    let fullReply = '';
    let streamBubbleDiv = null;

    try {
      const res = await fetch('/stream_chat', {
        signal: chatAbortController.signal,
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      
      removeTyping(tId);
      
      if (res.ok) {
        // Create empty message bubble
        const msgId = 'msg-' + Date.now();
        const box = document.getElementById('messages');
        const div = document.createElement('div');
        div.id = msgId; div.className = 'msg bot';
        div.innerHTML = `<div class="avatar bot-av">✦</div><div class="bubble bot-bubble"></div>`;
        box.appendChild(div);
        streamBubbleDiv = div;
        
        const bubble = div.querySelector('.bubble');
        
        // Read the stream
        const reader = res.body.getReader();
        const decoder = new TextDecoder('utf-8');
        
        let unvoicedText = '';
        let hasSpokenFirstChunk = false;
        let lastRenderAt = 0;
        const prefs = langConfig[currentLang];
        
        while (true) {
          let done, value;
          try {
            const result = await reader.read();
            done = result.done;
            value = result.value;
          } catch (err) {
            isStreamActive = false;
            if (err.name === 'AbortError' || err.code === 20) {
              console.log("Chat aborted by user.");
              break;
            }
            // If we already received chunks (like "Hi! What's on your mind?"), keep the answer!
            if (fullReply.trim()) {
              console.warn("Stream interrupted midway, preserving received answer:", err);
              break;
            }
            throw err;
          }
          
          const shouldSpeak = isLiveMode || document.getElementById('ttsToggle')?.checked;
          if (done) {
            isStreamActive = false;
            if (unvoicedText.trim() && shouldSpeak) {
               const clean = cleanTextForSpeech(unvoicedText);
               if (clean) voiceQueue.add(clean, prefs.ttsLang);
               unvoicedText = "";
            }
            if (!voiceQueue.isPlaying && voiceQueue.queue.length === 0) {
              setVoiceState('IDLE');
              if (isLiveMode && !isLiveMuted) scheduleStartListening(180);
            }
            break;
          }
          
          const chunk = decoder.decode(value, { stream: true });
          fullReply += chunk;
          unvoicedText += chunk;
          if (isLiveOverlayOpen) {
            updateLiveSubtitles(null, cleanTextForSpeech(fullReply));
          }
          
          // Chunk by sentence boundaries if TTS is on or in Live Talk Mode
          if (shouldSpeak) {
             while (true) {
               const terminatorRegex = (!hasSpokenFirstChunk && unvoicedText.length >= 18)
                 ? /(?:[\r\n]+|(?<!\b\d)(?<!\b(?:Mr|Mrs|Ms|Dr|Prof|vs|etc|approx|dept|jr|sr|No))[.!?]+(?!\d)|(?<!\b\d)[,:;]+(?!\d))(?=\s+)/i
                 : /(?:[\r\n]+|(?<!\b\d)(?<!\b(?:Mr|Mrs|Ms|Dr|Prof|vs|etc|approx|dept|jr|sr|No))[.!?]+(?!\d))(?=\s+)/i;

               const sentenceMatch = unvoicedText.match(terminatorRegex);
               if (!sentenceMatch) break;

               const endIndex = sentenceMatch.index + sentenceMatch[0].length;
               const sentence = unvoicedText.substring(0, endIndex);
               unvoicedText = unvoicedText.substring(endIndex).replace(/^[\s\r\n]+/, '');

               const clean = cleanTextForSpeech(sentence);
               // Must have meaningful speech content (at least 2 letters/digits, not just a standalone bullet/marker)
               if (clean && /[a-zA-Z0-9\u0C00-\u0C7F]{2,}/.test(clean)) {
                 hasSpokenFirstChunk = true;
                 voiceQueue.add(clean, prefs.ttsLang);
               }
             }
          }
          
          const nowTs = performance.now();
          if (!isLiveOverlayOpen && nowTs - lastRenderAt >= 65) {
            bubble.innerHTML = formatMarkdown(fullReply);
            box.scrollTop = box.scrollHeight;
            lastRenderAt = nowTs;
          }
        }
        
        if (fullReply) {
          bubble.innerHTML = formatMarkdown(fullReply);
          box.scrollTop = box.scrollHeight;
          renderMermaidDiagrams(bubble);
        }
        
        // Attach Claude-style bot action buttons after stream completes
        if (!div.querySelector('.msg-actions') && fullReply.trim()) {
          div.insertAdjacentHTML('beforeend', createBotActionsHtml());
        }

        // Cleanup and save after stream ends
        if (fullReply.trim()) {
          chatHistory.push({ role: 'assistant', content: fullReply });
          saveCurrentThread();
        }
        
        if (!shouldSpeak) {
          setVoiceState('IDLE');
          if (isLiveMode && !isLiveMuted) scheduleStartListening(180);
        }

      } else {
        throw new Error(`Stream endpoint returned ${res.status}`);
      }
    } catch (streamErr) {
      isStreamActive = false;
      if (streamErr.name === 'AbortError' || streamErr.code === 20) {
        console.log('Stream aborted.');
        return;
      }

      // If we already received chunks from the stream, do not treat as fatal error
      if (fullReply && fullReply.trim()) {
        console.log('Stream completed with received content.');
        return;
      }

      // Remove the empty stream bubble if one was created
      if (streamBubbleDiv) {
        streamBubbleDiv.remove();
        streamBubbleDiv = null;
      }

      console.warn('Stream failed, attempting fallback to /chat endpoint:', streamErr);

      // Attempt transparent fallback to non-streaming /chat
      try {
        const fallbackRes = await fetch('/chat', {
          signal: chatAbortController.signal,
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });

        removeTyping(tId);

        if (fallbackRes.ok) {
          const fallbackData = await fallbackRes.json();
          const replyText = fallbackData.reply || '';
          if (replyText) {
            appendMsg('bot', replyText, '✦');
            chatHistory.push({ role: 'assistant', content: replyText });
            saveCurrentThread();
            if (isLiveOverlayOpen) {
              updateLiveSubtitles(null, cleanTextForSpeech(replyText));
            }
            const shouldSpeak = isLiveMode || document.getElementById('ttsToggle')?.checked;
            if (shouldSpeak) {
              const clean = cleanTextForSpeech(replyText);
              if (clean) voiceQueue.add(clean, langConfig[currentLang]?.ttsLang);
            } else {
              setVoiceState('IDLE');
              if (isLiveMode && !isLiveMuted) scheduleStartListening(550);
            }
            return;
          }
        }
        throw new Error(`Fallback returned ${fallbackRes.status}`);
      } catch (fallbackErr) {
        if (fallbackErr.name === 'AbortError' || fallbackErr.code === 20) {
          return;
        }
        console.error('Both stream and fallback chat failed:', fallbackErr);
        removeTyping(tId);
        lastFailedMessage = text;

        // Restore prompt into input if input is currently empty
        if (!input.value) {
          input.value = text;
        }

        if (isLiveOverlayOpen) {
          updateLiveSubtitles(null, 'Connection issue — please try speaking again.');
        } else {
          appendConnectionError();
        }
        setVoiceState('IDLE');
        if (isLiveMode && !isLiveMuted) setTimeout(startListening, isLiveOverlayOpen ? 400 : 500);
      }
    } finally {
      isStreamActive = false;
      if (sendBtn) sendBtn.disabled = false;
      input.disabled = false;
      input.placeholder = langConfig[currentLang]?.placeholder || "Enter message...";
      if (!isLiveOverlayOpen) input.focus();
      const stopBtn = document.getElementById('stopChatBtn');
      if (stopBtn && voiceState !== 'SPEAKING') stopBtn.style.display = 'none';
    }
  }

// Vision Key Modal Functions
function openVisionKeyModal() {
  const m = document.getElementById('visionModal');
  if (m) m.style.display = 'flex';
}
function closeVisionKeyModal() {
  const m = document.getElementById('visionModal');
  if (m) m.style.display = 'none';
}
async function saveGeminiKey() {
  const key = document.getElementById('geminiKeyInput').value.trim();
  if (!key) return;
  const statusDiv = document.getElementById('visionKeyStatus');
  statusDiv.style.color = '#00f2fe';
  statusDiv.textContent = 'Verifying key with Google Gemini...';
  try {
    const res = await fetch('/api/save-gemini-key', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: key })
    });
    const data = await res.json();
    if (res.ok) {
      statusDiv.style.color = '#34d399';
      statusDiv.textContent = '✅ ' + data.message;
      setTimeout(() => { closeVisionKeyModal(); }, 1500);
    } else {
      statusDiv.style.color = '#f87171';
      statusDiv.textContent = '❌ ' + (data.detail || 'Verification failed');
    }
  } catch (e) {
    statusDiv.style.color = '#f87171';
    statusDiv.textContent = '❌ Network error: ' + e.message;
  }
}

// init
window.addEventListener('DOMContentLoaded', () => {
  // Initialization now handled after loadAccount() to prevent Guest/User thread bleeding
});