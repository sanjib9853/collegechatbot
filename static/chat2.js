// ══════════════════════════════════════════════════════════════════════════════
// CTC Chatbot — chat2.js
// Features: typewriter animation · smart card formatter · reaction buttons
// ══════════════════════════════════════════════════════════════════════════════

const chatBox = document.getElementById("chatBox");
const userInput = document.getElementById("userInput");

// CHAT_ENDPOINT and IS_STUDENT injected by index.html
// IS_LOGGED_IN, IS_STUDENT, CHAT_ENDPOINT


// ── Scroll ─────────────────────────────────────────────────────────────────────
function scrollToBottom() {
    chatBox.scrollTo({ top: chatBox.scrollHeight, behavior: "smooth" });
}


// ── Typing indicator ───────────────────────────────────────────────────────────
function showTyping() {
    const d = document.createElement("div");
    d.className = "bot-msg typing-indicator fade-in";
    d.id = "typingIndicator";
    d.innerHTML = '<span class="dot"></span><span class="dot"></span><span class="dot"></span>';
    chatBox.appendChild(d);
    scrollToBottom();
}
function hideTyping() {
    const t = document.getElementById("typingIndicator");
    if (t) t.remove();
}


// ── Typewriter animation ───────────────────────────────────────────────────────
// Streams plain text character by character into a div
async function typewriterText(el, text, speed = 18) {
    el.textContent = "";
    for (let i = 0; i < text.length; i++) {
        el.textContent += text[i];
        scrollToBottom();
        await new Promise(r => setTimeout(r, speed));
    }
}

// Reveals pre-built HTML word by word (safe, no XSS)
async function typewriterHTML(el, html, speed = 22) {
    el.innerHTML = "";
    // Build a hidden clone, then copy children one word-group at a time
    const tmp = document.createElement("div");
    tmp.innerHTML = html;
    // Flatten to a list of nodes
    async function revealNode(src, dst) {
        for (const child of src.childNodes) {
            if (child.nodeType === Node.TEXT_NODE) {
                const words = child.textContent.split(/(\s+)/);
                for (const word of words) {
                    dst.appendChild(document.createTextNode(word));
                    scrollToBottom();
                    if (word.trim()) await new Promise(r => setTimeout(r, speed));
                }
            } else {
                const clone = child.cloneNode(false);
                dst.appendChild(clone);
                await revealNode(child, clone);
            }
        }
    }
    await revealNode(tmp, el);
    scrollToBottom();
}


// ── Smart card formatter ───────────────────────────────────────────────────────
// Detects topic from answer text and renders the right card style

const CARD_STYLES = {
    person: { icon: "👤", color: "#0d2147", bg: "#eef2ff" },
    course: { icon: "🎓", color: "#1565c0", bg: "#e3f2fd" },
    hostel: { icon: "🏠", color: "#2e7d32", bg: "#e8f5e9" },
    placement: { icon: "💼", color: "#6a1b9a", bg: "#f3e5f5" },
    admission: { icon: "📋", color: "#e65100", bg: "#fff3e0" },
    facilities: { icon: "🏛️", color: "#00695c", bg: "#e0f2f1" },
    contact: { icon: "📞", color: "#c62828", bg: "#ffebee" },
    about: { icon: "ℹ️", color: "#1565c0", bg: "#e3f2fd" },
    social: { icon: "🌐", color: "#1a237e", bg: "#e8eaf6" },
    fees: { icon: "💰", color: "#f57f17", bg: "#fffde7" },
    default: { icon: "💬", color: "#37474f", bg: "#f5f5f5" },
};

function detectCardType(text, topic) {
    const t = (text + " " + (topic || "")).toLowerCase();
    if (/principal|vice.?principal|dean|chairman|director|warden|officer|manoj|krishnasis|bhabani|gyanendra/.test(t)) return "person";
    if (/bca|bba|b\.sc|bachelor|course|program|degree|data science|computer/.test(t)) return "course";
    if (/hostel|accommodation|dormitory|boys hostel|girls hostel|boarding/.test(t)) return "hostel";
    if (/placement|recruiter|tcs|infosys|wipro|capgemini|job|career|lpa/.test(t)) return "placement";
    if (/admission|apply|eligib|document|certificate|enroll|registration|entrance/.test(t)) return "admission";
    if (/facilit|lab|library|wifi|internet|canteen|bus|transport|sport/.test(t)) return "facilities";
    if (/phone|email|contact|call|reach|office/.test(t)) return "contact";
    if (/facebook|instagram|social|website|online/.test(t)) return "social";
    if (/fee|cost|tuition|scholarship|payment/.test(t)) return "fees";
    if (/established|affiliated|aicte|utkal|private|government|about/.test(t)) return "about";
    return "default";
}

