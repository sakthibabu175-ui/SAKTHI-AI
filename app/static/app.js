
const $ = id => document.getElementById(id);

let coding = [];
let lessons = [];
let quiz = [];
let timer = null;
let remaining = 900;

async function get(url, opts) {
    const r = await fetch(url, opts);
    if (!r.ok) throw Error(r.statusText);
    return r.json();
}

function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;",
        '"': "&quot;", "'": "&#39;"
    }[c]));
}

function populateSubjects(items) {
    const el = $("subject-filter");
    el.innerHTML = '<option value="All">All subjects</option>';
    [...new Set(items)].forEach(x => el.add(new Option(x, x)));
}

function populateTopics(items) {
    const el = $("topic-filter");
    el.innerHTML = '<option value="All">All topics</option>';
    [...new Set(items)].forEach(x => el.add(new Option(x, x)));
}

function renderLessons() {
    const sub = $("subject-filter").value;
    const term = $("lesson-search").value.toLowerCase();

    const data = lessons.filter(x =>
        (sub === "All" || x.subject === sub) &&
        (`${x.title} ${x.description}`).toLowerCase().includes(term)
    );

    $("lesson-count").textContent = data.length + " LESSONS";

    $("lesson-grid").innerHTML = data.map(x => `
        <article class="lesson-card">
            <span class="tag">${esc(x.subject)}</span>
            <h3>${esc(x.title)}</h3>
            <p>${esc(x.description)}</p>
            <details>
                <summary>Open lesson and example</summary>
                <pre>${esc(x.example)}</pre>
                <div class="output"><b>Expected output</b><br>${esc(x.output)}</div>
                <p><b>Explanation:</b> ${esc(x.line_by_line)}</p>
            </details>
        </article>
    `).join("") || "<p>No lessons found.</p>";
}

function renderCoding() {
    const topic = $("topic-filter").value;
    const term = $("coding-search").value.toLowerCase();

    const data = coding.filter(x =>
        (topic === "All" || x.topic === topic) &&
        (`${x.title} ${x.topic}`).toLowerCase().includes(term)
    );

    $("coding-count").textContent = data.length + " PROBLEMS";

    $("coding-list").innerHTML = data.map(x => `
        <article class="problem">
            <span class="num">${esc(x.id)}</span>
            <div class="problem-info">
                <b>${esc(x.title)}</b>
                <small>${esc(x.topic)}</small>
            </div>
            ${x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">Practice ↗</a>` : ""}
            <button class="done-btn" data-id="${esc(x.id)}">Mark done</button>
        </article>
    `).join("") || "<p>No coding problems found.</p>";

    document.querySelectorAll(".done-btn").forEach(b => {
        b.onclick = async () => {
            try {
                await get(`/api/coding/${encodeURIComponent(b.dataset.id)}/complete`, {
                    method: "POST"
                });
                b.textContent = "✓ Saved";
                b.disabled = true;
            } catch (e) {
                alert("Could not save progress: " + e.message);
            }
        };
    });
}

function renderProgress(p) {
    const completed = p.completed || [];
    const attempts = p.attempts || [];

    $("progress-area").innerHTML = `
        <h3>${completed.length} activities completed</h3>
        ${completed.length
            ? "<ul>" + completed.map(x =>
                `<li>${esc(x.activity_name)} · ${esc(x.completed_at)}</li>`
            ).join("") + "</ul>"
            : "<p>No completed activities yet.</p>"}
        <h3>Recent aptitude tests</h3>
        ${attempts.length
            ? "<ul>" + attempts.map(x =>
                `<li>${esc(x.topic)} — ${x.score}/${x.total}</li>`
            ).join("") + "</ul>"
            : "<p>No tests attempted yet.</p>"}
    `;
}

function renderQuiz() {
    $("quiz-area").innerHTML = quiz.map((q, i) => `
        <div class="quiz-question">
            <small>QUESTION ${i + 1} · ${esc(q.category)} · ${esc(q.level)}</small>
            <h3>${esc(q.question)}</h3>
            ${(q.options || []).map((o, j) => `
                <label class="option">
                    <input type="radio" name="q${q.id}" value="${j}">
                    ${esc(o)}
                </label>
            `).join("")}
        </div>
    `).join("") + `
        <div class="quiz-actions">
            <span class="timer" id="timer">15:00</span>
            <button class="primary" id="submit-quiz">Submit answers →</button>
        </div>
    `;

    $("submit-quiz").onclick = submitQuiz;
}

async function submitQuiz() {
    clearInterval(timer);

    const answers = {};
    quiz.forEach(q => {
        const selected = document.querySelector(`input[name="q${q.id}"]:checked`);
        if (selected) answers[q.id] = Number(selected.value);
    });

    try {
        const result = await get("/api/aptitude/submit", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                answers,
                category: $("apt-category").value,
                level: $("apt-level").value
            })
        });

        $("quiz-area").innerHTML = `
            <div class="result">
                <h2>${result.score}/${result.total} correct · ${result.percentage}%</h2>
                ${(result.details || []).map(d => `
                    <p><b>${d.correct ? "✓ Correct" : "✗ Review"}:</b>
                    ${esc(d.question)}<br>
                    <small>Answer: ${esc(d.correct_answer)} — ${esc(d.explanation)}</small></p>
                `).join("")}
            </div>
        `;

        const p = await get("/api/progress");
        renderProgress(p);
    } catch (e) {
        $("quiz-area").insertAdjacentHTML("beforeend",
            `<p class="result">${esc(e.message)}</p>`);
    }
}

async function startQuiz() {
    clearInterval(timer);

    try {
        const category = $("apt-category").value;
        const level = $("apt-level").value;
        const limit = Number($("apt-limit").value);

        const data = await get(
            `/api/aptitude?category=${encodeURIComponent(category)}&level=${encodeURIComponent(level)}&limit=${limit}`
        );

        quiz = data.questions || [];

        if (!quiz.length) {
            $("quiz-area").innerHTML = "<p>No questions available for this selection.</p>";
            return;
        }

        remaining = 900;
        renderQuiz();

        timer = setInterval(() => {
            remaining--;
            const el = $("timer");

            if (el) {
                el.textContent =
                    `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}`;
            }

            if (remaining <= 0) submitQuiz();
        }, 1000);

    } catch (e) {
        $("quiz-area").innerHTML =
            `<p class="result">${esc(e.message)}</p>`;
    }
}

async function init() {
    try {
        const [s, l, c, p] = await Promise.all([
            get("/api/summary"),
            get("/api/lessons"),
            get("/api/coding"),
            get("/api/progress")
        ]);

        lessons = l.lessons || [];
        coding = c.questions || [];

        $("stat-lessons").textContent = s.lessons ?? lessons.length;
        $("stat-coding").textContent = s.coding ?? coding.length;
        $("stat-aptitude").textContent = s.aptitude ?? 0;
        $("stat-done").textContent = s.completed ?? 0;

        populateSubjects(lessons.map(x => x.subject).filter(Boolean));
        populateTopics(coding.map(x => x.topic).filter(Boolean));

        renderLessons();
        renderCoding();
        renderProgress(p);

    } catch (e) {
        console.error(e);
        document.querySelector(".main").insertAdjacentHTML(
            "beforeend",
            `<p class="result">Unable to load app data: ${esc(e.message)}</p>`
        );
    }
}

$("subject-filter").onchange = renderLessons;
$("lesson-search").oninput = renderLessons;
$("topic-filter").onchange = renderCoding;
$("coding-search").oninput = renderCoding;
$("start-quiz").onclick = startQuiz;

init();
