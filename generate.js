/**
 * Vercel Serverless Function: /api/generate
 * Calls the Google Gemini API using process.env.GEMINI_API_KEY (never exposed to the client).
 */

// Fallback model list (edit this array to switch or reorder Gemini models).
const MODELS = [
  "gemini-3.5-flash",
  "gemini-3.5-flash-lite",
  "gemini-3.7-flash",
];

const MAX_RETRIES = 5;
const BACKOFF_SECONDS = [2, 4, 8, 16];
const RETRYABLE_STATUS_CODES = new Set([408, 429, 503, 504]);
const REQUEST_TIMEOUT_MS = 20000;
const AI_BUSY_MESSAGE = "The AI is busy right now. Please try again in a minute.";

const JSON_FORMAT_RULES =
  "Return ONLY valid JSON with no extra text and no markdown fences. " +
  'Escape all special characters inside JSON strings (double quotes as \\", backslashes as \\\\, and newlines as \\n). ' +
  "Write chemical formulas, equations, and math expressions in plain text without LaTeX or backslashes, " +
  "such as H2O, CO2, ->, or Kc = [C][D]/[A][B].\n";

const SUMMARY_TERMS_SCHEMA = {
  type: "OBJECT",
  properties: {
    summary: { type: "STRING" },
    key_terms: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          term: { type: "STRING" },
          meaning: { type: "STRING" },
        },
        required: ["term", "meaning"],
      },
    },
  },
  required: ["summary", "key_terms"],
};

const CHAPTER_SUMMARY_SCHEMA = {
  type: "OBJECT",
  properties: {
    title: { type: "STRING" },
    overview: { type: "STRING" },
    sections: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          heading: { type: "STRING" },
          content: { type: "STRING" },
          key_points: { type: "ARRAY", items: { type: "STRING" } },
          worked_example: { type: "STRING" },
        },
        required: ["heading", "content", "key_points", "worked_example"],
      },
    },
    formulas_and_terms: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          term: { type: "STRING" },
          meaning: { type: "STRING" },
        },
        required: ["term", "meaning"],
      },
    },
    common_mistakes: { type: "ARRAY", items: { type: "STRING" } },
    key_takeaways: { type: "ARRAY", items: { type: "STRING" } },
  },
  required: [
    "title",
    "overview",
    "sections",
    "formulas_and_terms",
    "common_mistakes",
    "key_takeaways",
  ],
};

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function stripCodeFences(rawText) {
  let text = String(rawText || "").trim();
  if (text.startsWith("```")) {
    const lines = text.split(/\r?\n/);
    lines.shift();
    if (lines.length && lines[lines.length - 1].trim().startsWith("```")) {
      lines.pop();
    }
    text = lines.join("\n").trim();
  }
  return text;
}

function extractJsonObject(rawText) {
  const cleaned = stripCodeFences(rawText);
  const start = cleaned.indexOf("{");
  const end = cleaned.lastIndexOf("}");
  if (start !== -1 && end !== -1 && end >= start) {
    return cleaned.slice(start, end + 1);
  }
  return cleaned;
}

function combineNotesAndTopic(notes = "", topic = "") {
  const cleanNotes = String(notes).trim();
  const cleanTopic = String(topic).trim();
  if (cleanTopic && cleanNotes) return `Topic: ${cleanTopic}\n\n${cleanNotes}`;
  if (cleanNotes) return cleanNotes;
  return `Topic: ${cleanTopic}`;
}

function isRetryableError(err) {
  if (err.name === "AbortError") return true;
  if (err.status && RETRYABLE_STATUS_CODES.has(err.status)) return true;
  const msg = String(err.message || "").toLowerCase();
  return msg.includes("timeout") || msg.includes("timed out");
}