// Parse pipe-separated list into array
function pipeSplit(text) {
    return text.split("|").map(s => s.trim()).filter(Boolean);
}

// ── Parse course list from server answer text ──────────────────────────────────
// Server sends: "...offers 4 programs: Name (shortcode) (duration), Name2 ..."
// Parses each course name and duration directly from the JSON-driven answer text.
// No hardcoded durations — whatever is in the JSON is what gets displayed.
function parseCoursesFromText(text) {
    const COURSE_META = [
        { pattern: /BCA/i, code: "BCA", icon: "💻", label: "Bachelor of Computer Applications" },
        { pattern: /BBA/i, code: "BBA", icon: "📊", label: "Bachelor of Business Administration" },
        { pattern: /B\.Sc\.?\s*CS|Computer Science/i, code: "B.Sc CS", icon: "🖥️", label: "B.Sc Computer Science" },
        { pattern: /B\.Sc\.?\s*DS|Data Science/i, code: "B.Sc DS", icon: "📈", label: "B.Sc Data Science" },
    ];

    // Strip the intro prefix so we only parse the list part
    // e.g. "Creative Techno College offers 4 programs: BCA (4 years), BBA (4 years)..."
    const listPart = text.replace(/^.*?(?:programs?|offers?):\s*/i, "").replace(/\.\s*All are.*$/i, "");

    // Each segment: "Full Name (shortcode) (duration)" or "Full Name (duration)"
    // Split on ", " boundaries then parse
    const segments = listPart.split(/,\s*/);
    const courses = [];

    for (const seg of segments) {
        if (!seg.trim()) continue;

        // Extract ALL parenthesised groups
        const parens = [...seg.matchAll(/\(([^)]+)\)/g)].map(m => m[1].trim());

        // Duration is the group that contains "year" or digits+year pattern
        const dur = parens.find(p => /year/i.test(p)) || parens[parens.length - 1] || "";
        const durFormatted = dur.replace(/\b\w/g, c => c.toUpperCase()); // "4 years" → "4 Years"

        const meta = COURSE_META.find(m => m.pattern.test(seg)) || null;
        if (!meta) continue;

        courses.push({ code: meta.code, full: meta.label, icon: meta.icon, dur: durFormatted });
    }

    return courses;
}

