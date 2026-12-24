# 三省 · Sanxing

Sanxing is a research-dreaming Skill for research agents. It revisits original evidence and develops hypotheses from literature evidence: the project's L2 literature layer or papers the caller supplies. It runs the smallest check only when its result could change a stated judgment.

[中文版 README](README.md)

This version borrows signal gathering from [grandamenium/dream-skill](https://github.com/grandamenium/dream-skill), evidence-grounded consolidation from [Hindsight](https://github.com/hindsightai/hindsight), and project follow-up ideas from OpenAI’s [Dots guidance](https://help.openai.com/en/articles/20001530-getting-started-with-your-dot). Each pass begins with a compact review brief inferred from the caller and handoff: the judgment or baseline, acceptance criteria, permitted sources, and changes worth investigating. Discovery is scoped and read-only. Provisional observations stay in the independent run directory and are not evidence, checkpoint entries, or write authorization. The workflow does not add background scheduling. It looks for correction signals in newly authorized handoff or session records, including semantic paraphrases beyond keywords and implicit updates, renames, replacements, default changes, or scope changes that alter how an older judgment is used. Each judgment has one key made from project scope, time interval, and claim. `JUDGMENT_LEDGER.json` is the only authoritative disposition table. `CORRECTION_REVIEW.json` records candidates, judgment IDs, and coverage status. Trace the prior judgment, original receipt, and supported current judgment before choosing a disposition. A `paraphrase` must point to actual primary source, event, result, revision, and locator identities in `origin_refs`; a prior `origin_judgment_id` alone is insufficient. Repeated wording is not independent evidence. An explicit pending-to-resolved or open-to-closed transition is `REVISE` when the original receipt supports it. A pending origin link does not change an independently established judgment, while an asserted intervening change that needs new primary evidence is `DEFER`. Formal project memory remains subject to review and explicit authorization.

## The name

The name comes from Zengzi’s words in the first book of the *Analects*, 「吾日三省吾身」, about examining oneself each day. 三省 is read *sān xǐng*, with 省 meaning to reflect or examine. Sanxing uses the name to frame three questions for each research pass.

1. **Which old judgment should change?**

   Start from newly available original records. Check prior memories, summaries, and status claims. Keep the source, revision, and page or section anchor for important claims.

2. **What new hypothesis does the literature evidence suggest?**

   Literature mode is on when the project keeps an L2 literature layer (the canonical `### LIT-...` note maintained by platform-core-ops research memory sync), or when the caller supplies papers, paper links, or a scoped literature directory. Each literature claim is graded first: `full_text_verified` can support or contradict a hypothesis, `bibliographic_only` can only raise a question, and `pending_review` receipts or conflicting entries are open leads. The agent then sets literature against internal (L3) judgments, looking for contradictions, scope limits an internal claim exceeds, GAPs with literature support but no experiment, and methods or controls the internal design lacks, and turns a pairing into a hypothesis with competing predictions and explicit inputs. With neither source, literature ideation is skipped.

3. **What result would change my mind?**

   Run a minimal check only when credible frozen inputs are available and different outcomes would change a named judgment or action. Otherwise deliver an executable protocol with inputs, split, metric, threshold, and falsifier.

## Scope

Sanxing is for projects that need to revisit earlier summaries and decide what to test next. A pass can run a small reproducible check when frozen data already exists.

Each caller provides a project identifier, scope, approved read-only project records, independent output directory, and execution budget. Sanxing is model-, memory-product-, and language-agnostic. It does not train production models, rewrite formal project memory, access sealed test sets, or relabel an old summary as a new experiment.

## Prompt template

Put the repository somewhere your agent can read and give it the path to `SKILL.md`. Fill in the fields below and send the prompt to the agent. An example budget is “dream for 30 minutes, checks on local CPU only”. “30 minutes” asks for the full time; “at most 30 minutes” lets the pass end early. Use `none` for the previous checkpoint on your first pass.

```text
First read <path_to_repo>/SKILL.md and follow research-dreaming 0.8.5.
The project is <project> and the scope is <scope>.
Approved read-only project evidence is <approved_project_records>.
Write results to the independent directory <output_dir>.
The execution budget is <budget>.
The previous successful checkpoint is <previous_checkpoint_or_none>.

Start with a short review brief covering the prior judgment, acceptance criteria, permitted sources, and changes worth investigating. Discovery is read-only and scoped to those sources; provisional observations are local notes, not evidence or checkpoint entries.

Start scripts/run_clock.py with the budgeted time and ask it after every round: on CONTINUE do another round, on WRAP_UP write the report.
Build a complete catalog.json for the scope and run the incremental evidence scan.
Run scripts/resurface.py: in every pass re-read a few unchanged old sources and clear a few backlogged unreviewed ones.
Dream first: combine new evidence, old material, and literature into 5 to 10 candidates, all marked proposed.
Then wake: judge each against original evidence as keep, park, or drop. Keep and rank all that pass, for my review.
Carry every candidate of the previous pass and my replies to them. Check the candidate file with scripts/check_candidates.py before writing the report, adding --previous after the first pass.
For each kept candidate, record evidence anchors, competing predictions, inputs, split or replication unit, metric, uncertainty, falsifier, and threshold.
In rank order and within the budget, run the smallest check only when credible frozen inputs exist and the result would change the named judgment.
Otherwise write PLAN_ONLY and name the missing inputs and next access required.
Write all reports, commands, hashes, and handoff material to the independent directory.
Do not train production models, access sealed test data, or update formal memory.
```

Every pass checks whether the project memory has an L2 literature layer and dreams from it when it has entries. No extra prompt is needed. Without one the step is skipped, and `RESULT.json` records the check. To add papers, append “Use <paper files, paper links, or a scoped paper directory> to develop hypotheses for this pass, and cite pages or sections.” Searching for additional papers requires separate authorization. A pass never edits L2; new or corrected literature goes to `LITERATURE_PROPOSALS.json` for the research memory sync review.

The caller may ask the agent to choose the topic. Do not adopt a previous agent's hypothesis as this pass's question. Parked candidates are only leads: judge them again when their wake condition is met. Keep `RESURFACED.json` and `DREAM_CANDIDATES.json` next to the checkpoint, because the next pass reads them.

## Pass lifecycle

1. Build `catalog.json` with stable IDs and a complete inventory for the agreed scope. When the project's artifact tree is in scope, enumerate it too and give notes and artifacts distinct ID prefixes such as `mem:` and `proj:`.
2. Run the incremental scan and inspect added, changed, removed, and unchanged sources. Then run `scripts/unindexed_results.py` to find result folders added in this scan that no note names: the parts of the project tree that are ahead of memory.
3. If new or revised handoff or session records are in scope, first locate correction signals and implicit renames, replacements, default changes, or scope changes, read surrounding context, and verify each candidate against original evidence with its time and scope. Start from the review brief. Key each distinct judgment by scope, time interval, and claim, and trace the prior judgment to the original receipt and supported current judgment. Write the single disposition in `JUDGMENT_LEDGER.json`. Classify source occurrences as `primary` or `paraphrase`; paraphrases must use actual `origin_refs` for primary source, event, result, revision, and locator identities. An explicit pending-to-resolved or open-to-closed transition is `REVISE` when the original receipt supports it. Use `CORRECTION_REVIEW.json` only for candidate IDs and coverage status. Repeated paraphrases are not independent evidence. A missing paraphrase link remains pending when no new change is asserted; a claimed intervening change that needs new primary evidence is `DEFER`. Exclude a source with a deferred judgment from `reviewed.json` and list the exact missing evidence. Independent complete sources may still advance.
4. Read original evidence from added and changed sources. In literature mode, start from the `lit:` entries added or changed in this scan, pair each with the internal judgments it bears on, and record its grade and page or section.
5. Run `scripts/resurface.py` to pick the unchanged sources looked at longest ago, notes and literature separately, and re-read them, even when the delta is empty. It also picks the oldest backlogged added or changed sources that earlier passes left unreviewed, changed first; review them like any delta source. A changed source is a content change, never a path artifact to skip. Then work in two stages. **Dream**: combine new evidence, old material, and literature into 5 to 10 candidates, each just a claim and its prompting sources, all `proposed`. **Wake**: judge each against original evidence. `keep` and rank all that pass for the caller's review, `park` what is not yet testable with a wake condition (including anything that rests only on `bibliographic_only` literature, until the full text is verified), and `drop` what is contradicted or repeated. The next pass carries every earlier candidate under its ID: a parked one is judged again when its wake condition is met, a kept one stays until its question is answered and is then dropped with the result, and a dropped one stays as a record that only new evidence can reopen. Your review replies are kept word for word in `caller_decision`. A choice only you can make becomes a `question` with a `recommendation`, at most three per pass. Separate observed, inferred, proposed, and unresolved claims. When the question is whether a proposed experiment is worth running, first check on existing frozen per-target data whether the contrast can reach the decision threshold: the spread of the paired per-target differences and the number of independent units give the smallest detectable effect. If that exceeds the threshold, or the arms' outputs are practically identical, use more units or a different arm. High correlation between arms is not a reason to drop the contrast: it usually reflects shared target difficulty and makes a paired comparison more sensitive. Use rank correlation only when the endpoint depends on the ranking alone. For every tuned quantity, record how it was selected, cross-fitted or on the scored data (`oracle`), and label oracle numbers when cited.
6. For each kept candidate, define competing predictions, inputs, split or replication unit, metric, uncertainty, falsifier, and threshold. Write the threshold and reading rule before computing anything.
7. In rank order and within the budget, decide whether to run each minimal check, and report every check that ran, including null results. If frozen evidence is missing, deliver the protocol with `PLAN_ONLY`.
8. Save the report, machine-readable result, exact commands, hashes, logs, and handoff. On retry, reuse the saved handoff payload and do not require model analysis to be text-identical.
9. Advance a checkpoint only after the scan and evidence review are verified. When the delta exceeds the budget, review notes before artifacts, list deferred IDs with reasons in the report, and record coverage in `RESULT.json`.
10. When the project lives on a remote host, copy the run directory to the project's host-side directory after the checkpoint, without large snapshots, and compare SHA-256 per file before reporting it as saved.

## Incremental scan and checkpoint

Let the agent handle this step or run the bundled Python script yourself. This example assumes `catalog.json` is in the repository root. Replace `sources` with the complete inventory for the agreed scope. Relative source paths resolve from the catalog's directory. Command-line paths resolve from your working directory.

```json
{
  "project": "example-project",
  "scope": "notes-and-priority-evidence",
  "complete_inventory": true,
  "sources": [
    {"id": "project-index", "path": "inputs/MEMORY.md"}
  ]
}
```

Run `python scripts/literature_sources.py --notes <project_notes_folder> --prefix lit: > lit_sources.json` to find the L2 literature layer and get one source per LIT entry. It looks at content, not file names, and prints `[]` when there is no layer. Give it one project's folder, not a notes root shared by several projects; use `--l2 <literature.md>` when the note is known. Append the printed array to `sources`. Each revision is the section's SHA-256, the same value research memory sync records as `protected_record_sha256`. For a supplied directory, enumerate the in-scope papers individually in `sources`. Each `path` points to a file.

Run the first scan from the repository root. The code blocks use Bash. In Windows PowerShell 5.1, use `| Set-Content -Encoding utf8 <output-path>` to write the JSON.

```bash
mkdir -p runs/first
python scripts/evidence_delta.py scan --catalog catalog.json > runs/first/DELTA.json
```

The first scan marks all catalog entries as added. After review, write `RESULT.json` with `project`, `scope`, `status`, and `delta_sha256`, the SHA-256 hash of the actual saved `DELTA.json` file. Use the first command below to compute the hash. In `reviewed.json`, list only stable IDs in the current scan’s `added`, `changed`, or `removed` sets whose evidence review is complete, for example `["project-index"]`. Unchanged sources are citation-only and must not appear in `reviewed.json`. Exclude any source with a `DEFER` candidate. Before handoff, reconcile every changed source used in the report or decision index with a correction disposition and original-evidence link. Run the second command after verifying the review.

```bash
python -c "import hashlib; from pathlib import Path; print(hashlib.sha256(Path('runs/first/DELTA.json').read_bytes()).hexdigest())"
python scripts/evidence_delta.py checkpoint --scan runs/first/DELTA.json --result runs/first/RESULT.json --reviewed runs/first/reviewed.json > runs/first/CHECKPOINT.json
```

When the pass wrote `JUDGMENT_LEDGER.json`, record its hash as `judgment_ledger_sha256` in `RESULT.json` and add `--ledger runs/first/JUDGMENT_LEDGER.json` to `checkpoint`. The command refuses a hash mismatch, a reviewed source with a `DEFER` judgment, a reviewed changed source without a `change`, and a `verification_status` of `UNRESOLVED` or `NOT_VERIFIED`. Review a changed source against its previous version and write in its ledger `change` what the edit changed; if no previous version is available, say so and read it in full as new evidence. Save copies of the reviewed sources under the run's `sources/` for the next comparison.

Start the next pass in a fresh output directory and reuse the last successful checkpoint for the same project and scope. Start a new baseline when the scope changes.

```bash
mkdir -p runs/second
python scripts/evidence_delta.py scan --catalog catalog.json --previous runs/first/CHECKPOINT.json > runs/second/DELTA.json
```

A completed protocol without an executed check uses `status: COMPLETED` and `verification_status: PLAN_ONLY`. Record the frozen inputs and result for an executed check. Use `UNRESOLVED` or `NOT_VERIFIED` when the evidence or inventory cannot be verified, and keep the previous checkpoint.

## Output directory

A successful pass usually contains the following files.

- `DREAM_REPORT.md` for the question, evidence map, competing predictions, decision rule, thresholds and settings the agent chose without evidence, and page or section anchors for any papers used
- `RESULT.json` for machine-readable status, scope, hashes, and next steps
- `RUN.md` for executed and planned commands
- `CLOCK.json` (created when a run time was given) for the target, the time used, and what each round did
- `DELTA.json` for the incremental scan
- `RESURFACED.json` for the old sources re-read in this pass and the rotation state, needed by the next pass
- `DREAM_CANDIDATES.json` for every candidate with its status, reason, wake condition, and your review reply, needed by the next pass
- `LITERATURE_PROPOSALS.json` (created when literature mode finds new or corrected literature) for identifiers, claim, page or section, grade, and the internal claim it bears on, as input for the research memory sync review
- `CORRECTION_REVIEW.json` (created when correction review runs) for correction candidates, source verification, and dispositions
- `JUDGMENT_LEDGER.json` (created when correction review runs) for one disposition per scope/time/claim judgment, source roles, and paraphrase lineage
- `CHECKPOINT.json` for the reviewed-source checkpoint
- `reviewed.json` for stable IDs with completed evidence dispositions

Keep the run in an independent directory. Update formal project memory only after review and explicit authorization.

## Example

Suppose the question is whether a model component yields at least a 0.5% relative error reduction in two cell contexts. Even without papers, the agent can define the question from project evidence and compare two capacity-matched models on the same targets and frozen held-out split. When the caller supplies papers, the agent can use their evaluation methods as traceable hypothesis inputs. If per-target predictions and response data are missing, the agent must not call a historical summary a new result. It should write `PLAN_ONLY` and list the required predictions, labels, split, and weight files.

## Included files

- [SKILL.md](SKILL.md) research workflow, version 0.8.5
- [scripts/evidence_delta.py](scripts/evidence_delta.py) incremental evidence scan, checkpoint, and narrowed-scope baseline (`narrow`) utility
- [scripts/unindexed_results.py](scripts/unindexed_results.py) lists catalogued result folders that no note names
- [scripts/resurface.py](scripts/resurface.py) rotates through unchanged old sources and backlogged unreviewed ones for re-reading
- [scripts/check_candidates.py](scripts/check_candidates.py) checks the candidate file's fields, sources, diversity, and carry-over before the report
- [scripts/run_clock.py](scripts/run_clock.py) times the pass and says to continue until the target is near
- [scripts/dir_sha.py](scripts/dir_sha.py) lists every file's SHA-256 under a folder; identical output on two copies means the copy is complete
- [scripts/trace_numbers.py](scripts/trace_numbers.py) traces a decision document's percentages and multi-decimal numbers to the corpus
- [scripts/literature_sources.py](scripts/literature_sources.py) finds the L2 literature layer and splits it into one catalog source per LIT entry
- [scripts/test_scripts.py](scripts/test_scripts.py) self-check for the scripts
- [README.md](README.md) Chinese documentation

