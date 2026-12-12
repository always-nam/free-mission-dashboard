// Vercel Serverless Function: /api/ai-analyze
// 스마트폰·외부 접속에서도 PC 로컬 브릿지(8777) 없이 Gemini 실시간 분석 + 직통 URL 추적 + 맞춤 답변 생성
const DIRECT_FORM_DOMAINS = [
  "listovey.com", "naver.me", "form.naver.com", "office.naver.com",
  "docs.google.com/forms", "forms.gle", "moaform.com", "smore.im",
  "tally.so", "typeform.com", "walla.my", "surveymonkey.com", "answer.moaform.com",
];

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";

async function fetchPageClean(url) {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    const r = await fetch(url, {
      headers: { "User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8" },
      redirect: "follow",
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (r.status === 403 || r.status === 429) {
      return { title: "", text: `[HTTP ${r.status} 차단]`, links: [] };
    }
    const html = await r.text();
    const m = html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
    const title = m ? m[1].replace(/\s+/g, " ").trim() : "";

    const hrefs = [...html.matchAll(/href=["'](https?:\/\/[^"']+)["']/gi)].map(x => x[1]);
    const plain = [...html.matchAll(/https?:\/\/[^\s"'<>\\]+/g)].map(x => x[0]);
    const links = [...new Set([...hrefs, ...plain])];

    const cleaned = html
      .replace(/<(script|style|noscript)[^>]*>[\s\S]*?<\/\1>/gi, " ")
      .replace(/<[^>]+>/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    return { title, text: cleaned.slice(0, 2200), links };
  } catch (e) {
    return { title: "", text: `[조회 오류: ${String(e.message || e).slice(0, 70)}]`, links: [] };
  }
}

async function resolveDirectUrl(startUrl) {
  const first = await fetchPageClean(startUrl);
  let direct = startUrl;
  let title = first.title;
  let text = first.text;
  const hop_log = [`1차 조회: ${startUrl}`];

  const lowStart = startUrl.toLowerCase();
  if (DIRECT_FORM_DOMAINS.some(d => lowStart.includes(d))) {
    return { direct_url: startUrl, title, text, hop_log };
  }

  for (const lk of first.links) {
    if (DIRECT_FORM_DOMAINS.some(d => lk.toLowerCase().includes(d))) {
      direct = lk.replace(/[).,;"']+$/, "");
      hop_log.push(`직통 설문 URL 발견: ${direct}`);
      const second = await fetchPageClean(direct);
      if (second.text && !second.text.startsWith("[")) {
        title = second.title || title;
        text = second.text;
      }
      return { direct_url: direct, title, text, hop_log };
    }
  }

  for (const lk of first.links) {
    const low = lk.toLowerCase();
    if (["instagram.com/p/", "instagram.com/reel/", "youtu.be/", "youtube.com/watch", "blog.naver.com/"].some(d => low.includes(d))) {
      direct = lk.replace(/[).,;"']+$/, "");
      hop_log.push(`원본 SNS/게시글 URL 추출: ${direct}`);
      break;
    }
  }

  return { direct_url: direct, title, text, hop_log };
}

async function callGeminiJson(prompt, apiKey) {
  const models = ["gemini-3-flash-preview", "gemini-3.1-flash-lite-preview", "gemini-flash-latest"];
  const payload = {
    contents: [{ role: "user", parts: [{ text: prompt }] }],
    generationConfig: {
      temperature: 0.4,
      responseMimeType: "application/json",
    },
  };
  let lastErr = "";
  for (const modelName of models) {
    try {
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${modelName}:generateContent?key=${encodeURIComponent(apiKey)}`;
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!r.ok) {
        lastErr = `${modelName}: HTTP ${r.status}`;
        continue;
      }
      const data = await r.json();
      let txt = (data?.candidates?.[0]?.content?.parts?.[0]?.text || "").trim();
      txt = txt.replace(/^```(?:json)?\s*|\s*```$/g, "").trim();
      const parsed = JSON.parse(txt);
      parsed._model = modelName;
      return parsed;
    } catch (e) {
      lastErr = `${modelName}: ${String(e.message || e).slice(0, 80)}`;
    }
  }
  return { _error: lastErr || "GEMINI_CALL_FAILED" };
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ ok: false, error: "Method Not Allowed" });

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return res.status(200).json({
      ok: false,
      error: "GEMINI_API_KEY_NOT_CONFIGURED",
      neon_thought: "⚠️ Vercel 환경변수(GEMINI_API_KEY)가 아직 등록되지 않았습니다. 등록 후 스마트폰에서도 1초 만에 AI 분석이 작동합니다!",
    });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
    const eventName = String(body.name || "");
    const startUrl = String(body.url || "");
    const prof = body.profile || {};

    const resolved = startUrl.startsWith("http")
      ? await resolveDirectUrl(startUrl)
      : { direct_url: startUrl, title: "", text: "", hop_log: [] };

    const todayStr = new Date().toISOString().slice(0, 10);
    const prompt = `너는 '무료 이벤트·설문·공모전 AI 에이전트(네온)'다.
틀에 박힌 붕어빵 문구 대신 실제 이벤트 본문을 사람처럼 읽고 사용자 상황에 맞춰 담백하고 정확히 판단해라.
오늘 날짜: ${todayStr}

[사용자 정보]
- 이름: ${prof.name || "미입력"} / 성별: ${prof.gender || "미입력"} / 나이: ${prof.age || "미입력"}
- 직업: ${prof.job || "미입력"} / 지역: ${prof.address || prof.region || "미입력"}
- 관심사: ${prof.include || "금융, 쇼핑, AI, 일상"}
- 추가 학습 정보: ${JSON.stringify(prof.learned_answers || {})}

[이벤트 정보]
- 이벤트명: ${eventName}
- 추적된 최종 URL: ${resolved.direct_url}
- 페이지 제목: ${resolved.title}
- 실제 본문 내용:
${(resolved.text || "").slice(0, 1800)}

반드시 아래 순수 JSON 형식으로만 응답해라:
{
  "event_type": "설문조사 | 단순댓글 | 퀴즈응모 | 출석체크 | 공모전 | 체험단 중 택1",
  "is_expired": true 또는 false (본문에 적힌 마감일이 오늘(${todayStr})보다 명백히 과거 연도/날짜이면 true),
  "summary": "경품·마감일·대상 조건을 1~2줄로 핵심 요약",
  "neon_thought": "🧠 네온의 진짜 생각: 할 만한지, 정확히 뭘 해야 당첨되는지, 주의 조건(마감/지역제한/스샷필수 등)을 2~3줄로 담백하게 분석",
  "smart_reply": "이 이벤트에 바로 복사해서 붙여넣을 수 있는 자연스러운 맞춤 댓글/주관식 답변 1개",
  "can_auto_survey": true 또는 false
}`;

    const ai = await callGeminiJson(prompt, apiKey);
    if (ai._error) {
      return res.status(200).json({
        ok: false,
        source: "vercel_cloud",
        direct_url: resolved.direct_url,
        hop_log: resolved.hop_log,
        error: ai._error,
        neon_thought: `⚠️ 클라우드 Gemini 호출 오류(${ai._error}). 우측 상단 [원본 보기]로 확인해 주세요.`,
        smart_reply: "",
      });
    }

    return res.status(200).json({
      ok: true,
      source: "vercel_cloud",
      model: ai._model || "gemini",
      direct_url: resolved.direct_url,
      hop_log: resolved.hop_log,
      event_type: ai.event_type || "이벤트",
      is_expired: !!ai.is_expired,
      summary: ai.summary || "",
      neon_thought: ai.neon_thought || "",
      smart_reply: ai.smart_reply || "",
      can_auto_survey: !!ai.can_auto_survey,
    });
  } catch (e) {
    return res.status(200).json({
      ok: false,
      source: "vercel_cloud",
      error: String(e.message || e).slice(0, 100),
      neon_thought: "⚠️ 클라우드 분석 처리 중 오류가 발생했습니다.",
    });
  }
}