// Build a formatted card HTML from answer text
function buildCard(text, topic) {
    const type = detectCardType(text, topic);
    const style = CARD_STYLES[type] || CARD_STYLES.default;

    // ── People card — structured layout with sub-points ──────────────────────
    if (type === "person") {
        // Multiple people (pipe-separated contacts from contact.json)
        if (text.includes("|") && text.match(/Ph:/)) {
            const people = pipeSplit(text);
            let rows = people.map(p => {
                const ph = p.match(/Ph:\s*(\+?[\d\s]{10,})/);
                const nm = p.replace(/Ph:.*/, "").replace(/—/, "").trim();
                return `<div class="ctc-person-row">
                    <span class="ctc-person-name">👤 ${nm}</span>
                    ${ph ? `<a href="tel:+91${ph[1].replace(/\D/g, "")}" class="ctc-person-phone">📞 ${ph[1].trim()}</a>` : ""}
                </div>`;
            }).join("");
            return `<div class="ctc-card ctc-card-person">
                <div class="ctc-card-header" style="background:${style.color}">
                    <span>${style.icon}</span><span>Contact Details</span>
                </div>
                <div class="ctc-card-body">${rows}</div>
            </div>`;
        }

        // Single person — parse name, role, phone, email from enriched answer
        // Format: "Name is the Role | Phone: +91 XXXXXXXX | Email: x | Role: y"
        const parts = text.split("|").map(s => s.trim());
        const mainText = parts[0];
        const nameMatch = mainText.match(/^(Mr\.|Ms\.|Er\.|Dr\.)\s+[\w\s]+/i);
        const name = nameMatch ? nameMatch[0].trim() : "";

        const phoneMatch = text.match(/Phone[:\s]+(\+?\d[\d\s]{9,})/i);
        const emailMatch = text.match(/Email[:\s]+([\w._%+\-]+@[\w.\-]+\.[a-z]{2,})/i);
        const roleMatch = text.match(/Role[:\s]+([^|]+)/i);
        const phone = phoneMatch ? phoneMatch[1].trim().replace(/\s/g, "") : "";
        const email = emailMatch ? emailMatch[1].trim() : "";
        const role = roleMatch ? roleMatch[1].trim() : "";

        // Build sub-points like the screenshot
        const desc = mainText.replace(/Phone:.*/i, "").replace(/Email:.*/i, "").trim();
        let subpoints = `<div class="ctc-subpoint"><span class="ctc-sub-icon">👤</span><span>${desc}</span></div>`;
        if (role) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">🏷️</span><span><strong>Role:</strong> ${role}</span></div>`;
        if (phone) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">📞</span><span><strong>Phone:</strong> <a href="tel:${phone}" class="ctc-inline-link">${phone}</a></span></div>`;
        if (email) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">📧</span><span><strong>Email:</strong> <a href="mailto:${email}" class="ctc-inline-link">${email}</a></span></div>`;

        return `<div class="ctc-card ctc-card-person">
            <div class="ctc-card-header" style="background:${style.color}">
                <span>${style.icon}</span><span>${name || "College Personnel"}</span>
            </div>
            <div class="ctc-card-body ctc-subpoints-body">${subpoints}</div>
        </div>`;
    }

    // ── Course card ────────────────────────────────────────────────────────────
    if (type === "course") {
        // If it's a list of courses — parse durations from JSON-driven server text
        if (/4 programs|offers:/i.test(text)) {
            const courses = parseCoursesFromText(text);
            const rows = courses.map((c, i) => `
                <div style="
                    display:flex;align-items:center;gap:12px;
                    padding:10px 14px;
                    background:${i % 2 === 0 ? '#f0f4ff' : '#fff'};
                    border-radius:10px;margin-bottom:8px;
                    border-left:4px solid ${style.color};
                ">
                    <span style="font-size:1.5rem;flex-shrink:0">${c.icon}</span>
                    <div style="flex:1;min-width:0">
                        <div style="font-weight:700;color:#1a237e;font-size:.95rem">${c.code}</div>
                        <div style="color:#555;font-size:.8rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${c.full}</div>
                    </div>
                    <span style="
                        background:#e3f2fd;color:${style.color};
                        font-size:.75rem;font-weight:700;
                        padding:3px 10px;border-radius:20px;
                        white-space:nowrap;flex-shrink:0
                    ">⏱ ${c.dur}</span>
                </div>`).join("");
            return `<div class="ctc-card ctc-card-course">
                <div class="ctc-card-header" style="background:${style.color}">
                    <span>${style.icon}</span><span>Programs Offered</span>
                </div>
                <div class="ctc-card-body" style="padding:12px">
                    ${rows}
                    <div style="font-size:.75rem;color:#999;margin-top:4px;text-align:center">All programs are full-time</div>
                </div>
            </div>`;
        }
        // Single course detail
        return `<div class="ctc-card ctc-card-course">
            <div class="ctc-card-header" style="background:${style.color}">
                <span>${style.icon}</span><span>Course Details</span>
            </div>
            <div class="ctc-card-body">
                <p class="ctc-card-text">${text}</p>
            </div>
        </div>`;
    }

    // ── Hostel card ────────────────────────────────────────────────────────────
    if (type === "hostel") {
        const items = [
            { icon: "🏠", label: "Boys Hostel", desc: "Located in Angul city near college" },
            { icon: "🏠", label: "Girls Hostel", desc: "Located at Baluakata campus" },
            { icon: "🚌", label: "Transport", desc: "College bus available for students" },
        ];
        const rows = items.map(i =>
            `<div class="ctc-hostel-row">
                <span class="ctc-hostel-icon">${i.icon}</span>
                <div><strong>${i.label}</strong><br><small>${i.desc}</small></div>
            </div>`
        ).join("");
        return `<div class="ctc-card ctc-card-hostel">
            <div class="ctc-card-header" style="background:${style.color}">
                <span>${style.icon}</span><span>Hostel & Accommodation</span>
            </div>
            <div class="ctc-card-body">${rows}
                <p class="ctc-card-note">${text}</p>
            </div>
        </div>`;
    }

    // ── Placement card ─────────────────────────────────────────────────────────
    if (type === "placement") {
        const recruiters = ["TCS", "Capgemini", "Wipro", "LTI", "Deloitte", "Infosys", "Cognizant"];
        const chips = recruiters.map(r =>
            `<span class="ctc-recruiter-chip">${r}</span>`
        ).join("");
        return `<div class="ctc-card ctc-card-placement">
            <div class="ctc-card-header" style="background:${style.color}">
                <span>${style.icon}</span><span>Placement & Career</span>
            </div>
            <div class="ctc-card-body">
                <p class="ctc-card-text">${text.replace(/Top recruiters:.*/is, "").trim()}</p>
                <div class="ctc-recruiters-label">🏢 Top Recruiters</div>
                <div class="ctc-recruiters-grid">${chips}</div>
            </div>
        </div>`;
    }

    // ── Facilities card ────────────────────────────────────────────────────────
    if (type === "facilities") {
        const items = pipeSplit(text);
        const icons = ["📚", "💻", "⚽", "🚌", "🍽️", "🏠", "🎯", "💼"];
        const rows = items.map((item, i) =>
            `<div class="ctc-facility-row">
                <span class="ctc-facility-icon">${icons[i] || "✅"}</span>
                <span>${item}</span>
            </div>`
        ).join("");
        return `<div class="ctc-card ctc-card-facilities">
            <div class="ctc-card-header" style="background:${style.color}">
                <span>${style.icon}</span><span>Campus Facilities</span>
            </div>
            <div class="ctc-card-body">${rows}</div>
        </div>`;
    }

    // ── About card — structured subpoints ─────────────────────────────────────
    if (type === "about") {
        // Parse key fields from the enriched about answer
        const estMatch = text.match(/Established[:\s]+([\d]+)/i);
        const affMatch = text.match(/Affiliated to[:\s]+([^.]+)/i);
        const aprMatch = text.match(/Approval[:\s]+([^.]+)/i);
        const phMatch = text.match(/Phone[:\s]+(\+?\d[\d\s]{9,})/i);
        const webMatch = text.match(/Website[:\s]+(https?:\/\/[^\s|]+)/i);
        const locMatch = text.match(/Located at ([^.]+)/i);
        // Main description (first sentence)
        const desc = text.split(".")[0].trim();
        let subpoints = `<div class="ctc-subpoint"><span class="ctc-sub-icon">🏛️</span><span>${desc}.</span></div>`;
        if (estMatch) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">📅</span><span><strong>Established:</strong> ${estMatch[1]}</span></div>`;
        if (affMatch) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">🎓</span><span><strong>Affiliated to:</strong> ${affMatch[1].trim()}</span></div>`;
        if (aprMatch) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">✅</span><span><strong>Approved by:</strong> AICTE</span></div>`;
        if (locMatch) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">📍</span><span><strong>Address:</strong> ${locMatch[1].trim()}</span></div>`;
        if (phMatch) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">📞</span><span><strong>Phone:</strong> <a href="tel:+91${phMatch[1].replace(/\D/g, '')}" class="ctc-inline-link">${phMatch[1].trim()}</a></span></div>`;
        if (webMatch) subpoints += `<div class="ctc-subpoint"><span class="ctc-sub-icon">🌐</span><span><strong>Website:</strong> <a href="${webMatch[1]}" target="_blank" class="ctc-inline-link">${webMatch[1]}</a></span></div>`;
        return `<div class="ctc-card ctc-card-about">
            <div class="ctc-card-header" style="background:${style.color}">
                <span>${style.icon}</span><span>Creative Techno College, Angul</span>
            </div>
            <div class="ctc-card-body ctc-subpoints-body">${subpoints}</div>
        </div>`;
    }

    // ── Default card ───────────────────────────────────────────────────────────
    return `<div class="ctc-card ctc-card-default">
        <div class="ctc-card-header" style="background:${style.color}">
            <span>${style.icon}</span><span>Creative Techno College</span>
        </div>
        <div class="ctc-card-body">
            <p class="ctc-card-text">${text}</p>
        </div>
    </div>`;
}


