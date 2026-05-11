(function () {
    const STORAGE_KEY = 'resumeScannerChatMessages';

    const el = {
        toggle:       document.getElementById('chatbotToggle'),
        panel:        document.getElementById('chatbotPanel'),
        overlay:      document.getElementById('chatbotOverlay'),
        close:        document.getElementById('chatbotClose'),
        clear:        document.getElementById('chatbotClear'),
        send:         document.getElementById('chatbotSend'),
        input:        document.getElementById('chatbotInput'),
        body:         document.getElementById('chatbotBody'),
        quickActions: document.getElementById('chatbotQuickActions'),
        scoreFill:    document.getElementById('scoreBannerFill')
    };

    if (!el.toggle || !el.panel || !el.body) return;

    const WELCOME = {
        role: 'bot',
        text: window.REPORT_DATA
            ? `Hi! I've loaded your resume analysis — Score: ${window.REPORT_DATA.score}% (${window.REPORT_DATA.label}), ATS: ${window.REPORT_DATA.ats_friendly}. Ask me anything about your results, missing keywords, or how to improve.`
            : "Hi! I'm your AI Resume Assistant. Upload your resume and paste a job description to get a full analysis, then ask me anything about your results.",
        time: now()
    };

    // ── Helpers ───────────────────────────────────────────────────────────────

    function now() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }

    function esc(str) {
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');
    }

    function isMobile() { return window.innerWidth <= 640; }

    function loadMessages() {
        // Always start fresh - do not restore previous messages
        return [WELCOME];
    }

    function saveMessages(msgs) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(msgs));
    }

    // ── Render ────────────────────────────────────────────────────────────────

    function msgEl(msg) {
        const d = document.createElement('div');
        d.className = `chatbot-message ${msg.role}`;
        d.innerHTML = `<div>${esc(msg.text)}</div><small>${esc(msg.time)}</small>`;
        return d;
    }

    function typingEl() {
        const d = document.createElement('div');
        d.className = 'chatbot-message bot';
        d.id = 'chatTyping';
        d.innerHTML = '<div class="chatbot-typing"><span class="chatbot-dot"></span><span class="chatbot-dot"></span><span class="chatbot-dot"></span></div><small>Typing…</small>';
        return d;
    }

    function scrollBottom() {
        requestAnimationFrame(() => {
            el.body.scrollTo({ top: el.body.scrollHeight, behavior: 'smooth' });
        });
    }

    function renderAll(msgs) {
        el.body.innerHTML = '';
        msgs.forEach(m => el.body.appendChild(msgEl(m)));
        scrollBottom();
    }

    // ── API ───────────────────────────────────────────────────────────────────

    async function askGroq(text) {
        const res = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, report: window.REPORT_DATA || null })
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        return data.reply || 'Sorry, I could not get a response.';
    }

    // ── Send ──────────────────────────────────────────────────────────────────

    async function handleSend(text) {
        text = text.trim();
        if (!text) return;

        el.input.value = '';
        el.send.disabled = true;

        const msgs = loadMessages();
        msgs.push({ role: 'user', text, time: now() });
        saveMessages(msgs);
        renderAll(msgs);

        const typing = typingEl();
        el.body.appendChild(typing);
        scrollBottom();

        try {
            const reply = await askGroq(text);
            typing.remove();
            msgs.push({ role: 'bot', text: reply, time: now() });
        } catch {
            typing.remove();
            msgs.push({ role: 'bot', text: 'Sorry, something went wrong. Please try again.', time: now() });
        } finally {
            saveMessages(msgs);
            renderAll(msgs);
            el.send.disabled = false;
            el.input.focus();
        }
    }

    // ── Quick actions ─────────────────────────────────────────────────────────

    function setupQuickActions() {
        const actions = window.REPORT_DATA ? [
            { label: '📊 Why is my score low?',  text: 'Why is my resume score low and what are the main reasons?' },
            { label: '🔑 Missing keywords',       text: 'Which keywords are missing from my resume?' },
            { label: '🤖 Improve ATS score',      text: 'How can I improve my ATS score?' },
            { label: '✍️ Improve my summary',     text: 'How can I improve my resume summary section?' },
            { label: '💼 Job match analysis',     text: 'Is my resume matching the job description well?' },
            { label: '🛠️ Skills to add',          text: 'What skills should I add to my resume?' },
        ] : ((window.ChatbotResponses && window.ChatbotResponses.quickActions) || []);

        actions.forEach(action => {
            const btn = document.createElement('button');
            btn.className = 'chatbot-action-btn';
            btn.type = 'button';
            btn.textContent = action.label;
            btn.addEventListener('click', () => handleSend(action.text));
            el.quickActions.appendChild(btn);
        });
    }

    // ── Sidebar open / close ──────────────────────────────────────────────────

    function openSidebar() {
        el.panel.classList.add('sidebar-open');
        el.panel.setAttribute('aria-hidden', 'false');
        document.body.classList.add('chat-open');

        // Overlay only on mobile
        if (isMobile() && el.overlay) el.overlay.classList.add('active');

        scrollBottom();
        setTimeout(() => el.input && el.input.focus(), 400);

        // Animate score bar
        if (el.scoreFill && window.REPORT_DATA) {
            setTimeout(() => { el.scoreFill.style.width = window.REPORT_DATA.score + '%'; }, 480);
        }
    }

    function closeSidebar() {
        el.panel.classList.remove('sidebar-open');
        el.panel.setAttribute('aria-hidden', 'true');
        document.body.classList.remove('chat-open');
        if (el.overlay) el.overlay.classList.remove('active');
    }

    // ── Init ──────────────────────────────────────────────────────────────────

    function init() {
        // Clear all stored messages on page load for fresh start
        localStorage.removeItem(STORAGE_KEY);
        sessionStorage.clear();
        
        renderAll(loadMessages());
        setupQuickActions();

        el.toggle.addEventListener('click', () =>
            el.panel.classList.contains('sidebar-open') ? closeSidebar() : openSidebar()
        );
        el.close.addEventListener('click', closeSidebar);

        if (el.overlay) el.overlay.addEventListener('click', closeSidebar);

        el.clear.addEventListener('click', () => {
            localStorage.removeItem(STORAGE_KEY);
            const fresh = [WELCOME];
            saveMessages(fresh);
            renderAll(fresh);
        });

        el.send.addEventListener('click', () => handleSend(el.input.value));
        el.input.addEventListener('keydown', e => {
            if (e.key === 'Enter') { e.preventDefault(); handleSend(el.input.value); }
        });

        document.addEventListener('keydown', e => {
            if (e.key === 'Escape' && el.panel.classList.contains('sidebar-open')) closeSidebar();
        });
    }

    init();
})();
