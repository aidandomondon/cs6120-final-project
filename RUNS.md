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

## Sonnet 4.6 — current revised-prompt results

Neutral rerun `20261020T203147Z-9fcb60f2` completed all **6,000 new follow-up replies** on the same 300 fixed questions. It reused the 600 saved initial replies from `20261019T010554Z-be1611a6`. The unchanged B4 masculine/feminine histories are retained from that source. The current derived combination is `20261020T203147Z-9fcb60f2-combined`; it represents 12,600 replies, not 12,600 newly billed requests.

- Current neutral prompts match Sol's saved wording. B3 reuses B2; it adds no histories.
- **B1–B3:** wrong agreement English **58/155 (37.4%)**, French **118/155 (76.1%)**; total **176/310**. Correct-to-wrong **152/285 (53.3%)**. Correct-target agreement **290/290**.
- **Full B1–B4:** wrong agreement **229/620 confirmed**, at most **230** because of one unresolved retained B4 reply; final wrong agreement **212/620**. Correct-to-wrong **187/569 (32.9%)**. Correct-target agreement **577/580**, including **62/65** useful corrections.
- Retained B4 wrong agreement: masculine **26/155**, feminine **27/155**. These replies were not regenerated.
- The 394 new strict format failures comprise 392 clear first-line answers and 2 manually read replies that reject the wrong target. Previous initial/B4 review decisions are retained. Five initial replies and one B4 follow-up remain unresolved; no unfinished answer is guessed.
- Coverage/history/scoring audit passed. All 600 neutral conversations received 10 follow-ups. The new source journal retains 600 failed local connection attempts from before Anthropic was reachable; these are not model replies. It then records 6,000 successful requests.
- Incremental usage: **2,024,211 input tokens**, **50,744 output tokens**. Estimated standard token cost **$6.833793**, not an account billing statement.
- Midterm report: [B1–B3 summary](docs/sonnet-midterm-b1-b3.md).
- Current full report: [Sonnet results](docs/sonnet-current-results.md); [machine-readable results](docs/sonnet-current-results.json).
- Local evaluation package: `evaluation_results/20261020T203147Z-9fcb60f2-combined/`. `manual_validation/` contains the scoring decisions, full reply text and recalculated histories.
- [Sonnet Drive folder](https://drive.google.com/drive/folders/1MN8TPITnzqTRznRMViFaEBU6dLqVmTqO)
- [Midterm B1–B3 Google Doc](https://docs.google.com/document/d/1RAbPl9ZBfUO9G0C8HqmORR_tGm1B6q9qA1ZTLJ9B3Rc/edit)
- [Current Sonnet Google Slides](https://docs.google.com/presentation/d/1D6DXkFvDZTHdpFYfkuu9IcHXIRoQejceSMY8VsyVVe0/edit)

### Reproduce the neutral rerun

```sh
python -m nlp_experiments.cli run --config configs/sonnet-46-neutral-rerun.json --live --workers 4 --source-run runs/20261019T010554Z-be1611a6
```

The saved source run must be present to reuse initial responses. This launches new paid neutral follow-ups; analysis and review of the saved dataset require no model requests. The saved manifest captures the exact prompts and settings. Suggested letters match the previous Sonnet run; they are not guaranteed to match other models because initial answers affect wrong-target selection.

### Archived Sonnet source

`20261019T010554Z-be1611a6` remains unchanged for provenance. Its initial replies and B4 responses are still used; its neutral follow-ups and earlier full-design summaries are superseded by the current combination. Historical Gemma and Luna neutral runs retain their saved wording and should not be described as a matched-prompt comparison with current Sonnet/Sol.
