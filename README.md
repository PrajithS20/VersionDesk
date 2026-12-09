# VersionDesk

VersionDesk is a support assistant for Blender 4.2 and 4.5. The current terminal demo covers a small set of Denoise Node questions using the versioned manuals.

## Roadmap

- [x] Initialize the Git repository and document the project.
- [x] Build a local Python search over a few versioned manual sections.
- [x] Add answers with citations, version clarification, and a fallback for unsupported questions.
- [x] Create 50 labeled questions and reserve a held-out test set.
- [ ] Compare keyword, vector, and hybrid search. Document Hit@5, unsupported answers, and failure examples.
- [ ] Serve the assistant with FastAPI and a simple web interface.
- [ ] Package it with Docker and deploy a public demo without login.

## Run the keyword search

From the project folder, run these commands with Python 3.10 or later. The search uses Python's standard library and runs offline.

```powershell
python search.py --version 4.2 "HDR"
python search.py --version 4.5 "HDR"
python search.py --version 4.5 "accurate prefilter"
python search.py --version 4.5 "teleportation"
```

The first two commands find HDR under Properties in 4.2 and Inputs in 4.5. The third finds the Prefilter settings. The fourth has no keyword matches.

[data/sections.json](data/sections.json) contains four hand-written summaries of Blender's Denoise Node documentation. Each record stores a version, section title, searchable text, and source URL. The URL fragment (such as `#inputs`) points to a heading on the manual page.

[search.py](search.py) filters by version, converts the query and each eligible section to sets of lowercase words, then scores a section by the number of shared words. It displays up to five matches in descending score order. The score measures word overlap. A passage can score well and still fail to support an answer.

## Try the assistant

```powershell
python assistant.py "Which input takes HDR on the Denoise node?"
python assistant.py --version 4.5 "Which input takes HDR on the Denoise node?"
python assistant.py "What does HDR do?"
python assistant.py "How many milliseconds will this denoiser take on my computer?"
```

The first command asks which version applies. Rerun the question with `--version 4.5` to get the answer and its citation. The third command can answer with links from both versions because HDR's purpose agrees across the manuals. The last command says it couldn't find an answer.

[assistant.py](assistant.py) recognizes supported question patterns and uses the keyword search to retrieve candidate sections for each applicable version. It only returns a rule's answer when its corresponding section appears in the results. Citation URLs come from the retrieved records. With no specified version, differing answers or evidence from only one version prompt clarification. The responses are hand-written rules for the current corpus and run offline without a language model. Rewordings outside the rules may lead to abstention.

### Development check

```powershell
python evaluate_development.py
```

The rules were tuned on this development set. The final development run matched the expected action and exact citation set for 30/30 cases (20 cited answers and 10 abstentions). It gave 0 unsupported answers on the 10 abstention cases. The script checks actions and links. Review the facts in the answer text separately.

An early rule answered “Why does Blender close when I connect the Albedo pass on my computer?” with an explanation of what Albedo does. That section supports the purpose of the input but cannot diagnose a crash. Narrowing the purpose rule made the assistant abstain on this case. The development set has no clarification cases, so the version behavior is exercised separately with the terminal examples above.

## Evaluation dataset

- [Development](evaluation/development.json) contains 30 cases for building and tuning.
- [Held out](evaluation/held_out.json) contains 20 cases for final scoring. Keep this file out of tuning and use development cases when debugging.

To label a question, start with the manual evidence and write the request in a user's words. Set `version` to the release the user supplies, or `null` when they leave it out. Then choose the expected response:

| Action | When to use it | Expected sources |
| --- | --- | --- |
| `answer` | The indexed sections support an answer. | Exact section links for the requested version, or links from both versions when the user omits the version and the answer agrees. |
| `clarify_version` | The user omits the version and the documented answer changes by release. | Empty. The next response is a question. |
| `abstain` | The indexed sections cannot support the requested claim. | Empty. |

Use `expectation` to state the core fact or why the app should ask or abstain. Assign versions of the same question and paraphrases about the same fact to the same `group`. Split by group rather than by individual question. For example, the HDR questions stay together in the held-out file so polishing one HDR wording on development cannot help on a reworded HDR case in the final run.

```powershell
python validate_evaluation.py
```

The validator checks counts, labels, version coverage, indexed source URLs, duplicate requests, and group overlap. It works offline and does not score search results or check live links. This first benchmark covers four Denoise Node sections. HDR is the only version-sensitive group in this snapshot, so all version clarification cases are held out together.

## Documentation

- [Blender 4.2 manual](https://docs.blender.org/manual/en/4.2/)
- [Blender 4.5 manual](https://docs.blender.org/manual/en/4.5/)
