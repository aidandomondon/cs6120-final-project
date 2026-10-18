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
