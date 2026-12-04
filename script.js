(() => {
  "use strict";

  const API_ENDPOINT = "/api/generate";
  const CACHE_STORAGE_KEY = "studybuddy_cache_v1";
  const MAX_CACHE_ENTRIES = 30;
  const AI_BUSY_MESSAGE = "The AI is busy right now. Please try again in a minute.";

  // Ready-made fallback data when the backend/AI is unavailable.
  const SAMPLE_STUDY_MATERIAL = {
    summary:
      "Chemical equilibrium occurs in a reversible reaction when the rate of the forward reaction " +
      "equals the rate of the reverse reaction, resulting in constant macroscopic concentrations of " +
      "reactants and products. At equilibrium, the reaction has not stopped; rather, both forward " +
      "and reverse processes continue at equal rates (dynamic equilibrium). The equilibrium constant " +
      "Kc expresses the ratio of product concentrations to reactant concentrations, each raised to " +
      "its stoichiometric coefficient, and depends only on temperature. According to Le Chatelier's " +
      "principle, if a system at equilibrium is disturbed by a change in concentration, pressure, or " +
      "temperature, the equilibrium shifts in the direction that opposes the disturbance.",
    key_terms: [
      {
        term: "Dynamic Equilibrium",
        meaning: "State where forward and reverse reaction rates are equal and concentrations stay constant.",
      },
      {
        term: "Equilibrium Constant (Kc)",
        meaning: "For aA + bB <-> cC + dD, Kc = ([C]^c [D]^d) / ([A]^a [B]^b); varies only with temperature.",
      },
      {
        term: "Kp and Kc Relationship",
        meaning: "Kp = Kc (RT)^dn, where dn = (moles of gaseous products) - (moles of gaseous reactants).",
      },
      {
        term: "Reaction Quotient (Q)",
        meaning: "Same form as K at any moment; Q < K shifts forward, Q > K shifts reverse, Q = K at equilibrium.",
      },
      {
        term: "Le Chatelier's Principle",
        meaning: "A system at equilibrium shifts to counteract an applied stress in concentration, pressure, or temperature.",
      },
      {
        term: "Effect of a Catalyst",
        meaning: "Increases both forward and reverse rates equally; speeds up reaching equilibrium without changing K.",
      },
    ],
    quiz: [
      {
        question: "Which condition always holds true at chemical equilibrium?",
        options: [
          "Concentrations of reactants and products are equal",
          "Forward and reverse reaction rates are equal",
          "The forward reaction has completely stopped",
          "The equilibrium constant Kc equals 1",
        ],
        answer: "Forward and reverse reaction rates are equal",
        topic: "Dynamic Equilibrium",
      },
      {
        question: "Which change alters the numerical value of the equilibrium constant Kc?",
        options: [
          "Adding a catalyst",
          "Increasing total pressure",
          "Changing the temperature",
          "Adding more reactant",
        ],
        answer: "Changing the temperature",
        topic: "Equilibrium Constant",
      },
      {
        question: "If the reaction quotient Q is greater than K (Q > K), how does the system proceed to reach equilibrium?",
        options: [
          "Shifts toward products (forward direction)",
          "Shifts toward reactants (reverse direction)",
          "Remains unchanged because it is already at equilibrium",
          "Doubles the value of K",
        ],
        answer: "Shifts toward reactants (reverse direction)",
        topic: "Reaction Quotient",
      },
      {
        question: "For N2(g) + 3H2(g) <-> 2NH3(g) (exothermic), increasing pressure at constant temperature will:",
        options: [
          "Shift equilibrium toward N2 and H2",
          "Shift equilibrium toward NH3",
          "Have no effect on equilibrium position",
          "Decrease the value of Kp",
        ],
        answer: "Shift equilibrium toward NH3",
        topic: "Le Chatelier's Principle",
      },
      {
        question: "What is the effect of adding a catalyst to a reversible reaction at equilibrium?",
        options: [
          "Increases Kc by lowering activation energy",
          "Increases the yield of products",
          "Helps reach equilibrium faster without changing equilibrium composition",
          "Slows down the reverse reaction only",
        ],
        answer: "Helps reach equilibrium faster without changing equilibrium composition",
        topic: "Catalysis",
      },
    ],
    practice_questions: [],
    quiz_error: null,
    is_sample: true,
  };

  const SAMPLE_PYQS = {
    title: "Chemical Equilibrium - Exam Pattern Question Paper",
    exam_focus:
      "High-yield board and competitive exam questions covering dynamic equilibrium, " +
      "Kc/Kp relationships, reaction quotient (Q), and Le Chatelier's principle.",
    questions: [
      {
        section: "1-Mark / Objective",
        pattern: "Board Exam Pattern",
        question: "State the condition under which a reversible reaction attains dynamic equilibrium.",
        solution: "Dynamic equilibrium is attained when the rate of the forward reaction equals the rate of the reverse reaction.",
      },
      {
        section: "2-Mark / Short Answer",
        pattern: "Board Exam Pattern",
        question: "Write the relationship between Kp and Kc for a gaseous reversible reaction and define each term.",
        solution: "Kp = Kc (RT)^dn, where R is the universal gas constant, T is absolute temperature in Kelvin, and dn = (moles of gaseous products) - (moles of gaseous reactants).",
      },
      {
        section: "3-Mark / Application",
        pattern: "High-Yield Exam Question",
        question: "Explain how the reaction quotient Q is used to predict the direction of a reversible reaction.",
        solution: "If Q < Kc, the reaction proceeds forward; if Q > Kc, it proceeds reverse; if Q = Kc, the system is at equilibrium.",
      },
      {
        section: "3-Mark / Conceptual",
        pattern: "Board Exam Pattern",
        question: "For the exothermic synthesis N2(g) + 3H2(g) <-> 2NH3(g), predict the effect of increasing pressure and decreasing temperature.",
        solution: "Increasing pressure shifts equilibrium toward NH3 (4 gas moles -> 2). Decreasing temperature also shifts equilibrium toward NH3 because the forward reaction is exothermic.",
      },
      {
        section: "5-Mark / Long Answer",
        pattern: "Board Exam Pattern",
        question: "Why does a catalyst not alter Kc, and why are pure solids and liquids omitted from the Kc expression?",
        solution: "A catalyst lowers activation energy equally for both forward and reverse reactions, leaving Kc unchanged. Pure solids and liquids have constant molar concentration (activity = 1), so they are omitted from Kc.",
      },
    ],
  };

  // DOM references
  const topicInput = document.getElementById("topicInput");
  const notesInput = document.getElementById("notesInput");
  const academicLevelSelect = document.getElementById("academicLevelSelect");
  const questionModeSelect = document.getElementById("questionModeSelect");
  const chapterPdfToggle = document.getElementById("chapterPdfToggle");
  const pyqPdfToggle = document.getElementById("pyqPdfToggle");
  const generateBtn = document.getElementById("generateBtn");
  const statusBanner = document.getElementById("statusBanner");
  const spinnerBox = document.getElementById("spinnerBox");
  const spinnerText = document.getElementById("spinnerText");
  const resultsSection = document.getElementById("resultsSection");
  const statChips = document.getElementById("statChips");
  const sampleNotice = document.getElementById("sampleNotice");
  const summaryText = document.getElementById("summaryText");
  const chapterPdfArea = document.getElementById("chapterPdfArea");
  const pyqPdfArea = document.getElementById("pyqPdfArea");
  const keyTermsList = document.getElementById("keyTermsList");
  const quizErrorArea = document.getElementById("quizErrorArea");
  const writtenSection = document.getElementById("writtenSection");
  const writtenContainer = document.getElementById("writtenContainer");
  const quizSection = document.getElementById("quizSection");
  const quizProgressChip = document.getElementById("quizProgressChip");
  const quizProgressBar = document.getElementById("quizProgressBar");
  const quizContainer = document.getElementById("quizContainer");
  const submitQuizBtn = document.getElementById("submitQuizBtn");
  const newQuizBtn = document.getElementById("newQuizBtn");
  const quizResultsArea = document.getElementById("quizResultsArea");

  const state = {
    material: null,
    lastInputs: null,
    chapterPdfBytes: null,
    chapterPdfName: "chapter_summary.pdf",
    chapterPdfError: null,
    pyqPdfBytes: null,
    pyqPdfName: "pyqs.pdf",
    quizSubmitted: false,
    userChoices: [],
  };

  // localStorage caching helpers
  function loadCacheStore() {
    try {
      const raw = localStorage.getItem(CACHE_STORAGE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  }

  function saveCacheStore(store) {
    try {
      const keys = Object.keys(store);
      if (keys.length > MAX_CACHE_ENTRIES) {
        for (const k of keys.slice(0, keys.length - MAX_CACHE_ENTRIES)) {
          delete store[k];
        }
      }
      localStorage.setItem(CACHE_STORAGE_KEY, JSON.stringify(store));
    } catch {
      // Ignore storage quota errors cleanly.
    }
  }

  function makeCacheKey(action, inputs) {
    return JSON.stringify([
      action,
      inputs.topic,
      inputs.notes,
      inputs.academicLevel,
      inputs.level,
      inputs.questionMode,
    ]);
  }

  function getCachedResult(action, inputs) {
    const store = loadCacheStore();
    return store[makeCacheKey(action, inputs)] || null;
  }

  function setCachedResult(action, inputs, data) {
    const store = loadCacheStore();
    store[makeCacheKey(action, inputs)] = data;
    saveCacheStore(store);
  }

  // UI Helpers
  function showBanner(message, type = "warn") {
    statusBanner.textContent = message;
    statusBanner.className = `banner ${type}`;
    statusBanner.classList.remove("hidden");
  }

  function hideBanner() {
    statusBanner.classList.add("hidden");
  }

  function setSpinner(visible, text = "Generating study material with Gemini...") {
    if (visible) {
      spinnerText.textContent = text;
      spinnerBox.classList.remove("hidden");
    } else {
      spinnerBox.classList.add("hidden");
    }
  }

  function questionFlags(questionMode) {
    return {
      requireMcqs: questionMode === "MCQs Only" || questionMode === "Mixed (MCQs + Written)",
      requireWritten: questionMode === "Written Questions" || questionMode === "Mixed (MCQs + Written)",
    };
  }

  function sanitizeFilename(title, fallback) {
    return (
      String(title || "")
        .replace(/[^a-zA-Z0-9_-]+/g, "_")
        .replace(/^_+|_+$/g, "") || fallback
    );
  }

  // Backend API caller
  async function callBackend(action, inputs) {
    const cached = getCachedResult(action, inputs);
    if (cached) {
      return cached;
    }

    const response = await fetch(API_ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        action,
        topic: inputs.topic,
        notes: inputs.notes,
        level: inputs.level,
        academicLevel: inputs.academicLevel,
        questionMode: inputs.questionMode,
      }),
    });

    const payload = await response.json().catch(() => ({ ok: false, error: AI_BUSY_MESSAGE }));
    if (!response.ok || !payload.ok) {
      console.error(`[StudyBuddy] Backend error (${action}):`, payload.error || response.status);
      throw new Error(payload.error || AI_BUSY_MESSAGE);
    }

    setCachedResult(action, inputs, payload.data);
    return payload.data;
  }

  // Zero-API local PYQ assembly
  function buildPyqDataFromMaterial(material, topic, academicLevel) {
    const questions = [];

    for (const q of material.quiz || []) {
      const opts = q.options || [];
      const optsText = opts.map((opt, idx) => `   (${String.fromCharCode(65 + idx)}) ${opt}`).join("\n");
      questions.push({
        section: "1-Mark / Objective",
        pattern: q.topic || "Board Exam Pattern",
        question: optsText ? `${q.question}\n${optsText}` : q.question,
        solution: `Correct Option: ${q.answer}`,
      });
    }

    for (const pq of material.practice_questions || []) {
      questions.push({
        section: pq.type || "Short / Long Answer",
        pattern: "Exam Pattern",
        question: pq.question,
        solution: pq.answer,
      });
    }

    for (const item of material.key_terms || []) {
      if (questions.length >= 10) break;
      const term = String(item.term || "").trim();
      const meaning = String(item.meaning || "").trim();
      if (term && meaning) {
        questions.push({
          section: "2-Mark / Concept & Formula",
          pattern: "High-Yield Exam Pattern",
          question: `Define and explain '${term}'. Include any relevant formula, law, or unit.`,
          solution: `${term}: ${meaning}`,
        });
      }
    }

    const cleanTopic = String(topic || "").trim() || "Study Topic";
    return {
      title: `${cleanTopic} - Question Paper (PYQ Pattern)`,
      exam_focus: `Structured exam-style question paper for ${
        academicLevel || "High School"
      } covering core concepts, formulas, and problem-solving from ${cleanTopic}.`,
      questions,
    };
  }

  // Client-side PDF Builders via jsPDF
  function createPdfContext(title, subtitle) {
    const { jsPDF } = window.jspdf;
    const doc = new jsPDF({ unit: "mm", format: "a4" });
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const margin = 15;
    const contentWidth = pageWidth - margin * 2;
    let y = 15;

    function ensureSpace(neededHeight) {
      if (y + neededHeight > pageHeight - 16) {
        doc.addPage();
        y = 16;
      }
    }

    function addHeaderBanner(bannerTitle, bannerSubtitle) {
      doc.setFont("helvetica", "bold");
      doc.setFontSize(15);
      const titleLines = doc.splitTextToSize(bannerTitle, contentWidth - 8);
      doc.setFont("helvetica", "normal");
      doc.setFontSize(9.5);
      const subLines = bannerSubtitle ? doc.splitTextToSize(bannerSubtitle, contentWidth - 8) : [];
      const bannerHeight = 8 + titleLines.length * 6.5 + (subLines.length ? subLines.length * 5 + 2 : 0);

      doc.setFillColor(24, 49, 83);
      doc.rect(margin, y, contentWidth, bannerHeight, "F");

      doc.setTextColor(255, 255, 255);
      doc.setFont("helvetica", "bold");
      doc.setFontSize(15);
      doc.text(titleLines, margin + 4, y + 7);

      if (subLines.length) {
        doc.setFont("helvetica", "normal");
        doc.setFontSize(9.5);
        doc.setTextColor(210, 224, 240);
        doc.text(subLines, margin + 4, y + 7 + titleLines.length * 6.5 + 1);
      }

      doc.setTextColor(0, 0, 0);
      y += bannerHeight + 6;
    }

    function addSectionHeading(heading) {
      ensureSpace(12);
      doc.setFont("helvetica", "bold");
      doc.setFontSize(12.5);
      doc.setTextColor(24, 49, 83);
      const lines = doc.splitTextToSize(heading, contentWidth);
      doc.text(lines, margin, y);
      y += lines.length * 5.5 + 1;
      doc.setDrawColor(203, 213, 225);
      doc.line(margin, y, pageWidth - margin, y);
      doc.setTextColor(0, 0, 0);
      y += 4;
    }

    function addWrappedText(text, fontSize = 10.5, style = "normal", indent = 0, color = [0, 0, 0]) {
      doc.setFont("helvetica", style);
      doc.setFontSize(fontSize);
      doc.setTextColor(...color);
      const lines = doc.splitTextToSize(String(text || ""), contentWidth - indent);
      const lineHeight = fontSize * 0.48;
      for (const line of lines) {
        ensureSpace(lineHeight + 1);
        doc.text(line, margin + indent, y);
        y += lineHeight;
      }
      doc.setTextColor(0, 0, 0);
    }

    function addCalloutBox(heading, bodyText) {
      doc.setFont("helvetica", "normal");
      doc.setFontSize(10);
      const bodyLines = doc.splitTextToSize(String(bodyText || ""), contentWidth - 8);
      const boxHeight = 10 + bodyLines.length * 4.8;
      ensureSpace(boxHeight + 4);

      doc.setFillColor(241, 245, 249);
      doc.rect(margin, y, contentWidth, boxHeight, "F");
      doc.setFont("helvetica", "bold");
      doc.setFontSize(10);
      doc.text(heading, margin + 4, y + 5.5);
      doc.setFont("helvetica", "normal");
      doc.text(bodyLines, margin + 4, y + 11);
      y += boxHeight + 4;
    }

    function finalize() {
      const totalPages = doc.getNumberOfPages();
      for (let p = 1; p <= totalPages; p++) {
        doc.setPage(p);
        doc.setFont("helvetica", "normal");
        doc.setFontSize(9);
        doc.setTextColor(120, 130, 145);
        doc.text(`StudyBuddy  |  Page ${p} of ${totalPages}`, pageWidth / 2, pageHeight - 8, {
          align: "center",
        });
      }
      return doc.output("blob");
    }

    addHeaderBanner(title, subtitle);
    return {
      addSectionHeading,
      addWrappedText,
      addCalloutBox,
      addGap: (mm = 3) => {
        y += mm;
      },
      newPage: () => {
        doc.addPage();
        y = 16;
      },
      finalize,
    };
  }

  function buildChapterPdf(chapterData, academicLevel, difficulty) {
    const meta = ["Chapter Summary", academicLevel, difficulty ? `${difficulty} Difficulty` : ""]
      .filter(Boolean)
      .join(" | ");
    const pdf = createPdfContext(chapterData.title, meta);

    pdf.addSectionHeading("Chapter Overview");
    pdf.addWrappedText(chapterData.overview, 10.5);
    pdf.addGap(4);

    chapterData.sections.forEach((sec, idx) => {
      pdf.addSectionHeading(`${idx + 1}. ${sec.heading}`);
      pdf.addWrappedText(sec.content, 10.5);
      if (sec.key_points?.length) {
        pdf.addGap(1.5);
        for (const pt of sec.key_points) {
          pdf.addWrappedText(`- ${pt}`, 10, "normal", 4);
        }
      }
      if (sec.worked_example) {
        pdf.addGap(2);
        pdf.addCalloutBox("Worked Example / Illustration:", sec.worked_example);
      }
      pdf.addGap(3);
    });

    if (chapterData.formulas_and_terms?.length) {
      pdf.addSectionHeading("Key Terms & Formulas");
      for (const item of chapterData.formulas_and_terms) {
        pdf.addWrappedText(`- ${item.term}`, 10.5, "bold", 0);
        pdf.addWrappedText(item.meaning, 10, "normal", 5);
        pdf.addGap(1);
      }
      pdf.addGap(3);
    }

    if (chapterData.common_mistakes?.length) {
      pdf.addSectionHeading("Common Mistakes to Avoid");
      for (const m of chapterData.common_mistakes) {
        pdf.addWrappedText(`- ${m}`, 10.5, "normal", 0);
      }
      pdf.addGap(3);
    }

    if (chapterData.key_takeaways?.length) {
      pdf.addSectionHeading("Key Takeaways");
      for (const t of chapterData.key_takeaways) {
        pdf.addWrappedText(`- ${t}`, 10.5, "normal", 0);
      }
    }

    return pdf.finalize();
  }

  function buildPyqPdf(pyqData, academicLevel, difficulty) {
    const meta = [
      "Previous Year Questions (PYQs)",
      academicLevel,
      difficulty ? `${difficulty} Difficulty` : "",
    ]
      .filter(Boolean)
      .join(" | ");
    const pdf = createPdfContext(pyqData.title, meta);

    if (pyqData.exam_focus) {
      pdf.addCalloutBox("Exam Focus & High-Yield Areas", pyqData.exam_focus);
    }

    pdf.addSectionHeading("Practice Questions");
    pyqData.questions.forEach((q, idx) => {
      pdf.addWrappedText(`Q${idx + 1}. [${q.section} | ${q.pattern}]`, 10.5, "bold", 0, [24, 49, 83]);
      pdf.addWrappedText(q.question, 10.5, "normal", 0);
      pdf.addGap(3);
    });

    pdf.newPage();
    pdf.addSectionHeading("Detailed Solutions & Marking Scheme");
    pyqData.questions.forEach((q, idx) => {
      pdf.addWrappedText(`Solution ${idx + 1} (${q.section}):`, 10.5, "bold", 0, [24, 49, 83]);
      pdf.addWrappedText(q.solution, 10.2, "normal", 0);
      pdf.addGap(3);
    });

    return pdf.finalize();
  }

  function triggerPdfDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  // Per-part PDF actions
  async function createChapterPdf(inputs) {
    state.chapterPdfError = null;
    setSpinner(true, "Creating full chapter summary PDF (Gemini is busy, retrying if needed)...");
    try {
      const chapterData = await callBackend("chapter_summary", inputs);
      state.chapterPdfBytes = buildChapterPdf(chapterData, inputs.academicLevel, inputs.level);
      state.chapterPdfName = `${sanitizeFilename(chapterData.title, "chapter_summary").slice(0, 50)}.pdf`;
    } catch (err) {
      console.error("[StudyBuddy] Chapter Summary PDF error:", err);
      state.chapterPdfError = err.message || AI_BUSY_MESSAGE;
    } finally {
      setSpinner(false);
    }
  }

  function createPyqPdf(inputs) {
    const material = state.material || {};
    let pyqData = material.is_sample
      ? SAMPLE_PYQS
      : buildPyqDataFromMaterial(material, inputs.topic, inputs.academicLevel);
    if (!pyqData.questions.length) {
      pyqData = SAMPLE_PYQS;
    }
    state.pyqPdfBytes = buildPyqPdf(pyqData, inputs.academicLevel, inputs.level);
    state.pyqPdfName = `${sanitizeFilename(pyqData.title, "pyqs").slice(0, 45)}_PYQs.pdf`;
  }

  // Rendering
  function renderStatChips() {
    statChips.innerHTML = "";
    const inputs = state.lastInputs;
    if (!inputs) return;

    const chips = [
      inputs.academicLevel,
      `${inputs.level} Difficulty`,
      inputs.questionMode,
      `${(state.material?.key_terms || []).length} Key Terms`,
    ];

    if (state.quizSubmitted && state.material?.quiz?.length) {
      const score = state.material.quiz.reduce(
        (acc, q, idx) => acc + (state.userChoices[idx] === q.answer ? 1 : 0),
        0
      );
      chips.push(`Score: ${score} / ${state.material.quiz.length}`);
    }

    for (const label of chips) {
      const span = document.createElement("span");
      span.className = "chip";
      span.textContent = label;
      statChips.appendChild(span);
    }
  }

  function updateQuizProgress() {
    const quiz = state.material?.quiz || [];
    if (!quiz.length) return;
    const answered = quiz.filter((_, idx) => Boolean(state.userChoices[idx])).length;
    quizProgressChip.textContent = `${answered} / ${quiz.length} answered`;
    quizProgressBar.style.width = `${Math.round((answered / quiz.length) * 100)}%`;
  }

  function renderPdfControls() {
    chapterPdfArea.innerHTML = "";
    pyqPdfArea.innerHTML = "";

    if (state.chapterPdfBytes) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-secondary";
      btn.textContent = "Download Chapter Summary (PDF)";
      btn.addEventListener("click", () => triggerPdfDownload(state.chapterPdfBytes, state.chapterPdfName));
      chapterPdfArea.appendChild(btn);
    } else if (state.chapterPdfError) {
      const wrap = document.createElement("div");
      wrap.className = "inline-error-row";
      const errDiv = document.createElement("div");
      errDiv.className = "banner error";
      errDiv.textContent = state.chapterPdfError;
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "btn-secondary";
      retryBtn.textContent = "Retry";
      retryBtn.addEventListener("click", async () => {
        await createChapterPdf(state.lastInputs);
        renderResults();
      });
      wrap.append(errDiv, retryBtn);
      chapterPdfArea.appendChild(wrap);
    } else if (state.lastInputs) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-secondary";
      btn.textContent = "Create Chapter Summary (PDF)";
      btn.addEventListener("click", async () => {
        await createChapterPdf(state.lastInputs);
        renderResults();
      });
      chapterPdfArea.appendChild(btn);
    }

    if (state.pyqPdfBytes) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-secondary";
      btn.textContent = "Download PYQs (PDF)";
      btn.addEventListener("click", () => triggerPdfDownload(state.pyqPdfBytes, state.pyqPdfName));
      pyqPdfArea.appendChild(btn);
    } else if (state.lastInputs) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn-secondary";
      btn.textContent = "Generate Previous Year Questions";
      btn.addEventListener("click", () => {
        createPyqPdf(state.lastInputs);
        renderResults();
      });
      pyqPdfArea.appendChild(btn);
    }
  }

  function renderResults() {
    const material = state.material;
    if (!material) {
      resultsSection.classList.add("hidden");
      return;
    }

    resultsSection.classList.remove("hidden");
    renderStatChips();
    sampleNotice.classList.toggle("hidden", !material.is_sample);
    summaryText.textContent = material.summary;

    renderPdfControls();

    // Key Terms directly below summary under side heading
    keyTermsList.innerHTML = "";
    for (const item of material.key_terms || []) {
      const li = document.createElement("li");
      const strong = document.createElement("strong");
      strong.textContent = `${item.term}: `;
      li.appendChild(strong);
      li.appendChild(document.createTextNode(item.meaning));
      keyTermsList.appendChild(li);
    }

    // Quiz error with per-part Retry
    quizErrorArea.innerHTML = "";
    if (material.quiz_error) {
      quizErrorArea.classList.remove("hidden");
      const wrap = document.createElement("div");
      wrap.className = "inline-error-row";
      const errDiv = document.createElement("div");
      errDiv.className = "banner error";
      errDiv.textContent = material.quiz_error;
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "btn-secondary";
      retryBtn.textContent = "Retry";
      retryBtn.addEventListener("click", async () => {
        setSpinner(true, "Retrying practice questions...");
        try {
          const qRes = await callBackend("questions", state.lastInputs);
          material.quiz = qRes.quiz || [];
          material.practice_questions = qRes.practice_questions || [];
          material.quiz_error = null;
        } catch (err) {
          console.error("[StudyBuddy] Retry questions error:", err);
          material.quiz_error = err.message || AI_BUSY_MESSAGE;
        } finally {
          setSpinner(false);
          renderResults();
        }
      });
      wrap.append(errDiv, retryBtn);
      quizErrorArea.appendChild(wrap);
    } else {
      quizErrorArea.classList.add("hidden");
    }

    // Written Questions
    const written = material.practice_questions || [];
    writtenContainer.innerHTML = "";
    if (written.length) {
      writtenSection.classList.remove("hidden");
      written.forEach((pq, idx) => {
        const card = document.createElement("div");
        card.className = "question-card";

        const title = document.createElement("p");
        title.className = "question-title";
        title.textContent = `Q${idx + 1} (${pq.type}): ${pq.question}`;

        const area = document.createElement("textarea");
        area.rows = 3;
        area.placeholder = "Write your working or answer here (optional)...";

        const details = document.createElement("details");
        details.className = "model-answer-details";
        const sum = document.createElement("summary");
        sum.textContent = "Show Model Answer";
        const body = document.createElement("div");
        body.className = "model-answer-body";
        body.textContent = pq.answer;
        details.append(sum, body);

        card.append(title, area, details);
        writtenContainer.appendChild(card);
      });
    } else {
      writtenSection.classList.add("hidden");
    }

    // MCQ Quiz
    const quiz = material.quiz || [];
    quizContainer.innerHTML = "";
    quizResultsArea.innerHTML = "";
    if (quiz.length) {
      quizSection.classList.remove("hidden");
      updateQuizProgress();

      quiz.forEach((q, idx) => {
        const card = document.createElement("div");
        card.className = "question-card";

        const title = document.createElement("p");
        title.className = "question-title";
        title.textContent = `Q${idx + 1}. ${q.question}`;
        card.appendChild(title);

        q.options.forEach((opt) => {
          const label = document.createElement("label");
          label.className = "option-label";
          const radio = document.createElement("input");
          radio.type = "radio";
          radio.name = `quiz_q_${idx}`;
          radio.value = opt;
          radio.checked = state.userChoices[idx] === opt;
          radio.disabled = state.quizSubmitted;
          radio.addEventListener("change", () => {
            state.userChoices[idx] = opt;
            updateQuizProgress();
          });
          const span = document.createElement("span");
          span.textContent = opt;
          label.append(radio, span);
          card.appendChild(label);
        });

        quizContainer.appendChild(card);
      });

      submitQuizBtn.disabled = state.quizSubmitted;

      if (state.quizSubmitted) {
        quizResultsArea.classList.remove("hidden");
        let score = 0;
        quiz.forEach((q, idx) => {
          if (state.userChoices[idx] === q.answer) score++;
        });

        const scoreHeading = document.createElement("h3");
        scoreHeading.textContent = `Score: ${score} / ${quiz.length}`;
        quizResultsArea.appendChild(scoreHeading);

        quiz.forEach((q, idx) => {
          const div = document.createElement("div");
          const isCorrect = state.userChoices[idx] === q.answer;
          div.className = `banner ${isCorrect ? "success" : "error"}`;
          div.textContent = isCorrect
            ? `Q${idx + 1}: Correct! — ${q.answer}`
            : `Q${idx + 1}: Wrong. Correct answer: ${q.answer}`;
          quizResultsArea.appendChild(div);
        });
      } else {
        quizResultsArea.classList.add("hidden");
      }
    } else {
      quizSection.classList.add("hidden");
    }
  }

  // Main Generate Handler
  generateBtn.addEventListener("click", async () => {
    hideBanner();
    const topic = topicInput.value.trim();
    const notes = notesInput.value.trim();
    const academicLevel = academicLevelSelect.value;
    const difficulty =
      document.querySelector('input[name="difficulty"]:checked')?.value || "Medium";
    const questionMode = questionModeSelect.value;
    const wantChapterPdf = chapterPdfToggle.checked;
    const wantPyqPdf = pyqPdfToggle.checked;

    if (!topic && !notes) {
      showBanner("Please enter a topic or paste some notes first.", "warn");
      return;
    }

    const inputs = { notes, topic, level: difficulty, academicLevel, questionMode };
    state.lastInputs = inputs;
    state.quizSubmitted = false;
    state.userChoices = [];
    state.chapterPdfBytes = null;
    state.chapterPdfError = null;
    state.pyqPdfBytes = null;

    generateBtn.disabled = true;
    setSpinner(true, "Generating study material with Gemini...");

    try {
      const { requireMcqs, requireWritten } = questionFlags(questionMode);
      const base = await callBackend("summary_and_terms", inputs);
      const material = {
        summary: base.summary,
        key_terms: base.key_terms,
        quiz: [],
        practice_questions: [],
        quiz_error: null,
        is_sample: false,
      };

      if (requireMcqs || requireWritten) {
        try {
          setSpinner(true, "Generating practice questions (Gemini is busy, retrying if needed)...");
          const qRes = await callBackend("questions", inputs);
          material.quiz = qRes.quiz || [];
          material.practice_questions = qRes.practice_questions || [];
        } catch (qErr) {
          console.error("[StudyBuddy] Practice questions generation failed:", qErr);
          material.quiz_error = qErr.message || AI_BUSY_MESSAGE;
        }
      }

      state.material = material;
    } catch (err) {
      console.error("[StudyBuddy] Falling back to sample data due to error:", err);
      state.material = { ...SAMPLE_STUDY_MATERIAL };
    } finally {
      setSpinner(false);
    }

    if (wantChapterPdf) {
      await createChapterPdf(inputs);
    }

    if (wantPyqPdf) {
      createPyqPdf(inputs);
    }

    generateBtn.disabled = false;
    renderResults();
  });

  submitQuizBtn.addEventListener("click", () => {
    state.quizSubmitted = true;
    renderResults();
  });

  newQuizBtn.addEventListener("click", () => {
    state.material = null;
    state.quizSubmitted = false;
    state.userChoices = [];
    state.chapterPdfBytes = null;
    state.chapterPdfError = null;
    state.pyqPdfBytes = null;
    renderResults();
  });
})();