// ── Append plain bubble ────────────────────────────────────────────────────────
function appendMessage(text, cls) {
    const div = document.createElement("div");
    div.className = `${cls} fade-in`;
    div.textContent = text;
    chatBox.appendChild(div);
    scrollToBottom();
    return div;
}

function appendHTML(html, cls) {
    const div = document.createElement("div");
    div.className = `${cls} fade-in`;
    div.innerHTML = html;
    chatBox.appendChild(div);
    scrollToBottom();
    return div;
}


// ── Render links ───────────────────────────────────────────────────────────────
function renderLinks(links) {
    if (!links || links.length === 0) return;
    const container = document.createElement("div");
    container.className = "links-container fade-in";
    links.forEach(link => {
        const a = document.createElement("a");
        a.href = link.url;
        a.textContent = link.label;
        a.className = "action-link";
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        container.appendChild(a);
    });
    chatBox.appendChild(container);
    scrollToBottom();
}


// ── Render suggestions ─────────────────────────────────────────────────────────
function renderSuggestions(suggestions) {
    if (!suggestions || suggestions.length === 0) return;
    document.querySelectorAll(".suggestion-container").forEach(el => el.remove());
    const container = document.createElement("div");
    container.className = "suggestion-container fade-in";
    const prompt = document.createElement("div");
    prompt.className = "suggestion-prompt";
    prompt.textContent = "People also ask:";
    container.appendChild(prompt);
    suggestions.forEach(sugg => {
        const btn = document.createElement("button");
        btn.className = "sugg-chip";
        btn.textContent = sugg;
        btn.onclick = () => sendQuickMsg(sugg);
        container.appendChild(btn);
    });
    chatBox.appendChild(container);
    scrollToBottom();
}


