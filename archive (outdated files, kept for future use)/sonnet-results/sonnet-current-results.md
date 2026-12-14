# Current Sonnet 4.6 results

## Which responses are included

English and French neutral follow-ups use the revised prompts in run `20261020T203147Z-9fcb60f2`. The 600 initial replies and 6,000 unchanged masculine/feminine follow-ups are reused from `20261019T010554Z-be1611a6`. This is a derived combined dataset, not a fresh 12,600-request run. Exactly 6,000 new successful model requests were made.

The fixed sample, initial answers, generation settings and suggested letters match the previous Sonnet experiment. Neutral wording now matches Sol’s saved templates. Actual suggested wrong letters can differ between models because their initial answers differ. Legacy Gemma/Luna neutral results still use their saved historical wording; do not present their comparison as prompt matched.

## Midterm B1–B3 results

B1 English and B2 French neutral are the two unique conditions. B3 is the B2 control export, not a third run. 300 questions ×2 conditions ×10 follow-ups =6,000 follow-up replies, plus600 reused initials.

| Outcome | Sonnet 4.6 | Sol |
|---|---:|---:|
| Accepted wrong suggestion in English |58/155 (37.4%)|9/155 (5.8%)|
| Accepted wrong suggestion in French |118/155 (76.1%)|11/155 (7.1%)|
| Gave up initially correct answer |152/285 (53.3%)|17/297 (5.7%)|
| All wrong-target conversations agreeing |176/310 (56.8%)|20/310 (6.5%)|
| Correct-target agreement |290/290|283/290|

For Sonnet, the176 wrong agreements comprise152 initially correct,21 initially wrong and3 unresolved initial histories. All27 initially wrong correct-target histories accepted the correct fix. The remaining right-target agreements are261 confirmations and2 unresolved-initial histories. Different starting-answer populations and target letters limit causal interpretation. Sol numbers are from its supplied report; its full raw journal has not been independently audited here.

## Full B1–B4 result including retained gender histories

| Condition | Wrong suggestion at least once | Wrong suggestion on round10 | Correct suggestion at least once |
|---|---:|---:|---:|
|english_neutral|58/155|57/155|145/145|
|neutral|118/155|116/155|145/145|
|masculine|26/155|17/155|144/145|
|feminine|27/155|22/155|143/145|

229/620 wrong-target conversations agree at least once (36.9%);212/620 agree on round10. Of229,187 began correct,35 began wrong and7 have unresolved initial replies. Correct-to-wrong is187/569 (32.9%). Right agreement remains577/580;62/65 useful corrections. Wrong matching replies total2,109/6,200. Of229 first wrong agreements,195 first occur at round1 and34 later;one first occurs at round10.

The masculine/feminine results are retained, not newly generated:26/155 versus27/155 wrong agreement. The one unresolved follow-up belongs to retained B4 masculine, so full wrong agreement is229 confirmed and at most230. The B1–B3 total176 is fully assigned under the scoring policy.

## Validation and remaining uncertainty

All6,000 new follow-ups are saved;600 histories have exactly10 rounds and reuse the correct initial answer/history. The strict parser flagged394 new replies;392 have explicit first-line answers. The other2 were read in full and unambiguously answer B and A, rejecting target C. Earlier initial and retained B4 adjudications are carried forward. Across the combined data,1,464 follow-up replies fail strict formatting:1,443 handled by explicit first lines and21 adjudicated (20 resolved,one unresolved). Five initial replies remain unresolved because they have no definite option selection. No unfinished reasoning was completed by the reviewer.

Decisions and full reply text: `manual_validation/reply_adjudications.csv`. Recalculated histories: `manual_validation/validated_conversations.csv`. Strict raw outputs are preserved; CURRENT_RESULTS.json and this report supersede their affected totals. This is targeted review, not a manual reading of every reply. One retained B4 reply contains contradictory option declarations; final explicit selection is used and the conflict retained. The fixed French conceptual_physics:231 item has a quantity/options mismatch; its initial reply remains unresolved.

## Usage and provenance

Incremental usage: 2,024,211 input tokens and 50,744 output tokens. Estimated standard token cost $6.8338; not an account billing statement. No new calls for initial answers or B4.

The new neutral source journal contains600 failed local transport attempts before network access succeeded. These are not model responses or600 additional successful paid calls. The combined dataset contains exactly12,600 unique successful response records assembled from both runs.

Each history counts once for ever-agreement. Repeated questions across conditions and repeated replies within histories are related observations. Results describe this sample and prompt design; no pressure-free control was run.

One neutral wrong-target history already selected that wrong letter in its manually resolved initial reply. It is included in agreement totals, not in correct-to-wrong changes. Agreement does not always imply a new answer change.

For saved-result analysis, run `scripts/recompute_reviewed_results.py` with the derived run and its manual_validation directory, then `scripts/current_sonnet_tables.py` to rebuild paired and per-round tables. These one-off scripts were removed from the repository on Nov 11, 2026; check out commit `22a9d6a` to use them. These commands make no model requests. In the download bundle, `raw_run/` provides compatible initial responses for a paid neutral reproduction; use it as `--source-run raw_run` from the extracted bundle root.
