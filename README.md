# VersionDesk

VersionDesk searches the English Blender 4.2 and 4.5 manuals. The web app retrieves versioned manual sections and uses a local language model to write cited replies.

[**Live Demo**](https://versiondesk-sand.vercel.app/) · Public access with no login. The first answer after the app has been idle may take longer.

## Roadmap

- [x] Initialize the Git repository and document the project.
- [x] Build a local Python search over a few versioned manual sections.
- [x] Add answers with citations, version clarification, and a fallback for unsupported questions.
- [x] Create 50 labeled questions and reserve a held-out test set.
- [x] Compare keyword, vector, and hybrid search. Document Hit@5, unsupported answers, and failure examples.
- [x] Serve the assistant with FastAPI and a simple web interface.
- [x] Replace the web app's answer rules with retrieval-augmented generation over compositor manual pages.
- [x] Automatically index both English manuals and test questions across topics.
- [x] Package it with Docker and test the Linux container locally.
- [x] Publish a public demo without visitor login and add its verified URL here.

## Run the web app locally

From the project folder, install the RAG dependencies, download the pinned Qwen model (about 1.1 GB), and start Uvicorn. The model runs locally on CPU and needs no API key. The initial download requires internet access.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-rag.txt
.\.venv\Scripts\python.exe rag.py --download-model
.\.venv\Scripts\python.exe -m uvicorn app:app --reload
```

Open [VersionDesk](http://127.0.0.1:8000), or open the [interactive API docs](http://127.0.0.1:8000/docs) to call the backend directly.

Try asking **What does Clipping do in the Mirror modifier?** or **What is the Profile Curve input on Curve to Mesh for?**. Leave the version unset and ask **Where is HDR on the Denoise node?** to see the version follow-up.

1. The browser loads the HTML at `GET /` and the CSS and JavaScript under `/static`.
2. When the user submits the form, [web/app.js](web/app.js) sends a JSON body such as `{"question":"Where is the HDR control?", "version":null}` to `POST /ask`. A null version means the user has left it open.
3. FastAPI validates the body using the request model in [app.py](app.py) and calls the RAG assistant. It returns an `action`, reply `text`, and a `citations` list with each source's title, Blender version, and URL. Invalid request fields get HTTP 422.
4. The browser shows the text and clickable citations. If the assistant asks for a version, choosing one resubmits the original question with that version. Questions the assistant cannot answer get a reply with an empty citation list.

## Run with Docker

The [Dockerfile](Dockerfile) is the recipe for the Linux **image**. Its build stage compiles the inference library for Debian. The runtime image contains the installed Python environment, API, web assets, and manual snapshot. A **container** is a running instance of that image. Its port and files are configured when it starts.

### Build and start a local container

Start Docker Desktop in Linux container mode. With the model already downloaded through the local setup above, run these PowerShell commands from the project root.

```powershell
docker build --target runtime --tag versiondesk:runtime .
$versionDeskModel = & .\.venv\Scripts\python.exe -c "from rag import model_file; print(model_file())"
docker run --rm --cpus 2 --memory 2g --memory-swap 2g `
  --publish 127.0.0.1:7860:7860 `
  --mount "type=bind,source=$versionDeskModel,target=/models/qwen.gguf,readonly" `
  --env VERSIONDESK_MODEL_PATH=/models/qwen.gguf versiondesk:runtime
```

The runtime build uses your cached model through a read-only bind mount. The port mapping lets your browser reach the container at [localhost:7860](http://127.0.0.1:7860). Open [the health endpoint](http://127.0.0.1:7860/healthz) to check that the app has loaded the index and can find the weights. Then use a second terminal to check real inference and citations. Press `Ctrl+C` to stop the foreground container after the check.

```powershell
python smoke_service.py http://127.0.0.1:7860
```

The Linux container passed this check with two CPUs and a 2 GiB memory limit. The test exercised the web page, health endpoint, version follow-up, abstention, and a real Mirror modifier answer with its Blender 4.2 citation. A separate run verified the host-provided port and offline model lookup.

### Build the hosted image

```powershell
docker build --tag versiondesk:production .
```

The final Docker stage downloads the pinned model and its license at build time. A container host can run this image with the weights already inside. Uvicorn listens on the host-provided `PORT`, which defaults to `7860`, and the process runs as a non-root user.

The public demo runs on Vercel Hobby using its Container runtime. Vercel tracks the GitHub `main` branch for production, and [`vercel.json`](vercel.json) tells it to build the Dockerfile. The smoke test below checks the production URL without credentials, including the version follow-up, abstention, and a real answer citing the Blender 4.2 Mirror modifier Options section.

```powershell
python smoke_service.py https://versiondesk-sand.vercel.app
```

## Rebuild the English manual index

The app uses the checked-in [compressed snapshot](data/manual.json.gz). These commands install the index builder and regenerate the snapshot from Blender's source.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-index.txt
.\.venv\Scripts\python.exe index_full_manual.py
```

1. [index_full_manual.py](index_full_manual.py) checks out the pinned release commits into `data/.manual-cache`. Git fetches the English text and the official Sphinx parser configuration and extensions.
2. Sphinx discovers the source pages, reads includes, and produces a tree of headings and paragraphs. The importer splits long sections into passages, retaining the page URL and the section ID on every passage. It builds text coverage. Images and linked videos are outside the index.
3. The importer writes the results to `data/manual.json.gz`. Restart Uvicorn after replacing the snapshot so it loads the new data. To refresh the source revisions, update `REVISIONS` in the importer and run it again.

| Manual | Indexed pages | Passages |
| --- | ---: | ---: |
| Blender 4.2 | 1,967 | 8,512 |
| Blender 4.5 | 2,071 | 9,073 |

Each branch also contains an untitled Apple graphics troubleshooting include. Its text is read through the pages that include it. The snapshot retains the Open Image Denoise Albedo reference as shared evidence.

A rebuild from these pinned revisions reproduced the checked-in snapshot byte for byte.

## How the RAG path works

1. **Find evidence.** [rag.py](rag.py) loads the passages into SQLite FTS5 and ranks up to three section links per applicable version. BM25 uses word matches, and title phrases help locate named features such as Curve to Mesh. Stemming helps match things like “joins” to “join.”
2. **Answer from retrieved text.** The local Qwen model receives the question and the retrieved passages with IDs such as `S1`. It returns an action, a short answer, and source IDs. A question without a version searches both manuals.
3. **Resolve citations in Python.** A reply can link only to retrieved IDs. A shared answer must cite both versions. The app asks for a version when the documented control location changes between releases. A named feature documented in just one release triggers a clarification if the user leaves the version unset, or an abstention if they select the other release. Citation checks verify the links. The wording also needs evaluation.

In an early smoke test, the model used general Denoise guidance to answer a request for an exact laptop runtime. The app now abstains on duration questions when the retrieved sections contain no duration. A qualitative comparison such as whether Accurate takes longer than Fast can still use the manual's description.

```powershell
.\.venv\Scripts\python.exe -m unittest -v test_rag test_manual_index
.\.venv\Scripts\python.exe rag.py --show-passages --version 4.5 "What is the Profile Curve input on Curve to Mesh for?"
.\.venv\Scripts\python.exe evaluate_rag.py --full
```

The unit tests check snapshot integrity, retrieval, citation handling, and response validation. Use `--show-passages` to inspect the text before generation, then omit it to see the model's answer. The full smoke suite uses the real model and checks actions and required source sections on new topics such as modifiers, file packing, shaders, and Geometry Nodes. To use a previously downloaded compatible GGUF file, set `VERSIONDESK_MODEL_PATH` before starting the CLI or server.

Run `python evaluate_rag.py` without `--full` to use the earlier compositor-only snapshot and nine-case suite. The full smoke suite and the original 50-question retrieval benchmark have separate question sets.

The expanded index passed all 14 unit tests and matched the expected action and required source sections on 11/11 full-model smoke cases. During testing, a Blender 4.2 question about the Set Mesh Normal node initially got an answer about a different normal-editing tool. The release check now rejects that substitution. Some replies still include extra citations or overstate the source. For example, the Pack Resources reply cited the right section but described the result too broadly, since the operation packs eligible resources. [Pack Resources section](https://docs.blender.org/manual/en/4.5/files/blend/packed_data.html#pack-resources)

The manual text in `data/manual.json.gz` and `data/compositor.json` is by the Blender Manual contributors under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The [Open Image Denoise reference](https://github.com/RenderKit/oidn/blob/v2.3.3/doc/api.md#albedos) is under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). Each record links to its upstream source. Formatting and non-text material were removed. The pinned local model comes from [Qwen's GGUF release](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF).

## Earlier search and answer baselines

The commands below reproduce the earlier retrieval and hand-written reply baselines. The web app uses the RAG path above.

### Run the keyword search

From the project folder, run these commands with Python 3.10 or later. The search uses Python's standard library and runs offline.

```powershell
python search.py --version 4.2 "HDR"
python search.py --version 4.5 "HDR"
python search.py --version 4.5 "accurate prefilter"
python search.py --version 4.5 "teleportation"
```

The first two commands find HDR under Properties in 4.2 and Inputs in 4.5. The third finds the Prefilter settings. The fourth has no keyword matches.

[data/sections.json](data/sections.json) contains hand-written summaries of the Denoise Node overview, inputs, and properties for both Blender versions. Each record stores a version, section title, searchable text, and source URL. The URL fragment (such as `#inputs`) points to a heading on the manual page.

[search.py](search.py) filters by version, converts the query and each eligible section to sets of lowercase words, then scores a section by the number of shared words. It displays up to five matches in descending score order. The score measures word overlap. A passage can score well and still fail to support an answer.

## Try the assistant

```powershell
python assistant.py "Which input takes HDR on the Denoise node?"
python assistant.py --version 4.5 "Which input takes HDR on the Denoise node?"
python assistant.py "What does HDR do?"
python assistant.py "How many milliseconds will this denoiser take on my computer?"
```

The first command asks which version applies. Rerun the question with `--version 4.5` to get the answer and its citation. The third command can answer with links from both versions because HDR's purpose agrees across the manuals. The last command says it couldn't find an answer.

[assistant.py](assistant.py) recognizes supported question patterns and retrieves candidate sections for each applicable version. It only returns a rule's answer when its corresponding section appears in the results. Citation URLs come from the retrieved records. With no specified version, differing answers or evidence from only one version prompt clarification. The responses are hand-written rules for the current corpus. Rewordings outside the rules may lead to abstention. Keyword retrieval is the default, and `--method` also accepts `vector` and `hybrid`.

## Compare retrieval methods

Use a Python 3.12 virtual environment for the extra retrieval dependencies. The vector and hybrid methods download the pinned MiniLM model on first use and run inference locally on CPU.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-retrieval.txt
.\.venv\Scripts\python.exe retrieval.py --method keyword --version 4.5 "Which socket takes a grainy render?"
.\.venv\Scripts\python.exe retrieval.py --method vector --version 4.5 "Which socket takes a grainy render?"
.\.venv\Scripts\python.exe retrieval.py --method hybrid --version 4.5 "Which socket takes a grainy render?"
.\.venv\Scripts\python.exe evaluate_retrieval.py --split held_out
```

[retrieval.py](retrieval.py) embeds each section's title and text once per process. MiniLM represents the text as 384 numbers. The vector retriever embeds the question with the same model, filters candidates by Blender version, and ranks sections by cosine similarity. Hybrid retrieval uses reciprocal rank fusion. Each result earns `1 / (60 + rank)` points from each ranking where it appears, with rank starting at 1. The combined points determine the order. [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

The evaluation holds the corpus, version filters, and answer rules fixed. Hit@5 counts answerable cases where the required citation appears among the top five for its version. A shared answer requires the expected citation in each version's results. Hit@1 applies the same check to the first result. The unsupported-answer rate counts attempted answers among cases labeled `abstain`.

### Held-out results

These results were recorded at [commit 608d5c9](https://github.com/PrajithS20/VersionDesk/commit/608d5c9fa5f9dc88fdd235f634a00bd6600eda94), before the Denoise Node overviews were added. Use that revision to reproduce the table.

| Method | Hit@5 | Hit@1 | Unsupported answers | Expected action and exact citations |
| --- | ---: | ---: | ---: | ---: |
| Keyword | 10/10 (100%) | 9/10 (90%) | 0/6 (0%) | 19/20 (95%) |
| Vector | 10/10 (100%) | 10/10 (100%) | 0/6 (0%) | 19/20 (95%) |
| Hybrid | 10/10 (100%) | 9/10 (90%) | 0/6 (0%) | 19/20 (95%) |

There are only two indexed sections per version. Vector and hybrid return both, so Hit@5 cannot distinguish their ranking quality on this corpus. Vector ranked one more correct passage first on the held-out set. The zero unsupported-answer count comes from six cases and a shared answer policy.

- **Ranking miss (VD-037).** For “What does HDR preserve when I denoise an image?” in 4.2, keyword and hybrid ranked the correct Properties section below Inputs. Vector ranked Properties first.
- **Clarification miss (VD-041).** For “I'm looking for the HDR socket. Which part of the Denoise node should I check?”, all three methods abstained. The version-sensitive wording fell outside the shared answer rules, so swapping retrieval made no difference.

## Development check for cited replies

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
