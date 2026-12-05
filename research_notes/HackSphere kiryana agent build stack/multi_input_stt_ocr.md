# Multi-input understanding (STT, handwritten OCR, language detection) for Urdu / English / Roman Urdu kiryana orders

Research date: 2026-12-05. Many official doc pages were retrieved as cached copies dated Oct to Dec 2026. Model names change often, so the team should re-check the Groq console and Google AI Studio on the day.

Recommended stack in one paragraph (an inference; evidence follows below):
- **Primary for voice:** one Gemini Flash-class call on the raw WhatsApp .ogg. Use `gemini-3.8-flash`, or `gemini-3.5-flash-lite` if speed matters more. The call returns transcript + detected language + order JSON via structured output, and logs `usage_metadata`.
- **Parallel or fallback for voice:** Groq `whisper-large-v3` (or `-turbo`) with `language="ur"`, `response_format="verbose_json"` and a 224-token vocabulary prompt. Its `avg_logprob` / `no_speech_prob` give a numeric STT confidence. A Groq or Gemini text LLM then turns the transcript into JSON.
- **Primary for handwriting:** Gemini Flash / Flash-Lite vision with a response schema. Fallback: Groq `qwen/qwen3.8-27b` vision in JSON mode.
- **Offline last resort:** local faster-whisper `small` int8 on CPU.

---

## 1. Groq speech-to-text: models, Urdu, formats, limits, confidence, prompt

### Takeaway
Groq offers only two Whisper models: `whisper-large-v3` (WER 10.3%, $0.111/hr, 189x real-time) and `whisper-large-v3-turbo` (WER 12%, $0.04/hr, 216x). Distil-whisper has been shut down. Both models accept `ogg`, a 25 MB file on the free tier, an ISO-639-1 `language` parameter, and a `prompt` of up to 224 tokens. `verbose_json` returns per-segment `avg_logprob`, `no_speech_prob` and `compression_ratio`, which can serve as confidence signals. The base rate limit is 20 RPM, 2K RPD and 7.2K audio-seconds per hour, which is plenty for live judging.

