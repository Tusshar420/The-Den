# Performance, speech and emotion

## One intention per beat
Map narrative meaning to visible and audible action. Keep the emotional intensity appropriate to the subject. A healthcare explanation should not manufacture panic; a reflective story should not carry a sales smile throughout.

| Intent | Face / gaze | Gesture | Delivery / pause |
|---|---|---|---|
| Curiosity | Slight brow lift; focus on viewer or revealed object | A small inviting palm or lean | Ask clearly; short thought pause |
| Concern | Gently drawn brows; attentive gaze | Hands settle rather than flail | Warm, slower phrase; avoid alarmist whisper |
| Realisation | Eyes refocus; small brow change | Brief head turn toward the discovery | A natural breath, then a clear reveal |
| Reassurance | Relaxed brow and jaw; slight authentic smile | Open, steady hand | Warm sentence ending; space to absorb it |
| Delight | Engaged eyes, modest smile | A short, purposeful lift | Brighter phrase, not shouting |
| Confidence | Steady gaze, relaxed mouth | A precise pointing/open-palm gesture | Clear emphasis on the takeaway |

Treat these as proposed acting options, not traits observed in the Instagram reference. Use anticipation → action → settle. Eye movement can lead a head turn; a gesture can slightly anticipate the emphasized word. Keep motion bounded and physically consistent. Do not animate every facial feature continuously. Avoid frozen smiles, dead stares, rhythmic mechanical blinking, abrupt emotion swaps and arbitrary hand motions.

Use up to the mode's pose/expression ceiling. 'Three expressions' means a small reusable library, not three jump cuts per sentence. Maintain the expression long enough to read. A single well-timed look can be more effective than a large gesture.

## Voice brief
Specify language, dialect only when requested, delivery age/timbre rather than identity imitation, emotional baseline, pace, pronunciation dictionary, emphasis and clean sentence endings. Maintain the same authorized voice/settings throughout. Do not imitate the reference creator's recognizable voice or clone any real person without appropriate permission.

Write spoken Hindi naturally. Keep brand/technical terms in the form that is pronounced correctly, even when the display spelling differs. Test names, numbers and language switches. A transcription spelling is not necessarily a good TTS spelling. Do not add filler words merely to imitate casual speech.

## Pauses as production decisions
Starting ranges, to be adjusted by listening:
- small phrase/breath separation: approximately 180–350 ms;
- thought transition or question-to-answer gap: approximately 350–600 ms;
- meaningful reveal/emotional hold: approximately 500–850 ms, only when earned.

Do not force these everywhere or claim they guarantee retention. Keep word, sentence and visual rhythm coherent. Silence is part of the performance. Include pauses in the target duration; rewrite if the script does not fit. Never cut a final syllable or excessively accelerate the voice to hit a timestamp.

Keep `spoken_text` clean. Store `delivery`, `emotion`, `emphasis` and `pause_after_ms` separately. Use SSML only if the actual provider supports it; verify syntax from that provider's documentation. Otherwise segment audio or use edit-timeline gaps. Never send bracketed stage directions as literal spoken text accidentally.

Generate or record final speech before locking captions and shot boundaries. A rough word count is only a draft estimate. Listen to the actual voice, record whether inspection happened and correct only the affected segment when continuity permits.

## Lip sync and acoustic continuity
For visible diegetic speech, align supported phoneme/viseme timing to final audio. At close range, a looped mouth is not adequate lip sync. Preserve mouth shape and identity between shots; inspect plosives and sentence endings. When the tool cannot deliver reliable lip sync, choose a genuine narrator-led visual setup or clearly label the limitation.

Use one acoustic space, consistent distance and level. Avoid changing voice identity or room sound between segment generations. Blend edits without destroying breaths. Never claim 'human-like', emotionally perfect or fully reviewed audio without actual supporting inspection.
