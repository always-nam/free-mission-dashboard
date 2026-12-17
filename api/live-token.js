// Vercel Serverless Function: /api/live-token
// 브라우저에 GEMINI_API_KEY를 노출하지 않고 1회용 15분 임시 토큰(Ephemeral Token) 발급 (gemini-4-live 우선, 3.1 폴백)
export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ ok: false, error: "Method Not Allowed" });

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return res.status(200).json({ ok: false, error: "GEMINI_API_KEY_NOT_CONFIGURED" });
  }

  const body = typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});
  const sysText = String(body.systemInstruction || "너는 남대표님 전담 무료 이벤트·연금 AI 비서 네온이다. 한국어 존댓말로 간결하고 친절하게 대답해라.").slice(0, 3500);
  const exp = new Date(Date.now() + 15 * 60 * 1000).toISOString();

  const models = ["models/gemini-4-live", "models/gemini-3.1-flash-live-preview"];
  let lastErr = "";
  for (const model of models) {
    try {
      const payload = {
        uses: 1,
        expireTime: exp,
        bidiGenerateContentSetup: {
          model,
          generationConfig: {
            responseModalities: ["AUDIO"],
            speechConfig: {
              voiceConfig: {
                prebuiltVoiceConfig: { voiceName: "Aoede" }
              }
            }
          },
          systemInstruction: {
            parts: [{ text: sysText }]
          }
        }
      };
      const r = await fetch(`https://generativelanguage.googleapis.com/v1alpha/auth_tokens?key=${encodeURIComponent(apiKey)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!r.ok) {
        const errTxt = await r.text();
        lastErr = `${model}: HTTP ${r.status} ${errTxt.slice(0, 120)}`;
        continue;
      }
      const data = await r.json();
      if (data && data.name) {
        return res.status(200).json({ ok: true, token: data.name, model });
      }
      lastErr = `${model}: empty token`;
    } catch (e) {
      lastErr = `${model}: ${String(e.message || e).slice(0, 100)}`;
    }
  }
  return res.status(200).json({ ok: false, error: lastErr || "TOKEN_ISSUE_FAILED" });
}
