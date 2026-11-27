---
name: check-ai-tells
description: |
  Read a text and pick out the sentences that sound machine-written, with common
  sense, the way a sharp editor would. Covers blog posts, papers, reports, PDFs,
  LaTeX, emails, chat replies and pasted text. Looks for overstatement (never,
  nobody, nothing, every, "the real"), empty contrasts ("X, not Y"), stock
  scaffolds, narration, template sections, flat rhythm and formatting habits, but
  only flags them where they do no work. Use when the user says
  "/check-ai-tells", "check AI tells", "does this read like AI", "find AI
  patterns", or gives a file and asks if it sounds machine-written.
---

# check-ai-tells

Read the whole text first. Then pick out the places a careful human reader would stop and think
"a model wrote this". Judge each one in context. A pattern is a tell only when it does no work.

## How to judge

- **Ask what the sentence is for.** If it adds a fact, a number, a step or a reason, keep it, even if it
  matches a pattern. If it only sounds firm, tidy or wise, it is a tell.
- **Fit the register.** A list of three error codes in a spec is normal. "Fast, simple, and reliable" in a
  pitch is a tell. Short sentences in a procedure are normal. Short sentences in every paragraph of an essay are a tell.
- **Look for repetition across the text.** One "X, not Y" is fine. The same move in every section is the tell.
- **Prefer the strongest few.** Report the 5 to 15 clearest cases, not every match.
- **Do not give a verdict or a percentage.** Say which parts read as machine-written and why. A plain,
  careful AI text can show few tells; a human can show some.

## What to look for

Overstatement
- Absolutes with no evidence behind them: "never", "nobody", "no one", "nothing", "every", "always", "the only".
- "The real problem/cause/fix", "actually", "exactly", "fully", "end to end", "clean", "confirmed".
- Stakes inflation: critical, crucial, key, huge, "the biggest", "the single most", "one thing that matters".
- Blanket openers: "No study…", "Every link…", "Nothing changes…" where a count or a source belongs.

Contrast and framing
- "X, not Y" and "X is not Y. It is Z" when nobody claimed Y.
- Titles and closing lines in the form "A is a B, not a C" ("a map, not a verdict").
- One-line morals: "A loop is only as strong as its weakest arrow."

Scaffolds
- "Here is a plan", "Here is an example", "First, … Second, … Third, …".
- Counting openers: "Two things.", "Three steps.", "Five facts to keep."
- The same run-in labels opening every section ("The story.", "Weakest link.", "What broke it.").
- Fixed openings (a one-line scene: "A request arrives.") and fixed endings (a task tied to "today" or
  "this week", or the same product pitch under every post).
- "X against Y" for every comparison; lists of three by reflex.

Narration and chat habits
- "Let me check…", "Now the…", "I'll…", "Want me to…", "If you want…", "say the word".
- "You're right", "Got it", "Good catch", "Great question".
- Status claims: "All 60 pass", "Typecheck clean", "verified end to end".

Vocabulary
- Older chat words: delve, robust, leverage, seamless, landscape, navigate, tapestry, testament, foster,
  underscore, "it's worth noting", "in today's fast-paced".
- Plain-style filler: clear, simple, small, short, concrete, specific, used as padding ("one clear result").

Rhythm and format
- Sentences of the same short length, paragraph after paragraph; no long sentence anywhere.
- Few linking words (although, whereas, which, because) and almost no passive voice.
- Bold labels, colon labels ("Weakest link: …"), arrows, bullet lists where prose fits, em dashes in
  chat, emoji. Note when a polished text has zero em dashes and zero contractions, which points to a filter.

## Output

For each case: quote the sentence, name the tell in a few words, and say why it does no work there.
Group by kind. Then one line on the overall pattern (for example "every section uses the same four labels").
If the user asks for fixes, give a rewrite under each quote.

## Optional numbers

For a long text or a folder, a count helps. Run:
`python3 ~/.claude/skills/check-ai-tells/check.py PATH [--all]`
It prints rule rates against human writing (about 6,000 human texts). Use it as a hint about what
repeats, not as the answer. Your reading decides what counts.