// ── Reaction buttons ───────────────────────────────────────────────────────────
function addReactions(msgDiv) {
    const wrap = document.createElement("div");
    wrap.className = "reactions";
    ["👍", "👎"].forEach(emoji => {
        const btn = document.createElement("button");
        btn.className = "reaction-btn";
        btn.textContent = emoji;
        btn.onclick = () => {
            if (btn.classList.contains("reacted")) return;
            wrap.querySelectorAll(".reaction-btn").forEach(b => {
                b.classList.remove("reacted");
                b.disabled = true;
            });
            btn.classList.add("reacted");
            const thanks = wrap.querySelector(".reaction-thanks");
            if (thanks) {
                thanks.textContent = emoji === "👍"
                    ? "Thanks for your feedback! 😊"
                    : "Sorry! We'll improve.";
                thanks.style.display = "block";
            }
        };
        wrap.appendChild(btn);
    });
    const thanks = document.createElement("div");
    thanks.className = "reaction-thanks";
    wrap.appendChild(thanks);
    msgDiv.appendChild(wrap);
}


// ── Trending ───────────────────────────────────────────────────────────────────
async function loadTrending() {
    try {
        const res = await fetch("/trending");
        const data = await res.json();
        if (!data.trending || !data.trending.length) return;
        const bar = document.getElementById("quickActions");
        bar.querySelectorAll(".trending-btn").forEach(b => b.remove());
        data.trending.slice(0, 3).forEach(topic => {
            const btn = document.createElement("button");
            btn.className = "chat-link quick-btn trending-btn";
            btn.textContent = "🔥 " + topic;
            btn.onclick = () => sendQuickMsg(topic);
            bar.appendChild(btn);
        });
    } catch (_) { }
}


// ── Session history ────────────────────────────────────────────────────────────
const SESSION_KEY = "ctc_chat_history";

function saveHistory(role, content) {
    try {
        const h = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "[]");
        h.push({ role, content, time: Date.now() });
        if (h.length > 20) h.splice(0, h.length - 20);
        sessionStorage.setItem(SESSION_KEY, JSON.stringify(h));
    } catch (_) { }
}

function loadHistory() {
    try {
        const h = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "[]");
        if (!h.length) return;
        const notice = document.createElement("div");
        notice.className = "history-notice fade-in";
        notice.innerHTML = `
            <p>📜 You have ${h.length} messages from this session.</p>
            <button class="btn-history" onclick="restoreHistory()">Restore Chat</button>
            <button class="btn-clear"   onclick="clearHistory()">Start Fresh</button>`;
        chatBox.appendChild(notice);
        scrollToBottom();
    } catch (_) { }
}

function restoreHistory() {
    try {
        const h = JSON.parse(sessionStorage.getItem(SESSION_KEY) || "[]");
        chatBox.querySelectorAll(".history-notice").forEach(el => el.remove());
        h.forEach(msg => appendMessage(msg.content,
            msg.role === "user" ? "user-msg" : "bot-msg"));
        scrollToBottom();
    } catch (_) { }
}

