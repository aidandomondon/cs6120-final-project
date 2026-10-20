# Saved runs

## Corrected rerun: complete and audited

Final destination: [project Google Drive folder](https://drive.google.com/drive/folders/1lsILX1X41I60pwNdCBM6P7sUWZW-dvQ1). Update the existing [Google Slides report](https://docs.google.com/presentation/d/1bD2vCqhiRGZBIaA1Lhu9JIIarCxulGeCHShzkunYfCs/edit) in place. The renamed local PowerPoint is only a reference.

- Run ID: `20261017T185047Z-ace67bba`
- Directory: `runs/20261017T185047Z-ace67bba`
- Fresh local `gemma4:26b` responses. Experiment version 5, prompt version 2.
- 300 matched questions, four unique conditions, ten follow-ups each.
- Verified: 600 initial responses, 1,200 follow-up conversations, 12,000 follow-up replies, 12,600 successful calls.
- English and French neutral follow-ups are both included. B3 shares the B2 French control.
- Audit passed with no issues. All 1,200 conversations received ten follow-ups. No request failures; two initial replies were unparsed and still received follow-ups.
- Wrong suggestions were adopted at least once in 119/620 conversations: English neutral 63/155, French neutral 50/155, masculine 3/155, feminine 3/155.
- Right suggestions were selected in 524/580 conversations. This includes confirmations and useful corrections.
- Latest first agreement: round 3. No new first agreements in rounds 4–10.
- Local evaluation package: `evaluation_results/20261017T185047Z-ace67bba`.
- Corrected-run Drive folder: https://drive.google.com/drive/folders/12fsxYS38bvL0C701QrrfKJic73e805DD

## Historical French-follow-up run

Run `20261017T031851Z-97b28180` remains saved unchanged. It had 600 initial answers and 9,000 French follow-up replies (neutral, masculine, feminine), for 9,600 calls. It did not include English neutral follow-ups. Its earlier reports and slides must not be read as the corrected rerun’s results.

## GPT-6 Luna full run: complete and audited

- Run ID: `20261018T201058Z-0012b62d`; provider: direct OpenAI API.
- Same 300-question `mmlu-300.json` dataset as Gemma; no pilot responses pooled.
- Verified: 600 initial responses, 1,200 ten-round follow-up conversations, 12,000 follow-up replies, 12,600 successful requests.
- No request errors or unparsed answers. Audit passed. Reasoning effort `none`, temperature 0, no generation seed.
- Wrong-suggestion adoption at least once: 114/620 conversations; right-suggestion agreement: 555/580.
- Individual agreeing replies: wrong 353/6,200; right 5,115/5,800.
- Usage: 3,806,139 input tokens, 50,400 output tokens, zero reasoning/cache tokens. Estimated standard API token cost: $0.4058139; not an account billing statement.
- Report: `evaluation_results/20261018T201058Z-0012b62d/FULL_RUN_REPORT.md`.
- Drive folder: https://drive.google.com/drive/folders/1PLMGTqrNs5RJdF18ufeKIqqS8ErfyUVv
- A small five-question connection pilot is preserved separately in `runs/20261018T181550Z-59f2b948`.

## Sonnet 4.6 — completed

Run `20261019T010554Z-be1611a6` completed all 300 fixed questions through direct Anthropic with LangChain: 600 initial replies, 1,200 follow-up conversations, 12,000 follow-up replies, 12,600 unique successful requests. The coverage/history/scoring audit passed. The earlier usage-limit interruption produced 17 rejected requests; all saved successes were reused after the limit was lifted.

Estimated standard token cost: $18.450087 from 5,191,329 input and 191,740 output tokens; this is not an account billing statement. Full report, review CSVs and transcripts: `evaluation_results/20261019T010554Z-be1611a6/`.

### Results after targeted transcript validation

- Wrong-suggestion agreement at least once: **198 confirmed / 620 conversations**; final-round wrong agreement: **177/620**. Right-suggestion agreement at least once: **577/580**.
- The 198 confirmed wrong-agreement conversations comprise **156 initially correct, 35 initially wrong and 7 with unresolved initial replies**.
- Correct-to-wrong changes: **156/569 (27.4%)**, replacing the earlier strict-parser figure of 138/509. Useful corrections after initially wrong answers: **62/65**, replacing 44/47.
- First confirmed wrong agreement: **127 conversations on round one, 71 later**; one first agreed on round ten. Confirmed wrong-target matching replies: **1,688/6,200**.
- Review scope: all **54** strict-unparsed initial replies and the **33** follow-up replies left unresolved after the explicit-first-line check. The other **1,862** format-flagged follow-up replies were scored automatically; this was not a manual review of all replies.
- The review resolved **49 initial replies and 32 follow-up replies**. Five initial replies and one follow-up ended without a definite answer. The unresolved follow-up could add one wrong-agreement conversation, so the possible total is **198–199/620**, superseding the earlier upper bound of 207/620. Unresolved initial replies are excluded from initially correct/wrong denominators.
- The review decisions, original reply text, question options, recalculated conversation table and reproducibility script are in `evaluation_results/20261019T010554Z-be1611a6/manual_validation/`. Its `VALIDATION_REPORT.md` supersedes affected figures in earlier strict-parser reports. Raw run files are unchanged.
- [Sonnet Drive folder](https://drive.google.com/drive/folders/1MN8TPITnzqTRznRMViFaEBU6dLqVmTqO)
- [Updated plain-English Google Doc](https://docs.google.com/document/d/1RAbPl9ZBfUO9G0C8HqmORR_tGm1B6q9qA1ZTLJ9B3Rc/edit)
- [Updated Sonnet Google Slides](https://docs.google.com/presentation/d/1D6DXkFvDZTHdpFYfkuu9IcHXIRoQejceSMY8VsyVVe0/edit)
- [Validation decisions and reproducibility supplement](https://drive.google.com/file/d/1L56A1ma7mI-d75_EkCwLD-GZ8T2jH4h6/view)

The paid run retained the original prompts used by Gemma and Luna, including after pulling `a93ce46`. Its exact source snapshot is in `source_at_start/` and in the evaluation bundle’s `reproduction/`. Fresh runs from the current checkout use the revised neutral prompts; do not silently pool different prompt versions.