async function callSingleModel(apiKey, modelName, prompt, responseSchema) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(
      modelName
    )}:generateContent?key=${encodeURIComponent(apiKey)}`;

    const generationConfig = {
      responseMimeType: "application/json",
      maxOutputTokens: 8192,
    };
    if (responseSchema) {
      generationConfig.responseSchema = responseSchema;
    }

    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }],
        generationConfig,
      }),
    });

    if (!response.ok) {
      const errBody = await response.text().catch(() => "");
      const err = new Error(`HTTP ${response.status}: ${errBody}`);
      err.status = response.status;
      throw err;
    }

    const payload = await response.json();
    const text = payload?.candidates?.[0]?.content?.parts?.[0]?.text || "";
    return text.trim();
  } finally {
    clearTimeout(timer);
  }
}

async function callWithRetry(apiKey, modelName, prompt, responseSchema) {
  let lastError = null;
  for (let attempt = 0; attempt < MAX_RETRIES; attempt++) {
    try {
      return await callSingleModel(apiKey, modelName, prompt, responseSchema);
    } catch (err) {
      lastError = err;
      console.error(
        `[StudyBuddy/api] Gemini ${modelName} error (attempt ${attempt + 1}/${MAX_RETRIES}):`,
        err.message || err
      );
      if (isRetryableError(err) && attempt < MAX_RETRIES - 1) {
        const delayMs = (BACKOFF_SECONDS[attempt] + 0.2 + Math.random() * 0.8) * 1000;
        await sleep(delayMs);
        continue;
      }
      throw err;
    }
  }
  throw lastError;
}

async function askModel(apiKey, prompt, responseSchema) {
  for (let i = 0; i < MODELS.length; i++) {
    const modelName = MODELS[i];
    try {
      return await callWithRetry(apiKey, modelName, prompt, responseSchema);
    } catch (err) {
      console.error(
        `[StudyBuddy/api] Model ${modelName} failed (${i + 1}/${MODELS.length}):`,
        err.message || err
      );
    }
  }
  throw new Error(AI_BUSY_MESSAGE);
}

async function callAndParse(apiKey, prompt, responseSchema, validator) {
  for (let attempt = 0; attempt < 2; attempt++) {
    const rawReply = await askModel(apiKey, prompt, responseSchema);
    const cleaned = extractJsonObject(rawReply);
    try {
      return validator(cleaned);
    } catch (err) {
      console.error(
        `[StudyBuddy/api] Parse failure (attempt ${attempt + 1}): ${err.message}\nRaw:\n${rawReply}`
      );
      if (attempt === 0) continue;
      throw new Error(AI_BUSY_MESSAGE);
    }
  }
}

function validateSummaryAndTerms(text) {
  const data = JSON.parse(text);
  if (!data || typeof data !== "object") throw new Error("Expected a JSON object.");
  if (typeof data.summary !== "string" || !data.summary.trim()) {
    throw new Error("Missing valid summary.");
  }
  if (!Array.isArray(data.key_terms) || data.key_terms.length < 6) {
    throw new Error("Expected at least 6 key_terms.");
  }
  for (const item of data.key_terms) {
    if (!item || !String(item.term || "").trim() || !String(item.meaning || "").trim()) {
      throw new Error("Invalid key term entry.");
    }
  }
  return {
    summary: data.summary.trim(),
    key_terms: data.key_terms.map((i) => ({
      term: String(i.term).trim(),
      meaning: String(i.meaning).trim(),
    })),
  };
}

function validateQuestions(text, requireMcqs, requireWritten) {
  const data = JSON.parse(text);
  if (!data || typeof data !== "object") throw new Error("Expected a JSON object.");

  let quiz = [];
  if (requireMcqs) {
    if (!Array.isArray(data.quiz) || data.quiz.length !== 5) {
      throw new Error("Expected exactly 5 MCQs.");
    }
    quiz = data.quiz.map((q, idx) => {
      if (!q || !String(q.question || "").trim()) {
        throw new Error(`Question ${idx + 1} missing text.`);
      }
      if (!Array.isArray(q.options) || q.options.length !== 4) {
        throw new Error(`Question ${idx + 1} must have 4 options.`);
      }
      const options = q.options.map((o) => String(o).trim());
      if (options.some((o) => !o)) {
        throw new Error(`Question ${idx + 1} has empty option.`);
      }
      const answer = String(q.answer || "").trim();
      if (!options.includes(answer)) {
        throw new Error(`Question ${idx + 1} answer not in options.`);
      }
      return {
        question: String(q.question).trim(),
        options,
        answer,
        topic: String(q.topic || "").trim(),
      };
    });
  }

  let practice_questions = [];
  if (requireWritten) {
    if (!Array.isArray(data.practice_questions) || data.practice_questions.length < 3) {
      throw new Error("Expected at least 3 written questions.");
    }
    practice_questions = data.practice_questions.map((pq, idx) => {
      if (!pq || !String(pq.question || "").trim() || !String(pq.answer || "").trim()) {
        throw new Error(`Written question ${idx + 1} incomplete.`);
      }
      return {
        type: String(pq.type || "Short Answer").trim() || "Short Answer",
        question: String(pq.question).trim(),
        answer: String(pq.answer).trim(),
      };
    });
  }

  return { quiz, practice_questions };
}

function validateChapterSummary(text) {
  const data = JSON.parse(text);
  if (!data || typeof data !== "object") throw new Error("Expected a JSON object.");
  const title = String(data.title || "").trim();
  const overview = String(data.overview || "").trim();
  if (!title || !overview) throw new Error("Missing title or overview.");
  if (!Array.isArray(data.sections) || data.sections.length < 3) {
    throw new Error("Expected at least 3 sections.");
  }
  const sections = data.sections
    .filter((s) => s && String(s.heading || "").trim() && String(s.content || "").trim())
    .map((s) => ({
      heading: String(s.heading).trim(),
      content: String(s.content).trim(),
      key_points: Array.isArray(s.key_points)
        ? s.key_points.map((p) => String(p).trim()).filter(Boolean)
        : [],
      worked_example: String(s.worked_example || "").trim(),
    }));
  if (sections.length < 3) throw new Error("Invalid sections.");

  return {
    title,
    overview,
    sections,
    formulas_and_terms: Array.isArray(data.formulas_and_terms)
      ? data.formulas_and_terms
          .filter((i) => i && String(i.term || "").trim() && String(i.meaning || "").trim())
          .map((i) => ({ term: String(i.term).trim(), meaning: String(i.meaning).trim() }))
      : [],
    common_mistakes: Array.isArray(data.common_mistakes)
      ? data.common_mistakes.map((m) => String(m).trim()).filter(Boolean)
      : [],
    key_takeaways: Array.isArray(data.key_takeaways)
      ? data.key_takeaways.map((t) => String(t).trim()).filter(Boolean)
      : [],
  };
}

module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ ok: false, error: "Method not allowed." });
  }

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    console.error("[StudyBuddy/api] GEMINI_API_KEY environment variable is missing.");
    return res.status(503).json({ ok: false, error: AI_BUSY_MESSAGE });
  }

  let body = req.body;
  if (typeof body === "string") {
    try {
      body = JSON.parse(body);
    } catch {
      return res.status(400).json({ ok: false, error: "Invalid JSON request body." });
    }
  }
  body = body || {};

  const action = String(body.action || "summary_and_terms");
  const topic = String(body.topic || "").trim();
  const notes = String(body.notes || "").trim();
  const level = String(body.level || "Medium").trim();
  const academicLevel = String(body.academicLevel || "Grades 11–12").trim();
  const questionMode = String(body.questionMode || "MCQs Only").trim();

  if (!topic && !notes) {
    return res.status(400).json({
      ok: false,
      error: "Please enter a topic or paste some notes first.",
    });
  }

  const combinedNotes = combineNotesAndTopic(notes, topic);

  try {
    if (action === "summary_and_terms") {
      const prompt =
        `You are an academic study assistant. From the notes or topic below, create a summary and key terms ` +
        `tailored for ${academicLevel} at ${level} difficulty.\n` +
        `Use a clear, mature, and academically rigorous tone—avoid oversimplified or juvenile phrasing. ` +
        `For Grades 11–12, emphasize conceptual understanding, quantitative reasoning, and precise terminology.\n` +
        JSON_FORMAT_RULES +
        `Use exactly this JSON shape:\n` +
        `{"summary": "6 to 8 thorough, well-structured sentences explaining the core concepts, mechanisms, and relationships", ` +
        `"key_terms": [{"term": "", "meaning": ""}] (8 to 10 items)}\n` +
        `For key_terms: provide 8 to 10 essential definitions, laws, principles, or formulas/equations for the topic. ` +
        `For mathematics, physics, chemistry, or economics, include relevant equations, constants, or units.\n` +
        `Base your response on the provided notes (or standard curriculum/textbook material if only a topic is given).\n` +
        `Notes: ${combinedNotes}`;

      const data = await callAndParse(apiKey, prompt, SUMMARY_TERMS_SCHEMA, validateSummaryAndTerms);
      return res.status(200).json({ ok: true, data });
    }

    if (action === "questions") {
      const requireMcqs =
        questionMode === "MCQs Only" || questionMode === "Mixed (MCQs + Written)";
      const requireWritten =
        questionMode === "Written Questions" || questionMode === "Mixed (MCQs + Written)";

      if (!requireMcqs && !requireWritten) {
        return res.status(200).json({ ok: true, data: { quiz: [], practice_questions: [] } });
      }

      const schemaFields = [];
      const guidanceParts = [];
      const schemaProps = {};
      const schemaRequired = [];

      if (requireMcqs) {
        schemaFields.push(
          '"quiz": [{"question": "", "options": ["A","B","C","D"], "answer": "the full text of the correct option", "topic": "short topic tag"}] (exactly 5)'
        );
        guidanceParts.push("Make wrong MCQ options plausible distractors based on common misconceptions.");
        schemaProps.quiz = {
          type: "ARRAY",
          items: {
            type: "OBJECT",
            properties: {
              question: { type: "STRING" },
              options: { type: "ARRAY", items: { type: "STRING" } },
              answer: { type: "STRING" },
              topic: { type: "STRING" },
            },
            required: ["question", "options", "answer", "topic"],
          },
        };
        schemaRequired.push("quiz");
      }

      if (requireWritten) {
        schemaFields.push(
          '"practice_questions": [{"type": "Short Answer | Numerical / Problem | Long Answer", "question": "", "answer": "clear model answer or step-by-step solution"}] (4 to 5 items)'
        );
        guidanceParts.push(
          "For practice_questions: include a mix of Short Answer, Numerical/Application (when applicable), and Long Answer conceptual questions with complete, well-explained model answers."
        );
        schemaProps.practice_questions = {
          type: "ARRAY",
          items: {
            type: "OBJECT",
            properties: {
              type: { type: "STRING" },
              question: { type: "STRING" },
              answer: { type: "STRING" },
            },
            required: ["type", "question", "answer"],
          },
        };
        schemaRequired.push("practice_questions");
      }

      const prompt =
        `You are an academic study assistant. From the notes or topic below, create practice questions ` +
        `tailored for ${academicLevel} at ${level} difficulty.\n` +
        `Use a clear, mature, and academically rigorous tone. ` +
        `For Grades 11–12, emphasize conceptual application, quantitative reasoning, and exam-style problems.\n` +
        JSON_FORMAT_RULES +
        `Use exactly this JSON shape:\n{${schemaFields.join(", ")}}\n` +
        `${guidanceParts.join(" ")}\n` +
        `Base your questions on the provided notes (or standard curriculum/textbook material if only a topic is given).\n` +
        `Notes: ${combinedNotes}`;

      const schema = { type: "OBJECT", properties: schemaProps, required: schemaRequired };
      const data = await callAndParse(apiKey, prompt, schema, (txt) =>
        validateQuestions(txt, requireMcqs, requireWritten)
      );
      return res.status(200).json({ ok: true, data });
    }

    if (action === "chapter_summary") {
      const prompt =
        `You are an academic study assistant. Create a comprehensive, textbook-grade whole-chapter study guide ` +
        `from the notes or topic below, tailored for ${academicLevel} at ${level} difficulty.\n` +
        `Use a clear, mature, and academically rigorous tone suitable for thorough exam preparation.\n` +
        JSON_FORMAT_RULES +
        `Use exactly this JSON shape:\n` +
        `{"title": "Clear chapter or topic title", ` +
        `"overview": "4 to 6 sentences introducing the chapter scope, core theme, and exam importance", ` +
        `"sections": [{"heading": "Section Title", "content": "Detailed 4 to 6 sentence explanation covering concepts, mechanisms, derivations, or context", "key_points": ["Concise bullet point 1", "Concise bullet point 2", "Concise bullet point 3"], "worked_example": "A concrete worked example, numerical illustration, or case application (or empty string if not applicable)"}] (5 to 6 sections covering the entire chapter), ` +
        `"formulas_and_terms": [{"term": "", "meaning": ""}] (8 to 12 key terms, laws, constants, or formulas), ` +
        `"common_mistakes": ["Common misconception or exam trap 1", "Common mistake 2", "Common mistake 3"] (3 to 5 items), ` +
        `"key_takeaways": ["Concise synthesis point 1", "Concise synthesis point 2"] (5 to 7 takeaways)}\n` +
        `Notes: ${combinedNotes}`;

      const data = await callAndParse(
        apiKey,
        prompt,
        CHAPTER_SUMMARY_SCHEMA,
        validateChapterSummary
      );
      return res.status(200).json({ ok: true, data });
    }

    return res.status(400).json({ ok: false, error: `Unknown action: ${action}` });
  } catch (err) {
    console.error("[StudyBuddy/api] Request failed:", err.message || err);
    return res.status(503).json({ ok: false, error: AI_BUSY_MESSAGE });
  }
};