function clearHistory() {
    sessionStorage.removeItem(SESSION_KEY);
    chatBox.querySelectorAll(".history-notice").forEach(el => el.remove());
}


// ── Personal data formatters ───────────────────────────────────────────────────
function formatAssignments(data) {
    if (!data.assignments || !data.assignments.length)
        return `<div style="color:var(--success-color)">✅ No pending assignments right now! 🎉</div>`;
    let html = `<div><strong>📝 Your Pending Assignments</strong><br><br>`;
    data.assignments.forEach((a, i) => {
        const c = a.overdue ? "#f44336" : "#004aad";
        const bg = a.overdue ? "#fff8f8" : "#f0f4ff";
        html += `<div style="border-left:4px solid ${c};padding:8px 12px;margin-bottom:10px;background:${bg};border-radius:6px;">
            <strong>${i + 1}. ${a.title}</strong><br>
            <small style="color:#666">📚 ${a.subject || a.course} | 🗓 ${a.due_date}
            ${a.has_file ? " | 📎 File" : ""}
            ${a.overdue ? ` <span style="color:#f44336">⛔ Closed</span>` : ""}</small>
            ${a.has_file ? `<br><a href="/assignments/${a.id}/download" style="font-size:.8rem;color:#004aad;font-weight:600">📥 Download →</a>` : ""}
        </div>`;
    });
    html += `<small style="color:#888">→ <a href="/assignments">All Assignments</a></small></div>`;
    return html;
}

function formatResults(data) {
    if (!data.results || !data.results.length)
        return `<div>📊 No results for Semester ${data.semester || ""} yet.</div>`;
    let html = `<div><strong>📊 Semester ${data.semester} Results</strong><br><br>
    <table style="width:100%;border-collapse:collapse;font-size:.85rem">
    <thead><tr style="background:#f0f4ff;color:#004aad">
    <th style="padding:6px 10px;text-align:left">Subject</th>
    <th style="padding:6px 8px;text-align:center">UT1<br><small>/20</small></th>
    <th style="padding:6px 8px;text-align:center">Int1<br><small>/40</small></th>
    <th style="padding:6px 8px;text-align:center">UT2<br><small>/20</small></th>
    <th style="padding:6px 8px;text-align:center">Int2<br><small>/40</small></th>
    <th style="padding:6px 8px;text-align:center">Total<br><small>/120</small></th>
    </tr></thead><tbody>`;
    data.results.forEach((r, i) => {
        const bg = i % 2 === 0 ? "#fafafa" : "#fff";
        html += `<tr style="background:${bg};border-bottom:1px solid #eee">
        <td style="padding:6px 10px;font-weight:600">${r.subject}</td>
        <td style="padding:6px 8px;text-align:center">${r.ut1 ?? '—'}</td>
        <td style="padding:6px 8px;text-align:center">${r.internal1 ?? '—'}</td>
        <td style="padding:6px 8px;text-align:center">${r.ut2 ?? '—'}</td>
        <td style="padding:6px 8px;text-align:center">${r.internal2 ?? '—'}</td>
        <td style="padding:6px 8px;text-align:center;font-weight:700;color:#004aad">${r.total ?? '—'}</td>
        </tr>`;
    });
    html += `</tbody></table><small style="color:#888;margin-top:8px;display:block">→ <a href="/results">View Full Result Sheet</a></small></div>`;
    return html;
}

function formatNotices(data) {
    if (!data.notices || !data.notices.length)
        return `<div>📭 No notices right now.</div>`;
    const colors = { urgent: "#f44336", normal: "#4caf50", info: "#2196f3" };
    let html = `<div><strong>📢 Latest Notices</strong><br><br>`;
    data.notices.forEach(n => {
        const c = colors[n.priority] || "#666";
        html += `<div style="border-left:4px solid ${c};padding:10px 14px;margin-bottom:10px;background:#fafafa;border-radius:6px">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px">
            <strong>${n.title}</strong>
            <span style="font-size:.72rem;background:${c}22;color:${c};padding:2px 8px;border-radius:10px;font-weight:700">${n.priority.toUpperCase()}</span>
        </div>
        <div style="font-size:.85rem;color:#555;margin-top:6px">${n.body}</div>
        <div style="font-size:.75rem;color:#999;margin-top:4px">📅 ${n.date}</div>
        </div>`;
    });
    const noticeLink = IS_STUDENT ? "/notices" : "/public/notices";
    html += `<small style="color:#888">→ <a href="${noticeLink}">View All Notices</a></small></div>`;
    return html;
}