### Cited Findings
- Models: `whisper-large-v3-turbo` costs $0.04/hr with speed factor 216, WER 12%, no translation. `whisper-large-v3` costs $0.111/hr with speed factor 189, WER 10.3%, and supports translation. Groq recommends v3 for "error-sensitive multilingual" use and turbo for the best price/performance. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- Supported formats: `flac, mp3, mp4, mpeg, mpga, m4a, ogg, wav, webm`. OGG is listed. Opus is not mentioned as a separate codec or extension. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- Max file size is 25 MB on the free tier and 100 MB on the dev tier, with a `url` parameter for larger files. Minimum length is 0.01 s, but billing has a 10-second minimum per request. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- The `language` parameter is optional and takes ISO-639-1 codes. Supplying it "will improve accuracy and latency." The translations endpoint accepts only `en`. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- The `prompt` parameter is optional and "limited to 224 tokens." — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- `response_format` can be `json` (default), `verbose_json`, or `text`. `verbose_json` segments include `id, seek, start, end, text, tokens, temperature, avg_logprob, compression_ratio, no_speech_prob`. Groq's guidance:
  - `avg_logprob` closer to 0 means higher confidence.
  - `no_speech_prob` near 1 suggests silence or non-speech.
  - Unusual `compression_ratio` values point to clarity or word-boundary problems.
  - `timestamp_granularities` of `segment` and `word` require `verbose_json`.
  — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- Rate limits for both whisper-large-v3 and whisper-large-v3-turbo: 20 RPM, 2K RPD, 7.2K audio-seconds per hour (ASH), 28.8K audio-seconds per day (ASD). The page is ambiguous about tier: the table header says "Free Plan Limits / Developer Plan Limits" while the text says they are "base limits for the Developer plan". The org-specific source of truth is console.groq.com/settings/limits. — [Groq rate limits](https://console.groq.com/docs/rate-limits)
- Deprecations:
  - `distil-whisper-large-v3-en` was shut down on 08/23/25 in favour of `whisper-large-v3-turbo`.
  - No other Whisper deprecations are listed.
  — [Groq deprecations](https://console.groq.com/docs/deprecations)

### Inferences
- WhatsApp voice notes are Opus audio in an OGG container. Because Groq lists `ogg`, uploading the .ogg directly should work. As a safety net, the code should catch a 400 error, convert with ffmpeg to 16 kHz mono FLAC or WAV, and retry. Test this on a real WhatsApp file before judging.
- Latency: at 189x to 216x real-time, a 15 to 30 s voice note takes well under a second of compute. Network round-trip will dominate the total.
- Choose `whisper-large-v3` over turbo for this use case. Urdu is low-resource and code-switched, and the published WER gap (10.3% vs 12%, English-weighted) probably widens for Urdu. The cost difference does not matter at hackathon scale.
- Prompt-biasing strategy (the 224-token cap allows roughly 40 to 80 short words):
  - Put a short example sentence in the target output style plus the product vocabulary in the prompt.
  - Example: "2 kg chawal, dedh dozen anday, aadha kilo cheeni, Olper's doodh, Tarang, paao, darjan, aata, ghee, daal".
  - Whisper's prompt mainly steers spelling, script and style. If the prompt is written in Roman Urdu, Whisper tends to continue in Roman script. If it is in Urdu script, Whisper tends to continue in Urdu script. This is known Whisper prompt behaviour, not stated on the Groq page, so test it.
- Do not use the translations endpoint: it only outputs English.

### Gaps
- Groq's page does not publish Urdu-specific WER and does not say whether the Opus codec inside OGG is decoded server-side. A live test is needed.
- I could not confirm whether the Groq transcription response includes a `usage` object or audio duration. The response `x-groq` / `x-ratelimit` headers and `verbose_json` `duration`/segment `end` values can serve as real audio-seconds usage, but verify the field names in a live response.

---

## 2. Google Gemini: native audio, Urdu, OCR, structured output, tokens, limits

### Takeaway
Current Gemini models as of the Nov 2026 docs:
- Stable: `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, and a dedicated `gemini-3.5-transcribe`.
- Preview: `gemini-3-flash-preview`.
- Limited access: Gemini 2.5.

Gemini accepts OGG and Opus natively at 32 tokens per second of audio. One call can transcribe and extract order JSON with a schema. The strongest Urdu evidence is that Gemini-2.5-Pro reached about 2.8% WER on code-switched Urdu vs 53% for Whisper-large-v3. The dedicated Gemini 3.5 Transcribe model does **not** list Urdu and has no confidence output, so use a general Flash model for Urdu.

### Cited Findings
- Model list (Nov 2026 docs). Several of these model IDs are newer than my training data, and I could not cross-check them against a second source:
  - Stable: `gemini-4-argon`, `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.5-transcribe` / `gemini-3.5-transcribe-live`, `gemini-omni-1.1-flash`.
  - Preview: `gemini-3-flash-preview`, `gemini-3.1-pro-preview`.
  - Gemini 2.5 (`gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-2.5-pro`) "will continue to be served until further notice". The page recommends 3.5 Flash-Lite or 3.8 Flash for new projects.
  - Shut down: `gemini-2.0-flash`, `gemini-2.0-flash-lite`, `gemini-3.1-flash-lite-preview`, `gemini-3-pro-preview`.
  — [Gemini models](https://ai.google.dev/gemini-api/docs/models)
- Audio understanding:
  - Supported formats include `audio/ogg` and Opus, plus WAV, MP3, AIFF, AAC, FLAC, M4A, WebM and others.
  - Audio costs "32 tokens per second of audio (1 minute = 1,920 tokens)".
  - Up to 9.5 h of audio per prompt.
  - Inline requests are capped at 20 MB in total. The Files API is for larger files.
  - Audio is downsampled to 16 Kbps and multi-channel audio is merged.
  - Code examples use `gemini-3.8-flash`. The transcription example passes a JSON schema with per-segment `language` and `emotion` fields.
  - Dedicated real-time STT is pointed to Google Cloud Speech-to-Text.
  — [Gemini audio docs](https://ai.google.dev/gemini-api/docs/audio)
- Gemini 3.5 Transcribe:
  - Uses `client.interactions.create()` with `generation_config["transcription_config"]`.
  - Config fields: `language_codes` (BCP-47; empty means auto-detect), `custom_vocabulary` (up to 1,000 terms, best at ≤100), and `mode` = verbatim (default) or smart.
  - "Handles intra-sentence and inter-sentential code-switching."
  - **Urdu is not in its 85+ locale table**; Hindi, Bengali, Punjabi and Sindhi are.
  - Confidence scores are not mentioned. Output-script control is not documented.
  - Custom vocabulary cannot be combined with diarization or word timestamps.
  — [Gemini transcribe docs](https://ai.google.dev/gemini-api/docs/transcribe); [model card](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-transcribe)
- Structured output (Python google-genai SDK, current docs):
  - Syntax: `config={"response_format": {"text": {"mime_type": "application/json", "schema": Model.model_json_schema()}}}`, then parse with `Model.model_validate_json(response.text)`.
  - Output is syntactically valid JSON but not guaranteed semantically correct, so validate it.
  - The listed models include Gemini 3.5 Flash, 3.1 Flash-Lite, and 2.5 Flash / Flash-Lite. Examples use `gemini-3.5-flash`.
  - The page does not discuss combining a schema with image or audio input, nor `usage_metadata`.
  - Older SDK versions used `response_mime_type` / `response_schema`. Check which syntax the installed SDK version accepts.
  — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- Urdu ASR evidence (UrduSpeech, arXiv May 2026). On a 9-hour native-annotated evaluation set:

  | Model | WER (no code-switching) | WER (code-switched) | CER (code-switched) |
  |---|---|---|---|
  | Whisper-Large-v3 | 0.289 | 0.532 | 0.556 |
  | OmniASR-LLM-1B | 0.295 | 0.499 | 0.416 |
  | Gemini-2.5-Pro | 0.023 | 0.028 | 0.018 |

  - Whisper failed on code-switched speech by "transliterating or translating English into Urdu script".
  - Even with a prompt forbidding Devanagari, annotators still had to fix some Gemini output that came out "in Hindi script instead of Urdu".
  - Caveats: the paper has internal inconsistencies, and the ground truth was built by correcting Gemini output, which may favour Gemini.
  — [UrduSpeech arXiv 2605.17846](https://arxiv.org/pdf/2605.17846)
- Handwriting OCR evidence (NED University benchmark on the UNHD Urdu Nastaliq handwriting dataset: 2,465 lines, 336 writers, zero-shot):

  | System | CER | WER |
  |---|---|---|
  | **Gemini 3.5 Flash-Lite** | **0.172** | **0.377** |
  | Claude Sonnet 5 | 0.266 | 0.523 |
  | UTRNet-Large | 0.308 | 0.783 |
  | Qwen3-VL-8B | 0.486 | 0.838 |
  | Qwen2.5-VL-7B | 0.646 | 0.950 |
  | Tesseract | 0.722 | 1.18 |

  - Gemini showed no repetition loops. Qwen models looped on 0.8% to 1.7% of lines. InternVL hallucinated fluent unrelated Urdu.
  - Roman Urdu was not evaluated.
  — [Benchmarking VLMs for Urdu Nastaliq Handwriting, arXiv 2611.01635](https://arxiv.org/pdf/2611.01635)
- Pricing and free tier: a cached copy of the pricing page shows "Free of charge" Standard-tier input and output for `gemini-3.1-flash-lite` ($0.25 text/image, $0.50 audio, $1.50 output per 1M paid), `gemini-2.5-flash`, and `gemini-2.5-flash-lite`. That copy did **not** list 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite or 3.5 Transcribe, so it may be stale. — [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)
- Rate limits: the docs no longer print free-tier RPM/TPM/RPD numbers. Limits "depend on ... your usage tier and can be viewed in Google AI Studio" (aistudio.google.com/rate-limit). — [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)

### Inferences
- **One call vs two calls:**
  - One Gemini call (audio in, `{transcript, language, items[]}` out) is the simplest and probably the most accurate for code-switched Urdu, based on the UrduSpeech gap.
  - But Gemini gives no per-token logprob confidence. Running Groq Whisper **in parallel** (asyncio) gives a numeric STT confidence and a second transcript for cross-checking.
  - The judging rubric scores voice separately, so showing both the transcript and the structured JSON is good for demos.
- Model choice for live judging:
  - Flash-Lite (`gemini-3.5-flash-lite`, or `gemini-3.1-flash-lite` if 3.5 is not on free tier) is the fastest and is the model with the best published Urdu handwriting CER.
  - `gemini-3.8-flash` is the quality option.
  - If a model supports thinking, set the thinking budget low or to minimal to cut latency (verify the parameter for the chosen model).
- Token logging: the google-genai SDK exposes `response.usage_metadata` (`prompt_token_count`, `candidates_token_count`, `total_token_count`, and `thoughts_token_count` when thinking is used). Log it verbatim, together with Groq's `usage` from chat completions, to satisfy the "no fabricated token logs" rule. This comes from general SDK knowledge and is not confirmed on the fetched pages, so print the raw object once to confirm the field names.
- Audio token cost is small: a 30 s note is about 960 input tokens.
- Do not use `gemini-3.5-transcribe` for Urdu: Urdu is not a listed locale and it gives no confidence output. Its `custom_vocabulary` is attractive, but the Urdu risk is too high without testing.

### Gaps
- Exact free-tier RPM/RPD for the 3.x Flash models was not available in the fetched docs. The team must check AI Studio. Older public free-tier figures were roughly 10 to 15 RPM and a few hundred to 1,000 RPD for Flash and Flash-Lite, but I could not verify current values.
- No published latency numbers for Gemini audio or vision calls. Expect a few seconds per call; measure it.
- No published benchmark of Gemini on **Roman Urdu** handwriting or speech.
- Model naming is inconsistent across doc pages: the pricing and structured-output pages mention `gemini-3.5-flash`, while the models page lists 3.6 and 3.8 Flash. Use whatever `client.models.list()` returns.

---

## 3. Output script: Urdu script vs Roman Urdu; Whisper script-confusion issues

### Takeaway
Urdu ASR models generally output correct Perso-Arabic script for pure Urdu. The real problems are code-switched English (transliterated or translated into Urdu script by Whisper), orthographic variants, and occasional Hindi/Devanagari output (seen even with Gemini). For a catalog-matching pipeline, the best design is:
1. Keep the raw transcript in whatever script the model produced.
2. Have the extraction LLM produce a **normalized Roman Urdu / English item name** plus the original-script text.
3. Match against a catalog that stores Urdu script, Roman spellings and English aliases for each product.

### Cited Findings
- An Interspeech 2026 analysis found Urdu is "the only language where all models produce correct-script output". Wrong-script output affected Sindhi, Punjabi and Pashto, and Urdu's errors were mainly Unicode variants (Yeh vs Farsi Yeh).
  - Urdu WER: Whisper-large-v3 21.2 (Common Voice) / 21.6 (FLEURS); SeamlessM4T-Large 17.1 / 16.3.
  - Models delete 27% to 62% of Latin (English) tokens and transliterate 9% to 54% of them into the native script; only 1% to 11% are preserved.
  - Whisper's autoregressive decoder hallucinates insertions and sometimes loops.
  — [Dissecting ASR Failures in Low-Resource South Asian Languages (Interspeech 2026)](https://aghaaliraza.com/publications/2026--Interspeech--Dissecting_ASR_Failures_in_Low-Resource_South_Asian_Languages.pdf)
- Whisper-Large-v3 on code-switched Urdu "transliterat[ed] or translat[ed] English into Urdu script" (code-switched WER 53%). Gemini-2.5-Pro sometimes produced "Hindi script instead of Urdu" despite a prompt forbidding Devanagari. — [UrduSpeech arXiv 2605.17846](https://arxiv.org/pdf/2605.17846)
- Hindi/Urdu confusion in OpenAI STT has been reported by developers, for example Hindi TTS audio transcribed as Urdu (May 2024). Suggested workarounds were priming instructions and a second LLM pass to convert to the intended script. — [OpenAI community thread](https://community.openai.com/t/api-confuses-hindi-with-urdu/760823)
- The "WER We Stand" Urdu benchmark found that spelling variants of the same word ("chahiye" in several orthographies, "ho ga" vs "hoga") cause many false errors, and recommends robust Urdu normalization. It also found Seamless *translates* English words (e.g. "Research" became "Tehqeeq"). On conversational Urdu, Whisper-large scored WER 18.30 base and 17.86 fine-tuned, the best of the models tested. — [WER We Stand, arXiv 2409.11252](https://arxiv.org/html/2409.11252v3)
- Groq Whisper accepts an ISO-639-1 `language` (use `ur`) and a 224-token prompt. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)

### Inferences
- Mitigations, in order of usefulness:
  1. Pass `language="ur"` to Whisper. This stops it from auto-detecting Hindi and producing Devanagari, and from guessing Arabic or Persian.
  2. Write the prompt with domain vocabulary in the desired script.
  3. Post-check the transcript: if it contains any characters in the Devanagari block (U+0900 to U+097F), re-run or send it to the LLM with the instruction "transliterate to Urdu/Roman Urdu".
  4. Apply Unicode NFKC plus Urdu normalization (unify ي/ی, ك/ک, ه/ہ).
  5. Let the Gemini or Groq LLM extraction step output canonical Roman/English item names (`"chawal"` / `"rice"`) for catalog matching.
- Roman Urdu output is more practical for the JSON (judges and graders read Latin script; catalog fuzzy matching is easier). Keep `raw_text` in the original script for transparency.
- Number words (dedh, dhai, paao, aadha, darjan, sawa, pone) should be normalized deterministically in Python after extraction, not left only to the LLM. Unit normalization is worth 4 marks, so do it in code with a lookup table that covers both Urdu script and Roman spellings.

### Gaps
- I found no controlled study of whether Whisper's `prompt` reliably forces Roman Urdu output. This is anecdotal Whisper behaviour and needs a quick test.
- I did not find a fetched GitHub issue that specifically documents Whisper producing Devanagari for Urdu audio; a related discussion (#1662) is about the reverse (Hindi audio output in Arabic/Persian script).

---

## 4. Local fallback on a Windows x64 laptop with Intel iGPU (CPU only)

### Takeaway
faster-whisper `small` int8 on a modern 8-thread CPU runs at roughly 8x real-time (13 min of audio in 1m42s). A 20 s voice note would take a few seconds, which is viable as an offline fallback. But Whisper-small Urdu WER is poor (about 49 to 56% base). `medium` or `large-v3-turbo` int8 would be slower, and on an unknown laptop CPU may take 10 to 30 s or more per note. Use local only as a degraded fallback, and preferably feed its output to an LLM for repair.

### Cited Findings
- faster-whisper CPU benchmark (13-min audio, Intel i7-12700K, 8 threads, `small` model):

  | Implementation | Precision | Time | RAM |
  |---|---|---|---|
  | openai/whisper | fp32 | 6m58s | — |
  | whisper.cpp | fp32 | 2m05s | — |
  | whisper.cpp (OpenVINO) | fp32 | 1m45s | — |
  | faster-whisper | fp32 | 2m37s | — |
  | faster-whisper | int8 | 1m42s | 1477 MB |
  | faster-whisper, `batch_size=8` | int8 | 51s | 3608 MB |

  — [faster-whisper README](https://github.com/SYSTRAN/faster-whisper)
- faster-whisper details: no system FFmpeg needed (PyAV bundles it, so it decodes .ogg directly). `info.language` and `info.language_probability` are exposed. It has a Silero VAD filter (`vad_filter=True`). It supports Distil checkpoints and the `"turbo"` model name. It needs Python ≥3.9. GPU on Windows needs CUDA libraries, which are not relevant for an Intel iGPU. — [faster-whisper README](https://github.com/SYSTRAN/faster-whisper)
- Urdu WER by Whisper size (base → fine-tuned), from the "WER We Stand" benchmark:

  | Model | Read speech (ARL) | Conversational |
  |---|---|---|
  | small | 48.70 → 28.60 | 55.67 → 32.92 |
  | medium | 37.04 → 25.38 | 40.22 → 28.87 |
  | large | 26.25 → 23.79 | 18.30 → 17.86 |

  tiny and base hallucinate heavily (WER >100% before fine-tuning). — [WER We Stand, arXiv 2409.11252](https://arxiv.org/html/2409.11252v3)
- A 2025 arXiv paper ("Assessing the Feasibility of Lightweight Whisper Models for Low-Resource Urdu Transcription", 2508.09865) evaluates small Whisper models for Urdu. Seen in search results only; not fetched. — [arXiv 2508.09865](https://arxiv.org/pdf/2508.09865)

### Inferences
- On a typical student laptop (4 to 8 cores, 8 to 16 GB RAM):
  - `small` int8 is the realistic local choice (about 1.5 GB RAM, roughly 3 to 8 s for a 20 s note).
  - `large-v3-turbo` int8 needs about 1.5 to 2 GB RAM and is perhaps 3 to 5x slower than small, so likely 10 to 30 s per note. This is an extrapolation; no CPU turbo benchmark was found.
  - whisper.cpp with OpenVINO could use Intel hardware but is extra setup risk in a 3-hour build.
- Always pass `language="ur"` locally, because small models misidentify Urdu.
- Pre-download the model before the event (the venue Wi-Fi may be slow).
- Urdu-finetuned Whisper checkpoints exist on Hugging Face (from the community and the benchmark authors), but converting them to CTranslate2 during the hackathon is not worth the time. Mention them as future work only.

### Gaps
- No specific Urdu-finetuned HF model card was verified in this research (names and WER not confirmed).
- No CPU real-time factor was found for large-v3-turbo int8 or for Intel laptop CPUs.

---

## 5. Handwritten OCR options (Urdu Nastaliq, English, Roman Urdu)

### Takeaway
Gemini Flash-Lite-class vision is the best-evidenced option for Urdu handwriting (CER 0.17, about 35% better than the next system and far better than Qwen-VL or Tesseract). Groq's Llama 4 Scout and Maverick vision models are **shut down**. Groq's current vision model is `qwen/qwen3.8-27b` (JSON mode, up to 3 images, 2048 tokens per image), which is usable as a fallback; older 7B to 8B Qwen-VL models performed poorly on Urdu handwriting. Use Gemini primary, Groq Qwen fallback, and skip Tesseract.

### Cited Findings
- Gemini 3.5 Flash-Lite had the lowest CER (0.1718) and WER (0.3772) on UNHD Urdu handwriting, ahead of Claude Sonnet 5 (0.2656), UTRNet (0.3084), Qwen3-VL-8B (0.4861), Qwen2.5-VL-7B (0.6464) and Tesseract (0.7215).
  - All VLMs got the same prompt: transcribe "character for character, including any diacritics".
  - Gemini had no repetition loops.
  - A second VLM pass correcting another OCR system's output improved results by 17.9% (Gemini) to 21.9% (Claude) over UTRNet's text.
  — [arXiv 2611.01635](https://arxiv.org/pdf/2611.01635)
- Groq vision now lists `qwen/qwen3.8-27b` and `meta-models/muse-spark-open` (limited preview).
  - qwen3.8-27b: max 20 MB per image URL request, max 3 images, each image = 2048 input tokens, supports `response_format={"type":"json_object"}` with images, and lists OCR as a task.
  — [Groq vision docs](https://console.groq.com/docs/vision)
- Groq deprecations:
  - `meta-llama/llama-4-scout-17b-16e-instruct` was shut down on 07/17/26. Replacements: `openai/gpt-oss-120b` or `qwen/qwen3.6-27b`.
  - `llama-4-maverick-17b-128e-instruct` was shut down on 03/09/26.
  - The Llama 3.2 vision previews were shut down on 04/14/25.
  — [Groq deprecations](https://console.groq.com/docs/deprecations)
  - Note: the deprecations page names `qwen3.6-27b` while the vision and rate-limit pages name `qwen3.8-27b`. Use whatever the model list endpoint returns.
- Groq base limits for `qwen/qwen3.8-27b`: 30 RPM, 1K RPD, 8K TPM, 200K TPD. At 2048 tokens per image, 8K TPM allows only about 3 image requests per minute. — [Groq rate limits](https://console.groq.com/docs/rate-limits)
- Other prior work exists on Urdu printed and newspaper OCR (arXiv 2505.13943) and on LLM OCR for low-resource scripts (arXiv 2412.16119). Seen in search results only, not fetched. — [arXiv 2505.13943](https://arxiv.org/pdf/2505.13943); [arXiv 2412.16119](https://arxiv.org/html/2412.16119v1)

### Inferences
- Prompt design for the shopping-list image:
  - Ask the model to (a) transcribe each line verbatim in its original script, then (b) output normalized items. This uses the "transcribe then structure" pattern, which mirrors the correction-pass gains above.
  - Use a response schema with `raw_line`, `script` (urdu | roman_urdu | english), `item`, `quantity`, `unit`, `brand`, `confidence`, and `illegible: bool`.
- Image preprocessing with VLMs:
  - Light steps help most: EXIF-rotate, downscale the long side to about 1600 to 2000 px (faster upload, fewer tokens), and optionally an auto-contrast or CLAHE pass for dim photos.
  - Heavy binarization or deskew is mainly a classical-OCR technique and can remove stroke detail that VLMs use.
  - No source in this research measured preprocessing effects on VLMs; the benchmark gave VLMs raw line images. If time allows, A/B test it on two or three sample photos.
- Google Cloud Vision `DOCUMENT_TEXT_DETECTION` is another option. It needs a separate GCP project and billing setup and was not benchmarked for Urdu handwriting in the sources found, so it is not recommended for the 3-hour window.

### Gaps
- No benchmark found for **Roman Urdu** or mixed-script handwritten lists, or for full-page lists (the UNHD benchmark used single lines).
- No Urdu-handwriting evaluation of the Gemini 3.6/3.8 Flash or Groq qwen3.8-27b models specifically.

---

## 6. Language detection for code-switched Urdu / Roman Urdu

### Takeaway
Off-the-shelf language-ID tools do not handle Roman Urdu: it looks like Latin-script text and gets labelled English, Hindi or random languages. The most robust and demo-friendly approach combines three signals:
1. A deterministic **script detector**: Unicode ranges for Arabic/Urdu (U+0600 to U+06FF, U+0750 to U+077F, U+FB50 to U+FDFF, U+FE70 to U+FEFF) vs Latin vs Devanagari.
2. A small Roman Urdu lexicon hit-rate check (aur, wohi, jo, liya, chahiye, kilo, dozen, dedh, paao, anday, chawal ...).
3. The LLM's own label in the structured output.

Report it as `{"primary_language": "ur", "script": "latin|arabic|mixed", "code_switched": true, "languages": {"ur": 0.7, "en": 0.3}, "detector": "script+lexicon+llm", "whisper_language": "ur"}`.

### Cited Findings
- lingua-py supports 75 languages including Urdu and Hindi. Its `detect_multiple_languages_of` for mixed text is "still in an experimental state" and less accurate on short phrases. The README says nothing about romanized Urdu or Hindi. It uses a few dozen MB of RAM (Rust-backed). Low-accuracy mode degrades significantly below 120 characters. — [lingua-py](https://github.com/pemistahl/lingua-py)
- faster-whisper exposes `info.language` and `info.language_probability`. — [faster-whisper README](https://github.com/SYSTRAN/faster-whisper)
- Gemini's transcription example schema includes a per-segment `language` field and asks the model to detect each segment's primary language. — [Gemini audio docs](https://ai.google.dev/gemini-api/docs/audio)
- Gemini 3.5 Transcribe auto-detects 85+ languages including mid-session code-mixing, but Urdu is not listed. — [Gemini transcribe docs](https://ai.google.dev/gemini-api/docs/transcribe)
- UrduSpeech handled Hindi/Urdu disambiguation through prompting rather than a dedicated LID model. — [UrduSpeech arXiv 2605.17846](https://arxiv.org/pdf/2605.17846)

### Inferences
- With Groq, if `language="ur"` is forced, Whisper's returned language is just the forced value and not a detection. To *detect*, make one call without `language` and read `verbose_json` `language`. The extra call adds latency, so the script+lexicon+LLM approach is preferred.
- fastText lid.176 includes Urdu (`__label__ur`) but, like lingua, is trained on native-script text and will mislabel Roman Urdu. This is general knowledge and was not verified in this session.
- Per-item language tags (the source token of each item) look good in the JSON for judges but are optional.

### Gaps
- No published benchmark of LID tools on Roman Urdu was found in this session.

---

## 7. Confidence-score pattern and "needs clarification" thresholds

### Takeaway
Combine three signals into each item's `confidence`:
1. **STT confidence**: from Groq Whisper `avg_logprob` (exp() of it gives a rough per-token probability) and `no_speech_prob`, or for images a VLM `illegible` flag.
2. **LLM self-reported confidence** per field, from the schema.
3. **Catalog-match score**: rapidfuzz similarity of the item to catalog aliases in Urdu script, Roman and English.

Ask for clarification if any key field is low. LLM self-reported confidence alone is poorly calibrated.

### Cited Findings
- Groq `verbose_json` guidance: `avg_logprob` closer to 0 means higher confidence; `no_speech_prob` near 1 means silence; abnormal `compression_ratio` indicates problems. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- Gemini 3.5 Transcribe documents no confidence scores. — [Gemini transcribe docs](https://ai.google.dev/gemini-api/docs/transcribe)
- Gemini structured output guarantees JSON syntax, not semantic correctness, so values must be validated in code. — [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output)
- VLMs can "confidently hallucinate" fluent but wrong Urdu (InternVL), and models can loop or refuse on hard handwriting. — [arXiv 2611.01635](https://arxiv.org/pdf/2611.01635)

### Inferences
- Suggested heuristics (my own engineering judgement, not from any source; tune on samples):
  - `stt_conf = clamp(exp(mean segment avg_logprob), 0, 1)`. Set it to 0 if `no_speech_prob > 0.6` or `compression_ratio > 2.4`. These are the classic Whisper default thresholds, which are commonly used but not stated on Groq's page.
  - `catalog_conf = rapidfuzz token_set_ratio / 100` against the best alias.
  - `final = 0.4*llm_conf + 0.3*catalog_conf + 0.3*stt_conf`. For images, replace stt_conf with 1 - illegible.
- Flag `needs_clarification` when any of these is true:
  - final < 0.6, or catalog_conf < 0.7
  - quantity or unit is missing
  - the item text is a reference such as "wohi doodh jo pichli baar liya tha", which should trigger an order-history lookup tool rather than a guess
  - brand is ambiguous (several catalog brands match)
- Have the bot send a WhatsApp follow-up for flagged items only, and show the confidence breakdown in the JSON for the judges.
- Cross-check: if both Gemini and Groq Whisper transcripts are available, word overlap (or LLM agreement on the extracted items) is a strong extra confidence signal. Agreement means confident; disagreement means asking.

### Gaps
- No academic calibration data was found for Whisper `avg_logprob` on Urdu. The thresholds above are heuristic.

---

## 8. Audio handling: WhatsApp OGG/Opus on Windows

### Takeaway
Send the WhatsApp .ogg straight to Gemini (OGG and Opus officially supported) and to Groq (`ogg` listed). Keep an ffmpeg conversion fallback to 16 kHz mono WAV or FLAC. faster-whisper decodes OGG itself via bundled PyAV, with no system ffmpeg needed. pydub needs an ffmpeg binary on PATH on Windows.

### Cited Findings
- Gemini supports `audio/ogg` and Opus, and downsamples to 16 Kbps mono. Inline requests are limited to 20 MB. — [Gemini audio docs](https://ai.google.dev/gemini-api/docs/audio)
- Groq accepts `ogg` (Opus is not explicitly named) up to 25 MB on the free tier, with a 10 s billing minimum. — [Groq STT docs](https://console.groq.com/docs/speech-to-text)
- faster-whisper: "FFmpeg does not need to be installed on the system" because PyAV bundles the FFmpeg libraries. — [faster-whisper README](https://github.com/SYSTRAN/faster-whisper)

### Inferences
- Windows setup:
  - Install ffmpeg with `winget install Gyan.FFmpeg` (or choco/scoop), or `pip install imageio-ffmpeg` and point pydub to its binary.
  - Conversion command: `ffmpeg -y -i in.ogg -ac 1 -ar 16000 out.wav`. Use `-c:a flac` for FLAC.
  - Alternative: use PyAV (`pip install av`) directly in Python to avoid a PATH dependency.
- WhatsApp Cloud API media arrives as `audio/ogg; codecs=opus`. Pass `mime_type="audio/ogg"` to Gemini.
- For Twilio WhatsApp the media URL needs basic auth to download.
- Voice notes are usually under 1 MB, so use inline bytes for Gemini rather than the Files API. This saves a round-trip and reduces latency.
- Run Gemini and Groq calls concurrently with `asyncio.gather` to keep total latency to roughly that of the slower call (likely 2 to 5 s). This is an estimate; no source measured it.

### Gaps
- No official confirmation that Groq decodes the Opus codec inside OGG. Test it with a real WhatsApp voice note before the live demo.
