const lessons = [
  {
    subject: "Python",
    topic: "Python Basics",
    content: "Learn variables, data types, input and output, conditions and loops.",
    example: 'name = input("Enter your name:")\nprint("Hello", name)'
  },
  {
    subject: "SQL",
    topic: "SQL Basics",
    content: "Learn SELECT, WHERE, ORDER BY, GROUP BY and JOIN.",
    example: "SELECT * FROM students;"
  },
  {
    subject: "Java",
    topic: "Java Basics",
    content: "Learn variables, data types, conditions, loops and methods.",
    example: 'public class Main {\n public static void main(String[] args) {\n  System.out.println("Hello World");\n }\n}'
  }
];

const codingQuestions = [
  { title: "Print Hello World", topic: "Basics", difficulty: "Beginner", description: "Write a program to print Hello World." },
  { title: "Even or Odd", topic: "Conditions", difficulty: "Beginner", description: "Check whether a number is even or odd." },
  { title: "Reverse a String", topic: "Strings", difficulty: "Intermediate", description: "Reverse a given string." },
  { title: "Find Largest Number", topic: "Arrays", difficulty: "Beginner", description: "Find the largest number in an array." }
];

const aptitudeQuestions = [
  { question: "What is 25% of 200?", options: ["25", "40", "50", "75"], answer: "50", category: "Quantitative", difficulty: "Beginner" },
  { question: "Find the next number: 2, 4, 8, 16, ?", options: ["20", "24", "32", "36"], answer: "32", category: "Logical Reasoning", difficulty: "Beginner" },
  { question: "Choose the synonym of Happy.", options: ["Sad", "Joyful", "Angry", "Tired"], answer: "Joyful", category: "Verbal Ability", difficulty: "Beginner" },
  { question: "A train travels 60 km in 1 hour. How far in 3 hours?", options: ["120 km", "150 km", "180 km", "200 km"], answer: "180 km", category: "Quantitative", difficulty: "Beginner" },
  { question: "Which is different?", options: ["Apple", "Mango", "Carrot", "Banana"], answer: "Carrot", category: "Logical Reasoning", difficulty: "Beginner" }
];

const $ = (selector) => document.querySelector(selector);

function renderLessons() {
  const container = $("#lessons");
  if (!container) return;
  container.innerHTML = `<h2>Interview Lessons</h2>` + lessons.map(item => `
    <article class="lesson-card">
      <h3>${item.subject}: ${item.topic}</h3>
      <p>${item.content}</p>
      <pre>${item.example}</pre>
    </article>
  `).join("");
}

function renderCoding() {
  const container = $("#coding");
  if (!container) return;
  container.innerHTML = `<h2>Coding Practice</h2>` + codingQuestions.map((q, i) => `
    <article class="lesson-card">
      <h3>${i + 1}. ${q.title}</h3>
      <p>${q.description}</p>
      <p>${q.topic} · ${q.difficulty}</p>
      <label><input type="checkbox" class="coding-done" data-index="${i}"> Mark completed</label>
    </article>
  `).join("");
}

function renderAptitude() {
  const container = $("#aptitude");
  if (!container) return;
  container.innerHTML = `
    <h2>Aptitude Practice</h2>
    <div id="quiz"></div>
    <button id="start-quiz">Start test</button>
  `;
  $("#start-quiz").addEventListener("click", startQuiz);
}

function startQuiz() {
  const quiz = $("#quiz");
  let score = 0;
  quiz.innerHTML = aptitudeQuestions.map((q, i) => `
    <article class="lesson-card">
      <h3>${i + 1}. ${q.question}</h3>
      ${q.options.map(option => `
        <label style="display:block;margin:8px">
          <input type="radio" name="question-${i}" value="${option}"> ${option}
        </label>
      `).join("")}
    </article>
  `).join("") + `<button id="submit-quiz">Submit test</button><p id="quiz-result"></p>`;

  $("#submit-quiz").addEventListener("click", () => {
    score = aptitudeQuestions.reduce((total, q, i) => {
      const selected = document.querySelector(`input[name="question-${i}"]:checked`);
      return total + (selected && selected.value === q.answer ? 1 : 0);
    }, 0);
    $("#quiz-result").textContent = `Your score: ${score}/${aptitudeQuestions.length}`;
    localStorage.setItem("sakthiLastScore", `${score}/${aptitudeQuestions.length}`);
  });
}

function showProgress() {
  const container = $("#progress");
  if (!container) return;
  const completed = document.querySelectorAll(".coding-done:checked").length;
  const score = localStorage.getItem("sakthiLastScore") || "No test taken yet";
  container.innerHTML = `<h2>My Progress</h2><p>Coding activities completed: ${completed}</p><p>Last aptitude score: ${score}</p>`;
}

document.addEventListener("change", event => {
  if (event.target.matches(".coding-done")) showProgress();
});

document.addEventListener("DOMContentLoaded", () => {
  renderLessons();
  renderCoding();
  renderAptitude();
  showProgress();
});