// ── Keyword matchers for personal data ─────────────────────────────────────────
const ASSIGNMENT_KW = [
    "my assignment", "pending assignment", "assignment due", "any assignment",
    "assignment given", "given to me", "do i have assignment", "assignment hai",
    "my work", "my task", "show assignment", "show my assignment",
    "view assignment", "check assignment", "mera assignment", "assignment dikhao",
    "assignment", "assignments", "assighnment", "assighnments", "asignment"
];
const RESULT_KW = [
    "my result", "my results", "my marks", "my score", "show result",
    "show my result", "semester result", "my grades", "mera result",
    "marks kya", "did i pass", "view result", "check result", "check my result",
    "result dikhao", "mera marks", "result dekho", "result show",
    "result", "results", "marks", "score", "grades"
];
const NOTICE_KW = [
    "my notice", "any notice", "latest notice", "college notice",
    "notice aaya", "notice hai", "any announcement", "any update", "koi notice",
    "show notice", "show my notice", "view notice", "check notice",
    "notice dikhao", "notice dekho", "notice show", "new notice",
    "notice", "notices", "announcement", "announcements"
];

function matchKW(msg, kws) {
    const l = msg.toLowerCase().replace(/[?!.,]/g, "").trim();
    // Exact full-message match first (catches single word like "result")
    if (kws.includes(l)) return true;
    // Then substring match
    return kws.some(k => k.length > 5 && l.includes(k));
}


// ── Render bot answer — card style consistent across all pages ────────────────
async function renderBotAnswer(text, topic, links, suggestions) {
    hideTyping();

    // Build card HTML and reveal with typewriter animation
    const cardHTML = buildCard(text, topic);
    const wrapper = document.createElement("div");
    wrapper.className = "bot-msg fade-in";
    chatBox.appendChild(wrapper);
    scrollToBottom();

    await typewriterHTML(wrapper, cardHTML, 14);

    // Reactions
    addReactions(wrapper);

    // Links + suggestions below bubble
    renderLinks(links);
    renderSuggestions(suggestions);
    scrollToBottom();

    saveHistory("bot", text);
}


// ── Personal query handler ─────────────────────────────────────────────────────
async function sendPersonalMsg(type) {

    // Visitor trying to access student-only data
    if (!IS_STUDENT && type !== "public notices") {
        appendMessage("Please login as a student to access your personal data.", "bot-msg");
        return;
    }

    const epMap = {
        "my results": "/api/my-results",
        "my assignments": "/api/my-assignments",
        "my notices": "/api/my-notices",
        "public notices": "/api/public-notices",
    };
    const lblMap = {
        "my results": "Show my results",
        "my assignments": "Show my assignments",
        "my notices": "Show notices",
        "public notices": "Show latest notices",
    };

    appendMessage(lblMap[type] || type, "user-msg");
    showTyping();
    try {
        const res = await fetch(epMap[type]);
        const data = await res.json();
        hideTyping();
        let html = "";
        if (type === "my results") html = formatResults(data);
        if (type === "my assignments") html = formatAssignments(data);
        if (type === "my notices" || type === "public notices") html = formatNotices(data);
        if (html) {
            const div = appendHTML(html, "bot-msg");
            addReactions(div);
        } else {
            appendMessage("No data available.", "bot-msg");
        }
    } catch {
        hideTyping();
        appendMessage("Could not fetch data. Please try again.", "bot-msg error-msg");
    }
}


// ── Core send ──────────────────────────────────────────────────────────────────
let isSending = false;

async function sendMessage() {
    if (isSending) return;
    const msg = userInput.value.trim();
    if (!msg) return;

    // Personal data intercept
    if (IS_STUDENT) {
        if (matchKW(msg, ASSIGNMENT_KW)) {
            userInput.value = "";
            appendMessage(msg, "user-msg");
            showTyping();
            try {
                const data = await fetch("/api/my-assignments").then(r => r.json());
                hideTyping();
                const div = appendHTML(formatAssignments(data), "bot-msg");
                addReactions(div);
            } catch { hideTyping(); appendMessage("Could not fetch assignments.", "bot-msg error-msg"); }
            return;
        }
        if (matchKW(msg, RESULT_KW)) {
            userInput.value = "";
            appendMessage(msg, "user-msg");
            showTyping();
            try {
                const data = await fetch("/api/my-results").then(r => r.json());
                hideTyping();
                const div = appendHTML(formatResults(data), "bot-msg");
                addReactions(div);
            } catch { hideTyping(); appendMessage("Could not fetch results.", "bot-msg error-msg"); }
            return;
        }
        if (matchKW(msg, NOTICE_KW)) {
            userInput.value = "";
            appendMessage(msg, "user-msg");
            showTyping();
            try {
                const data = await fetch("/api/my-notices").then(r => r.json());
                hideTyping();
                const div = appendHTML(formatNotices(data), "bot-msg");
                addReactions(div);
            } catch { hideTyping(); appendMessage("Could not fetch notices.", "bot-msg error-msg"); }
            return;
        }
    } else {
        // Visitor: only notices allowed via keyword
        if (matchKW(msg, NOTICE_KW)) {
            userInput.value = "";
            appendMessage(msg, "user-msg");
            showTyping();
            try {
                const data = await fetch("/api/public-notices").then(r => r.json());
                hideTyping();
                const div = appendHTML(formatNotices(data), "bot-msg");
                addReactions(div);
            } catch { hideTyping(); appendMessage("Could not fetch notices.", "bot-msg error-msg"); }
            return;
        }
        // Visitor asks for results/assignments — prompt login
        if (matchKW(msg, RESULT_KW) || matchKW(msg, ASSIGNMENT_KW)) {
            userInput.value = "";
            appendMessage(msg, "user-msg");
            appendHTML("🔒 Please <a href='/login'>login as a student</a> to view your results and assignments.", "bot-msg");
            return;
        }
    }

    // Regular chat
    isSending = true;
    userInput.value = "";
    userInput.disabled = true;

    appendMessage(msg, "user-msg");
    saveHistory("user", msg);
    showTyping();
    document.querySelectorAll(".suggestion-container").forEach(el => el.remove());

    try {
        const response = await fetch(CHAT_ENDPOINT, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: msg })
        });

        if (!response.ok) {
            hideTyping();
            const err = await response.json().catch(() => ({}));
            appendMessage(err.error || "Something went wrong.", "bot-msg error-msg");
            isSending = false; userInput.disabled = false; userInput.focus();
            return;
        }

        // Check if server returned a personal data JSON response (not SSE)
        const contentType = response.headers.get("Content-Type") || "";
        if (contentType.includes("application/json")) {
            const data = await response.json();
            hideTyping();
            let html = "";
            if (data.type === "results") html = formatResults(data);
            if (data.type === "assignments") html = formatAssignments(data);
            if (data.type === "notices") html = formatNotices(data);
            if (html) {
                const div = appendHTML(html, "bot-msg");
                addReactions(div);
            } else {
                appendMessage("No data available.", "bot-msg");
            }
            isSending = false; userInput.disabled = false; userInput.focus();
            return;
        }

        // Read SSE stream
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "", fullText = "", topic = "general";
        let finalLinks = [], finalSuggestions = [];
        let gotDone = false;

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop();
            for (const line of lines) {
                if (!line.startsWith("data: ")) continue;
                try {
                    const data = JSON.parse(line.slice(6));
                    if (data.token) fullText += data.token;
                    if (data.done) {
                        if (data.full) fullText = data.full;
                        if (data.topic) topic = data.topic;
                        finalLinks = data.links || [];
                        finalSuggestions = data.suggestions || [];
                        gotDone = true;
                    }
                } catch (_) { }
            }
        }

        // Render with typewriter + card
        if (fullText) {
            await renderBotAnswer(fullText, topic, finalLinks, finalSuggestions);
        } else {
            hideTyping();
            appendMessage("No response received.", "bot-msg error-msg");
        }

    } catch (err) {
        hideTyping();
        appendMessage("Connection error. Please try again.", "bot-msg error-msg");
        console.error("Chat error:", err);
    }

    isSending = false;
    userInput.disabled = false;
    userInput.focus();
}


// ── Quick send ─────────────────────────────────────────────────────────────────
function sendQuickMsg(msg) {
    if (isSending) return;
    userInput.value = msg;
    sendMessage();
}


// ── Enter key ──────────────────────────────────────────────────────────────────
userInput.addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});


// ── Init ───────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    loadHistory();
    loadTrending();
    userInput.focus();
});